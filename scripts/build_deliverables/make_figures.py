"""Build the figures used in the PDF deliverables and the presentation.

* Diagrams: docs/diagrams/*.html rendered to PNG with headless Edge/Chrome.
* Charts: Matplotlib, computed from data/generated/pipeline_outputs (run
  scripts/run_pipeline.py first) and from the deterministic dataset (seed 42).

Output: docs/diagrams/figures/*.png
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "diagrams" / "figures"
PIPE = ROOT / "data" / "generated" / "pipeline_outputs"
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

BLUE, GREEN, MAGENTA, YELLOW, ORANGE, AQUA, NAVY = "#257de0", "#008a17", "#ee7fac", "#f2a600", "#f47230", "#00b894", "#0f2747"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
PEAK_FILL = "#f18a59"

plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 10, "axes.edgecolor": "#9ca3af", "axes.labelcolor": "#374151",
    "xtick.color": "#6b7280", "ytick.color": "#6b7280", "axes.grid": True, "grid.color": "#e5e7eb",
    "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "semibold", "axes.titlesize": 12,
    "axes.titlecolor": NAVY, "legend.frameon": False, "figure.dpi": 150,
})

DIAGRAMS = {"architecture": (1400, 820), "workflow": (1400, 640), "data_model": (1400, 760), "pipeline": (1400, 560)}


def render_diagrams() -> None:
    from capture_screenshots import find_browser

    browser = find_browser()
    for name, (w, h) in DIAGRAMS.items():
        src = (ROOT / "docs" / "diagrams" / f"{name}.html").resolve()
        dst = (OUT / f"diagram_{name}.png").resolve()
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={w},{h}",
                        "--force-device-scale-factor=2", f"--screenshot={dst}", src.as_uri()],
                       check=False, capture_output=True, timeout=120)
        print(("ok   " if dst.is_file() else "FAIL ") + dst.name)


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("ok   " + name)


def shade_peak(ax, start=17, end=21):
    ax.axvspan(start - 0.5, end - 0.5, color=PEAK_FILL, alpha=0.15, lw=0, label="DR / peak window")


def charts() -> None:
    from app.services.data_generator import generate_dataset

    seg = json.loads((PIPE / "04_segmentation.json").read_text())
    imp = json.loads((PIPE / "08_campaign_impact.json").read_text())
    tar = json.loads((PIPE / "07_tariffs.json").read_text())
    recs = json.loads((PIPE / "05_recommendations.json").read_text())

    # 1. System profile by category (weekday) -----------------------------------
    ds = generate_dataset(seed=42)
    w = ds.measurements.pivot(index="timestamp", columns="customer_id", values="energy_kwh")
    cat = ds.customers.set_index("id")["category"]
    wd = w[w.index.dayofweek < 5]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    bottom = np.zeros(24)
    for c, col in (("industrial", AQUA), ("commercial", ORANGE), ("residential", BLUE)):
        prof = wd[cat[cat == c].index].sum(axis=1).groupby(wd.index.hour).mean().to_numpy()
        ax.bar(range(24), prof, bottom=bottom, color=col, label=c.capitalize(), width=0.85, edgecolor="white", linewidth=1)
        bottom += prof
    shade_peak(ax)
    ax.set(xlabel="Hour of day", ylabel="Average load (kW)", title="Average weekday system load by category (synthetic data)")
    ax.set_xticks(range(0, 24, 2))
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.2), fontsize=9)
    save(fig, "fig_system_profile.png")

    # 2. Silhouette by k --------------------------------------------------------
    ev = seg["evaluation"]
    fig, ax = plt.subplots(figsize=(5.5, 3.2))
    ax.plot([e["k"] for e in ev], [e["silhouette"] for e in ev], "-o", color=BLUE, lw=2, ms=6)
    ax.axvline(seg["k"], color=NAVY, ls="--", lw=1)
    ax.annotate(f"selected k = {seg['k']}", (seg["k"], seg["silhouette"]), xytext=(10, 18), textcoords="offset points", color=NAVY)
    ax.set(xlabel="Number of clusters k", ylabel="Silhouette score", title="K-Means model selection")
    save(fig, "fig_silhouette.png")

    # 3. Segments: size and flexibility ----------------------------------------
    prof = seg["profiles"]
    labels = [p["label"] for p in prof]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
    y = np.arange(len(prof))
    axes[0].barh(y, [p["size"] for p in prof], color=SERIES[: len(prof)], height=0.6)
    axes[0].set(title="Customers per segment", xlabel="customers")
    axes[1].barh(y, [100 * p["avg_flex_share"] for p in prof], color=SERIES[: len(prof)], height=0.6)
    axes[1].set(title="Estimated flexibility (% of peak-hour load)", xlabel="%")
    axes[0].set_yticks(y, labels)
    axes[0].invert_yaxis()
    for ax, vals, fmt in ((axes[0], [p["size"] for p in prof], "{:.0f}"), (axes[1], [100 * p["avg_flex_share"] for p in prof], "{:.0f} %")):
        for i, v in enumerate(vals):
            ax.text(v, i, " " + fmt.format(v), va="center", fontsize=9, color="#374151")
    save(fig, "fig_segments.png")

    # 4. Campaign: portfolio baseline vs after ----------------------------------
    p = imp["portfolio_profiles"][1]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    shade_peak(ax)
    ax.plot(range(24), p["baseline"], color=BLUE, lw=2, label="Baseline (no DR)")
    ax.plot(range(24), p["after"], color=GREEN, lw=2, label="After DR (simulated)")
    ax.set(xlabel="Hour of day", ylabel="Portfolio load (kW)", title=f"Simulated PTR event on {p['date']}")
    ax.set_xticks(range(0, 24, 2))
    ax.legend(loc="upper left", fontsize=9)
    save(fig, "fig_campaign_profile.png")

    # 5. Energy accounting by segment ------------------------------------------
    segs = imp["segments"]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    y = np.arange(len(segs))
    sh = [s["energy_shifted_kwh"] for s in segs]
    av = [s["energy_avoided_kwh"] for s in segs]
    ax.barh(y, sh, color=BLUE, height=0.6, label="Shifted (consumed later)", edgecolor="white", linewidth=2)
    ax.barh(y, av, left=sh, color=GREEN, height=0.6, label="Avoided (not consumed)", edgecolor="white", linewidth=2)
    ax.set_yticks(y, [s["segment"] for s in segs])
    ax.invert_yaxis()
    ax.set(xlabel="kWh over the 3 event days", title="Energy reduced in the event window: shifted vs avoided")
    ax.legend(loc="lower right", fontsize=9)
    save(fig, "fig_energy_accounting.png")

    # 6. Tariff bills (portfolio) -----------------------------------------------
    res = tar["results"]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    x = np.arange(len(res))
    ax.bar(x - 0.2, [r["bill_before"] / 1000 for r in res], 0.38, color=BLUE, label="Without response")
    ax.bar(x + 0.2, [r["bill_after"] / 1000 for r in res], 0.38, color=GREEN, label="With simulated response")
    ax.set_xticks(x, [r["name"].replace(" (", "\n(") for r in res], fontsize=9)
    ax.set(ylabel="Portfolio bill (k€, illustrative)", title="Monthly portfolio bill by tariff (responsiveness 50 %)")
    ax.set_ylim(70, max(r["bill_before"] for r in res) / 1000 * 1.04)
    for i, r in enumerate(res):
        ax.text(i + 0.2, r["bill_after"] / 1000, f"−{r['system_peak_reduction_pct']:.1f}% peak", ha="center", va="bottom", fontsize=8, color="#374151")
    ax.legend(loc="upper right", fontsize=9)
    save(fig, "fig_tariff_bills.png")

    # 7. M&V baseline ------------------------------------------------------------
    m = imp["measurement"]["participant_profiles"][1]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    shade_peak(ax)
    ax.plot(range(24), m["counterfactual"], color=BLUE, lw=2, label="True counterfactual (simulation only)")
    ax.plot(range(24), m["estimated_baseline"], color=MAGENTA, lw=2, ls="--", label="Comparable-days baseline")
    ax.plot(range(24), m["adjusted_baseline"], color=YELLOW, lw=2, ls=":", label="… with same-day adjustment")
    ax.plot(range(24), m["after"], color=GREEN, lw=2, label="Metered after DR")
    ax.set(xlabel="Hour of day", ylabel="Participants' load (kW)", title=f"Measurement & verification – {m['date']}")
    ax.set_xticks(range(0, 24, 2))
    ax.legend(loc="upper left", fontsize=8)
    save(fig, "fig_mv_baseline.png")

    # 8. Recommendations by rule --------------------------------------------------
    counts: dict[str, int] = {}
    for r in recs.values():
        for x_ in r["recommendations"]:
            counts[x_["title"]] = counts.get(x_["title"], 0) + 1
    items = sorted(counts.items(), key=lambda kv: kv[1])
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.barh([k for k, _ in items], [v for _, v in items], color=BLUE, height=0.6)
    for i, (_, v) in enumerate(items):
        ax.text(v, i, f" {v}", va="center", fontsize=9)
    ax.set(xlabel="customers receiving the recommendation", title="No-wire recommendations generated (100 customers)")
    save(fig, "fig_recommendations.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    render_diagrams()
    charts()
