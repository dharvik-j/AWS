import L from 'leaflet'
import { useMemo, useState } from 'react'
import { CircleMarker, MapContainer, Marker, Polyline, Popup, TileLayer, Tooltip } from 'react-leaflet'
import { useApp } from '../state/context'
import type { RouteOption } from '../types/api'
import { CATEGORY_LABEL, dateTimeIST, PROVENANCE_META, SHELTER_TYPE_LABEL, timeAgo } from '../utils/format'
import { historyIcon, pinIcon, pulseIcon, shelterIcon } from './icons'
import { MapOverlays } from './MapOverlays'
import { CLOSURE_PICKS, POINT_PICKS } from './geometry'
import { MapController, RoadsLayer, WaterwaysLayer, ZonesLayer } from './VectorLayers'

const ROUTE_STYLE: Record<RouteOption['role'], { color: string; dash?: string }> = {
  BALANCED: { color: '#22d3ee' },
  SHORTEST: { color: '#f59e0b', dash: '8 7' },
  LOWEST_DISRUPTION: { color: '#a5b4fc', dash: '2 6' },
}

// Mainland India and the regions on it; Leaflet picks the zoom that fits the screen.
const INDIA_VIEW: [[number, number], [number, number]] = [[8, 68.5], [34, 97]]
const INDIA_BOUNDS: [[number, number], [number, number]] = [[4.5, 64], [39.5, 100]]

/** National view: every operational region as a labelled marker; a selected base place as a pin. */
function RegionMarkers() {
  const app = useApp()
  return (
    <>
      {app.regions
        .filter((r) => r.id !== app.regionId)
        .map((r) => (
          <CircleMarker
            key={r.id}
            center={r.centre}
            radius={9}
            pathOptions={{ color: '#e0f2fe', weight: 2, fillColor: r.coverage === 'FULL' ? '#22d3ee' : '#fbbf24', fillOpacity: 0.9 }}
            eventHandlers={{ click: () => app.setRegion(r.id) }}
          >
            <Tooltip direction={r.centre[1] < 79 ? 'left' : 'right'} offset={[r.centre[1] < 79 ? -8 : 8, 0]} permanent={!app.regionId}>
              {r.city}
            </Tooltip>
          </CircleMarker>
        ))}
      {app.place && <Marker position={app.place.centre} icon={pinIcon('shelters')} interactive={false} />}
    </>
  )
}

