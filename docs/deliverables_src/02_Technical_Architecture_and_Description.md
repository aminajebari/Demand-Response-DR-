# 1. Project objectives

GridFlex DR is a working prototype of a **Demand Response (DR) management
platform** for an electricity utility acting as retailer/aggregator of a
portfolio of residential, commercial and industrial customers. It implements the
loop **Analyze → Segment → Target → Recommend → Engage → Measure → Improve**
with a focus on **no-wire DR**: influencing *behaviour* with information and
price signals, using hourly smart-meter data the utility already holds and
features that appliances already have (timers, delay-start buttons,
thermostats). No smart plug, sensor or automatic controller is required.

Objectives:

1. Analyse hourly consumption and detect peak-demand periods.
2. Segment customers with an actual clustering pipeline.
3. Estimate behavioural flexibility and recommend personalised actions.
4. Target the most promising customers and engage them through digital channels.
5. Simulate tariff business models (Flat, ToU, CPP, PTR, RTP).
6. Measure the impact of campaigns with explicit formulas, keeping **load
   shifting** and **energy reduction** strictly separate.

**Scientific basis.** IEA (2016) *Re-powering Markets*, ch. 6 (pp.153–172) is the
primary reference; Accenture (2015) *The New Energy Consumer* complements it for
digital engagement. Statements from these sources are cited with page numbers;
everything else is our design.

> **Honesty statement.** All customer data is **synthetic** (seeded generator).
> All prices and behavioural parameters are **illustrative assumptions**.
> Campaign results are **simulations** and must not be read as real-world
> savings.

# 2. Requirements

## 2.1 Functional requirements

| ID | Requirement | Implementation |
|---|---|---|
| FR-A | Consumption data management: ≥ 100 customers × 30 days hourly, CSV import, validation, missing values, storage, hourly/daily/weekly charts | `data_generator.py`, `preprocessing.py`, `datastore.py`, Analytics page |
| FR-B | Segmentation: features, scaling, K-Means, metric-based k selection, data-derived labels, dashboard | `features.py`, `clustering.py`, Segmentation page |
| FR-C | No-wire recommendation engine with problem, action, window, shifted/avoided energy, savings, CO₂ (only with documented factor), confidence, explanation; baseline | `recommendations.py`, `baseline.py`, Recommendations page |
| FR-D | Campaign management: objective, segments, window, mechanism/incentive, targeting, personalised recommendations, simulation, tracking | `campaigns.py`, Campaign page |
| FR-E | Digital channels: in-home display, web portal, deterministic chat; targeted notifications only | `chat_assistant.py`, portal endpoints, Portal page |
| FR-F | Tariffs Flat/ToU/CPP/PTR/RTP: bills, price curves, response, savings, pros/cons, consumer vs utility vs system benefits | `tariffs.py`, Tariff page |
| FR-G | Impact dashboard: baseline vs post-DR, peaks, reduction %, avoided vs shifted, savings, participation, segment performance, formulas | `campaigns.simulate_campaign`, Impact page |

## 2.2 Non-functional requirements

| Category | Requirement | How it is met |
|---|---|---|
| Reproducibility | Same inputs → same results | Seeds for generator, K-Means and simulation; web UI and CLI produce identical numbers |
| Explainability | Every number traceable | Assumptions in `core/domain.py`, formulas returned by the API and shown in the UI |
| Honesty | Synthetic/simulated clearly labelled | Global banner, notes on each page, `simulated: true` in API |
| Privacy | Data minimisation, consent | Pseudonymous IDs, no personal data, opt-in respected |
| Security | Protected writes, validated inputs | API key, Pydantic, upload limit, CORS, security headers |
| Portability | DB independence, container | SQLAlchemy; Docker image |
| Quality | Automated tests | 75 backend + 8 frontend tests |
| Usability | Professional, accessible UI | Design system, validated colour palette, legends, icons + labels for status |

# 3. Overall system architecture

![Architecture](../diagrams/figures/diagram_architecture.png)

The system is a layered, modular application:

* **Presentation** – React 19 + TypeScript single-page application (Vite build,
  Tailwind CSS, Recharts, Lucide icons). A typed API client (`services/api.ts`)
  and a data-loading hook (`useApi`) isolate network concerns.
* **API** – FastAPI with Pydantic request schemas. Two routers: `routes_data`
  (data, analytics, customers, segmentation) and `routes_dr` (recommendations,
  baseline, campaigns, tariffs, impact, portal, system).
