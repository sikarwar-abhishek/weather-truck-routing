import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { RouteResult } from '../../types/api'
import { RouteCards } from './RouteCards'

afterEach(cleanup)

const mk = (id: string, label: string, duration: number, delta: number, max: RouteResult['summary']['maximum_risk']): RouteResult => ({
  id, label, duration_minutes: duration, duration_delta_minutes: delta, distance_miles: 600, arrival_time: '2026-12-16T18:00:00Z',
  geometry: { type: 'LineString', coordinates: [] }, checkpoints: [],
  summary: { low_miles: 500, moderate_miles: 50, high_miles: 25, severe_miles: 0, no_travel_miles: 0, unavailable_miles: 0,
    average_risk: 0.2, maximum_risk: max, checkpoint_counts: { LOW: 0, MODERATE: 0, HIGH: 0, SEVERE: 0, NO_TRAVEL: 0 }, unavailable_checkpoints: 0 },
})
const routes = [mk('r1', 'Route 1', 600, 0, 'HIGH'), mk('r2', 'Route 2', 720, 120, 'LOW')]

describe('RouteCards', () => {
  it('lists the recommended route first with both badges in the right places', () => {
    render(<RouteCards routes={routes} recommendedId="r2" fastestId="r1" selectedId="r2" onSelect={() => {}} />)
    const cards = screen.getAllByRole('listitem')
    expect(cards[0].textContent).toContain('Route 2')
    expect(cards[0].textContent).toContain('Recommended')
    expect(cards[1].textContent).toContain('Fastest')
    expect(cards[1].textContent).not.toContain('Recommended')
  })
  it('shows risk as text, not only colour', () => {
    render(<RouteCards routes={routes} recommendedId="r2" fastestId="r1" selectedId="r2" onSelect={() => {}} />)
    expect(screen.getByText(/High/, { selector: '.risk-chip' })).toBeTruthy()
  })
  it('selecting a route calls back with its id and marks it', () => {
    const onSelect = vi.fn()
    render(<RouteCards routes={routes} recommendedId="r2" fastestId="r1" selectedId="r2" onSelect={onSelect} />)
    fireEvent.click(screen.getByRole('button', { name: 'Show on map' }))
    expect(onSelect).toHaveBeenCalledWith('r1')
    expect(screen.getByRole('button', { name: 'Shown on map' }).getAttribute('aria-pressed')).toBe('true')
  })
})
