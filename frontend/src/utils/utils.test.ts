import { describe, expect, it } from 'vitest'
import type { Checkpoint, RouteResult } from '../types/api'
import { formatDelta, formatDuration, formatMiles, formatRate } from './format'
import { cumulative, riskSegments } from './geometry'
import { errorMessage, orderRoutes } from './routes'
import { defaultDeparture, toLocalInput, toRequest, validate, type FormValues } from './validation'

const now = new Date('2026-12-15T12:00:00Z')
const ok: FormValues = { origin: 'Denver, CO', destination: 'Kansas City, MO', departure: toLocalInput(new Date(now.getTime() + 3 * 3600_000)), loadWeight: '38000', interval: '25' }

describe('validate', () => {
  it('accepts a good form', () => expect(validate(ok, now)).toEqual({}))
  it('requires origin and destination', () => {
    const e = validate({ ...ok, origin: ' ', destination: '' }, now)
    expect(e.origin).toBeTruthy(); expect(e.destination).toBeTruthy()
  })
  it('rejects identical places', () => expect(validate({ ...ok, destination: 'denver, co ' }, now).destination).toBeTruthy())
  it('rejects non-positive or non-numeric load', () => {
    for (const w of ['0', '-5', 'abc', '']) expect(validate({ ...ok, loadWeight: w }, now).loadWeight).toBeTruthy()
  })
  it('rejects departure in the past or beyond the window', () => {
    expect(validate({ ...ok, departure: toLocalInput(new Date(now.getTime() - 5 * 86400_000)) }, now).departure).toBeTruthy()
    expect(validate({ ...ok, departure: toLocalInput(new Date(now.getTime() + 30 * 86400_000)) }, now).departure).toBeTruthy()
    expect(validate({ ...ok, departure: '' }, now).departure).toBeTruthy()
  })
})

describe('request building', () => {
  it('sends a UTC instant, numeric weight and interval', () => {
    const r = toRequest(ok)
    expect(r.departure_time).toBe(new Date(ok.departure).toISOString())
    expect(r.load_weight_lb).toBe(38000); expect(r.checkpoint_interval_miles).toBe(25)
  })
  it('defaults departure to the next whole hour', () => expect(defaultDeparture(new Date(2026, 11, 15, 9, 20))).toBe('2026-12-15T10:00'))
})

describe('formatting', () => {
  it('durations', () => { expect(formatDuration(45)).toBe('45 min'); expect(formatDuration(548)).toBe('9 h 08 min') })
  it('miles', () => expect(formatMiles(603.24)).toBe('603.2 mi'))
  it('delta vs fastest', () => { expect(formatDelta(0)).toBe('Fastest'); expect(formatDelta(18)).toBe('+18 min vs fastest') })
  it('weather units', () => { expect(formatRate(47.2, 'mph')).toBe('47 mph'); expect(formatRate(0.12, 'in/hr')).toBe('0.12 in/hr') })
})

const route = (id: string, duration: number) => ({ id, duration_minutes: duration }) as RouteResult

describe('route ordering', () => {
  it('puts the recommended route first, then fastest-first', () => {
    const out = orderRoutes([route('a', 100), route('b', 300), route('c', 200)], 'b')
    expect(out.map((r) => r.id)).toEqual(['b', 'a', 'c'])
  })
  it('sorts by duration when nothing is recommended', () =>
    expect(orderRoutes([route('a', 300), route('b', 100)], null).map((r) => r.id)).toEqual(['b', 'a']))
})

describe('errorMessage', () => {
  it('maps known codes and falls back otherwise', () => {
    expect(errorMessage('GEOCODING_FAILED', 'x')).toContain('could not find')
    expect(errorMessage('SOMETHING_ELSE', 'raw')).toBe('raw')
  })
})

describe('riskSegments', () => {
  const coords: [number, number][] = [[0, 0], [0, 0.5], [0, 1]] // ~69 miles north
  const total = cumulative(coords)[2]
  const cp = (d: number, risk: Checkpoint['overall_risk']) => ({ distance_miles: d, overall_risk: risk }) as Checkpoint
  it('covers the whole route without gaps and keeps risks', () => {
    const segs = riskSegments(coords, [cp(0, 'LOW'), cp(total / 2, 'SEVERE'), cp(total, null)])
    expect(segs.map((s) => s.risk)).toEqual(['LOW', 'SEVERE', null])
    expect(segs[0].coords[0]).toEqual([0, 0])
    expect(segs[2].coords.at(-1)![1]).toBeCloseTo(1)
    for (let i = 1; i < segs.length; i++) expect(segs[i].coords[0][1]).toBeCloseTo(segs[i - 1].coords.at(-1)![1])
  })
})

import type { Heatmap } from '../types/api'
import { frameFeatures, frameLabel, frameSummary, hasHeatData } from './heatmap'

describe('heatmap frames', () => {
  const hm: Heatmap = {
    start_time: '2026-12-15T08:00:00+00:00', hours: 2,
    points: [{ lat: 40, lon: -100 }, { lat: 41, lon: -99 }, { lat: 42, lon: -98 }],
    levels: [[0, 4, null], [2, 2, 2], [null, null, null]],
  }
  it('maps risk levels to the plan heat weights and skips missing forecasts', () => {
    expect(frameFeatures(hm, 0).features.map((f) => f.properties!.level)).toEqual([0, 4])
    expect(frameFeatures(hm, 2).features).toEqual([])
  })
  it('clamps out-of-range hours', () => expect(frameFeatures(hm, 99).features).toHaveLength(0))
  it('describes a frame in words, not only colour', () => {
    expect(frameSummary(hm, 0)).toBe('Worst: No Travel at 1 of 2 sampled points.')
    expect(frameSummary(hm, 1)).toBe('Worst: High at 3 of 3 sampled points.')
    expect(frameSummary(hm, 2)).toBe('No forecast available for this hour.')
  })
  it('labels hours relative to departure', () => {
    expect(frameLabel(hm, 0)).toMatch(/^Departure/)
    expect(frameLabel(hm, 3)).toMatch(/^\+3 h/)
  })
  it('knows when there is nothing to draw', () => {
    expect(hasHeatData(hm)).toBe(true)
    expect(hasHeatData({ ...hm, levels: [[null]] })).toBe(false)
    expect(hasHeatData(undefined)).toBe(false)
  })
})
