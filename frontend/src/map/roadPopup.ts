import type { RoadDetail } from '../types/api'

const CONDITION_TEXT: Record<RoadDetail['condition'], { text: string; color: string }> = {
  CLOSED: { text: 'Closed by a responder', color: '#f87171' },
  CONFIRMED_DEEP_WATER: { text: 'Deep water confirmed by a responder', color: '#f87171' },
  VERIFIED_REPORT: { text: 'Flooding reported and checked', color: '#fb923c' },
  UNVERIFIED_REPORT: { text: 'Flooding reported, not yet checked', color: '#fbbf24' },
  NO_REPORTS: { text: 'No recent reports', color: '#94a3b8' },
}

export function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)
}

function age(min: number): string {
  return min < 90 ? `${min} min ago` : `${(min / 60).toFixed(1)} h ago`
}

/** Popup for a road segment: its condition, the reports linked to it and how much they can be trusted. */
export function roadPopupHtml(r: RoadDetail): string {
  const cond = CONDITION_TEXT[r.condition]
  const kind = [r.roadType.replace('_', ' '), r.underpass && 'underpass', r.bridge && 'bridge/flyover'].filter(Boolean).join(' · ')
  const reports = r.reports
    .slice(0, 4)
    .map(
      (p) =>
        `<li>${escapeHtml(p.severityLabel)} · ${p.status === 'VERIFIED' ? 'checked' : 'unchecked'} · ${age(p.ageMin)}${p.stale ? ' (stale)' : ''} · ${p.confidence.toLowerCase()} confidence</li>`,
    )
    .join('')
  const blocked = r.blockedFor.length ? `<div style="color:#f87171">Routes avoid it for: ${r.blockedFor.join(', ')}</div>` : ''
  return `<b>${escapeHtml(r.name ?? 'Unnamed road')}</b>
<div style="color:#94a3b8;font-size:11px">${escapeHtml(kind)} · ${r.lengthM} m</div>
<div style="margin-top:6px;color:${cond.color};font-weight:600">${cond.text}</div>
${r.closure ? `<div>Reason: ${escapeHtml(r.closure.reason)}</div>` : ''}
<div>Flood risk on this stretch: <b>${Math.round(r.risk * 100)}%</b></div>
${blocked}
${reports ? `<div style="margin-top:6px">Linked reports:</div><ul style="margin:2px 0 0 14px;padding:0">${reports}</ul>` : ''}
<div style="margin-top:6px;color:#94a3b8;font-size:11px">${escapeHtml(r.note)}</div>`
}
