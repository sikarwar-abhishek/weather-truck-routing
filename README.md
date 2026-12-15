# Weather-Aware Truck Routing

A React + Django app that fetches up to three alternative truck routes between two US places, places distance-based checkpoints along each route, looks up the **forecast at each checkpoint's estimated arrival time**, applies wind / rain / snow and load-weight rules, and recommends the safest route. A forecast heatmap with a 0–48 hour slider shows how risk changes along the corridor.

Original assignment plan: [docs/PLAN.md](docs/PLAN.md)

## Hosted application and walkthrough

- Hosted app: **not deployed yet** (deployment steps below)
- Loom walkthrough: **not recorded yet**
- Screenshot: _add after deployment_

## Architecture

```text
React (Vite, TypeScript, MapLibre, TanStack Query)
    |  POST /api/route-analyses/
    v
Django REST API
    +-- services/geocoding.py       OpenRouteService geocoding
    +-- services/routing.py         OpenRouteService directions (HGV)
    +-- services/checkpoints.py     pure: distance checkpoints, mile spans, ETAs
    +-- services/weather.py         Open-Meteo hourly forecast (batched, cached, concurrent)
    +-- services/risk.py            pure: thresholds + load overrides
    +-- services/recommendation.py  pure: aggregation + ranking
    +-- services/heatmap.py         pure: forecast-risk frames
    +-- services/analysis.py        orchestrates one request
    v
Normalised route-analysis response (one request, no database)
```

All third-party calls stay on the Django side so API keys are never in the browser and the risk logic has one implementation. `risk.py`, `checkpoints.py`, `recommendation.py` and `heatmap.py` are pure functions with no Django, HTTP or provider knowledge.

## Technology choices

| Area | Choice | Why |
|---|---|---|
| Backend | Django 6, Django REST Framework | Plan requirement; thin API over pure services |
| Frontend | React 19, TypeScript, Vite | Typed response, fast dev loop |
| Map | MapLibre GL + OpenFreeMap tiles | Native GeoJSON layers and heatmap; no map key |
| Server state | TanStack Query | Mutation state for loading and error handling |
| Routing / geocoding | OpenRouteService (`api.heigit.org`) | Free tier with an HGV profile |
| Weather | Open-Meteo | Free, no key, hourly mph / inch output, batched locations |
| Persistence | None | Analyses are stateless, as the plan allows |

## Local setup

Requirements: Python 3 (developed and tested on 3.14) and Node 22 (tested on 22.23).

```bash
cp .env.example .env        # then set ROUTING_API_KEY (free key from openrouteservice.org)

# backend
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                 # http://localhost:5173, proxies /api to :8000
```

## Environment variables

| Variable | Used by | Notes |
|---|---|---|
| `DJANGO_SECRET_KEY` | backend | Required unless `DJANGO_DEBUG=true`; the app refuses to start without one |
| `DJANGO_DEBUG` | backend | `true` for local development only |
| `DJANGO_ALLOWED_HOSTS` | backend | Comma-separated hosts |
| `CORS_ALLOWED_ORIGINS` | backend | Comma-separated frontend origins; keep restricted in production |
| `ROUTING_API_KEY` | backend | OpenRouteService key (geocoding + directions) |
| `FORECAST_WINDOW_DAYS` | backend | Furthest allowed departure, default 7 (frontend mirrors this value in `utils/validation.ts`) |
| `VITE_API_BASE_URL` | frontend | Backend origin for production builds; empty in dev (Vite proxy) |

`.env` is gitignored. Never commit keys.

## API contract

`POST /api/route-analyses/`

```json
{
  "origin": "Denver, CO",
  "destination": "Kansas City, MO",
  "departure_time": "2026-12-15T08:00:00-07:00",
  "load_weight_lb": 38000,
  "checkpoint_interval_miles": 25
}
```

Response (abridged; the TypeScript types in `frontend/src/types/api.ts` are the full contract):

