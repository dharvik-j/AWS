import { ArrowLeft, CloudRain, ExternalLink, Info, MapPin, Mountain, Waves } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Card, EmptyState, ErrorNote, LevelBadge, ProvenanceBadge, SectionTitle, Skeleton } from '../../components/ui'
import { api } from '../../services/api'
import { useApp } from '../../state/context'
import type { Insights, Rain, ZoneRisk } from '../../types/api'
import { clockIST, LEVEL_COLOR, plural, timeAgo } from '../../utils/format'
import { IncidentFeed } from '../incidents/IncidentFeed'

const FACTOR_COLORS = { rain: '#22d3ee', terrain: '#60a5fa', history: '#94a3b8', reports: '#f59e0b' } as const
const FACTOR_LABELS = { rain: 'Rainfall', terrain: 'Low-lying ground', history: 'Flooded here before', reports: 'Reports from people' } as const

const OVERRIDE_TEXT: Record<string, string> = {
  VERIFIED_SEVERE_REPORT: 'a responder confirmed waist-deep water or worse',
  VERIFIED_KNEE_DEEP_REPORT: 'a responder confirmed knee-deep water',
  CORROBORATED_COMMUNITY_REPORTS: 'three or more separate people reported deep water',
}

export function OverviewPanel() {
  const app = useApp()
  const zone = app.view?.zones.find((z) => z.id === app.selectedZoneId)
  if (zone) return <ZoneDetail zone={zone} />
  return (
    <div className="space-y-4">
      {app.liveError && !app.isSim && <ErrorNote onRetry={app.refreshLive}>{app.liveError}</ErrorNote>}
      <SituationSummary />
      <RainCard rain={app.view?.rain} />
      <TopZones />
      <IncidentFeed />
    </div>
  )
}

/** Real figures only: computed by the backend from stored reports and the live risk state. */
function SituationSummary() {
  const app = useApp()
  const [data, setData] = useState<Insights | null>(null)
  const [failed, setFailed] = useState(false)
  const stamp = app.live?.generatedAt
  const region = app.regionId
  useEffect(() => {
    if (!region) return
    const ctrl = new AbortController()
    api
      .insights(region, ctrl.signal)
      .then((d) => {
        setData(d)
        setFailed(false)
      })
      .catch((e) => (e as Error).name !== 'AbortError' && setFailed(true))
    return () => ctrl.abort()
  }, [stamp, region])

  if (failed) return null
  if (!data) return <Skeleton className="h-28" />
  const r = data.reports
  const cells: [string, number | string, string?][] = [
    ['Awaiting a check', r.awaitingCheck, r.awaitingCheck ? 'text-amber-200' : undefined],
    ['Verified', r.verified],
    ['Closed roads', data.roads.closed, data.roads.closed ? 'text-rose-200' : undefined],
    ['Roads with reports', data.roads.withReports],
    ['Critical zones', data.zones.CRITICAL, data.zones.CRITICAL ? 'text-rose-200' : undefined],
    ['Stale reports', r.stale],
  ]
  return (
    <Card>
      <SectionTitle right={<ProvenanceBadge cls="LIVE" />}>Right now</SectionTitle>
      <dl className="grid grid-cols-3 gap-2">
        {cells.map(([label, value, tone]) => (
          <div key={label} className="rounded-md bg-ink-800 px-2 py-1.5">
            <dd className={`tabular text-base font-semibold ${tone ?? 'text-white'}`}>{value}</dd>
            <dt className="text-[10.5px] leading-tight text-slate-400">{label}</dt>
          </div>
        ))}
      </dl>
      <p className="mt-2 text-[11px] text-slate-500">
        Real reports from the last 48 hours.
        {data.operations.medianMinutesToReview !== null && ` Median time to review: ${data.operations.medianMinutesToReview} min.`}
        {r.usableLocationPct !== null && ` ${r.usableLocationPct}% placed on a mapped road.`}
        {r.demoReports > 0 && ` The ${r.demoReports} demo reports on the map are not counted here, though they do affect zone levels.`}
        {app.isSim && ' The simulation is not included here.'}
      </p>
    </Card>
  )
}

