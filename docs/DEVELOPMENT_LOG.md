# Development Log

This log records how the project was built, step by step, including every use of
generative AI. It is the factual source for
`deliverables/07_Generative_AI_Usage_Report.pdf`.

**AI tool used:** Claude Code (Anthropic), an agentic coding assistant running in
the VS Code extension, model *Claude Sonnet 5.5* (`claude-sonnet-5-5`).
No other generative AI tool was used during the sessions recorded here.

**Session start:** 2026-11-26. All entries below were produced in a single
Claude Code session driven by one master prompt written by the team (the
"MASTER PROJECT INSTRUCTION", reproduced in summary in the AI report).

---

## Entry 1 – Environment inspection (2026-11-26)

- Repository `Demand-Response-DR-` was empty (git initialised, no commits).
- The two reference PDFs were not in the repository; they were found in
  `Downloads/Project 1/Project 1/` and copied to `references/` (git-ignored,
  because they are copyrighted third-party documents).
- Environment found: Windows 11, Python 3.14.7 (and 3.11) through the `py`
  launcher, Docker 29.8 CLI (daemon not running), Microsoft Office 16
  (PowerPoint), Microsoft Edge, MiKTeX, `pdftotext`.
- **Node.js was not installed.** The AI downloaded the official portable
  Node.js v26.13.1 LTS zip from nodejs.org into
  `%LOCALAPPDATA%\Programs\node-v26.13.1-win-x64` after verifying its SHA-256
  checksum against the official `SHASUMS256.txt`.
- Python virtual environment created in `backend/.venv`.

## Entry 2 – Reading the sources (2026-11-26)

- Text extracted with `pdftotext -layout`.
- Page-numbering note: in `RE-POWERING-MARKETS.pdf`, printed page = PDF page − 1
  (Chapter 6 printed pp. 153–172 = PDF pp. 154–173). In the Accenture report,
  printed page = PDF page.
- The AI read the entire Chapter 6 (6.1, 6.2, 6.3, conclusion, Figures 6.1–6.8,
  Table 6.1, Boxes 6.1–6.2, footnotes 24–28) and all 52 pages of the Accenture
  report before writing code.
- Text-extraction limitation identified: figure contents (bar charts, pie
  chart of Fig. 6.3, Fig. 6.5 revenue chart) are only partially recoverable
  from the PDF text layer. The analysis therefore cites only values that are
  printed as text (e.g. percentages in Fig. 6.3 labels are visible but their
  mapping to categories is ambiguous in the extracted text — flagged as such).

## Entry 3 – Backend implementation (2026-11-26)

Code written by the AI (Claude Code) and executed/checked in the session:

- `backend/app/services/data_generator.py` – synthetic dataset (11 hidden
  archetypes, temperature-driven AC, stochastic appliance cycles, EV charging).
  First check: system peak falls at 17:00–19:00 (consistent with the
  illustrative ToU peak window 17–22 h).
- `preprocessing.py` – validation and cleaning (negative values, spikes,
  duplicates, gaps; interpolation ≤ 3 h; same-hour/day-type mean otherwise).
- `features.py` – 9 clustering features + flexibility estimate.
- `clustering.py` – StandardScaler + K-Means, k evaluated 2–8 with silhouette,
  Davies–Bouldin, Calinski–Harabasz and inertia.
  * **Iteration 1 problem found by the AI while testing:** pure "max
    silhouette" picked k = 8 although silhouette was almost flat for k = 4–8
    (0.450–0.456). Rule changed to "smallest k within 0.005 of the best
    silhouette" → k = 6.
  * **Iteration 1 problem:** greedy label assignment gave a residential
    cluster the label "Continuous baseload consumers". Replaced by an
    optimal (Hungarian) assignment of label rules to centroids and re-tuned the
    weights of the night-time rule. Checked on two seeds (42 and 7): labels
    consistent with the hidden archetypes; ARI vs archetypes 0.40 (k = 6) and
    0.52 (k = 8).
- `baseline.py` – comparable-days baseline (average / high-X-of-Y, optional
  same-day adjustment capped ±20 %), control-group factor, accuracy metrics.
