"""No-wire Demand Response recommendation engine.

"No-wire" = recommendations rely only on (1) existing hourly smart-meter
history and (2) appliance information declared by the customer (e.g. in an
enrolment questionnaire). No smart plug, sensor or automatic controller is
required: every action is a behavioural change, possibly using a feature the
appliance already has (delay-start button, charger timer, thermostat).

Each rule detects a *problem* in the customer's load profile and proposes an
action, quantified per day and per month:
* `energy_shifted_kwh`  – energy consumed at another time (NOT a saving);
* `energy_avoided_kwh`  – energy genuinely not consumed;
* `peak_reduction_kw`   – average reduction of the customer's load during
                          the DR window.
Savings use the selected tariff's hourly prices:
    shift  : shifted_kwh x (mean price in window - mean price in target hours)
    reduce : avoided_kwh x mean price in the hours where it is avoided
Under a flat tariff shifting therefore saves nothing — by design.
All numeric assumptions live in `app.core.domain.RECO_ASSUMPTIONS`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.core.domain import OFF_PEAK_HOURS, PEAK_HOURS, RECO_ASSUMPTIONS as A
from app.services.tariffs import merge_params, price_series

PRECOOL_HOURS = [14, 15, 16]


def _fmt_window(hours: list[int]) -> str:
    hs = sorted(hours)
    if hs == sorted(OFF_PEAK_HOURS):
        return "22:00-07:00"
    return f"{hs[0]:02d}:00-{(hs[-1] + 1) % 24:02d}:00"


def hourly_price_profile(tariff: str, params: dict | None = None) -> np.ndarray:
    """24 prices of a static tariff (flat or ToU) for savings estimates."""
    if tariff not in {"flat", "tou"}:
        raise ValueError("Recommendation savings are computed for 'flat' or 'tou' tariffs")
    idx = pd.date_range("2026-01-05", periods=24, freq="h")
    return price_series(tariff, idx, merge_params(params)).to_numpy()


class _Profile:
    """Pre-computed views of one customer's history."""

    def __init__(self, series: pd.Series, window: list[int], temperature: pd.Series | None):
        n = len(series) // 24
        self.values = series.to_numpy()[: n * 24].reshape(n, 24)
        self.index = series.index[: n * 24]
        self.n_days = n
        self.window = window
        self.weekday = (self.index[::24].dayofweek < 5)
        self.routine = np.quantile(self.values, 0.2, axis=0)
        self.disc = np.clip(self.values - self.routine, 0, None)
        self.baseload = float(np.quantile(self.values, 0.05))
        self.temp = None
        if temperature is not None:
            t = temperature.reindex(self.index)
            if t.notna().all():
                self.temp = t.to_numpy().reshape(n, 24)

    def window_kwh_day(self) -> float:
        return float(self.values[:, self.window].sum(axis=1).mean())


def _rec(customer_id, rule, rtype, title, problem, action, from_hours, to_hours, shifted_day, avoided_day,
         peak_kw, confidence, evidence, assumptions, explanation, prices, n_days, emission_factor,
         avoided_hours=None):
    shifted_day, avoided_day = max(0.0, shifted_day), max(0.0, avoided_day)
    p_from = float(prices[from_hours].mean()) if from_hours else 0.0
    p_to = float(prices[to_hours].mean()) if to_hours else p_from
    p_avoid = float(prices[avoided_hours or from_hours].mean()) if (avoided_hours or from_hours) else 0.0
    savings_day = shifted_day * max(0.0, p_from - p_to) + avoided_day * p_avoid
    month_avoided = avoided_day * n_days
    return {
        "id": f"{customer_id}-{rule}",
        "customer_id": customer_id,
        "rule": rule,
        "type": rtype,
        "title": title,
        "problem": problem,
        "action": action,
        "from_window": _fmt_window(from_hours) if from_hours else "all hours",
        "to_window": _fmt_window(to_hours) if to_hours else None,
        "energy_shifted_kwh_day": round(shifted_day, 3),
        "energy_avoided_kwh_day": round(avoided_day, 3),
        "energy_shifted_kwh_month": round(shifted_day * n_days, 2),
        "energy_avoided_kwh_month": round(month_avoided, 2),
        "peak_reduction_kw": round(max(0.0, peak_kw), 3),
        "savings_month": round(savings_day * n_days, 2),
        "co2_avoided_kg_month": round(month_avoided * emission_factor, 2) if emission_factor else None,
        "confidence": confidence,
        "evidence": evidence,
        "assumptions": assumptions,
        "explanation": explanation,
    }


