import { MapPinned } from 'lucide-react'
import { EmptyState } from '../../components/ui'
import { useApp } from '../../state/context'

/** Tabs that need a road network explain that instead of breaking, and offer the regions that have one. */
export function RegionRequired({ what }: { what: string }) {
  const app = useApp()
  return (
    <div className="space-y-3">
      <EmptyState icon={<MapPinned className="h-6 w-6" />} title={`${what} needs a NIVARA region`}>
        It runs on a city's road network and risk zones, which NIVARA has built for these areas so far:
      </EmptyState>
      <ul className="space-y-1.5">
        {app.regions.map((r) => (
          <li key={r.id}>
            <button onClick={() => app.setRegion(r.id)} className="w-full rounded-md border border-line bg-ink-850 px-3 py-2 text-left text-sm text-slate-100 hover:border-ink-600">
              {r.name}
              <span className="block text-[11px] text-slate-500">{r.stateName}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
