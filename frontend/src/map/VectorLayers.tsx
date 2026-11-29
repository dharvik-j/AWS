/*
 * All vector layers draw through the map's single shared canvas renderer, so
 * Leaflet hit-tests them together (topmost interactive layer wins). Separate
 * canvases would swallow clicks meant for layers underneath. Visibility is
 * therefore handled with styles rather than add/remove, preserving draw order:
 * zones -> waterways -> roads -> routes and markers.
 */
import L from 'leaflet'
import { useEffect, useMemo, useRef } from 'react'
import { useMap } from 'react-leaflet'
import type { RoadFeature, StaticGeo } from '../services/api'
import { useApp } from '../state/AppState'
import type { ZonesPayload } from '../types/api'
import { LEVEL_COLOR, rhoColor } from '../utils/format'

export const POINT_PICKS = new Set(['origin', 'destination', 'report', 'shelters'])
export const CLOSURE_PICKS = new Set(['simClosure', 'liveClosure'])

function routeSegments(a: { routeResult: { routes: { id: string; segmentIds: number[] }[] } | null; selectedRoute: string }) {
  return a.routeResult?.routes.find((r) => r.id === a.selectedRoute)?.segmentIds ?? []
}

function useLatest<T>(value: T) {
  const ref = useRef(value)
  ref.current = value
  return ref
}

const HIDDEN: L.PathOptions = { opacity: 0, fillOpacity: 0 }

