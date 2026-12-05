import { useEffect, useState } from 'react'
import { MapContainer, TileLayer, CircleMarker, Polyline, Tooltip, useMap, useMapEvents } from 'react-leaflet'
import { Search, Undo2, Trash2 } from 'lucide-react'
import { api, pathLength, OSM_ATTRIBUTION, OSM_TILES, SALVADOR } from './shared'
import type { LatLon } from './shared'

export type RouteMode = 'drawn' | 'simulated'
type Address = { lat: number; lon: number; label: string }

function ClickCapture({ onPick }: { onPick: (p: LatLon) => void }) {
  useMapEvents({ click: e => onPick({ lat: e.latlng.lat, lon: e.latlng.lng }) })
  return null
}
function MapControl({ visible, target }: { visible: boolean; target: Address | null }) {
  const map = useMap()
  useEffect(() => { if (visible) { const t = window.setTimeout(() => map.invalidateSize(), 120); return () => window.clearTimeout(t) } }, [visible, map])
  useEffect(() => { if (target) map.setView([target.lat, target.lon], 17) }, [target, map])
  return null
}

/**
 * Seleção visual do trajeto: o operador clica no mapa em ordem para desenhar o percurso
 * (ou um único ponto inicial, no modo de rota simulada). Não há ajuste automático às vias.
 */
export default function RoutePicker({ mode, setMode, points, setPoints, duration, visible }: {
  mode: RouteMode
  setMode: (m: RouteMode) => void
  points: LatLon[]
  setPoints: (p: LatLon[]) => void
  duration: number | null
  visible: boolean
}) {
  const [query, setQuery] = useState(''), [results, setResults] = useState<Address[]>([]), [target, setTarget] = useState<Address | null>(null)
  const [searching, setSearching] = useState(false), [message, setMessage] = useState('')
  const meters = pathLength(points)
  const speed = duration && meters > 0 ? (meters / duration) * 3.6 : null

  function pick(p: LatLon) {
    if (mode === 'simulated') setPoints([p])
    else if (points.length < 500) setPoints([...points, p])
  }
  async function search() {
    if (query.trim().length < 3) { setMessage('Digite ao menos 3 caracteres.'); return }
    try {
      setSearching(true); setMessage('')
      const data = await api<{ items: Address[] }>('/geo/search', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query }) })
      setResults(data.items)
      if (!data.items.length) setMessage('Nenhum endereço encontrado em Salvador. Navegue pelo mapa.')
    } catch (e) { setMessage((e as Error).message) } finally { setSearching(false) }
  }

  const instructions = mode === 'drawn'
    ? points.length === 0 ? 'Clique no mapa no ponto onde o vídeo começa.' : points.length === 1 ? 'Agora clique nos pontos seguintes do percurso, em ordem, até o fim do vídeo.' : 'Continue clicando para detalhar curvas; use “Desfazer” para corrigir.'
    : points.length ? 'Ponto inicial definido. Clique novamente para mudar.' : 'Clique no mapa para indicar o ponto inicial aproximado.'

  return <div className="route-picker">
    <div className="segmented" role="radiogroup" aria-label="Tipo de trajeto">
      <button type="button" role="radio" aria-checked={mode === 'drawn'} className={mode === 'drawn' ? 'on' : ''} onClick={() => { if (mode !== 'drawn') { setMode('drawn'); setPoints(points.slice(0, 1)) } }}>Desenhar trajeto</button>
      <button type="button" role="radio" aria-checked={mode === 'simulated'} className={mode === 'simulated' ? 'on' : ''} onClick={() => { if (mode !== 'simulated') { setMode('simulated'); setPoints(points.slice(0, 1)) } }}>Sem trajeto · rota simulada</button>
    </div>
    <div className="location-search">
      <input aria-label="Centralizar mapa em endereço" value={query} placeholder="Ir para endereço em Salvador (opcional)" onChange={e => setQuery(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); void search() } }} />
      <button type="button" className="secondary" disabled={searching} onClick={() => void search()}><Search size={13} /> {searching ? 'Buscando...' : 'Buscar'}</button>
    </div>
    {results.map((r, i) => <button type="button" className="address-result" key={i} onClick={() => { setTarget(r); setResults([]) }}>{r.label}</button>)}
    {message && <small className="picker-note">{message}</small>}
    <div className="route-map" data-testid="route-map">
      <MapContainer center={points[0] ? [points[0].lat, points[0].lon] : SALVADOR} zoom={14} scrollWheelZoom>
        <TileLayer attribution={OSM_ATTRIBUTION} url={OSM_TILES} />
        <MapControl visible={visible} target={target} />
        <ClickCapture onPick={pick} />
        {mode === 'drawn' && points.length > 1 && <Polyline positions={points.map(p => [p.lat, p.lon] as [number, number])} pathOptions={{ color: '#146c61', weight: 4 }} />}
        {points.map((p, i) => <CircleMarker key={i} center={[p.lat, p.lon]} radius={i === 0 || i === points.length - 1 ? 8 : 5} pathOptions={{ color: '#fff', weight: 2, fillOpacity: 1, fillColor: i === 0 ? '#146c61' : i === points.length - 1 ? '#103d42' : '#5baf86' }}>
          <Tooltip>{i === 0 ? 'Início do vídeo' : i === points.length - 1 ? 'Fim do vídeo' : `Ponto ${i + 1}`}</Tooltip>
        </CircleMarker>)}
      </MapContainer>
      <div className="route-instructions">{instructions}</div>
    </div>
    <div className="route-summary">
      <span data-testid="route-points">{points.length} {points.length === 1 ? 'ponto' : 'pontos'}{mode === 'drawn' && points.length > 1 ? ` · ${meters >= 1000 ? (meters / 1000).toFixed(2) + ' km' : Math.round(meters) + ' m'}` : ''}{speed != null && mode === 'drawn' ? ` · velocidade implícita ≈ ${speed.toFixed(0)} km/h` : ''}</span>
      <span className="route-actions">
        <button type="button" disabled={!points.length} onClick={() => setPoints(points.slice(0, -1))}><Undo2 size={13} /> Desfazer</button>
        <button type="button" disabled={!points.length} onClick={() => setPoints([])}><Trash2 size={13} /> Limpar</button>
      </span>
    </div>
    {speed != null && mode === 'drawn' && speed > 80 && <div className="warning">Velocidade implícita alta para um veículo urbano: confira se o trajeto corresponde ao vídeo.</div>}
    <small className="picker-note">
      {mode === 'drawn'
        ? 'Os tempos de cada ponto serão estimados pela distância (velocidade constante). O trajeto é declarado pelo operador, não é GPS e não é verificado automaticamente; a posição exibida é da câmera, não do defeito.'
        : 'Sem trajeto, o sistema gera uma rota curta simulada a partir deste ponto. Ela é identificada como simulada e não permite confirmar localização.'}
      {' '}A busca usa OpenStreetMap/Nominatim apenas ao clicar em Buscar.
    </small>
  </div>
}
