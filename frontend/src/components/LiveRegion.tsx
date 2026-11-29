import { useEffect, useRef, useState } from 'react'
import { useApp } from '../state/AppState'

/** Announces newly arrived reports to screen-reader users. */
export function IncidentsLiveRegion() {
  const app = useApp()
  const seen = useRef<Set<string> | null>(null)
  const [msg, setMsg] = useState('')
  useEffect(() => {
    const ids = new Set(app.incidents.map((i) => i.id))
    if (seen.current) {
      const fresh = [...ids].filter((id) => !seen.current!.has(id)).length
      if (fresh > 0) setMsg(`${fresh} new waterlogging report${fresh > 1 ? 's' : ''} on the map.`)
    }
    seen.current = ids
  }, [app.incidents])
  return (
    <div className="sr-only" aria-live="polite">
      {msg}
    </div>
  )
}
