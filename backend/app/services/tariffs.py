"""Tariff (business-model) simulation.

All prices are ILLUSTRATIVE, configurable parameters (EUR/kWh). They are not
official tariffs of any country or utility.

Price-response model (transparent and deliberately simple):
* Only load above the customer's always-on base load can respond.
* For each day, hours whose *signal price* is above the day's minimum price
  are "expensive". The responding energy in hour h is
      above_base_h x flexible_fraction x responsiveness x min(1, (p_h - p_min) / p_min)
  i.e. the stronger the relative price spread, the stronger the response,
  saturating when the expensive price is double the cheapest one.
* A share `reduction_share` of the responding energy is genuinely avoided
  (e.g. AC set-point); the rest is SHIFTED to the cheapest hours of the same
  day (spread evenly). Shifted energy is never counted as energy savings.
* For PTR the signal price during event hours is price + rebate (the
  opportunity cost of consuming); bills use the actual price minus rebates.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date

import numpy as np
import pandas as pd

from app.core.domain import DEFAULT_TARIFF_PARAMS, OFF_PEAK_HOURS, PEAK_HOURS
from app.services.baseline import comparable_days_baseline

TARIFF_KEYS = ["flat", "tou", "cpp", "ptr", "rtp"]

TARIFF_INFO = {
    "flat": {
        "name": "Flat tariff",
        "mechanism": "One price for every hour of the year.",
        "advantages": ["Simple and predictable for consumers", "No smart meter needed for billing"],
        "disadvantages": [
            "Gives no signal to change the timing of consumption (IEA 2016, p.167)",
            "Hides the cost of supplying the peak; responsive customers are not rewarded",
        ],
    },
    "tou": {
        "name": "Time-of-Use (ToU)",
        "mechanism": "Predefined peak / shoulder / off-peak prices by hour of day.",
        "advantages": ["Easy to understand and to plan for", "Encourages routine load shifting (e.g. appliances at night)"],
        "disadvantages": [
            "Fixed periods poorly reflect wholesale price variations driven by wind and solar (IEA 2016, p.167)",
            "Does not target the few critical hours of the year",
        ],
    },
    "cpp": {
        "name": "Critical Peak Pricing (CPP)",
        "mechanism": "Discounted normal price, but a very high price during a limited number of declared critical events, notified in advance.",
        "advantages": [
            "Strong, targeted signal on the few hours that drive capacity needs",
            "Simplified dynamic pricing that consumers can anticipate (IEA 2016, p.168)",
        ],
        "disadvantages": [
            "Bill risk for customers who cannot respond",
            "Requires event notification and smart metering; events are limited in number and duration",
        ],
    },
    "ptr": {
        "name": "Peak-Time Rebate (PTR)",
        "mechanism": "Normal price, plus a rebate per kWh reduced below a baseline during declared events.",
        "advantages": ["No bill risk: customers can only gain", "Attractive for engagement campaigns"],
        "disadvantages": [
            "Depends on a baseline: risk of over/under-estimation and gaming (IEA 2016, pp.165, 169)",
            "Rebates are paid for 'not consuming', which must be financed by the utility",
        ],
    },
    "rtp": {
        "name": "Real-Time Pricing (RTP)",
        "mechanism": "Hourly price that passes through the (here synthetic) wholesale price plus fixed network/retail components.",
        "advantages": [
            "Purest price signal, reflects the actual cost of supply each hour (IEA 2016, p.168)",
            "Rewards flexible customers continuously",
        ],
        "disadvantages": [
            "Often considered too complex for small consumers (IEA 2016, p.168)",
            "Wholesale energy is typically < 50 % of the bill, which dilutes the signal (IEA 2016, p.170)",
        ],
    },
}


def merge_params(overrides: dict | None) -> dict:
    params = deepcopy(DEFAULT_TARIFF_PARAMS)
    for key, vals in (overrides or {}).items():
        if key in params and isinstance(vals, dict):
            for k, v in vals.items():
                if k in params[key] and v is not None:
                    params[key][k] = float(v)
    return params


def wholesale_price(system_load: pd.Series, params: dict) -> pd.Series:
    """Synthetic wholesale price: convex function of normalised system load
    (a stylised merit order). Used only for RTP and utility cost estimates."""
    rtp = params["rtp"]
    x = system_load / system_load.max()
    return (rtp["wholesale_floor"] + rtp["wholesale_scale"] * x ** rtp["exponent"]).rename("wholesale")


def price_series(tariff: str, index: pd.DatetimeIndex, params: dict, event_days: list[date] | None = None,
                 window: list[int] | None = None, system_load: pd.Series | None = None) -> pd.Series:
    window = window or PEAK_HOURS
    events = {pd.Timestamp(d).date() for d in (event_days or [])}
    hours = index.hour
    is_event_hour = np.array([ts.date() in events for ts in index]) & np.isin(hours, window)
    if tariff == "flat":
        p = np.full(len(index), params["flat"]["price"])
    elif tariff == "tou":
        t = params["tou"]
        p = np.where(np.isin(hours, PEAK_HOURS), t["peak"],
                     np.where(np.isin(hours, OFF_PEAK_HOURS), t["off_peak"], t["shoulder"]))
    elif tariff == "cpp":
        p = np.where(is_event_hour, params["cpp"]["critical"], params["cpp"]["base"])
    elif tariff == "ptr":
        p = np.full(len(index), params["ptr"]["price"])
    elif tariff == "rtp":
        if system_load is None:
            raise ValueError("RTP requires the system load")
        p = wholesale_price(system_load.reindex(index), params).to_numpy() + params["rtp"]["adder"]
    else:
        raise ValueError(f"Unknown tariff '{tariff}'")
    return pd.Series(p.astype(float), index=index, name=tariff)


def signal_series(tariff: str, prices: pd.Series, params: dict, event_days, window) -> pd.Series:
    if tariff != "ptr":
        return prices
    events = {pd.Timestamp(d).date() for d in (event_days or [])}
    mask = np.array([ts.date() in events for ts in prices.index]) & np.isin(prices.index.hour, window or PEAK_HOURS)
    return prices + mask * params["ptr"]["rebate"]


def simulate_response(load: pd.Series, signal: pd.Series, flexible_fraction: float, responsiveness: float,
                      reduction_share: float) -> tuple[pd.Series, dict]:
    """Apply the price-response model to one customer's hourly load."""
    base = float(load.quantile(0.05))
    values = load.to_numpy().reshape(-1, 24).copy()
    sig = signal.to_numpy().reshape(-1, 24)
    shifted_total, reduced_total = 0.0, 0.0
    for d in range(values.shape[0]):
        p = sig[d]
        p_min = p.min()
        if p_min <= 0 or np.allclose(p, p_min):
            continue
        intensity = np.clip((p - p_min) / p_min, 0, 1)
        above = np.clip(values[d] - base, 0, None)
        respond = above * flexible_fraction * responsiveness * intensity
        if respond.sum() <= 0:
            continue
        reduced = respond * reduction_share
        shifted = respond - reduced
        values[d] -= respond
        cheap = np.where(p <= p_min * 1.02)[0]
        values[d, cheap] += shifted.sum() / len(cheap)
        shifted_total += float(shifted.sum())
        reduced_total += float(reduced.sum())
    out = pd.Series(values.ravel(), index=load.index, name=load.name)
    return out, {"shifted_kwh": shifted_total, "reduced_kwh": reduced_total}