* **Services** – pure Python/Pandas/scikit-learn modules with no HTTP
  dependency, therefore unit-testable and reusable by the CLI
  (`scripts/run_pipeline.py`).
* **Persistence** – SQLAlchemy 2 ORM; SQLite for the demonstration, PostgreSQL
  by changing `DR_DATABASE_URL`.
* **Deployment** – one Docker image (multi-stage build) in which FastAPI serves
  both `/api` and the compiled React application.

![Workflow](../diagrams/figures/diagram_workflow.png)

# 4. Components

| Component | File(s) | Responsibility |
|---|---|---|
| Configuration | `core/config.py` | Environment variables (`.env` support), defaults, paths |
| Domain assumptions | `core/domain.py` | Time windows, illustrative tariffs, flexibility and recommendation assumptions, participation probabilities |
| Database | `database/session.py`, `models/__init__.py` | Engine/session, ORM models |
| Schemas | `schemas/__init__.py` | Request validation (ranges, enums, cross-field checks) |
| Generator | `services/data_generator.py` | Synthetic customers and hourly readings; metering defects injection |
| Preprocessing | `services/preprocessing.py` | Validation, cleaning, imputation, integrity checks |
| Data store | `services/datastore.py` | Persistence of datasets; in-memory analytical snapshot (matrix, features) |
| Features | `services/features.py` | Clustering features, flexibility, peak-window detection |
| Clustering | `services/clustering.py` | Scaling, K-Means, k evaluation, label rules, validation (ARI) |
| Analytics | `services/analytics.py` | Overview, load views, heatmaps, segmentation persistence |
| Baseline | `services/baseline.py` | Comparable-days / high-X-of-Y / adjustment / control group, accuracy |
| Recommendations | `services/recommendations.py` | 10 no-wire rules, savings, confidence, explanations |
| Tariffs | `services/tariffs.py` | Prices, response model, bills, PTR rebates, benefit views |
| Campaigns | `services/campaigns.py` | Targeting, messages, participation simulation, measurement |
| Chat | `services/chat_assistant.py` | Rule-based intent detection and personalised answers |
| Frontend pages | `frontend/src/pages/*.tsx` | Nine navigable sections |

# 5. Technology choices and justification

| Choice | Justification | Deviation from brief |
|---|---|---|
| Python 3.11+ (3.14.7 locally, 3.12 in Docker) | Scientific ecosystem; code compatible ≥ 3.11 | None |
| FastAPI + Pydantic | Typed, fast, automatic OpenAPI docs, validation | None |
| Pandas / NumPy | Time-series reshaping (hours × customers) | None |
| scikit-learn K-Means + StandardScaler | Standard, explainable, reproducible | None |
| SQLAlchemy + SQLite | Zero-install demo DB, PostgreSQL-ready | None |
| React 19 / TypeScript 7 / Vite 8 / Tailwind 4 / Recharts 3 | Latest stable versions available at build time | Versions newer than typical tutorials |
| Pytest, Vitest + Testing Library | Unit, integration and UI tests | None |
| Docker single image | One port, simplest to run in a demo room | Frontend and API in one container |
| No Alembic, no python-dotenv | Fewer moving parts for a prototype | Schema created at start-up; migrations are future work |

# 6. Database architecture and data model

![Data model](../diagrams/figures/diagram_data_model.png)

* `customers` holds only a pseudonymous ID, category, contracted power,
  self-declared appliance flags, preferred channel and the **opt-in** flag.
  `generator_profile` (hidden synthetic archetype) is used **only** to validate
  the clustering and is removed from every operational API response.
* `measurements` stores one row per customer and hour (72 000 rows for the demo)
  with a unique `(customer_id, timestamp)` index and a quality flag.
* `segmentation_runs` / `segment_assignments` version the clustering results.
* `campaigns`, `campaign_targets`, `notifications` record DR campaigns; every
  notification references **both** a customer and a campaign, so generic
  broadcasts are impossible by construction.
* JSON columns store analytical results (profiles, evaluation, campaign results)
  for traceability.

For analytics the measurements are pivoted once into a wide matrix
(hours × customers) cached in memory and invalidated when data changes.

# 7. Data generation and preprocessing pipeline

![Pipeline](../diagrams/figures/diagram_pipeline.png)