- `recommendations.py` – 10 no-wire rules; shifted vs avoided energy kept
  separate; savings = 0 for shifting under a flat tariff (by design).
  * Problem found while testing: restaurants received no recommendation →
    added a "back-of-house loads" rule for businesses open during the window.
  * An unexplained `x 1.5` factor in the first flexibility formula was removed
    by the AI itself before testing (replaced by "behavioural fraction x load
    above base load").
- `tariffs.py`, `campaigns.py`, `chat_assistant.py`, `analytics.py`, API
  routers and `main.py`.
- **Bug found by the smoke test:** `DataFrame.where` with a row mask in the
  shifted-energy computation raised "Array conditional must be same shape" →
  replaced by row indexing.
- **Finding (not a bug):** on event days chosen as the hottest peak days, the
  unadjusted comparable-days baseline underestimated consumption by 6–8 %, so
  the measured reduction was only ~40 % of the true simulated reduction. Added a
  same-day adjusted baseline (09–11 h, ±20 % cap): bias reduced to −3.7 %…+1.2 %.
  This illustrates IEA (2016) p.165 on baseline accuracy/simplicity trade-offs.

## Entry 4 – Backend tests (2026-11-26)

- 73 pytest tests written by the AI (data, ML, DR, tariffs, API). First run:
  72 passed, 1 failed — the k-selection test did not mirror the documented
  fallback used when no k has clusters of ≥ 3 customers (40-customer test
  set). The test was corrected (the implementation was right). Result: 73 passed.
- Later a 74th test was added (staggering rule must be energy-neutral), see
  Entry 6.

## Entry 5 – Frontend (2026-11-26)

- React 19 + TypeScript 7 + Vite 8 + Tailwind 4 + Recharts 3 + Lucide.
- Chart colours chosen with the "dataviz" skill's palette validator (the AI
  ran `validate_palette.js`): a first M&V triplet blue/orange/green FAILED the
  colour-vision-deficiency check (green↔orange ΔE 3.6), so magenta was used
  for the estimated baseline instead (all checks pass).
- Type error found by `tsc`: `process` undefined in `vite.config.ts` →
  installed `@types/node`.
