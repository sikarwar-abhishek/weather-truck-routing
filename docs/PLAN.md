# Weather-Aware Truck Routing Assignment Plan

## Summary

Build a React and Django application that retrieves three alternative truck routes, creates distance-based checkpoints, requests forecast weather for each checkpoint’s estimated arrival time, applies the supplied weather and load rules, and recommends the safest route.

The best implementation strategy is:

- **Frontend:** React, TypeScript, MapLibre GL or Mapbox GL, TanStack Query
- **Backend:** Django, Django REST Framework, Python service modules
- **Routing and geocoding:** A commercial routing API that supports alternatives
- **Weather:** An hourly forecast API that accepts latitude and longitude
- **Deployment:** Vercel or Netlify for React; Render, Railway, or Fly.io for Django
- **Persistence:** PostgreSQL in production, although route analyses can initially be stateless

Spend most of the available time on the two areas worth 80% of the score: correct route/weather logic and a responsive map experience. Avoid authentication, user accounts, admin panels, and other features that do not support the brief.

## 1. Scope and Assumptions

### Required user inputs

The route form should collect:

- Origin
- Destination
- Departure date and time
- Load weight in pounds
- Checkpoint interval: 10, 25, or 50 miles

Use **25 miles as the default**. A 10-mile interval produces more accurate risk estimates but makes more weather requests. A 50-mile interval is faster but can miss local weather conditions.

### Important assumptions to document

1. The departure time is entered in the user’s local timezone and converted to UTC before being sent to Django.
2. The routing API’s duration is used to estimate movement along each route.
3. Checkpoint arrival times are based on proportional progress through the route unless segment-level duration data is available.
4. Weather values are selected from the forecast period nearest to each checkpoint ETA.
5. A checkpoint’s overall risk is the worst risk among wind, rain, and snow after applying load-related wind overrides.
6. The miles associated with a checkpoint represent the route interval around that checkpoint.
7. “Severe miles” should include miles classified as Severe and optionally be reported separately from No Travel miles. For recommendation purposes, No Travel must rank worse than Severe.
8. Forecast data beyond the weather provider’s supported window should return a clear validation or unavailable state.
9. The heatmap is a forecast-risk visualisation along the route corridor, not a complete meteorological radar product.

## 2. Proposed Architecture

```text
React application
    |
    | POST /api/route-analyses/
    v
Django REST API
    |
    +-- Geocoding service
    +-- Routing service
    +-- Geometry/checkpoint service
    +-- Weather service
    +-- Risk engine
    +-- Recommendation engine
    |
    v
Normalised route-analysis response
```

Keep third-party API calls on the Django side. This protects API keys, centralises error handling, and ensures that the risk calculation has one authoritative implementation.

### Frontend responsibilities

- Capture and validate inputs
- Send one analysis request
- Render routes and checkpoints
- Show route summaries and recommendation reasons
- Display checkpoint details
- Control the forecast slider
- Render the corridor heatmap
- Handle loading, partial data, and failures

### Backend responsibilities

- Validate the request
- Geocode origin and destination
- Retrieve three route alternatives
- Decode and normalise route geometry
- Generate checkpoints by distance
- Calculate checkpoint ETAs
- Fetch and cache weather forecasts
- Apply weather and load rules
- Aggregate route risk
- Rank the routes
- Return a frontend-friendly response

## 3. Suggested Project Structure

### Repository structure

```text
weather-truck-routing/
├── backend/
│   ├── config/
│   ├── routing/
│   │   ├── api/
│   │   │   ├── serializers.py
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── services/
│   │   │   ├── geocoding.py
│   │   │   ├── routing.py
│   │   │   ├── checkpoints.py
│   │   │   ├── weather.py
│   │   │   ├── risk.py
│   │   │   └── recommendation.py
│   │   ├── tests/
│   │   │   ├── test_checkpoints.py
│   │   │   ├── test_risk.py
│   │   │   ├── test_recommendation.py
│   │   │   └── test_api.py
│   │   └── models.py
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── route-form/
│   │   │   ├── route-map/
│   │   │   ├── route-summary/
│   │   │   └── forecast-slider/
│   │   ├── types/
│   │   └── utils/
│   ├── package.json
│   └── vite.config.ts
├── .env.example
├── README.md
└── docker-compose.yml
```

