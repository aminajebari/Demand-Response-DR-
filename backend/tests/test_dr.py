"""Demand-Response tests: recommendations, baseline, shifted vs avoided energy, peak reduction."""
import numpy as np
import pandas as pd
import pytest

from app.services.baseline import (
    baseline_accuracy,
    comparable_days_baseline,
    control_group_factor,
)
from app.services.campaigns import _apply_recommendations
from app.services.recommendations import generate_recommendations
from tests.conftest import hourly_index

WINDOW = [17, 18, 19, 20, 21]
RECOVERY = [22, 23, 0, 1, 2, 3, 4, 5]


def _customer(ds, archetype):
    row = ds.customers[ds.customers["generator_profile"] == archetype].iloc[0]
    return row.to_dict()


# ------------------------------------------------------------ recommendations
def test_ev_owner_gets_offpeak_charging(small_dataset, small_matrix):
    c = _customer(small_dataset, "ev_owner")
    out = generate_recommendations(c, small_matrix[c["id"]], small_dataset.temperature)
    rules = {r["rule"]: r for r in out["recommendations"]}
    assert "ev_offpeak_charging" in rules
    ev = rules["ev_offpeak_charging"]
    assert ev["type"] == "load_shifting" and ev["confidence"] == "high"
    assert ev["energy_shifted_kwh_day"] > 0 and ev["energy_avoided_kwh_day"] == 0
    assert ev["to_window"] == "22:00-07:00"


def test_recommendation_fields_complete(small_dataset, small_matrix):
    required = {"customer_id", "problem", "action", "from_window", "energy_shifted_kwh_month",
                "energy_avoided_kwh_month", "savings_month", "co2_avoided_kg_month", "confidence",
                "assumptions", "explanation"}
    for cid in small_matrix.columns[:15]:
        c = small_dataset.customers.set_index("id").loc[cid].to_dict() | {"id": cid}
        for r in generate_recommendations(c, small_matrix[cid], small_dataset.temperature)["recommendations"]:
            assert required <= set(r)
            assert r["co2_avoided_kg_month"] is None  # no documented factor configured


def test_shifting_saves_nothing_under_flat_tariff(small_dataset, small_matrix):
    c = _customer(small_dataset, "ev_owner")
    flat = generate_recommendations(c, small_matrix[c["id"]], tariff="flat")
    tou = generate_recommendations(c, small_matrix[c["id"]], tariff="tou")
    ev_flat = next(r for r in flat["recommendations"] if r["rule"] == "ev_offpeak_charging")
    ev_tou = next(r for r in tou["recommendations"] if r["rule"] == "ev_offpeak_charging")
    assert ev_flat["savings_month"] == 0
    assert ev_tou["savings_month"] > 0


def test_reduction_savings_use_price(small_dataset, small_matrix):
    c = _customer(small_dataset, "ac_heavy")
    out = generate_recommendations(c, small_matrix[c["id"]], small_dataset.temperature, tariff="flat")
    ac = next(r for r in out["recommendations"] if r["rule"] == "ac_peak_moderation")
    assert ac["energy_avoided_kwh_month"] > 0
    assert ac["savings_month"] == pytest.approx(ac["energy_avoided_kwh_month"] * 0.20, rel=0.02)


def test_co2_only_on_avoided_energy(small_dataset, small_matrix):
    c = _customer(small_dataset, "ac_heavy")
    out = generate_recommendations(c, small_matrix[c["id"]], small_dataset.temperature, emission_factor=0.5)
    for r in out["recommendations"]:
        assert r["co2_avoided_kg_month"] == pytest.approx(r["energy_avoided_kwh_month"] * 0.5, abs=0.02)


def test_summary_separates_shift_and_avoid(small_dataset, small_matrix):
    c = _customer(small_dataset, "ev_owner")
    out = generate_recommendations(c, small_matrix[c["id"]])
    s = out["summary"]
    assert s["energy_shifted_kwh_month"] == pytest.approx(
        sum(r["energy_shifted_kwh_month"] for r in out["recommendations"]), abs=0.05)
    assert s["energy_avoided_kwh_month"] == pytest.approx(
        sum(r["energy_avoided_kwh_month"] for r in out["recommendations"]), abs=0.05)
    assert "NOT counted" in s["note"]


# ------------------------------------------------------------------ baseline
def _constant_days(values_by_day: list[float], start="2026-07-01") -> pd.Series:
    idx = hourly_index(len(values_by_day), start)
    return pd.Series(np.repeat(values_by_day, 24), index=idx)


def test_comparable_days_average_baseline():
    # 2026-07-01 is Wednesday. Weekdays get value = day number, weekends 100.
    days = pd.date_range("2026-07-01", periods=21, freq="D")
    vals = [100.0 if d.dayofweek >= 5 else float(i) for i, d in enumerate(days)]
    s = _constant_days(vals)
    event = days[20]  # Tuesday 2026-07-21
    out = comparable_days_baseline(s, event, n_days=5)
    prior_weekdays = [i for i, d in enumerate(days[:20]) if d.dayofweek < 5][-5:]
    assert np.allclose(out["baseline"], np.mean(prior_weekdays))
    assert len(out["days_used"]) == 5 and all(pd.Timestamp(d).dayofweek < 5 for d in out["days_used"])


