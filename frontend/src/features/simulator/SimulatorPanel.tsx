import { ArrowRight, CloudRain, Construction, FlaskConical, Loader2, Power, RotateCcw, Trash2 } from 'lucide-react'
import { Button, Card, cx, ErrorNote, SectionTitle, Segmented } from '../../components/ui'
import { DEFAULT_SCENARIO, useApp } from '../../state/AppState'
import type { Level, Scenario, Summary } from '../../types/api'
import { LEVEL_COLOR, LEVEL_LABEL } from '../../utils/format'

const PRESETS = [
  { label: 'Light shower', intensity: 5, acc: 20 },
  { label: 'Heavy rain', intensity: 40, acc: 120 },
  { label: 'Very heavy', intensity: 75, acc: 220 },
  { label: 'Extreme', intensity: 120, acc: 400 },
]

export function SimulatorPanel() {
  const app = useApp()
  const s = app.scenario
  if (!s) {
    return (
      <div className="space-y-4">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold text-white">
            <FlaskConical className="h-4 w-4 text-violet-300" /> Flood scenario simulator
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            Change rainfall, ground reports and road closures and watch zone risk, affected roads, routes and shelter rankings recompute with the same engine used for live data. Nothing you simulate is saved or shown to other users.
          </p>
        </div>
        <Button onClick={() => app.setScenario({ ...DEFAULT_SCENARIO })} className="w-full bg-violet-400 hover:bg-violet-300">
          <Power className="h-4 w-4" /> Start simulation
        </Button>
      </div>
    )
  }
  const update = (patch: Partial<Scenario>) => app.setScenario({ ...s, ...patch })
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-base font-semibold text-white">
          <FlaskConical className="h-4 w-4 text-violet-300" /> Scenario
          {app.simLoading && <Loader2 className="h-3.5 w-3.5 animate-spin text-violet-300" aria-label="Recalculating" />}
        </h2>
        <span className="rounded-md border border-dashed border-violet-400/60 bg-violet-500/15 px-2 py-0.5 text-[10.5px] font-bold uppercase tracking-wider text-violet-200">
          Simulated
        </span>
      </div>
      {app.simError && <ErrorNote>{app.simError}</ErrorNote>}

      <ScenarioControls scenario={s} onChange={update} />

      <Card>
        <SectionTitle icon={<Construction className="h-3.5 w-3.5" />}>Road closures ({s.closures.length})</SectionTitle>
        <Button
          size="sm"
          variant={app.pickMode === 'simClosure' ? 'primary' : 'secondary'}
          onClick={() => app.setPickMode(app.pickMode === 'simClosure' ? null : 'simClosure')}
          className="w-full"
        >
          {app.pickMode === 'simClosure' ? 'Done closing roads' : 'Close roads on the map'}
        </Button>
        {s.closures.length > 0 && (
          <ul className="mt-2 space-y-1">
            {s.closures.map((id) => (
              <li key={id} className="flex items-center justify-between rounded-md bg-ink-800 px-2 py-1 text-xs">
                <span className="truncate text-slate-300">
                  {roadName(app.geo?.roads.features, id)} <span className="text-slate-500">#{id}</span>
                </span>
                <button onClick={() => update({ closures: s.closures.filter((c) => c !== id) })} aria-label={`Reopen segment ${id}`} className="text-slate-400 hover:text-rose-300">
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-2 text-[11px] text-slate-500">Tip: plan a route first, then close a road on it to watch the engine reroute.</p>
      </Card>

      {app.sim && <Comparison live={app.sim.comparison.live} sim={app.sim.comparison.simulated} />}

      <div className="flex gap-2">
        <Button variant="secondary" className="flex-1" onClick={() => app.setScenario({ ...DEFAULT_SCENARIO })}>
          <RotateCcw className="h-4 w-4" /> Reset scenario
        </Button>
        <Button
          variant="danger"
          className="flex-1"
          onClick={() => {
            app.setScenario(null)
            if (app.pickMode === 'simClosure') app.setPickMode(null)
          }}
        >
          <Power className="h-4 w-4" /> Exit to live
        </Button>
      </div>
    </div>
  )
}

function roadName(features: { id: number; properties: { name: string; hw: string } }[] | undefined, id: number) {
  const f = features?.find((x) => x.id === id)
  return f ? f.properties.name || `Unnamed ${f.properties.hw}` : 'Road segment'
}

export function ScenarioControls({ scenario: s, onChange }: { scenario: Scenario; onChange: (p: Partial<Scenario>) => void }) {
  return (
    <Card className="space-y-4">
      <div>
        <SectionTitle icon={<CloudRain className="h-3.5 w-3.5" />}>Rainfall</SectionTitle>
        <div className="mb-3 flex flex-wrap gap-1.5">
          {PRESETS.map((p) => (
            <button
              key={p.label}
              onClick={() => onChange({ rainfall: { intensityMmHr: p.intensity, accumulated24hMm: p.acc } })}
              className={cx(
                'rounded-full border px-2.5 py-1 text-[11px] transition-colors',
                s.rainfall.intensityMmHr === p.intensity ? 'border-violet-300 bg-violet-500/15 text-violet-100' : 'border-line text-slate-300 hover:border-ink-600',
              )}
            >
              {p.label}
            </button>
          ))}
        </div>
        <Slider
          id="sim-intensity"
          label="Intensity"
          unit="mm/h"
          min={0}
          max={150}
          value={s.rainfall.intensityMmHr}
          onChange={(v) => onChange({ rainfall: { ...s.rainfall, intensityMmHr: v } })}
        />
        <Slider
          id="sim-acc"
          label="24-hour accumulation"
          unit="mm"
          min={0}
          max={500}
          step={5}
          value={s.rainfall.accumulated24hMm}
          onChange={(v) => onChange({ rainfall: { ...s.rainfall, accumulated24hMm: v } })}
        />
        <p className="text-[10.5px] text-slate-500">Reference: IMD classifies 204.5 mm or more in 24 h as extremely heavy rainfall.</p>
      </div>
      <div>
        <SectionTitle>Simulated waterlogging reports</SectionTitle>
        <Slider
          id="sim-count"
          label="Number of reports"
          unit=""
          min={0}
          max={20}
          value={s.incidents.count}
          onChange={(v) => onChange({ incidents: { ...s.incidents, count: v } })}
        />
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs text-slate-400">Depth</span>
          <Segmented
            label="Simulated report depth"
            value={String(s.incidents.severity)}
            onChange={(v) => onChange({ incidents: { ...s.incidents, severity: Number(v) } })}
            options={[
              { value: '1', label: 'Ankle' },
              { value: '2', label: 'Knee' },
              { value: '3', label: 'Waist' },
              { value: '4', label: 'Above' },
            ]}
          />
        </div>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs text-slate-400">Treat as</span>
          <Segmented
            label="Simulated report status"
            value={s.incidents.status}
            onChange={(v) => onChange({ incidents: { ...s.incidents, status: v } })}
            options={[
              { value: 'VERIFIED', label: 'Verified' },
              { value: 'UNVERIFIED', label: 'Unverified' },
            ]}
          />
        </div>
        <label className="mt-3 flex items-center gap-2 text-xs text-slate-300">
          <input type="checkbox" checked={s.includeLive} onChange={(e) => onChange({ includeLive: e.target.checked })} className="accent-violet-400" />
          Include current real reports and closures
        </label>
      </div>
    </Card>
  )
}

function Slider(props: { id: string; label: string; unit: string; min: number; max: number; step?: number; value: number; onChange: (v: number) => void }) {
  return (
    <div className="mb-2">
      <div className="flex items-center justify-between text-xs">
        <label htmlFor={props.id} className="text-slate-400">
          {props.label}
        </label>
        <span className="tabular font-semibold text-slate-100">
          {props.value} {props.unit}
        </span>
      </div>
      <input
        id={props.id}
        type="range"
        min={props.min}
        max={props.max}
        step={props.step ?? 1}
        value={props.value}
        onChange={(e) => props.onChange(Number(e.target.value))}
        className="w-full accent-violet-400"
      />
    </div>
  )
}

function Comparison({ live, sim }: { live: Summary; sim: Summary }) {
  const levels: Level[] = ['CRITICAL', 'HIGH', 'MODERATE', 'LOW']
  return (
    <Card>
      <SectionTitle>Zones: live → simulated</SectionTitle>
      <ul className="grid grid-cols-2 gap-2">
        {levels.map((l) => (
          <li key={l} className="rounded-lg bg-ink-800 px-3 py-2">
            <div className="text-[10.5px] uppercase tracking-wider" style={{ color: LEVEL_COLOR[l] }}>
              {LEVEL_LABEL[l]}
            </div>
            <div className="tabular flex items-center gap-1.5 text-sm text-slate-200">
              {live[l]} <ArrowRight className="h-3 w-3 text-slate-500" /> <b className="text-white">{sim[l]}</b>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}
