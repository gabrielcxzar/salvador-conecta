import { useEffect, useMemo, useRef, useState } from 'react'
import { MapContainer, TileLayer, CircleMarker, Polyline, Tooltip, useMap } from 'react-leaflet'
import { ChevronLeft, ChevronRight, Crosshair, ExternalLink, Info } from 'lucide-react'
import { API, CATEGORY, CATEGORY_COLOR, MEDIA_LABEL, OCC_STATUS, ORIGIN_LABEL, OSM_ATTRIBUTION, OSM_TILES, PURPOSE_LABEL, ROUTE_LABEL, SEVERITY, STATUS, formatSeconds, positionAt, traveledPath } from './shared'
import type { Origin, Video, VideoEvent } from './shared'

const NEAR = 0.35 // janela (s) em que a caixa do frame amostrado é sobreposta ao vídeo

function MapSync({ video, visible, follow, vehicle, focus }: { video: Video; visible: boolean; follow: boolean; vehicle: [number, number]; focus: [number, number] | null }) {
  const map = useMap()
  const route = video.route, routeKey = `${video.id}:${route.length}`
  const routeRef = useRef(route)
  useEffect(() => { routeRef.current = route }, [route])
  const [vLat, vLon] = vehicle
  // Ajusta o enquadramento só depois de o contêiner ter o tamanho final (a aba pode ter estado oculta).
  useEffect(() => {
    if (!visible) return
    const t = window.setTimeout(() => {
      map.invalidateSize()
      const pts = routeRef.current.map(p => [p.lat, p.lon] as [number, number])
      if (pts.length > 1) map.fitBounds(pts, { padding: [30, 30], maxZoom: 17 })
    }, 120)
    return () => window.clearTimeout(t)
  }, [visible, routeKey, map])
  useEffect(() => { if (follow) map.panTo([vLat, vLon], { animate: false }) }, [follow, vLat, vLon, map])
  // Move o mapa apenas se o evento selecionado estiver fora da área visível.
  useEffect(() => { if (focus && !map.getBounds().pad(-0.1).contains(focus)) map.panTo(focus) }, [focus, map])
  return null
}

function Boxes({ events }: { events: VideoEvent[] }) {
  return <>{events.filter(e => e.bbox).map(e => {
    const [x1, y1, x2, y2] = e.bbox!
    return <span key={e.id} className="bbox" style={{ left: `${x1 * 100}%`, top: `${y1 * 100}%`, width: `${(x2 - x1) * 100}%`, height: `${(y2 - y1) * 100}%`, borderColor: CATEGORY_COLOR[e.category] }}><i style={{ background: CATEGORY_COLOR[e.category] }}>{CATEGORY[e.category]}</i></span>
  })}</>
}

