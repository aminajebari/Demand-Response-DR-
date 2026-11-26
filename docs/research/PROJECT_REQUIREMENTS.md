# Project Requirements – Proj1 Demand Response (DR)

Derived from the project brief, IEA (2016) *Re-powering Markets* ch. 6 and
Accenture (2015) *The New Energy Consumer*. See
[IEA_CHAPTER_6_ANALYSIS.md](IEA_CHAPTER_6_ANALYSIS.md) and
[ACCENTURE_REPORT_ANALYSIS.md](ACCENTURE_REPORT_ANALYSIS.md).

## 1. Problem statement
A utility (acting as retailer/aggregator of a portfolio of small and large
customers) wants to reduce its coincident peak demand and help customers lower
their bills **without installing new equipment** ("no-wire" DR), using the
hourly smart-meter data it already holds. Workflow:
**Analyze → Segment → Target → Recommend → Engage → Measure → Improve.**

## 2. Stakeholders
| Stakeholder | Need |
|---|---|
| DR programme operator (utility / aggregator) | Identify peaks and flexible customers, run targeted campaigns, measure impact |
| Residential / commercial / industrial customer | Understand consumption, receive personalised and actionable advice, compare tariffs, see savings |
| System (TSO/DSO perspective) | Lower peak, better load factor, valley filling |
| Evaluators (academic jury) | Correct, explainable, reproducible, honestly documented prototype |

## 3. Functional requirements

| ID | Requirement | Module | Status |
|---|---|---|---|
| FR-A1 | Generate ≥ 100 synthetic consumers × ≥ 30 days of hourly data, 3 categories, weekday/weekend variation, different peak behaviours | A | Implemented (`data_generator.py`) |
| FR-A2 | Import hourly readings from CSV (`customer_id,timestamp,energy_kwh[,category]`) | A | Implemented (`POST /api/data/import`) |
| FR-A3 | Validate data: schema, timestamps, non-numeric, negative, spikes, duplicates, gaps | A | Implemented (`preprocessing.py`) |
| FR-A4 | Handle missing values and flag imputed readings | A | Implemented |
| FR-A5 | Store history in a database | A | Implemented (SQLAlchemy, SQLite) |
| FR-A6 | Per-customer indicators: average daily, peak, peak-hour, off-peak, variability, flexibility | A | Implemented (`features.py`) |
| FR-A7 | Hourly, daily, weekly charts (system and customer) | A | Implemented (Analytics page) |
| FR-B1 | Feature extraction (≥ 7 load-shape features) | B | 9 features |
| FR-B2 | Scaling + K-Means; compare k with silhouette and other metrics | B | Implemented (silhouette, Davies–Bouldin, Calinski–Harabasz, inertia) |
| FR-B3 | Segment labels derived from cluster characteristics | B | Implemented (scoring rules + Hungarian assignment) |
| FR-B4 | Segmentation dashboard: distribution, characteristics, consumption, peak, flexibility, customer-level assignment | B | Implemented |
| FR-C1 | Contextual no-wire recommendations with all required fields | C | 11 rules |
| FR-C2 | Separate energy reduction and load shifting | C, G | Implemented everywhere |
| FR-C3 | CO₂ only with an explicitly documented factor | C | Configurable; disabled by default |
| FR-C4 | Baseline model from comparable historical periods; baseline vs actual; peak before/after | C | Implemented (`baseline.py`, M&V view) |
| FR-D1 | Create a campaign: segments, window, objective, incentive/pricing mechanism | D | Implemented |
| FR-D2 | Prioritise customers by flexibility and expected impact (no broadcast) | D | Implemented (score = expected metric × participation probability) |
| FR-D3 | Personalised recommendations and notifications per target | D, E | Implemented |
| FR-D4 | Simulate participation and track performance | D | Implemented (seeded simulation) |
| FR-E1 | Simulated in-home display (current, history, peak warning, recommendation, savings) | E | Implemented |
| FR-E2 | Web portal (consumption, profile, recommendations, tariffs, savings tracking) | E | Implemented |
| FR-E3 | Deterministic chat assistant answering the 5 required questions, no API key | E | Implemented (rule-based) |
| FR-E4 | Every notification linked to a customer and a campaign | E | Enforced by the data model |
| FR-F1 | Flat, ToU, CPP, PTR, RTP with configurable illustrative prices | F | Implemented |
| FR-F2 | Bills, price curves, response simulation, savings, pros/cons | F | Implemented |
| FR-F3 | Separate consumer, utility and system benefits | F | Implemented |
| FR-G1 | Impact dashboard with all required KPIs and explicit formulas | G | Implemented |
| FR-G2 | Segment-level performance | G | Implemented |
| FR-UI | 9-section navigation, fully functional controls | UI | Implemented |

