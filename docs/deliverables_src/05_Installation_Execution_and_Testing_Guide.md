# 1. Overview

The platform has two parts:

* **Backend** – Python / FastAPI REST API (`backend/`), port **8000**.
* **Frontend** – React application (`frontend/`): development server on port
  **5173**, or compiled and served by FastAPI on port 8000.

Two ways to run it: **Docker** (one command, recommended for demonstrations) or
**local installation** (development). Every command in this guide was executed
on 2026-11-26 on Windows 11 (Git Bash and PowerShell) from a fresh clone of the
repository; results are reported in § 9.

# 2. Software prerequisites

| Tool | Tested version | Required for |
|---|---|---|
| Python | 3.14.7 (≥ 3.11 supported) | backend, tests, pipeline |
| Node.js + npm | 26.13.1 + npm 11.20 (Node ≥ 20.19) | frontend |
| Git | 2.x | cloning |
| Docker Desktop / Engine + Compose v2 | 29.8.2 | Docker option only |
| A modern browser | Edge / Chrome / Firefox | UI |

Check:

```bash
python --version        # Windows may use:  py -3 --version
node --version
npm --version
docker --version        # optional
```

# 3. Get the source code

```bash
git clone <repository-url> Demand-Response-DR-
cd Demand-Response-DR-
```

# 4. Option A – Docker

```bash
docker compose up --build -d
docker compose ps                     # STATUS should become "healthy"
curl http://localhost:8000/api/health # {"status":"ok","version":"1.0.0"}
```

Open **http://localhost:8000** (application) and **http://localhost:8000/docs**
(interactive API documentation).

* First start: the image is built (Node stage compiles the React app, Python stage
  installs the API), then the synthetic dataset is generated and segmented
  automatically (≈ 10–20 s).
* Data persist in the named volume `dr-data`.
* Stop: `docker compose down` · reset all data: `docker compose down -v`.
* Logs: `docker compose logs -f`.

# 5. Option B – Local installation

## 5.1 Environment configuration (optional)

```bash
cp .env.example .env        # PowerShell: Copy-Item .env.example .env
```

| Variable | Default | Meaning |
|---|---|---|
| `DR_DATABASE_URL` | `sqlite:///<repo>/data/dr_platform.db` | Database (PostgreSQL: `postgresql+psycopg://user:pwd@host/db` + `pip install "psycopg[binary]"`) |
| `DR_API_KEY` | empty | If set, POST/DELETE need header `X-API-Key` |
| `DR_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed browser origins |
| `DR_AUTO_SEED` | `true` | Generate the demo dataset when the DB is empty |
| `DR_RANDOM_SEED`, `DR_N_CUSTOMERS`, `DR_N_DAYS`, `DR_START_DATE` | 42, 100, 30, 2026-07-01 | Synthetic dataset |
| `DR_EMISSION_FACTOR_KG_PER_KWH` | empty | CO₂ factor for avoided energy (only with a documented source) |

Without a `.env` file the defaults are used.

## 5.2 Python environment and dependencies

```bash
cd backend
python -m venv .venv
# Git Bash:     source .venv/Scripts/activate
# PowerShell:   .venv\Scripts\Activate.ps1
# Linux/macOS:  source .venv/bin/activate
pip install -r requirements-dev.txt
```

`requirements.txt` holds runtime dependencies; `requirements-dev.txt` adds pytest
and httpx.

## 5.3 Database initialisation and dataset generation

Nothing to do manually: at start-up the API creates the tables and, if the
database is empty, generates the synthetic dataset (100 customers × 30 days),
cleans it and runs the segmentation. To regenerate later:

* UI: *Technical Information → Data management → Regenerate dataset*;
* API: `POST /api/data/generate` with `{"n_customers":100,"n_days":30,"seed":42}`;
* or delete `data/dr_platform.db` and restart.

## 5.4 Run the backend

```bash
# still in backend/ with the virtual environment active
uvicorn app.main:app --reload --port 8000
```

Check http://localhost:8000/api/health and http://localhost:8000/docs.

## 5.5 Frontend installation and execution (second terminal)

```bash
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173**. The Vite development server proxies `/api` and
`/docs` to port 8000 (set `VITE_API_PROXY` to use another backend URL).

**Production build served by FastAPI:**

```bash
cd frontend
npm run build              # type-check (tsc -b) + vite build -> frontend/dist
```

Restart uvicorn: the application is then available at http://localhost:8000.

# 6. API access

* Base URL `http://localhost:8000/api`; OpenAPI UI `/docs`; schema `/openapi.json`.
* Examples:

