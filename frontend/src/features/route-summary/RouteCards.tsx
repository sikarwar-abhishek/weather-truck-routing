import type { RouteResult } from '../../types/api'
import { formatDateTime, formatDelta, formatDuration, formatMiles } from '../../utils/format'
import { RISK_COLOR, RISK_LABEL, RISK_SYMBOL } from '../../utils/risk'
import { orderRoutes } from '../../utils/routes'

interface Props {
  routes: RouteResult[]
  recommendedId: string | null
  fastestId: string
  selectedId: string
  onSelect: (id: string) => void
}

export function RouteCards({ routes, recommendedId, fastestId, selectedId, onSelect }: Props) {
  return (
    <ol className="cards" aria-label="Route alternatives">
      {orderRoutes(routes, recommendedId).map((r) => {
        const max = r.summary.maximum_risk ?? 'UNAVAILABLE'
        return (
          <li key={r.id} className={`card${r.id === selectedId ? ' selected' : ''}`}>
            <div className="card-head">
              <h3>{r.label}</h3>
              {r.id === recommendedId && <span className="badge good">Recommended</span>}
              {r.id === fastestId && <span className="badge">Fastest</span>}
            </div>
            <p className="muted">
              {formatMiles(r.distance_miles)} · {formatDuration(r.duration_minutes)} · {formatDelta(r.duration_delta_minutes)}
            </p>
            <p className="muted">Arrives {formatDateTime(r.arrival_time)}</p>
            <p>
              Max risk:{' '}
              <span className="risk-chip" style={{ background: RISK_COLOR[max], color: max === 'MODERATE' ? '#222' : '#fff' }}>
                {RISK_SYMBOL[max]} {RISK_LABEL[max]}
              </span>
            </p>
            <dl className="miles">
              <div><dt>High</dt><dd>{formatMiles(r.summary.high_miles)}</dd></div>
              <div><dt>Severe</dt><dd>{formatMiles(r.summary.severe_miles)}</dd></div>
              <div><dt>No Travel</dt><dd>{formatMiles(r.summary.no_travel_miles)}</dd></div>
              {r.summary.unavailable_miles > 0 && <div><dt>No data</dt><dd>{formatMiles(r.summary.unavailable_miles)}</dd></div>}
            </dl>
            <button type="button" onClick={() => onSelect(r.id)} aria-pressed={r.id === selectedId}>
              {r.id === selectedId ? 'Shown on map' : 'Show on map'}
            </button>
          </li>
        )
      })}
    </ol>
  )
}