```json
{
  "analysis_id": "uuid",
  "recommended_route_id": "route-1",
  "recommendation_reason": "Recommended because it has 25 fewer High miles than Route 2 (0 vs 25).",
  "fastest_route_id": "route-1",
  "routes": [{
    "id": "route-1", "label": "Route 1",
    "geometry": {"type": "LineString", "coordinates": []},
    "distance_miles": 608.0, "duration_minutes": 700, "arrival_time": "ISO-8601",
    "duration_delta_minutes": 0,
    "summary": {"low_miles": 558.0, "moderate_miles": 50.0, "high_miles": 0, "severe_miles": 0,
                "no_travel_miles": 0, "unavailable_miles": 0, "average_risk": 0.08, "maximum_risk": "MODERATE"},
    "checkpoints": [{"distance_miles": 75.0, "lat": 39.38, "lon": -103.89, "span_miles": 25.0,
                     "eta": "ISO-8601", "overall_risk": "LOW", "primary_conditions": [],
                     "weather": {"forecast_time": "ISO-8601", "forecast_offset_minutes": -26,
                                 "wind": {"value": 18.7, "unit": "mph", "risk": "LOW", "load_override_applied": false},
                                 "rain": {"value": 0.0, "unit": "in/hr", "risk": "LOW"},
                                 "snow": {"value": 0.0, "unit": "in/hr", "risk": "LOW"}}}]
  }],
  "heatmap": {"start_time": "ISO-8601", "hours": 48, "points": [{"lat": 0, "lon": 0}], "levels": [[0]]},
  "warnings": [{"code": "FEWER_ROUTES", "message": "..."}]
}
```

`GET /api/health/` returns `{"status": "ok"}`.

Errors are `{"error": {"code", "message", "details?"}}` with these codes:

| Code | HTTP | Meaning |
|---|---|---|
| `INVALID_INPUT` | 400 | Validation failed (including origin and destination resolving to the same place) |
| `GEOCODING_FAILED` | 422 | A place could not be found in the US |
| `ROUTES_UNAVAILABLE` | 404 | No drivable truck route |
| `FORECAST_OUT_OF_RANGE` | 422 | Defined but currently unused: an out-of-window departure returns `INVALID_INPUT`, and ETAs beyond the forecast become unavailable checkpoints |
| `PROVIDER_RATE_LIMITED` | 429 | A provider returned 429 |
| `UPSTREAM_SERVICE_ERROR` | 502 | Provider failure, timeout, or missing API key |

Partial weather failure is **not** an error: affected checkpoints are `weather: null` and a `WEATHER_PARTIALLY_UNAVAILABLE` warning is returned.

## Weather and route providers

- **OpenRouteService** (`api.heigit.org`): geocoding (`/pelias/v1/search`, US only) and directions (`/openrouteservice/v2/directions/driving-hgv/geojson`). The old `api.openrouteservice.org` host is shut down and returns 410.
- **Open-Meteo** (`api.open-meteo.com/v1/forecast`): hourly `wind_speed_10m`, `rain`, `snowfall`, requested in mph and inches, UTC. Up to 40 locations per request, 5 requests in parallel, cached 30 minutes per ~1 km cell (coordinates rounded to 2 decimals) so overlapping routes share data.
- All outbound calls have a 15 s timeout and one retry for timeouts and 5xx. Rate limits (429) are not retried. Logs contain only the provider name and status, never URLs or keys.

## Checkpoint generation

Checkpoints are placed every 10 / 25 / 50 miles of **geodesic (haversine) distance along the route geometry**, always including the origin and destination. A mark within 0.01 mi of the destination is treated as the destination. Positions are interpolated inside the geometry segment, so points never cut corners.

Each checkpoint owns the stretch of route nearer to it than to its neighbours (boundaries at midpoints, clipped to the route ends), so spans always sum to the route length and a short final leg is not overweighted.

## ETA calculation

