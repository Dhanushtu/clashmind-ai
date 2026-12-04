# External AI & Clash of Clans Repository Integration Report

**Project:** ClashMind AI  
**Date:** 2026-12-05  
**Scope:** Evaluation, Legal/Licence Audit, Benchmarking, and Selective Integration across Modules 1, 2, and 3.

---

## 1. Executive Summary & Evaluation Matrix

Each external repository was inspected locally in isolation prior to any reuse decision. Code licenses, model weight licenses, and dataset access/terms were audited separately.

| Repository | Useful Components | Reuse Permission & Licence Audit | Compatibility with ClashMind AI | Status |
|---|---|---|---|---|
| `https://github.com/JawadAhmadKhan04/COC` | YOLOv8s weights (`best.pt`, 22.6 MB, 16 classes), `coordinate_analysis.json` (205 TH-relative layouts), Hungarian + Procrustes shape matching | **Apache-2.0** (`LICENSE` present). Model weights and coordinate index usable with attribution (`APACHE_2.0_ATTRIBUTION_JawadAhmadKhan04_COC.txt`). Training PNGs & private Google Sheet excluded. | PyTorch 2.15 + Ultralytics 8.4.227 + SciPy 1.18.1 via separate modular adapters; default honest OpenCV detector preserved (`automatic_model_available=False` unless configured or explicitly selected). | **INTEGRATED AND TESTED** |
| `https://github.com/nihatxp/clash-of-clans-vision` | Deploy-zone segmentation architecture (`no_deploy` / `deployable_gap` perimeter concept); permitted 30-frame `nihatxp/clash-of-clans-screen-segmentation-sample` evaluation dataset (`1121x978` COCO/YOLO) | **Purchase-Gated / Custom Paid Licence (`coc-vision-licence`)**. GitHub repo has README/assets only; Hugging Face weights return HTTP 401 purchase required; HF Space weights encrypted (`model.enc`, never bypassed). 30-frame sample permitted for research/evaluation only. | Separated from object detection as `DeployZoneSegmentationAdapter`: loads user-supplied licensed `.onnx` via `COC_DEPLOY_ZONE_MODEL_PATH`, otherwise reports `BLOCKED_BY_LICENCE_PURCHASE_REQUIRED` + provisional 1-tile footprint hull estimate. | **BLOCKED BY LICENCE OR ACCESS** *(Weights)* / **INTEGRATED AND TESTED** *(Boundary & Provisional Hull Adapter)* |
| `https://github.com/neuralrajath/ClashOfClans_YOLOv8_Detection` | Reference training YAML structure only | **NO LICENSE FILE** (all rights reserved) + **No trained weights** (`runs/` gitignored; only base COCO `yolov8n.pt`) + exposes hardcoded Roboflow API key in `download_dataset.py`. | Excluded cleanly; surfaced transparently as unavailable in `get_audited_detector_registry()`. | **NOT SUITABLE** |
| `https://github.com/chiefpansancolt/clash-of-clans-data` | `v0.19.1` structured CoC JSON entities (`32` troops, `18` spells, `9` sieges, `6` heroes, `43` hero equipment, `12` pets, `22` defenses, `8` traps, `25` magic items) | **MIT License** (structured JSON data & TypeScript typings). Supercell binary artwork (`/images/`) intentionally excluded per Fan Content Policy boundary. | Embedded clean image-free JSON snapshot (`backend/app/data/coc_game_data_snapshot.json`, 967.4 KB) wrapped by `CocGameDataRegistry` + `/api/v1/game-data/*` routes + Module 2 & 3 validators. | **INTEGRATED AND TESTED** |
| `https://github.com/scrodden/th18-war-hub` | TH18 strategy meta schema concept | **NO LICENSE FILE**; scrapes third-party links (AllClash, Blueprint CoC, TrophyCoach) into `data/latest.json` via `scripts/update_meta.py`. | No prose, HTML, or scraped URLs copied. Recorded strictly as metadata audit in `external_strategy_references.py` & `/api/v1/game-data/strategy-references`. | **EVALUATED ONLY** *(and **BLOCKED BY LICENCE OR ACCESS** for direct reuse)* |
| `https://github.com/just-anuj/COC_war_attack_predictor` | Problem framing (`attacks_table.csv` schema analysis confirming severe target leakage) | **NO LICENSE FILE**; no serialized `.pkl`/`.joblib` artifact; includes `duration_seconds` post-attack leakage (feature importance `0.556`) and row-level splitting. | Zero upstream files reused. Built 100% original ClashMind Pre-Attack Predictor + Official CoC API client (`coc_api_client.py`, `war_attack_predictor.py`, SQLite ORM). | **EVALUATED ONLY** *(Replaced by original ClashMind implementation — **INTEGRATED AND TESTED**)* |

---

## 2. Empirical Computer Vision Benchmarks (Measured Results)

