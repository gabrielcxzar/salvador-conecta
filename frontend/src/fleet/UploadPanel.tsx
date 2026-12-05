import { useEffect, useRef, useState } from 'react'
import { Film, Upload, X } from 'lucide-react'
import RoutePicker from './RoutePicker'
import type { RouteMode } from './RoutePicker'
import { api, framesFor } from './shared'
import type { LatLon, MediaSource, Origin } from './shared'

type Meta = { duration: number; width: number; height: number }
const MAX_BYTES = 50 * 1024 * 1024, MAX_SECONDS = 90

/** Formulário de envio: vídeo, trajeto no mapa e tipo de análise. Fica montado para preservar dados ao trocar de tela. */
export default function UploadPanel({ open, origin, grokConfigured, onClose, onSubmitted }: {
  open: boolean
  origin: Origin
  grokConfigured: boolean
  onClose: () => void
  onSubmitted: (videoId: string, origin: Origin) => void
}) {
  const [file, setFile] = useState<File | null>(null), [preview, setPreview] = useState(''), [meta, setMeta] = useState<Meta | null>(null)
  const [media, setMedia] = useState<MediaSource | ''>('')
  const [routeMode, setRouteMode] = useState<RouteMode>('drawn'), [points, setPoints] = useState<LatLon[]>([])
  const [provider, setProvider] = useState<'demo' | 'grok'>(origin === 'real' ? 'grok' : 'demo'), [privacy, setPrivacy] = useState(false), [demoCase, setDemoCase] = useState('pothole')
  const [interval, setIntervalValue] = useState(5), [max, setMax] = useState(6), [capture, setCapture] = useState(''), [purpose, setPurpose] = useState('test')
  const [busy, setBusy] = useState(false), [message, setMessage] = useState(''), [dirty, setDirty] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => { if (!dirty) setProvider(origin === 'real' ? 'grok' : 'demo') }, [origin, dirty])
  useEffect(() => { if (media === 'synthetic' && purpose === 'operational') setPurpose('test') }, [media, purpose])
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview) }, [preview])
  useEffect(() => {
    if (!dirty) return
    const f = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = '' }
    window.addEventListener('beforeunload', f)
    return () => window.removeEventListener('beforeunload', f)
  }, [dirty])

  function touch() { setDirty(true); setMessage('') }
  function chooseFile(next: File | null) {
    setFile(next); setMeta(null); setPrivacy(false); touch()
    setPreview(next ? URL.createObjectURL(next) : '')
  }
  function reset() {
    chooseFile(null); if (inputRef.current) inputRef.current.value = ''
    setMedia(''); setPoints([]); setRouteMode('drawn'); setPrivacy(false); setCapture(''); setDirty(false); setMessage('')
  }

  const duration = meta?.duration ?? null
  const frames = duration ? framesFor(duration, interval, max) : null
  const problems: string[] = []
  if (!file) problems.push('selecione o vídeo')
  if (file && file.size > MAX_BYTES) problems.push('o vídeo excede 50 MB')
  if (duration && duration > MAX_SECONDS) problems.push('o vídeo excede 90 segundos')
  if (!media) problems.push('declare o tipo de conteúdo')
  if (routeMode === 'drawn' && points.length < 2) problems.push('desenhe o trajeto com ao menos 2 pontos')
  if (routeMode === 'simulated' && points.length < 1) problems.push('indique o ponto inicial no mapa')
  if (provider === 'grok' && !privacy) problems.push('confirme a revisão de privacidade')
  if (provider === 'grok' && !grokConfigured) problems.push('o Grok não está configurado no servidor')

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (problems.length) { setMessage('Para enviar: ' + problems.join('; ') + '.'); return }
    try {
      setBusy(true); setMessage('Enviando e preparando o vídeo (remoção de áudio e amostragem)...')
      const f = new FormData()
      f.append('file', file!)
      f.append('lat', String(points[0].lat)); f.append('lon', String(points[0].lon))
      if (routeMode === 'drawn') { f.append('route_json', JSON.stringify(points)); f.append('route_timing', 'distance') }
      f.append('media_source', media)
      f.append('provider', provider); f.append('privacy_verified', String(privacy))
      if (provider === 'demo') f.append('demo_case', demoCase)
      f.append('interval_seconds', String(interval)); f.append('max_frames', String(max)); f.append('purpose', purpose)
      if (capture) f.append('captured_at', new Date(capture).toISOString())
      const job = await api<{ video_id: string }>('/videos', { method: 'POST', body: f })
      reset()
      onSubmitted(job.video_id, provider === 'demo' ? 'demo' : 'real')
    } catch (err) { setMessage((err as Error).message + ' Seus dados foram preservados.') } finally { setBusy(false) }
  }

  return <form className="upload-panel" hidden={!open} aria-label="Novo envio de vídeo" onSubmit={e => void submit(e)}>
    <div className="upload-head">
      <div><span className="eyebrow">NOVO ENVIO</span><h3>Enviar vídeo de trajeto</h3><p>Até 90 segundos e 50 MB, em MP4. O áudio é removido antes do armazenamento.</p></div>
      <button type="button" className="icon-btn" aria-label="Fechar envio" disabled={busy} onClick={onClose}><X size={18} /></button>
    </div>
    <div className="upload-steps">
      <section className="upload-step">
        <h4><span>1</span> Vídeo</h4>
        <label className="dropzone">
          <Film size={20} />
          <b>{file ? file.name : 'Escolher arquivo MP4'}</b>
          <small>{file ? `${file.size < 1048576 ? Math.max(1, Math.round(file.size / 1024)) + ' KB' : (file.size / 1048576).toFixed(1) + ' MB'}${meta ? ` · ${meta.duration.toFixed(1)} s · ${meta.width}×${meta.height}` : ' · lendo duração...'}` : 'Clique para selecionar'}</small>
          <input ref={inputRef} aria-label="Vídeo MP4" type="file" accept="video/mp4" onChange={e => chooseFile(e.target.files?.[0] || null)} />
        </label>
        {preview && <video className="upload-preview" src={preview} controls muted onLoadedMetadata={e => setMeta({ duration: e.currentTarget.duration, width: e.currentTarget.videoWidth, height: e.currentTarget.videoHeight })} />}
        <fieldset className="choice-group">
          <legend>O que este vídeo contém?</legend>
          <label className={media === 'synthetic' ? 'choice on' : 'choice'}><input type="radio" name="media" value="synthetic" checked={media === 'synthetic'} onChange={() => { setMedia('synthetic'); touch() }} /><span><b>Sintético ou encenado</b><small>Gerado para teste; nunca vira evidência operacional.</small></span></label>
          <label className={media === 'recorded' ? 'choice on' : 'choice'}><input type="radio" name="media" value="recorded" checked={media === 'recorded'} onChange={() => { setMedia('recorded'); touch() }} /><span><b>Gravação urbana real</b><small>Captada em via pública, com autorização de uso.</small></span></label>
          <label className={media === 'unknown' ? 'choice on' : 'choice'}><input type="radio" name="media" value="unknown" checked={media === 'unknown'} onChange={() => { setMedia('unknown'); touch() }} /><span><b>Não sei informar</b><small>Será exibido como conteúdo não declarado.</small></span></label>
        </fieldset>
      </section>
      <section className="upload-step route-step">
        <h4><span>2</span> Trajeto</h4>
        <RoutePicker mode={routeMode} setMode={m => { setRouteMode(m); touch() }} points={points} setPoints={p => { setPoints(p); touch() }} duration={duration} visible={open} />
      </section>
      <section className="upload-step">
        <h4><span>3</span> Análise</h4>
        <div className="choice-group" role="radiogroup" aria-label="Tipo de análise">
          <label className={provider === 'demo' ? 'choice on' : 'choice'}><input type="radio" name="provider" value="demo" checked={provider === 'demo'} onChange={() => { setProvider('demo'); touch() }} /><span><b>Simulação</b><small>Respostas preparadas, sem IA. Aparece só no modo Simulação.</small></span></label>
          <label className={provider === 'grok' ? 'choice on' : 'choice'}><input type="radio" name="provider" value="grok" checked={provider === 'grok'} onChange={() => { setProvider('grok'); touch() }} /><span><b>Análise real · Grok</b><small>Frames enviados ao provedor externo; resultados preliminares.</small></span></label>
        </div>
        {provider === 'grok' && !grokConfigured && <div className="warning">O servidor não tem chave do Grok configurada. Use a simulação ou configure o backend.</div>}
        {provider === 'grok' && <label className="check"><input type="checkbox" checked={privacy} onChange={e => { setPrivacy(e.target.checked); touch() }} /> Revisei todo o vídeo, não há rostos ou placas identificáveis e tenho autorização de uso.</label>}
        {provider === 'demo' && <label className="field">Cenário simulado<select value={demoCase} onChange={e => { setDemoCase(e.target.value); touch() }}><option value="pothole">Buraco em cada frame</option><option value="illegal_dumping">Descarte irregular em cada frame</option><option value="multiple">Duas detecções por frame</option><option value="negative">Nenhuma detecção</option><option value="ambiguous">Imagem insuficiente</option></select></label>}
        <div className="sampling-summary" data-testid="sampling-summary">
          {frames != null ? <>Serão analisados <b>{frames} {frames === 1 ? 'frame' : 'frames'}</b>, um a cada {interval} s.</> : <>Selecione o vídeo para calcular a amostragem.</>}
          {provider === 'grok' && frames != null && <small>Referência ilustrativa: US$ {(frames * 0.004524).toFixed(4)}, baseada em uma chamada anterior; não é orçamento nem limite de gasto.</small>}
        </div>
        <details className="advanced">
          <summary>Opções avançadas</summary>
          <div className="two-fields">
            <label className="field">Intervalo entre frames (s)<input type="number" min="1" max="90" value={interval} onChange={e => { setIntervalValue(Number(e.target.value)); touch() }} /></label>
            <label className="field">Máximo de frames<input type="number" min="1" max="10" value={max} onChange={e => { setMax(Number(e.target.value)); touch() }} /></label>
          </div>
          <label className="field">Data da captura (opcional)<input type="datetime-local" value={capture} onChange={e => { setCapture(e.target.value); touch() }} /></label>
          <label className="field">Finalidade<select value={purpose} onChange={e => { setPurpose(e.target.value); touch() }}><option value="test">Teste</option><option value="historical">Histórica</option><option value="operational" disabled={media === 'synthetic'}>Operacional{media === 'synthetic' ? ' (indisponível para sintético)' : ''}</option><option value="unknown">Desconhecida</option></select></label>
        </details>
        {message && <div role="status" className="warning">{message}</div>}
        <button className="primary full" disabled={busy}><Upload size={15} /> {busy ? 'Preparando vídeo...' : 'Enviar e processar'}</button>
        {problems.length > 0 && !message && <small className="picker-note">Falta: {problems.join('; ')}.</small>}
        {dirty && !busy && <button type="button" className="cancel-link" onClick={() => { if (window.confirm('Descartar os dados deste envio?')) reset() }}>Limpar formulário</button>}
      </section>
    </div>
  </form>
}