### Design principle

Keep the risk and recommendation modules as pure functions. They should not know anything about Django, HTTP, maps, or weather providers. This makes the most important logic easy to test.

## 4. Data Flow

### Step 1: Validate the request

Example request:

```json
{
  "origin": "Denver, CO",
  "destination": "Kansas City, MO",
  "departure_time": "2026-12-15T08:00:00-07:00",
  "load_weight_lb": 38000,
  "checkpoint_interval_miles": 25
}
```

Validation rules:

- Origin and destination cannot be empty.
- Departure must fall within the available forecast window.
- Load weight must be positive.
- Checkpoint interval must be 10, 25, or 50 miles.
- Origin and destination must not resolve to effectively the same point.

### Step 2: Geocode both locations

Resolve each place into:

- Latitude
- Longitude
- Normalised display name

Return a user-friendly validation error if either location cannot be resolved.

### Step 3: Retrieve three alternative routes

Request up to three routes between the two coordinates. Normalise each route into:

- Provider route ID
- Encoded or GeoJSON geometry
- Total distance
- Total duration
- Route bounds
- Segment information, if available

If the provider returns fewer than three meaningfully distinct alternatives, display what is available and explain that only that number was returned. Do not duplicate a route merely to reach three.

### Step 4: Generate checkpoints

Create points along each route at the selected interval:

```text
0, 25, 50, 75, ... final route distance
```

Always include:

- The origin
- Every full interval point
- The destination

Use geodesic distance along the route geometry rather than interpolating directly between origin and destination.

For each checkpoint, retain:

- Route-relative distance
- Latitude and longitude
- Previous and next geometry indices
- Associated route-mile span

### Step 5: Calculate checkpoint ETAs

Best option:

1. Use segment or annotation durations returned by the routing provider.
2. Accumulate duration along the geometry.
3. Interpolate inside the segment containing the checkpoint.

Acceptable fallback:

```text
checkpoint_duration =
    route_duration × checkpoint_distance / route_distance

checkpoint_eta =
    departure_time + checkpoint_duration
```

The fallback is easier but assumes constant average speed. State this assumption in the README.

### Step 6: Retrieve weather forecasts

Request forecast data for each checkpoint coordinate. The required fields are:

- Wind speed in mph
- Rain rate in inches per hour
- Snow rate in inches per hour
- Forecast timestamp

Normalise units in the backend. Do not assume that every provider returns the units used in the assignment.

For each checkpoint:

1. Find the forecast period nearest to its ETA.
2. Store the source timestamp.
3. Store the time difference between ETA and forecast timestamp.
4. Mark data unavailable if there is no reasonable matching period.

Run weather requests concurrently with a controlled limit, such as 5–10 simultaneous requests. Cache results by rounded coordinate and forecast hour.

A practical cache key is:

```text
weather:{latitude rounded to 2 decimals}:{longitude rounded to 2 decimals}:{forecast hour}
```

This reduces duplicate requests where alternative routes overlap.

## 5. Risk Calculation

### Base weather risk levels

Represent risk as an ordered enum:

```text
LOW = 0
MODERATE = 1
HIGH = 2
SEVERE = 3
NO_TRAVEL = 4
```

### Wind classification

| Wind speed | Base classification |
|---:|---|
| Under 25 mph | Low |
| 25–34 mph | Moderate |
| 35–44 mph | High |
| 45–54 mph | Severe |
| 55 mph or higher | No Travel |

### Rain classification

