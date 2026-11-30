import { CheckCircle2, Crosshair, LocateFixed, Send, ShieldCheck } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Button, Card, ErrorNote, ProvenanceBadge } from '../../components/ui'
import { cx } from '../../utils/cx'
import { api, ApiError } from '../../services/api'
import { useApp } from '../../state/context'
import type { Incident } from '../../types/api'
import { CATEGORY_LABEL } from '../../utils/format'

const SEVERITIES = [
  { value: 1, label: 'Ankle-deep', hint: 'up to ~15 cm', level: 0.25 },
  { value: 2, label: 'Knee-deep', hint: '~15–45 cm', level: 0.45 },
  { value: 3, label: 'Waist-deep', hint: '~45–90 cm', level: 0.65 },
  { value: 4, label: 'Above waist', hint: 'vehicles stalled', level: 0.85 },
]

function DepthIcon({ level, active }: { level: number; active: boolean }) {
  const y = 40 - level * 36
  return (
    <svg viewBox="0 0 24 40" className="h-10 w-6" aria-hidden>
      <circle cx="12" cy="5" r="3.2" fill={active ? '#e2e8f0' : '#64748b'} />
      <path d="M12 9v14M12 23l-4 13M12 23l4 13M12 12l-5 7M12 12l5 7" stroke={active ? '#e2e8f0' : '#64748b'} strokeWidth="2.2" strokeLinecap="round" />
      <rect x="0" y={y} width="24" height={40 - y} fill={active ? '#22d3ee' : '#38bdf8'} opacity={active ? 0.55 : 0.3} />
    </svg>
  )
}

