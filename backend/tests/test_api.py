"""API integration tests: valid requests, invalid requests, missing resources, errors, access control."""
import io

import pandas as pd
import pytest


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_bootstrap_created_dataset_and_segments(client):
    o = client.get("/api/analytics/overview").json()
    assert o["n_customers"] == 100 and o["n_days"] == 30 and o["synthetic_data"] is True
    seg = client.get("/api/segmentation/latest").json()
    assert len(seg["assignments"]) == 100 and seg["k"] >= 2
    assert "generator_profile" not in client.get("/api/customers/C001").json()["customer"]


@pytest.mark.parametrize("gran", ["hourly", "daily", "weekly_profile", "average_day"])
def test_system_load_granularities(client, gran):
    r = client.get(f"/api/analytics/system-load?granularity={gran}")
    assert r.status_code == 200 and r.json()["points"]


def test_invalid_query_parameters(client):
    assert client.get("/api/analytics/system-load?granularity=yearly").status_code == 422
    assert client.get("/api/customers?category=alien").status_code == 422
    assert client.get("/api/recommendations/C001?tariff=cpp").status_code == 422
    assert client.get("/api/recommendations/C001?window_start_hour=20&window_end_hour=18").status_code == 422


def test_missing_resources(client):
    assert client.get("/api/customers/C999").status_code == 404
    assert client.get("/api/recommendations/NOPE").status_code == 404
    assert client.get("/api/campaigns/9999").status_code == 404
    assert client.get("/api/baseline/C001?day=2030-01-01").status_code == 404
    assert client.get("/api/api/does-not-exist").status_code == 404


def test_customer_endpoints(client):
    lst = client.get("/api/customers?category=residential&sort=flex_kw&limit=5").json()
    assert len(lst["items"]) == 5 and all(i["category"] == "residential" for i in lst["items"])
    flex = [i["flex_kw"] for i in lst["items"]]
    assert flex == sorted(flex, reverse=True)
    detail = client.get("/api/customers/C001").json()
    assert detail["features"]["daily_kwh"] > 0 and detail["segment"]["label"]
    for g in ("hourly", "daily", "average_day"):
        assert client.get(f"/api/customers/C001/consumption?granularity={g}").status_code == 200


def test_segmentation_run_validation(client):
    assert client.post("/api/segmentation/run", json={"k_min": 6, "k_max": 3}).status_code == 422
    r = client.post("/api/segmentation/run", json={"k": 5})
    assert r.status_code == 200 and r.json()["k"] == 5 and r.json()["k_selection"] == "manual"
    r = client.post("/api/segmentation/run", json={})  # back to automatic for other tests
    assert r.json()["k_selection"] == "auto"


def test_campaign_full_workflow(client):
    opts = client.get("/api/campaigns/options").json()
    body = {"name": "Test peak event", "objective": "peak_reduction", "mechanism": "ptr", "incentive_value": 0.75,
            "target_segments": opts["segments"], "window_start_hour": 17, "window_end_hour": 21,
            "event_dates": opts["suggested_event_dates"], "max_customers": 25}
    r = client.post("/api/campaigns", json=body)
    assert r.status_code == 201, r.text
    camp = r.json()
    assert camp["status"] == "targeted" and 0 < camp["n_targets"] <= 25
    prios = [t["priority_score"] for t in camp["targets"]]
    assert prios == sorted(prios, reverse=True)  # targeting is ranked, not broadcast
    notes = client.get(f"/api/campaigns/{camp['id']}/notifications").json()
    assert len(notes) == camp["n_targets"] and all(n["customer_id"] and n["campaign_id"] for n in notes)

    sim = client.post(f"/api/campaigns/{camp['id']}/simulate").json()
    res = sim["results"]
    assert sim["status"] == "simulated" and res["simulated"] is True
    assert res["peak_after_kw"] <= res["peak_before_kw"]
    assert res["window_energy_reduction_kwh"] == pytest.approx(
        res["energy_shifted_kwh"] + res["energy_avoided_kwh"], rel=0.05, abs=1.0)
    assert 0 <= res["participation_rate"] <= 1
    imp = client.get(f"/api/impact?campaign_id={camp['id']}").json()
    assert imp["available"] and imp["results"]["peak_before_kw"] == res["peak_before_kw"]

    assert client.delete(f"/api/campaigns/{camp['id']}").status_code == 204
    assert client.get(f"/api/campaigns/{camp['id']}").status_code == 404


