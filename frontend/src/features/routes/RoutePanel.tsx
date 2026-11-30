import { ArrowDownUp, Car, Crosshair, Footprints, LocateFixed, Navigation, Route as RouteIcon, X } from 'lucide-react'
import { Button, Card, EmptyState, ErrorNote, Meter, ProvenanceBadge, SectionTitle, Segmented, Skeleton } from '../../components/ui'
import { cx } from '../../utils/cx'
import { useApp } from '../../state/context'
import type { LatLon, Place, RouteOption, RouteResult } from '../../types/api'
import { km, plural } from '../../utils/format'

const ROLE_COLOR: Record<RouteOption['role'], string> = {
  BALANCED: '#22d3ee',
  SHORTEST: '#f59e0b',
  LOWEST_DISRUPTION: '#a5b4fc',
}

export function RoutePanel() {
  const app = useApp()
  const { routeReq, setRouteReq } = app
  const stations = uniquePlaces(app.meta?.places.stations ?? [])

  const setPoint = (key: 'origin' | 'destination', p: LatLon | null) => setRouteReq({ ...routeReq, [key]: p })
  const locate = () =>
    navigator.geolocation?.getCurrentPosition((pos) => setPoint('origin', { lat: pos.coords.latitude, lon: pos.coords.longitude }))

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-base font-semibold text-white">Plan a route</h2>
        <p className="mt-1 text-xs text-slate-400">
          Avoids closed roads and confirmed deep water, and will take a slightly longer way to stay off roads likely to be flooded.
        </p>
      </div>

      <Segmented
        label="Travel mode"
        value={routeReq.mode}
        onChange={(mode) => setRouteReq({ ...routeReq, mode })}
        options={[
          { value: 'walk', label: <><Footprints className="h-3.5 w-3.5" /> Walk</> },
          { value: 'drive', label: <><Car className="h-3.5 w-3.5" /> Drive</> },
        ]}
      />

      <Card className="space-y-3">
        <PointField
          label="Start"
          color="#22d3ee"
          value={routeReq.origin}
          picking={app.pickMode === 'origin'}
          onPick={() => app.setPickMode(app.pickMode === 'origin' ? null : 'origin')}
          onClear={() => setPoint('origin', null)}
          places={stations}
          onPlace={(p) => setPoint('origin', p)}
          extra={
            <button onClick={locate} className="inline-flex items-center gap-1 text-[11px] text-cyan-300 hover:underline">
              <LocateFixed className="h-3 w-3" /> My location
            </button>
          }
        />
        <div className="flex justify-center">
          <button
            onClick={() => setRouteReq({ ...routeReq, origin: routeReq.destination, destination: routeReq.origin })}
            className="rounded-full border border-line p-1 text-slate-400 hover:text-white"
            aria-label="Swap start and destination"
          >
            <ArrowDownUp className="h-3.5 w-3.5" />
          </button>
        </div>
        <PointField
          label="Destination"
          color="#f8fafc"
          value={routeReq.destination}
          picking={app.pickMode === 'destination'}
          onPick={() => app.setPickMode(app.pickMode === 'destination' ? null : 'destination')}
          onClear={() => setPoint('destination', null)}
          places={stations}
          onPlace={(p) => setPoint('destination', p)}
        />
      </Card>

      {app.isSim && (
        <p className="rounded-lg border border-dashed border-violet-400/50 bg-violet-500/10 px-3 py-2 text-xs text-violet-200">
          You're in a simulation, so this route uses the simulated rain and closures. Close a road from the Simulate tab and the route updates.
        </p>
      )}

      <RouteResults result={app.routeResult} loading={app.routeLoading} error={app.routeError} ready={!!(routeReq.origin && routeReq.destination)} />
    </div>
  )
}

function uniquePlaces(places: Place[]): Place[] {
  const seen = new Set<string>()
  return places.filter((p) => !seen.has(p.name) && seen.add(p.name)).sort((a, b) => a.name.localeCompare(b.name))
}

function PointField(props: {
  label: string
  color: string
  value: LatLon | null
  picking: boolean
  onPick: () => void
  onClear: () => void
  places: Place[]
  onPlace: (p: LatLon) => void
  extra?: React.ReactNode
}) {
  const id = `pt-${props.label}`
  return (
    <div>
      <div className="mb-1 flex items-center justify-between">
        <label htmlFor={id} className="flex items-center gap-1.5 text-xs font-medium text-slate-300">
          <span className="h-2.5 w-2.5 rounded-full" style={{ background: props.color }} /> {props.label}
        </label>
        {props.extra}
      </div>
      <div className="flex gap-1.5">
        <select
          id={id}
          className="min-w-0 flex-1 rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-xs text-slate-200 focus:border-cyan-400 focus:outline-none"
          value=""
          onChange={(e) => {
            const p = props.places.find((x) => x.name === e.target.value)
            if (p) props.onPlace({ lat: p.lat, lon: p.lon })
          }}
        >
          <option value="">{props.value ? `${props.value.lat.toFixed(4)}, ${props.value.lon.toFixed(4)}` : 'Choose a station…'}</option>
          {props.places.map((p) => (
            <option key={p.name} value={p.name}>
              {p.name}
            </option>
          ))}
        </select>
        <Button size="sm" variant={props.picking ? 'primary' : 'secondary'} onClick={props.onPick} aria-label={`Pick ${props.label} on map`}>
          <Crosshair className="h-3.5 w-3.5" />
        </Button>
        {props.value && (
          <Button size="sm" variant="ghost" onClick={props.onClear} aria-label={`Clear ${props.label}`}>
            <X className="h-3.5 w-3.5" />
          </Button>
        )}
      </div>
    </div>
  )
}