export function ReportPanel() {
  const app = useApp()
  const [severity, setSeverity] = useState<number | null>(null)
  const [category, setCategory] = useState('WATERLOGGING')
  const [description, setDescription] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [done, setDone] = useState<Incident | null>(null)
  const [locating, setLocating] = useState(false)
  const loc = app.reportLocation

  const useMyLocation = () => {
    if (!navigator.geolocation) {
      setError("This browser can't share your location. Pick the spot on the map instead.")
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false)
        app.setReportLocation({ lat: pos.coords.latitude, lon: pos.coords.longitude })
        app.flyTo(pos.coords.latitude, pos.coords.longitude, 16)
      },
      () => {
        setLocating(false)
        setError("Couldn't get your location (permission may be off). Pick the spot on the map instead.")
      },
      { enableHighAccuracy: true, timeout: 8000 },
    )
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const errs: Record<string, string> = {}
    if (!loc) errs.location = 'Pick the spot on the map, or use your location, before sending.'
    if (!severity) errs.severity = 'Choose how deep the water is — a rough guess is fine.'
    if (description.length > 280) errs.description = 'The note can be up to 280 characters.'
    setFieldErrors(errs)
    if (Object.keys(errs).length || !loc || !severity) return
    setSubmitting(true)
    setError(null)
    try {
      const res = await api.createIncident({ lat: loc.lat, lon: loc.lon, severity, category, description: description.trim() })
      setDone(res)
      app.refreshLive()
      app.setHighlightIncident(res.id)
      app.flyTo(res.lat, res.lon, 16)
      app.setReportLocation(null)
      setSeverity(null)
      setDescription('')
    } catch (err) {
      if (err instanceof ApiError && err.details.length) {
        setFieldErrors(Object.fromEntries(err.details.map((d) => [d.field === 'lat' || d.field === 'lon' ? 'location' : d.field, d.issue])))
      }
      setError(err instanceof ApiError ? err.message : "Your report didn't go through. Please try again.")
    } finally {
      setSubmitting(false)
    }
  }

  if (done) {
    return (
      <div className="space-y-4">
        <Card className="border-emerald-500/40 bg-emerald-500/5">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="h-6 w-6 shrink-0 text-emerald-400" />
            <div className="space-y-2">
              <p className="text-sm font-semibold text-white">Report submitted</p>
              <p className="text-xs text-slate-300">{done.message}</p>
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
                <ProvenanceBadge prov={done.provenance} /> {done.severityLabel} · zone {done.zoneId}
              </div>
            </div>
          </div>
        </Card>
        <Button variant="secondary" onClick={() => setDone(null)}>
          Report another spot
        </Button>
      </div>
    )
  }

  return (
    <form onSubmit={submit} className="space-y-5" noValidate>
      <div>
        <h2 className="text-base font-semibold text-white">Report flooding on a road</h2>
        <p className="mt-1 flex items-start gap-1.5 text-xs text-slate-400">
          <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0 text-emerald-400" />
          No name, phone number or account needed. Your report and its location are public, marked unverified until a responder checks it.
        </p>
      </div>

      <fieldset>
        <legend className="mb-2 text-[13px] font-semibold text-slate-200">Where is it?</legend>
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="secondary" size="sm" onClick={useMyLocation} loading={locating}>
            <LocateFixed className="h-3.5 w-3.5" /> Use my location
          </Button>
          <Button
            type="button"
            variant={app.pickMode === 'report' ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => app.setPickMode(app.pickMode === 'report' ? null : 'report')}
          >
            <Crosshair className="h-3.5 w-3.5" /> {app.pickMode === 'report' ? 'Now tap the map…' : 'Pick on map'}
          </Button>
        </div>
        <p className="tabular mt-2 text-xs text-slate-300">
          {loc ? `${loc.lat.toFixed(5)}, ${loc.lon.toFixed(5)}` : <span className="text-slate-500">No location selected</span>}
        </p>
        {fieldErrors.location && <p className="mt-1 text-xs text-rose-300">{fieldErrors.location}</p>}
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-[13px] font-semibold text-slate-200">How deep is the water?</legend>
        <div className="grid grid-cols-4 gap-2" role="radiogroup" aria-label="Water depth">
          {SEVERITIES.map((s) => (
            <button
              type="button"
              key={s.value}
              role="radio"
              aria-checked={severity === s.value}
              onClick={() => setSeverity(s.value)}
              className={cx(
                'flex flex-col items-center gap-1 rounded-lg border px-1 py-2 text-center transition-colors',
                severity === s.value ? 'border-cyan-300 bg-cyan-400/10' : 'border-line bg-ink-850 hover:border-ink-600',
              )}
            >
              <DepthIcon level={s.level} active={severity === s.value} />
              <span className="text-[11.5px] font-semibold text-slate-100">{s.label}</span>
              <span className="text-[10px] text-slate-500">{s.hint}</span>
            </button>
          ))}
        </div>
        {(fieldErrors.severity) && <p className="mt-1 text-xs text-rose-300">{fieldErrors.severity}</p>}
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-[13px] font-semibold text-slate-200">What's happening?</legend>
        <div className="flex flex-wrap gap-1.5">
          {Object.entries(CATEGORY_LABEL).map(([k, label]) => (
            <button
              type="button"
              key={k}
              aria-pressed={category === k}
              onClick={() => setCategory(k)}
              className={cx(
                'rounded-md border px-2.5 py-1 text-xs transition-colors',
                category === k ? 'border-cyan-300 bg-cyan-400/10 text-cyan-100' : 'border-line text-slate-300 hover:border-ink-600',
              )}
            >
              {label}
            </button>
          ))}
        </div>
        <label htmlFor="report-note" className="mt-3 block text-xs text-slate-400">
          Note (optional)
        </label>
        <textarea
          id="report-note"
          value={description}
          maxLength={280}
          onChange={(e) => setDescription(e.target.value)}
          rows={3}
          placeholder="e.g. Water above knee near the bus stop, two-wheelers turning back"
          className="mt-1 w-full rounded-lg border border-line bg-ink-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:border-cyan-400 focus:outline-none"
        />
        <div className="text-right text-[10.5px] text-slate-500">{description.length}/280</div>
        {fieldErrors.description && <p className="text-xs text-rose-300">{fieldErrors.description}</p>}
      </fieldset>

      {error && <ErrorNote>{error}</ErrorNote>}
      <Button type="submit" loading={submitting} className="w-full">
        <Send className="h-4 w-4" /> Send report
      </Button>
    </form>
  )
}