| Rain rate | Classification |
|---:|---|
| Under 0.10 in/hr | Low |
| 0.10–0.25 in/hr | Moderate |
| Over 0.25–0.50 in/hr | High |
| Over 0.50–1.00 in/hr | Severe |
| Over 1.00 in/hr | No Travel |

At exact boundaries, implement the ranges deterministically. For example:

- `0.10` is Moderate
- Values above `0.25` through `0.50` are High
- Values above `0.50` through `1.00` are Severe
- Values above `1.00` are No Travel

### Snow classification

| Snow rate | Classification |
|---:|---|
| Under 0.5 in/hr | Low |
| 0.5–1.0 in/hr | Moderate |
| Over 1.0–2.0 in/hr | High |
| Over 2.0–3.0 in/hr | Severe |
| Over 3.0 in/hr | No Travel |

### Load-related wind overrides

Apply these after calculating base wind risk:

1. Wind of at least 55 mph is No Travel for every load.
2. Wind from 45 through 54 mph with a load over 30,000 lb is No Travel.
3. Wind from 35 through 44 mph with a load over 40,000 lb is Severe.

Do not lower a classification produced by another rule.

### Checkpoint risk

Calculate wind, rain, and snow separately. The overall checkpoint risk is:

```text
overall risk = max(wind risk, rain risk, snow risk)
```

Also return the primary contributing condition. If multiple conditions tie, return all tied conditions.

Example:

```json
{
  "wind": {
    "value": 47,
    "unit": "mph",
    "risk": "NO_TRAVEL",
    "load_override_applied": true
  },
  "rain": {
    "value": 0.12,
    "unit": "in/hr",
    "risk": "MODERATE"
  },
  "snow": {
    "value": 0,
    "unit": "in/hr",
    "risk": "LOW"
  },
  "overall_risk": "NO_TRAVEL",
  "primary_conditions": ["wind"]
}
```

## 6. Route Risk Aggregation

Each checkpoint should own a mileage span rather than merely counting points. Otherwise, a short final interval can be overweighted.

For a checkpoint representing 25 route miles:

```text
risk miles for its classification += 25
```

For the final checkpoint, use only the remaining route distance.

Calculate:

- Low miles
- Moderate miles
- High miles
- Severe miles
- No Travel miles
- Average risk
- Maximum risk
- Number of checkpoints in each class

### Average risk

Use a distance-weighted average:

```text
average risk =
    Σ(risk numeric value × represented miles)
    / total route miles
```

This prevents checkpoint density from distorting the score.

### Recommendation order

The brief specifies a lexicographic preference rather than a blended score. Rank routes using this tuple:

```text
(
  no_travel_miles,
  severe_miles,
  high_miles,
  average_risk,
  travel_duration
)
```

The lowest tuple wins.

Adding `no_travel_miles` first is a necessary interpretation because No Travel is more dangerous than Severe, even though the route recommendation section mentions Severe miles first.

Do not combine risk and duration into an arbitrary weighted score. A weighted score could allow a faster route with dangerous conditions to defeat a safer route, contradicting the supplied priority order.

### Recommendation explanation

Return a concise reason:

```text
Recommended because it has 0 No Travel miles and 12 fewer Severe miles
than Route 2. It adds 18 minutes compared with the fastest route.
```

This makes the recommendation auditable.

## 7. Backend API Contract

### Primary endpoint

```text
POST /api/route-analyses/
```

Suggested response shape:

```json
{
  "analysis_id": "uuid",
  "request": {
    "origin": {},
    "destination": {},
    "departure_time": "ISO-8601",
    "load_weight_lb": 38000,
    "checkpoint_interval_miles": 25
  },
  "recommended_route_id": "route-2",
  "recommendation_reason": "Safest route with no No Travel miles...",
  "routes": [
    {
      "id": "route-1",
      "label": "Route 1",
      "geometry": {
        "type": "LineString",
        "coordinates": []
      },
      "distance_miles": 603.2,
      "duration_minutes": 548,
      "arrival_time": "ISO-8601",
      "summary": {
        "low_miles": 350,
        "moderate_miles": 153.2,
        "high_miles": 75,
        "severe_miles": 25,
        "no_travel_miles": 0,
        "average_risk": 0.67,
        "maximum_risk": "SEVERE"
      },
      "checkpoints": []
    }
  ],
  "warnings": []
}
```

