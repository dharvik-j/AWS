import L from 'leaflet'
import type { RoadFeature, StaticGeo } from '../services/api'
import type { PickMode } from '../state/types'

/** Pick modes where a map click places a point. */
export const POINT_PICKS = new Set<PickMode>(['origin', 'destination', 'report', 'shelters'])
/** Pick modes where a map click closes (or reopens) a road. */
export const CLOSURE_PICKS = new Set<PickMode>(['simClosure', 'liveClosure'])

function nearestIn(map: L.Map, features: RoadFeature[], at: L.LatLng, maxPx: number): number | null {
  const p = map.latLngToContainerPoint(at)
  let best: number | null = null
  let bestD = maxPx
  for (const f of features) {
    const c = f.geometry.coordinates
    for (let i = 0; i < c.length - 1; i++) {
      const a = map.latLngToContainerPoint([c[i][1], c[i][0]])
      const b = map.latLngToContainerPoint([c[i + 1][1], c[i + 1][0]])
      const d = L.LineUtil.pointToSegmentDistance(p, a, b)
      if (d < bestD) {
        bestD = d
        best = f.id
      }
    }
  }
  return best
}

/**
 * Road segment nearest to a click, measured in screen pixels. Leaflet's own hit test returns the
 * topmost segment, which on dual carriageways is often the parallel one. A click on the displayed
 * route prefers the route's own segments, so "close this road" closes the road you're looking at.
 */
export function nearestRoad(map: L.Map, geo: StaticGeo, at: L.LatLng, prefer: number[] = [], maxPx = 14): number | null {
  if (prefer.length) {
    const preferred = new Set(prefer)
    const onRoute = nearestIn(map, geo.roads.features.filter((f) => preferred.has(f.id)), at, maxPx)
    if (onRoute !== null) return onRoute
  }
  return nearestIn(map, geo.roads.features, at, maxPx)
}

/** Segment ids of the route currently selected in the planner. */
export function selectedRouteSegments(a: { routeResult: { routes: { id: string; segmentIds: number[] }[] } | null; selectedRoute: string }) {
  return a.routeResult?.routes.find((r) => r.id === a.selectedRoute)?.segmentIds ?? []
}
