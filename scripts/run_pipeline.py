"""Reproduce the complete experimental pipeline from the command line.

Steps: generate -> clean -> features -> clustering -> recommendations ->
baseline -> tariffs -> campaign simulation -> impact. Every step writes its
outputs to an output folder (default: data/generated/pipeline_outputs) so that
results can be inspected and compared without the web interface.

It uses an isolated SQLite database inside the output folder, so it never
touches the application's database.

Usage (from the repository root):
    backend/.venv/Scripts/python scripts/run_pipeline.py            (Windows)
    backend/.venv/bin/python scripts/run_pipeline.py                (Linux/macOS)
Options: --seed 42 --customers 100 --days 30 --out data/generated/pipeline_outputs
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--customers", type=int, default=100)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--out", default=str(ROOT / "data" / "generated" / "pipeline_outputs"))
    args = ap.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    db = out / "pipeline.db"
    if db.exists():
        db.unlink()
    os.environ["DR_DATABASE_URL"] = f"sqlite:///{db.as_posix()}"
    os.environ["DR_DATA_DIR"] = str(out / "data")
    os.environ["DR_RANDOM_SEED"] = str(args.seed)
    sys.path.insert(0, str(ROOT / "backend"))

    from app.database.session import SessionLocal, init_db
    from app.services import analytics
    from app.services import campaigns as camp
    from app.services.baseline import baseline_accuracy, comparable_days_baseline
    from app.services.datastore import generate_and_store, store
    from app.services.features import CLUSTERING_FEATURES, detect_peak_window, flexible_fraction
    from app.services.recommendations import generate_recommendations
    from app.services.tariffs import compare_tariffs, merge_params

    def save(name: str, obj) -> None:
        (out / name).write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")
        print(f"      -> {out / name}")

    t0 = time.time()
    init_db()
    summary: dict = {"generated_at": datetime.now().isoformat(timespec="seconds"), "seed": args.seed,
                     "note": "Synthetic data; simulated results. Not real-world measurements."}
    with SessionLocal() as s:
        print("[1/8] Generating synthetic dataset and cleaning it ...")
        report = generate_and_store(s, args.customers, args.days, args.seed, "2026-07-01")
        save("01_quality_report.json", report)
        snap = store.get(s)
        summary["dataset"] = {"customers": report["customers"], "hours": report["hours"],
                              "imputed_cells": report["imputed_cells"]}

        print("[2/8] Extracting features ...")
        snap.features.to_csv(out / "02_features.csv")
        print(f"      -> {out / '02_features.csv'}  ({len(CLUSTERING_FEATURES)} clustering features)")

        print("[3/8] Peak detection ...")
        peak = detect_peak_window(snap.matrix)
        save("03_peak_window.json", peak)

        print("[4/8] Clustering (StandardScaler + K-Means, automatic k) ...")
        run = analytics.run_segmentation(s, snap, None, 4, 8, args.seed)
        save("04_segmentation.json", {"k": run.k, "silhouette": run.silhouette, "evaluation": run.evaluation,
                                      "profiles": run.profiles, "validation": run.validation})
        summary["segmentation"] = {"k": run.k, "silhouette": run.silhouette,
                                   "labels": [p["label"] for p in run.profiles],
                                   "ari_vs_archetypes": run.validation.get("adjusted_rand_index_vs_archetype")}

        print("[5/8] No-wire recommendations for every customer ...")
        cust = snap.customers.set_index("id")
        recs, totals = {}, {"peak_reduction_kw": 0.0, "shifted_kwh_month": 0.0, "avoided_kwh_month": 0.0}
        for cid in snap.matrix.columns:
            r = generate_recommendations({"id": cid, **cust.loc[cid].to_dict()}, snap.matrix[cid], snap.temperature)
            recs[cid] = r
            totals["peak_reduction_kw"] += r["summary"]["peak_reduction_kw"]
            totals["shifted_kwh_month"] += r["summary"]["energy_shifted_kwh_month"]
            totals["avoided_kwh_month"] += r["summary"]["energy_avoided_kwh_month"]
        save("05_recommendations.json", recs)
        summary["recommendations"] = {k: round(v, 2) for k, v in totals.items()}

        print("[6/8] Baseline accuracy on non-event days (comparable-days method) ...")
        load = snap.matrix.sum(axis=1)
        days = sorted({d for d in load.index.normalize()})[10:]
        acc = []
        for d in days:
            b = comparable_days_baseline(load, d)["baseline"]
            actual = load[load.index.normalize() == d].to_numpy()
            acc.append({"date": d.date().isoformat(), **baseline_accuracy(b, actual, list(range(17, 22)))})
        save("06_baseline_accuracy.json", acc)

        print("[7/8] Tariff comparison for the whole portfolio ...")
        events = camp.suggest_event_days(snap.matrix, 3)  # same rule as the web UI
        flex = {c: flexible_fraction(cust.loc[c].to_dict()) for c in snap.matrix.columns}
        import pandas as pd
        tar = compare_tariffs(snap.matrix, list(snap.matrix.columns), flex, merge_params(None),
                              [pd.Timestamp(e).date() for e in events], list(range(17, 22)), 0.5, 0.2, load)
        save("07_tariffs.json", tar)
        summary["tariffs"] = {r["tariff"]: {"bill_before": r["bill_before"], "bill_after": r["bill_after"],
                                            "system_peak_reduction_pct": r["system_peak_reduction_pct"]}
                              for r in tar["results"]}

        print("[8/8] DR campaign: targeting, simulation and impact ...")
        segs = [p["label"] for p in run.profiles]
        c = camp.create_campaign(s, snap, run, {
            "name": "Pipeline PTR campaign", "objective": "peak_reduction", "mechanism": "ptr",
            "incentive_value": 0.75, "target_segments": segs, "window_start_hour": 17, "window_end_hour": 21,
            "event_dates": events, "max_customers": 40}, args.seed)
        res = camp.simulate_campaign(s, snap, c, run)
        save("08_campaign_impact.json", res)
        summary["campaign"] = {k: res[k] for k in ("targeted", "participants", "participation_rate",
                                                   "peak_before_kw", "peak_after_kw", "peak_reduction_pct",
                                                   "window_energy_reduction_kwh", "energy_shifted_kwh",
                                                   "energy_avoided_kwh", "customer_savings_total")}
        summary["campaign"]["measured_reduction_unadjusted_kwh"] = res["measurement"]["participants_window_reduction_measured_kwh"]
        summary["campaign"]["measured_reduction_adjusted_kwh"] = res["measurement"]["participants_window_reduction_measured_adjusted_kwh"]
        summary["campaign"]["true_reduction_participants_kwh"] = res["measurement"]["participants_window_reduction_true_kwh"]
    summary["runtime_s"] = round(time.time() - t0, 1)
    save("summary.json", summary)
    print("\nSUMMARY\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