### Optional heatmap endpoint

If heatmap payloads become large, separate them:

```text
GET /api/route-analyses/{analysis_id}/heatmap/?hour=12
```

For a take-home assignment, including heatmap frames in the original response may be simpler if the payload remains manageable.

### Error responses

Use predictable error codes:

- `INVALID_INPUT`
- `GEOCODING_FAILED`
- `ROUTES_UNAVAILABLE`
- `FORECAST_OUT_OF_RANGE`
- `WEATHER_PARTIALLY_UNAVAILABLE`
- `PROVIDER_RATE_LIMITED`
- `UPSTREAM_SERVICE_ERROR`

Partial weather failure should not necessarily discard the entire analysis. Show affected checkpoints as unavailable and prevent a false confident recommendation if too much data is missing.

## 8. React Interface

### Desktop layout

Use a two-column layout:

- **Left panel:** form, recommendation, and route cards
- **Main panel:** interactive map and forecast controls

On mobile, place the form and route cards above the map or inside a bottom sheet.

### Main interface states

1. Empty state with route form
2. Loading state with named stages
3. Results state
4. Partial weather warning
5. Validation error
6. Provider failure
7. No-route state

A useful loading sequence is:

```text
Finding route alternatives...
Creating weather checkpoints...
Loading forecasts...
Calculating route safety...
```

### Route summary cards

Each route card should show:

- Recommended or fastest badge
- Distance
- Travel duration
- Estimated arrival
- Maximum risk
- High miles
- Severe miles
- No Travel miles
- Difference from the fastest route
- “Show on map” action

Clicking a card should emphasise that route and fit the map to its bounds.

### Map layers

Use separate layers rather than creating hundreds of React marker components:

1. Route line layers
2. Selected route line layer
3. Risk-coloured route segments
4. Checkpoint circle layer
5. Heatmap layer
6. Origin and destination markers

Render GeoJSON sources directly through the mapping library. This is substantially smoother than mounting a React component for every route segment or heatmap point.

### Visual risk colours

Use a consistent palette:

- Low: green
- Moderate: yellow
- High: orange
- Severe: red
- No Travel: dark purple or near-black
- Unavailable: grey

Do not rely on colour alone. Include labels, icons, or patterns for accessibility.

### Checkpoint interaction

Clicking a checkpoint should display:

- Distance from origin
- ETA
- Forecast timestamp
- Wind
- Rain
- Snow
- Individual condition risks
- Overall risk
- Whether a load rule changed the classification

## 9. Weather Heatmap and Forecast Slider

The heatmap is the highest-risk requirement because it can consume many API calls and affect map performance. Implement a defensible corridor-risk visualisation rather than attempting a national weather radar.

### Recommended implementation

1. Create a corridor around the routes.
2. Generate a coarse set of points covering that corridor.
3. Fetch or derive hourly weather values for those points.
4. Convert weather into a general hazard intensity.
5. Render the points through the map’s native heatmap layer.
6. Let the user select forecast offsets from 0 through 48 hours.

### Slider resolution

Use hourly values if the provider supports them. If this creates too much data, use 3-hour frames while keeping labels clear:

```text
Now, +3h, +6h, ... +48h
```

### Heatmap value

For each corridor point and selected forecast hour:

```text
intensity = normalised overall risk between 0 and 1
```

Suggested mapping:

- Low: 0.10
- Moderate: 0.30
- High: 0.55
- Severe: 0.80
- No Travel: 1.00

### Performance measures