## 4. Non-functional requirements
| ID | Requirement | How it is met |
|---|---|---|
| NFR-1 Reproducibility | Same seed → same data, clusters and campaign simulation | Seeded NumPy generators, `random_state` in K-Means; tested |
| NFR-2 Explainability | Every number traceable to a formula/assumption | Assumptions centralised in `core/domain.py`, shown in UI and docs |
| NFR-3 Honesty | Synthetic data and simulated results clearly labelled | Banner on every page; "simulated" flags in API |
| NFR-4 Privacy | Data minimisation, consent | Pseudonymous IDs, no personal data, opt-in respected |
| NFR-5 Security | Protect write operations, validate inputs | API key (constant-time check), Pydantic validation, upload limit, CORS, security headers |
| NFR-6 Portability | Run with SQLite now, PostgreSQL later | SQLAlchemy abstraction, `DR_DATABASE_URL` |
| NFR-7 Testability | Automated tests | 75 pytest + 8 Vitest tests |
| NFR-8 Deployability | One-command start | Docker multi-stage image + Compose |
| NFR-9 Performance | Interactive response times on 100 customers | All endpoints < 1 s except portfolio tariff simulation (~5 s) |
| NFR-10 Accessibility | Readable charts, no colour-only meaning | Validated palette, legends, labels, icons with status colours |

## 5. Assumptions (all documented in code and UI)
1. Data are **synthetic**; archetypes are hidden ground truth used only for validation.
2. Units: hourly energy in kWh = average kW over the hour.
3. Period: 30 summer days (July 2026) with a 4-day synthetic heat wave.
4. ToU periods: peak 17–22 h, off-peak 22–07 h, shoulder otherwise.
5. Prices are illustrative EUR values, not official tariffs.
6. Behavioural flexible fraction: 20 % (residential), 10 % (commercial), 8 % (industrial) of load above base load, plus bonuses for declared appliances (EV +25 %, AC +10 %, …), capped at 60 %.
7. Participation probabilities (information 30 %, ToU 40 %, PTR 50 %, CPP 55 %) and response intensity U(0.6, 1.0) are **illustrative**; no source provides them for behavioural DR.
8. Appliance ownership is "self-declared" in a simulated enrolment questionnaire (no sensor).

## 6. Out of scope / limitations
* Fast ancillary services (seconds–minutes) – require automation **[IEA p.164]**.
* Real messaging (SMS, e-mail, push) and physical IHD integration – simulated.
* Authentication of individual customers in the portal – prototype limitation.
* Real-world validation of savings – impossible with synthetic data.
* LLM chat – optional and not implemented; the deterministic assistant is the core.

## 7. Technology choices and deviations from the suggested stack
| Suggested | Used | Justification |
|---|---|---|
| Python 3.11+ | Python 3.14.7 locally, 3.12 in Docker | Available on the machine; code is compatible with ≥ 3.11 |
| FastAPI, Pydantic, Pandas, NumPy, scikit-learn, SQLAlchemy | Same | — |
| SQLite (+ PostgreSQL later) | SQLite; PostgreSQL via `DR_DATABASE_URL` | — |
| React, TypeScript, Vite, Tailwind, Recharts, Lucide | React 19, TypeScript 7, Vite 8, Tailwind 4, Recharts 3, Lucide | Latest stable versions at build time |
| Pytest, Vitest | Same (+ Testing Library) | — |
| Docker, Compose | Single-image deployment (FastAPI serves the built React app) | Simpler to run in a demo room; one port |
| — | No separate migration tool (Alembic) | Schema is created at start-up; acceptable for a prototype, noted as future work |
| — | Minimal `.env` loader instead of `python-dotenv` / `pydantic-settings` | Fewer dependencies |

## 8. Traceability brief → deliverables
| Brief item | Location |
|---|---|
| Research analyses | `docs/research/*.md` |
| Team distribution | `docs/TEAM_WORK_DISTRIBUTION.md` |
| Live demo script | `docs/LIVE_DEMO_SCRIPT.md` |
| Development log (for AI report) | `docs/DEVELOPMENT_LOG.md` |
| Deliverables 1, 2, 4, 5, 7 | `deliverables/` |
| Deliverable 3 (source code) | repository root (`backend/`, `frontend/`, `scripts/`) |