export function RainCard({ rain }: { rain?: Rain }) {
  if (!rain) return <Skeleton className="h-24" />
  const unavailable = rain.state === 'UNAVAILABLE'
  return (
    <Card>
      <SectionTitle icon={<CloudRain className="h-3.5 w-3.5" />} right={<ProvenanceBadge prov={rain.provenance} />}>
        Rainfall
      </SectionTitle>
      {unavailable ? (
        <p className="text-sm text-slate-300">
          Live rainfall couldn't be loaded. Zone scores use terrain, past flooding and reports only until it's back.
        </p>
      ) : (
        <div className="grid grid-cols-3 gap-2 text-center">
          <Stat value={rain.intensityMmHr} unit="mm/h" label="last hour" />
          <Stat value={rain.last3hMm} unit="mm" label="last 3 h" />
          <Stat value={rain.last24hMm} unit="mm" label="last 24 h" />
        </div>
      )}
      <p className="mt-2 text-[11px] text-slate-500">
        {rain.state === 'SIMULATED'
          ? 'Set in the simulator — not observed rainfall.'
          : `Open-Meteo forecast model, hour ending ${clockIST(rain.provenance.observedAt)}. One value covers the whole area, so it can't show street-level differences.`}
      </p>
    </Card>
  )
}

function Stat({ value, unit, label }: { value: number | null; unit: string; label: string }) {
  return (
    <div className="rounded-lg bg-ink-800 py-2">
      <div className="tabular text-lg font-semibold text-white">
        {value ?? '—'}
        <span className="ml-0.5 text-[11px] font-normal text-slate-400">{unit}</span>
      </div>
      <div className="text-[10.5px] text-slate-500">{label}</div>
    </div>
  )
}

