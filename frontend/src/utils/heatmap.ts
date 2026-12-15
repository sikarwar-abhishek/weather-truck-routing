import type { FeatureCollection } from 'geojson'
import type { Heatmap, RiskName } from '../types/api'
import { RISK_LABEL, RISK_ORDER } from './risk'

// Heat intensity per risk level (docs/PLAN.md section 9).
export const HEAT_WEIGHT = [0.1, 0.3, 0.55, 0.8, 1.0]

export function frameLabel(h: Heatmap, hour: number): string {
  const t = new Date(new Date(h.start_time).getTime() + hour * 3600_000)
  const when = t.toLocaleString('en-US', { weekday: 'short', hour: 'numeric' })
  return hour === 0 ? `Departure · ${when}` : `+${hour} h · ${when}`
}

// Points with no forecast are left out rather than drawn as "safe".
export function frameFeatures(h: Heatmap, hour: number): FeatureCollection {
  const row = h.levels[Math.min(Math.max(hour, 0), h.levels.length - 1)] ?? []
  return {
    type: 'FeatureCollection',
    features: h.points.flatMap((p, i) => (row[i] == null ? [] : [{
      type: 'Feature' as const,
      properties: { w: HEAT_WEIGHT[row[i]!] },
      geometry: { type: 'Point' as const, coordinates: [p.lon, p.lat] },
    }])),
  }
}

// Text equivalent of the colours, for screen readers and colour-blind users.
export function frameSummary(h: Heatmap, hour: number): string {
  const row = h.levels[Math.min(Math.max(hour, 0), h.levels.length - 1)] ?? []
  const known = row.filter((v): v is number => v != null)
  if (known.length === 0) return 'No forecast available for this hour.'
  const worst = Math.max(...known)
  const n = known.filter((v) => v === worst).length
  const label = RISK_LABEL[RISK_ORDER[worst] as RiskName]
  return `Worst: ${label} at ${n} of ${known.length} sampled points.`
}

export const hasHeatData = (h: Heatmap | undefined): boolean => !!h && h.levels.some((r) => r.some((v) => v != null))
