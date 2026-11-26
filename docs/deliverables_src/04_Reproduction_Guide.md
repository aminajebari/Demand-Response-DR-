# 1. Purpose and principles

This guide explains how another student or researcher can **reproduce every
experimental result** of the project: dataset, cleaning, features, clustering,
baselines, recommendations, tariff simulation, campaign simulation and impact
evaluation.

Reproducibility rests on three principles:

1. **Determinism.** All randomness is seeded: the synthetic generator
   (`numpy.random.default_rng(seed)`), K-Means (`random_state = seed`, `n_init = 20`)
   and the campaign simulation (`seed + campaign id`). Default seed: **42**.
2. **One code path.** The web application and the command-line pipeline
   (`scripts/run_pipeline.py`) call the same service functions; results are
   identical (verified, see § 9).
3. **Explicit assumptions.** Every parameter lives in
   `backend/app/core/domain.py` and is exposed at `GET /api/system/info`.

> The data are **synthetic** and the campaign response is **simulated**.
> Reproducing the results reproduces the *method*, not real-world savings.

# 2. Prerequisites

| Software | Version used (tested) | Minimum |
|---|---|---|
| Python | 3.14.7 (Windows 11) | 3.11 |
| pip | 26.2 | recent |
| Node.js / npm | 26.13.1 / 11.x | Node 20.19 (only for the web UI) |
| Git | any | – |
| Docker (optional) | 29.8.2 | 24 |

Python packages (from `backend/requirements.txt`): FastAPI, Uvicorn, Pydantic 2,
SQLAlchemy 2, Pandas, NumPy, scikit-learn, python-multipart; tests: pytest, httpx.
Versions resolved during the reference run: FastAPI 0.142, Pandas 3.0,
NumPy 2.5, scikit-learn 1.9, SQLAlchemy 2.0.

# 3. Set-up

```bash
git clone <repository-url> Demand-Response-DR-
cd Demand-Response-DR-
python -m venv backend/.venv
# Windows:      backend\.venv\Scripts\activate
# Linux/macOS:  source backend/.venv/bin/activate
pip install -r backend/requirements-dev.txt
```

*Purpose:* creates an isolated Python environment with exactly the libraries
used by the experiments.

# 4. One-command reproduction

```bash
python scripts/run_pipeline.py --seed 42 --customers 100 --days 30
```

*Purpose:* runs the eight steps below in an **isolated database**
(`data/generated/pipeline_outputs/pipeline.db`, the application database is not
touched) and writes all outputs to `data/generated/pipeline_outputs/`. Runtime on
the reference laptop: 8–14 s.

| Step | Output file | Content |
|---|---|---|
| 1 Dataset generation & cleaning | `01_quality_report.json` | Missing/negative/out-of-range values, imputed cells |
| 2 Feature extraction | `02_features.csv` | 19 columns per customer (9 used for clustering) |
| 3 Peak detection | `03_peak_window.json` | Peak window, system peak, top peak days |
| 4 Clustering | `04_segmentation.json` | Metrics for k = 2…8, selected k, profiles, ARI |
| 5 Recommendations | `05_recommendations.json` | Every customer's no-wire recommendations |
| 6 Baseline accuracy | `06_baseline_accuracy.json` | Comparable-days baseline error per day |
| 7 Tariff simulation | `07_tariffs.json` | Bills and benefits of Flat/ToU/CPP/PTR/RTP |
| 8 Campaign & impact | `08_campaign_impact.json` | Targeting, simulation, KPIs, M&V |
| Summary | `summary.json` | Key numbers of all steps |

# 5. Step-by-step details

## 5.1 Dataset generation
`app/services/data_generator.py::generate_dataset(n_customers, n_days, start_date, seed)`

* 11 hidden archetypes with fixed shares (e.g. 20 % evening families, 10 % EV
  owners, 8 % offices, 4 % continuous industry) → 72 residential, 18 commercial,
  10 industrial customers for n = 100.
* Hourly kWh from 2026-07-01 00:00 for 30 days, synthetic temperature with a
  4-day heat wave starting at 60 % of the period.
* `inject_quality_issues()` adds 0.2 % missing values, 6 negative readings and
  4 spikes (seed + 1).
* Raw and processed CSV files: `data/raw/meter_readings_raw.csv`,
  `data/raw/customers.csv` (without the archetype), `data/processed/meter_readings_clean_wide.csv`,
  `data/generated/temperature.csv`.

## 5.2 Data preprocessing
`app/services/preprocessing.py::clean_measurements(long_df, contracted_kw)` —
rules in order: coercion, duplicate removal, hourly re-indexing, removal of
negative and out-of-range values (> 1.5 × contracted power; fallback
max(20 × median, 3 × P99) without contract), interpolation of gaps ≤ 3 h, filling
of longer gaps with the same-hour/same-day-type mean, flags.
**Expected (seed 42):** 144 missing, 6 negative, 4 out-of-range, **154 imputed
cells (0.21 %)**, all integrity checks true.

## 5.3 Feature extraction
`app/services/features.py::compute_features(matrix, customers)` — clustering
features: `log_avg_kw, log_max_kw, peak_offpeak_ratio, cv, evening_share,
daytime_share, night_share, weekend_ratio, flex_share`; plus descriptive
indicators (daily kWh, peak, peak/off-peak shares, base load, load factor,
flex kW). **Expected:** portfolio flexibility 119.4 kW = 12.8 % of the 930.7 kW
system peak.