- **Visual check with headless Edge screenshots:** charts were empty in the
  first screenshots. Diagnosis: data present in the API, Recharts entry
  animations never completed in headless capture. Animations disabled
  (`isAnimationActive={false}`), which also matches the brief ("no unnecessary
  animations"). Heatmap width and select-width conflicts fixed.

## Entry 6 – Review of results & frontend tests (2026-11-26)

- **Modelling error found by the AI while reviewing the Recommendations page
  screenshot:** the "avoid simultaneous use" (staggering) rule reported
  28 kWh/month as *shifted* energy although it only moves load within the DR
  window → it would have inflated shifted-energy totals. Fixed (peak kW only)
  and a regression test added. Backend: 74 passed.
- 8 Vitest tests. First run: 2 failed. (1) The `aria-label` "Main
  navigation" was on `<aside>` instead of `<nav>` — a real accessibility bug in
  the component, fixed. (2) Duplicate elements because Testing Library's
  automatic cleanup needs `globals: true` in the Vitest config — fixed.
  Result: 8 passed; `tsc -b` clean; `vite build` OK.

## Entry 7 – Pipeline script, consistency check, Docker (2026-11-26)

- `scripts/run_pipeline.py` (CLI reproduction of all steps) written and run.
- **Inconsistency found by the AI:** the CLI selected event days 07-07/21/29
  while the web UI used 07-08/21/29 (the UI excluded the first week to give the
  baseline enough history). The rule was moved to one shared function
  `campaigns.suggest_event_days()`; afterwards CLI and web results are identical
  (peak reduction 4.368 %, true reduction 468.8 kWh, measured 169.9 kWh
  unadjusted / 424.7 kWh adjusted).
- **Checked, not a bug:** in one CLI run the adjusted-baseline measurement
  equalled the true reduction (468.8 kWh). Per-event biases (+6.6, +7.5,
  −14.1 kWh) were inspected: they cancel by coincidence.
- Docker Desktop started by the AI; `docker compose build` succeeded; container
  run on port 8001: health endpoint OK, dataset auto-generated, React app
  served, Docker HEALTHCHECK = healthy. `docker compose config -q` valid.

## Entry 8 – Demo data, screenshots, flaky test (2026-11-26)

- Server restarted with the latest code on a clean database; demo campaign
  re-created through the API: results identical to the CLI pipeline (4.368 %,
  21/40 participants, 426.73 kWh shifted, 42.07 kWh avoided).
- Screenshots of the 11 views captured into `docs/screenshots/` with headless
  Edge (`scripts/capture_screenshots.py`). An `ask` URL parameter was added to
  the chat so a captured screenshot shows a real answer.
- One Vitest run failed once (8 runs passed before/after). The failure output
  was not captured; the most likely cause is a timeout of a lazy-loaded page
  under machine load (Docker running). Mitigation: `asyncUtilTimeout` 5 s and
  `testTimeout` 20 s. Reported honestly as an intermittent failure.

## Entry 9 – Data-cleaning bug found while writing the technical report (2026-11-26)

- While documenting "9 out-of-range values removed" (only 4 spikes had been
  injected), the AI checked each removed reading against the clean synthetic
  data. **5 of the 9 were legitimate EV-charging readings** (e.g. 9.7 kW for a
  household with a 0.46 kW median) removed by the "20 × median" spike rule.
- Fix: physical limit 1.5 × contracted power when known; statistical fallback
  max(20 × median, 3 × P99) only without contract data. Regression test added
  (exactly the 4 injected spikes removed; EV maxima preserved). Backend: 75 passed.
- Consequences: imputed cells 159 → 154; suggested event days became
  21/28/29 July; campaign figures updated in all documents (427.3 kWh shifted,
  42.1 kWh avoided, −4.37 % peak, M&V 148 / 464 / 469 kWh). Screenshots and
  figures regenerated. Web app and CLI give identical results.

## Entry 10 – Fresh-clone validation of the installation guide (2026-11-26)

- Commits created (3 logical commits). The repository was cloned into a
  scratch folder and every command of the installation guide was executed:
  venv + pip, 75 backend tests passed, `npm ci`, `npm run build`, 8 frontend
  tests passed, type check OK, uvicorn (alternative port), Vite dev server with
  proxy, pipeline (identical results), `docker compose up --build -d` →
  healthy.
- Issues found: (1) `.env.example` contained a *relative* SQLite path that
  would create the database under `backend/data/` when uvicorn runs from
  `backend/` → line commented out (default absolute path used). (2) On Windows
  the Vite dev server answers on `localhost` (IPv6) but not on `127.0.0.1` →
  troubleshooting entry added.

## Entry 11 – Documentation consistency checks (2026-11-26)

- Test counts per file verified with `pytest --collect-only` (API 26, data 11,
  DR 17, ML 10, tariffs 11 = 75); the AI report draft said "19 DR tests" →
  corrected to 17.
- The documents said "10 recommendation rules"; the code has 11 (Entry 3 was
  written before the back-of-house rule was added) → corrected everywhere.
- PDFs (deliverables 2, 4, 5, 7) generated with headless Edge from
  `docs/deliverables_src/*.md`.

## Entry 12 – Deliverables and final audit (2026-11-26)

- Presentation built with python-pptx (18 slides, speaker notes, screenshots and
  figures) and exported to PDF with Microsoft PowerPoint (COM) — PowerPoint
  opened the file without error.
- **Problem found in the first slide review:** screenshots cropped inside
  PowerPoint were distorted/unreadable (slides 7, 9, 14); a stray Markdown `*`
  and a wrapped card title. Fixed by pre-cropping screenshots to the relevant
  regions; chart legend moved below the plot.
- Final audit: all PDFs open (18, 25, 14, 13, 12 pages); placeholder scan finds
  only the intentional `<repository-url>`; the AI report's human-review table is
  intentionally left for the team.
- Final test run on the final code: backend **75 passed**, frontend **8 passed**,
  type check OK, production build OK.