- Preload only the initial frame and adjacent frames.
- Fetch additional hours as needed.
- Cache by coordinate and forecast hour.
- Debounce slider changes.
- Update the existing GeoJSON source instead of rebuilding the map.
- Keep corridor point count within a tested limit.
- Cancel obsolete requests when the slider moves quickly.

### Reduced-scope fallback

If full corridor sampling becomes too expensive, create heatmap points from all route checkpoints for the selected forecast hour. Explain in the README that the layer visualises forecast risk around sampled route points rather than continuous radar data.

This still satisfies the central product purpose and is better than delivering an unstable pseudo-radar layer.

## 10. Testing Strategy

Testing should focus on the scoring-critical logic.

### Risk unit tests

Test every boundary and load override:

| Test | Expected result |
|---|---|
| Wind 24.9 mph | Low |
| Wind 25 mph | Moderate |
| Wind 35 mph | High |
| Wind 45 mph, load 20,000 lb | Severe |
| Wind 45 mph, load 30,001 lb | No Travel |
| Wind 55 mph, any load | No Travel |
| Wind 35 mph, load 40,001 lb | Severe |
| Rain 0.10 in/hr | Moderate |
| Rain 0.50 in/hr | High |
| Rain above 1.00 in/hr | No Travel |
| Snow 0.5 in/hr | Moderate |
| Snow above 3.0 in/hr | No Travel |

Also test that a condition cannot reduce another condition’s greater risk.

### Recommendation tests

Include cases where:

1. A slower route wins because it has fewer Severe miles.
2. Severe miles tie, but one route has fewer High miles.
3. Severe and High miles tie, but average risk differs.
4. All risk values tie, so the shorter-duration route wins.
5. A route has No Travel miles.
6. Missing weather data prevents a reliable recommendation.

### Checkpoint tests

Verify:

- Origin and destination are included.
- Checkpoints occur at approximately the selected spacing.
- Short routes still contain both endpoints.
- Final partial mileage is assigned correctly.
- ETAs increase monotonically.
- Route geometry interpolation does not jump off the route.

### API tests

Mock external providers and test:

- Successful three-route response
- Fewer than three routes
- Geocoding failure
- Weather timeout
- Partial weather failure
- Forecast outside available range
- Upstream rate limiting

### Frontend tests

At minimum, test:

- Form validation
- Route-card sorting
- Recommendation badge
- Unit formatting
- Loading and failure states
- Forecast slider update
- Selecting a route changes map emphasis

### Manual acceptance test

Use a journey long enough to generate several checkpoints and choose a forecast period containing varied conditions. Confirm manually that:

- Three alternatives appear when available.
- Every route starts and ends correctly.
- Checkpoint ETAs are ordered.
- Risk colours match the returned classifications.
- The recommended route follows the stated tuple.
- The slider changes heatmap data without recreating the map.

## 11. Implementation Schedule

### Day 1: Foundation and routing

| Task | Output |
|---|---|
| Create React and Django projects | Running local applications |
| Configure CORS and environment variables | React can call Django |
| Build request serializer | Validated route request |
| Add geocoding provider adapter | Coordinates from place names |
| Add routing provider adapter | Up to three normalised routes |
| Render route geometries | Three lines visible on the map |

**End-of-day milestone:** The user can enter two locations and see alternative routes.

### Day 2: Checkpoints and ETAs

| Task | Output |
|---|---|
| Implement geometry distance utilities | Accurate cumulative route distance |
| Add 10/25/50-mile sampling | Checkpoints on each route |
| Implement ETA calculation | Timestamp per checkpoint |
| Add checkpoint API response | Complete route/checkpoint payload |
| Render checkpoints efficiently | Clickable map points |

**End-of-day milestone:** Every route has distance-based checkpoints and plausible ETAs.

### Day 3: Weather and risk

| Task | Output |
|---|---|
| Add weather provider adapter | Normalised hourly forecast |
| Add concurrent requests and caching | Faster weather sampling |
| Implement condition classifiers | Wind, rain, and snow risk |
| Apply load overrides | Correct truck-specific classification |
| Add unit tests for all thresholds | Boundary confidence |
| Colour checkpoints by risk | Visible route hazards |

