import { CloudRain, FlaskConical, Radio, ShieldCheck } from 'lucide-react'
import { useApp } from '../state/AppState'
import { clockIST } from '../utils/format'
import { cx } from './ui'

export function TopBar() {
  const app = useApp()
  const rain = app.view?.rain
  const rainState = rain?.state
  const rainColor = { LIVE: 'text-cyan-300', SIMULATED: 'text-violet-300', STALE: 'text-rose-300', UNAVAILABLE: 'text-slate-400' }[rainState ?? 'UNAVAILABLE']
  return (
    <header className="flex shrink-0 items-center gap-3 border-b border-line bg-ink-900/95 px-3 py-2 sm:px-4">
      <div className="flex items-center gap-2.5">
        <Logo />
        <div className="leading-tight">
          <div className="text-[15px] font-bold tracking-tight text-white">
            Jal<span className="text-cyan-300">Rakshak</span>
          </div>
          <div className="hidden text-[10.5px] text-slate-400 sm:block">From flood detection to safer decisions</div>
        </div>
      </div>
      <div className="mx-2 hidden h-7 w-px bg-line md:block" />
      <div className="hidden min-w-0 text-xs text-slate-400 md:block">
        <div className="truncate text-slate-200">{app.meta?.pack.name ?? 'Loading pilot area…'}</div>
        <div className="text-[10.5px]">Updated {clockIST(app.isSim ? app.sim?.generatedAt : app.lastUpdated)}</div>
      </div>
      <div className="ml-auto flex items-center gap-2">
        {rain && (
          <span className={cx('hidden items-center gap-1.5 rounded-lg border border-line bg-ink-850 px-2.5 py-1 text-xs sm:inline-flex', rainColor)}>
            <CloudRain className="h-3.5 w-3.5" aria-hidden />
            {rain.intensityMmHr != null ? `${rain.intensityMmHr} mm/h` : 'Rain n/a'}
            <span className="text-[10px] font-semibold uppercase tracking-wider opacity-80">{rainState}</span>
          </span>
        )}
        {app.isSim ? (
          <button
            onClick={() => app.setTab('simulate')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-dashed border-violet-400/70 bg-violet-500/15 px-2.5 py-1 text-xs font-bold uppercase tracking-wider text-violet-200"
          >
            <FlaskConical className="h-3.5 w-3.5" aria-hidden /> Simulated
          </button>
        ) : (
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/40 bg-cyan-400/10 px-2.5 py-1 text-xs font-bold uppercase tracking-wider text-cyan-200">
            <Radio className={cx('h-3.5 w-3.5', !app.liveError && 'animate-pulse')} aria-hidden /> {app.liveError ? 'Offline' : 'Live'}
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

function Logo() {
  return (
    <svg viewBox="0 0 32 32" className="h-8 w-8" aria-hidden>
      <defs>
        <linearGradient id="jr-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#22d3ee" />
          <stop offset="1" stopColor="#2563eb" />
        </linearGradient>
      </defs>
      <path d="M16 2l11 4v8.5C27 22 22.3 28 16 30 9.7 28 5 22 5 14.5V6l11-4z" fill="#0d1628" stroke="url(#jr-g)" strokeWidth="2" />
      <path d="M16 8c-2.8 4-5 6.6-5 9.4a5 5 0 0010 0C21 14.6 18.8 12 16 8z" fill="url(#jr-g)" />
    </svg>
  )
}