const INFO_STYLE: Record<RouteOption['information']['level'], string> = {
  INCOMPLETE: 'bg-rose-500/10 text-rose-200',
  REPORTED_DISRUPTION: 'bg-amber-400/10 text-amber-200',
  UNVERIFIED_RISK: 'bg-ink-700 text-slate-300',
  LOWER_REPORTED_DISRUPTION: 'bg-ink-700 text-slate-300',
}

/** Measured gain and cost of the recommendation against the shortest route. */
function TradeOff({ result }: { result: RouteResult }) {
  const c = result.comparison
  if (c.extraDistanceM === undefined) return null
  const rows: [string, string][] = [
    ['Extra distance', c.extraDistanceM >= 0 ? `+${km(c.extraDistanceM)}` : `−${km(-c.extraDistanceM)}`],
    ['Extra time', `${(c.extraTimeMin ?? 0) >= 0 ? '+' : ''}${c.extraTimeMin} min`],
    ['Deep-water stretches avoided', String(c.deepWaterStretchesAvoided ?? 0)],
    ['Reported stretches avoided', String(c.reportedStretchesAvoided ?? 0)],
    ['Road closures avoided', String(c.closuresAvoided ?? 0)],
    ['High-risk road avoided', km(c.highRiskAvoidedM ?? 0)],
  ]
  return (
    <Card>
      <SectionTitle>Recommended vs. shortest</SectionTitle>
      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
        {rows.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-slate-400">{k}</dt>
            <dd className="tabular text-right text-slate-100">{v}</dd>
          </div>
        ))}
      </dl>
    </Card>
  )
}

export function RouteResults({ result, loading, error, ready }: { result: RouteResult | null; loading: boolean; error: string | null; ready: boolean }) {
  const app = useApp()
  if (!ready)
    return (
      <EmptyState icon={<RouteIcon className="h-6 w-6" />} title="Choose a start and destination">
        Choose stations from the lists, or tap two points on the map.
      </EmptyState>
    )
  if (error) return <ErrorNote>{error}</ErrorNote>
  if (!result)
    return (
      <div className="space-y-2">
        <Skeleton className="h-20" />
        <Skeleton className="h-20" />
      </div>
    )
  return (
    <section className={cx('space-y-3 transition-opacity', loading && 'opacity-60')} aria-busy={loading}>
      <SectionTitle icon={<Navigation className="h-3.5 w-3.5" />} right={<ProvenanceBadge cls={result.mode === 'SIMULATED' ? 'SIMULATED' : 'LIVE'} />}>
        Options
      </SectionTitle>
      {result.flags.includes('ALL_PATHS_BLOCKED') && (
        <ErrorNote>Every route we know of crosses road where a responder has confirmed deep water. The one shown ignores that — don't follow it without checking conditions first.</ErrorNote>
      )}
      {result.flags.includes('NO_PATH') && <ErrorNote>The current road closures cut these two points off from each other.</ErrorNote>}
      <ul className="space-y-2">
        {result.routes.map((r) => (
          <li key={r.id}>
            <button
              onClick={() => app.setSelectedRoute(r.id)}
              aria-pressed={app.selectedRoute === r.id}
              className={cx(
                'w-full rounded-xl border p-3 text-left transition-colors',
                app.selectedRoute === r.id ? 'border-cyan-300/70 bg-ink-800' : 'border-line bg-ink-850 hover:border-ink-600',
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-2 text-sm font-semibold text-white">
                  <span className="h-1.5 w-5 rounded-full" style={{ background: ROLE_COLOR[r.role] }} />
                  {r.label}
                </span>
                <span className="tabular text-sm font-semibold text-white">{r.etaMin} min</span>
              </div>
              <div className="tabular mt-1 text-[11.5px] text-slate-400">
                {km(r.lengthM)}
                {r.via.length > 0 && ` · via ${r.via.slice(0, 2).join(', ')}`}
              </div>
              <div className="mt-2 flex items-center gap-2 text-[11px] text-slate-400">
                <span className="w-24 shrink-0">Flood exposure</span>
                <Meter value={r.exposure} color={r.exposure >= 0.5 ? '#f97316' : r.exposure >= 0.25 ? '#facc15' : '#22d3ee'} label="Flood exposure" />
                <span className="tabular w-9 text-right text-slate-200">{Math.round(r.exposure * 100)}%</span>
              </div>
              <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-slate-400">
                <span>On high-risk roads: <b className="text-slate-200">{km(r.highRiskM)}</b></span>
                {r.underpasses > 0 && <span>Underpasses: <b className="text-slate-200">{r.underpasses}</b></span>}
                {r.floodBlockedSegments > 0 && <span className="text-rose-300">Goes through {plural(r.floodBlockedSegments, 'stretch', 'stretches')} with confirmed deep water</span>}
                {r.evidence.unverifiedReportSegments > 0 && (
                  <span className="text-amber-300">{plural(r.evidence.unverifiedReportSegments, 'stretch', 'stretches')} with unchecked reports</span>
                )}
              </div>
              <p className={cx('mt-2 rounded px-2 py-1 text-[11px]', INFO_STYLE[r.information.level])}>{r.information.text}</p>
            </button>
          </li>
        ))}
      </ul>
      <TradeOff result={result} />
      <Card>
        <SectionTitle>Why we suggest this one</SectionTitle>
        <ul className="space-y-1.5 text-xs text-slate-300">
          {result.explanation.map((line, i) => (
            <li key={i} className={cx('flex gap-2', i === result.explanation.length - 1 && 'text-slate-500')}>
              <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-cyan-400" />
              {line}
            </li>
          ))}
        </ul>
      </Card>
    </section>
  )
}
