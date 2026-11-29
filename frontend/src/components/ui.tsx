import { AlertTriangle, Loader2 } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import type { Level, Provenance, ProvenanceClass } from '../types/api'
import { LEVEL_COLOR, LEVEL_LABEL, PROVENANCE_META } from '../utils/format'

export function cx(...parts: (string | false | null | undefined)[]) {
  return parts.filter(Boolean).join(' ')
}

export function ProvenanceBadge({ prov, cls, compact }: { prov?: Provenance; cls?: ProvenanceClass; compact?: boolean }) {
  const c = (cls ?? prov?.class ?? 'UNAVAILABLE') as ProvenanceClass
  const meta = PROVENANCE_META[c]
  const demo = prov?.demonstration
  return (
    <span
      title={prov?.source ?? meta.label}
      className={cx(
        'inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-wide',
        c === 'SIMULATED' && 'border-dashed',
      )}
      style={{ color: meta.color, borderColor: `${meta.color}66`, background: `${meta.color}14` }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: meta.color }} />
      {compact ? meta.label.split(' ')[0] : meta.label}
      {demo && <span className="text-slate-300">· demo</span>}
    </span>
  )
}

export function LevelBadge({ level, score }: { level: Level; score?: number }) {
  const color = LEVEL_COLOR[level]
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-semibold"
      style={{ color, background: `${color}1f`, border: `1px solid ${color}55` }}
    >
      {LEVEL_LABEL[level]}
      {score !== undefined && <span className="tabular text-slate-200">{score}</span>}
    </span>
  )
}

export function Button({
  variant = 'primary',
  size = 'md',
  loading,
  className,
  children,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'success'
  size?: 'sm' | 'md'
  loading?: boolean
}) {
  const styles = {
    primary: 'bg-cyan-400 text-ink-950 hover:bg-cyan-300 font-semibold',
    secondary: 'bg-ink-700 text-slate-100 hover:bg-ink-600 border border-line',
    ghost: 'text-slate-300 hover:bg-ink-700 hover:text-white',
    danger: 'bg-rose-500/15 text-rose-300 border border-rose-500/40 hover:bg-rose-500/25',
    success: 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/25',
  }[variant]
  return (
    <button
      {...rest}
      disabled={rest.disabled || loading}
      className={cx(
        'inline-flex items-center justify-center gap-1.5 rounded-lg transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-300 disabled:cursor-not-allowed disabled:opacity-50',
        size === 'sm' ? 'px-2.5 py-1.5 text-xs' : 'px-3.5 py-2 text-sm',
        styles,
        className,
      )}
    >
      {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />}
      {children}
    </button>
  )
}

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cx('rounded-xl border border-line bg-ink-850/80 p-3.5', className)}>{children}</div>
}

export function SectionTitle({ icon, children, right }: { icon?: ReactNode; children: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-2.5 flex items-center justify-between gap-2">
      <h3 className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-slate-400">
        {icon}
        {children}
      </h3>
      {right}
    </div>
  )
}

export function ErrorNote({ children, onRetry }: { children: ReactNode; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-200">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <div className="flex-1">{children}</div>
      {onRetry && (
        <button className="font-semibold text-rose-100 underline-offset-2 hover:underline" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx('animate-pulse rounded-md bg-ink-700/70', className)} />
}

export function EmptyState({ icon, title, children }: { icon: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-line px-4 py-6 text-center">
      <div className="text-slate-500">{icon}</div>
      <p className="text-sm font-medium text-slate-200">{title}</p>
      {children && <div className="text-xs text-slate-400">{children}</div>}
    </div>
  )
}

export function Meter({ value, color, label }: { value: number; color: string; label?: string }) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-ink-700" role="meter" aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
      <div className="h-full rounded-full" style={{ width: `${Math.max(2, Math.min(100, value * 100))}%`, background: color }} />
    </div>
  )
}

export function Segmented<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T
  options: { value: T; label: ReactNode }[]
  onChange: (v: T) => void
  label: string
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-lg border border-line bg-ink-900 p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={cx(
            'inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors',
            value === o.value ? 'bg-ink-600 text-white' : 'text-slate-400 hover:text-slate-200',
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}