def ptr_rebate(load_before: pd.Series, load_after: pd.Series, event_days, window, rebate: float) -> float:
    """Rebate = rebate_rate x sum over event hours of max(0, baseline - actual)."""
    total = 0.0
    for d in event_days or []:
        b = comparable_days_baseline(load_before, d, exclude_days=event_days)["baseline"]
        day = load_after[load_after.index.normalize() == pd.Timestamp(d)]
        actual = day.to_numpy()
        for h in window:
            total += max(0.0, b[h] - actual[h])
    return total * rebate


def load_metrics(load: pd.Series) -> dict:
    peak = float(load.max())
    avg = float(load.mean())
    return {
        "energy_kwh": round(float(load.sum()), 2),
        "peak_kw": round(peak, 3),
        "load_factor": round(avg / peak, 4) if peak else None,
        "peak_to_average": round(peak / avg, 3) if avg else None,
    }


def average_day(series: pd.Series) -> list[float]:
    return [round(float(v), 4) for v in series.groupby(series.index.hour).mean().to_numpy()]


def compare_tariffs(matrix: pd.DataFrame, customer_ids: list[str], flex_fractions: dict[str, float],
                    params: dict, event_days: list[date], window: list[int], responsiveness: float,
                    reduction_share: float, system_load: pd.Series) -> dict:
    """Bills, responses and benefits of every tariff for a set of customers."""
    wholesale = wholesale_price(system_load, params)
    sub = matrix[customer_ids]
    before = sub.sum(axis=1)
    results = []
    for tariff in TARIFF_KEYS:
        prices = price_series(tariff, matrix.index, params, event_days, window, system_load)
        signal = signal_series(tariff, prices, params, event_days, window)
        after_cols, shifted, reduced, rebate_before, rebate_after = {}, 0.0, 0.0, 0.0, 0.0
        for cid in customer_ids:
            new, stats = simulate_response(sub[cid], signal, flex_fractions.get(cid, 0.2), responsiveness,
                                           reduction_share)
            after_cols[cid] = new
            shifted += stats["shifted_kwh"]
            reduced += stats["reduced_kwh"]
            if tariff == "ptr":
                rebate_after += ptr_rebate(sub[cid], new, event_days, window, params["ptr"]["rebate"])
                # rebate that would be paid even WITHOUT any behaviour change
                # (baseline noise = "free-rider" effect, IEA 2016 p.169)
                rebate_before += ptr_rebate(sub[cid], sub[cid], event_days, window, params["ptr"]["rebate"])
        after = pd.DataFrame(after_cols).sum(axis=1)
        bill_before = float((before * prices).sum()) - rebate_before
        bill_after = float((after * prices).sum()) - rebate_after
        portfolio_after = system_load - before + after
        results.append({
            "tariff": tariff,
            **TARIFF_INFO[tariff],
            "avg_price": round(float(prices.mean()), 4),
            "price_curve_avg_day": average_day(prices),
            "price_curve_event_day": [round(float(v), 4) for v in
                                      prices[prices.index.normalize() == pd.Timestamp(event_days[0])].to_numpy()]
            if event_days else None,
            "bill_before": round(bill_before, 2),
            "bill_after": round(bill_after, 2),
            "consumer_savings": round(bill_before - bill_after, 2),
            "consumer_savings_pct": round(100 * (bill_before - bill_after) / bill_before, 2) if bill_before else 0,
            "ptr_rebate": round(rebate_after, 2) if tariff == "ptr" else None,
            "ptr_rebate_without_response": round(rebate_before, 2) if tariff == "ptr" else None,
            "energy_shifted_kwh": round(shifted, 2),
            "energy_reduced_kwh": round(reduced, 2),
            "load_avg_day_before": average_day(before),
            "load_avg_day_after": average_day(after),
            "customer_metrics_before": load_metrics(before),
            "customer_metrics_after": load_metrics(after),
            # Utility (supplier) view: change in wholesale procurement cost
            "utility_procurement_cost_before": round(float((before * wholesale).sum()), 2),
            "utility_procurement_cost_after": round(float((after * wholesale).sum()), 2),
            # System view: portfolio peak and load factor
            "system_peak_before_kw": round(float(system_load.max()), 2),
            "system_peak_after_kw": round(float(portfolio_after.max()), 2),
            "system_load_factor_before": round(float(system_load.mean() / system_load.max()), 4),
            "system_load_factor_after": round(float(portfolio_after.mean() / portfolio_after.max()), 4),
        })
    flat_before = results[0]["bill_before"]
    for r in results:
        r["bill_after_vs_flat"] = round(r["bill_after"] - flat_before, 2)
        r["utility_cost_change"] = round(r["utility_procurement_cost_after"] - r["utility_procurement_cost_before"], 2)
        r["system_peak_reduction_pct"] = round(
            100 * (r["system_peak_before_kw"] - r["system_peak_after_kw"]) / r["system_peak_before_kw"], 3)
    return {"results": results, "wholesale_avg_day": average_day(wholesale)}
