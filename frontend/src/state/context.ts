import { createContext, useContext } from 'react'
import type { StaticGeo } from '../services/api'
import type { Incident, LatLon, LocationResult, Meta, NationalCoverage, PointCoverage, RegionSummary, RouteResult, Scenario, ShelterResult, SimulateResponse, ZonesPayload } from '../types/api'
import type { AuthInfo, LayerKey, MapFocus, PickMode, RouteReq, Tab } from './types'

export { DEFAULT_SCENARIO } from './types'
export type { LayerKey, PickMode, Tab } from './types'

export interface PlaceSelection {
  name: string
  state: string | null
  centre: [number, number]
  coverage: PointCoverage | null
}

export interface AppStateValue {
  // geography: India is the root; one operational region (or a base place) is in focus at a time
  national: NationalCoverage | null
  regions: RegionSummary[]
  regionId: string | null
  region: RegionSummary | null
  regionLoading: boolean
  setRegion: (id: string | null) => void
  place: PlaceSelection | null
  selectLocation: (r: LocationResult) => void
  selectPoint: (p: LatLon) => void
  // data
  meta: Meta | null
  geo: StaticGeo | null
  bootError: string | null
  live: ZonesPayload | null
  liveError: string | null
  incidents: Incident[]
  lastUpdated: Date | null
  /** What the map shows: the simulation while one is running, otherwise live data. */
  view: ZonesPayload | null
  refreshLive: () => void
  // simulation
  isSim: boolean
  scenario: Scenario | null
  setScenario: (s: Scenario | null) => void
  sim: SimulateResponse | null
  simLoading: boolean
  simError: string | null
  // routing
  routeReq: RouteReq
  setRouteReq: (r: RouteReq) => void
  routeResult: RouteResult | null
  routeLoading: boolean
  routeError: string | null
  selectedRoute: string
  setSelectedRoute: (id: string) => void
  // shelters
  sheltersFrom: LatLon | null
  setSheltersFrom: (p: LatLon | null) => void
  stepFree: boolean
  setStepFree: (v: boolean) => void
  shelterResult: ShelterResult | null
  sheltersLoading: boolean
  sheltersError: string | null
  // map and UI
  selectedZoneId: string | null
  setSelectedZoneId: (id: string | null) => void
  focus: MapFocus | null
  flyTo: (lat: number, lon: number, zoom?: number) => void
  pickMode: PickMode
  setPickMode: (m: PickMode) => void
  reportLocation: LatLon | null
  setReportLocation: (p: LatLon | null) => void
  highlightIncident: string | null
  setHighlightIncident: (id: string | null) => void
  tab: Tab
  setTab: (t: Tab) => void
  layers: Record<LayerKey, boolean>
  toggleLayer: (k: LayerKey) => void
  notice: string | null
  setNotice: (n: string | null) => void
  handleMapClick: (p: LatLon) => void
  handleRoadClick: (segmentId: number) => void
  // responder
  auth: AuthInfo | null
  login: (u: string, p: string) => Promise<void>
  logout: () => void
}

export const AppContext = createContext<AppStateValue | null>(null)

export function useApp(): AppStateValue {
  const v = useContext(AppContext)
  if (!v) throw new Error('useApp must be used inside <AppStateProvider>')
  return v
}
