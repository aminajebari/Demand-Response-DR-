# GridFlex DR – No-wire Demand Response Management Platform

Academic project **Proj1 – Demand Response (DR)**. A working prototype showing how
a utility can analyse hourly smart-meter data, segment its customers, target the
most flexible ones with personalised **behavioural** ("no-wire") recommendations,
engage them through digital channels and measure the impact of DR campaigns
under different tariff business models.

**Analyze → Segment → Target → Recommend → Engage → Measure → Improve**

> ⚠️ All customer data in this repository is **synthetic** (generated with a fixed
> seed) and all prices are **illustrative**. Campaign results are **simulations**,
> not real-world savings.

Main reference: IEA (2016), *Re-powering Markets*, Chapter 6 "Demand response".
Complementary reference: Accenture (2015), *The New Energy Consumer*.

---

## Features
| Module | What it does |
|---|---|
| A. Consumption data | Synthetic generator (100 customers × 30 days hourly), CSV import, validation, cleaning, imputation, analytics (hourly / daily / weekly, heatmaps) |
| B. Segmentation | 9 load-shape features → StandardScaler → K-Means; k chosen by silhouette (with Davies–Bouldin, Calinski–Harabasz); segment names derived from centroids |
| C. No-wire DR engine | 10 behavioural rules (EV timer, delay-start appliances, AC set-point/pre-cooling, staggering, after-hours shutdown, batch-process rescheduling…); load shifting and energy reduction always kept separate; baselines (comparable days, high-X-of-Y, same-day adjustment, control group) |
| D. Campaigns | Objective, mechanism (info / ToU / CPP / PTR), segments, window, event days; ranked targeting; personalised notifications; seeded participation simulation |
| E. Digital channels | Simulated in-home display, web portal and deterministic chat assistant (no external API key) |
| F. Tariffs | Flat, ToU, CPP, PTR, RTP: bills, price curves, response simulation, consumer / utility / system benefits |
| G. Impact | Baseline vs post-DR, peak reduction, avoided vs shifted energy, savings, participation, segment performance, M&V baseline error |

## Repository structure
```
backend/            FastAPI application (app/: api, core, database, models, schemas, services) + tests/
frontend/           React + TypeScript + Vite + Tailwind + Recharts dashboard (+ Vitest tests)
scripts/            run_pipeline.py (CLI reproduction), capture_screenshots.py, build_deliverables/
data/               raw/ processed/ generated/  (regenerated at runtime; CSVs are git-ignored)
docs/               research analyses, requirements, team plan, demo script, development log, screenshots, diagrams
deliverables/       presentation (PPTX + PDF) and PDF reports
Dockerfile, docker-compose.yml, .env.example
```

## Quick start

### Option 1 – Docker (one command)
```bash
docker compose up --build
# open http://localhost:8000      (API docs: http://localhost:8000/docs)
```

### Option 2 – Local development
Prerequisites: Python ≥ 3.11, Node.js ≥ 20.19 (tested with Python 3.14.7 and Node 26.13.1).

**Backend** (terminal 1):
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```
On first start the database (`data/dr_platform.db`) is created and the synthetic
dataset is generated and segmented automatically.

**Frontend** (terminal 2):
```bash
cd frontend
npm ci
npm run dev
# open http://localhost:5173  (Vite proxies /api to port 8000)
```
Alternatively `npm run build` and open http://localhost:8000 – FastAPI serves the
built app from `frontend/dist`.

### Tests
```bash
cd backend && python -m pytest          # 75 tests
cd frontend && npm test                 # 8 tests
cd frontend && npm run typecheck        # TypeScript
```

### Reproduce the experiments without the UI
```bash
backend/.venv/Scripts/python scripts/run_pipeline.py      # Windows
backend/.venv/bin/python scripts/run_pipeline.py          # Linux/macOS
```
Outputs (quality report, features, segmentation, recommendations, baseline
accuracy, tariffs, campaign impact, summary) are written to
`data/generated/pipeline_outputs/`.

## Configuration
Copy `.env.example` to `.env`. Key variables: `DR_DATABASE_URL` (SQLite by
default, PostgreSQL supported through SQLAlchemy), `DR_API_KEY` (protects all
write endpoints with the `X-API-Key` header), `DR_RANDOM_SEED`,
`DR_EMISSION_FACTOR_KG_PER_KWH` (empty by default: CO₂ is only estimated with a
documented factor).

## Documentation
* `docs/research/IEA_CHAPTER_6_ANALYSIS.md`, `docs/research/ACCENTURE_REPORT_ANALYSIS.md`, `docs/research/PROJECT_REQUIREMENTS.md`
* `docs/TEAM_WORK_DISTRIBUTION.md`, `docs/LIVE_DEMO_SCRIPT.md`, `docs/DEVELOPMENT_LOG.md`
* `deliverables/` – presentation, technical description, reproduction guide, installation & testing guide, generative-AI usage report

## Limitations
Synthetic data; illustrative prices and participation assumptions; no customer
authentication in the portal; simulated (not real) messaging and in-home display;
fast ancillary services out of scope (require automation). See the technical
report for details.

## Use of generative AI
This project was developed with the assistance of Claude Code (Anthropic). See
`deliverables/07_Generative_AI_Usage_Report.pdf` and `docs/DEVELOPMENT_LOG.md`.
The team is responsible for the final implementation.

## Team
Proj1 – Demand Response. Amina Jebari, Fedi Hadj Taieb, Hend Zouch, Khalifa Bouneb, Mohsen Lhouja.

Repository URL: `[to be added by the team after publication]`
