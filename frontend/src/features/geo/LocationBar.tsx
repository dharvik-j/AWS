import { ChevronDown, LocateFixed, MapPin, Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api } from '../../services/api'
import { useApp } from '../../state/context'
import type { DistrictInfo, LocationResult, StateInfo } from '../../types/api'
import { cx } from '../../utils/cx'

const KIND_LABEL: Record<LocationResult['kind'], string> = {
  region: 'NIVARA region',
  city: 'City',
  district: 'District',
  state: 'State',
  UT: 'Union Territory',
}

/** Find any place in India: search, browse by state and district, or use the device location. */
export function LocationBar() {
  const app = useApp()
  const [q, setQ] = useState('')
  const [results, setResults] = useState<LocationResult[]>([])
  const [open, setOpen] = useState(false)
  const [browse, setBrowse] = useState(false)
  const boxRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (q.trim().length < 2) return
    const ctrl = new AbortController()
    const t = window.setTimeout(() => {
      api
        .searchLocations(q, ctrl.signal)
        .then((r) => {
          setResults(r.results)
          setOpen(true)
        })
        .catch(() => undefined)
    }, 200)
    return () => {
      ctrl.abort()
      window.clearTimeout(t)
    }
  }, [q])

  useEffect(() => {
    const close = (e: MouseEvent) => !boxRef.current?.contains(e.target as Node) && setOpen(false)
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const pick = (r: LocationResult) => {
    app.selectLocation(r)
    setQ('')
    setResults([])
    setOpen(false)
  }

  const here = () =>
    navigator.geolocation?.getCurrentPosition((pos) => app.selectPoint({ lat: pos.coords.latitude, lon: pos.coords.longitude }))

  const title = app.region ? app.region.name : app.place ? app.place.name : 'All of India'

  return (
    <div className="shrink-0 border-b border-line px-3 py-2" ref={boxRef}>
      <div className="flex items-center gap-2">
        <button
          onClick={() => app.setRegion(null)}
          className="shrink-0 rounded px-1.5 py-1 text-[11px] text-slate-400 hover:bg-ink-700 hover:text-white"
          title="Back to the map of India"
        >
          India
        </button>
        <span className="text-slate-600">/</span>
        <span className="min-w-0 flex-1 truncate text-xs font-medium text-slate-100" title={title}>
          {title}
        </span>
        <button onClick={here} className="rounded p-1 text-slate-400 hover:bg-ink-700 hover:text-white" aria-label="Use my location" title="Use my location">
          <LocateFixed className="h-3.5 w-3.5" />
        </button>
        <button
          onClick={() => setBrowse((b) => !b)}
          aria-expanded={browse}
          className="inline-flex items-center gap-1 rounded px-1.5 py-1 text-[11px] text-slate-400 hover:bg-ink-700 hover:text-white"
        >
          States <ChevronDown className={cx('h-3 w-3 transition-transform', browse && 'rotate-180')} />
        </button>
      </div>
      <div className="relative mt-1.5">
        <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" aria-hidden />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onFocus={() => results.length && setOpen(true)}
          placeholder="Search a city, district or state in India"
          aria-label="Search a place in India"
          className="w-full rounded-md border border-line bg-ink-900 py-1.5 pl-8 pr-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
        />
        {open && q.trim().length >= 2 && (
          <ul className="scroll-thin absolute inset-x-0 top-full z-[1000] mt-1 max-h-72 overflow-y-auto rounded-md border border-line bg-ink-850 py-1 shadow-xl" role="listbox">
            {results.length === 0 && <li className="px-3 py-2 text-xs text-slate-500">No matching place in India.</li>}
            {results.map((r) => (
              <li key={`${r.kind}-${r.id}`}>
                <button onClick={() => pick(r)} className="flex w-full items-start gap-2 px-3 py-1.5 text-left hover:bg-ink-700" role="option">
                  <MapPin className={cx('mt-0.5 h-3.5 w-3.5 shrink-0', r.kind === 'region' ? 'text-cyan-300' : 'text-slate-500')} aria-hidden />
                  <span className="min-w-0">
                    <span className="block truncate text-xs text-slate-100">{r.name}</span>
                    <span className="block text-[10.5px] text-slate-500">
                      {KIND_LABEL[r.kind]}
                      {r.state ? ` · ${r.state}` : ''}
                      {r.kind === 'region' ? ' · flood intelligence available' : ''}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {browse && <StateBrowser onDone={() => setBrowse(false)} />}
    </div>
  )
}

function StateBrowser({ onDone }: { onDone: () => void }) {
  const app = useApp()
  const [states, setStates] = useState<StateInfo[]>([])
  const [state, setState] = useState('')
  const [districts, setDistricts] = useState<DistrictInfo[]>([])

  useEffect(() => {
    api.states().then((r) => setStates(r.states)).catch(() => undefined)
  }, [])
  useEffect(() => {
    if (!state) return
    api.districts(state).then((r) => setDistricts(r.districts)).catch(() => undefined)
  }, [state])

  const chooseState = (id: string) => {
    setState(id)
    setDistricts([])
    const s = states.find((x) => x.id === id)
    if (s?.centre) app.selectLocation({ kind: s.type === 'UT' ? 'UT' : 'state', id: s.id, name: s.name, state: null, centre: s.centre, bbox: s.bbox })
  }
  const chooseDistrict = (id: string) => {
    const d = districts.find((x) => x.id === id)
    const s = states.find((x) => x.id === d?.state)
    if (d) {
      app.selectLocation({ kind: 'district', id: d.id, name: d.name, state: s?.name ?? null, centre: d.centre, bbox: d.bbox })
      onDone()
    }
  }

  return (
    <div className="mt-2 grid grid-cols-2 gap-2">
      <label className="text-[10.5px] text-slate-400">
        State / UT
        <select value={state} onChange={(e) => chooseState(e.target.value)} className="mt-0.5 w-full rounded-md border border-line bg-ink-900 px-2 py-1 text-xs text-slate-100">
          <option value="">Choose…</option>
          {states.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
              {s.type === 'UT' ? ' (UT)' : ''}
              {s.operationalRegions ? ' ●' : ''}
            </option>
          ))}
        </select>
      </label>
      <label className="text-[10.5px] text-slate-400">
        District
        <select disabled={!districts.length} value="" onChange={(e) => chooseDistrict(e.target.value)} className="mt-0.5 w-full rounded-md border border-line bg-ink-900 px-2 py-1 text-xs text-slate-100 disabled:opacity-50">
          <option value="">{state ? (districts.length ? 'Choose…' : 'Loading…') : 'Pick a state first'}</option>
          {districts.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
      </label>
      <p className="col-span-2 text-[10.5px] text-slate-500">● has a NIVARA region with flood intelligence. State and district boxes are approximate; boundaries are not drawn.</p>
    </div>
  )
}
