import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { RouteResult, ShelterResult } from '../types/api'

const appStub = {
  reportLocation: { lat: 19.0435, lon: 72.8618 } as { lat: number; lon: number } | null,
  setReportLocation: vi.fn(),
  pickMode: null,
  setPickMode: vi.fn(),
  refreshLive: vi.fn(),
  setHighlightIncident: vi.fn(),
  flyTo: vi.fn(),
  selectedRoute: 'B',
  setSelectedRoute: vi.fn(),
  routeReq: { origin: null, destination: null, mode: 'walk' },
  setRouteReq: vi.fn(),
  setTab: vi.fn(),
}

vi.mock('../state/AppState', () => ({ useApp: () => appStub }))

const createIncident = vi.fn()
vi.mock('../services/api', async (orig) => {
  const mod = await orig<typeof import('../services/api')>()
  return { ...mod, api: { ...mod.api, createIncident: (...a: unknown[]) => createIncident(...a) } }
})

const { ReportPanel } = await import('../features/incidents/ReportPanel')
const { RouteResults } = await import('../features/routes/RoutePanel')
const { ShelterList } = await import('../features/shelters/SheltersPanel')

beforeEach(() => {
  vi.clearAllMocks()
  appStub.reportLocation = { lat: 19.0435, lon: 72.8618 }
})

describe('ReportPanel', () => {
  it('requires a depth before submitting', async () => {
    render(<ReportPanel />)
    fireEvent.click(screen.getByRole('button', { name: /send report/i }))
    expect(await screen.findByText('Choose how deep the water is — a rough guess is fine.')).toBeInTheDocument()
    expect(createIncident).not.toHaveBeenCalled()
  })

  it('requires a location', async () => {
    appStub.reportLocation = null
    render(<ReportPanel />)
    fireEvent.click(screen.getByRole('radio', { name: /knee-deep/i }))
    fireEvent.click(screen.getByRole('button', { name: /send report/i }))
    expect(await screen.findByText('Pick the spot on the map, or use your location, before sending.')).toBeInTheDocument()
  })

  it('submits a valid report and shows it as unverified', async () => {
    createIncident.mockResolvedValue({
      id: '1', lat: 19.0435, lon: 72.8618, zoneId: 'Z097', severity: 2, severityLabel: 'Knee-deep', category: 'WATERLOGGING',
      description: 'Water near bus stop', status: 'UNVERIFIED', source: 'COMMUNITY', createdAt: '2026-11-29T10:00:00Z',
      provenance: { class: 'COMMUNITY_REPORTED' }, message: 'Thank you. Your report is visible on the map as unverified until a responder checks it.',
    })
    render(<ReportPanel />)
    fireEvent.click(screen.getByRole('radio', { name: /knee-deep/i }))
    fireEvent.change(screen.getByLabelText(/note/i), { target: { value: 'Water near bus stop' } })
    fireEvent.click(screen.getByRole('button', { name: /send report/i }))
    await waitFor(() => expect(createIncident).toHaveBeenCalled())
    expect(createIncident.mock.calls[0][0]).toMatchObject({ lat: 19.0435, lon: 72.8618, severity: 2, category: 'WATERLOGGING' })
    expect(await screen.findByText('Report submitted')).toBeInTheDocument()
    expect(screen.getByText('Community reported')).toBeInTheDocument()
    expect(appStub.refreshLive).toHaveBeenCalled()
  })
})

const route = (id: 'A' | 'B' | 'C', role: 'RECOMMENDED' | 'FASTEST' | 'ALTERNATIVE', eta: number, exposure: number) => ({
  id, role, label: role === 'RECOMMENDED' ? 'Recommended (lower flood exposure)' : role === 'FASTEST' ? 'Fastest (ignores flood risk)' : 'Alternative',
  recommended: role === 'RECOMMENDED', lengthM: 3000, etaMin: eta, exposure, maxRisk: 0.8, highRiskM: role === 'FASTEST' ? 640 : 0,
  floodBlockedSegments: role === 'FASTEST' ? 1 : 0, closuresCrossed: 0, underpasses: 0, via: ['Sion Road'], segmentIds: [1, 2],
  geometry: [[19.04, 72.86], [19.05, 72.87]] as [number, number][],
})

describe('RouteResults', () => {
  it('compares routes and explains the choice', () => {
    const result: RouteResult = {
      mode: 'LIVE', travelMode: 'walk', confidence: 'MEDIUM', flags: [],
      snapped: { origin: { lat: 19.04, lon: 72.86, distanceM: 10 }, destination: { lat: 19.06, lon: 72.87, distanceM: 12 } },
      routes: [route('B', 'RECOMMENDED', 46, 0.18), route('A', 'FASTEST', 41, 0.47)],
      explanation: ['Recommended route takes 5 min longer.', 'It avoids 640 m of high-risk road.', 'Lower known flood exposure is not a guarantee of safety.'],
    }
    render(<RouteResults result={result} loading={false} error={null} ready />)
    expect(screen.getByText('Recommended (lower flood exposure)')).toBeInTheDocument()
    expect(screen.getByText('Fastest (ignores flood risk)')).toBeInTheDocument()
    expect(screen.getByText('Goes through 1 stretch with confirmed deep water')).toBeInTheDocument()
    expect(screen.getByText('It avoids 640 m of high-risk road.')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Fastest (ignores flood risk)'))
    expect(appStub.setSelectedRoute).toHaveBeenCalledWith('A')
  })

  it('shows an empty state until both points are chosen, and errors', () => {
    const { rerender } = render(<RouteResults result={null} loading={false} error={null} ready={false} />)
    expect(screen.getByText('Choose a start and destination')).toBeInTheDocument()
    rerender(<RouteResults result={null} loading={false} error="The start point is outside the pilot area." ready />)
    expect(screen.getByRole('alert')).toHaveTextContent('outside the pilot area')
  })
})

describe('ShelterList', () => {
  it('keeps unknown capacity unknown and labels demo sites', () => {
    const result: ShelterResult = {
      mode: 'LIVE', travelMode: 'walk', origin: { lat: 19.04, lon: 72.86 }, excluded: [{ id: 'SH9', name: 'Flooded School', reason: 'SITE_CRITICAL' }],
      shelters: [{
        id: 'SH1', name: 'Municipal School', type: 'school', lat: 19.05, lon: 72.87, zoneId: 'Z001', rank: 1, score: 78, etaMin: 12,
        distanceM: 900, capacity: null, occupancy: null, accessible: null, status: 'OPEN', verification: 'UNVERIFIED_CANDIDATE',
        demonstration: true, breakdown: {}, reasons: ['12 min walk on the lowest-exposure path (900 m)', 'capacity unknown'],
        provenance: { class: 'REFERENCE', demonstration: true },
      }],
    }
    render(<ShelterList result={result} loading={false} error={null} ready />)
    expect(screen.getByText('Capacity unknown')).toBeInTheDocument()
    expect(screen.getByText('Candidate site')).toBeInTheDocument()
    expect(screen.getByText('1 nearby site left out')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /route here/i }))
    expect(appStub.setTab).toHaveBeenCalledWith('route')
  })
})