## 7.1 Synthetic data
100 customers (72 residential, 18 commercial, 10 industrial) × 30 days
(1–30 July 2026) of hourly kWh. Eleven hidden archetypes (evening family, EV
owner, AC-heavy, low & stable, daytime at home, night water heater, office,
retail, restaurant, two-shift industry, continuous industry) define daily
templates; each customer gets random scale, ±1 h time jitter, stochastic
appliance cycles (washing machine, dishwasher, EV charging 3.7/7.4 kW, water
heater), temperature-driven air-conditioning (synthetic July temperature with a
4-day heat wave) and multiplicative noise. Weekday/weekend differences are
built in. Units: hourly kWh, numerically equal to the average kW of the hour.

![System profile](../diagrams/figures/fig_system_profile.png)

The resulting system peak is **931 kW** (29 July, 17:00) and the detected peak
window is **17:00–21:00**, consistent with the illustrative ToU peak period.

## 7.2 Validation and cleaning
To exercise the pipeline, realistic metering defects are injected (0.2 % missing
values, 6 negative readings, 4 spikes). Rules:

1. non-numeric → missing; unparsable timestamps rejected;
2. duplicate (customer, hour) → first kept;
3. series re-indexed to a complete hourly range (missing hours become explicit);
4. negative values and values > 1.5 × contracted power → missing (if the
   contracted power is unknown: > max(20 × median, 3 × 99th percentile));
5. gaps ≤ 3 h → linear interpolation; longer gaps → mean of the same customer,
   same hour and same day type;
6. every imputed value is flagged `imputed`.

Demo run: 144 missing values, 6 negative readings and 4 out-of-range spikes (exactly
the injected ones) were handled; **154 cells (0.21 %) imputed**; integrity checks (monotonic, unique,
hourly, no missing, non-negative, whole days) all pass.

> **Defect found and fixed during development.** A first version also applied a
> statistical "20 × median" spike rule to every customer: it removed **5 legitimate
> EV-charging readings** of low-median households (the very flexible load the
> platform targets). The physical limit (1.5 × contracted power) is now used when
> the contract is known; the statistical rule max(20 × median, 3 × P99) is only a
> fallback for imports without contract data. A regression test protects this.

# 8. Clustering methodology

**Features (9, computed per customer):** `log_avg_kw`, `log_max_kw`,
`peak_offpeak_ratio`, `cv` (std/mean), `evening_share` (18–24 h),
`daytime_share` (8–18 h), `night_share` (0–6 h), `weekend_ratio`
(weekend/weekday daily energy), `flex_share` (estimated flexible kW / mean
peak-hour kW). Logarithms compress the residential–industrial scale gap so that
the shape of the load, not only its size, drives the clusters.

**Algorithm.** StandardScaler → K-Means (k-means++, `n_init = 20`,
`random_state = 42`). k = 2…8 is evaluated with silhouette (↑), Davies–Bouldin
(↓), Calinski–Harabasz (↑) and inertia.

**k selection rule.** Silhouette was almost flat between k = 4 and 8 (0.443–0.457).
We therefore select, among k = 4…8 with at least 3 customers per cluster, the
**smallest k whose silhouette is within 0.005 of the best** (parsimony). Result:
**k = 6, silhouette 0.453**. The operator can force any k from the UI.

![Silhouette](../diagrams/figures/fig_silhouette.png)

**Labels derived from data.** Each candidate label (e.g. "Evening-heavy
consumers") is a weighted rule over the standardised centroid (e.g.
`+1.0·evening_share + 0.8·peak_offpeak_ratio − 0.2·log_avg_kw`). The
cluster-to-label assignment maximises the total score with the Hungarian
algorithm (one distinct label per cluster). No customer is labelled by hand.

| Segment (k = 6) | Customers | Category mix | Avg kWh/day | Flexibility |
|---|---|---|---|---|
| Stable low-consumption users | 31 | 100 % residential | 15.9 | 22 % |
| Commercial daytime consumers | 20 | 70 % commercial, 30 % industrial | 341.8 | 14 % |
| Evening-heavy consumers | 31 | 100 % residential | 26.5 | 32 % |
| Continuous baseload consumers | 4 | 100 % industrial | 838.7 | 3 % |
| Flexible residential consumers | 10 | 100 % residential | 28.1 | 51 % |
| High-consumption peak users | 4 | 100 % commercial | 225.6 | 18 % |

![Segments](../diagrams/figures/fig_segments.png)

