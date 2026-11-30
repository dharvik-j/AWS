import { Crosshair, House, LocateFixed, Navigation } from 'lucide-react'
import { Button, Card, EmptyState, ErrorNote, Meter, ProvenanceBadge, SectionTitle, Skeleton } from '../../components/ui'
import { cx } from '../../utils/cx'
import { useApp } from '../../state/context'
import type { Shelter, ShelterResult } from '../../types/api'
import { km, plural, SHELTER_TYPE_LABEL } from '../../utils/format'

const EXCLUSION_TEXT: Record<string, string> = {
  FULL: 'reported full',
  CLOSED: 'closed',
  NO_UNBLOCKED_PATH: "can't be reached without crossing a closed or flooded road",
  SITE_CRITICAL: 'the site itself is in a Critical zone',
  NOT_ON_ROAD_NETWORK: 'not reachable on the mapped road network',
}

export function SheltersPanel() {
  const app = useApp()
  const locate = () =>
    navigator.geolocation?.getCurrentPosition((pos) => app.setSheltersFrom({ lat: pos.coords.latitude, lon: pos.coords.longitude }))

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-base font-semibold text-white">Nearby shelters</h2>
        <p className="mt-1 text-xs text-slate-400">
          Ranked by how long it takes to get there avoiding flooded roads, whether the site itself is in a risky zone, and what we know about it.
        </p>
      </div>
      <p className="rounded-lg border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-xs text-amber-100">
        <b>These are not official shelters.</b> They are schools, colleges and community centres from OpenStreetMap, used here to demonstrate ranking. Capacity and wheelchair access are unknown.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="secondary" onClick={locate}>
          <LocateFixed className="h-3.5 w-3.5" /> From my location
        </Button>
        <Button size="sm" variant={app.pickMode === 'shelters' ? 'primary' : 'secondary'} onClick={() => app.setPickMode(app.pickMode === 'shelters' ? null : 'shelters')}>
          <Crosshair className="h-3.5 w-3.5" /> Pick on map
        </Button>
        {app.routeReq.origin && (
          <Button size="sm" variant="secondary" onClick={() => app.setSheltersFrom(app.routeReq.origin)}>
            From route start
          </Button>
        )}
      </div>
      <label className="flex items-center gap-2 text-xs text-slate-300">
        <input type="checkbox" checked={app.stepFree} onChange={(e) => app.setStepFree(e.target.checked)} className="accent-cyan-400" />
        I need step-free access
      </label>
      <ShelterList result={app.shelterResult} loading={app.sheltersLoading} error={app.sheltersError} ready={!!app.sheltersFrom} />
    </div>
  )
}

export function ShelterList({ result, loading, error, ready }: { result: ShelterResult | null; loading: boolean; error: string | null; ready: boolean }) {
  const app = useApp()
  if (!ready)
    return (
      <EmptyState icon={<House className="h-6 w-6" />} title="Choose where to search from">
        Use your location, or tap a point on the map.
      </EmptyState>
    )
  if (error) return <ErrorNote>{error}</ErrorNote>
  if (!result)
    return (
      <div className="space-y-2">
        <Skeleton className="h-24" />
        <Skeleton className="h-24" />
      </div>
    )
  const routeTo = (s: Shelter) => {
    app.setRouteReq({ ...app.routeReq, origin: result.origin, destination: { lat: s.lat, lon: s.lon } })
    app.setTab('route')
  }
  return (
    <section className={cx('space-y-2', loading && 'opacity-60')} aria-busy={loading}>
      <SectionTitle right={<ProvenanceBadge cls={result.mode === 'SIMULATED' ? 'SIMULATED' : 'LIVE'} />}>Closest suitable sites</SectionTitle>
      {result.shelters.length === 0 && <ErrorNote>No site can be reached from here without crossing a closed or flooded road.</ErrorNote>}
      <ol className="space-y-2">
        {result.shelters.map((s) => (
          <li key={s.id}>
            <Card className={cx(s.rank === 1 && 'border-cyan-300/50')}>
              <div className="flex items-start gap-3">
                <span
                  className={cx(
                    'tabular flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-sm font-bold',
                    s.rank === 1 ? 'bg-cyan-400 text-ink-950' : 'bg-ink-700 text-slate-200',
                  )}
                >
                  {s.rank}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex items-start justify-between gap-2">
                    <button className="truncate text-left text-sm font-semibold text-white hover:underline" onClick={() => app.flyTo(s.lat, s.lon, 17)}>
                      {s.name}
                    </button>
                    <span className="tabular text-sm font-semibold text-cyan-200">{s.score}</span>
                  </div>
                  <div className="text-[11px] text-slate-500">
                    {SHELTER_TYPE_LABEL[s.type] ?? s.type} · {s.etaMin < 1 ? '< 1' : Math.round(s.etaMin)} min · {km(s.distanceM)}
                  </div>
                  <div className="mt-2">
                    <Meter value={s.score / 100} color="#22d3ee" label="Suitability score" />
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {s.demonstration && (
                      <span className="rounded border border-amber-400/50 px-1.5 py-px text-[11px] text-amber-200">Candidate site</span>
                    )}
                    <span className="rounded border border-line px-1.5 py-px text-[11px] text-slate-300">
                      {s.capacity == null ? 'Capacity unknown' : `${Math.max(0, s.capacity - (s.occupancy ?? 0))} free of ${s.capacity}`}
                    </span>
                    {s.provenance.class === 'SIMULATED' && <ProvenanceBadge cls="SIMULATED" />}
                  </div>
                  <ul className="mt-2 space-y-0.5 text-[11.5px] text-slate-400">
                    {s.reasons.map((r) => (
                      <li key={r}>· {r}</li>
                    ))}
                  </ul>
                  <Button size="sm" variant="secondary" className="mt-2" onClick={() => routeTo(s)}>
                    <Navigation className="h-3.5 w-3.5" /> Route here
                  </Button>
                </div>
              </div>
            </Card>
          </li>
        ))}
      </ol>
      {result.excluded.length > 0 && (
        <details className="text-xs text-slate-400">
          <summary className="cursor-pointer text-slate-300">{plural(result.excluded.length, 'nearby site')} left out</summary>
          <ul className="mt-1 space-y-0.5">
            {result.excluded.map((e) => (
              <li key={e.id}>
                {e.name} — {EXCLUSION_TEXT[e.reason] ?? e.reason}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  )
}
