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
  factorGroups: { environmental: number; susceptibility: number; reported: number }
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
  roads: [number, number, number, number, number][] // [segmentId, risk, blockedDrive, blockedWalk, condition]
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
  regionId?: string
  place?: string | null
  evidence?: Evidence | null
  message?: string
}

export interface Evidence {
  hazard: number
  ageMin: number
  freshness: number
  halfLifeH: number
  stale: boolean
  confidence: { score: number; level: 'HIGH' | 'MEDIUM' | 'LOW'; factors: { factor: string; points: number }[] }
  corroboration: { reporters: number; duplicates: number; cluster: string }
  location: { snapDistanceM: number | null; precision: 'precise' | 'approximate' | 'imprecise' }
  segments: number[]
}

export type RouteRole = 'BALANCED' | 'SHORTEST' | 'LOWEST_DISRUPTION'

export interface RouteOption {
  id: 'A' | 'B' | 'C'
  role: RouteRole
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
  evidence: { verifiedReportSegments: number; unverifiedReportSegments: number; reportsOnRoute: number; noRecentInformationM: number }
  information: { level: 'INCOMPLETE' | 'REPORTED_DISRUPTION' | 'UNVERIFIED_RISK' | 'LOWER_REPORTED_DISRUPTION'; text: string }
  via: string[]
  segmentIds: number[]
  geometry: [number, number][]
}

export interface RouteResult {
  mode: Mode
  travelMode: TravelMode
  snapped: { origin: LatLon & { distanceM: number }; destination: LatLon & { distanceM: number } }
  routes: RouteOption[]
  comparison: Partial<RouteComparison>
  explanation: string[]
  flags: string[]
  confidence: string
  error?: ApiErrorBody['error']
}

export interface RouteComparison {
  extraDistanceM: number
  extraTimeMin: number
  exposureReduction: number
  highRiskAvoidedM: number
  reportedStretchesAvoided: number
  deepWaterStretchesAvoided: number
  closuresAvoided: number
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
  openConfirmed: boolean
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

export type RoadCondition = 'NO_REPORTS' | 'UNVERIFIED_REPORT' | 'VERIFIED_REPORT' | 'CONFIRMED_DEEP_WATER' | 'CLOSED'

export interface RoadDetail {
  segmentId: number
  name: string | null
  roadType: string
  lengthM: number
  underpass: boolean
  bridge: boolean
  condition: RoadCondition
  risk: number
  blockedFor: TravelMode[]
  closure: Closure | null
  reports: { id: string; status: IncidentStatus; severityLabel: string; ageMin: number; stale: boolean; confidence: string; snapDistanceM: number | null }[]
  latestReportAgeMin: number | null
  informationConfidence: string | null
  note: string
}

export interface Priority {
  score: number
  band: 'HIGH' | 'MEDIUM' | 'LOW'
  parts: Record<string, number>
  reason: string
}

export interface QueueItem {
  incident: Incident
  evidence: Evidence | null
  priority: Priority | null
}

export interface ResponderQueue {
  pending: QueueItem[]
  stale: QueueItem[]
  verified: QueueItem[]
  rejected: QueueItem[]
}

export interface Insights {
  reports: { last48h: number; lastHour: number; awaitingCheck: number; verified: number; rejected: number; stale: number; corroborated: number; usableLocationPct: number | null; demoReports: number }
  operations: { reviewed: number; medianMinutesToReview: number | null }
  roads: { closed: number; withReports: number; confirmedDeepWater: number }
  zones: Summary
  shelters: { candidates: number; verified: number; knownCapacity: number }
  rain: { state: string; ageMin: number | null }
}

// ------------------------------------------------------------------ national geography

export type CoverageClass = 'FULL' | 'PARTIAL' | 'BASE_MAP_ONLY' | 'DEMONSTRATION' | 'UNAVAILABLE'

export interface RegionSummary {
  id: string
  name: string
  city: string
  district: string
  state: string
  stateName: string
  centre: [number, number]
  bbox: [number, number, number, number]
  coverage: CoverageClass
  missing: string[]
  layers: Record<string, { available: boolean; [k: string]: unknown }>
  lastUpdated: string | null
}

export interface NationalCoverage {
  geographic: { statesAndUTs: number; districts: number; cities: number; source: string | null; builtAt: string | null; capabilities: string[]; boundaries: string }
  operational: { regions: RegionSummary[]; byClass: Record<string, number> }
  note: string
}

export interface StateInfo {
  id: string
  name: string
  type: 'STATE' | 'UT'
  bbox: [number, number, number, number] | null
  centre: [number, number] | null
  operationalRegions: number
}

export interface DistrictInfo {
  id: string
  name: string
  state: string
  bbox: [number, number, number, number]
  centre: [number, number]
}

export interface LocationResult {
  kind: 'region' | 'city' | 'district' | 'state' | 'UT'
  id: string
  name: string
  state: string | null
  centre: [number, number]
  bbox: [number, number, number, number] | null
  coverage?: string
}

export interface PointCoverage {
  kind: 'region' | 'base'
  regionId: string | null
  name: string
  coverage: CoverageClass
  city?: string | null
  stateName?: string | null
  missing: string[]
  layers: Record<string, { available: boolean; [k: string]: unknown }>
}

export interface PointWeather {
  lat: number
  lon: number
  intensityMmHr: number | null
  last3hMm: number | null
  last24hMm: number | null
  state: string
  ageMin: number | null
  provenance: Provenance
}
