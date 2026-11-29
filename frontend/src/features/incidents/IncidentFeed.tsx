import { Droplets, Radio } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ProvenanceBadge, SectionTitle, Segmented } from '../../components/ui'
import { useApp } from '../../state/AppState'
import type { Incident } from '../../types/api'
import { CATEGORY_LABEL, dateTimeIST, timeAgo } from '../../utils/format'

type Filter = 'ALL' | 'UNVERIFIED' | 'VERIFIED'

export function IncidentFeed() {
  const app = useApp()
  const [filter, setFilter] = useState<Filter>('ALL')
  const zoneName = (id: string) => app.view?.zones.find((z) => z.id === id)?.name ?? id
  const items = app.incidents.filter((i) => (filter === 'ALL' ? i.status !== 'REJECTED' : i.status === filter))

  return (
    <section>
      <SectionTitle
        icon={<Radio className="h-3.5 w-3.5" />}
        right={
          <Segmented<Filter>
            label="Filter reports"
            value={filter}
            onChange={setFilter}
            options={[
              { value: 'ALL', label: 'All' },
              { value: 'UNVERIFIED', label: 'Unverified' },
              { value: 'VERIFIED', label: 'Verified' },
            ]}
          />
        }
      >
        Recent reports
      </SectionTitle>
      {items.length === 0 ? (
        <EmptyState icon={<Droplets className="h-6 w-6" />} title="No waterlogging reported in the last 48 hours">
          Seeing water on a road? Report it from the Report tab — no account needed.
        </EmptyState>
      ) : (
        <ul className="space-y-1.5">
          {items.map((i) => (
            <IncidentRow key={i.id} incident={i} zone={zoneName(i.zoneId)} />
          ))}
        </ul>
      )}
    </section>
  )
}

function IncidentRow({ incident: i, zone }: { incident: Incident; zone: string }) {
  const app = useApp()
  const sevColor = ['#38bdf8', '#facc15', '#f97316', '#ef4444'][i.severity - 1]
  return (
    <li>
      <button
        onClick={() => {
          app.flyTo(i.lat, i.lon, 16)
          app.setHighlightIncident(i.id)
        }}
        className="flex w-full gap-3 rounded-lg border border-line bg-ink-850 px-3 py-2.5 text-left transition-colors hover:border-ink-600 hover:bg-ink-800"
      >
        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs font-bold text-ink-950" style={{ background: sevColor }}>
          S{i.severity}
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex items-center justify-between gap-2">
            <span className="truncate text-sm font-medium text-slate-100">
              {CATEGORY_LABEL[i.category] ?? i.category} · {i.severityLabel}
            </span>
          </span>
          <span className="block truncate text-[11.5px] text-slate-400">
            {zone} · <span title={dateTimeIST(i.createdAt)}>{timeAgo(i.createdAt)}</span>
            {i.description ? ` · “${i.description}”` : ''}
          </span>
          <span className="mt-1 block">
            <ProvenanceBadge prov={i.provenance} />
          </span>
        </span>
      </button>
    </li>
  )
}
