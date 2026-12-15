import { RISK_COLOR, RISK_LABEL, RISK_ORDER, RISK_SYMBOL } from '../utils/risk'

export function Legend() {
  return (
    <ul className="legend" aria-label="Risk legend">
      {[...RISK_ORDER, 'UNAVAILABLE' as const].map((r) => (
        <li key={r}><span className="swatch" style={{ background: RISK_COLOR[r] }} aria-hidden="true" />{RISK_SYMBOL[r]} {RISK_LABEL[r]}</li>
      ))}
    </ul>
  )
}