export default function Monitor({ video, visible, onOpenOccurrence }: { video: Video; visible: boolean; onOpenOccurrence: (id: string, origin: Origin) => void }) {
  const [time, setTime] = useState(0), [selectedId, setSelectedId] = useState<string | null>(null), [follow, setFollow] = useState(false), [focus, setFocus] = useState<[number, number] | null>(null)
  const videoRef = useRef<HTMLVideoElement>(null), cardRefs = useRef<Record<string, HTMLButtonElement | null>>({})
  const events = useMemo(() => [...video.events].sort((a, b) => a.offset_seconds - b.offset_seconds), [video.events])
  const duration = video.duration || 1
  const processing = ['queued', 'processing'].includes(video.status)
  const vehicle = positionAt(video.route, time)
  const selected = events.find(e => e.id === selectedId) || null
  const activeFrame = useMemo(() => { let idx = -1; video.frames.forEach((f, i) => { if (f.offset_seconds <= time + 0.05) idx = i }); return idx }, [video.frames, time])
  const nearEvents = events.filter(e => Math.abs(e.offset_seconds - time) <= NEAR)
  const failed = video.frames.filter(f => f.status === 'failed').length
  const metrics = video.result?.metrics

  useEffect(() => { if (selectedId) cardRefs.current[selectedId]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }) }, [selectedId])

  // Refs evitam leituras defasadas quando "próximo/anterior" é acionado em sequência rápida.
  const selectedRef = useRef<string | null>(null), timeRef = useRef(0)
  useEffect(() => { selectedRef.current = selectedId }, [selectedId])
  useEffect(() => { timeRef.current = time }, [time])

  function seek(t: number, eventId?: string | null) {
    const v = videoRef.current
    const target = Math.max(0, Math.min(t, duration))
    if (v) { v.pause(); v.currentTime = target }
    timeRef.current = target
    setTime(target)
    if (eventId !== undefined) { selectedRef.current = eventId; setSelectedId(eventId) }
  }
  function selectEvent(e: VideoEvent) { seek(e.offset_seconds, e.id); setFocus([e.camera_lat, e.camera_lon]) }
  function step(dir: 1 | -1) {
    const now = timeRef.current
    const idx = events.findIndex(e => e.id === selectedRef.current)
    let next: VideoEvent | undefined
    if (idx >= 0) next = events[idx + dir]
    else next = dir === 1 ? events.find(e => e.offset_seconds > now + 0.05) : [...events].reverse().find(e => e.offset_seconds < now - 0.05)
    if (next) selectEvent(next)
  }

  return <div className="monitor">
    <div className="monitor-badges">
      <span className={'badge ' + (video.origin === 'demo' ? 'badge-sim' : 'badge-real')}>{ORIGIN_LABEL[video.origin]}</span>
      <span className={'badge ' + (video.media_source === 'recorded' ? 'badge-real' : video.media_source === 'synthetic' ? 'badge-sim' : 'badge-muted')}>{MEDIA_LABEL[video.media_source]}</span>
      <span className={'badge ' + (video.route_method === 'simulated' ? 'badge-sim' : 'badge-muted')}>{ROUTE_LABEL[video.route_method]}</span>
      <span className="badge badge-muted">{PURPOSE_LABEL[video.purpose] || video.purpose}</span>
      <span className={'status-chip status-' + video.status}>{STATUS[video.status] || video.status}</span>
    </div>
    <div className="monitor-note" data-testid="playback-note"><Info size={13} /> Reprodução de resultados {processing ? 'parciais já processados' : 'já processados'}; não é transmissão nem inferência ao vivo. {video.route_method === 'drawn' ? 'Tempos do trajeto estimados pela distância desenhada. ' : ''}A posição é da câmera, aproximada, e não comprova a localização do defeito.</div>

    <div className="monitor-grid">
      <div className="monitor-player">
        <div className="video-stage">
          <video ref={videoRef} controls preload="metadata" src={`${API}/videos/${video.id}/media`} onTimeUpdate={e => setTime(e.currentTarget.currentTime)} onSeeked={e => setTime(e.currentTarget.currentTime)} />
          {nearEvents.length > 0 && <div className="bbox-layer" aria-hidden="true"><Boxes events={nearEvents} /></div>}
          {nearEvents.length > 0 && <div className="frame-flag">Frame amostrado em {formatSeconds(nearEvents[0].offset_seconds)} · {nearEvents.length} {nearEvents.length === 1 ? 'detecção' : 'detecções'}{nearEvents.some(e => e.bbox) ? '' : ' (sem caixa delimitadora)'}</div>}
        </div>
        <div className="timeline-wrap">
          <div className="timeline" data-testid="timeline" role="slider" aria-label="Linha do tempo do vídeo" aria-valuemin={0} aria-valuemax={duration} aria-valuenow={Number(time.toFixed(1))} tabIndex={0}
            onClick={e => { const r = e.currentTarget.getBoundingClientRect(); seek(((e.clientX - r.left) / r.width) * duration, null) }}
            onKeyDown={e => { if (e.key === 'ArrowRight') step(1); if (e.key === 'ArrowLeft') step(-1) }}>
            <div className="timeline-progress" style={{ width: `${(time / duration) * 100}%` }} />
            {video.frames.map((f, i) => {
              const evs = events.filter(e => e.frame_index === i)
              const kind = f.status !== 'completed' ? 'failed' : evs.length ? 'hit' : 'clear'
              return <button type="button" key={i} className={`tick tick-${kind} ${i === activeFrame ? 'tick-active' : ''} ${selected?.frame_index === i ? 'tick-selected' : ''}`} style={{ left: `${(f.offset_seconds / duration) * 100}%`, ...(kind === 'hit' ? { background: CATEGORY_COLOR[evs[0].category] } : {}) }}
                title={`${formatSeconds(f.offset_seconds)} · ${kind === 'failed' ? 'falha no frame' : kind === 'hit' ? `${evs.length} detecção(ões)` : 'sem detecção'}`} aria-label={`Ir para ${formatSeconds(f.offset_seconds)}`}
                onClick={e => { e.stopPropagation(); if (evs[0]) selectEvent(evs[0]); else seek(f.offset_seconds, null) }} />
            })}
            <div className="playhead" style={{ left: `${(time / duration) * 100}%` }} />
          </div>
          <div className="timeline-meta">
            <span data-testid="current-time">{formatSeconds(time)} / {formatSeconds(duration)}</span>
            <span className="legend"><i className="tick-legend hit" /> detecção <i className="tick-legend clear" /> sem detecção <i className="tick-legend failed" /> falha</span>
            <span className="step-buttons">
              <button type="button" onClick={() => step(-1)} disabled={!events.length}><ChevronLeft size={14} /> Evento anterior</button>
              <button type="button" onClick={() => step(1)} disabled={!events.length}>Próximo evento <ChevronRight size={14} /></button>
            </span>
          </div>
        </div>
      </div>
      <div className="monitor-map">
        <MapContainer key={video.id} center={positionAt(video.route, 0)} zoom={15} scrollWheelZoom>
          <TileLayer attribution={OSM_ATTRIBUTION} url={OSM_TILES} />
          <MapSync video={video} visible={visible} follow={follow} vehicle={vehicle} focus={focus} />
          <Polyline positions={video.route.map(p => [p.lat, p.lon] as [number, number])} pathOptions={{ color: '#8fb8ad', weight: 4, dashArray: video.route_method === 'simulated' ? '6 8' : undefined }} />
          <Polyline positions={traveledPath(video.route, time)} pathOptions={{ color: '#146c61', weight: 5 }} />
          {events.map(e => <CircleMarker key={e.id} center={[e.camera_lat, e.camera_lon]} radius={e.id === selectedId ? 10 : 7} eventHandlers={{ click: () => selectEvent(e) }}
            pathOptions={{ color: e.id === selectedId ? '#103d42' : '#fff', weight: e.id === selectedId ? 3 : 2, fillColor: CATEGORY_COLOR[e.category], fillOpacity: e.offset_seconds <= time + 0.05 ? 1 : 0.55 }}>
            <Tooltip>{CATEGORY[e.category]} · {formatSeconds(e.offset_seconds)} · posição da câmera</Tooltip>
          </CircleMarker>)}
          <CircleMarker center={vehicle} radius={9} pathOptions={{ color: '#fff', fillColor: '#103d42', fillOpacity: 1, weight: 3 }}><Tooltip>Câmera em {formatSeconds(time)} ({video.route_method === 'simulated' ? 'rota simulada' : 'posição estimada'})</Tooltip></CircleMarker>
        </MapContainer>
        <label className="follow-toggle"><input type="checkbox" checked={follow} onChange={e => setFollow(e.target.checked)} /> <Crosshair size={12} /> Seguir câmera</label>
        <div className="map-caption" data-testid="vehicle-position">Câmera: {vehicle[0].toFixed(5)}, {vehicle[1].toFixed(5)}</div>
      </div>
    </div>

    <div className="monitor-stats">
      <div><small>Frames processados</small><b data-testid="frames-progress">{video.frames_done} / {video.frames_total}</b>{processing && <progress max={video.frames_total || 1} value={video.frames_done} />}</div>
      <div><small>Eventos de detecção</small><b>{events.length}</b></div>
      <div><small>Falhas parciais</small><b>{failed}</b></div>
      <div><small>Evidências consolidadas</small><b>{video.consolidated_evidences}</b><em>revisão manual</em></div>
      <div><small>Tokens · custo estimado</small><b>{video.provider === 'grok' ? `${metrics?.input_tokens ?? '—'} / ${metrics?.output_tokens ?? '—'}` : 'não se aplica'}</b>{video.provider === 'grok' && <em>{metrics?.cost_estimate_usd != null ? `US$ ${metrics.cost_estimate_usd} (estimativa)` : 'indisponível'}</em>}</div>
    </div>

    <div className="monitor-lower">
      <section className="event-list">
        <div className="event-list-head"><h3>Eventos de detecção <span>{events.length}</span></h3><small>Clique para ir ao instante no vídeo e no mapa.</small></div>
        {events.length === 0 ? <div className="empty">{processing ? 'Aguardando processamento dos frames...' : 'Nenhuma detecção nos frames analisados. Ausência de detecção não comprova ausência de problemas.'}</div>
          : events.map(e => <button type="button" key={e.id} ref={el => { cardRefs.current[e.id] = el }} data-testid="event-card"
            className={`event-card ${e.id === selectedId ? 'selected' : ''} ${Math.abs(e.offset_seconds - time) <= NEAR ? 'now' : ''}`} onClick={() => selectEvent(e)}>
            <span className="event-thumb">{e.has_image && e.evidence_id ? <><img src={`${API}/evidence/${e.evidence_id}/image`} alt="" loading="lazy" />{e.bbox && <Boxes events={[e]} />}</> : <span className="no-thumb">sem imagem</span>}</span>
            <span className="event-body">
              <span className="event-top"><b style={{ color: CATEGORY_COLOR[e.category] }}>{CATEGORY[e.category]}</b><span className="time-chip">{formatSeconds(e.offset_seconds)}</span></span>
              <small>Severidade {SEVERITY[e.severity] || e.severity} · confiança {SEVERITY[e.confidence_label] || e.confidence_label} (qualitativa)</small>
              <small>{e.occurrence_status ? OCC_STATUS[e.occurrence_status] : 'Sem ocorrência'}{e.priority_score != null ? ` · ${e.priority_incomplete ? 'pontuação parcial' : 'prioridade'} ${e.priority_score}` : ''}</small>
              {e.association_status === 'suggested' && <span className="dup-flag">Possível duplicidade · revisar</span>}
            </span>
          </button>)}
      </section>
      <section className="event-detail">
        {!selected ? <div className="empty">Selecione um evento na lista, na linha do tempo ou no mapa para ver a evidência.</div> : <>
          <span className="eyebrow">EVENTO EM {formatSeconds(selected.offset_seconds)}</span>
          <h3>{CATEGORY[selected.category]}</h3>
          {selected.has_image && selected.evidence_id && <div className="evidence-frame"><img src={`${API}/evidence/${selected.evidence_id}/image`} alt={`Frame amostrado em ${formatSeconds(selected.offset_seconds)}`} /><Boxes events={events.filter(e => e.frame_index === selected.frame_index)} /></div>}
          <p>{selected.description}</p>
          <dl>
            <dt>Severidade sugerida</dt><dd>{SEVERITY[selected.severity] || selected.severity}</dd>
            <dt>Confiança</dt><dd>{SEVERITY[selected.confidence_label] || selected.confidence_label} (qualitativa)</dd>
            <dt>Posição da câmera</dt><dd>{selected.camera_lat.toFixed(5)}, {selected.camera_lon.toFixed(5)} · {video.route_method === 'simulated' ? 'simulada' : 'estimada, não verificada'}</dd>
            <dt>Ocorrência</dt><dd>{selected.occurrence_status ? `${OCC_STATUS[selected.occurrence_status]} · ${selected.priority_incomplete ? 'pontuação parcial (não comparar com completas)' : `prioridade ${selected.priority_score}`}` : 'indisponível'}</dd>
            {selected.association_status === 'suggested' && <><dt>Duplicidade</dt><dd>Sugestão de associação a {selected.candidate_id?.slice(0, 8)}; confirme ou separe na ocorrência.</dd></>}
          </dl>
          <small className="detail-note">Detecção preliminar do {video.origin === 'demo' ? 'provedor de simulação (resposta preparada)' : 'Grok'}; requer validação humana.{selected.bbox ? ' A caixa corresponde ao frame amostrado.' : ' Sem caixa delimitadora informada.'}</small>
          <div className="inline-actions">
            <button type="button" onClick={() => seek(selected.offset_seconds)}>Rever no vídeo</button>
            {selected.occurrence_id && <button type="button" onClick={() => onOpenOccurrence(selected.occurrence_id!, video.origin)}><ExternalLink size={12} /> Abrir ocorrência no painel</button>}
          </div>
        </>}
      </section>
    </div>

    <details className="frame-details">
      <summary>Detalhes por frame ({video.frames.length})</summary>
      {video.frames.length === 0 ? <p>Aguardando processamento.</p> : video.frames.map((f, i) => <div key={i} className={'frame-row ' + (f.offset_seconds <= time ? 'frame-seen' : 'frame-future')}>
        <button type="button" className="link-btn" onClick={() => seek(f.offset_seconds, null)}>{formatSeconds(f.offset_seconds)}</button> · {f.status === 'completed' ? `${f.detections?.length || 0} detecção(ões)` : 'Falha parcial'}
        {f.error && <small>{f.error}</small>}
        {f.metrics && <small>Latência: {f.metrics.latency_ms ?? '—'} ms · tokens: {f.metrics.input_tokens ?? '—'} / {f.metrics.output_tokens ?? '—'} · JSON: {f.metrics.structured_ok ? 'validado' : 'indisponível'}</small>}
      </div>)}
    </details>
  </div>
}
