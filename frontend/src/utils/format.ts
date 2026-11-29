import type { Level, ProvenanceClass } from '../types/api'

export const LEVEL_COLOR: Record<Level, string> = {
  LOW: '#3b82f6',
  MODERATE: '#facc15',
  HIGH: '#f97316',
  CRITICAL: '#ef4444',
}

export const LEVEL_LABEL: Record<Level, string> = {
  LOW: 'Low',
  MODERATE: 'Moderate',
  HIGH: 'High',
  CRITICAL: 'Critical',
}

export const PROVENANCE_META: Record<ProvenanceClass, { label: string; color: string }> = {
  LIVE: { label: 'Live', color: '#22d3ee' },
  COMMUNITY_REPORTED: { label: 'Community reported', color: '#f59e0b' },
  VERIFIED: { label: 'Verified', color: '#10b981' },
  SIMULATED: { label: 'Simulated', color: '#a78bfa' },
  STALE: { label: 'Stale', color: '#fb7185' },
  UNAVAILABLE: { label: 'Unavailable', color: '#94a3b8' },
  REFERENCE: { label: 'Open data', color: '#94a3b8' },
}

export function rhoColor(rho: number): string {
  if (rho >= 0.75) return LEVEL_COLOR.CRITICAL
  if (rho >= 0.5) return LEVEL_COLOR.HIGH
  if (rho >= 0.25) return LEVEL_COLOR.MODERATE
  return '#38bdf8'
}

export function timeAgo(iso: string | Date | null | undefined, now = Date.now()): string {
  if (!iso) return 'unknown'
  const t = typeof iso === 'string' ? Date.parse(iso) : iso.getTime()
  const s = Math.max(0, Math.round((now - t) / 1000))
  if (s < 45) return 'just now'
  const m = Math.round(s / 60)
  if (m < 60) return `${m} min ago`
  const h = Math.round(m / 60)
  if (h < 48) return `${h} h ago`
  return `${Math.round(h / 24)} d ago`
}

export function clockIST(iso: string | Date | null | undefined): string {
  if (!iso) return '—'
  const d = typeof iso === 'string' ? new Date(iso) : iso
  return d.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata' }) + ' IST'
}

export function km(m: number): string {
  return m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m)} m`
}

export const CATEGORY_LABEL: Record<string, string> = {
  WATERLOGGING: 'Waterlogging',
  DRAIN_OVERFLOW: 'Drain overflow',
  ROAD_IMPASSABLE: 'Road impassable',
  PEOPLE_STRANDED: 'People stranded',
  OTHER: 'Other',
}

export const SHELTER_TYPE_LABEL: Record<string, string> = {
  school: 'School',
  college: 'College',
  community_centre: 'Community centre',
  social_facility: 'Social facility',
}

/** "1 report", "3 reports" — avoids "report(s)" in the interface. */
export function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`
}

/** Short Indian date-time, e.g. "29 Nov, 10:41 am". */
export function dateTimeIST(iso: string | null | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
    timeZone: 'Asia/Kolkata',
  })
}
