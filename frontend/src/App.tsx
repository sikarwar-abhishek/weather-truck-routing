import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { ApiError, postAnalysis } from './api/client'
import type { AnalysisRequest } from './types/api'
import { Legend } from './components/Legend'
import { LoadingStages } from './components/LoadingStages'
import { ForecastSlider } from './features/forecast-slider/ForecastSlider'
import { RouteForm } from './features/route-form/RouteForm'
import { RouteMap } from './features/route-map/RouteMap'
import { RouteCards } from './features/route-summary/RouteCards'
import { hasHeatData } from './utils/heatmap'
import { errorMessage } from './utils/routes'

export default function App() {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [heatHour, setHeatHour] = useState(0)
  const [showHeat, setShowHeat] = useState(true)
  const analysis = useMutation({
    mutationFn: (req: AnalysisRequest) => postAnalysis(req),
    onSuccess: (data) => {
      setSelectedId(data.recommended_route_id ?? data.fastest_route_id)
      setHeatHour(0)
    },
  })
  const data = analysis.data ?? null
  const err = analysis.error instanceof ApiError ? analysis.error : null

  return (
    <div className="layout">
      <aside className="side">
        <h1>Weather-aware truck routing</h1>
        <RouteForm busy={analysis.isPending} onSubmit={(req) => analysis.mutate(req)} />
        {!data && !err && !analysis.isPending && (
          <p className="panel muted">
            Enter a trip to compare up to three truck routes by forecast wind, rain and snow at each checkpoint's arrival time.
          </p>
        )}
        {analysis.isPending && <LoadingStages />}
        {err && <p className="panel error" role="alert">{errorMessage(err.code, err.message)}</p>}
        {data && (
          <>
            <section className="panel" aria-live="polite">
              <h2>{data.recommended_route_id ? 'Recommendation' : 'No recommendation'}</h2>
              <p>{data.recommendation_reason}</p>
              {data.warnings.map((w) => <p key={w.code} className="warning" role="note">⚠ {w.message}</p>)}
            </section>
            <RouteCards routes={data.routes} recommendedId={data.recommended_route_id} fastestId={data.fastest_route_id}
              selectedId={selectedId ?? data.routes[0].id} onSelect={setSelectedId} />
          </>
        )}
      </aside>
      <main className="mapwrap">
        <RouteMap analysis={data} selectedId={selectedId} heatHour={heatHour} showHeat={showHeat} />
        {data && hasHeatData(data.heatmap) && (
          <ForecastSlider heatmap={data.heatmap} hour={heatHour} onHour={setHeatHour} visible={showHeat} onVisible={setShowHeat} />
        )}
        <Legend />
      </main>
    </div>
  )
}
