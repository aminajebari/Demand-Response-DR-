"""Synthetic smart-meter dataset generator.

IMPORTANT: this module produces *synthetic demonstration data*. It is not
real utility customer data and must not be presented as such.

Each customer is drawn from a hidden "generator archetype" that defines a
typical daily load shape. Randomised scale, time jitter, temperature-driven
air-conditioning, stochastic appliance cycles (washing machine, dishwasher,
EV charging, water heater) and multiplicative noise make every customer
unique. The archetype is stored only as ground truth for validating the
clustering (adjusted Rand index); it is never an input to the clustering,
the targeting or the recommendation engine.

Units: every value is the energy consumed during one hour, in kWh, which is
numerically equal to the average power in kW over that hour.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# (archetype, category, share of the portfolio)
ARCHETYPES: list[tuple[str, str, float]] = [
    ("evening_family", "residential", 0.20),
    ("ev_owner", "residential", 0.10),
    ("ac_heavy", "residential", 0.15),
    ("low_stable", "residential", 0.15),
    ("daytime_home", "residential", 0.06),
    ("night_water_heater", "residential", 0.06),
    ("office", "commercial", 0.08),
    ("retail", "commercial", 0.06),
    ("restaurant", "commercial", 0.04),
    ("two_shift_industry", "industrial", 0.06),
    ("continuous_industry", "industrial", 0.04),
]

# Residential activity templates (kW above base load) for hours 0..23
_EVENING_WD = np.array([.10, .05, .05, .05, .05, .10, .40, .70, .40, .20, .20, .25,
                        .30, .30, .25, .25, .40, .80, 1.3, 1.7, 1.8, 1.5, .90, .40])
_EVENING_WE = np.array([.15, .10, .05, .05, .05, .05, .10, .30, .60, .80, .80, .90,
                        1.0, .90, .70, .60, .70, .90, 1.2, 1.5, 1.6, 1.4, .90, .50])
_DAYTIME = np.array([.10, .05, .05, .05, .05, .05, .20, .50, .70, .80, .80, .90,
                     1.0, .90, .80, .80, .80, .90, 1.1, 1.2, 1.1, .90, .50, .30])


@dataclass
class GeneratedDataset:
    customers: pd.DataFrame       # one row per customer
    measurements: pd.DataFrame    # long format: customer_id, timestamp, energy_kwh
    temperature: pd.Series        # hourly synthetic outdoor temperature (°C)


def synthetic_temperature(index: pd.DatetimeIndex, rng: np.random.Generator) -> pd.Series:
    """Hourly synthetic summer temperature with a 4-day heat wave."""
    n_days = len(index) // 24
    day = np.arange(n_days)
    tmax = 31.0 + 2.0 * np.sin(day / 4.0) + rng.normal(0, 1.0, n_days)
    heat_start = max(0, int(n_days * 0.6))
    tmax[heat_start:heat_start + 4] += np.array([3.0, 5.0, 5.5, 3.5])[: max(0, min(4, n_days - heat_start))]
    tmin = tmax - 9.0 + rng.normal(0, 0.8, n_days)
    hour = np.arange(24)
    shape = 0.5 * (1 - np.cos((hour - 4) / 24 * 2 * np.pi))  # min ~04:00, max ~16:00
    shape = np.roll(shape, -0)
    temp = (tmin[:, None] + (tmax - tmin)[:, None] * shape[None, :]).ravel()
    return pd.Series(temp, index=index, name="temperature_c")


def _cooling(temp_c: np.ndarray, threshold: float = 26.0, span: float = 10.0) -> np.ndarray:
    return np.clip((temp_c - threshold) / span, 0.0, 1.0)


def _add_cycle(load: np.ndarray, day: int, start_hour: int, energies: list[float]) -> None:
    for i, e in enumerate(energies):
        idx = day * 24 + start_hour + i
        if 0 <= idx < load.size:
            load[idx] += e


def _residential(archetype: str, rng, n_days, weekend, temp) -> tuple[np.ndarray, dict]:
    base = rng.uniform(0.15, 0.35)
    scale = rng.uniform(0.75, 1.30)
    jitter = int(rng.integers(-1, 2))
    flags = {"has_washing_machine": True, "has_dishwasher": rng.random() < 0.6,
             "has_ac": False, "has_ev": False, "has_electric_water_heater": False}
    if archetype == "low_stable":
        base, scale = rng.uniform(0.10, 0.22), rng.uniform(0.20, 0.35)
        flags["has_dishwasher"] = False
        flags["has_washing_machine"] = rng.random() < 0.7
    wd, we = (_DAYTIME, _DAYTIME * 1.05) if archetype == "daytime_home" else (_EVENING_WD, _EVENING_WE)
    wd, we = np.roll(wd, jitter), np.roll(we, jitter)
    load = np.empty(n_days * 24)
    for d in range(n_days):
        tpl = we if weekend[d] else wd
        load[d * 24:(d + 1) * 24] = base + scale * tpl * rng.uniform(0.85, 1.15)

    # Air conditioning
    ac_prob = {"ac_heavy": 1.0, "daytime_home": 0.7, "evening_family": 0.35, "ev_owner": 0.4}.get(archetype, 0.0)
    if rng.random() < ac_prob:
        flags["has_ac"] = True
        cap = rng.uniform(1.6, 3.0) if archetype == "ac_heavy" else rng.uniform(0.8, 1.6)
        occ_wd = np.array([.6] * 7 + [.3] * 9 + [1.0] * 8) if archetype != "daytime_home" else np.array([.5] * 7 + [.8] * 17)
        occ = np.tile(occ_wd, n_days)
        occ[np.repeat(weekend, 24)] = np.maximum(occ[np.repeat(weekend, 24)], 0.8)
        load += cap * _cooling(temp) * occ

    # Washing machine / dishwasher cycles (stochastic, mostly evening)
    for d in range(n_days):
        if flags["has_washing_machine"] and rng.random() < 4 / 7:
            start = int(rng.integers(18, 21)) if (not weekend[d] and rng.random() < 0.8) else int(rng.integers(9, 12))
            if archetype == "daytime_home":
                start = int(rng.integers(10, 15))
            _add_cycle(load, d, start, [0.6, 0.4])
        if flags["has_dishwasher"] and rng.random() < 5 / 7:
            _add_cycle(load, d, int(rng.integers(20, 22)), [0.7, 0.4])

    # EV charging on arrival (the classic peak-coincident flexible load)
    if archetype == "ev_owner":
        flags["has_ev"] = True
        power = float(rng.choice([3.7, 7.4]))
        for d in range(n_days):
            if (not weekend[d] and rng.random() < 0.75) or (weekend[d] and rng.random() < 0.3):
                energy = rng.uniform(6, 14)
                start = int(rng.integers(17, 20)) if not weekend[d] else int(rng.integers(11, 16))
                hours = []
                while energy > 1e-6:
                    e = min(power, energy)
                    hours.append(e)
                    energy -= e
                _add_cycle(load, d, start, hours)

    # Electric water heater on an off-peak timer
    if archetype == "night_water_heater":
        flags["has_electric_water_heater"] = True
        for d in range(n_days):
            _add_cycle(load, d, 23, [rng.uniform(1.0, 1.6)])
            _add_cycle(load, d + 1, 0, [rng.uniform(0.8, 1.2)])
    elif rng.random() < 0.15:
        # some households heat water in the evening (no timer)
        flags["has_electric_water_heater"] = True
        for d in range(n_days):
            _add_cycle(load, d, int(rng.integers(18, 21)), [rng.uniform(1.0, 1.5), 0.6])
    return load, flags


def _commercial(archetype: str, rng, n_days, weekday_idx, temp) -> tuple[np.ndarray, dict]:
    flags = {"has_ac": True}
    base = rng.uniform(1.5, 4.0)
    load = np.full(n_days * 24, base)
    hours = np.tile(np.arange(24), n_days)
    dow = np.repeat(weekday_idx, 24)
    if archetype == "office":
        level, hvac = rng.uniform(8, 20), rng.uniform(5, 12)
        open_ = (dow < 5) & (hours >= 8) & (hours < 18)
        ramp = (dow < 5) & (hours == 7)
        after = (dow < 5) & (hours >= 18) & (hours < 21)
        load += level * open_ + 0.4 * level * ramp + rng.uniform(0.15, 0.45) * level * after
        load += hvac * _cooling(temp) * (open_ | ramp)
    elif archetype == "retail":
        level, hvac = rng.uniform(10, 22), rng.uniform(5, 10)
        open_ = (dow < 6) & (hours >= 9) & (hours < 20) | (dow == 6) & (hours >= 10) & (hours < 14)
        load += level * open_ + hvac * _cooling(temp) * open_
    else:  # restaurant
        level, hvac = rng.uniform(8, 18), rng.uniform(3, 7)
        lunch = (hours >= 11) & (hours < 15)
        dinner = (hours >= 18) & (hours < 23)
        open_ = (lunch | dinner) & (dow != 0)
        prep = ((hours == 10) | (hours == 17)) & (dow != 0)
        load += level * open_ + 0.5 * level * prep + hvac * _cooling(temp) * open_
        load += 0.25 * level * dinner * (dow != 0)  # busier evenings
    return load, flags


def _industrial(archetype: str, rng, n_days, weekday_idx, temp) -> tuple[np.ndarray, dict]:
    flags = {"has_ac": False, "has_flexible_process": bool(rng.random() < 0.6)}
    hours = np.tile(np.arange(24), n_days)
    dow = np.repeat(weekday_idx, 24)
    if archetype == "two_shift_industry":
        p = rng.uniform(25, 60)
        load = np.full(n_days * 24, 0.15 * p)
        on = ((dow < 5) & (hours >= 6) & (hours < 22)) | ((dow == 5) & (hours >= 6) & (hours < 14))
        load += 0.85 * p * on
        load -= 0.15 * p * on * ((hours == 12) | (hours == 14))  # breaks / shift change
        if flags["has_flexible_process"]:
            # flexible batch process (e.g. pumping, grinding) run in the evening shift
            load += rng.uniform(0.15, 0.3) * p * ((dow < 5) & (hours >= 17) & (hours < 21))
    else:  # continuous
        p = rng.uniform(20, 50)
        load = p * (0.9 + 0.1 * np.sin(hours / 24 * 2 * np.pi))
        load += 0.12 * p * _cooling(temp)  # process cooling
        if flags["has_flexible_process"]:
            load += rng.uniform(0.1, 0.2) * p * ((hours >= 17) & (hours < 21))
    return load, flags


def generate_dataset(n_customers: int = 100, n_days: int = 30, start_date: str = "2026-07-01",
                     seed: int = 42) -> GeneratedDataset:
    if n_customers < 1 or n_days < 1:
        raise ValueError("n_customers and n_days must be positive")
    rng = np.random.default_rng(seed)
    index = pd.date_range(start=start_date, periods=n_days * 24, freq="h")
    temp_series = synthetic_temperature(index, rng)
    temp = temp_series.to_numpy()
    day_index = pd.date_range(start=start_date, periods=n_days, freq="D")
    weekday_idx = day_index.dayofweek.to_numpy()          # Monday=0 ... Sunday=6
    weekend = weekday_idx >= 5

    # deterministic allocation of archetypes respecting the shares
    counts = [max(1, round(share * n_customers)) for _, _, share in ARCHETYPES]
    while sum(counts) > n_customers:
        counts[int(np.argmax(counts))] -= 1
    while sum(counts) < n_customers:
        counts[0] += 1
    plan = [a for a, c in zip(ARCHETYPES, counts) for _ in range(c)]
    order = rng.permutation(len(plan))

    customers, series = [], {}
    for i, j in enumerate(order, start=1):
        archetype, category, _ = plan[j]
        cid = f"C{i:03d}"
        if category == "residential":
            load, flags = _residential(archetype, rng, n_days, weekend, temp)
        elif category == "commercial":
            load, flags = _commercial(archetype, rng, n_days, weekday_idx, temp)
        else:
            load, flags = _industrial(archetype, rng, n_days, weekday_idx, temp)
        noise_sd = {"residential": 0.12, "commercial": 0.06, "industrial": 0.04}[category]
        load = load * rng.lognormal(0.0, noise_sd, load.size)
        load = np.round(np.clip(load, 0.01, None), 4)
        series[cid] = load
        peak = float(load.max())
        contracted = float(np.ceil(peak * 1.25 / (3 if category == "residential" else 6)) *
                           (3 if category == "residential" else 6))
        customers.append({
            "id": cid,
            "category": category,
            "contracted_power_kw": contracted,
            "has_ev": flags.get("has_ev", False),
            "has_ac": flags.get("has_ac", False),
            "has_washing_machine": flags.get("has_washing_machine", False),
            "has_dishwasher": flags.get("has_dishwasher", False),
            "has_electric_water_heater": flags.get("has_electric_water_heater", False),
            "has_flexible_process": flags.get("has_flexible_process", False),
            "has_in_home_display": bool(rng.random() < (0.45 if category == "residential" else 0.2)),
            "preferred_channel": str(rng.choice(["web_portal", "in_home_display", "chat"], p=[0.5, 0.25, 0.25])),
            "consent_dr_programs": bool(rng.random() < 0.92),
            "generator_profile": archetype,
        })
    cust_df = pd.DataFrame(customers)
    # in-home display channel only possible when the customer already has one
    no_ihd = (~cust_df["has_in_home_display"]) & (cust_df["preferred_channel"] == "in_home_display")
    cust_df.loc[no_ihd, "preferred_channel"] = "web_portal"

    wide = pd.DataFrame(series, index=index)
    wide.index.name = "timestamp"
    long = wide.reset_index().melt(id_vars="timestamp", var_name="customer_id", value_name="energy_kwh")
    long = long[["customer_id", "timestamp", "energy_kwh"]]
    return GeneratedDataset(customers=cust_df, measurements=long, temperature=temp_series)


def inject_quality_issues(long: pd.DataFrame, seed: int = 42, missing_rate: float = 0.002,
                          n_negative: int = 6, n_spikes: int = 4) -> pd.DataFrame:
    """Simulate realistic metering defects (gaps, negative values, spikes) so
    that the validation/cleaning pipeline is exercised on every run."""
    rng = np.random.default_rng(seed + 1)
    df = long.copy()
    n = len(df)
    miss = rng.choice(n, size=int(n * missing_rate), replace=False)
    df.loc[df.index[miss], "energy_kwh"] = np.nan
    neg = rng.choice(n, size=n_negative, replace=False)
    df.loc[df.index[neg], "energy_kwh"] = -df.loc[df.index[neg], "energy_kwh"].abs().fillna(1.0)
    spk = rng.choice(n, size=n_spikes, replace=False)
    df.loc[df.index[spk], "energy_kwh"] = df.loc[df.index[spk], "energy_kwh"].fillna(1.0) * 50
    return df
