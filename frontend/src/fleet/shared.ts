// Tipos, chamadas e rótulos compartilhados pela tela de monitoramento da frota.
export type Origin = 'demo' | 'real'
export type RoutePoint = { time: number; lat: number; lon: number }
export type LatLon = { lat: number; lon: number }
export type Detection = { category: string; severity: string; description: string; confidence_label?: string; bbox?: [number, number, number, number] | null }
export type Frame = {
  offset_seconds: number
  status: string
  detections?: Detection[]
  occurrence_ids?: string[]
  evidence_ids?: string[]
  metrics?: { latency_ms?: number; input_tokens?: number | null; output_tokens?: number | null; structured_ok?: boolean }
  error?: string
}
export type VideoEvent = {
  id: string
  frame_index: number
  offset_seconds: number
  category: string
  severity: string
  confidence_label: string
  description: string
  bbox: [number, number, number, number] | null
  camera_lat: number
  camera_lon: number
  evidence_id: string | null
  has_image: boolean
  occurrence_id: string | null
  association_status: string | null
  candidate_id: string | null
  occurrence_status: string | null
  priority_score: number | null
  priority_incomplete: boolean | null
}
export type MediaSource = 'synthetic' | 'recorded' | 'unknown'
export type RouteMethod = 'simulated' | 'drawn' | 'timed'
export type Video = {
  id: string
  job_id: string
  origin: Origin
  provider: string
  status: string
  duration: number
  route: RoutePoint[]
  route_origin: string
  route_method: RouteMethod
  media_source: MediaSource
  purpose: string
  interval_seconds: number
  frames_done: number
  frames_total: number
  consolidated_evidences: number
  frames: Frame[]
  events: VideoEvent[]
  uploaded_at: string
  result?: { frame_errors?: number; occurrence_ids?: string[]; metrics?: { latency_ms?: number; input_tokens?: number | null; output_tokens?: number | null; cost_estimate_usd?: number | null } }
}
export type VideoSummary = {
  id: string
  origin: Origin
  provider: string
  status: string
  duration: number
  route_method: RouteMethod
  media_source: MediaSource
  purpose: string
  frames_done: number
  frames_total: number
  detections: number
  frame_errors: number
  uploaded_at: string
}

export const API = '/api/v1'
export const SALVADOR: [number, number] = [-12.9777, -38.5016]
export const OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
export const OSM_TILES = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'

export async function api<T = any>(path: string, opts?: RequestInit): Promise<T> {
  const r = await fetch(API + path, opts)
  const body = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(body.error?.message || 'Falha na comunicação com a API.')
  return body as T
}

/** Mesma interpolação linear do backend: posição estimada da câmera, não do defeito. */
export function positionAt(route: RoutePoint[], t: number): [number, number] {
  if (!route.length) return SALVADOR
  if (t <= route[0].time) return [route[0].lat, route[0].lon]
  for (let i = 1; i < route.length; i++) {
    const a = route[i - 1], b = route[i]
    if (t <= b.time) {
      const f = b.time > a.time ? (t - a.time) / (b.time - a.time) : 1
      return [a.lat + (b.lat - a.lat) * f, a.lon + (b.lon - a.lon) * f]
    }
  }
  const p = route[route.length - 1]
  return [p.lat, p.lon]
}

/** Trecho já percorrido até t, terminando na posição interpolada. */
export function traveledPath(route: RoutePoint[], t: number): [number, number][] {
  const out: [number, number][] = []
  for (const p of route) { if (p.time <= t) out.push([p.lat, p.lon]); else break }
  out.push(positionAt(route, t))
  return out
}

export function haversine(a: LatLon, b: LatLon) {
  const R = 6371000, rad = Math.PI / 180
  const dLat = (b.lat - a.lat) * rad, dLon = (b.lon - a.lon) * rad
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(h))
}
export function pathLength(points: LatLon[]) {
  let total = 0
  for (let i = 1; i < points.length; i++) total += haversine(points[i - 1], points[i])
  return total
}

export function framesFor(duration: number, interval: number, max: number) {
  if (!duration || !interval) return 0
  return Math.min(max, Math.max(1, Math.floor((duration - 0.001) / interval) + 1))
}
export const formatSeconds = (s: number) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`
export const stamp = (x: string) => new Date(x.endsWith('Z') || /[+-]\d\d:\d\d$/.test(x) ? x : x + 'Z').toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })

export const CATEGORY: Record<string, string> = { pothole: 'Pavimento', illegal_dumping: 'Descarte irregular' }
export const CATEGORY_COLOR: Record<string, string> = { pothole: '#df744a', illegal_dumping: '#dfae39' }
export const SEVERITY: Record<string, string> = { low: 'baixa', medium: 'média', high: 'alta' }
export const STATUS: Record<string, string> = { queued: 'Na fila', processing: 'Processando', completed: 'Concluído', completed_with_errors: 'Concluído com falhas', failed: 'Falhou' }
export const OCC_STATUS: Record<string, string> = { pending_review: 'Pendente de validação', validated: 'Validada', in_progress: 'Em andamento', awaiting_verification: 'Aguardando verificação', resolved: 'Resolvida', reopened: 'Reaberta', rejected: 'Rejeitada' }
export const MEDIA_LABEL: Record<MediaSource, string> = { synthetic: 'Conteúdo sintético', recorded: 'Gravação real declarada', unknown: 'Conteúdo não declarado' }
export const ROUTE_LABEL: Record<RouteMethod, string> = { simulated: 'Rota simulada', drawn: 'Trajeto desenhado · não verificado', timed: 'Rota com horários · não verificada' }
export const ORIGIN_LABEL: Record<Origin, string> = { demo: 'Análise simulada', real: 'Análise real · Grok' }
export const PURPOSE_LABEL: Record<string, string> = { test: 'Teste', historical: 'Histórica', operational: 'Operacional', unknown: 'Finalidade desconhecida' }