**Validation.** On synthetic data the hidden archetypes provide ground truth:
adjusted Rand index **0.40** vs archetypes (0.52 with k = 8) and 0.33 vs customer
category. Labels are heuristic: e.g. the 4 restaurants are labelled "High-
consumption peak users" at k = 6 (they become "Commercial evening consumers" at
k = 8).

# 9. Flexibility estimation and recommendation engine

**Flexibility.** `flex_kw = fraction × max(0, mean peak-hour load − base load)`
where base load is the 5th percentile of hourly consumption and the behavioural
fraction is 20 % (residential), 10 % (commercial) or 8 % (industrial) plus
bonuses for declared appliances (EV +25 %, AC +10 %, flexible process +15 %,
washing machine/dishwasher/water heater +5 %), capped at 60 %. Portfolio
estimate: **119 kW = 12.8 % of the system peak** (IEA cites "around 15 % of peak
demand" as typical DR potential, p.154 — our figure is an assumption-based
estimate, not a measurement).

**Rules.** Each rule detects a problem in the meter history ("routine" = 20th
percentile by hour; "discretionary" load = load above routine):

| Rule | Detection | Behavioural action (no new device) | Type |
|---|---|---|---|
| EV off-peak charging | declared EV + high-power (> 2.5 kW above routine) load in window | set the car/charger timer to start after 23:00 | shift |
| Washing machine | appliance-sized bumps in window | delay-start after 22:00 / weekend morning | shift |
| Dishwasher | evening appliance load | delay-start after 22:00 | shift |
| Flexible chores | remaining variable evening load | do chores before 17:00 / after 22:00 | shift |
| AC moderation | regression of window energy on degree-hours above 26 °C | pre-cool before 17:00, +2 °C during window | reduce + shift |
| Water heater | heater declared, no night signature | heat between 23:00 and 06:00 (timer) | shift |
| After-hours shutdown | commercial after-hours load ≫ base load | closing checklist | reduce |
| Back-of-house loads | business active in window | schedule support loads before 17:00 | shift |
| Batch processes | industrial evening process bump | night shift / weekend | shift |
| Avoid simultaneous use | peaks ≥ 80 % of contracted power | stagger high-power uses | peak kW only |
| Standby reduction | residential base load > 0.4 kW | switch off standby devices | reduce (efficiency) |

Each recommendation returns: customer, problem, action, from/to window, energy
shifted and avoided per day and month, peak reduction (kW), savings, CO₂ (only
if a documented factor is configured), confidence (high/medium/low), evidence,
assumptions and a plain-language explanation.

**Savings.** shift: `shifted_kWh × (mean price in window − mean price in target
hours)`; reduction: `avoided_kWh × mean price where it is avoided`. Under a flat
tariff shifting saves exactly 0 € — by design, illustrating IEA p.167.

**CO₂.** IEA's 710 000 t example (p.157, footnote 24) is a marginal coal→nuclear
displacement, not a grid factor; no documented factor is provided, so CO₂ is not
computed by default (`DR_EMISSION_FACTOR_KG_PER_KWH`).

![Recommendations](../diagrams/figures/fig_recommendations.png)

Portfolio potential (all customers following all recommendations): **109.5 kW**
peak reduction, **12.6 MWh/month shifted**, **1.6 MWh/month avoided**.

# 10. Baseline calculation

Following IEA Fig. 6.6 (pp.165–166):

* **Comparable days** (past consumption): for each hour, mean of the same hour
  over the 10 most recent days of the same type (weekday/weekend) before the
  event, other event days excluded. Variant **high X of Y** keeps the X
  highest-energy days.
* **Same-day adjustment**: baseline × (actual / baseline) measured on hours
  before the event and untouched by DR actions (09–11 h), **capped at ±20 %** to
  limit gaming (Baltimore stadium example, IEA p.165).
* **Control group factor**: event-day/comparable-day ratio of non-participants.
* **Accuracy**: bias (kWh, %) and MAE versus the true counterfactual — available
  only because the data are simulated.

**Result (demo campaign).** On hot event days the unadjusted baseline
under-estimated the participants' consumption by 6.5–7.3 %; it measured **148 kWh**
of a true **469 kWh** reduction. The adjusted baseline measured **464 kWh**
(bias between −1.2 % and +1.1 % per event).

![M&V](../diagrams/figures/fig_mv_baseline.png)

# 11. Tariff calculation

