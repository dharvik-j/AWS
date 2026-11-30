import type { LatLon, Scenario, TravelMode } from '../types/api'

export type Tab = 'overview' | 'report' | 'route' | 'shelters' | 'simulate' | 'responder'
export type PickMode = null | 'origin' | 'destination' | 'report' | 'shelters' | 'simClosure' | 'liveClosure'
export type LayerKey = 'zones' | 'roads' | 'incidents' | 'shelters' | 'routes' | 'history' | 'waterways'

export interface RouteReq {
  origin: LatLon | null
  destination: LatLon | null
  mode: TravelMode
}

export interface AuthInfo {
  token: string
  username: string
  expiresAt: number
}

export interface MapFocus {
  lat: number
  lon: number
  zoom?: number
  bbox?: [number, number, number, number]
  key: number
}

export const DEFAULT_SCENARIO: Scenario = {
  rainfall: { intensityMmHr: 40, accumulated24hMm: 120 },
  incidents: { count: 6, severity: 2, status: 'VERIFIED' },
  closures: [],
  includeLive: true,
}
