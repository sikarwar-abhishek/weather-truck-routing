import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ForecastSlider } from './ForecastSlider'

afterEach(cleanup)

const heatmap = {
  start_time: '2026-12-15T08:00:00+00:00', hours: 48, points: [{ lat: 40, lon: -100 }],
  levels: Array.from({ length: 49 }, (_, h) => [h < 10 ? 0 : 3]),
}

describe('ForecastSlider', () => {
  it('spans 0 to 48 hours and reports changes', () => {
    const onHour = vi.fn()
    render(<ForecastSlider heatmap={heatmap} hour={0} onHour={onHour} visible onVisible={() => {}} />)
    const slider = screen.getByRole('slider') as HTMLInputElement
    expect([slider.min, slider.max]).toEqual(['0', '48'])
    fireEvent.change(slider, { target: { value: '12' } })
    expect(onHour).toHaveBeenCalledWith(12)
  })
  it('shows the selected frame as text', () => {
    render(<ForecastSlider heatmap={heatmap} hour={12} onHour={() => {}} visible onVisible={() => {}} />)
    expect(screen.getByText(/\+12 h/)).toBeTruthy()
    expect(screen.getByText('Worst: Severe at 1 of 1 sampled points.')).toBeTruthy()
  })
  it('disables the slider when the heatmap is hidden', () => {
    const onVisible = vi.fn()
    render(<ForecastSlider heatmap={heatmap} hour={0} onHour={() => {}} visible={false} onVisible={onVisible} />)
    expect((screen.getByRole('slider') as HTMLInputElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('checkbox'))
    expect(onVisible).toHaveBeenCalledWith(true)
  })
})