Illustrative parameters (EUR/kWh, configurable): Flat 0.20 · ToU off-peak 0.13
(22–07 h), shoulder 0.19, peak 0.32 (17–22 h) · CPP 0.18 base, 1.00 critical on
declared event hours (order of magnitude of the DTE example, IEA p.168) · PTR
0.20 + rebate 0.75 per kWh below baseline · RTP = synthetic wholesale price
`0.03 + 0.16 × (L/Lmax)^3` + fixed adder 0.11 (energy component below half of the
price, consistent with IEA p.170).

**Bill** = Σ hourly kWh × hourly price (− PTR rebates).

**Response model.** Only load above the base load responds:
`respond_h = above_base_h × flexible_fraction × responsiveness × min(1, (p_h − p_min)/p_min)`;
a share `reduction_share` is avoided, the rest is moved to the cheapest hours of
the same day. For PTR the *signal* price in event hours is price + rebate.

**Benefit views (kept separate).** Consumer = bill change; utility = change of
wholesale procurement cost (synthetic wholesale curve); system = portfolio peak
and load factor. The simulator also reports the PTR rebate paid **without any
behaviour change** (baseline noise "free riders", IEA p.169).

![Tariffs](../diagrams/figures/fig_tariff_bills.png)

Portfolio, 50 % responsiveness: ToU and RTP lower the system peak by 8.5 %,
CPP and PTR by 1.7 % (they act only on 3 event days).

# 12. Campaign management

1. **Create** – name, objective (peak reduction, load shifting, off-peak increase,
   cost reduction, renewable utilisation), mechanism (information, ToU, CPP,
   PTR), incentive, segments, window (≤ 8 h), event days, maximum targets.
   Validation in the UI and in the API.
2. **Target** – consenting customers of the selected segments; recommendations
   computed for the campaign window; score = objective metric (kW, shifted kWh or
   € depending on the objective) × participation probability (mechanism ×
   channel); ranked, top N kept.
3. **Engage** – one personalised notification per target on its own channel
   (in-home display only if the customer already has one).
4. **Simulate** – seeded participation draw; participants apply their top-3
   recommendations with intensity U(0.6, 1.0) on event days; shifted energy is
   recovered off-peak (11–15 h for the renewable objective).
5. **Measure** – KPIs below; M&V baseline.

**Formulas** (event days, portfolio): peak reduction % = (max baseline − max
post-DR)/max baseline; energy avoided = Σ(baseline − post-DR) over all hours;
energy shifted = Σ positive increase outside the window; window reduction =
shifted + avoided-in-window; participation = participants/targeted; customer
savings = bill without DR − bill with DR (incl. rebates).

**Demo results (PTR 0.75 €/kWh, 17–21 h, 21/28/29 July, 40 targets):** 21
participants (52.5 %), peak **931 → 890 kW (−4.37 %)**, window reduction 469.4 kWh
= **427.3 kWh shifted + 42.1 kWh avoided**, customer savings 365.35 € incl.
356.92 € rebates.

![Campaign](../diagrams/figures/fig_campaign_profile.png)
![Energy accounting](../diagrams/figures/fig_energy_accounting.png)

# 13. API endpoints

All endpoints are under `/api`; interactive documentation at `/docs`. Write
operations (POST/DELETE) require `X-API-Key` when `DR_API_KEY` is set.

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Liveness |
| POST | /data/generate | Generate synthetic dataset (+ re-segment) |
| POST | /data/import | Import CSV readings (multipart, ≤ 20 MB) |
| GET | /data/quality | Last quality report + integrity checks |
| GET | /analytics/overview | Portfolio KPIs, peak window, top consumers |
| GET | /analytics/system-load | hourly / daily / weekly_profile / average_day |
| GET | /analytics/heatmap | Day × hour matrix (portfolio or customer) |
| GET | /analytics/peaks | Peak window detection |
| GET | /customers | Filter / sort / paginate customers |
| GET | /customers/{id} | Profile, features, segment |
| GET | /customers/{id}/consumption | hourly / daily / average_day |
| POST | /segmentation/run | Run clustering (auto or fixed k) |
| GET | /segmentation/latest | Latest run: metrics, profiles, assignments, validation |
| GET | /recommendations | Portfolio ranking |
| GET | /recommendations/{id} | Customer recommendations (flat/tou savings, window) |
| GET | /baseline/{id} | Baseline vs actual for a day (method, adjustment) |
| GET | /campaigns/options | Objectives, mechanisms, segments, suggested days |
| GET/POST | /campaigns | List / create & target |
| GET/DELETE | /campaigns/{id} | Detail / delete |
| POST | /campaigns/{id}/simulate | Simulate response and measure |
| GET | /campaigns/{id}/notifications | Personalised messages |
| GET | /tariffs | Default parameters and descriptions |
| POST | /tariffs/simulate | Compare 5 tariffs (customer / segment / portfolio) |
| GET | /impact | Impact of a simulated campaign |
| GET | /portal/{id}/display | Simulated in-home display (simulation clock) |
| GET | /portal/{id}/summary | Web-portal data |
| GET | /portal/{id}/notifications | Customer inbox |
| POST | /portal/{id}/chat | Rule-based assistant |
| GET | /system/info | Versions, configuration, assumptions |