## 5.4 Clustering
`app/services/clustering.py::run_clustering(features, customers, k=None, k_min=4, k_max=8, seed=42)`
StandardScaler → K-Means for k = 2…8 → parsimony rule (smallest k within 0.005 of
the best silhouette among k = 4…8 with clusters ≥ 3) → Hungarian label
assignment.

**Expected silhouette by k:** 2: 0.514 · 3: 0.387 · 4: 0.449 · 5: 0.443 ·
**6: 0.453 (selected)** · 7: 0.437 · 8: 0.456. ARI vs hidden archetypes 0.40.

| Segment | Size |
|---|---|
| Stable low-consumption users | 31 |
| Commercial daytime consumers | 20 |
| Evening-heavy consumers | 31 |
| Continuous baseload consumers | 4 |
| Flexible residential consumers | 10 |
| High-consumption peak users | 4 |

To test another k: `POST /api/segmentation/run {"k": 8}` or the UI selector.

## 5.5 Baseline calculation
`app/services/baseline.py::comparable_days_baseline(series, day, n_days=10, method="average"|"high_x_of_y", exclude_days, adjustment_hours)`
For one customer and day: `GET /api/baseline/C002?day=2026-07-21&method=average&adjust=false`.
Because no event happened in the raw data, the returned "actual" curve is the
true counterfactual; the difference is the baseline error.

## 5.6 DR recommendation generation
`app/services/recommendations.py::generate_recommendations(customer, series, temperature, window=[17..21], tariff="tou")`
API: `GET /api/recommendations/C002?tariff=tou`.
**Expected for C002 (EV owner):** 4 recommendations; "Charge your electric
vehicle after 23:00" shifts 159.1 kWh/month, 1.06 kW peak reduction, 30.22 €/month
on ToU, 0 € on a flat tariff. Portfolio: 109.5 kW, 12.64 MWh/month shifted,
1.62 MWh/month avoided.

## 5.7 Tariff simulation
`app/services/tariffs.py::compare_tariffs(...)`; API `POST /api/tariffs/simulate`
with body `{"scope":"portfolio","responsiveness":0.5,"reduction_share":0.2}`.
Event days default to the three highest-peak days with ≥ 7 days of history
(21, 28, 29 July). **Expected portfolio system-peak reduction:** ToU 8.51 %,
RTP 8.51 %, CPP 1.73 %, PTR 1.73 %, Flat 0 %.

## 5.8 Campaign simulation
`app/services/campaigns.py::create_campaign` + `simulate_campaign`; API:

```bash
curl -X POST http://localhost:8000/api/campaigns -H "Content-Type: application/json" -d "{\"name\":\"Heat-wave evening peak (PTR)\",\"objective\":\"peak_reduction\",\"mechanism\":\"ptr\",\"incentive_value\":0.75,\"target_segments\":[\"Commercial daytime consumers\",\"Continuous baseload consumers\",\"Evening-heavy consumers\",\"Flexible residential consumers\",\"High-consumption peak users\",\"Stable low-consumption users\"],\"window_start_hour\":17,\"window_end_hour\":21,\"event_dates\":[\"2026-07-21\",\"2026-07-28\",\"2026-07-29\"],\"max_customers\":40}"
curl -X POST http://localhost:8000/api/campaigns/1/simulate
```

The simulation seed is `global seed + campaign id`, so the **first campaign on a
fresh database** reproduces the reference numbers.

## 5.9 Performance evaluation
`GET /api/impact?campaign_id=1`. **Expected (campaign 1, fresh DB):**

| KPI | Value |
|---|---|
| Targeted / participants | 40 / 21 (52.5 %) |
| Peak before → after | 930.7 → 890.1 kW (−4.37 %) |
| Window energy reduction | 469.4 kWh |
| Energy shifted / avoided | 427.3 kWh / 42.1 kWh |
| Customer savings | 365.35 € (incl. 356.92 € PTR rebates) |
| M&V measured reduction (participants) | 148.2 kWh unadjusted, 463.7 kWh adjusted, true 469.4 kWh |

# 6. Reproducing through the user interface
Start the application (see the Installation guide), then follow
`docs/LIVE_DEMO_SCRIPT.md`; on a fresh database the UI shows the same numbers.

# 7. Varying the experiment
* Other seed / size: `python scripts/run_pipeline.py --seed 7 --customers 200 --days 45`
  (tested: runs in ~23 s and selects k = 4 for this variant; with 100 customers,
  segment labels were checked to be consistent for seeds 42 and 7). Results
  naturally differ from the reference values when the seed or size changes.
* Assumptions: edit `backend/app/core/domain.py` (tariffs, flexible fractions,
  recommendation constants, participation probabilities) and re-run.
* Own data: `POST /api/data/import` with a CSV `customer_id,timestamp,energy_kwh[,category]`
  (or the "Import CSV" button on the Technical page).

# 8. Running the tests

```bash
cd backend && python -m pytest       # 75 tests (data, ML, DR, tariffs, API)
cd frontend && npm ci && npm test    # 8 tests
```

# 9. Verification performed for this guide
On 2026-11-26 the pipeline was run from the command line and the same campaign
was created through the web API on a fresh database: all KPIs of § 5.9 were
identical in both runs. The figures of the technical report are generated from
the pipeline outputs by `scripts/build_deliverables/make_figures.py`.

# 10. Expected outputs checklist

- [ ] `summary.json` with k = 6, silhouette 0.453
- [ ] 154 imputed cells
- [ ] campaign: −4.37 % peak, 427.3 kWh shifted, 42.1 kWh avoided
- [ ] 75 backend tests and 8 frontend tests passing
