import type {
  ApiErrorBody,
  Closure,
  Incident,
  Insights,
  LatLon,
  Meta,
  ResponderQueue,
  RoadDetail,
  RouteResult,
  Scenario,
  ShelterResult,
  SimulateResponse,
  TravelMode,
  ZonesPayload,
} from '../types/api'

const BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, '') || 'http://localhost:8000'

export class ApiError extends Error {
  status: number
  code: string
  details: { field: string; issue: string }[]
  constructor(status: number, code: string, message: string, details: { field: string; issue: string }[] = []) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

let authToken: string | null = null
export function setAuthToken(token: string | null) {
  authToken = token
}

export async function request<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const headers: Record<string, string> = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (authToken) headers.Authorization = `Bearer ${authToken}`
  let res: Response
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    })
  } catch (err) {
    if ((err as Error).name === 'AbortError') throw err
    throw new ApiError(0, 'NETWORK', "Couldn't reach NIVARA. Check your internet connection and try again.")
  }
  const text = await res.text()
  let data: unknown = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = null
  }
  if (!res.ok) {
    const e = (data as ApiErrorBody | null)?.error
    throw new ApiError(res.status, e?.code ?? 'HTTP_ERROR', e?.message ?? `Request failed (${res.status})`, e?.details ?? [])
  }
  return data as T
}

export const api = {
  baseUrl: BASE,
  health: () => request<{ status: string; version: string; store: string }>('GET', '/health'),
  meta: () => request<Meta>('GET', '/api/v1/meta'),
  zones: (signal?: AbortSignal) => request<ZonesPayload>('GET', '/api/v1/zones', undefined, signal),
  incidents: (signal?: AbortSignal) =>
    request<{ incidents: Incident[]; count: number }>('GET', '/api/v1/incidents?sinceHours=48', undefined, signal),
  createIncident: (body: { lat: number; lon: number; severity: number; category: string; description: string }) =>
    request<Incident>('POST', '/api/v1/incidents', body),
  verifyIncident: (id: string, decision: 'VERIFIED' | 'REJECTED', note: string) =>
    request<Incident>('PATCH', `/api/v1/incidents/${encodeURIComponent(id)}/verify`, { decision, note }),
  route: (origin: LatLon, destination: LatLon, mode: TravelMode, signal?: AbortSignal) =>
    request<RouteResult>('POST', '/api/v1/routes', { origin, destination, mode }, signal),
  shelters: (from: LatLon, mode: TravelMode, stepFree: boolean, signal?: AbortSignal) =>
    request<ShelterResult>(
      'GET',
      `/api/v1/shelters?lat=${from.lat}&lon=${from.lon}&mode=${mode}&stepFree=${stepFree}`,
      undefined,
      signal,
    ),
  simulate: (
    scenario: Scenario,
    opts: { route?: { origin: LatLon; destination: LatLon; mode: TravelMode }; sheltersFrom?: LatLon },
    signal?: AbortSignal,
  ) => request<SimulateResponse>('POST', '/api/v1/scenarios/simulate', { scenario, ...opts }, signal),
  closures: () => request<{ closures: Closure[] }>('GET', '/api/v1/closures'),
  addClosure: (segmentId: number, reason: string) => request<Closure>('POST', '/api/v1/closures', { segmentId, reason }),
  removeClosure: (segmentId: number) => request<{ removed: boolean }>('DELETE', `/api/v1/closures/${segmentId}`),
  login: (username: string, password: string) =>
    request<{ token: string; expiresAt: number; username: string }>('POST', '/api/v1/auth/login', { username, password }),
  me: () => request<{ username: string; expiresAt: number }>('GET', '/api/v1/auth/me'),
  resetDemo: () => request<{ seeded: number }>('POST', '/api/v1/demo/reset'),
  incident: (id: string) => request<Incident & { audit: { at: string; action: string; by: string; note: string }[] }>('GET', `/api/v1/incidents/${encodeURIComponent(id)}`),
  road: (segmentId: number) => request<RoadDetail>('GET', `/api/v1/roads/${segmentId}`),
  responderQueue: () => request<ResponderQueue>('GET', '/api/v1/responder/queue'),
  insights: (signal?: AbortSignal) => request<Insights>('GET', '/api/v1/insights', undefined, signal),
}

export interface RoadFeature {
  type: 'Feature'
  id: number
  properties: { id: number; name: string; hw: string; rank: number; up: number; br: number; oneway: number }
  geometry: { type: 'LineString'; coordinates: [number, number][] }
}

export interface StaticGeo {
  zones: GeoJSON.FeatureCollection<GeoJSON.Polygon, { id: string; name: string }>
  roads: { type: 'FeatureCollection'; features: RoadFeature[] }
  waterways: GeoJSON.FeatureCollection<GeoJSON.LineString, { name: string; kind: string }>
  shelters: StaticShelter[]
}

export interface StaticShelter {
  id: string
  name: string
  type: string
  lat: number
  lon: number
  zoneId: string
  source: string
}

export async function loadStaticGeo(): Promise<StaticGeo> {
  const get = async (name: string) => {
    const res = await fetch(`${import.meta.env.BASE_URL}data/${name}`)
    if (!res.ok) throw new Error(`Failed to load ${name}`)
    return res.json()
  }
  const [zones, roads, waterways, shelters] = await Promise.all([
    get('zones.geojson'),
    get('roads.geojson'),
    get('waterways.geojson'),
    get('shelters.json'),
  ])
  return { zones, roads, waterways, shelters }
}
