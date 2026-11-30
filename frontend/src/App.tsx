import { Activity, FlaskConical, House, Loader2, MessageSquarePlus, Route, ShieldCheck, X } from 'lucide-react'
import { lazy, Suspense, useEffect } from 'react'
import { ErrorNote } from './components/ui'
import { cx } from './utils/cx'
import { NivaraMark } from './components/Brand'
import { TopBar } from './components/TopBar'
import { IncidentsLiveRegion } from './components/LiveRegion'
import { ReportPanel } from './features/incidents/ReportPanel'
import { ResponderPanel } from './features/responder/ResponderPanel'
import { RoutePanel } from './features/routes/RoutePanel'
import { SheltersPanel } from './features/shelters/SheltersPanel'
import { SimulatorPanel } from './features/simulator/SimulatorPanel'
import { OverviewPanel } from './features/zone/OverviewPanel'
import { LocationBar } from './features/geo/LocationBar'
import { NationalPanel } from './features/geo/NationalPanel'
import { RegionRequired } from './features/geo/RegionRequired'
import { AppStateProvider } from './state/AppState'
import { useApp, type Tab } from './state/context'

const FloodMap = lazy(() => import('./map/FloodMap').then((m) => ({ default: m.FloodMap })))

const TABS: { id: Tab; label: string; icon: typeof Activity }[] = [
  { id: 'overview', label: 'Overview', icon: Activity },
  { id: 'report', label: 'Report', icon: MessageSquarePlus },
  { id: 'route', label: 'Route', icon: Route },
  { id: 'shelters', label: 'Shelters', icon: House },
  { id: 'simulate', label: 'Simulate', icon: FlaskConical },
  { id: 'responder', label: 'Responder', icon: ShieldCheck },
]

export default function App() {
  return (
    <AppStateProvider>
      <Shell />
    </AppStateProvider>
  )
}

function Shell() {
  const app = useApp()
  useEffect(() => {
    if (!app.notice) return
    const t = window.setTimeout(() => app.setNotice(null), 6000)
    return () => window.clearTimeout(t)
  }, [app.notice, app])

  return (
    <div className="flex h-full flex-col">
      <TopBar />
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <main className="relative h-[50vh] shrink-0 lg:h-auto lg:flex-1" aria-label="Flood intelligence map">
          {app.bootError ? (
            <div className="flex h-full items-center justify-center p-6">
              <ErrorNote onRetry={() => window.location.reload()}>The map data didn't load ({app.bootError}). Check your connection and reload.</ErrorNote>
            </div>
          ) : !app.national ? (
            <MapLoading />
          ) : (
            <Suspense fallback={<MapLoading />}>
              <FloodMap />
            </Suspense>
          )}
        </main>
        <aside className="flex min-h-0 flex-1 flex-col border-line bg-ink-900 lg:w-[430px] lg:flex-none lg:border-l">
          <LocationBar />
          <nav className="scroll-thin flex shrink-0 overflow-x-auto border-b border-line px-2" aria-label="Panels">
            {TABS.map((t) => (
              <button
                key={t.id}
                onClick={() => app.setTab(t.id)}
                aria-current={app.tab === t.id ? 'page' : undefined}
                className={cx(
                  'relative flex shrink-0 items-center gap-1.5 px-2.5 py-3 text-xs font-medium transition-colors',
                  app.tab === t.id ? 'text-white' : 'text-slate-400 hover:text-slate-200',
                  t.id === 'simulate' && app.isSim && 'text-violet-200',
                )}
              >
                <t.icon className="h-3.5 w-3.5" aria-hidden />
                {t.label}
                {app.tab === t.id && <span className="absolute inset-x-2 bottom-0 h-0.5 rounded-full bg-cyan-400" />}
              </button>
            ))}
          </nav>
          {app.notice && (
            <div className="flex items-start gap-2 border-b border-cyan-400/30 bg-cyan-400/10 px-4 py-2 text-xs text-cyan-100" role="status">
              <span className="flex-1">{app.notice}</span>
              <button onClick={() => app.setNotice(null)} aria-label="Dismiss">
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
          <div className="scroll-thin min-h-0 flex-1 overflow-y-auto p-4">
            {app.tab === 'overview' && (app.regionId ? <OverviewPanel /> : <NationalPanel />)}
            {app.tab === 'report' && <ReportPanel />}
            {app.tab === 'route' && (app.regionId ? <RoutePanel /> : <RegionRequired what="Route planning" />)}
            {app.tab === 'shelters' && (app.regionId ? <SheltersPanel /> : <RegionRequired what="Shelter ranking" />)}
            {app.tab === 'simulate' && (app.regionId ? <SimulatorPanel /> : <RegionRequired what="The simulator" />)}
            {app.tab === 'responder' && (app.regionId ? <ResponderPanel /> : <RegionRequired what="The responder console" />)}
          </div>
          <footer className="shrink-0 border-t border-line px-4 py-2 text-[10.5px] leading-snug text-slate-500">
            <span className="lg:hidden">Student prototype, not an official warning service. Emergency: <b className="text-slate-300">112</b></span>
            <span className="hidden lg:inline">An independent student prototype, not an official warning service. No route or place shown here is guaranteed safe. In an emergency, call <b className="text-slate-300">112</b>.</span>
          </footer>
        </aside>
      </div>
      <IncidentsLiveRegion />
    </div>
  )
}

function MapLoading() {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 bg-ink-950 text-sm text-slate-400">
      <NivaraMark size={40} />
      <span className="flex items-center gap-2">
        <Loader2 className="h-4 w-4 animate-spin text-cyan-400" aria-hidden /> Loading the map…
      </span>
    </div>
  )
}
