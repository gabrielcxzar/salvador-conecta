import { useEffect, useRef, useState } from 'react'
import { Plus, RefreshCw } from 'lucide-react'
import UploadPanel from './fleet/UploadPanel'
import Monitor from './fleet/Monitor'
import './fleet/fleet.css'
import { api, MEDIA_LABEL, ROUTE_LABEL, STATUS, formatSeconds, stamp } from './fleet/shared'
import type { Origin, Video, VideoSummary } from './fleet/shared'

/** Central de monitoramento da frota: sessões separadas por origem, envio de vídeo e reprodução sincronizada. */
export default function Fleet({ origin, setOrigin, visible, onProcessed, onFrame, onOpenOccurrence }: {
  origin: Origin
  setOrigin: (o: Origin) => void
  visible: boolean
  onProcessed: () => void
  onFrame: () => void
  onOpenOccurrence: (id: string, origin: Origin) => void
}) {
  const [list, setList] = useState<VideoSummary[]>([]), [current, setCurrent] = useState<Video | null>(null)
  const [uploadOpen, setUploadOpen] = useState(false), [error, setError] = useState(''), [grokConfigured, setGrokConfigured] = useState(false), [loading, setLoading] = useState(true)
  const wanted = useRef<string | null>(null)

  async function refreshList(o: Origin = origin) {
    try {
      const data = await api<{ items: VideoSummary[] }>('/videos?origin=' + o)
      setList(data.items)
      return data.items
    } catch (e) { setError((e as Error).message); return [] } finally { setLoading(false) }
  }
  async function load(id: string) {
    try { setCurrent(await api<Video>('/videos/' + id)) } catch (e) { setError((e as Error).message) }
  }

  useEffect(() => { void api<{ grok_configured: boolean }>('/config').then(c => setGrokConfigured(c.grok_configured)).catch(() => setGrokConfigured(false)) }, [])
  // Sessões demo e reais nunca são misturadas: trocar a origem troca a lista e a sessão aberta.
  useEffect(() => {
    let active = true
    setLoading(true)
    void refreshList(origin).then(items => {
      if (!active) return
      const target = wanted.current && items.find(i => i.id === wanted.current) ? wanted.current : current && current.origin === origin ? current.id : items[0]?.id
      wanted.current = null
      if (target) void load(target); else setCurrent(null)
    })
    return () => { active = false }
  }, [origin])
  useEffect(() => {
    if (!current || !['queued', 'processing'].includes(current.status)) return
    const timer = window.setInterval(() => void load(current.id), 1500)
    return () => window.clearInterval(timer)
  }, [current?.id, current?.status])
  useEffect(() => { if (current?.frames_done) onFrame() }, [current?.id, current?.frames_done])
  useEffect(() => { if (current && ['completed', 'completed_with_errors', 'failed'].includes(current.status)) { void refreshList(); onProcessed() } }, [current?.status, current?.id])

  function submitted(videoId: string, videoOrigin: Origin) {
    setUploadOpen(false)
    setCurrent(null) // nunca exibir a sessão anterior como se fosse a recém-enviada
    if (videoOrigin !== origin) { wanted.current = videoId; setOrigin(videoOrigin) }
    else { void load(videoId); void refreshList() }
  }

  return <div className="fleet">
    <div className="section-header fleet-header">
      <div><span className="eyebrow">CENTRAL DE MONITORAMENTO · REPRODUÇÃO</span><h2>Monitoramento da Frota</h2><p>Reprodução sincronizada de vídeos já processados: não é transmissão nem inferência ao vivo.</p></div>
      <div className="top-actions">
        <div className="segmented" role="radiogroup" aria-label="Origem das sessões">
          <button type="button" role="radio" aria-checked={origin === 'demo'} className={origin === 'demo' ? 'on' : ''} onClick={() => setOrigin('demo')}>Simulação</button>
          <button type="button" role="radio" aria-checked={origin === 'real'} className={origin === 'real' ? 'on' : ''} onClick={() => setOrigin('real')}>Análise real</button>
        </div>
        <button type="button" className="primary" aria-expanded={uploadOpen} onClick={() => setUploadOpen(!uploadOpen)}><Plus size={16} /> Novo envio</button>
      </div>
    </div>
    {error && <div className="error-banner">{error}<button onClick={() => setError('')}>×</button></div>}
    <UploadPanel open={uploadOpen} origin={origin} grokConfigured={grokConfigured} onClose={() => setUploadOpen(false)} onSubmitted={submitted} />
    <div className="fleet-shell">
      <aside className="session-list" aria-label="Sessões processadas">
        <div className="session-head"><h3>Sessões {origin === 'demo' ? 'simuladas' : 'reais'} <span>{list.length}</span></h3><button type="button" className="icon-btn" aria-label="Atualizar sessões" onClick={() => void refreshList()}><RefreshCw size={14} /></button></div>
        {loading ? <div className="empty">Carregando...</div> : list.length === 0 ? <div className="empty">Nenhum vídeo {origin === 'demo' ? 'simulado' : 'com análise real'}. Use “Novo envio”.</div>
          : list.map(v => <button type="button" key={v.id} data-testid="session-card" className={'session-card ' + (current?.id === v.id ? 'selected' : '')} onClick={() => void load(v.id)}>
            <span className="session-top"><b>{stamp(v.uploaded_at)}</b><span className={'status-chip status-' + v.status}>{STATUS[v.status] || v.status}</span></span>
            <small>{formatSeconds(v.duration)} · {v.frames_done}/{v.frames_total} frames · {v.detections} {v.detections === 1 ? 'detecção' : 'detecções'}{v.frame_errors ? ` · ${v.frame_errors} falha(s)` : ''}</small>
            <small className="session-tags"><i className={v.media_source === 'recorded' ? 'real' : v.media_source === 'synthetic' ? 'sim' : ''}>{MEDIA_LABEL[v.media_source]}</i><i className={v.route_method === 'simulated' ? 'sim' : ''}>{ROUTE_LABEL[v.route_method].split(' · ')[0]}</i></small>
          </button>)}
      </aside>
      <div className="fleet-main">
        {current ? <Monitor key={current.id} video={current} visible={visible} onOpenOccurrence={onOpenOccurrence} /> : <div className="empty fleet-empty">Envie ou selecione um vídeo para visualizar o trajeto, os eventos e as evidências.</div>}
      </div>
    </div>
  </div>
}