Errors: 404 unknown resource, 409 no dataset, 422 validation error, 401 invalid
key, 413 upload too large, 500 generic (details only in server logs).

# 14. Security considerations

* **Access control** – optional API key on all state-changing endpoints,
  compared in constant time (`hmac.compare_digest`); reads remain open in the
  demo. Production would need user accounts and roles (operator vs customer).
* **Input validation** – Pydantic schemas (ranges, enums, list sizes, cross-field
  checks), query patterns, CSV schema validation, 20 MB upload limit.
* **Transport & browser** – restrictive CORS (configured origins, limited
  methods/headers); `X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy` headers; production must add HTTPS (reverse proxy).
* **Secrets** – only via environment variables (`.env` git-ignored,
  `.env.example` documented).
* **Error handling** – generic 500 messages; stack traces only in logs.
* **Container** – non-root user, health check, data in a named volume.

# 15. Privacy considerations

Consumption data reveals private life (IEA p.158; Accenture p.19). Measures:
pseudonymous IDs, no name/address/payment data (**data minimisation**);
**opt-in** flag honoured by targeting (IEA p.158); appliance information is
*self-declared*; only targeted notifications; synthetic data in the
demonstration; the ground-truth archetype is never exposed. Future work: consent
management UI, retention policy, aggregation thresholds for reports, audit logs.

# 16. Testing summary

* Backend: **75 pytest tests** – data (generation size/reproducibility, units,
  weekday/weekend, missing values, interpolation, invalid values, integrity,
  schema), ML (features on a known profile, scaling, assignment, reproducibility,
  k rule, labels, ARI), DR (rules, flat-tariff savings = 0, CO₂ only on avoided
  energy, baselines, adjustment cap, control group, shift conservation, avoided
  energy, peak reduction, staggering neutrality, legitimate peaks kept by cleaning), tariffs (each tariff, PTR
  rebate, response conservation) and API (valid/invalid requests, 404s, campaign
  workflow, chat, CSV import, API key). All passed.
* Frontend: **8 Vitest tests** (navigation, data loading, error state, form
  validation, segmented control, chat). All passed; one intermittent timeout was
  observed once and mitigated (see the AI usage report).

# 17. Limitations

1. Synthetic data: results show how the method works, not real savings.
2. Behavioural parameters (flexible fractions, participation probabilities,
   response intensity) are assumptions without empirical calibration — the
   sources do not provide them.
3. Recommendations infer appliance use from hourly data and declarations; no
   disaggregation model.
4. Labels are heuristic rules over centroids; segments depend on the dataset.
5. Simulated channels (no real IHD, SMS, e-mail or push integration); chat is
   rule-based and English-centred.
6. No authentication/roles; open demo mode by default.
7. Fast ancillary services (seconds–minutes) are out of scope (need automation,
   IEA p.164). Network constraints and wholesale market bidding are not modelled.
8. RTP wholesale prices are a stylised function of portfolio load.

# 18. Future improvements

* Pilot with real (anonymised) smart-meter data and calibration of response
  parameters through randomised controlled trials.
* Authentication (OAuth2/OIDC), role-based access, consent management, audit.
* PostgreSQL/TimescaleDB with Alembic migrations; scheduled ingestion.
* Weather-normalised and machine-learning baselines; uncertainty intervals.
* Additional clustering methods (Gaussian mixtures, DTW-based) and stability
  analysis.
* Real notification channels (e-mail/SMS/push) with frequency capping.
* Optional automation (smart thermostats, EV smart charging) as a second tier,
  and market interfaces (capacity/balancing products via an aggregator).