def test_high_x_of_y_baseline_and_exclusion():
    days = pd.date_range("2026-07-01", periods=15, freq="D")
    vals = [float(i) if d.dayofweek < 5 else 0.0 for i, d in enumerate(days)]
    s = _constant_days(vals)
    event = days[14]
    excl = [days[13].date()]
    out = comparable_days_baseline(s, event, n_days=6, method="high_x_of_y", high_x=2, exclude_days=excl)
    assert days[13].date().isoformat() not in out["days_used"]
    assert len(out["days_used"]) == 2
    assert np.allclose(out["baseline"], np.mean([vals[12], vals[9]]))


def test_same_day_adjustment_is_capped():
    s = _constant_days([1.0] * 10 + [3.0])  # event day 3x higher
    out = comparable_days_baseline(s, s.index[-1].normalize(), adjustment_hours=[9, 10, 11])
    assert out["adjustment_factor"] == pytest.approx(1.2)
    assert np.allclose(out["baseline"], 1.2)


def test_baseline_rejects_unknown_day():
    s = _constant_days([1.0] * 5)
    with pytest.raises(KeyError):
        comparable_days_baseline(s, "2030-01-01")


def test_control_group_factor():
    idx = hourly_index(12)
    m = pd.DataFrame({"A": 1.0, "B": 1.0}, index=idx)
    m.loc[idx[-24:], "A"] = 1.5  # event day: control group +50 %
    f = control_group_factor(m, ["A"], idx[-1].normalize(), WINDOW)
    assert f == pytest.approx(1.5)


def test_baseline_accuracy_metric():
    acc = baseline_accuracy(np.full(24, 2.0), np.full(24, 1.0), WINDOW)
    assert acc["bias_kwh"] == 5.0 and acc["bias_pct"] == 100.0 and acc["mae_kwh"] == 1.0


# ------------------------------------------- shifted / avoided / peak (campaign)
def _day():
    d = np.full(24, 1.0)
    d[WINDOW] = 4.0
    return d


def test_shifted_energy_is_conserved():
    rec = {"type": "load_shifting", "rule": "ev_offpeak_charging", "from_window": "17:00-22:00",
           "energy_shifted_kwh_day": 5.0, "energy_avoided_kwh_day": 0.0, "peak_reduction_kw": 1.0}
    new, shifted, avoided = _apply_recommendations(_day(), [rec], 1.0, WINDOW, RECOVERY)
    assert shifted == pytest.approx(5.0) and avoided == 0
    assert new.sum() == pytest.approx(_day().sum())          # shifting is not a saving
    assert _day()[WINDOW].sum() - new[WINDOW].sum() == pytest.approx(5.0)


def test_avoided_energy_reduces_total():
    rec = {"type": "energy_reduction", "rule": "ac_peak_moderation", "from_window": "17:00-22:00",
           "energy_shifted_kwh_day": 0.0, "energy_avoided_kwh_day": 2.0, "peak_reduction_kw": 0.4}
    new, shifted, avoided = _apply_recommendations(_day(), [rec], 1.0, WINDOW, RECOVERY)
    assert avoided == pytest.approx(2.0) and shifted == 0
    assert _day().sum() - new.sum() == pytest.approx(2.0)


def test_peak_reduction_calculation():
    rec = {"type": "load_shifting", "rule": "ev_offpeak_charging", "from_window": "17:00-22:00",
           "energy_shifted_kwh_day": 5.0, "energy_avoided_kwh_day": 0.0, "peak_reduction_kw": 1.0}
    before = _day()
    after, _, _ = _apply_recommendations(before, [rec], 1.0, WINDOW, RECOVERY)
    reduction_pct = 100 * (before.max() - after.max()) / before.max()
    assert after.max() == pytest.approx(3.0)
    assert reduction_pct == pytest.approx(25.0)


def test_response_never_exceeds_available_load():
    rec = {"type": "load_shifting", "rule": "ev_offpeak_charging", "from_window": "17:00-22:00",
           "energy_shifted_kwh_day": 500.0, "energy_avoided_kwh_day": 0.0, "peak_reduction_kw": 1.0}
    new, shifted, _ = _apply_recommendations(_day(), [rec], 1.0, WINDOW, RECOVERY)
    assert (new >= 0).all()
    assert shifted <= (4.0 - 1.0) * len(WINDOW) * 0.8 + 1e-9


def test_staggering_is_energy_neutral(small_dataset, small_matrix):
    """Peak staggering lowers kW only: it must not inflate shifted or avoided energy."""
    found = 0
    for cid in small_matrix.columns:
        c = small_dataset.customers.set_index("id").loc[cid].to_dict() | {"id": cid}
        for r in generate_recommendations(c, small_matrix[cid])["recommendations"]:
            if r["rule"] == "avoid_simultaneous_use":
                found += 1
                assert r["energy_shifted_kwh_month"] == 0 and r["energy_avoided_kwh_month"] == 0
                assert r["peak_reduction_kw"] > 0 and r["savings_month"] == 0
    assert found > 0
