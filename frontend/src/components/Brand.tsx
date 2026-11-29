/**
 * NIVARA mark: a hexagon (the zone unit the map is built from) holding two
 * contour lines (water and terrain) and one node (a safe point on the network).
 * Kept in sync with public/brand/nivara-mark.svg and public/favicon.svg.
 */
export function NivaraMark({ size = 32, className }: { size?: number; className?: string }) {
  return (
    <svg viewBox="0 0 32 32" width={size} height={size} className={className} aria-hidden>
      <path d="M16 2.5 27.7 9.25v13.5L16 29.5 4.3 22.75V9.25Z" fill="#0b1628" stroke="#22d3ee" strokeWidth="2" strokeLinejoin="round" />
      <path d="M9 13.4c2.3-1.9 4.7-1.9 7 0s4.7 1.9 7 0" fill="none" stroke="#e0f2fe" strokeWidth="2" strokeLinecap="round" />
      <path d="M9 18.4c2.3-1.9 4.7-1.9 7 0s4.7 1.9 7 0" fill="none" stroke="#22d3ee" strokeWidth="2" strokeLinecap="round" />
      <circle cx="16" cy="23.6" r="1.7" fill="#e0f2fe" />
    </svg>
  )
}

export function NivaraWordmark({ tagline = false }: { tagline?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <NivaraMark size={30} />
      <span className="leading-tight">
        <span className="block text-[15px] font-bold tracking-[0.22em] text-white">NIVARA</span>
        {tagline && <span className="hidden text-[10.5px] tracking-wide text-slate-400 lg:block">Intelligence for safer cities</span>}
      </span>
    </span>
  )
}
