"""Tariff tests: Flat, ToU, CPP, PTR, RTP and bill calculation."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from app.services.tariffs import (
    compare_tariffs,
    merge_params,
    price_series,
    ptr_rebate,
    signal_series,
    simulate_response,
    wholesale_price,
)
from tests.conftest import hourly_index

P = merge_params(None)
IDX = hourly_index(14)
WINDOW = [17, 18, 19, 20, 21]
EVENT = [date(2026, 7, 14)]


def test_flat_tariff_bill():
    load = pd.Series(2.0, index=IDX)
    prices = price_series("flat", IDX, P)
    assert (prices == 0.20).all()
    assert float((load * prices).sum()) == pytest.approx(2.0 * len(IDX) * 0.20)


def test_tou_prices_by_period():
    prices = price_series("tou", IDX, P)
    by_hour = prices.groupby(prices.index.hour).first()
    assert by_hour[19] == P["tou"]["peak"]
    assert by_hour[3] == P["tou"]["off_peak"]
    assert by_hour[12] == P["tou"]["shoulder"]
    # bill for 1 kWh every hour of one day = 5 peak + 9 off-peak + 10 shoulder hours
    day = prices.iloc[:24]
    assert day.sum() == pytest.approx(5 * 0.32 + 9 * 0.13 + 10 * 0.19)


def test_cpp_critical_price_only_on_event_hours():
    prices = price_series("cpp", IDX, P, EVENT, WINDOW)
    event_mask = (prices.index.normalize() == pd.Timestamp(EVENT[0])) & np.isin(prices.index.hour, WINDOW)
    assert (prices[event_mask] == P["cpp"]["critical"]).all()
    assert (prices[~event_mask] == P["cpp"]["base"]).all()
    assert event_mask.sum() == len(WINDOW)


def test_ptr_rebate_relative_to_baseline():
    load = pd.Series(2.0, index=IDX)
    after = load.copy()
    mask = (IDX.normalize() == pd.Timestamp(EVENT[0])) & np.isin(IDX.hour, WINDOW)
    after[mask] = 1.0  # 1 kWh/h reduction during 5 event hours
    assert ptr_rebate(load, after, EVENT, WINDOW, 0.75) == pytest.approx(5 * 1.0 * 0.75)
    # no reduction -> no rebate; consumption above baseline is not penalised
    assert ptr_rebate(load, load, EVENT, WINDOW, 0.75) == 0
    up = load.copy()
    up[mask] = 3.0
    assert ptr_rebate(load, up, EVENT, WINDOW, 0.75) == 0


def test_ptr_signal_includes_rebate():
    prices = price_series("ptr", IDX, P)
    sig = signal_series("ptr", prices, P, EVENT, WINDOW)
    mask = (IDX.normalize() == pd.Timestamp(EVENT[0])) & np.isin(IDX.hour, WINDOW)
    assert (sig[mask] == P["ptr"]["price"] + P["ptr"]["rebate"]).all()
    assert (sig[~mask] == P["ptr"]["price"]).all()


def test_rtp_price_increases_with_load():
    load = pd.Series(np.tile(np.linspace(100, 1000, 24), 14), index=IDX)
    prices = price_series("rtp", IDX, P, system_load=load)
    assert prices.iloc[23] > prices.iloc[0]
    assert np.all(np.diff(wholesale_price(load, P).iloc[:24].to_numpy()) >= 0)
    with pytest.raises(ValueError):
        price_series("rtp", IDX, P)


def test_no_response_under_flat_tariff():
    load = pd.Series(np.tile(np.r_[np.ones(17), np.full(5, 3.0), np.ones(2)], 14), index=IDX)
    new, stats = simulate_response(load, price_series("flat", IDX, P), 0.5, 1.0, 0.2)
    assert stats["shifted_kwh"] == 0 and stats["reduced_kwh"] == 0
    pd.testing.assert_series_equal(new, load)


def test_response_conserves_energy_when_pure_shift():
    load = pd.Series(np.tile(np.r_[np.ones(17), np.full(5, 3.0), np.ones(2)], 14), index=IDX)
    new, stats = simulate_response(load, price_series("tou", IDX, P), 0.5, 1.0, 0.0)
    assert stats["shifted_kwh"] > 0 and stats["reduced_kwh"] == 0
    assert new.sum() == pytest.approx(load.sum())
    assert new.max() < load.max()


def test_response_reduction_lowers_energy():
    load = pd.Series(np.tile(np.r_[np.ones(17), np.full(5, 3.0), np.ones(2)], 14), index=IDX)
    new, stats = simulate_response(load, price_series("tou", IDX, P), 0.5, 1.0, 0.5)
    assert load.sum() - new.sum() == pytest.approx(stats["reduced_kwh"])


def test_compare_tariffs_bills(small_matrix):
    ids = list(small_matrix.columns[:3])
    res = compare_tariffs(small_matrix, ids, {i: 0.3 for i in ids}, P, [small_matrix.index[-1].date()],
                          WINDOW, 0.5, 0.2, small_matrix.sum(axis=1))["results"]
    flat = next(r for r in res if r["tariff"] == "flat")
    assert flat["bill_before"] == pytest.approx(float(small_matrix[ids].to_numpy().sum()) * 0.20, abs=0.02)
    assert flat["consumer_savings"] == 0
    assert {r["tariff"] for r in res} == {"flat", "tou", "cpp", "ptr", "rtp"}
    for r in res:
        assert r["advantages"] and r["disadvantages"]


def test_parameter_overrides():
    p = merge_params({"flat": {"price": 0.3}, "unknown": {"x": 1}})
    assert p["flat"]["price"] == 0.3 and "unknown" not in p
