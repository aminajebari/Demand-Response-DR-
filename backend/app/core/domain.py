"""Domain constants and *explicit modelling assumptions*.

Every numeric value below is an illustrative assumption chosen for the
synthetic demonstration. None of them is an official tariff or a measured
statistic. They are centralised here so that they are easy to audit, cite in
the documentation and change.
"""
from __future__ import annotations

# --------------------------------------------------------------------------
# Time windows (hours are integers 0-23, end hour exclusive)
# --------------------------------------------------------------------------
PEAK_HOURS = list(range(17, 22))          # 17:00-22:00  ToU "peak"
OFF_PEAK_HOURS = [22, 23, 0, 1, 2, 3, 4, 5, 6]  # 22:00-07:00 ToU "off-peak"
SHOULDER_HOURS = [h for h in range(24) if h not in PEAK_HOURS and h not in OFF_PEAK_HOURS]
EVENING_HOURS = list(range(18, 24))       # used for the "evening share" feature
DAYTIME_HOURS = list(range(8, 18))        # used for the "daytime share" feature
NIGHT_HOURS = list(range(0, 6))           # used for the "night share" feature

UNITS = {
    "energy": "kWh",
    "power": "kW",
    "price": "EUR/kWh (illustrative)",
    "note": "Hourly energy in kWh is numerically equal to the average power in kW over that hour.",
}

# --------------------------------------------------------------------------
# Illustrative tariff parameters (EUR/kWh). NOT official tariffs.
# --------------------------------------------------------------------------
DEFAULT_TARIFF_PARAMS = {
    "flat": {"price": 0.20},
    "tou": {"off_peak": 0.13, "shoulder": 0.19, "peak": 0.32},
    # CPP: discounted base rate on normal hours, very high critical rate on
    # declared events. IEA (2016, p.168) reports a DTE Energy example where the
    # CPP rate rose from USD 0.12 to USD 1/kWh; we use the same order of
    # magnitude for illustration only.
    "cpp": {"base": 0.18, "critical": 1.00, "max_events": 3},
    # PTR: flat price plus a rebate per kWh reduced below baseline during events.
    "ptr": {"price": 0.20, "rebate": 0.75, "max_events": 3},
    # RTP: synthetic wholesale price + fixed network/retail adder.
    "rtp": {"adder": 0.11, "wholesale_floor": 0.03, "wholesale_scale": 0.16, "exponent": 3.0},
}

# --------------------------------------------------------------------------
# Flexibility estimation assumptions (share of *discretionary* peak-window
# load that a customer could shift or avoid through behaviour only).
# --------------------------------------------------------------------------
FLEX_BASE_FRACTION = {"residential": 0.20, "commercial": 0.10, "industrial": 0.08}
FLEX_APPLIANCE_BONUS = {
    "has_ev": 0.25,
    "has_washing_machine": 0.05,
    "has_dishwasher": 0.05,
    "has_ac": 0.10,
    "has_electric_water_heater": 0.05,
    "has_flexible_process": 0.15,
}
FLEX_MAX_FRACTION = 0.60

# --------------------------------------------------------------------------
# Recommendation-engine assumptions
# --------------------------------------------------------------------------
RECO_ASSUMPTIONS = {
    "washing_cycle_kwh": 1.0,
    "washing_cycles_per_week": 4,
    "dishwasher_cycle_kwh": 1.1,
    "dishwasher_cycles_per_week": 5,
    "ev_high_power_threshold_kw": 2.5,
    "ev_shiftable_fraction": 0.90,
    "ac_reduction_fraction": 0.15,       # share of AC peak energy avoided by +2 °C set-point
    "ac_precool_fraction": 0.15,         # share of AC peak energy moved before the window
    "commercial_hvac_reduction": 0.08,
    "commercial_after_hours_reduction": 0.30,
    "industrial_process_shift_fraction": 0.15,
    "water_heater_kwh_per_day": 2.5,
    "staggering_peak_reduction_fraction": 0.20,
    "standby_reduction_fraction": 0.25,
    "residential_baseload_threshold_kw": 0.40,
}

# Probability that a targeted customer participates in an event, by mechanism.
# Illustrative assumptions used ONLY by the campaign simulator.
PARTICIPATION_PROBABILITY = {
    "information_only": 0.30,
    "tou": 0.40,
    "ptr": 0.50,
    "cpp": 0.55,
}
CHANNEL_ENGAGEMENT_MULTIPLIER = {"in_home_display": 1.10, "web_portal": 1.00, "chat": 1.05}

CAMPAIGN_OBJECTIVES = {
    "peak_reduction": "Reduce the coincident system peak during declared event hours",
    "load_shifting": "Move flexible consumption from the event window to off-peak hours",
    "off_peak_increase": "Increase consumption in low-demand (valley) hours – valley filling",
    "cost_reduction": "Reduce customers' energy costs under the selected price signal",
    "renewable_utilization": "Move consumption to hours of (simulated) abundant renewable supply",
}

MECHANISMS = {
    "information_only": "Targeted information and recommendations, no price signal",
    "tou": "Time-of-Use tariff (predefined peak / shoulder / off-peak prices)",
    "cpp": "Critical Peak Pricing on declared event days",
    "ptr": "Peak-Time Rebate paid per kWh reduced below baseline",
}
