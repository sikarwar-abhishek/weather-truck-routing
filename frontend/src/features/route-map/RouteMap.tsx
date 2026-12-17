import type { FeatureCollection } from 'geojson'
import * as maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef } from 'react'
import type { AnalysisResponse, Checkpoint } from '../../types/api'
import { riskSegments } from '../../utils/geometry'
import { frameFeatures } from '../../utils/heatmap'
import { formatDateTime, formatMiles, formatRate } from '../../utils/format'
import { RISK_COLOR, RISK_LABEL, RISK_ORDER, RISK_SYMBOL } from '../../utils/risk'

// Vite bundles the worker and its shared chunk; without this the production build can't find it.
maplibregl.setWorkerUrl(workerUrl)

const STYLE = 'https://tiles.openfreemap.org/styles/liberty'
const EMPTY: FeatureCollection = { type: 'FeatureCollection', features: [] }

interface Props { analysis: AnalysisResponse | null; selectedId: string | null; heatHour: number; showHeat: boolean }

const colorMatch = (prop: string) => [
  'match', ['get', prop],
  ...Object.entries(RISK_COLOR).filter(([k]) => k !== 'UNAVAILABLE').flat(),
  RISK_COLOR.UNAVAILABLE,
] as unknown as maplibregl.ExpressionSpecification

function popupContent(c: Checkpoint, label: string): HTMLElement {
  const el = document.createElement('div')
  el.className = 'popup'
  const add = (text: string, strong = false) => {
    const p = document.createElement(strong ? 'strong' : 'p')
    p.textContent = text
    el.appendChild(p)
  }
  const risk = c.overall_risk ?? 'UNAVAILABLE'
  add(`${label} · ${formatMiles(c.distance_miles)} from origin`, true)
  add(`ETA ${formatDateTime(c.eta)}`)
  add(`${RISK_SYMBOL[risk]} ${RISK_LABEL[risk]}`)
  if (!c.weather) { add('Forecast unavailable for this checkpoint.'); return el }
  const w = c.weather
  add(`Forecast for ${formatDateTime(w.forecast_time)}`)
  add(`Wind ${formatRate(w.wind.value, w.wind.unit)} — ${RISK_LABEL[w.wind.risk]}${w.wind.load_override_applied ? ' (raised by load rule)' : ''}`)
  add(`Rain ${formatRate(w.rain.value, w.rain.unit)} — ${RISK_LABEL[w.rain.risk]}`)
  add(`Snow ${formatRate(w.snow.value, w.snow.unit)} — ${RISK_LABEL[w.snow.risk]}`)
  return el
}

