import { Check, Construction, LogOut, RefreshCcw, ShieldCheck, Trash2, X } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Button, Card, EmptyState, ErrorNote, SectionTitle } from '../../components/ui'
import { api, ApiError } from '../../services/api'
import { useApp } from '../../state/context'
import type { Closure, Priority, QueueItem, ResponderQueue } from '../../types/api'
import { cx } from '../../utils/cx'
import { CATEGORY_LABEL, dateTimeIST, plural, timeAgo } from '../../utils/format'

export function ResponderPanel() {
  const app = useApp()
  return app.auth ? <Console /> : <LoginForm />
}

function LoginForm() {
  const app = useApp()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      await app.login(username.trim(), password)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't sign in. Please try again.")
    } finally {
      setLoading(false)
    }
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <div>
        <h2 className="flex items-center gap-2 text-base font-semibold text-white">
          <ShieldCheck className="h-4 w-4 text-emerald-400" /> Responder sign-in
        </h2>
        <p className="mt-1 text-xs text-slate-400">For ward control-room staff and volunteers who check reports and close roads. Accounts are set up by the team.</p>
      </div>
      <div className="space-y-3">
        <div>
          <label htmlFor="r-user" className="text-xs text-slate-400">Username</label>
          <input id="r-user" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required className="mt-1 w-full rounded-lg border border-line bg-ink-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none" />
        </div>
        <div>
          <label htmlFor="r-pass" className="text-xs text-slate-400">Password</label>
          <input id="r-pass" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required className="mt-1 w-full rounded-lg border border-line bg-ink-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none" />
        </div>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      <Button type="submit" loading={loading} className="w-full">Sign in</Button>
    </form>
  )
}

type QueueTab = 'pending' | 'stale' | 'verified' | 'rejected'

const BAND_STYLE: Record<Priority['band'], string> = {
  HIGH: 'border-rose-400/50 bg-rose-500/10 text-rose-200',
  MEDIUM: 'border-amber-400/50 bg-amber-400/10 text-amber-200',
  LOW: 'border-line bg-ink-800 text-slate-300',
}