export function FloodMap() {
  const app = useApp()
  const { meta, geo, view, layers } = app
  const [tileErrors, setTileErrors] = useState(0)
  // one shared canvas so Leaflet hit-tests zones, roads, routes and reports together
  const renderer = useMemo(() => L.canvas({ tolerance: 6 }), [])
  const picking = app.pickMode !== null && (POINT_PICKS.has(app.pickMode) || CLOSURE_PICKS.has(app.pickMode))

  const ranked = useMemo(() => new Map((app.shelterResult?.shelters ?? []).map((s) => [s.id, s.rank])), [app.shelterResult])
  const liveIncidents = app.incidents.filter((i) => i.status !== 'REJECTED')
  const simIncidents = app.isSim ? (app.sim?.simulatedIncidents ?? []) : []
  const routes = app.routeResult?.routes ?? []
  const ordered = [...routes].sort((a, b) => Number(a.id === app.selectedRoute) - Number(b.id === app.selectedRoute))


  return (
    <div className="relative h-full w-full">
      <MapContainer
        bounds={
          app.region
            ? [[app.region.bbox[0], app.region.bbox[1]], [app.region.bbox[2], app.region.bbox[3]]]
            : INDIA_VIEW
        }
        minZoom={3}
        maxZoom={18}
        maxBounds={INDIA_BOUNDS}
        maxBoundsViscosity={0.8}
        className="h-full w-full"
        zoomControl
        renderer={renderer}
      >
        <TileLayer
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · Elevation: Copernicus DEM via Open-Meteo'
          className="nv-basemap"
          maxZoom={19}
          eventHandlers={{ tileerror: () => setTileErrors((n) => n + 1), tileload: () => tileErrors && setTileErrors(0) }}
        />
        {geo && <ZonesLayer key={`zones-${app.regionId}`} geo={geo} view={view} visible={layers.zones} />}
        {geo && <WaterwaysLayer key={`water-${app.regionId}`} geo={geo} visible={layers.waterways} />}
        {geo && <RoadsLayer key={`roads-${app.regionId}`} geo={geo} view={view} visible={layers.roads} />}
        <RegionMarkers />
        <MapController />

        {layers.routes &&
          ordered.map((r) => {
            const st = ROUTE_STYLE[r.role]
            const sel = r.id === app.selectedRoute
            return [
              <Polyline
                key={`${r.id}-casing-${sel}-${picking}`}
                positions={r.geometry}
                pathOptions={{ color: '#020617', weight: sel ? 10 : 7, opacity: 0.7 }}
                interactive={false}
              />,
              <Polyline
                key={`${r.id}-line-${sel}-${picking}`}
                positions={r.geometry}
                interactive={!picking}
                pathOptions={{ color: st.color, weight: sel ? 6 : 4, opacity: sel ? 1 : 0.75, dashArray: st.dash, lineCap: 'round' }}
                eventHandlers={{ click: () => app.setSelectedRoute(r.id) }}
              >
                <Popup>
                  <b>{r.label}</b>
                  <br />
                  {r.etaMin} min · {(r.lengthM / 1000).toFixed(1)} km · {Math.round(r.exposure * 100)}% average flood risk
                </Popup>
              </Polyline>,
            ]
          })}

        {layers.history &&
          meta &&
          meta.history.spots.map((h) => (
            <Marker key={`${h.id}-${picking}`} position={[h.lat, h.lon]} icon={historyIcon()} interactive={!picking}>
              <Popup>
                <b>{h.name}</b>
                <div style={{ color: PROVENANCE_META.REFERENCE.color, fontSize: 11, margin: '2px 0 6px' }}>
                  Flooded here before, according to the news reports below. Location is approximate.
                </div>
                {h.sources.map((s) => (
                  <div key={s.url}>
                    <a href={s.url} target="_blank" rel="noreferrer noopener">
                      {s.title}
                    </a>
                  </div>
                ))}
              </Popup>
            </Marker>
          ))}

        {layers.shelters && <ShelterMarkers ranked={ranked} interactive={!picking} />}

        {layers.incidents &&
          liveIncidents.map((i) => {
            const prov = PROVENANCE_META[i.provenance.class]
            return (
              <CircleMarker
                key={`${i.id}-${picking}`}
                interactive={!picking}
                center={[i.lat, i.lon]}
                radius={4 + i.severity * 1.6}
                pathOptions={{
                  color: i.status === 'VERIFIED' ? '#ecfdf5' : prov.color,
                  weight: i.status === 'VERIFIED' ? 2 : 2.5,
                  fillColor: prov.color,
                  fillOpacity: i.status === 'VERIFIED' ? 0.95 : 0.55,
                  dashArray: i.provenance.class === 'SIMULATED' ? '3 3' : undefined,
                }}
              >
                <Popup>
                  <b>
                    {CATEGORY_LABEL[i.category] ?? i.category} · {i.severityLabel}
                  </b>
                  <div style={{ color: prov.color, fontSize: 11, margin: '2px 0 4px', fontWeight: 600 }}>
                    {i.provenance.class === 'SIMULATED' ? 'Demo data, not a real report' : { UNVERIFIED: 'Not yet checked', VERIFIED: 'Checked by a responder', REJECTED: 'Rejected' }[i.status]}
                  </div>
                  {i.description && <div>{i.description}</div>}
                  {i.evidence && (
                    <div style={{ marginTop: 6, fontSize: 11.5 }}>
                      <div>
                        Information confidence: <b>{i.evidence.confidence.level.toLowerCase()}</b>
                        {i.evidence.stale && <span style={{ color: '#fb7185' }}> · stale</span>}
                      </div>
                      {i.evidence.corroboration.reporters > 0 && (
                        <div>Backed by {i.evidence.corroboration.reporters} other {i.evidence.corroboration.reporters === 1 ? 'person' : 'people'} nearby</div>
                      )}
                      <div style={{ color: '#94a3b8' }}>
                        {i.evidence.segments.length ? `Linked to ${i.evidence.segments.length} road ${i.evidence.segments.length === 1 ? 'segment' : 'segments'}` : 'Not close enough to a mapped road to affect routes'}
                      </div>
                    </div>
                  )}
                  <div style={{ color: '#94a3b8', fontSize: 11, marginTop: 4 }}>
                    {dateTimeIST(i.createdAt)} ({timeAgo(i.createdAt)}) · zone {i.zoneId}
                  </div>
                </Popup>
              </CircleMarker>
            )
          })}

        {layers.incidents &&
          simIncidents.map((i) => (
            <CircleMarker
              key={`${i.id}-${picking}`}
              interactive={!picking}
              center={[i.lat, i.lon]}
              radius={4 + i.severity * 1.6}
              pathOptions={{ color: '#ddd6fe', weight: 2, dashArray: '3 3', fillColor: '#a78bfa', fillOpacity: 0.75 }}
            >
              <Popup>
                <b>Simulated report · {i.severityLabel}</b>
                <div style={{ color: '#a78bfa', fontSize: 11 }}>Part of your simulation, not a real report</div>
              </Popup>
            </CircleMarker>
          ))}

        {app.highlightIncident &&
          (() => {
            const i = app.incidents.find((x) => x.id === app.highlightIncident)
            return i ? <Marker position={[i.lat, i.lon]} icon={pulseIcon('#f59e0b')} interactive={false} /> : null
          })()}

        {app.routeReq.origin && <Marker position={[app.routeReq.origin.lat, app.routeReq.origin.lon]} icon={pinIcon('origin')} interactive={false} />}
        {app.routeReq.destination && (
          <Marker position={[app.routeReq.destination.lat, app.routeReq.destination.lon]} icon={pinIcon('destination')} interactive={false} />
        )}
        {app.reportLocation && app.tab === 'report' && (
          <Marker position={[app.reportLocation.lat, app.reportLocation.lon]} icon={pinIcon('report')} interactive={false} />
        )}
        {app.sheltersFrom && app.tab === 'shelters' && (
          <Marker position={[app.sheltersFrom.lat, app.sheltersFrom.lon]} icon={pinIcon('shelters')} interactive={false} />
        )}
      </MapContainer>
      <MapOverlays basemapDown={tileErrors > 8} />
    </div>
  )
}

// While picking a point on the map, markers let clicks through so the tap lands on the map underneath.
function ShelterMarkers({ ranked, interactive }: { ranked: Map<string, number | undefined>; interactive: boolean }) {
  const app = useApp()
  const all = app.geo?.shelters ?? []
  const hasRanking = ranked.size > 0
  return (
    <>
      {all.map((s) => (
        <Marker
          key={`${s.id}-${interactive}`}
          interactive={interactive}
          position={[s.lat, s.lon]}
          icon={shelterIcon(ranked.get(s.id), hasRanking && !ranked.has(s.id))}
          zIndexOffset={ranked.has(s.id) ? 500 : 0}
        >
          <Popup>
            <b>{s.name}</b>
            <div style={{ color: '#94a3b8', fontSize: 11 }}>{SHELTER_TYPE_LABEL[s.type] ?? s.type}</div>
            <div style={{ color: '#f59e0b', fontSize: 11, marginTop: 4, fontWeight: 600 }}>
              Candidate site from OpenStreetMap — not an official shelter
            </div>
            <div style={{ fontSize: 11, marginTop: 4 }}>Capacity and step-free access not known</div>
          </Popup>
        </Marker>
      ))}
    </>
  )
}