function TopZones() {
  const app = useApp()
  if (!app.view)
    return (
      <div className="space-y-2">
        <Skeleton className="h-5 w-40" />
        <Skeleton className="h-14" />
        <Skeleton className="h-14" />
      </div>
    )
  const top = [...app.view.zones].sort((a, b) => b.score - a.score).slice(0, 5)
  return (
    <section>
      <SectionTitle icon={<MapPin className="h-3.5 w-3.5" />}>Zones to watch</SectionTitle>
      {top[0].score === 0 ? (
        <EmptyState icon={<Waves className="h-6 w-6" />} title="Nothing flagged right now">
          It isn't raining and there are no reports, so every zone is at 0. Open Simulate to see how a heavy storm would play out.
        </EmptyState>
      ) : (
        <ul className="space-y-1.5">
          {top.map((z) => (
            <li key={z.id}>
              <button
                onClick={() => app.setSelectedZoneId(z.id)}
                className="flex w-full items-center gap-3 rounded-lg border border-line bg-ink-850 px-3 py-2 text-left transition-colors hover:border-ink-600 hover:bg-ink-800"
              >
                <span className="tabular w-9 text-lg font-bold" style={{ color: LEVEL_COLOR[z.level] }}>
                  {z.score}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm text-slate-100">{z.name}</span>
                  <span className="text-[11px] text-slate-500">
                    {z.id} · {plural(z.incidents.verified + z.incidents.unverified, 'report')}
                  </span>
                </span>
                <LevelBadge level={z.level} />
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 flex gap-1.5 text-[11px] text-slate-500">
        <Info className="mt-px h-3 w-3 shrink-0" aria-hidden /> {app.view.indexNote}
      </p>
    </section>
  )
}

export function ScoreBreakdown({ zone }: { zone: ZoneRisk }) {
  const parts = (Object.keys(FACTOR_COLORS) as (keyof typeof FACTOR_COLORS)[]).map((k) => ({ k, v: zone.breakdown[k] }))
  return (
    <div>
      <div className="flex h-3 overflow-hidden rounded-full bg-ink-700" aria-label="Score breakdown">
        {parts.map((p) => (
          <div key={p.k} style={{ width: `${p.v}%`, background: FACTOR_COLORS[p.k] }} title={`${FACTOR_LABELS[p.k]}: ${p.v}`} />
        ))}
      </div>
      <ul className="mt-2.5 space-y-1.5 text-xs">
        {parts.map((p) => (
          <li key={p.k} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ background: FACTOR_COLORS[p.k] }} />
            <span className="flex-1 text-slate-300">{FACTOR_LABELS[p.k]}</span>
            <span className="tabular font-semibold text-slate-100">+{p.v.toFixed(1)}</span>
          </li>
        ))}
        {zone.override && (
          <li className="flex items-center gap-2 text-rose-300">
            <span className="h-2.5 w-2.5 rounded-sm bg-rose-400" />
            <span className="flex-1">Raised to {zone.score}: {OVERRIDE_TEXT[zone.override] ?? zone.override}</span>
            <span className="tabular font-semibold">≥ {zone.score}</span>
          </li>
        )}
      </ul>
    </div>
  )
}

function ZoneDetail({ zone }: { zone: ZoneRisk }) {
  const app = useApp()
  const incidents = app.incidents.filter((i) => i.zoneId === zone.id)
  const spots = app.meta?.history.spots.filter((s) => zone.history.spots.includes(s.id)) ?? []
  const rain = app.view?.rain
  return (
    <div className="space-y-4">
      <button onClick={() => app.setSelectedZoneId(null)} className="inline-flex items-center gap-1 text-xs text-cyan-300 hover:underline">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to overview
      </button>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-white">{zone.name}</h2>
          <p className="text-xs text-slate-500">
            Zone {zone.id} · updated {clockIST(app.view?.generatedAt)}
          </p>
        </div>
        <div className="text-right">
          <div className="tabular text-4xl font-bold leading-none" style={{ color: LEVEL_COLOR[zone.level] }}>
            {zone.score}
          </div>
          <div className="mt-1">
            <LevelBadge level={zone.level} />
          </div>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <ProvenanceBadge prov={zone.provenance} />
        <span className="text-[11px] text-slate-400">
          Confidence: <b className="text-slate-200">{zone.confidence.level}</b>
        </span>
      </div>

      <Card>
        <SectionTitle>Why this score</SectionTitle>
        <ScoreBreakdown zone={zone} />
        <ul className="mt-3 list-disc space-y-0.5 pl-4 text-[11.5px] text-slate-400">
          {zone.confidence.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      </Card>

      <div className="grid grid-cols-2 gap-2 text-xs">
        <Fact icon={<CloudRain className="h-3.5 w-3.5" />} label="Rain now" value={rain?.intensityMmHr != null ? `${rain.intensityMmHr} mm/h` : 'Unavailable'} />
        <Fact icon={<Mountain className="h-3.5 w-3.5" />} label="Mean elevation" value={`${zone.terrain.elevMeanM} m`} />
        <Fact
          icon={<Mountain className="h-3.5 w-3.5" />}
          label="Height vs. nearby zones"
          value={`${zone.terrain.relativeElevationM > 0 ? '+' : ''}${zone.terrain.relativeElevationM} m`}
        />
        <Fact icon={<Waves className="h-3.5 w-3.5" />} label="Nearest nala / river" value={`${zone.terrain.waterDistM} m`} />
      </div>

      {spots.length > 0 && (
        <Card>
          <SectionTitle right={<ProvenanceBadge cls="REFERENCE" />}>Has flooded before</SectionTitle>
          {spots.map((s) => (
            <div key={s.id} className="mb-2 text-xs">
              <div className="font-medium text-slate-200">{s.name}</div>
              {s.sources.map((src) => (
                <a key={src.url} href={src.url} target="_blank" rel="noreferrer noopener" className="mt-0.5 flex items-start gap-1 text-cyan-300 hover:underline">
                  <ExternalLink className="mt-0.5 h-3 w-3 shrink-0" /> {src.title}
                </a>
              ))}
            </div>
          ))}
        </Card>
      )}

      <section>
        <SectionTitle>Reports here, last 48 hours</SectionTitle>
        {incidents.length === 0 ? (
          <p className="text-xs text-slate-500">Nobody has reported waterlogging in this zone.</p>
        ) : (
          <ul className="space-y-1.5">
            {incidents.map((i) => (
              <li key={i.id} className="flex items-center justify-between rounded-lg bg-ink-850 px-3 py-2 text-xs">
                <span className="text-slate-200">{i.severityLabel}</span>
                <span className="flex items-center gap-2 text-slate-500">
                  {timeAgo(i.createdAt)} <ProvenanceBadge prov={i.provenance} compact />
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

function Fact({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line bg-ink-850 px-3 py-2">
      <div className="flex items-center gap-1.5 text-[11px] text-slate-500">
        {icon}
        {label}
      </div>
      <div className="tabular mt-0.5 text-sm font-semibold text-slate-100">{value}</div>
    </div>
  )
}
