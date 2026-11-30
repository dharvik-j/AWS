import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api } from '../services/api'
import type { LatLon, RouteResult, Scenario, ShelterResult, SimulateResponse } from '../types/api'
import { AppContext, type AppStateValue } from './context'
import { errorMessage, useBootData, useLiveFeed, useRequest, useResponderAuth } from './hooks'
import { DEFAULT_SCENARIO, type LayerKey, type MapFocus, type PickMode, type RouteReq, type Tab } from './types'

const SIMULATE_DEBOUNCE_MS = 300
const ALL_LAYERS: Record<LayerKey, boolean> = {
  zones: true, roads: true, incidents: true, shelters: true, routes: true, history: true, waterways: true,
}

export function AppStateProvider({ children }: { children: ReactNode }) {
  // bumping liveVersion refetches everything that depends on live conditions
  const [liveVersion, setLiveVersion] = useState(0)
  const refreshLive = useCallback(() => setLiveVersion((v) => v + 1), [])

  const { meta, geo, bootError } = useBootData()
  const { live, liveError, incidents, lastUpdated } = useLiveFeed(liveVersion)
  const { auth, login, logout: endSession } = useResponderAuth()

  const [scenario, setScenario] = useState<Scenario | null>(null)
  const [routeReq, setRouteReq] = useState<RouteReq>({ origin: null, destination: null, mode: 'walk' })
  const [chosenRoute, setSelectedRoute] = useState('B')
  const [sheltersFrom, setSheltersFrom] = useState<LatLon | null>(null)
  const [stepFree, setStepFree] = useState(false)
  const isSim = scenario !== null
  const { origin, destination, mode } = routeReq

  // In a simulation one call recomputes zones, roads, route and shelters together.
  const simulation = useRequest<SimulateResponse>(
    scenario ? JSON.stringify([scenario, routeReq, sheltersFrom, liveVersion]) : null,
    (signal) =>
      api.simulate(
        scenario!,
        {
          route: origin && destination ? { origin, destination, mode } : undefined,
          sheltersFrom: sheltersFrom ?? undefined,
        },
        signal,
      ),
    SIMULATE_DEBOUNCE_MS,
  )
  const liveRoute = useRequest<RouteResult>(
    !isSim && origin && destination ? JSON.stringify([routeReq, liveVersion]) : null,
    (signal) => api.route(origin!, destination!, mode, signal),
  )
  const liveShelters = useRequest<ShelterResult>(
    !isSim && sheltersFrom ? JSON.stringify([sheltersFrom, mode, stepFree, liveVersion]) : null,
    (signal) => api.shelters(sheltersFrom!, mode, stepFree, signal),
  )

  const sim = isSim ? simulation.data : null
  const view = isSim ? sim : live
  const routeResult = isSim ? (sim?.route && !sim.route.error ? sim.route : null) : liveRoute.data
  const routeError = isSim ? (sim?.route?.error?.message ?? null) : liveRoute.error
  const shelterResult = isSim ? (sim?.shelters && !sim.shelters.error ? sim.shelters : null) : liveShelters.data
  const sheltersError = isSim ? (sim?.shelters?.error?.message ?? null) : liveShelters.error
  // fall back to the recommended route if the chosen option disappears after a recalculation
  const selectedRoute = routeResult?.routes.some((r) => r.id === chosenRoute) ? chosenRoute : 'B'

  const [selectedZoneId, setSelectedZoneId] = useState<string | null>(null)
  const [focus, setFocus] = useState<MapFocus | null>(null)
  const [pickMode, setPickMode] = useState<PickMode>(null)
  const [reportLocation, setReportLocation] = useState<LatLon | null>(null)
  const [highlightIncident, setHighlightIncident] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>('overview')
  const [layers, setLayers] = useState(ALL_LAYERS)
  const [notice, setNotice] = useState<string | null>(null)

  const flyTo = useCallback((lat: number, lon: number, zoom?: number) => setFocus({ lat, lon, zoom, key: Date.now() }), [])
  const toggleLayer = useCallback((k: LayerKey) => setLayers((l) => ({ ...l, [k]: !l[k] })), [])

  const logout = useCallback(() => {
    endSession()
    setPickMode((m) => (m === 'liveClosure' ? null : m))
  }, [endSession])

  // map clicks read the latest route request without re-binding Leaflet handlers
  const routeReqRef = useRef(routeReq)
  useEffect(() => {
    routeReqRef.current = routeReq
  }, [routeReq])

  const handleMapClick = useCallback(
    (p: LatLon) => {
      const rr = routeReqRef.current
      if (pickMode === 'origin') {
        setRouteReq({ ...rr, origin: p })
        setPickMode(rr.destination ? null : 'destination')
      } else if (pickMode === 'destination') {
        setRouteReq({ ...rr, destination: p })
        setPickMode(null)
      } else if (pickMode === 'report') {
        setReportLocation(p)
        setPickMode(null)
      } else if (pickMode === 'shelters') {
        setSheltersFrom(p)
        setPickMode(null)
      }
    },
    [pickMode],
  )

  const handleRoadClick = useCallback(
    (segmentId: number) => {
      if (pickMode === 'simClosure') {
        setScenario((s) => {
          const base = s ?? DEFAULT_SCENARIO
          const closed = base.closures.includes(segmentId)
          return { ...base, closures: closed ? base.closures.filter((c) => c !== segmentId) : [...base.closures, segmentId] }
        })
      } else if (pickMode === 'liveClosure' && auth) {
        api
          .addClosure(segmentId, 'Closed by responder')
          .then(() => {
            setNotice('Road closed. Routes now avoid it for everyone.')
            refreshLive()
          })
          .catch((e) => setNotice(errorMessage(e)))
      }
    },
    [pickMode, auth, refreshLive],
  )

  const value = useMemo<AppStateValue>(
    () => ({
      meta, geo, bootError, live, liveError, incidents, lastUpdated, view, refreshLive,
      isSim, scenario, setScenario, sim, simLoading: simulation.loading, simError: simulation.error,
      routeReq, setRouteReq, routeResult, routeLoading: isSim ? simulation.loading : liveRoute.loading, routeError,
      selectedRoute, setSelectedRoute,
      sheltersFrom, setSheltersFrom, stepFree, setStepFree, shelterResult,
      sheltersLoading: isSim ? simulation.loading : liveShelters.loading, sheltersError,
      selectedZoneId, setSelectedZoneId, focus, flyTo, pickMode, setPickMode,
      reportLocation, setReportLocation, highlightIncident, setHighlightIncident,
      tab, setTab, layers, toggleLayer, notice, setNotice, handleMapClick, handleRoadClick,
      auth, login, logout,
    }),
    [meta, geo, bootError, live, liveError, incidents, lastUpdated, view, refreshLive, isSim, scenario, sim,
      simulation.loading, simulation.error, routeReq, routeResult, liveRoute.loading, routeError, selectedRoute,
      sheltersFrom, stepFree, shelterResult, liveShelters.loading, sheltersError, selectedZoneId, focus, flyTo, pickMode,
      reportLocation, highlightIncident, tab, layers, toggleLayer, notice, handleMapClick, handleRoadClick, auth, login,
      logout],
  )

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}