function Console() {
  const app = useApp()
  const [queue, setQueue] = useState<ResponderQueue | null>(null)
  const [closures, setClosures] = useState<Closure[]>([])
  const [tab, setTab] = useState<QueueTab>('pending')
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const handleError = useCallback(
    (e: unknown) => {
      if (e instanceof ApiError && e.status === 401) app.logout()
      setError(e instanceof ApiError ? e.message : "That didn't work. Please try again.")
    },
    [app],
  )

  // reload whenever live data changes (new reports, reviews, closures)
  const liveStamp = app.live?.generatedAt
  useEffect(() => {
    let cancelled = false
    if (!app.regionId) return
    const region = app.regionId
    Promise.all([api.responderQueue(region), api.closures(region)])
      .then(([q, c]) => {
        if (cancelled) return
        setQueue(q)
        setClosures(c.closures)
      })
      .catch((e) => !cancelled && handleError(e))
    return () => {
      cancelled = true
    }
  }, [liveStamp, handleError, app.regionId])

  const review = async (id: string, decision: 'VERIFIED' | 'REJECTED', note: string) => {
    setBusy(id)
    setError(null)
    try {
      await api.verifyIncident(id, decision, note)
      app.setNotice(decision === 'VERIFIED' ? 'Report verified. Zones and routes have been updated.' : 'Report rejected. It no longer affects zones or routes.')
      app.refreshLive()
    } catch (e) {
      handleError(e)
    } finally {
      setBusy(null)
    }
  }

  const reopen = async (c: Closure) => {
    setBusy(`c${c.segmentId}`)
    try {
      await api.removeClosure(app.regionId!, c.segmentId)
      app.refreshLive()
    } catch (e) {
      handleError(e)
    } finally {
      setBusy(null)
    }
  }

  const resetDemo = async () => {
    setBusy('reset')
    try {
      const r = await api.resetDemo(app.regionId!)
      app.setNotice(`${r.seeded} demo reports restored. Real reports weren't changed.`)
      app.refreshLive()
    } catch (e) {
      handleError(e)
    } finally {
      setBusy(null)
    }
  }

  const tabs: { id: QueueTab; label: string }[] = [
    { id: 'pending', label: `To check (${queue?.pending.length ?? 0})` },
    { id: 'stale', label: `Stale (${queue?.stale.length ?? 0})` },
    { id: 'verified', label: `Verified (${queue?.verified.length ?? 0})` },
    { id: 'rejected', label: `Rejected (${queue?.rejected.length ?? 0})` },
  ]
  const items = queue?.[tab] ?? []

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-white">Responder console</h2>
          <p className="text-xs text-slate-400">
            Signed in as <b className="text-slate-200">{app.auth?.username}</b>
          </p>
        </div>
        <Button size="sm" variant="ghost" onClick={app.logout}>
          <LogOut className="h-3.5 w-3.5" /> Sign out
        </Button>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}

      <div className="flex flex-wrap gap-1" role="tablist" aria-label="Report queues">
        {tabs.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id)}
            className={cx(
              'rounded-md border px-2.5 py-1 text-xs transition-colors',
              tab === t.id ? 'border-cyan-300/70 bg-ink-700 text-white' : 'border-line text-slate-400 hover:text-slate-200',
            )}
          >
            {t.label}
          </button>
        ))}
      </div>
      {tab === 'pending' && <p className="text-[11.5px] text-slate-500">Sorted by priority: depth, how recent, how many people reported it, the road it's on and nearby shelters.</p>}

      {!queue ? (
        <p className="text-xs text-slate-500">Loading reports…</p>
      ) : items.length === 0 ? (
        <EmptyState icon={<Check className="h-6 w-6" />} title={tab === 'pending' ? 'Nothing to check' : 'No reports here'}>
          {tab === 'pending' ? 'New reports from the public show up here, highest priority first.' : 'Reports move here as they are reviewed or age.'}
        </EmptyState>
      ) : (
        <ul className="space-y-2">
          {items.map((it) => (
            <QueueCard key={it.incident.id} item={it} busy={busy === it.incident.id} onReview={review} />
          ))}
        </ul>
      )}

      <Card>
        <SectionTitle icon={<Construction className="h-3.5 w-3.5" />}>Closed roads ({closures.length})</SectionTitle>
        <Button size="sm" className="w-full" variant={app.pickMode === 'liveClosure' ? 'primary' : 'secondary'} onClick={() => app.setPickMode(app.pickMode === 'liveClosure' ? null : 'liveClosure')}>
          {app.pickMode === 'liveClosure' ? 'Done' : 'Close a road on the map'}
        </Button>
        <ul className="mt-2 space-y-1">
          {closures.map((c) => (
            <li key={c.segmentId} className="flex items-center justify-between rounded-md bg-ink-800 px-2 py-1 text-xs">
              <span className="truncate text-slate-300">
                {c.roadName} <span className="text-slate-500">#{c.segmentId} · {timeAgo(c.createdAt)} · {c.createdBy}</span>
              </span>
              <button onClick={() => reopen(c)} disabled={busy === `c${c.segmentId}`} aria-label={`Reopen ${c.roadName}`} className="text-slate-400 hover:text-rose-300">
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-2 text-[11px] text-slate-500">Closures take effect for everyone straight away.</p>
      </Card>

      <Card>
        <SectionTitle>Demo data</SectionTitle>
        <p className="mb-2 text-xs text-slate-400">Puts the six demo reports back with fresh times. Real reports aren't touched.</p>
        <Button size="sm" variant="secondary" loading={busy === 'reset'} onClick={resetDemo}>
          <RefreshCcw className="h-3.5 w-3.5" /> Reset demo data
        </Button>
      </Card>
    </div>
  )
}

function QueueCard({ item, busy, onReview }: { item: QueueItem; busy: boolean; onReview: (id: string, d: 'VERIFIED' | 'REJECTED', note: string) => void }) {
  const app = useApp()
  const { incident: i, evidence: ev, priority: p } = item
  const [open, setOpen] = useState(false)
  const [note, setNote] = useState('')
  const [audit, setAudit] = useState<{ at: string; action: string; by: string; note: string }[] | null>(null)
  const zone = app.view?.zones.find((z) => z.id === i.zoneId)?.name ?? i.zoneId

  const toggle = () => {
    const next = !open
    setOpen(next)
    if (next && audit === null) api.incident(i.id).then((d) => setAudit(d.audit)).catch(() => setAudit([]))
  }

  return (
    <li>
      <Card>
        {p && (
          <div className={cx('mb-2 flex items-start gap-2 rounded border px-2 py-1.5 text-[11.5px]', BAND_STYLE[p.band])}>
            <span className="tabular font-bold">{p.score}</span>
            <span>{p.reason}</span>
          </div>
        )}
        <button className="w-full text-left" onClick={() => { app.flyTo(i.lat, i.lon, 17); app.setHighlightIncident(i.id) }}>
          <div className="text-sm font-medium text-white">{CATEGORY_LABEL[i.category] ?? i.category} · {i.severityLabel}</div>
          <div className="text-[11px] text-slate-400">
            {zone} · {dateTimeIST(i.createdAt)} ({timeAgo(i.createdAt)}){i.source === 'DEMO_SEED' && ' · demo data'}
          </div>
          {i.description && <div className="mt-1 text-xs text-slate-300">“{i.description}”</div>}
        </button>
        {ev && (
          <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
            <span className="rounded border border-line px-1.5 py-px text-slate-300">Confidence: {ev.confidence.level.toLowerCase()}</span>
            {ev.corroboration.reporters > 0 && <span className="rounded border border-line px-1.5 py-px text-slate-300">{plural(ev.corroboration.reporters, 'corroborating report')}</span>}
            {ev.corroboration.duplicates > 0 && <span className="rounded border border-line px-1.5 py-px text-slate-400">{plural(ev.corroboration.duplicates, 'repeat submission')}</span>}
            <span className="rounded border border-line px-1.5 py-px text-slate-300">{ev.segments.length ? plural(ev.segments.length, 'road segment') + ' linked' : 'No road linked'}</span>
            {ev.stale && <span className="rounded border border-rose-400/40 px-1.5 py-px text-rose-200">Stale</span>}
          </div>
        )}
        <button onClick={toggle} className="mt-2 text-[11px] text-cyan-300 hover:underline" aria-expanded={open}>
          {open ? 'Hide evidence and history' : 'Show evidence and history'}
        </button>
        {open && (
          <div className="mt-2 space-y-2 text-[11.5px]">
            {ev && (
              <div>
                <div className="mb-1 text-slate-400">Confidence score {ev.confidence.score.toFixed(2)} — not a probability that flooding exists</div>
                <ul className="space-y-0.5">
                  {ev.confidence.factors.map((f) => (
                    <li key={f.factor} className="flex justify-between gap-2 text-slate-300">
                      <span>{f.factor}</span>
                      <span className="tabular text-slate-400">+{f.points.toFixed(2)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <div>
              <div className="mb-1 text-slate-400">Review history</div>
              {audit === null ? (
                <span className="text-slate-500">Loading…</span>
              ) : audit.length === 0 ? (
                <span className="text-slate-500">Not reviewed yet.</span>
              ) : (
                <ul className="space-y-0.5 text-slate-300">
                  {audit.map((a) => (
                    <li key={a.at}>{dateTimeIST(a.at)} · {a.action.toLowerCase()} by {a.by}{a.note ? ` — “${a.note}”` : ''}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
        {i.status === 'UNVERIFIED' && (
          <>
            <input
              aria-label="Review note"
              placeholder="Note, e.g. confirmed with ward office"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={280}
              className="mt-2 w-full rounded-md border border-line bg-ink-900 px-2 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
            />
            <div className="mt-2 flex gap-2">
              <Button size="sm" variant="success" loading={busy} onClick={() => onReview(i.id, 'VERIFIED', note)}>
                <Check className="h-3.5 w-3.5" /> Verify
              </Button>
              <Button size="sm" variant="danger" disabled={busy} onClick={() => onReview(i.id, 'REJECTED', note)}>
                <X className="h-3.5 w-3.5" /> Reject
              </Button>
            </div>
          </>
        )}
      </Card>
    </li>
  )
}