**End-of-day milestone:** Each checkpoint has weather, risk, and a visual classification.

### Day 4: Recommendation and route summaries

| Task | Output |
|---|---|
| Associate mileage with checkpoints | Distance-based risk totals |
| Aggregate route risk | High, Severe, and No Travel miles |
| Implement lexicographic ranking | Recommended route |
| Add route summary cards | Comparable alternatives |
| Add recommendation explanation | Auditable result |
| Write recommendation tests | Tie-break correctness |

**End-of-day milestone:** The app recommends the safest route and explains why.

### Day 5: Heatmap and slider

| Task | Output |
|---|---|
| Generate corridor heatmap points | Forecast sampling grid |
| Implement heatmap endpoint/data | Hour-specific risk values |
| Add native map heatmap layer | Smooth visualisation |
| Add 0–48-hour slider | Time-controlled forecast |
| Debounce and cache updates | Responsive interaction |
| Test on a longer route | Performance baseline |

**End-of-day milestone:** The map shows a responsive forecast-risk heatmap over time.

### Day 6: UX, failure handling, and deployment

| Task | Output |
|---|---|
| Add loading and empty states | Clear user feedback |
| Add partial data warnings | Honest failure behaviour |
| Improve responsive layout | Usable desktop and mobile UI |
| Add map legend and tooltips | Understandable risk display |
| Deploy Django and React | Hosted application |
| Verify production API keys and CORS | Working production workflow |

**End-of-day milestone:** A polished hosted application works from input to recommendation.

### Day 7: Documentation and walkthrough

| Task | Output |
|---|---|
| Complete README | Setup, architecture, assumptions |
| Add diagrams and API examples | Easier evaluation |
| Run automated tests | Final quality check |
| Test two or three demo routes | Stable walkthrough scenarios |
| Record a 5–10 minute Loom | Complete submission |
| Check repository history and secrets | Clean handoff |

**End-of-day milestone:** GitHub repository, hosted app, and walkthrough are ready to submit.

## 12. Priority Order if Time Is Limited

Implement features in this order:

1. Correct weather thresholds and load rules
2. Three alternative routes
3. Distance-based checkpoints
4. Checkpoint ETAs and ETA-matched weather
5. Route aggregation and recommendation
6. Map routes, checkpoints, and summaries
7. Heatmap with forecast slider
8. Error handling and loading states
9. Deployment and documentation
10. Visual polish

If time runs short, simplify the heatmap’s sampling density rather than weakening the risk engine or recommendation logic.

## 13. Features to Avoid

Do not spend assignment time on:

- Authentication
- User profiles
- Saved trips
- Social features
- Turn-by-turn navigation
- A custom routing engine
- Real-time vehicle tracking
- Complex database schemas
- Background job infrastructure unless API latency requires it
- Elaborate animations
- Multiple map themes
- AI-generated route explanations

These additions create risk without contributing meaningfully to the evaluation criteria.

## 14. Code Quality Checklist

- Use TypeScript on the frontend.
- Add type definitions matching the Django response.
- Keep third-party providers behind adapter classes.
- Keep risk logic in pure functions.
- Centralise unit conversions.
- Use UTC internally.
- Store or display the original timezone where helpful.
- Add request timeouts and retries with limits.
- Never commit API keys.
- Include `.env.example`.
- Add formatting and linting.
- Include test commands in the README.
- Avoid placing business rules inside React components or Django views.
- Add docstrings where a formula or assumption is not obvious.
- Log provider errors without exposing credentials.
- Return structured errors rather than raw exceptions.

## 15. README Structure

The repository README should include:

