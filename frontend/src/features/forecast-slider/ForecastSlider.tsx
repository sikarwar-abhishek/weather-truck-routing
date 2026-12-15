import type { Heatmap } from '../../types/api'
import { frameLabel, frameSummary } from '../../utils/heatmap'

interface Props {
  heatmap: Heatmap
  hour: number
  onHour: (h: number) => void
  visible: boolean
  onVisible: (v: boolean) => void
}

export function ForecastSlider({ heatmap, hour, onHour, visible, onVisible }: Props) {
  return (
    <section className="forecast" aria-label="Forecast heatmap">
      <label className="toggle">
        <input type="checkbox" checked={visible} onChange={(e) => onVisible(e.target.checked)} /> Forecast risk heatmap
      </label>
      <input
        type="range" min={0} max={heatmap.hours} step={1} value={hour} disabled={!visible}
        aria-label="Hours after departure" aria-valuetext={frameLabel(heatmap, hour)}
        onChange={(e) => onHour(Number(e.target.value))}
      />
      <p className="forecast-label" aria-live="polite">
        <strong>{frameLabel(heatmap, hour)}</strong>
        <span>{frameSummary(heatmap, hour)}</span>
      </p>
    </section>
  )
}
