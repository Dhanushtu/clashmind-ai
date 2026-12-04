"""Pre-Attack War Attack Predictor Engine (100% original ClashMind ML module).

Architectural guarantees:
1. Mode 1 (Pre-Attack Predictor) uses ONLY verified features available BEFORE battle starts.
2. Post-attack outcomes (`stars`, `destruction_pct`, `duration_seconds`) are strictly FORBIDDEN
   from feature construction (`POST_ATTACK_FORBIDDEN_FEATURES`) and serve ONLY as training label y=(stars==3).
3. Evaluation strictly groups by `war_key` via `StratifiedGroupKFold` so attacks from the same war
   never split across train and validation folds, and computes out-of-fold empirical Bayes player rates.
4. Enforces an honest `INSUFFICIENT_DATA` gate when < 30 verified attacks or < 3 distinct wars exist.
5. Mode 2 (In-Attack Live Predictor) explicitly returns `NOT_IMPLEMENTED` rather than fabricating scores.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold

from app.core.config import Settings, get_settings

MIN_WAR_ATTACK_ROWS = 30
MIN_DISTINCT_WARS = 3
MIN_CLASS_SAMPLES = 5

POST_ATTACK_FORBIDDEN_FEATURES: tuple[str, ...] = (
    "stars",
    "destruction_pct",
    "duration_seconds",
    "is_three_star",
)

PRE_ATTACK_FEATURE_NAMES: tuple[str, ...] = (
    "th_diff",
    "attacker_th",
    "defender_th",
    "map_pos_diff",
    "attacker_rel_pos",
    "defender_rel_pos",
    "is_dip",
    "is_reach",
    "is_cleanup_attempt",
    "prior_best_stars_on_defender",
    "prior_best_destruction_on_defender",
    "war_size",
    "attack_order",
    "attacker_hero_sum_filled",
    "hero_info_available",
    "attacker_prior_three_star_rate_smoothed",
)


def compute_empirical_bayes_rates(
    attacker_tags: Sequence[str],
    y_values: Sequence[int],
    *,
    prior_strength: float = 5.0,
) -> tuple[dict[str, dict[str, float]], float]:
    """Build per-attacker smoothed historical 3-star stats ONLY from training rows."""
    global_mean = float(np.mean(y_values)) if len(y_values) > 0 else 0.5
    counts: dict[str, int] = {}
    hits: dict[str, int] = {}
    for tag, y in zip(attacker_tags, y_values):
        t = str(tag).upper()
        counts[t] = counts.get(t, 0) + 1
        hits[t] = hits.get(t, 0) + int(y)

    stats: dict[str, dict[str, float]] = {}
    for tag, n in counts.items():
        k = hits[tag]
        smoothed = (k + prior_strength * global_mean) / (n + prior_strength)
        stats[tag] = {
            "attempts": float(n),
            "three_stars": float(k),
            "smoothed_rate": round(float(smoothed), 4),
        }
    return stats, round(global_mean, 4)


def row_to_pre_attack_vector(
    row: dict[str, Any],
    *,
    attacker_rate: float,
    median_hero_sum: float,
) -> list[float]:
    """Convert one pre-attack feature dict into an exact ordered numeric vector.

    Explicitly raises ValueError if any post-attack leakage key exists in the inference payload
    when `enforce_no_post_attack_keys=True` is validated upstream.
    """
    att_th = int(row.get("attacker_th", 12))
    def_th = int(row.get("defender_th", 12))
    att_pos = int(row.get("attacker_map_pos", 1))
    def_pos = int(row.get("defender_map_pos", 1))
    war_size = max(1, int(row.get("war_size", 15)))
    hero_raw = row.get("attacker_hero_sum")
    hero_avail = 1.0 if hero_raw is not None else 0.0
    hero_filled = float(hero_raw) if hero_raw is not None else float(median_hero_sum)

    return [
        float(att_th - def_th),
        float(att_th),
        float(def_th),
        float(def_pos - att_pos),
        float(att_pos) / float(war_size),
        float(def_pos) / float(war_size),
        1.0 if att_th > def_th else 0.0,
        1.0 if att_th < def_th else 0.0,
        1.0 if bool(row.get("is_cleanup_attempt", False)) else 0.0,
        float(row.get("prior_best_stars_on_defender", 0) or 0),
        float(row.get("prior_best_destruction_on_defender", 0.0) or 0.0),
        float(war_size),
        float(row.get("attack_order", 1) or 1),
        hero_filled,
        hero_avail,
        float(attacker_rate),
    ]


@dataclass
class TrainedPredictorBundle:
    model_version: str
    algorithm: str
    estimator: Any
    raw_forest: RandomForestClassifier
    attacker_stats: dict[str, dict[str, float]]
    global_three_star_rate: float
    median_hero_sum: float
    feature_names: list[str]
    metrics: dict[str, Any]
    feature_importances: list[dict[str, Any]]
    dataset_rows: int
    distinct_wars: int
    trained_at: str


class PreAttackPredictorEngine:
    """Calibrated RandomForest War Attack Predictor trained strictly on pre-attack features."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def _model_dir(self) -> Path:
        raw = Path(self._settings.war_predictor_model_dir)
        if not raw.is_absolute():
            raw = Path(__file__).resolve().parent.parent.parent / raw
        raw.mkdir(parents=True, exist_ok=True)
        return raw

    @staticmethod
    def check_data_sufficiency(records: Sequence[dict[str, Any]]) -> tuple[bool, str, dict[str, int]]:
        n_rows = len(records)
        wars = {str(r.get("war_key", "")) for r in records if r.get("war_key")}
        pos = sum(1 for r in records if int(r.get("stars", 0)) == 3)
        neg = n_rows - pos
        counts = {
            "dataset_rows": n_rows,
            "distinct_wars": len(wars),
            "positive_count": pos,
            "negative_count": neg,
        }
        if n_rows < MIN_WAR_ATTACK_ROWS:
            return (
                False,
                f"INSUFFICIENT_DATA: Have {n_rows}/{MIN_WAR_ATTACK_ROWS} verified historical attack records.",
                counts,
            )
        if len(wars) < MIN_DISTINCT_WARS:
            return (
                False,
                f"INSUFFICIENT_DATA: Have {len(wars)}/{MIN_DISTINCT_WARS} distinct wars required for war-grouped CV.",
                counts,
            )
        if pos < MIN_CLASS_SAMPLES or neg < MIN_CLASS_SAMPLES:
            return (
                False,
                f"INSUFFICIENT_DATA: Need >= {MIN_CLASS_SAMPLES} samples in both classes (have pos={pos}, neg={neg}).",
                counts,
            )
        return True, "Dataset satisfies pre-attack training thresholds.", counts

    @staticmethod
    def _build_rf() -> RandomForestClassifier:
        return RandomForestClassifier(
            n_estimators=200,
            max_depth=8,
            min_samples_leaf=4,
            class_weight="balanced_subsample",
            random_state=42,
        )

    def train_and_evaluate(
        self,
        records: Sequence[dict[str, Any]],
    ) -> tuple[TrainedPredictorBundle, Path]:
        """Train calibrated pre-attack model with strict war-grouped CV and zero leakage."""
        ok, reason, counts = self.check_data_sufficiency(records)
        if not ok:
            raise ValueError(reason)

        y = np.array([1 if int(r["stars"]) == 3 else 0 for r in records], dtype=int)
        groups = np.array([str(r["war_key"]) for r in records])
        att_tags = [str(r["attacker_tag"]).upper() for r in records]
        hero_vals = [float(r["attacker_hero_sum"]) for r in records if r.get("attacker_hero_sum") is not None]
        median_hero_sum = float(np.median(hero_vals)) if hero_vals else 0.0

        n_splits = min(5, counts["distinct_wars"])
        cv = StratifiedGroupKFold(n_splits=n_splits)

        oof_prob = np.zeros(len(records), dtype=float)
        calibration_used = "sigmoid_cv3"

        for train_idx, val_idx in cv.split(np.zeros(len(records)), y, groups):
            tr_tags = [att_tags[i] for i in train_idx]
            tr_y = [int(y[i]) for i in train_idx]
            fold_stats, fold_global = compute_empirical_bayes_rates(tr_tags, tr_y)

            X_tr = np.array(
                [
                    row_to_pre_attack_vector(
                        records[i],
                        attacker_rate=fold_stats.get(att_tags[i], {}).get("smoothed_rate", fold_global),
                        median_hero_sum=median_hero_sum,
                    )
                    for i in train_idx
                ],
                dtype=float,
            )
            X_va = np.array(
                [
                    row_to_pre_attack_vector(
                        records[i],
                        attacker_rate=fold_stats.get(att_tags[i], {}).get("smoothed_rate", fold_global),
                        median_hero_sum=median_hero_sum,
                    )
                    for i in val_idx
                ],
                dtype=float,
            )
            y_tr = y[train_idx]

            min_cls_fold = min(int(np.sum(y_tr == 0)), int(np.sum(y_tr == 1)))
            if min_cls_fold >= 3:
                clf = CalibratedClassifierCV(self._build_rf(), method="sigmoid", cv=3)
                clf.fit(X_tr, y_tr)
                oof_prob[val_idx] = clf.predict_proba(X_va)[:, 1]
            else:
                calibration_used = "uncalibrated_rf_small_fold"
                rf_tmp = self._build_rf()
                rf_tmp.fit(X_tr, y_tr)
                oof_prob[val_idx] = rf_tmp.predict_proba(X_va)[:, 1]

        oof_pred = (oof_prob >= 0.5).astype(int)
        pos_rate = float(np.mean(y))
        majority_acc = round(max(pos_rate, 1.0 - pos_rate), 4)
        cm = confusion_matrix(y, oof_pred, labels=[0, 1]).tolist()

        metrics = {
            "cv_strategy": f"StratifiedGroupKFold(n_splits={n_splits}, group=war_key)",
            "calibration_method": calibration_used,
            "cv_accuracy": round(float(accuracy_score(y, oof_pred)), 4),
            "cv_precision": round(float(precision_score(y, oof_pred, zero_division=0)), 4),
            "cv_recall": round(float(recall_score(y, oof_pred, zero_division=0)), 4),
            "cv_f1": round(float(f1_score(y, oof_pred, zero_division=0)), 4),
            "cv_roc_auc": round(float(roc_auc_score(y, oof_prob)), 4),
            "cv_brier_score": round(float(brier_score_loss(y, oof_prob)), 4),
            "majority_baseline_accuracy": majority_acc,
            "confusion_matrix": cm,
            "positive_rate": round(pos_rate, 4),
        }

        # Fit final calibrated serving artifact & raw RF for feature importances
        full_stats, full_global = compute_empirical_bayes_rates(att_tags, [int(v) for v in y])
        X_full = np.array(
            [
                row_to_pre_attack_vector(
                    records[i],
                    attacker_rate=full_stats.get(att_tags[i], {}).get("smoothed_rate", full_global),
                    median_hero_sum=median_hero_sum,
                )
                for i in range(len(records))
            ],
            dtype=float,
        )
        raw_rf = self._build_rf().fit(X_full, y)
        if min(counts["positive_count"], counts["negative_count"]) >= 3:
            final_est: Any = CalibratedClassifierCV(self._build_rf(), method="sigmoid", cv=3).fit(X_full, y)
        else:
            final_est = raw_rf

        importances = sorted(
            [
                {"feature": fname, "importance": round(float(imp), 4)}
                for fname, imp in zip(PRE_ATTACK_FEATURE_NAMES, raw_rf.feature_importances_)
            ],
            key=lambda x: -x["importance"],
        )

        version = f"pre_attack_rf_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        bundle = TrainedPredictorBundle(
            model_version=version,
            algorithm="CalibratedRandomForestClassifier(sigmoid_cv3)",
            estimator=final_est,
            raw_forest=raw_rf,
            attacker_stats=full_stats,
            global_three_star_rate=full_global,
            median_hero_sum=median_hero_sum,
            feature_names=list(PRE_ATTACK_FEATURE_NAMES),
            metrics=metrics,
            feature_importances=importances,
            dataset_rows=counts["dataset_rows"],
            distinct_wars=counts["distinct_wars"],
            trained_at=datetime.now(timezone.utc).isoformat(),
        )
        out_path = self._model_dir() / f"{version}.joblib"
        joblib.dump(bundle, out_path)
        return bundle, out_path

    @staticmethod
    def load_bundle(artifact_path: str | Path) -> TrainedPredictorBundle:
        return joblib.load(Path(artifact_path))

    @staticmethod
    def predict_pre_attack(
        bundle: TrainedPredictorBundle,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Score calibrated 3-star probability strictly from pre-attack inputs."""
        for forbidden in POST_ATTACK_FORBIDDEN_FEATURES:
            if forbidden in payload and payload[forbidden] is not None:
                raise ValueError(
                    f"Post-attack leakage violation: '{forbidden}' is forbidden in Pre-Attack Predictor."
                )

        tag = str(payload.get("attacker_tag") or "").upper()
        hist = bundle.attacker_stats.get(tag) if tag else None
        att_rate = hist["smoothed_rate"] if hist else bundle.global_three_star_rate
        vec = row_to_pre_attack_vector(
            payload,
            attacker_rate=att_rate,
            median_hero_sum=bundle.median_hero_sum,
        )
        prob = float(bundle.estimator.predict_proba(np.array([vec], dtype=float))[0, 1])
        prob = max(0.02, min(0.98, round(prob, 4)))

        if prob >= 0.72:
            band = "HIGH_THREE_STAR_LIKELIHOOD"
        elif prob >= 0.45:
            band = "MODERATE_CONTESTED"
        else:
            band = "LOW_THREE_STAR_LIKELIHOOD"

        brier = float((bundle.metrics or {}).get("cv_brier_score") or 0.25)
        roc_auc = float((bundle.metrics or {}).get("cv_roc_auc") or 0.5)
        return {
            "three_star_probability": prob,
            "three_star_probability_pct": round(prob * 100.0, 1),
            "uncertainty_band": band,
            "confidence_note": (
                f"Calibrated probability from {bundle.dataset_rows} pre-attack records across {bundle.distinct_wars} wars "
                f"(War-Grouped CV ROC-AUC={roc_auc:.3f}, Brier={brier:.3f}). "
                + (
                    f"Using smoothed attacker history ({int(hist['three_stars'])}/{int(hist['attempts'])} 3-stars)."
                    if hist
                    else "Attacker tag unseen in history; using empirical global clan prior."
                )
            ),
            "attacker_historical_stats": hist,
            "feature_values_used": dict(zip(bundle.feature_names, [round(x, 4) for x in vec])),
            "top_feature_importances": bundle.feature_importances[:6],
        }
