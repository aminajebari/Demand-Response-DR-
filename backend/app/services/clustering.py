"""Consumer segmentation: StandardScaler + K-Means.

Pipeline
1. Features from `features.CLUSTERING_FEATURES` (computed from meter data).
2. Standardisation (zero mean, unit variance) so that no feature dominates.
3. K-Means (k-means++ init, n_init=20, fixed random_state => reproducible).
4. k is selected automatically as the k in [k_min, k_max] with the highest
   silhouette score (ties -> smaller k), unless the user fixes k.
   Davies-Bouldin, Calinski-Harabasz and inertia are reported for comparison.
5. Segment *labels* are derived from the cluster centroids: each candidate
   label has a scoring rule over standardised centroid coordinates and labels
   are assigned with the Hungarian algorithm (one distinct label per cluster,
   maximising the total score).
   No customer is ever labelled directly.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.metrics import (
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.preprocessing import StandardScaler

from app.services.features import CLUSTERING_FEATURES

SILHOUETTE_TOLERANCE = 0.005

# Candidate labels and their scoring rules over standardised centroids (z).
LABEL_RULES: dict[str, dict] = {
    "High-consumption peak users": {
        "weights": {"log_avg_kw": 1.0, "log_max_kw": 1.0, "peak_offpeak_ratio": 0.5, "night_share": -0.3},
        "description": "Largest loads of the portfolio with a pronounced peak-hour component.",
    },
    "Commercial daytime consumers": {
        "weights": {"daytime_share": 1.2, "weekend_ratio": -0.8, "evening_share": -0.4, "log_avg_kw": 0.3},
        "description": "Consumption concentrated in business hours, lower on weekends.",
    },
    "Evening-heavy consumers": {
        "weights": {"evening_share": 1.0, "peak_offpeak_ratio": 0.8, "log_avg_kw": -0.2},
        "description": "Most consumption between 18:00 and midnight, overlapping the system peak.",
    },
    "Flexible residential consumers": {
        "weights": {"flex_share": 1.2, "cv": 0.6, "log_avg_kw": -0.3},
        "description": "Variable, appliance-driven load with the highest share of behaviourally shiftable energy.",
    },
    "Stable low-consumption users": {
        "weights": {"log_avg_kw": -1.0, "cv": -0.6, "flex_share": -0.6, "peak_offpeak_ratio": -0.3},
        "description": "Small, steady consumption with limited flexibility.",
    },
    "Night-time / off-peak users": {
        "weights": {"night_share": 1.0, "peak_offpeak_ratio": -0.6, "log_avg_kw": -0.3},
        "description": "A large part of consumption already happens at night (off-peak).",
    },
    "Daytime residential consumers": {
        "weights": {"daytime_share": 1.0, "log_avg_kw": -0.8, "weekend_ratio": 0.4, "evening_share": -0.3},
        "description": "Households consuming mostly during the day (home-based activity).",
    },
    "Commercial evening consumers": {
        "weights": {"log_avg_kw": 0.8, "evening_share": 0.8, "weekend_ratio": 0.4, "night_share": -0.4},
        "description": "Medium-to-large loads with significant evening activity (e.g. hospitality).",
    },
    "Continuous baseload consumers": {
        "weights": {"log_avg_kw": 0.8, "cv": -1.0, "peak_offpeak_ratio": -0.6, "weekend_ratio": 0.4},
        "description": "Large, flat round-the-clock load (e.g. continuous processes).",
    },
}


@dataclass
class ClusteringResult:
    k: int
    labels: np.ndarray
    segment_labels: dict[int, str]
    evaluation: list[dict]
    profiles: list[dict]
    silhouette: float
    distances: np.ndarray
    k_selection: str


def evaluate_k(X: np.ndarray, k_values: list[int], seed: int) -> list[dict]:
    rows = []
    for k in k_values:
        if k < 2 or k >= len(X):
            continue
        km = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(X)
        rows.append({
            "k": k,
            "silhouette": round(float(silhouette_score(X, km.labels_)), 4),
            "davies_bouldin": round(float(davies_bouldin_score(X, km.labels_)), 4),
            "calinski_harabasz": round(float(calinski_harabasz_score(X, km.labels_)), 2),
            "inertia": round(float(km.inertia_), 2),
            "min_cluster_size": int(np.bincount(km.labels_).min()),
        })
    return rows


def label_scores(centroids_z: pd.DataFrame) -> pd.DataFrame:
    """Score matrix (clusters x candidate labels) from standardised centroids."""
    return pd.DataFrame(
        {label: [sum(w * row.get(f, 0.0) for f, w in rule["weights"].items()) for _, row in centroids_z.iterrows()]
         for label, rule in LABEL_RULES.items()},
        index=centroids_z.index,
    )


def assign_labels(centroids_z: pd.DataFrame) -> dict[int, str]:
    """One distinct label per cluster maximising the total score (Hungarian
    algorithm). Clusters left over (k > number of labels) get a neutral name."""
    scores = label_scores(centroids_z)
    rows, cols = linear_sum_assignment(-scores.to_numpy())
    assigned = {int(scores.index[r]): str(scores.columns[c]) for r, c in zip(rows, cols)}
    for cid in centroids_z.index:
        assigned.setdefault(int(cid), f"Mixed profile segment {cid + 1}")
    return assigned


def run_clustering(features: pd.DataFrame, customers: pd.DataFrame, k: int | None = None,
                   k_min: int = 4, k_max: int = 8, seed: int = 42) -> ClusteringResult:
    if len(features) < 4:
        raise ValueError("At least 4 customers are required for clustering")
    X_raw = features[CLUSTERING_FEATURES].to_numpy(dtype=float)
    scaler = StandardScaler()
    X = scaler.fit_transform(X_raw)
    k_max = min(k_max, len(features) - 1)
    evaluation = evaluate_k(X, list(range(2, max(k_max, 2) + 1)), seed)
    if k is None:
        candidates = [r for r in evaluation if k_min <= r["k"] <= k_max and r["min_cluster_size"] >= 3]             or evaluation
        best = max(r["silhouette"] for r in candidates)
        # parsimony: smallest k whose silhouette is within SILHOUETTE_TOLERANCE of the best
        k = min(r["k"] for r in candidates if r["silhouette"] >= best - SILHOUETTE_TOLERANCE)
        selection = "auto"
    else:
        if not 2 <= k < len(features):
            raise ValueError(f"k must be between 2 and {len(features) - 1}")
        selection = "manual"
    km = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(X)
    labels = km.labels_
    distances = np.linalg.norm(X - km.cluster_centers_[labels], axis=1)
    centroids_z = pd.DataFrame(km.cluster_centers_, columns=CLUSTERING_FEATURES)
    seg_labels = assign_labels(centroids_z)

    cust = customers.set_index("id")
    profiles = []
    for c in range(k):
        members = features.index[labels == c]
        f = features.loc[members]
        cats = cust.loc[members, "category"].value_counts(normalize=True).round(3).to_dict()
        top = centroids_z.loc[c].sort_values(key=np.abs, ascending=False).head(3)
        label = seg_labels[c]
        profiles.append({
            "cluster_id": int(c),
            "label": label,
            "description": LABEL_RULES.get(label, {}).get("description", "Cluster without a dominant pattern."),
            "size": int(len(members)),
            "category_mix": cats,
            "avg_kw": round(float(f["avg_kw"].mean()), 3),
            "avg_daily_kwh": round(float(f["daily_kwh"].mean()), 2),
            "avg_peak_kw": round(float(f["max_kw"].mean()), 3),
            "avg_peak_share": round(float(f["peak_kwh_share"].mean()), 4),
            "avg_flex_kw": round(float(f["flex_kw"].mean()), 3),
            "avg_flex_share": round(float(f["flex_share"].mean()), 4),
            "total_flex_kw": round(float(f["flex_kw"].sum()), 2),
            "centroid": {feat: round(float(features.loc[members, feat].mean()), 4) for feat in CLUSTERING_FEATURES},
            "centroid_z": {feat: round(float(v), 3) for feat, v in centroids_z.loc[c].items()},
            "distinguishing_features": [
                {"feature": feat, "z": round(float(z), 2), "direction": "high" if z > 0 else "low"}
                for feat, z in top.items()
            ],
        })
    sil = float(silhouette_score(X, labels))
    return ClusteringResult(k=k, labels=labels, segment_labels=seg_labels, evaluation=evaluation,
                            profiles=profiles, silhouette=sil, distances=distances, k_selection=selection)


def validation_against_ground_truth(labels: np.ndarray, customers: pd.DataFrame, ids: list[str]) -> dict:
    """Compare clusters with the hidden generator archetypes (synthetic data only)."""
    cust = customers.set_index("id")
    if "generator_profile" not in cust.columns or cust.loc[ids, "generator_profile"].isna().any():
        return {"available": False, "reason": "No ground-truth archetypes (imported data)."}
    truth = cust.loc[ids, "generator_profile"].to_numpy()
    cats = cust.loc[ids, "category"].to_numpy()
    crosstab = pd.crosstab(pd.Series(labels, name="cluster"), pd.Series(truth, name="archetype"))
    return {
        "available": True,
        "adjusted_rand_index_vs_archetype": round(float(adjusted_rand_score(truth, labels)), 4),
        "adjusted_rand_index_vs_category": round(float(adjusted_rand_score(cats, labels)), 4),
        "crosstab": {str(k): {a: int(v) for a, v in row.items() if v} for k, row in crosstab.iterrows()},
        "note": "Archetypes are the hidden generator profiles of the synthetic data; they are never "
                "used as clustering input. ARI = 1 means identical partitions, ~0 random.",
    }