```bash
curl http://localhost:8000/api/analytics/overview
curl "http://localhost:8000/api/recommendations/C002?tariff=tou"
curl -X POST http://localhost:8000/api/portal/C002/chat -H "Content-Type: application/json" -d "{\"question\":\"What is Demand Response?\"}"
```

* With `DR_API_KEY=secret`, write calls need `-H "X-API-Key: secret"`; the
  browser UI sends `VITE_API_KEY` if defined at build time.

# 7. Testing

```bash
# Backend: 75 tests (data, machine learning, DR, tariffs, API)
cd backend
python -m pytest

# Frontend: 8 tests (rendering, data loading, form validation, controls)
cd frontend
npm test

# Frontend type checking
npm run typecheck
```

The backend tests use a temporary database and never touch `data/dr_platform.db`.

Experiment reproduction (no UI): `python scripts/run_pipeline.py` from the
repository root (see the Reproduction Guide).

# 8. Expected application behaviour

| Page | You should see |
|---|---|
| Overview | 100 customers, 380.6 MWh, system peak 931 kW (29 Jul 17:00), peak window 17:00–21:00 |
| Consumption Analytics | Hourly/daily/weekly charts, heatmap, data quality (154 imputed cells), customer explorer |
| Consumer Segmentation | k = 6, silhouette 0.453, six named segments, scatter and centroid table |
| DR Recommendations | 109 kW potential; C002: EV charging after 23:00 (1.06 kW) |
| Campaign Management | Form pre-filled (PTR 0.75 €/kWh, 21/28/29 Jul, 17–21 h); create → 40 ranked targets; simulate |
| Tariff Simulator | 5 tariffs, bills, price curves, stakeholder benefits |
| Customer Portal | In-home display with peak warning at 17–21 h, web portal, chat |
| Impact Evaluation | Empty until a campaign is simulated; then −4.37 % peak, 427.3 kWh shifted, 42.1 kWh avoided (first campaign on a fresh DB) |
| Technical Information | Versions, configuration, assumptions, data management |

# 9. Verification log (2026-11-26)

All commands below were run on a **fresh `git clone`** of the repository
(Windows 11, Git Bash; Python 3.14.7, Node 26.13.1, Docker 29.8.2).

| Check | Command | Result |
|---|---|---|
| Configuration | `cp .env.example .env` | OK (defaults used) |
| Python environment | `python -m venv .venv` + `pip install -r requirements-dev.txt` | OK |
| Backend tests | `python -m pytest` | **75 passed** (44 s) |
| Frontend install | `npm ci` | OK (155 packages) |
| Frontend build | `npm run build` | OK (tsc + vite) |
| Frontend tests | `npm test` | **8 passed** |
| Type check | `npm run typecheck` | OK, no error |
| Backend run | `uvicorn app.main:app --port 8002`* | `/api/health` OK; DB created in `data/`; built UI served at `/` |
| Dev server | `VITE_API_PROXY=http://127.0.0.1:8002 npx vite --port 5174`* | UI, `/api` and `/docs` proxied (via `http://localhost:5174`) |
| Pipeline | `python scripts/run_pipeline.py` | Same results as the reference run (peak −4.368 %, 427.32 kWh shifted) |
| Docker | `docker compose up --build -d` | container **healthy**, `/api/health` OK, UI served; `docker compose down -v` OK |

\* Alternative ports were used during the check because 8000/5173 were
occupied by another instance; the default commands differ only by the port.

# 10. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `python` not found on Windows | Use `py -3` or install Python from python.org (disable the Microsoft Store alias). |
| `npm` not found | Install Node.js LTS and reopen the terminal. |
| Port 8000 or 5173 already in use | `uvicorn app.main:app --port 8001` and `VITE_API_PROXY=http://127.0.0.1:8001 npm run dev`. |
| Frontend shows "Something went wrong / Failed to fetch" | Backend not running or wrong proxy target; check `/api/health`. |
| HTTP 409 "No dataset loaded" | `DR_AUTO_SEED=false` and empty DB → regenerate via API/UI. |
| HTTP 401 | `DR_API_KEY` set: send `X-API-Key` (or `VITE_API_KEY` for the UI). |
| Dev server not reachable on `http://127.0.0.1:5173` | Vite listens on `localhost` (IPv6 `::1` on Windows): open `http://localhost:5173`, or run `npm run dev -- --host 127.0.0.1`. |
| Charts empty after code changes | Rebuild the frontend (`npm run build`) or use `npm run dev`. |
| Docker "cannot connect to the Docker daemon" | Start Docker Desktop and wait until it is running. |
| PowerShell blocks `Activate.ps1` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or call `.venv\Scripts\python.exe` directly. |
| Different numbers than in the documents | Database not fresh (campaign IDs change the simulation seed) → delete `data/dr_platform.db` / `docker compose down -v`. |
