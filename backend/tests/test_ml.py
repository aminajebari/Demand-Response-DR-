"""Machine-learning tests: features, scaling, clustering, reproducibility."""
import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import StandardScaler

from app.services.clustering import LABEL_RULES, assign_labels, run_clustering, validation_against_ground_truth
from app.services.features import CLUSTERING_FEATURES, compute_features, detect_peak_window
from tests.conftest import hourly_index


def test_feature_extraction_on_known_profile():
    idx = hourly_index(14)  # 2026-07-01 is a Wednesday; 14 days = 2 full weeks
    load = np.where(np.isin(idx.hour, range(17, 22)), 3.0, 1.0)
    m = pd.DataFrame({"A": load}, index=idx)
    f = compute_features(m, pd.DataFrame({"id": ["A"], "category": ["residential"]})).loc["A"]
    assert f["avg_kw"] == pytest.approx((5 * 3 + 19) / 24, abs=1e-4)
    assert f["max_kw"] == 3.0
    assert f["peak_kwh_share"] == pytest.approx(15 / 34, abs=1e-4)
    assert f["peak_offpeak_ratio"] == pytest.approx(3.0)
    assert f["weekend_ratio"] == pytest.approx(1.0)
    assert f["baseload_kw"] == pytest.approx(1.0)
    # flex = fraction (0.20 residential, no appliance) x (mean peak load - base load)
    assert f["flex_kw"] == pytest.approx(0.20 * (3.0 - 1.0))


def test_all_clustering_features_present(small_features):
    assert set(CLUSTERING_FEATURES) <= set(small_features.columns)
    assert not small_features[CLUSTERING_FEATURES].isna().any().any()


def test_feature_scaling(small_features):
    X = StandardScaler().fit_transform(small_features[CLUSTERING_FEATURES])
    assert np.allclose(X.mean(axis=0), 0, atol=1e-9)
    assert np.allclose(X.std(axis=0), 1, atol=1e-9)


def test_clustering_assigns_every_customer(small_dataset, small_features):
    res = run_clustering(small_features, small_dataset.customers, k=5)
    assert len(res.labels) == len(small_features)
    assert set(res.labels) == set(range(5))
    assert sum(p["size"] for p in res.profiles) == len(small_features)
    assert len(set(res.segment_labels.values())) == 5  # distinct labels


def test_clustering_is_reproducible(small_dataset, small_features):
    a = run_clustering(small_features, small_dataset.customers, seed=42)
    b = run_clustering(small_features, small_dataset.customers, seed=42)
    assert a.k == b.k
    assert (a.labels == b.labels).all()


def test_automatic_k_selection_rule(small_dataset, small_features):
    res = run_clustering(small_features, small_dataset.customers, k_min=4, k_max=8)
    # same rule as the implementation, including its documented fallback
    cands = [r for r in res.evaluation if 4 <= r["k"] <= 8 and r["min_cluster_size"] >= 3] or res.evaluation
    best = max(r["silhouette"] for r in cands)
    assert res.k == min(r["k"] for r in cands if r["silhouette"] >= best - 0.005)
    assert {"silhouette", "davies_bouldin", "calinski_harabasz", "inertia"} <= set(res.evaluation[0])


def test_invalid_k_rejected(small_dataset, small_features):
    with pytest.raises(ValueError):
        run_clustering(small_features, small_dataset.customers, k=len(small_features))


def test_labels_derived_from_centroids():
    cz = pd.DataFrame(0.0, index=[0, 1], columns=CLUSTERING_FEATURES)
    cz.loc[0, "daytime_share"] = 2.0
    cz.loc[0, "weekend_ratio"] = -2.0
    cz.loc[1, "evening_share"] = 2.0
    cz.loc[1, "peak_offpeak_ratio"] = 2.0
    labels = assign_labels(cz)
    assert labels[0] == "Commercial daytime consumers"
    assert labels[1] == "Evening-heavy consumers"
    assert set(labels.values()) <= set(LABEL_RULES)


def test_clusters_recover_structure(small_dataset, small_features):
    res = run_clustering(small_features, small_dataset.customers, k=6)
    v = validation_against_ground_truth(res.labels, small_dataset.customers, list(small_features.index))
    assert v["available"] and v["adjusted_rand_index_vs_archetype"] > 0.25


def test_peak_window_detection():
    idx = hourly_index(7)
    m = pd.DataFrame({"A": np.where(np.isin(idx.hour, [18, 19, 20, 21]), 10.0, 1.0)}, index=idx)
    p = detect_peak_window(m, 4)
    assert (p["window_start_hour"], p["window_end_hour"]) == (18, 22)
