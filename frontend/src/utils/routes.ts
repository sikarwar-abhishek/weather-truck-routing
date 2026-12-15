import type { RouteResult } from '../types/api'

// Recommended first, then the rest fastest-first (stable for equal durations).
export function orderRoutes(routes: RouteResult[], recommendedId: string | null): RouteResult[] {
  return [...routes].sort((a, b) => {
    if (a.id === recommendedId) return -1
    if (b.id === recommendedId) return 1
    return a.duration_minutes - b.duration_minutes
  })
}

export function errorMessage(code: string, fallback: string): string {
  const known: Record<string, string> = {
    GEOCODING_FAILED: 'We could not find one of those places. Try a city and state, e.g. "Denver, CO".',
    ROUTES_UNAVAILABLE: 'No drivable truck route was found between those places.',
    PROVIDER_RATE_LIMITED: 'The routing or weather service is busy. Wait a moment and try again.',
    FORECAST_OUT_OF_RANGE: 'That departure is outside the available forecast window.',
    NETWORK_ERROR: fallback,
  }
  return known[code] ?? fallback
}
