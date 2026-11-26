# Team Work Distribution – Proj1 Demand Response

**Deadline:** 4 December 2026 · **Team size:** 5

Team members (alphabetical, as provided): Amina Jebari, Fedi Hadj Taieb,
Hend Zouch, Khalifa Bouneb, Mohsen Lhouja.

> Roles below use placeholders (**Member 1 … Member 5**). The team assigns each
> role to a person; no assignment has been made in this document.

| Role | Assigned to |
|---|---|
| Member 1 – DR Research & Business Models | `[to be assigned by the team]` |
| Member 2 – Data Engineering & Analytics | `[to be assigned by the team]` |
| Member 3 – Machine Learning & Segmentation | `[to be assigned by the team]` |
| Member 4 – Backend & System Architecture | `[to be assigned by the team]` |
| Member 5 – Frontend, Visualisation & Deliverables | `[to be assigned by the team]` |

**Shared rule:** every member must be able to explain the complete architecture
and the full demo workflow (Analyze → Segment → Target → Recommend → Engage →
Measure → Improve). Each member presents their module in the live demo and can
replace any other presenter.

---

## Member 1 – Demand Response Research and Business Models
**Responsibilities**
* IEA Chapter 6 analysis; Accenture complementary analysis.
* No-wire DR concept and its limits (behaviour vs automation, IEA p.157).
* Dynamic pricing and tariff business models (Flat, ToU, CPP, PTR, RTP).
* Real-world cases (PJM, France/EDF, Belgium, aggregation, ancillary services) and recommendations.
* Review every claim/citation in the deliverables.

**Expected outputs:** `docs/research/IEA_CHAPTER_6_ANALYSIS.md`,
`docs/research/ACCENTURE_REPORT_ANALYSIS.md`, business-model and case-study
slides, review checklist of citations.
**Code ownership:** `backend/app/services/tariffs.py` (`TARIFF_INFO`),
`backend/app/core/domain.py` (tariff parameters).
**Depends on:** Member 2 (data for tariff examples). **Feeds:** Members 3–5
(recommendation wording, tariff explanations, slides).

## Member 2 – Data Engineering and Analytics
**Responsibilities**
* Synthetic dataset generation and its realism checks.
* Validation, cleaning, missing-value handling, CSV import.
* Consumption analytics (system load, heatmaps, peak window detection).
* Baseline calculations (comparable days, adjustment, control group) and performance metrics/formulas.

**Expected outputs:** `data_generator.py`, `preprocessing.py`, `datastore.py`,
`baseline.py`, `analytics.py`; tests `test_data.py`, baseline tests; the
reproduction guide's data section.
**Depends on:** Member 4 (database models). **Feeds:** Members 3, 5.

## Member 3 – Machine Learning and Consumer Segmentation
**Responsibilities**
* Feature engineering (9 clustering features) and flexibility estimation.
* K-Means pipeline, k selection (silhouette, Davies–Bouldin, Calinski–Harabasz), label rules.
* Validation against synthetic ground truth (ARI).
* Recommendation engine logic and its assumptions.

**Expected outputs:** `features.py`, `clustering.py`, `recommendations.py`;
`test_ml.py`, recommendation tests; methodology section of the technical report.
**Depends on:** Member 2 (clean data). **Feeds:** Member 4 (campaign targeting), Member 5 (segment UI).

## Member 4 – Backend and System Architecture
**Responsibilities**
* FastAPI application, REST API design, Pydantic schemas, error handling.
* Database (SQLAlchemy models; PostgreSQL migration path).
* Campaign management (targeting, notifications, simulation) and impact API.
* Security (API key, validation, CORS, headers), tests, Docker.

**Expected outputs:** `backend/app/api/*`, `models`, `schemas`, `campaigns.py`,
`main.py`, `Dockerfile`, `docker-compose.yml`, `test_api.py`; installation guide.
**Depends on:** Members 2, 3. **Feeds:** Member 5 (API contract = `frontend/src/types`).

## Member 5 – Frontend, Visualisation and Deliverables
**Responsibilities**
* React dashboard (9 pages), design system, charts.
* Digital channels: in-home display, web portal, chat UI.
* Presentation, technical documentation layout, screenshots.
* Live demo rehearsal and fallback material.

**Expected outputs:** `frontend/src/*`, Vitest tests, `deliverables/01_*.pptx/pdf`,
`docs/LIVE_DEMO_SCRIPT.md`.
**Depends on:** Member 4 (API), Member 1 (narrative). **Feeds:** all (final deliverables).

---

## Integration points
| Interface | Producer → Consumer | Contract |
|---|---|---|
| Clean hourly matrix | M2 → M3 | `Snapshot.matrix` (hours × customers, kWh) |
| Features & segments | M3 → M4 | `compute_features()`, `SegmentationRun` |
| Recommendations | M3 → M4/M5 | `generate_recommendations()` JSON (fields fixed in `types/index.ts`) |
| REST API | M4 → M5 | OpenAPI at `/docs`; TypeScript types in `frontend/src/types` |
| Tariff parameters | M1 → M3/M4 | `DEFAULT_TARIFF_PARAMS` in `core/domain.py` |
| Narrative & citations | M1 → M5 | Research analyses |

## Suggested schedule (to 4 Dec 2026)
| Date | Milestone |
|---|---|
| 27–28 Nov | Everyone reads IEA ch. 6 + this repo; each member runs the app and tests locally |
| 29–30 Nov | Module owners review "their" code and assumptions; record changes in the development log |
| 1 Dec | Freeze code; full test run; Docker run |
| 2 Dec | Review deliverables (citations, numbers, team names); fill the human-verification section of the AI report |
| 3 Dec | Two full demo rehearsals incl. fallback |
| 4 Dec | Submission and live demonstration |

## Alternative allocation for a team of four
| Member | Combined roles |
|---|---|
| A | Member 1 (research & business models) + presentation narrative |
| B | Member 2 (data & analytics) + baseline/impact metrics |
| C | Member 3 (ML & recommendations) + Member 4's campaign logic |
| D | Member 4 (backend, security, Docker) + Member 5 (frontend & deliverables layout) |

Compatibility rationale: data and baseline share the same time-series code;
recommendations and campaign targeting share the same inputs; backend and
frontend share the API contract.