`eta = departure + route_duration × checkpoint_distance / route_length`. This assumes constant average speed (the plan's accepted fallback), so ETAs drift on routes that mix highway and urban driving. The weather used is the forecast hour nearest the ETA, matched only if within 90 minutes; otherwise the checkpoint is "no data". The forecast timestamp and offset are returned for each checkpoint.

## Risk thresholds

Wind (mph, lower bound inclusive): `<25` Low, `25–<35` Moderate, `35–<45` High, `45–<55` Severe, `≥55` No Travel.

Rain (in/hr): `<0.10` Low, `0.10–0.25` Moderate, `>0.25–0.50` High, `>0.50–1.00` Severe, `>1.00` No Travel.

Snow (in/hr): `<0.5` Low, `0.5–1.0` Moderate, `>1.0–2.0` High, `>2.0–3.0` Severe, `>3.0` No Travel.

Checkpoint risk is the maximum of the three; tied conditions are all reported.

## Load overrides

Applied after the base wind classification and never lower it:

1. Wind ≥ 55 mph: No Travel for every load.
2. Wind 45–54 mph with a load over 30,000 lb: No Travel.
3. Wind 35–44 mph with a load over 40,000 lb: Severe.

## Recommendation algorithm

Routes are ranked lexicographically, lowest wins:

```text
(no_travel_miles, severe_miles, high_miles, average_risk, duration)
```

- Miles come from checkpoint spans. Average risk is distance-weighted over miles that have data.
- `no_travel_miles` is first because No Travel is worse than Severe (the plan's wording lists only Severe first).
- Average risk is compared strictly, as the assignment specifies; travel time only breaks ties. The one addition to the assignment's order is that No Travel miles are compared first.
- If more than 20% of any route's miles have no weather data, **no route is recommended** and the reason says why, instead of guessing.
- The reason text names the first criterion that separated the winner from the runner-up and the extra time versus the fastest route.

## Heatmap design

The heatmap shows forecast risk in a corridor around the trip. For every checkpoint of every route, the backend samples the checkpoint plus one point 15 miles to each side, perpendicular to the road (about 3x the weather lookups, still batched and cached). For each hour 0–48 after departure, each point gets its overall risk level from the same risk engine and load weight. All 49 frames ship in the analysis response (about 270 points × 49 frames on a 1,000-mile trip with three routes); moving the slider only swaps the data in the existing map source, so the map is never recreated. The browser draws soft circles coloured by each point's own risk level. A density heatmap layer was tried and rejected because many Low points overlapped into orange and red. Points with no forecast are omitted rather than drawn as safe. A text summary ("Worst: High at 3 of 40 sampled points") accompanies the colours. It shows forecast-model risk at sampled points, **not** radar or a continuous weather field. API responses are gzip-compressed.

## Assumptions and trade-offs

- Departure is entered in local time and sent as an ISO-8601 UTC instant; everything inside the backend is UTC.
- Weather values are hourly forecasts. Open-Meteo reports snowfall as snow depth per hour in inches, used directly as the snow rate.
- Alternatives: ORS refuses native alternative routes on long trips, so the backend asks for the plain best route plus "avoid tollways" and "avoid highways" variants in parallel. If that still gives fewer than three, it routes through a waypoint pushed sideways (25% of the route length, up to 120 mi) from the middle of the best route, on both sides, and keeps detours up to 1.8x the best duration. Routes are kept only if their paths differ by more than ~10%; it never pads with duplicates. Live checks on six US trips (27 to 784 miles) all returned 3 routes; a `FEWER_ROUTES` warning covers any trip that cannot. Some alternatives are long detours and the "avoid highways" variant can be an unrealistic truck route; they only win if they are safer.
- The HGV profile is used, but load weight is not sent to ORS as a routing restriction.
- Cache is Django's in-process memory cache: fine for one server, not shared between processes.
- The loading stages in the UI are paced by time (the backend is one request), not by real progress.

## Testing instructions

```bash
cd backend && . .venv/bin/activate && python -m pytest -q     # 134 tests, providers mocked
cd frontend && npm test -- --run                               # 26 tests (vitest)
cd frontend && npm run build && npm run lint
```

Backend tests cover every risk boundary and load override, recommendation tie-breaks, checkpoint geometry and ETAs, provider adapters (batching, caching, retries, partial failure), the heatmap frames, and the API (three routes, fewer than three, geocoding failure, timeout, partial weather, rate limit, out-of-range forecast). Frontend tests cover form validation, request building, formatting, route ordering and badges, risk segment slicing, heatmap frames and the slider.

There is no automated browser test; the map was verified manually against the live backend (Denver to Kansas City, Dallas to Atlanta, Chicago to Detroit).

## Deployment

- **Backend** (Render): `render.yaml` defines the service (`gunicorn`, 90 s timeout because an analysis can take 5–20 s). Set `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` (the frontend origin only) and `ROUTING_API_KEY` in the dashboard. `DJANGO_SECRET_KEY` is generated.
- **Frontend** (Vercel / Netlify): root `frontend`, build `npm run build`, output `dist`, env `VITE_API_BASE_URL=<backend origin>`.
- After deploying: check `/api/health/`, then run one analysis from a clean browser session.

## Known limitations

- ETA accuracy depends on the constant-speed assumption and the provider's duration; there is no traffic.
- Weather is forecast data, not observed road conditions, at hourly granularity.
- Heatmap resolution is limited to the sampled corridor points (each checkpoint and one 15 mi to either side).
- Routes from a general routing provider may ignore truck restrictions (height, weight, hazmat).
- Analyses of long trips take roughly 5–20 s; there is no progress streaming.
- The public ORS and Open-Meteo free tiers are rate-limited; heavy use will hit `PROVIDER_RATE_LIMITED`.
- Mobile layout is implemented with CSS and was checked only in a narrow desktop browser window, not on a real device.
- The production bundle is about 1.4 MB because of MapLibre and is not code-split.

## Future improvements

- Per-segment durations from the provider for more accurate ETAs.
- A denser corridor grid for the heatmap (more sample rows, fetched lazily per hour).
- Shared cache (Redis) and a persistent store for saved analyses.
- Send truck dimensions and weight to the routing provider.
- Browser end-to-end tests and code-splitting of the map bundle.