### 2.1 `JawadAhmadKhan04/COC` YOLOv8s (`coc_base_rec_yolov8s_best.pt`)
- **SHA-256 Verification:** `0173D33066925A82679A6484F65E7F725119CD1B0E2CDB337AD02D66858FA0DC` (`22,608,355` bytes).
- **Trained Classes (16):** `Air Defense`, `Archer Tower`, `Bomb Tower`, `Canon` *(mapped to `cannon`)*, `Clan Castle`, `Eagle`, `Inferno`, `King`, `Mortar`, `Queen`, `Sweeper`, `TH12`, `Warden`, `Wizard Tower`, `Xbow`, `minion` *(heroes/minions filtered out of static building layer)*.
- **Measured CPU Latency on Workspace CoC Screenshots:** Cold start `5006.2 ms`; warm CPU inference `268.3–402.2 ms` across `backend/data/visual_media/session_{2,3,4}` (`44` boxes, mean confidence `0.782`).
- **10-Frame TH18-Era Scouting Sample Benchmark (`nihatxp/clash-of-clans-screen-segmentation-sample`, `1121x978`, IoU ≥ 0.50):**
  - *Raw YOLOv8s (`conf >= 0.25`):* `TP = 143`, `FP = 378`, `FN = 356`, Precision = `0.274`, Recall (all classes) = `0.287`, F1 = `0.280` (heavy `Clan Castle` false positives on TH18 roofs).
  - *With ClashMind Domain Singleton Filter (`TH/CC/Eagle <= 1`) + `conf >= 0.40`:* `TP = 118`, `FP = 81` (`-78.6%` FP reduction), `FN = 381`, **Precision = `0.593` (`+0.319`)**, Recall (all classes) = `0.236`, **Recall (12 supported TH12 building classes) = `0.383`**, **F1 (12 supported classes) = `0.465`**, Mean CPU latency = `911.7 ms`.
- **Operational Guard:** Missing modern TH13–TH18 buildings (Scattershot, Monolith, Spell Tower, Storages) are never hallucinated; every YOLO proposal remains `verification_status="unverified"` until human review on Screen 2 (`ScoutIntelligenceView`).

### 2.2 Hungarian + Procrustes Similar-Base Retrieval (`SimilarBaseProcrustesMatcher`)
- Indexes 205 Apache-2.0 TH-relative base coordinate layouts (`backend/models/coc_base_rec_reference_coords.json`).
- Bipartite assignment (`scipy.optimize.linear_sum_assignment`) followed by orthogonal Procrustes disparity (`scipy.spatial.procrustes`).
- Explicitly enforces `AWAITING_TOWN_HALL_ANCHOR` when no Town Hall is confirmed/mapped and `INSUFFICIENT_DETECTIONS` when fewer than 3 mappable defenses exist. Because source base PNGs are withheld upstream, only coordinate similarity metrics and optional YouTube IDs are returned cleanly without fabricated preview thumbnails.

### 2.3 Deploy-Zone Boundary (`DeployZoneSegmentationAdapter`)
- Explicitly separates deployable perimeter segmentation (`no_deploy`, `deployable_gap`) from building object detection.
- When `COC_DEPLOY_ZONE_MODEL_PATH` is unset (default due to commercial gating on `nihatxp/clash-of-clans-deploy-zone`), returns `license_status="BLOCKED_BY_LICENCE_PURCHASE_REQUIRED"` and provides a deterministic **provisional 1-tile perimeter hull estimate** derived strictly from user-confirmed buildings (`HYPOTHETICAL_SCENARIO` provenance).
- Mocked `onnxruntime.InferenceSession` execution path is verified in unit tests for users supplying legitimately licensed `.onnx` weights.

---

## 3. Game Data & Cross-Module Governance Integration

- **MIT `clash-of-clans-data v0.19.1`:** Powers `CocGameDataRegistry`, Army housing fallback in `compute_army_metrics`, Town Hall Army Camp/Spell limit validation in `VisualStrategyValidator` and `ArmyConfigurationView`, Magic Item cap context in `EconomyAgent`, and `/api/v1/game-data/*` REST endpoints. Noticeably guards `town_hall == 19` honestly (`supported_in_snapshot=False`).
- **Phase 8 Chief Reviewer Provenance Separation (`ChiefReviewerAgent` + `VillageProgressionService`):** `cross_module_inputs["signal_separation"]` strictly segregates:
  1. `statistical_probabilities` (Pre-Attack Predictor status & dataset counts),
  2. `visual_observations` (Audited detector registry & Deploy-Zone status),
  3. `deterministic_game_data` (MIT snapshot version & evaluated strategy reference audits).
  Mode 1 predictions never override OR-Tools deterministic allocations, and missing/gated capabilities surface explicitly in `missing_information` and `unsupported_claims`.