@pytest.mark.parametrize("patch,detail", [
    ({"mechanism": "free_beer"}, None),
    ({"window_start_hour": 21, "window_end_hour": 17}, "window"),
    ({"event_dates": ["2031-01-01"]}, "dataset"),
    ({"target_segments": ["Martians"]}, "segment"),
    ({"name": "  "}, None),
])
def test_campaign_invalid_requests(client, patch, detail):
    opts = client.get("/api/campaigns/options").json()
    body = {"name": "Bad", "objective": "peak_reduction", "mechanism": "ptr", "target_segments": opts["segments"],
            "window_start_hour": 17, "window_end_hour": 21, "event_dates": opts["suggested_event_dates"],
            "max_customers": 10} | patch
    r = client.post("/api/campaigns", json=body)
    assert r.status_code == 422
    if detail:
        assert detail in r.text


def test_tariff_simulation(client):
    r = client.post("/api/tariffs/simulate", json={"scope": "customer", "customer_id": "C001"})
    assert r.status_code == 200 and len(r.json()["results"]) == 5
    assert client.post("/api/tariffs/simulate", json={"scope": "customer"}).status_code == 422
    assert client.post("/api/tariffs/simulate", json={"scope": "segment", "segment": "nope"}).status_code == 404
    assert client.post("/api/tariffs/simulate",
                       json={"scope": "customer", "customer_id": "C001", "responsiveness": 2}).status_code == 422
    assert client.post("/api/tariffs/simulate", json={"scope": "customer", "customer_id": "C001",
                                                      "params": {"flat": {"price": -1}}}).status_code == 422


def test_portal_channels(client):
    d = client.get("/api/portal/C002/display?hour=18").json()
    assert d["peak_warning"]["active"] is True and len(d["last_24h"]) == 24
    assert client.get("/api/portal/C002/display?hour=25").status_code == 422
    s = client.get("/api/portal/C002/summary").json()
    assert s["recommendations"]["customer_id"] == "C002" and len(s["tariffs"]) == 5


@pytest.mark.parametrize("q,intent", [
    ("Why is my electricity bill high?", "bill_high"),
    ("When should I use my washing machine?", "washing"),
    ("How can I reduce my peak consumption?", "reduce_peak"),
    ("What is Demand Response?", "what_is_dr"),
    ("How much could I save by shifting my consumption?", "savings_shift"),
])
def test_chat_answers_required_questions(client, q, intent):
    r = client.post("/api/portal/C002/chat", json={"question": q}).json()
    assert r["intent"] == intent and len(r["answer"]) > 40


def test_chat_is_deterministic_and_validated(client):
    q = {"question": "Why is my electricity bill high?"}
    assert client.post("/api/portal/C002/chat", json=q).json() == client.post("/api/portal/C002/chat", json=q).json()
    assert client.post("/api/portal/C002/chat", json={"question": ""}).status_code == 422
    assert client.post("/api/portal/C002/chat", json={"question": "x" * 600}).status_code == 422


def test_csv_import_and_bad_csv(client):
    bad = client.post("/api/data/import", files={"readings": ("r.csv", io.BytesIO(b"a,b\n1,2\n"), "text/csv")})
    assert bad.status_code == 422
    rows = ["customer_id,timestamp,energy_kwh,category"]
    stamps = pd.date_range("2026-01-05", periods=24 * 15, freq="h")
    for i, cid in enumerate(("A1", "A2", "A3", "A4", "A5", "A6"), start=1):
        for ts in stamps:
            v = 1.0 + (ts.hour >= 18) * (1 + i / 3)
            rows.append(f"{cid},{ts},{v},residential")
    ok = client.post("/api/data/import", files={"readings": ("r.csv", io.BytesIO("\n".join(rows).encode()), "text/csv")})
    assert ok.status_code == 200, ok.text
    assert client.get("/api/analytics/overview").json()["n_customers"] == 6
    # restore the standard demo dataset for any later test
    assert client.post("/api/data/generate", json={"n_customers": 100, "n_days": 30, "seed": 42}).status_code == 200


def test_api_key_protection(client):
    from app.core import config

    settings = config.get_settings()
    object.__setattr__(settings, "api_key", "secret")  # Settings is a frozen dataclass
    try:
        assert client.post("/api/segmentation/run", json={}).status_code == 401
        assert client.post("/api/segmentation/run", json={}, headers={"X-API-Key": "wrong"}).status_code == 401
        assert client.post("/api/segmentation/run", json={}, headers={"X-API-Key": "secret"}).status_code == 200
        assert client.get("/api/analytics/overview").status_code == 200  # reads stay open
    finally:
        object.__setattr__(settings, "api_key", "")
