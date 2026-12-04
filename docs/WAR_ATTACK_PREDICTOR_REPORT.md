# War Attack Predictor Technical Report (`Module 1 Extension`)

**Module:** ClashMind AI — Official Clash of Clans API Ingestion & Pre-Attack Predictor  
**Date:** 2026-12-05

---

## 1. External Baseline Audit (`just-anuj/COC_war_attack_predictor`)

Inspection of `just-anuj/COC_war_attack_predictor` revealed critical legal and methodological blockers preventing direct reuse:
- **Legal Status:** **NO LICENSE FILE** (cannot legally copy training code or bundle its scraped CSVs) and **no serialized trained model artifact** committed.
- **Data Leakage & Metric Inflation Found (Reproduced on its `1,263`-row / `20`-war `attacks_table.csv`):**
  1. **Target Leakage via `duration_seconds`:** `duration_seconds` is only known *after* an attack completes (`importance = 0.556` in their Random Forest), making pre-war prediction impossible in production.
  2. **Row-Level Split Leakage:** Attacks from the same `war_id` (and repeated attacker history rates computed globally) leaked across train/test splits.

### Measured Benchmark Comparison (Same 1,263-Row Reference Dataset)

| Evaluation Setup | Post-Attack Features Included? | Split Method | Accuracy | Precision | Recall | F1 | ROC-AUC | Brier Score |
|---|---|---|---|---|---|---|---|---|
| Upstream Leaked Setup (Reproduced) | **YES (`duration_seconds`)** | Random Row Split | `0.7589` | — | — | `0.8222` | `0.7834` | `0.1739` |
| **Strict Pre-Attack Audited Protocol** | **NO (`stars`, `destruction_pct`, `duration_seconds` dropped)** | **`StratifiedGroupKFold(group=war_id)` + Out-of-Fold Smoothed Attacker Rate + Sigmoid Calibration** | `0.6263` | `0.6335` | `0.9385` | `0.7564` | `0.6656` | `0.2324` |

- **Confusion Matrix (Strict War-Grouped Pre-Attack, `n=1,263`, majority class baseline 3-star rate = `0.6184`):** `[[58, 424], [48, 733]]`.
- **Key Conclusion:** Removing post-attack leakage exposes the true pre-attack difficulty ceiling (`AUC 0.6656` vs leaked `0.7834`). Honest pre-attack probabilities depend meaningfully on TH difference, map positions, cleanup state, and hero strengths/prior attacker history — and must always be calibrated and honest about uncertainty.

---

## 2. ClashMind Original War Attack Predictor Architecture

ClashMind implements an original, license-clean SQLite + scikit-learn pipeline inside:
- `backend/app/models/war_predictor.py` (`CocApiSnapshot`, `HistoricalWarAttack`, `WarPredictorModelArtifact`, `WarAttackPredictionLog`)
- `backend/app/services/coc_api_client.py` (`ClashOfClansApiClient`)
- `backend/app/ml/war_attack_predictor.py` (`PreAttackPredictorEngine`)
- `backend/app/services/war_predictor_service.py` & `backend/app/api/v1/war_predictor.py`
- `frontend/src/modules/war-intelligence/WarAttackPredictorView.tsx`

### 2.1 Official Clash of Clans API Ingestion
- Reads `CLASH_OF_CLANS_API_TOKEN` exclusively on the backend (`Settings.clash_of_clans_api_token`); never exposes tokens to the browser.
- URL-encodes tags (`#TAG` -> `%23TAG`) cleanly and handles HTTP `403` (`COC_API_FORBIDDEN` for invalid IP allowlist / private war log), `404` (`COC_API_NOT_FOUND`), `429` (`COC_API_RATE_LIMITED`), and network failures without fabricating wars.
- Stores raw JSON responses in `coc_api_snapshots` and extracts attack sequences sorted strictly by `attack_order` so `is_cleanup_attempt` and `prior_best_stars_on_defender` reflect **only prior attacks in the war**.
- Enforces database-level deduplication via unique constraint `uq_hist_attack_war_attacker_order` `(war_key, attacker_tag, attack_order)`.

### 2.2 Strict Mode 1 (Pre-Attack) vs Mode 2 (`NOT_IMPLEMENTED`)
- **Mode 1 Forbidden Fields (`POST_ATTACK_FORBIDDEN_FEATURES`):** `stars`, `destruction_pct`, `duration_seconds`, `is_three_star`. `WarAttackPredictionRequest` enforces `extra="forbid"`, rejecting HTTP payloads supplying `duration_seconds` with `422 Unprocessable Content`.
- **Pre-Attack Features (16):** `th_diff`, `attacker_th`, `defender_th`, `map_pos_diff`, `attacker_rel_pos`, `defender_rel_pos`, `is_dip`, `is_reach`, `is_cleanup_attempt`, `prior_best_stars_on_defender`, `prior_best_destruction_on_defender`, `war_size`, `attack_order`, `attacker_hero_sum_filled`, `hero_info_available`, and empirical-Bayes smoothed `attacker_prior_three_star_rate_smoothed` (computed strictly out-of-fold during CV!).
- **Data Sufficiency Gate:** Training and Mode 1 inference strictly require `>= 30` verified attack rows across `>= 3` distinct wars and `>= 5` samples in each class (`3-star` vs `< 3-star`). Below threshold, predictions return `status = "INSUFFICIENT_DATA"` and `three_star_probability = None`.
- **Calibration & Artifacts:** `CalibratedClassifierCV(RandomForestClassifier(..., class_weight="balanced_subsample"), method="sigmoid", cv=3)` evaluated with `StratifiedGroupKFold` grouped by `war_key`, serialized to `war_predictor_model_dir/*.joblib` with full metrics and confusion matrices stored in `war_predictor_model_artifacts`.
- **Mode 2 (`In-Attack Live Predictor`):** Explicitly returns `status = "NOT_IMPLEMENTED"` because no verified real-time troop deployment/spell trajectory frame dataset exists yet.
