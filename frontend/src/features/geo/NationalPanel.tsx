import { CloudRain, Map as MapIcon, Radio } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Card, EmptyState, ProvenanceBadge, SectionTitle, Skeleton } from '../../components/ui'
import { api } from '../../services/api'
import { useApp } from '../../state/context'
import type { CoverageClass, Incident, PointWeather } from '../../types/api'
import { cx } from '../../utils/cx'
import { CATEGORY_LABEL, clockIST, timeAgo } from '../../utils/format'

const COVERAGE_STYLE: Record<CoverageClass, { label: string; className: string; text: string }> = {
  FULL: { label: 'Full', className: 'border-emerald-400/50 text-emerald-200', text: 'Roads, risk zones, cited flood history and candidate shelters' },
  PARTIAL: { label: 'Partial', className: 'border-amber-400/50 text-amber-200', text: 'Roads and risk zones; some inputs missing' },
  BASE_MAP_ONLY: { label: 'Base map only', className: 'border-line text-slate-300', text: 'Map, live rainfall and reports; no flood intelligence yet' },
  DEMONSTRATION: { label: 'Demonstration', className: 'border-violet-400/50 text-violet-200', text: 'Simulated data only' },
  UNAVAILABLE: { label: 'Unavailable', className: 'border-rose-400/50 text-rose-200', text: 'Data could not be loaded' },
}

export function CoverageTag({ cls }: { cls: CoverageClass }) {
  const s = COVERAGE_STYLE[cls]
  return <span className={cx('rounded border px-1.5 py-px text-[11px]', s.className)}>{s.label}</span>
}

/** Shown when no operational region is selected: what NIVARA covers across India, or what it knows about one place. */
export function NationalPanel() {
  const app = useApp()
  if (app.place) return <PlacePanel />
  const n = app.national
  if (!n) return <Skeleton className="h-40" />
  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-base font-semibold text-white">Flood intelligence for Indian cities</h2>
        <p className="mt-1 text-xs text-slate-400">
          Search any place in India to see live rainfall and reports there. Full flood intelligence — risk zones, road conditions, routes and shelters — is available in the regions below.
        </p>
      </div>
      <Card>
        <SectionTitle icon={<MapIcon className="h-3.5 w-3.5" />}>Regions with flood intelligence</SectionTitle>
        <ul className="space-y-1.5">
          {n.operational.regions.map((r) => (
            <li key={r.id}>
              <button onClick={() => app.setRegion(r.id)} className="w-full rounded-md border border-line bg-ink-800 px-3 py-2 text-left hover:border-ink-600">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-medium text-white">{r.city}</span>
                  <CoverageTag cls={r.coverage} />
                </div>
                <div className="truncate text-[11px] text-slate-400">{r.name.split('—')[1]?.trim() ?? r.name} · {r.stateName}</div>
                <div className="text-[11px] text-slate-500">
                  {(r.layers.roads as { segments?: number }).segments?.toLocaleString('en-IN')} road segments
                  {r.missing.length > 0 && ` · missing: ${r.missing.join(', ')}`}
                </div>
              </button>
            </li>
          ))}
        </ul>
      </Card>
      <Card>
        <SectionTitle>Across India</SectionTitle>
        <dl className="grid grid-cols-3 gap-2 text-center">
          {[
            ['States & UTs', n.geographic.statesAndUTs],
            ['Districts', n.geographic.districts],
            ['Cities', n.geographic.cities],
          ].map(([k, v]) => (
            <div key={k} className="rounded-md bg-ink-800 py-1.5">
              <dd className="tabular text-base font-semibold text-white">{Number(v).toLocaleString('en-IN')}</dd>
              <dt className="text-[10.5px] text-slate-400">{k}</dt>
            </div>
          ))}
        </dl>
        <p className="mt-2 text-[11px] text-slate-500">
          Registered for search, live rainfall and reports. {n.geographic.boundaries} Coverage labels describe what data NIVARA has, not whether a place is safe.
        </p>
      </Card>
    </div>
  )
}

function PlacePanel() {
  const app = useApp()
  const place = app.place!
  const [rain, setRain] = useState<PointWeather | null>(null)
  const [reports, setReports] = useState<Incident[] | null>(null)
  const regionId = place.coverage?.regionId

  useEffect(() => {
    const ctrl = new AbortController()
    api.weather({ lat: place.centre[0], lon: place.centre[1] }, ctrl.signal).then(setRain).catch(() => undefined)
    return () => ctrl.abort()
  }, [place.centre])
  useEffect(() => {
    if (!regionId) return
    api.regionIncidents(regionId).then((r) => setReports(r.incidents)).catch(() => setReports([]))
  }, [regionId, app.lastUpdated])

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-white">{place.coverage?.kind === 'base' ? place.coverage.name : place.name}</h2>
          {place.state && <p className="text-xs text-slate-400">{place.state}</p>}
        </div>
        <CoverageTag cls="BASE_MAP_ONLY" />
      </div>
      <p className="rounded-md border border-line bg-ink-800 px-3 py-2 text-xs text-slate-300">
        NIVARA doesn't have a road network for this area yet, so there are no risk zones, road conditions, routes or shelters here. You can still see live rainfall and report flooding — reports are recorded and shown on the map.
      </p>
      <Card>
        <SectionTitle icon={<CloudRain className="h-3.5 w-3.5" />} right={rain && <ProvenanceBadge prov={rain.provenance} />}>Rainfall here</SectionTitle>
        {!rain ? (
          <Skeleton className="h-10" />
        ) : rain.state === 'UNAVAILABLE' ? (
          <p className="text-xs text-slate-400">Live rainfall couldn't be loaded for this point.</p>
        ) : (
          <>
            <div className="tabular text-sm text-white">
              {rain.intensityMmHr} mm/h now · {rain.last24hMm} mm in 24 h
            </div>
            <div className="text-[11px] text-slate-500">Open-Meteo forecast model, hour ending {clockIST(rain.provenance.observedAt)}</div>
          </>
        )}
      </Card>
      <section>
        <SectionTitle icon={<Radio className="h-3.5 w-3.5" />}>Reports near here</SectionTitle>
        {reports === null ? (
          <Skeleton className="h-10" />
        ) : reports.length === 0 ? (
          <EmptyState icon={<Radio className="h-6 w-6" />} title="No reports in the last 48 hours">Seeing water on a road? Use the Report tab.</EmptyState>
        ) : (
          <ul className="space-y-1.5">
            {reports.map((i) => (
              <li key={i.id} className="rounded-md bg-ink-850 px-3 py-2 text-xs">
                <div className="text-slate-100">{CATEGORY_LABEL[i.category] ?? i.category} · {i.severityLabel}</div>
                <div className="text-[11px] text-slate-500">{timeAgo(i.createdAt)} · <ProvenanceBadge prov={i.provenance} compact /></div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