export function RouteMap({ analysis, selectedId, heatHour, showHeat }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<maplibregl.Map | null>(null)
  const ready = useRef(false)
  const markers = useRef<maplibregl.Marker[]>([])
  const latest = useRef({ analysis, selectedId, heatHour, showHeat })

  // Heat frames only swap data in the existing source: no map or layer is rebuilt.
  const drawHeat = () => {
    const m = map.current
    const { analysis: a, heatHour: hour, showHeat: on } = latest.current
    if (!m || !ready.current) return
    ;(m.getSource('heat') as maplibregl.GeoJSONSource).setData(a && on ? frameFeatures(a.heatmap, hour) : EMPTY)
  }

  const draw = () => {
    const m = map.current
    const { analysis: a, selectedId: sel } = latest.current
    if (!m || !ready.current) return
    markers.current.forEach((x) => x.remove())
    markers.current = []
    const set = (id: string, data: FeatureCollection) => (m.getSource(id) as maplibregl.GeoJSONSource).setData(data)
    if (!a) { set('risk', EMPTY); set('checkpoints', EMPTY); return }

    const selected = a.routes.find((r) => r.id === sel) ?? a.routes[0]
    // Every route is drawn in risk colours; the selected one is listed last so it sits on top.
    const ordered = [...a.routes.filter((r) => r !== selected), selected]
    const flag = (r: typeof selected) => r === selected
    set('risk', { type: 'FeatureCollection', features: ordered.flatMap((r) =>
      riskSegments(r.geometry.coordinates, r.checkpoints).map((s) => ({
        type: 'Feature' as const, properties: { risk: s.risk ?? 'UNAVAILABLE', sel: flag(r) },
        geometry: { type: 'LineString' as const, coordinates: s.coords } }))) })
    set('checkpoints', { type: 'FeatureCollection', features: ordered.flatMap((r) =>
      r.checkpoints.map((c, i) => ({
        type: 'Feature' as const, properties: { risk: c.overall_risk ?? 'UNAVAILABLE', index: i, route: r.label, sel: flag(r) },
        geometry: { type: 'Point' as const, coordinates: [c.lon, c.lat] } }))) })

    const pin = (text: string, p: { lon: number; lat: number }) => {
      const el = document.createElement('div')
      el.className = 'pin'
      el.textContent = text
      markers.current.push(new maplibregl.Marker({ element: el }).setLngLat([p.lon, p.lat]).addTo(m))
    }
    pin('A', a.request.origin)
    pin('B', a.request.destination)

    const b = new maplibregl.LngLatBounds()
    selected.geometry.coordinates.forEach((c) => b.extend(c))
    m.fitBounds(b, { padding: 60, duration: 600 })
  }

  useEffect(() => {
    if (!box.current) return
    const m = new maplibregl.Map({ container: box.current, style: STYLE, center: [-98, 39], zoom: 3.5 })
    map.current = m
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    m.on('load', () => {
      m.addSource('heat', { type: 'geojson', data: EMPTY })
      m.addSource('risk', { type: 'geojson', data: EMPTY })
      m.addSource('checkpoints', { type: 'geojson', data: EMPTY })
      // Soft circles coloured by each point's own risk (a density heatmap would turn many Low points red).
      m.addLayer({ id: 'heat', type: 'circle', source: 'heat', paint: {
        'circle-color': ['match', ['get', 'level'],
          ...RISK_ORDER.flatMap((r, i) => [i, RISK_COLOR[r]]), RISK_COLOR.UNAVAILABLE] as unknown as maplibregl.ExpressionSpecification,
        'circle-radius': ['interpolate', ['exponential', 2], ['zoom'], 3, 5, 10, 640],
        'circle-blur': 0.9,
        'circle-opacity': 0.4,
      }, layout: { 'circle-sort-key': ['get', 'level'] } })
      m.addLayer({ id: 'risk-casing', type: 'line', source: 'risk', filter: ['get', 'sel'],
        layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#fff', 'line-width': 9 } })
      m.addLayer({ id: 'risk', type: 'line', source: 'risk', layout: { 'line-cap': 'butt', 'line-join': 'round' },
        paint: { 'line-color': colorMatch('risk'), 'line-width': ['case', ['get', 'sel'], 6, 3.5],
          'line-opacity': ['case', ['get', 'sel'], 1, 0.55] } })
      m.addLayer({ id: 'checkpoints', type: 'circle', source: 'checkpoints',
        paint: { 'circle-radius': ['case', ['get', 'sel'], 6, 3.5], 'circle-color': colorMatch('risk'),
          'circle-stroke-color': '#fff', 'circle-stroke-width': ['case', ['get', 'sel'], 2, 1],
          'circle-opacity': ['case', ['get', 'sel'], 1, 0.7] } })
      m.on('click', 'checkpoints', (e: maplibregl.MapLayerMouseEvent) => {
        const f = e.features?.[0]
        const a = latest.current.analysis
        if (!f || !a) return
        const route = a.routes.find((r) => r.label === f.properties.route)
        const c = route?.checkpoints[Number(f.properties.index)]
        if (!c) return
        new maplibregl.Popup({ maxWidth: '280px' }).setLngLat([c.lon, c.lat]).setDOMContent(popupContent(c, f.properties.route)).addTo(m)
      })
      m.on('mouseenter', 'checkpoints', () => { m.getCanvas().style.cursor = 'pointer' })
      m.on('mouseleave', 'checkpoints', () => { m.getCanvas().style.cursor = '' })
      ready.current = true
      draw()
      drawHeat()
    })
    return () => { ready.current = false; m.remove(); map.current = null }
  }, [])

  // Always keep the latest props for map callbacks; runs before the drawing effects below.
  useEffect(() => {
    latest.current = { analysis, selectedId, heatHour, showHeat }
  })

  // Update sources in place; the map itself is never recreated.
  useEffect(() => draw(), [analysis, selectedId])
  useEffect(() => drawHeat(), [analysis, heatHour, showHeat])

  return <div ref={box} className="map" role="region" aria-label="Route map" />
}