1. Product overview
2. Hosted application URL
3. Loom walkthrough URL
4. Screenshot or short GIF
5. Architecture
6. Technology choices
7. Local setup
8. Environment variables
9. API contract
10. Weather and route providers
11. Checkpoint generation
12. ETA calculation
13. Risk thresholds
14. Load overrides
15. Recommendation algorithm
16. Heatmap design
17. Assumptions and trade-offs
18. Testing instructions
19. Known limitations
20. Future improvements

### Important limitations to state honestly

- Checkpoint ETA accuracy depends on routing data and traffic assumptions.
- Weather is forecast data, not guaranteed observed road conditions.
- Forecast granularity may be hourly rather than minute-level.
- Heatmap resolution is intentionally limited for performance and API usage.
- Routes returned by a general routing provider may not account for every truck restriction unless a truck-routing profile is used.

## 16. Loom Walkthrough Script

### 0:00–0:45: Problem and architecture

Explain the purpose of the application and show the architecture at a high level.

### 0:45–2:30: User flow

Enter:

- Origin and destination
- Future departure time
- Load weight
- Checkpoint interval

Run the analysis and show the loading states.

### 2:30–4:30: Map and route comparison

Show:

- Three route alternatives
- Selected and recommended routes
- Checkpoint colours
- Route summary cards
- Distance, duration, ETA, and risk miles

### 4:30–5:45: Risk logic

Open a risky checkpoint and show:

- Weather at the checkpoint ETA
- Wind, rain, and snow classifications
- Overall classification
- Load override, if applicable

### 5:45–6:45: Recommendation

Explain that route selection is lexicographic:

1. No Travel and Severe miles
2. High miles
3. Average risk
4. Travel duration

Show the recommendation explanation in the UI.

### 6:45–7:45: Heatmap

Move the 0–48-hour forecast slider and demonstrate that the map updates without being recreated.

### 7:45–9:00: Code and tests

Briefly show:

- Service boundaries
- Pure risk functions
- Recommendation function
- Boundary tests
- Provider mocking
- README assumptions

Do not spend the walkthrough reading code line by line.

## 17. Submission Checklist

### Functional

- [ ] Origin and destination input works
- [ ] Departure date and time works
- [ ] Load weight affects wind risk
- [ ] 10, 25, and 50-mile intervals work
- [ ] Up to three alternative routes appear
- [ ] Checkpoints follow route geometry
- [ ] Every checkpoint has an ETA
- [ ] Weather is matched to checkpoint ETA
- [ ] Wind, rain, and snow thresholds are correct
- [ ] Load overrides are correct
- [ ] Route-risk mileage is aggregated
- [ ] Recommendation follows the required priority order
- [ ] Map displays routes and checkpoints
- [ ] Route summaries are easy to compare
- [ ] Heatmap slider covers 0–48 hours
- [ ] Provider errors produce useful messages

### Technical

- [ ] Backend tests pass
- [ ] Frontend build succeeds
- [ ] No API keys are committed
- [ ] Production CORS is restricted
- [ ] Application works from a clean browser session
- [ ] Map remains smooth on a long route
- [ ] API calls are cached or deduplicated
- [ ] Units and timezone assumptions are documented

### Deliverables

- [ ] Public or evaluator-accessible GitHub repository
- [ ] Hosted frontend URL
- [ ] Hosted backend URL
- [ ] 5–10 minute Loom URL
- [ ] Complete README
- [ ] `.env.example`
- [ ] Clear test and run commands

## Next Steps

1. Create the monorepo and initialise React, TypeScript, Django, and Django REST Framework.
2. Select routing, geocoding, weather, and map providers based on available API keys and forecast limits.
3. Define the request and response TypeScript/Python schemas before building the UI.
4. Implement route retrieval and display the three alternatives.
5. Build checkpoint interpolation and ETA calculation.
6. Implement and fully test the risk engine before adding the heatmap.
7. Add route aggregation and recommendation.
8. Complete the heatmap only after the core route analysis is correct.
9. Deploy by Day 6 so production issues do not block submission.
10. Record the Loom using a pre-tested route with visibly different weather risks.