/** Nearest road segment to a click, in screen pixels (Leaflet's own hit test returns the topmost, not the nearest). */
export function nearestRoad(map: L.Map, geo: StaticGeo, at: L.LatLng, prefer?: number[], maxPx = 14): number | null {
  // a click on a displayed route closes the route's own carriageway, not a parallel one
  if (prefer?.length) {
    const preferred = new Set(prefer)
    const onRoute = nearestRoad(map, { ...geo, roads: { ...geo.roads, features: geo.roads.features.filter((f) => preferred.has(f.id)) } }, at)
    if (onRoute !== null) return onRoute
  }
  const p = map.latLngToContainerPoint(at)
  let best: number | null = null
  let bestD = maxPx
  for (const f of geo.roads.features) {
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

/** Hexagonal risk zones, restyled in place whenever the risk view changes. */
export function ZonesLayer({ geo, view, visible }: { geo: StaticGeo; view: ZonesPayload | null; visible: boolean }) {
  const map = useMap()
  const app = useApp()
  const layerRef = useRef<L.GeoJSON | null>(null)
  const latest = useLatest({ app, view, visible })

  useEffect(() => {
    const layer = L.geoJSON(geo.zones, {
      bubblingMouseEvents: false,
      style: HIDDEN,
      onEachFeature: (feature, lyr) => {
        lyr.on('click', (e: L.LeafletMouseEvent) => {
          const { app: a, visible: vis } = latest.current
          if (a.pickMode && POINT_PICKS.has(a.pickMode)) {
            a.handleMapClick({ lat: e.latlng.lat, lon: e.latlng.lng })
            return
          }
          if (a.pickMode || !vis) return
          a.setSelectedZoneId(feature.properties.id)
          a.setTab('overview')
        })
        lyr.on('mouseover', () => {
          const { view: v, visible: vis } = latest.current
          if (!vis) return
          const z = v?.zones.find((x) => x.id === feature.properties.id)
          const text = z ? `<b>${z.name}</b> · ${feature.properties.id}<br/>Flood score <b>${z.score}</b> · ${z.level.toLowerCase()}` : feature.properties.name
          lyr.bindTooltip(text, { sticky: true, direction: 'top', opacity: 1 }).openTooltip()
        })
        lyr.on('mouseout', () => lyr.closeTooltip())
      },
    }).addTo(map)
    layerRef.current = layer
    return () => {
      layer.remove()
      layerRef.current = null
    }
  }, [geo, latest, map])

  const scores = useMemo(() => new Map(view?.zones.map((z) => [z.id, z]) ?? []), [view])
  useEffect(() => {
    layerRef.current?.setStyle((feature) => {
      if (!visible) return HIDDEN
      const id = feature?.properties.id as string
      const z = scores.get(id)
      const selected = id === app.selectedZoneId
      if (!z) return { color: '#1f2d48', weight: 0.6, opacity: 0.3, fillOpacity: 0.02, fillColor: '#1f2d48' }
      const color = LEVEL_COLOR[z.level]
      const fill = { LOW: z.score === 0 ? 0.015 : 0.05, MODERATE: 0.16, HIGH: 0.3, CRITICAL: 0.42 }[z.level]
      return {
        color: selected ? '#e0f2fe' : color,
        weight: selected ? 2.5 : 0.7,
        opacity: selected ? 1 : z.level === 'LOW' ? 0.15 : 0.45,
        fillColor: color,
        fillOpacity: fill,
        dashArray: view?.mode === 'SIMULATED' && !selected ? '3 3' : undefined,
      }
    })
  }, [scores, app.selectedZoneId, view?.mode, visible])

  return null
}

/** Road network: colour = segment flood risk, red = impassable, red dashed = closed. */
export function RoadsLayer({ geo, view, visible }: { geo: StaticGeo; view: ZonesPayload | null; visible: boolean }) {
  const map = useMap()
  const app = useApp()
  const layerRef = useRef<L.GeoJSON | null>(null)
  const latest = useLatest({ app, view, visible })

  useEffect(() => {
    const layer = L.geoJSON(geo.roads as unknown as GeoJSON.FeatureCollection, {
      bubblingMouseEvents: false,
      style: HIDDEN,
      onEachFeature: (feature, lyr) => {
        const f = feature as unknown as RoadFeature
        lyr.on('click', (e: L.LeafletMouseEvent) => {
          const { app: a, view: v } = latest.current
          if (a.pickMode && CLOSURE_PICKS.has(a.pickMode)) {
            a.handleRoadClick(nearestRoad(map, geo, e.latlng, routeSegments(a)) ?? f.id)
            return
          }
          if (a.pickMode && POINT_PICKS.has(a.pickMode)) {
            a.handleMapClick({ lat: e.latlng.lat, lon: e.latlng.lng })
            return
          }
          const st = v?.roads.find((r) => r[0] === f.id)
          const closed = v?.closures.includes(f.id)
          const rho = st ? Math.round(st[1] * 100) : 0
          L.popup()
            .setLatLng(e.latlng)
            .setContent(
              `<b>${f.properties.name || 'Unnamed road'}</b><br/><span style="color:#94a3b8">Segment ${f.id} · ${f.properties.hw}${f.properties.up ? ' · underpass' : ''}${f.properties.br ? ' · bridge/flyover' : ''}</span><br/>Flood risk here: <b>${rho}%</b>${closed ? '<br/><b style="color:#f87171">Closed</b>' : ''}${st && (st[2] || st[3]) && !closed ? '<br/><b style="color:#f87171">Responder confirmed deep water nearby</b>' : ''}`,
            )
            .openOn(map)
        })
        lyr.on('mouseover', () => {
          const a = latest.current.app
          if (a.pickMode && CLOSURE_PICKS.has(a.pickMode)) (lyr as L.Path).setStyle({ color: '#e0f2fe', weight: 7, opacity: 1 })
        })
        lyr.on('mouseout', () => {
          const a = latest.current.app
          if (a.pickMode && CLOSURE_PICKS.has(a.pickMode)) layer.resetStyle(lyr)
        })
      },
    }).addTo(map)
    layerRef.current = layer
    return () => {
      layer.remove()
      layerRef.current = null
    }
  }, [geo, latest, map])

  const mode = app.routeReq.mode
  useEffect(() => {
    const roadState = new Map((view?.roads ?? []).map((r) => [r[0], r]))
    const closures = new Set(view?.closures ?? [])
    const styleFn = (feature?: GeoJSON.Feature): L.PathOptions => {
      const f = feature as unknown as RoadFeature
      const st = roadState.get(f.id)
      const rank = f.properties.rank
      if (closures.has(f.id)) return { color: '#ef4444', weight: 4.5, opacity: 1, dashArray: '5 5' }
      if (!visible) return { ...HIDDEN, weight: 3 }
      if (st && (mode === 'drive' ? st[2] : st[3])) return { color: '#ef4444', weight: 3.5, opacity: 0.95, dashArray: undefined }
      if (st && st[1] >= 0.5)
        return { color: rhoColor(st[1]), weight: rank <= 3 ? 3.4 : 2.4, opacity: 0.95, dashArray: undefined }
      if (st && st[1] >= 0.25 && rank <= 4)
        return { color: rhoColor(st[1]), weight: rank <= 3 ? 2 : 1.3, opacity: 0.4, dashArray: undefined }
      return {
        color: rank <= 2 ? '#5b6b86' : rank <= 4 ? '#43536e' : '#334259',
        weight: rank <= 2 ? 2.4 : rank <= 4 ? 1.7 : 1.1,
        opacity: 0.85,
        dashArray: undefined,
      }
    }
    const layer = layerRef.current
    if (layer) {
      layer.options.style = styleFn
      layer.setStyle(styleFn)
    }
  }, [view, mode, visible])

  return null
}

export function WaterwaysLayer({ geo, visible }: { geo: StaticGeo; visible: boolean }) {
  const map = useMap()
  const layerRef = useRef<L.GeoJSON | null>(null)
  useEffect(() => {
    const layer = L.geoJSON(geo.waterways, { interactive: false, style: HIDDEN }).addTo(map)
    layerRef.current = layer
    return () => {
      layer.remove()
    }
  }, [geo, map])
  useEffect(() => {
    layerRef.current?.setStyle((f) =>
      visible ? { color: '#0ea5e9', weight: f?.properties.kind === 'river' ? 3 : 1.4, opacity: 0.55 } : HIDDEN,
    )
  }, [visible])
  return null
}

/** Map-level click handling, fly-to requests, route framing and pick-mode cursor. */
export function MapController() {
  const map = useMap()
  const app = useApp()
  const latest = useLatest(app)

  useEffect(() => {
    const onClick = (e: L.LeafletMouseEvent) => {
      const a = latest.current
      if (a.pickMode && CLOSURE_PICKS.has(a.pickMode) && a.geo) {
        const sid = nearestRoad(map, a.geo, e.latlng, routeSegments(a))
        if (sid !== null) a.handleRoadClick(sid)
        return
      }
      a.handleMapClick({ lat: e.latlng.lat, lon: e.latlng.lng })
    }
    map.on('click', onClick)
    return () => {
      map.off('click', onClick)
    }
  }, [map, latest])

  useEffect(() => {
    if (app.focus) map.flyTo([app.focus.lat, app.focus.lon], app.focus.zoom ?? Math.max(map.getZoom(), 15), { duration: 0.8 })
  }, [app.focus, map])

  // frame a newly requested route (not on every recalculation)
  const { origin, destination } = app.routeReq
  const framed = useRef<string>('')
  useEffect(() => {
    const r = app.routeResult?.routes.find((x) => x.recommended) ?? app.routeResult?.routes[0]
    if (!r || !origin || !destination) return
    const key = `${origin.lat},${origin.lon}->${destination.lat},${destination.lon}`
    if (framed.current === key) return
    framed.current = key
    map.flyToBounds(L.latLngBounds(r.geometry), { padding: [60, 60], duration: 0.8 })
  }, [app.routeResult, origin, destination, map])

  useEffect(() => {
    const el = map.getContainer().parentElement
    if (!el) return
    el.classList.toggle('map-picking', app.pickMode !== null)
  }, [app.pickMode, map])

  return null
}
