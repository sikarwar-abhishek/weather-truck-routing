import type { AnalysisRequest } from '../types/api'

export interface FormValues {
  origin: string
  destination: string
  departure: string // datetime-local value, in the user's timezone
  loadWeight: string
  interval: '10' | '25' | '50'
}

export type FormErrors = Partial<Record<keyof FormValues, string>>

export const FORECAST_WINDOW_DAYS = 7 // keep in sync with backend FORECAST_WINDOW_DAYS

export function validate(v: FormValues, now = new Date()): FormErrors {
  const e: FormErrors = {}
  if (!v.origin.trim()) e.origin = 'Enter an origin.'
  if (!v.destination.trim()) e.destination = 'Enter a destination.'
  if (v.origin.trim() && v.origin.trim().toLowerCase() === v.destination.trim().toLowerCase()) {
    e.destination = 'Destination must differ from the origin.'
  }
  const dep = new Date(v.departure)
  if (!v.departure || Number.isNaN(dep.getTime())) e.departure = 'Choose a departure time.'
  else if (dep.getTime() < now.getTime() - 3600_000) e.departure = 'Departure cannot be in the past.'
  else if (dep.getTime() > now.getTime() + FORECAST_WINDOW_DAYS * 86400_000) {
    e.departure = `Forecasts only cover the next ${FORECAST_WINDOW_DAYS} days.`
  }
  const w = Number(v.loadWeight)
  if (!v.loadWeight.trim() || !Number.isFinite(w) || w <= 0) e.loadWeight = 'Enter a load weight above 0 lb.'
  return e
}

// The browser parses datetime-local as local time; the API wants an unambiguous instant.
export function toRequest(v: FormValues): AnalysisRequest {
  return {
    origin: v.origin.trim(),
    destination: v.destination.trim(),
    departure_time: new Date(v.departure).toISOString(),
    load_weight_lb: Number(v.loadWeight),
    checkpoint_interval_miles: Number(v.interval) as 10 | 25 | 50,
  }
}

const pad = (n: number) => String(n).padStart(2, '0')

// Format a Date as a datetime-local input value (local time, minute precision).
export function toLocalInput(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function defaultDeparture(now = new Date()): string {
  const d = new Date(now.getTime() + 3600_000)
  d.setMinutes(0, 0, 0)
  return toLocalInput(d)
}