def generate_recommendations(customer: dict, series: pd.Series, temperature: pd.Series | None = None,
                             window: list[int] | None = None, tariff: str = "tou",
                             tariff_params: dict | None = None,
                             emission_factor: float | None = None) -> dict:
    window = sorted(window or PEAK_HOURS)
    cid = customer["id"]
    cat = customer.get("category", "residential")
    prof = _Profile(series, window, temperature)
    prices = hourly_price_profile(tariff, tariff_params)
    n = prof.n_days
    w_len = len(window)
    shift_to = [h for h in OFF_PEAK_HOURS if h not in window]
    common = dict(prices=prices, n_days=n, emission_factor=emission_factor)
    recs: list[dict] = []
    win_txt = _fmt_window(window)
    window_kwh = prof.window_kwh_day()
    budget_moderate = float(np.clip(prof.disc[:, window], 0, A["ev_high_power_threshold_kw"]).sum(axis=1).mean())

    # 1. EV charging in the peak window -------------------------------------------------
    if customer.get("has_ev"):
        hi = prof.disc[:, window] > A["ev_high_power_threshold_kw"]
        ev_kwh = float((prof.disc[:, window] * hi).sum(axis=1).mean())
        days_with = int(hi.any(axis=1).sum())
        if ev_kwh > 0.3:
            shift = ev_kwh * A["ev_shiftable_fraction"]
            recs.append(_rec(
                cid, "ev_offpeak_charging", "load_shifting", "Charge your electric vehicle after 23:00",
                f"High-power charging-like consumption (> {A['ev_high_power_threshold_kw']} kW above your usual level) "
                f"during {win_txt} on {days_with} of {n} days.",
                "Keep plugging in when you arrive, but set the car's or charger's built-in timer to start after 23:00.",
                window, shift_to, shift, 0.0, shift / w_len, "high",
                [f"{days_with}/{n} days with high-power use in {win_txt}", "EV declared in enrolment questionnaire"],
                [f"{int(A['ev_shiftable_fraction'] * 100)} % of the peak-window charging energy can be delayed",
                 "Uses the existing timer: no new equipment"],
                f"Your car usually charges in the evening, exactly when the network is most loaded. Delaying the start "
                f"to after 23:00 still leaves the car charged in the morning and moves about {shift:.1f} kWh per day "
                f"to cheaper night hours.", **common))

    # 2. Washing machine and 3. dishwasher (share the moderate discretionary budget) -----
    if cat == "residential":
        remaining = budget_moderate
        if customer.get("has_washing_machine"):
            expected = A["washing_cycle_kwh"] * A["washing_cycles_per_week"] / 7
            wm = min(remaining * 0.5, expected)
            if wm > 0.1:
                remaining -= wm
                recs.append(_rec(
                    cid, "washing_machine_shift", "load_shifting", "Run the washing machine outside peak hours",
                    f"Appliance-sized consumption bumps (0.5-2.5 kW) during {win_txt}.",
                    "Start laundry after 22:00 using the delay-start button, or on weekend mornings.",
                    window, shift_to, wm, 0.0, wm / w_len, "medium",
                    [f"{budget_moderate:.2f} kWh/day of appliance-sized load above your routine in {win_txt}"],
                    [f"{A['washing_cycle_kwh']} kWh per cycle, {A['washing_cycles_per_week']} cycles/week",
                     "Attribution to the washing machine is inferred, not measured"],
                    f"Washing at night or on a weekend morning uses the same energy but at a time when electricity "
                    f"is cheaper and the grid is less stressed (about {wm:.1f} kWh/day).", **common))
        if customer.get("has_dishwasher"):
            expected = A["dishwasher_cycle_kwh"] * A["dishwasher_cycles_per_week"] / 7
            dw = min(remaining * 0.6, expected)
            if dw > 0.1:
                remaining -= dw
                recs.append(_rec(
                    cid, "dishwasher_delay", "load_shifting", "Delay the dishwasher until night",
                    f"Evening appliance load during {win_txt}.",
                    "Load the dishwasher after dinner as usual but use delay-start so it runs after 22:00.",
                    window, shift_to, dw, 0.0, dw / w_len, "medium",
                    ["Dishwasher declared", "Evening appliance-sized bumps detected"],
                    [f"{A['dishwasher_cycle_kwh']} kWh per cycle, {A['dishwasher_cycles_per_week']} cycles/week"],
                    f"Dishes will be clean by morning; running the cycle at night shifts about {dw:.1f} kWh/day "
                    f"out of the evening peak.", **common))
        # generic chores (no declared appliance needed) when large evening variability remains
        if remaining > 0.6 and not customer.get("has_ev"):
            chores = remaining * 0.2
            recs.append(_rec(
                cid, "chores_shift", "load_shifting", "Move flexible chores out of the evening peak",
                f"Variable household load of {remaining:.1f} kWh/day above your routine during {win_txt}.",
                "Do ironing, vacuuming or batch cooking before 17:00 or after 22:00 when possible.",
                window, shift_to, chores, 0.0, chores / w_len, "low",
                ["Day-to-day variability of evening consumption"],
                ["20 % of the remaining variable evening load is assumed movable"],
                "Some evening tasks can easily be done at another time; each kWh moved helps the grid at its "
                "busiest moment.", **common))

    # 4. Air-conditioning (residential & commercial) -------------------------------------
    if customer.get("has_ac") and cat in {"residential", "commercial"}:
        y = prof.values[:, window].sum(axis=1)
        if prof.temp is not None:
            x = np.clip(prof.temp[:, window] - 26.0, 0, None).sum(axis=1)
            slope = float(np.cov(x, y, bias=True)[0, 1] / x.var()) if x.var() > 0 else 0.0
            ac_kwh = max(0.0, slope) * float(x.mean())
            evidence = [f"Peak-window consumption rises by {max(0.0, slope):.2f} kWh per degree-hour above 26 °C"]
        else:
            ac_kwh = float(prof.disc[:, window].sum(axis=1).mean()) * 0.3
            evidence = ["No temperature data: AC share estimated as 30 % of variable peak load"]
        ac_kwh = min(ac_kwh, window_kwh * 0.7)
        if ac_kwh > 0.2:
            red_f = A["ac_reduction_fraction"] if cat == "residential" else A["commercial_hvac_reduction"]
            reduce = ac_kwh * red_f
            precool = ac_kwh * A["ac_precool_fraction"]
            recs.append(_rec(
                cid, "ac_peak_moderation", "energy_reduction", "Moderate air-conditioning during peak hours",
                f"Air-conditioning-driven consumption estimated at {ac_kwh:.1f} kWh/day during {win_txt}.",
                "Pre-cool before 17:00, then raise the thermostat by 2 °C during the peak window; close blinds "
                "on sunny facades.",
                window, PRECOOL_HOURS, precool, reduce, (reduce + precool) / w_len, "medium",
                evidence,
                [f"+2 °C set-point avoids {int(red_f * 100)} % of peak AC energy",
                 f"pre-cooling moves {int(A['ac_precool_fraction'] * 100)} % of it to 14:00-17:00"],
                f"Cooling is the largest weather-sensitive part of your peak consumption. Pre-cooling and a slightly "
                f"higher set-point keep comfort acceptable while avoiding about {reduce:.1f} kWh/day and moving "
                f"{precool:.1f} kWh/day earlier.", **common))

    # 5. Electric water heater running in the evening ------------------------------------
    if customer.get("has_electric_water_heater") and cat == "residential":
        night = prof.values[:, [23, 0, 1]].mean() - prof.baseload
        if night < 0.4:  # not already on an off-peak timer
            wh = min(A["water_heater_kwh_per_day"] * 0.6, budget_moderate * 0.5)
            if wh > 0.1:
                recs.append(_rec(
                    cid, "water_heater_offpeak", "load_shifting", "Heat water at night",
                    f"Electric water heating appears to run during {win_txt} (no night-time heating signature).",
                    "Use the heater's timer (or switch it on before going to bed) so that it heats between 23:00 and 06:00.",
                    window, shift_to, wh, 0.0, wh / w_len, "medium",
                    ["Water heater declared", "No consumption signature at night"],
                    [f"{A['water_heater_kwh_per_day']} kWh/day for water heating, 60 % of it in the evening"],
                    "A full tank heated at night keeps water hot for the next day, so you can avoid heating it "
                    "during the evening peak.", **common))

    # 6. Commercial after-hours consumption ----------------------------------------------
    if cat == "commercial":
        after = [h for h in window if h >= 18]
        wd = prof.values[prof.weekday]
        daytime = wd[:, 9:17].mean() if len(wd) else 0.0
        if after and len(wd) and daytime > 0:
            after_load = float(wd[:, after].mean())
            if after_load < 0.5 * daytime and after_load > 1.5 * prof.baseload:
                waste = (after_load - prof.baseload) * len(after) * A["commercial_after_hours_reduction"]
                recs.append(_rec(
                    cid, "after_hours_shutdown", "energy_reduction", "Switch off lighting and equipment after closing",
                    f"After closing, consumption stays {after_load / max(prof.baseload, 1e-3):.1f}x above the night base load.",
                    "Add 'lights, HVAC and non-essential equipment off' to the closing checklist.",
                    after, None, 0.0, waste, waste / w_len, "medium",
                    [f"Weekday after-hours load {after_load:.1f} kW vs base load {prof.baseload:.1f} kW"],
                    [f"{int(A['commercial_after_hours_reduction'] * 100)} % of after-hours load above base is avoidable"],
                    "Equipment left running after closing consumes energy for nothing — and partly during the "
                    "evening peak.", **common))

        # back-of-house loads of businesses that are open during the peak window
        window_above_base = window_kwh - prof.baseload * w_len
        if not any(r["rule"] == "after_hours_shutdown" for r in recs) and window_above_base > 2.0:
            boh = window_above_base * A["commercial_hvac_reduction"]
            recs.append(_rec(
                cid, "back_of_house_shift", "load_shifting", "Schedule back-of-house loads before the peak",
                f"The business is active during {win_txt} ({window_above_base:.0f} kWh/day above base load).",
                "Pre-cool cold rooms, run dishwashing / ice machines / pre-heating before 17:00 or after closing.",
                window, [h for h in range(9, 17) if h not in window] or shift_to, boh, 0.0, boh / w_len, "low",
                [f"{window_above_base:.0f} kWh/day of activity-driven load in the window"],
                [f"{int(A['commercial_hvac_reduction'] * 100)} % of the window load above base is assumed movable"],
                "Some support equipment does not need to run during the busiest grid hours; scheduling it earlier "
                "keeps service unchanged.", **common))

    # 7. Industrial flexible processes ---------------------------------------------------
    if cat == "industrial" and customer.get("has_flexible_process"):
        wd = prof.values[prof.weekday]
        bump = 0.0
        if len(wd):
            bump = float((wd[:, window].mean() - wd[:, 9:16].mean()) * w_len)
        if bump > 0.5:
            shift, conf, ev = bump * 0.9, "high", [f"Weekday load during {win_txt} exceeds the daytime level by {bump:.0f} kWh/day"]
        else:
            shift = max(0.0, (window_kwh - prof.baseload * w_len) * A["industrial_process_shift_fraction"])
            conf, ev = "low", ["Flexible process declared; no distinct evening bump detected"]
        if shift > 0.5:
            recs.append(_rec(
                cid, "industrial_process_shift", "load_shifting", "Reschedule flexible batch processes",
                f"Flexible process load runs during {win_txt}.",
                "Plan batch operations (pumping, grinding, charging, pre-heating) for the night shift or the weekend.",
                window, shift_to, shift, 0.0, shift / w_len, conf, ev,
                ["90 % of the detected evening process bump can be rescheduled" if conf == "high"
                 else f"{int(A['industrial_process_shift_fraction'] * 100)} % of peak load above base is reschedulable"],
                "Running the same process at night produces the same output at a lower energy price and relieves "
                "the grid when demand is highest.", **common))

    # 8. Peak simultaneity (staggering) ---------------------------------------------------
    peak_hourly = float(prof.values[:, window].max())
    contracted = float(customer.get("contracted_power_kw") or peak_hourly * 1.25)
    if peak_hourly >= 0.8 * contracted or (cat == "residential" and peak_hourly > 5.0):
        p95 = float(np.quantile(prof.values[:, window], 0.95))
        reduction_kw = (p95 - float(prof.routine[window].mean())) * A["staggering_peak_reduction_fraction"]
        if reduction_kw > 0.1:
            recs.append(_rec(
                cid, "avoid_simultaneous_use", "peak_staggering", "Avoid running high-power appliances at the same time",
                f"Hourly peaks reach {peak_hourly:.1f} kW, i.e. {100 * peak_hourly / contracted:.0f} % of the contracted power.",
                "Stagger high-power uses (oven, kettle, AC, charging, motors): start one when the other has finished.",
                window, None, 0.0, 0.0, reduction_kw, "medium",
                [f"95th percentile of peak-window load: {p95:.1f} kW"],
                ["20 % of the load above routine can be staggered within the window",
                 "Energy-neutral: reported as peak kW only, neither shifted nor avoided energy"],
                "Spreading big appliances over time lowers your peak power without changing what you consume.",
                **common))

    # 9. Standby / always-on consumption (efficiency, residential) ------------------------
    if cat == "residential" and prof.baseload > A["residential_baseload_threshold_kw"]:
        excess = prof.baseload - 0.25
        avoided = excess * 24 * A["standby_reduction_fraction"]
        recs.append(_rec(
            cid, "standby_reduction", "energy_reduction", "Reduce always-on (standby) consumption",
            f"Your night-time base load is {prof.baseload:.2f} kW, above the {A['residential_baseload_threshold_kw']} kW "
            "reference for a household.",
            "Switch off TV boxes, consoles and second fridges when not needed; use the power strips you already have.",
            list(range(24)), None, 0.0, avoided, excess * A["standby_reduction_fraction"], "medium",
            [f"5th percentile of hourly consumption: {prof.baseload:.2f} kW"],
            [f"{int(A['standby_reduction_fraction'] * 100)} % of the base load above 0.25 kW is avoidable"],
            "Devices on standby consume day and night. This is an energy-efficiency gain (real savings all day), "
            "different from shifting.", **common))

    recs.sort(key=lambda r: r["peak_reduction_kw"], reverse=True)
    total_shift = sum(r["energy_shifted_kwh_month"] for r in recs)
    total_avoid = sum(r["energy_avoided_kwh_month"] for r in recs)
    co2 = [r["co2_avoided_kg_month"] for r in recs if r["co2_avoided_kg_month"] is not None]
    return {
        "customer_id": cid,
        "tariff_for_savings": tariff,
        "window": win_txt,
        "n_days": n,
        "recommendations": recs,
        "summary": {
            "count": len(recs),
            "energy_shifted_kwh_month": round(total_shift, 2),
            "energy_avoided_kwh_month": round(total_avoid, 2),
            "peak_reduction_kw": round(sum(r["peak_reduction_kw"] for r in recs), 3),
            "savings_month": round(sum(r["savings_month"] for r in recs), 2),
            "co2_avoided_kg_month": round(sum(co2), 2) if co2 else None,
            "co2_note": None if co2 else "CO2 not estimated: no documented emission factor configured "
                                         "(DR_EMISSION_FACTOR_KG_PER_KWH).",
            "window_kwh_day": round(window_kwh, 3),
            "note": "Shifted energy is consumed at another time and is NOT counted as an energy saving.",
        },
    }
