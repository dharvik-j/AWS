import L from 'leaflet'

const svg = (inner: string, size: number) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24">${inner}</svg>`

export function shelterIcon(rank?: number, dimmed = false): L.DivIcon {
  const ranked = rank !== undefined
  const size = ranked ? 30 : 20
  const fill = ranked ? '#22d3ee' : dimmed ? '#334155' : '#2dd4bf'
  const label = ranked
    ? `<text x="12" y="15.5" text-anchor="middle" font-size="9" font-weight="700" fill="#06101f" font-family="Inter,sans-serif">${rank}</text>`
    : ''
  return L.divIcon({
    className: 'nv-marker',
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    html: svg(
      `<path d="M12 2l8 3v6c0 5-3.4 9.4-8 11-4.6-1.6-8-6-8-11V5l8-3z" fill="${fill}" stroke="#06101f" stroke-width="1.5"/>${label}`,
      size,
    ),
  })
}

export function historyIcon(): L.DivIcon {
  return L.divIcon({
    className: 'nv-marker',
    iconSize: [16, 16],
    iconAnchor: [8, 8],
    html: svg('<rect x="5" y="5" width="14" height="14" transform="rotate(45 12 12)" fill="#0b1220" stroke="#94a3b8" stroke-width="2"/>', 16),
  })
}

export function pinIcon(kind: 'origin' | 'destination' | 'report' | 'shelters'): L.DivIcon {
  const color = { origin: '#22d3ee', destination: '#f8fafc', report: '#f59e0b', shelters: '#2dd4bf' }[kind]
  const letter = { origin: 'A', destination: 'B', report: '!', shelters: 'S' }[kind]
  return L.divIcon({
    className: 'nv-marker',
    iconSize: [28, 36],
    iconAnchor: [14, 34],
    html: `<svg xmlns="http://www.w3.org/2000/svg" width="28" height="36" viewBox="0 0 28 36"><path d="M14 1C7 1 2 6 2 12.6 2 21.5 14 35 14 35s12-13.5 12-22.4C26 6 21 1 14 1z" fill="${color}" stroke="#06101f" stroke-width="2"/><text x="14" y="17" text-anchor="middle" font-size="12" font-weight="800" fill="#06101f" font-family="Inter,sans-serif">${letter}</text></svg>`,
  })
}

export function pulseIcon(color: string): L.DivIcon {
  return L.divIcon({
    className: 'nv-marker',
    iconSize: [40, 40],
    iconAnchor: [20, 20],
    html: `<div class="nv-pulse" style="width:40px;height:40px;border-radius:9999px;border:3px solid ${color}"></div>`,
  })
}
