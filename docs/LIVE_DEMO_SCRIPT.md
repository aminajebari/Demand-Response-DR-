# Live Demonstration Script (5–8 minutes)

**Goal:** show the complete workflow Analyze → Segment → Target → Recommend →
Engage → Measure → Improve on the running application.
**Audience:** energy-sector evaluators. **Presenters:** one driver + one narrator
(roles rotate; every member can run the full demo).

---

## 0. Before the session (T − 30 min)

### Launch – option A (Docker, recommended in the room)
```bash
cd Demand-Response-DR-
docker compose up --build -d
# wait ~20 s, then check:
curl http://localhost:8000/api/health        # {"status":"ok",...}
```
Open **http://localhost:8000** in the browser (full screen, zoom 90 %).

### Launch – option B (local Python + built frontend)
```bash
cd frontend && npm ci && npm run build && cd ..
cd backend && .venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
uvicorn app.main:app --port 8000
```
Open **http://localhost:8000**.

### Reset to a clean, known state (important)
The demo is deterministic with seed 42. To start from a clean database:
* Docker: `docker compose down -v && docker compose up -d`
* Local: stop uvicorn, delete `data/dr_platform.db`, restart uvicorn.

Pre-flight checklist: health OK · Overview shows 100 customers / 931 kW peak ·
no campaign exists yet · second browser tab open on `/impact` · fallback folder
`docs/screenshots/` opened in a file viewer.

---

## 1. Script

| # | Time | Page | Action (driver) | Talking points (narrator) |
|---|---|---|---|---|
| 1 | 0:00 | **Overview** | Open the dashboard. | "A utility portfolio of 100 synthetic customers, 30 days of hourly smart-meter data — 72 residential, 18 commercial, 10 industrial." Point at the synthetic-data banner. |
| 2 | 0:40 | Overview | Point at KPIs and the stacked chart. | Total energy 380.6 MWh; system peak **931 kW**. "The peak window is *detected from data*: 17:00–21:00." Highest-peak days are event candidates. Flexibility estimate ≈ 12.8 % of peak — IEA cites ≈ 15 % as typical DR potential (p.154), ours is a model assumption. |
| 3 | 1:20 | **Consumption Analytics** | Hourly → Daily → Weekly toggle; hover the heatmap evening cells. | Peak recurs on weekdays 17–20 h; weekends lower. Data-quality card: missing values, negative readings and spikes were detected and cleaned (154 cells imputed, flagged). |
| 4 | 2:00 | Analytics – customer explorer | Click **C002**. | Historical consumption of one customer; typical day vs similar customers; declared appliances (EV, dishwasher…) — *declared*, no sensor installed. |
| 5 | 2:30 | **Consumer Segmentation** | Show model-selection chart; click **Run clustering** (automatic). | 9 standardised features, K-Means, k = 6 chosen by silhouette (parsimony rule). Names come from centroids, not from hand labels. |
| 6 | 3:00 | Segmentation | Click the segment **Flexible residential consumers**. | Highest flexibility share (~51 %): EV-charging households. Scatter highlights them; ARI validation vs hidden archetypes. |
| 7 | 3:30 | **DR Recommendations** | Select **C002** (top of the list or via segment table). | "Charge your EV after 23:00 using the car's timer" — high confidence, 1.06 kW less in the peak, 159 kWh/month *shifted*, 0 kWh avoided. Toggle **Flat price**: savings of shifting drop to 0 € → why dynamic pricing matters (IEA p.167). |
| 8 | 4:10 | **Campaign Management** | Keep defaults (PTR 0.75 €/kWh, all segments, 17–21 h, suggested days 21/28/29 Jul, max 40) → **Create campaign & target customers**. | Targeting ranks customers by expected kW × participation probability; opt-out customers excluded; one personalised message per target on their own channel (no broadcast). Show one notification. |
| 9 | 4:50 | Campaign | Click **Simulate consumer response**. | Simulated participation ≈ 53 % (21/40); peak 931 → 890 kW (−4.4 %); **427.3 kWh shifted vs 42.1 kWh avoided** — never mixed. |
| 10 | 5:20 | **Impact Evaluation** | Open the full impact page; switch event days; toggle the M&V baseline variant. | Baseline vs post-DR curves. M&V: the comparable-days baseline under-estimates hot event days (measured 148 kWh vs true 469 kWh); with a capped same-day adjustment 464 kWh — the IEA baseline accuracy/simplicity trade-off (p.165). |
| 11 | 6:10 | **Customer Portal** | In-home display for C002; move the clock slider 15 h → 18 h. | Peak warning appears at 17 h; personalised tip; latest campaign message. Then **Chat**: click "When should I use my washing machine?" and "What is Demand Response?". Rule-based, deterministic, no external AI. |
| 12 | 6:50 | **Tariff Simulator** | Scope = Portfolio → Run simulation; click **CPP** then **PTR** rows. | Consumer savings vs utility procurement cost vs system peak, kept separate. PTR warning: rebates paid even without behaviour change because of baseline noise (IEA p.169). ToU/RTP reduce the system peak most in this simulation. |
| 13 | 7:30 | Close | Back to Overview. | Recap the loop; limitations (synthetic data, illustrative assumptions); next steps (pilot with real data, authentication, automation for fast services). |

Expected values above were produced with seed 42 on 2026-11-26 (they are
identical between the web app and `scripts/run_pipeline.py`). If the database
was not reset, campaign numbers will differ (each campaign uses its own seed).

---

## 2. Fallback plan (if something fails live)

1. **Restart quickly** (≤ 30 s): `docker compose restart` or restart uvicorn.
2. **Second instance**: keep the Docker container on port 8000 *and* a local
   uvicorn on port 8001 (`uvicorn app.main:app --port 8001`) ready.
3. **Pre-generated material – must be announced as such.** Say explicitly:
   *"The live system is not responding; I will show screenshots and results
   generated earlier with the same code and seed — this is not a live
   calculation."*
   * Screenshots of every page: `docs/screenshots/*.png` (captured from the
     running app with `scripts/capture_screenshots.py`).
   * Pre-computed results: `data/generated/pipeline_outputs/summary.json` and
     the detailed JSON/CSV files (regenerate with `scripts/run_pipeline.py`).
   * Presentation slides 14–15 contain the same workflow screenshots.

Never present the fallback material as if it were computed live.

## 3. Likely questions & short answers
* *Is this real data?* No — synthetic, seeded, documented; the platform also
  imports real CSV readings.
* *Why K-Means?* Simple, explainable, fast; quality checked with three metrics
  and against hidden ground truth.
* *How do you avoid counting shifted energy as savings?* Separate fields and
  formulas everywhere; flat-tariff savings of shifting = 0.
* *How reliable is the baseline?* Shown live: biased on extreme days; adjustment
  reduces the bias; this is the core settlement issue noted by IEA.
* *Where do participation rates come from?* Illustrative assumptions (not from
  the sources), configurable in `backend/app/core/domain.py`.
