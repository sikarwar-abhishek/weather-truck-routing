import type { Checkpoint, RiskName } from '../types/api'

type Coord = [number, number] // lon, lat
const R = 3958.7613 // earth radius in miles, same as the backend

export function haversine(a: Coord, b: Coord): number {
  const rad = (d: number) => (d * Math.PI) / 180
  const dLat = rad(b[1] - a[1])
  const dLon = rad(b[0] - a[0])
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dLon / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(h))
}

export function cumulative(coords: Coord[]): number[] {
  const out = [0]
  for (let i = 1; i < coords.length; i++) out.push(out[i - 1] + haversine(coords[i - 1], coords[i]))
  return out
}

function pointAt(coords: Coord[], cum: number[], d: number): Coord {
  let i = cum.findIndex((c) => c > d) - 1
  if (i < 0) i = coords.length - 2
  const seg = cum[i + 1] - cum[i]
  const t = seg <= 0 ? 0 : (d - cum[i]) / seg
  return [coords[i][0] + (coords[i + 1][0] - coords[i][0]) * t, coords[i][1] + (coords[i + 1][1] - coords[i][1]) * t]
}

// Portion of the route between two distances along it.
export function slice(coords: Coord[], cum: number[], from: number, to: number): Coord[] {
  const out: Coord[] = [pointAt(coords, cum, from)]
  coords.forEach((c, i) => { if (cum[i] > from && cum[i] < to) out.push(c) })
  out.push(pointAt(coords, cum, to))
  return out
}

export interface RiskSegment { risk: RiskName | null; coords: Coord[] }

// Each checkpoint owns the stretch nearer to it than to its neighbours (same rule as the backend).
export function riskSegments(coords: Coord[], checkpoints: Checkpoint[]): RiskSegment[] {
  const cum = cumulative(coords)
  const total = cum[cum.length - 1]
  const ds = checkpoints.map((c) => c.distance_miles)
  return checkpoints.map((c, i) => {
    const from = i === 0 ? 0 : (ds[i - 1] + ds[i]) / 2
    const to = i === ds.length - 1 ? total : (ds[i] + ds[i + 1]) / 2
    return { risk: c.overall_risk, coords: slice(coords, cum, from, to) }
  })
}
