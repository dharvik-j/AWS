import { Check, Construction, LogOut, RefreshCcw, ShieldCheck, Trash2, X } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Button, Card, EmptyState, ErrorNote, SectionTitle } from '../../components/ui'
import { api, ApiError } from '../../services/api'
import { useApp } from '../../state/AppState'
import type { Closure, Incident } from '../../types/api'
import { CATEGORY_LABEL, timeAgo } from '../../utils/format'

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
      setError(err instanceof ApiError ? err.message : 'Sign-in failed.')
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
        <p className="mt-1 text-xs text-slate-400">For ward control-room staff and authorised volunteers who verify reports and manage road closures.</p>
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

function Console() {
  const app = useApp()
  const [closures, setClosures] = useState<Closure[]>([])
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notes, setNotes] = useState<Record<string, string>>({})
  const queue = app.incidents.filter((i) => i.status === 'UNVERIFIED')

  const loadClosures = () => api.closures().then((r) => setClosures(r.closures)).catch((e) => setError((e as Error).message))
  useEffect(() => {
    loadClosures()
  }, [app.live?.generatedAt])

  const handleAuthError = (e: unknown) => {
    if (e instanceof ApiError && e.status === 401) app.logout()
    setError(e instanceof ApiError ? e.message : 'Action failed.')
  }

  const review = async (i: Incident, decision: 'VERIFIED' | 'REJECTED') => {
    setBusy(i.id)
    setError(null)
    try {
      await api.verifyIncident(i.id, decision, notes[i.id] ?? '')
      app.refreshLive()
    } catch (e) {
      handleAuthError(e)
    } finally {
      setBusy(null)
    }
  }

  const reopen = async (c: Closure) => {
    setBusy(`c${c.segmentId}`)
    try {
      await api.removeClosure(c.segmentId)
      await loadClosures()
      app.refreshLive()
    } catch (e) {
      handleAuthError(e)
    } finally {
      setBusy(null)
    }
  }

  const resetDemo = async () => {
    setBusy('reset')
    try {
      const r = await api.resetDemo()
      app.setNotice(`Demo state restored: ${r.seeded} labelled demo reports re-seeded. Real reports were not changed.`)
      app.refreshLive()
    } catch (e) {
      handleAuthError(e)
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-white">Responder console</h2>
          <p className="text-xs text-slate-400">Signed in as <b className="text-slate-200">{app.auth?.username}</b></p>
        </div>
        <Button size="sm" variant="ghost" onClick={app.logout}>
          <LogOut className="h-3.5 w-3.5" /> Sign out
        </Button>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}

      <section>
        <SectionTitle>Verification queue ({queue.length})</SectionTitle>
        {queue.length === 0 ? (
          <EmptyState icon={<Check className="h-6 w-6" />} title="No unverified reports">New citizen reports will appear here.</EmptyState>
        ) : (
          <ul className="space-y-2">
            {queue.map((i) => (
              <li key={i.id}>
                <Card>
                  <button className="text-left" onClick={() => { app.flyTo(i.lat, i.lon, 17); app.setHighlightIncident(i.id) }}>
                    <div className="text-sm font-medium text-white">{CATEGORY_LABEL[i.category] ?? i.category} · {i.severityLabel}</div>
                    <div className="text-[11px] text-slate-400">
                      {app.view?.zones.find((z) => z.id === i.zoneId)?.name ?? i.zoneId} · {timeAgo(i.createdAt)}
                      {i.source === 'DEMO_SEED' && ' · demo seed'}
                    </div>
                    {i.description && <div className="mt-1 text-xs text-slate-300">“{i.description}”</div>}
                  </button>
                  <input
                    aria-label="Review note"
                    placeholder="Note (e.g. confirmed by ward office)"
                    value={notes[i.id] ?? ''}
                    onChange={(e) => setNotes({ ...notes, [i.id]: e.target.value })}
                    maxLength={280}
                    className="mt-2 w-full rounded-md border border-line bg-ink-900 px-2 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
                  />
                  <div className="mt-2 flex gap-2">
                    <Button size="sm" variant="success" loading={busy === i.id} onClick={() => review(i, 'VERIFIED')}>
                      <Check className="h-3.5 w-3.5" /> Verify
                    </Button>
                    <Button size="sm" variant="danger" disabled={busy === i.id} onClick={() => review(i, 'REJECTED')}>
                      <X className="h-3.5 w-3.5" /> Reject
                    </Button>
                  </div>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </section>

      <Card>
        <SectionTitle icon={<Construction className="h-3.5 w-3.5" />}>Live road closures ({closures.length})</SectionTitle>
        <Button size="sm" className="w-full" variant={app.pickMode === 'liveClosure' ? 'primary' : 'secondary'} onClick={() => app.setPickMode(app.pickMode === 'liveClosure' ? null : 'liveClosure')}>
          {app.pickMode === 'liveClosure' ? 'Done — stop closing roads' : 'Close a road on the map'}
        </Button>
        <ul className="mt-2 space-y-1">
          {closures.map((c) => (
            <li key={c.segmentId} className="flex items-center justify-between rounded-md bg-ink-800 px-2 py-1 text-xs">
              <span className="truncate text-slate-300">{c.roadName} <span className="text-slate-500">#{c.segmentId} · {timeAgo(c.createdAt)}</span></span>
              <button onClick={() => reopen(c)} disabled={busy === `c${c.segmentId}`} aria-label={`Reopen ${c.roadName}`} className="text-slate-400 hover:text-rose-300">
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-2 text-[11px] text-slate-500">Closures apply to every user's live routes immediately.</p>
      </Card>

      <Card>
        <SectionTitle>Demonstration data</SectionTitle>
        <p className="mb-2 text-xs text-slate-400">Re-seeds the labelled demo reports with fresh timestamps. Real citizen reports are never touched.</p>
        <Button size="sm" variant="secondary" loading={busy === 'reset'} onClick={resetDemo}>
          <RefreshCcw className="h-3.5 w-3.5" /> Reset to demo state
        </Button>
      </Card>
    </div>
  )
}
