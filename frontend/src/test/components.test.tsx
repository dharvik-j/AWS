import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { LevelBadge, ProvenanceBadge } from '../components/ui'
import { DEFAULT_SCENARIO } from '../state/AppState'
import { ScenarioControls } from '../features/simulator/SimulatorPanel'
import { timeAgo } from '../utils/format'

describe('badges', () => {
  it('labels every provenance class distinctly', () => {
    render(
      <>
        <ProvenanceBadge cls="LIVE" />
        <ProvenanceBadge cls="COMMUNITY_REPORTED" />
        <ProvenanceBadge cls="VERIFIED" />
        <ProvenanceBadge cls="SIMULATED" />
        <ProvenanceBadge cls="STALE" />
        <ProvenanceBadge cls="UNAVAILABLE" />
      </>,
    )
    for (const label of ['Live', 'Community reported', 'Verified', 'Simulated', 'Stale', 'Unavailable']) {
      expect(screen.getByText(label)).toBeInTheDocument()
    }
  })

  it('marks demonstration data', () => {
    render(<ProvenanceBadge prov={{ class: 'REFERENCE', demonstration: true }} />)
    expect(screen.getByText('· demo')).toBeInTheDocument()
  })

  it('shows the risk level with its score', () => {
    render(<LevelBadge level="CRITICAL" score={82} />)
    expect(screen.getByText('Critical')).toBeInTheDocument()
    expect(screen.getByText('82')).toBeInTheDocument()
  })
})

describe('scenario controls', () => {
  it('applies a rainfall preset', () => {
    const onChange = vi.fn()
    render(<ScenarioControls scenario={DEFAULT_SCENARIO} onChange={onChange} />)
    fireEvent.click(screen.getByRole('button', { name: 'Extreme' }))
    expect(onChange).toHaveBeenCalledWith({ rainfall: { intensityMmHr: 120, accumulated24hMm: 400 } })
  })

  it('changes rainfall intensity and incident count with sliders', () => {
    const onChange = vi.fn()
    render(<ScenarioControls scenario={DEFAULT_SCENARIO} onChange={onChange} />)
    fireEvent.change(screen.getByLabelText('Intensity'), { target: { value: '90' } })
    expect(onChange).toHaveBeenLastCalledWith({ rainfall: { intensityMmHr: 90, accumulated24hMm: 120 } })
    fireEvent.change(screen.getByLabelText('Number of reports'), { target: { value: '12' } })
    expect(onChange).toHaveBeenLastCalledWith({ incidents: { ...DEFAULT_SCENARIO.incidents, count: 12 } })
  })

  it('sets simulated report depth', () => {
    const onChange = vi.fn()
    render(<ScenarioControls scenario={DEFAULT_SCENARIO} onChange={onChange} />)
    fireEvent.click(screen.getByRole('radio', { name: 'Waist' }))
    expect(onChange).toHaveBeenLastCalledWith({ incidents: { ...DEFAULT_SCENARIO.incidents, severity: 3 } })
  })
})

describe('formatting', () => {
  it('formats relative times', () => {
    const now = Date.parse('2026-11-29T10:00:00Z')
    expect(timeAgo('2026-11-29T09:59:50Z', now)).toBe('just now')
    expect(timeAgo('2026-11-29T09:30:00Z', now)).toBe('30 min ago')
    expect(timeAgo('2026-11-29T06:00:00Z', now)).toBe('4 h ago')
  })
})
