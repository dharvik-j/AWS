// Types mirror the backend JSON contract (backend/app/api/routes.py).

export type Level = 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL'
export type ProvenanceClass =
  | 'LIVE'
  | 'COMMUNITY_REPORTED'
  | 'VERIFIED'
  | 'SIMULATED'
  | 'STALE'
  | 'UNAVAILABLE'
  | 'REFERENCE'
export type IncidentStatus = 'UNVERIFIED' | 'VERIFIED' | 'REJECTED'
export type TravelMode = 'walk' | 'drive'
export type Mode = 'LIVE' | 'SIMULATED'

export interface LatLon {
  lat: number
  lon: number
}

export interface Provenance {
  class: ProvenanceClass
  source?: string | null
  observedAt?: string | null
  fetchedAt?: string | null
  demonstration?: boolean
}

export interface Rain {
  intensityMmHr: number | null
  last3hMm: number | null
  last24hMm: number | null
  hazard: number
  state: 'LIVE' | 'STALE' | 'UNAVAILABLE' | 'SIMULATED'
  ageMin: number | null
  provenance: Provenance
}

export interface ZoneRisk {
  id: string
  name: string
  score: number
  level: Level
  breakdown: { rain: number; terrain: number; history: number; reports: number }
  override: string | null
  confidence: { level: 'HIGH' | 'MEDIUM' | 'LOW'; reasons: string[] }
  incidents: { verified: number; unverified: number }
  terrain: {
    elevMeanM: number
    relativeElevationM: number
    waterDistM: number
    susceptibility: number
    factors: Record<string, number>
  }
  history: { value: number; spots: string[] }
  provenance: Provenance
}

export type Summary = Record<Level, number>

export interface ZonesPayload {
  mode: Mode
  generatedAt: string
  weights: string
  indexNote: string
  rain: Rain
  zones: ZoneRisk[]
  roads: [number, number, number, number][] // [segmentId, rho, blockedDrive, blockedWalk]
  closures: number[]
  summary: Summary
  pack: string
}

export interface Incident {
  id: string
  lat: number
  lon: number
  zoneId: string
  severity: number
  severityLabel: string
  category: string
  description: string
  status: IncidentStatus
  source: string
  createdAt: string
  updatedAt?: string
  reviewedBy?: string
  reviewNote?: string
  provenance: Provenance
  message?: string
}

export interface RouteOption {
  id: 'A' | 'B' | 'C'
  role: 'RECOMMENDED' | 'FASTEST' | 'ALTERNATIVE'
  label: string
  recommended: boolean
  lengthM: number
  etaMin: number
  exposure: number
  maxRisk: number
  highRiskM: number
  floodBlockedSegments: number
  closuresCrossed: number
  underpasses: number
  via: string[]
  segmentIds: number[]
  geometry: [number, number][]
}

export interface RouteResult {
  mode: Mode
  travelMode: TravelMode
  snapped: { origin: LatLon & { distanceM: number }; destination: LatLon & { distanceM: number } }
  routes: RouteOption[]
  explanation: string[]
  flags: string[]
  confidence: string
  error?: ApiErrorBody['error']
}

export interface Shelter {
  id: string
  name: string
  type: string
  lat: number
  lon: number
  zoneId: string
  rank?: number
  score: number
  etaMin: number
  distanceM: number
  capacity: number | null
  occupancy: number | null
  accessible: boolean | null
  status: string
  verification: string
  demonstration: boolean
  breakdown: Record<string, number>
  reasons: string[]
  provenance: Provenance
}

export interface ShelterResult {
  mode: Mode
  travelMode: TravelMode
  origin: LatLon
  shelters: Shelter[]
  excluded: { id: string; name: string; reason: string }[]
  error?: ApiErrorBody['error']
}

export interface Scenario {
  rainfall: { intensityMmHr: number; accumulated24hMm: number }
  incidents: { count: number; severity: number; status: 'VERIFIED' | 'UNVERIFIED' }
  closures: number[]
  includeLive: boolean
}

export interface SimulateResponse extends ZonesPayload {
  scenario: Scenario
  simulatedIncidents: (Omit<Incident, 'provenance'> & { provenance: Provenance })[]
  comparison: { live: Summary; simulated: Summary }
  route?: RouteResult
  shelters?: ShelterResult
}

export interface Closure {
  segmentId: number
  roadName: string
  reason: string
  createdAt: string
  createdBy: string
  provenance: Provenance
}

export interface HistorySpot {
  id: string
  name: string
  lat: number
  lon: number
  approximateLocation: boolean
  sources: { title: string; url: string }[]
}

export interface Place {
  name: string
  lat: number
  lon: number
  kind: string
}

export interface Meta {
  pack: {
    packId: string
    name: string
    bbox: { south: number; west: number; north: number; east: number }
    center: LatLon
    zoom: number
    osmSnapshot: string
    attribution: string[]
    counts: Record<string, number>
  }
  history: { note: string; spots: HistorySpot[] }
  places: { stations: Place[]; hospitals: Place[] }
  categories: string[]
  severities: Record<string, string>
  weights: string
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: { field: string; issue: string }[]; requestId?: string }
}
