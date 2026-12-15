// Mirrors the Django response (docs/PLAN.md section 7). Keep in sync with routing/services/analysis.py.
export type RiskName = 'LOW' | 'MODERATE' | 'HIGH' | 'SEVERE' | 'NO_TRAVEL'

export interface Place { name: string; lat: number; lon: number }

export interface Condition {
  value: number
  unit: string
  risk: RiskName
  load_override_applied?: boolean
}

export interface CheckpointWeather {
  forecast_time: string
  forecast_offset_minutes: number
  wind: Condition
  rain: Condition
  snow: Condition
}

export interface Checkpoint {
  distance_miles: number
  lat: number
  lon: number
  span_miles: number
  eta: string
  weather: CheckpointWeather | null
  overall_risk: RiskName | null
  primary_conditions: string[]
}

export interface RouteSummary {
  low_miles: number
  moderate_miles: number
  high_miles: number
  severe_miles: number
  no_travel_miles: number
  unavailable_miles: number
  average_risk: number | null
  maximum_risk: RiskName | null
  checkpoint_counts: Record<RiskName, number>
  unavailable_checkpoints: number
}

export interface RouteResult {
  id: string
  label: string
  geometry: { type: 'LineString'; coordinates: [number, number][] }
  distance_miles: number
  duration_minutes: number
  arrival_time: string
  duration_delta_minutes: number
  summary: RouteSummary
  checkpoints: Checkpoint[]
}

export interface Heatmap {
  start_time: string // departure floored to the hour, UTC
  hours: number // frames cover 0..hours inclusive
  points: { lat: number; lon: number }[]
  levels: (number | null)[][] // levels[hour][point] = risk 0 (Low) .. 4 (No Travel); null = no forecast
}

export interface Warning { code: string; message: string }

export interface AnalysisResponse {
  analysis_id: string
  request: {
    origin: Place
    destination: Place
    departure_time: string
    load_weight_lb: number
    checkpoint_interval_miles: number
  }
  recommended_route_id: string | null
  recommendation_reason: string
  fastest_route_id: string
  routes: RouteResult[]
  heatmap: Heatmap
  warnings: Warning[]
}

export interface AnalysisRequest {
  origin: string
  destination: string
  departure_time: string // ISO-8601 in UTC
  load_weight_lb: number
  checkpoint_interval_miles: 10 | 25 | 50
}
