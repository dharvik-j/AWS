import { CloudRain, FlaskConical, Radio, ShieldCheck } from 'lucide-react'
import { useApp } from '../state/context'
import { clockIST } from '../utils/format'
import { NivaraWordmark } from './Brand'
import { cx } from '../utils/cx'

export function TopBar() {
  const app = useApp()
  const rain = app.view?.rain
  const rainState = rain?.state
  const rainColor = { LIVE: 'text-cyan-300', SIMULATED: 'text-violet-300', STALE: 'text-rose-300', UNAVAILABLE: 'text-slate-400' }[rainState ?? 'UNAVAILABLE']
  return (
    <header className="flex shrink-0 items-center gap-3 border-b border-line bg-ink-900/95 px-3 py-2 sm:px-4">
      <a href="/" className="rounded focus-visible:outline-2 focus-visible:outline-cyan-300" aria-label="NIVARA home">
        <NivaraWordmark tagline />
      </a>
      <div className="mx-2 hidden h-7 w-px bg-line md:block" />
      <div className="hidden min-w-0 flex-1 text-xs text-slate-400 md:block">
        <div className="truncate text-slate-200">{app.region?.name ?? app.place?.name ?? 'India — choose a city or region'}</div>
        <div className="text-[10.5px]">Updated {clockIST(app.isSim ? app.sim?.generatedAt : app.lastUpdated)}</div>
      </div>
      <div className="ml-auto flex items-center gap-2">
        {rain && (
          <span className={cx('hidden items-center gap-1.5 whitespace-nowrap rounded-md border border-line bg-ink-850 px-2.5 py-1 text-xs sm:inline-flex', rainColor)}>
            <CloudRain className="h-3.5 w-3.5" aria-hidden />
            {rain.intensityMmHr != null ? `${rain.intensityMmHr} mm/h` : 'Rain n/a'}
            <span className="text-[11px] opacity-75">{{ LIVE: 'live', SIMULATED: 'simulated', STALE: 'old', UNAVAILABLE: 'no data' }[rainState ?? 'UNAVAILABLE']}</span>
          </span>
        )}
        {app.isSim ? (
          <button
            onClick={() => app.setTab('simulate')}
            className="inline-flex items-center gap-1.5 rounded-md border border-dashed border-violet-400/70 bg-violet-500/15 px-2.5 py-1 text-xs font-semibold text-violet-200"
          >
            <FlaskConical className="h-3.5 w-3.5" aria-hidden /> Simulation
          </button>
        ) : (
          <span className="inline-flex items-center gap-1.5 rounded-md border border-cyan-400/40 bg-cyan-400/10 px-2.5 py-1 text-xs font-semibold text-cyan-200">
            <Radio className="h-3.5 w-3.5" aria-hidden /> {app.liveError ? 'Offline' : 'Live'}
          </span>
        )}
        <button
          onClick={() => app.setTab('responder')}
          className={cx(
            'hidden items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs sm:inline-flex',
            app.auth ? 'text-emerald-300' : 'text-slate-400 hover:text-slate-200',
          )}
        >
          <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
          {app.auth ? app.auth.username : 'Responder'}
        </button>
      </div>
    </header>
  )
}

