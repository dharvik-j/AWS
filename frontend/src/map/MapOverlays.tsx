import { Crosshair, FlaskConical, Layers, X } from 'lucide-react'
import { useState } from 'react'
import { cx } from '../components/ui'
import { useApp, type LayerKey } from '../state/AppState'
import type { Level } from '../types/api'
import { LEVEL_COLOR, LEVEL_LABEL } from '../utils/format'

const LAYER_LABELS: Record<LayerKey, string> = {
  zones: 'Risk zones',
  roads: 'Road network',
  incidents: 'Reports',
  shelters: 'Shelters',
  routes: 'Routes',
  history: 'Historical spots',
  waterways: 'Waterways',
}

const PICK_TEXT: Record<string, string> = {
  origin: 'Click the map to set the start point',
  destination: 'Click the map to set the destination',
  report: 'Click the map where you see waterlogging',
  shelters: 'Click the map to search shelters from that point',
  simClosure: 'SIMULATION · click road segments to close or reopen them',
  liveClosure: 'RESPONDER · click a road segment to close it (saved for everyone)',
}

export function MapOverlays({ basemapDown }: { basemapDown: boolean }) {
  const app = useApp()
  const [open, setOpen] = useState(false)
  const [legendOpen, setLegendOpen] = useState(() => typeof window === 'undefined' || window.innerWidth >= 1024)
  const summary = app.view?.summary
  const levels: Level[] = ['CRITICAL', 'HIGH', 'MODERATE', 'LOW']

  return (
    <>
      {app.isSim && (
        <div className="pointer-events-none absolute inset-0 z-[500] rounded-none border-[3px] border-dashed border-violet-400/70" aria-hidden />
      )}

      {/* top-left: zone summary */}
      <div className="absolute left-14 top-3 z-[600] flex flex-wrap items-center gap-1.5">
        {app.isSim && (
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-violet-400/60 bg-violet-500/20 px-2.5 py-1.5 text-xs font-bold uppercase tracking-wider text-violet-200 backdrop-blur">
            <FlaskConical className="h-3.5 w-3.5" aria-hidden /> Simulated scenario
          </span>
        )}
        {summary &&
          levels.map((l) => (
            <span
              key={l}
              className="tabular inline-flex items-center gap-1.5 rounded-lg border border-line bg-ink-900/85 px-2 py-1.5 text-xs text-slate-200 backdrop-blur"
              title={`${summary[l]} zones at ${LEVEL_LABEL[l]} risk`}
            >
              <span className="h-2.5 w-2.5 rounded-sm" style={{ background: LEVEL_COLOR[l] }} />
              {summary[l]}
              <span className="hidden text-slate-400 sm:inline">{LEVEL_LABEL[l]}</span>
            </span>
          ))}
      </div>

      {/* pick-mode banner */}
      {app.pickMode && (
        <div className="absolute bottom-6 left-1/2 z-[650] flex -translate-x-1/2 items-center gap-2 rounded-full border border-cyan-300/50 bg-ink-900/95 px-4 py-2 text-xs font-medium text-cyan-100 shadow-xl">
          <Crosshair className="h-4 w-4 text-cyan-300" aria-hidden />
          {PICK_TEXT[app.pickMode]}
          <button onClick={() => app.setPickMode(null)} className="ml-1 rounded-full p-0.5 text-slate-400 hover:bg-ink-700 hover:text-white" aria-label="Cancel">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {basemapDown && (
        <div className="absolute left-1/2 top-14 z-[600] -translate-x-1/2 rounded-lg border border-amber-400/40 bg-ink-900/95 px-3 py-1.5 text-xs text-amber-200">
          Basemap tiles unavailable — risk zones, roads and markers still work.
        </div>
      )}

      {/* bottom-left: legend + layers */}
      <div className="absolute bottom-6 left-3 z-[600] w-56 rounded-xl border border-line bg-ink-900/92 text-xs text-slate-300 shadow-2xl backdrop-blur">
        <div className={cx('flex items-center justify-between px-3 py-2', legendOpen && 'border-b border-line')}>
          <button
            className="font-semibold uppercase tracking-wider text-slate-400 hover:text-slate-200"
            onClick={() => setLegendOpen((o) => !o)}
            aria-expanded={legendOpen}
          >
            Legend {legendOpen ? '▾' : '▸'}
          </button>
          <button
            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-cyan-300 hover:bg-ink-700"
            onClick={() => {
              setOpen((o) => !o)
              setLegendOpen(true)
            }}
            aria-expanded={open}
          >
            <Layers className="h-3.5 w-3.5" aria-hidden /> Layers
          </button>
        </div>
        {!legendOpen ? null : open ? (
          <ul className="space-y-1 px-3 py-2">
            {(Object.keys(LAYER_LABELS) as LayerKey[]).map((k) => (
              <li key={k}>
                <label className="flex cursor-pointer items-center gap-2 py-0.5">
                  <input type="checkbox" checked={app.layers[k]} onChange={() => app.toggleLayer(k)} className="accent-cyan-400" />
                  {LAYER_LABELS[k]}
                </label>
              </li>
            ))}
          </ul>
        ) : (
          <div className="space-y-2 px-3 py-2">
            <div>
              <div className="mb-1 text-[10px] uppercase tracking-wider text-slate-500">Zone disruption index</div>
              <div className="flex overflow-hidden rounded">
                {(['LOW', 'MODERATE', 'HIGH', 'CRITICAL'] as Level[]).map((l) => (
                  <div key={l} className="flex-1 py-0.5 text-center text-[10px] font-semibold text-ink-950" style={{ background: LEVEL_COLOR[l] }}>
                    {LEVEL_LABEL[l]}
                  </div>
                ))}
              </div>
            </div>
            <LegendRow swatch={<Line color="#ef4444" dash />} label="Closed road" />
            <LegendRow swatch={<Line color="#ef4444" />} label="Impassable (verified water)" />
            <LegendRow swatch={<Line color="#22d3ee" thick />} label="Recommended route" />
            <LegendRow swatch={<Line color="#f59e0b" dash />} label="Fastest (ignores floods)" />
            <LegendRow swatch={<Dot color="#f59e0b" />} label="Community report" />
            <LegendRow swatch={<Dot color="#10b981" ring />} label="Verified report" />
            <LegendRow swatch={<Dot color="#a78bfa" />} label="Simulated / demo" />
            <LegendRow swatch={<span className="h-3 w-3 rotate-45 border-2 border-slate-400 bg-ink-900" />} label="Historical spot" />
            <LegendRow swatch={<span className="h-3 w-2.5 rounded-b-full rounded-t-sm bg-teal-400" />} label="Candidate shelter" />
          </div>
        )}
      </div>
    </>
  )
}

function LegendRow({ swatch, label }: { swatch: React.ReactNode; label: string }) {
  return (
    <div className="flex items-center gap-2">
      <span className="flex w-6 justify-center">{swatch}</span>
      <span>{label}</span>
    </div>
  )
}

function Line({ color, dash, thick }: { color: string; dash?: boolean; thick?: boolean }) {
  return (
    <span
      className={cx('block w-6', thick ? 'h-1' : 'h-0.5')}
      style={{ background: dash ? `repeating-linear-gradient(90deg, ${color} 0 5px, transparent 5px 9px)` : color }}
    />
  )
}

function Dot({ color, ring }: { color: string; ring?: boolean }) {
  return <span className="h-3 w-3 rounded-full" style={{ background: color, boxShadow: ring ? '0 0 0 2px #ecfdf5' : undefined }} />
}
