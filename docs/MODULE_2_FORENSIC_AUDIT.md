# CLASHMIND AI — MODULE 2 FORENSIC AUDIT

**Audit Date:** 2026-12-05  
**Repository:** `clashmind-ai` (branch `develop`, HEAD `e54c260 v4`)  
**Audit Scope:** Read-only forensic inspection of Module 2 (Visual Counterfactual Attack Lab), Scout CV pipeline, six external repositories, MIT GameData integration, War Attack Predictor, and local test/build execution. No project files were modified, deleted, or reset during this audit.

---

## 1. Executive Verdict: Is Module 2 Genuinely Functional?

**Verdict: PARTIALLY IMPLEMENTED IN CODE — NOT RUNTIME-EXECUTABLE OR AUTOMATICALLY AI-POWERED IN THIS WORKSPACE AS-IS.**

1. **In the current workspace environment, Module 2 cannot start or run tests** because:
   - Python dependencies (`pydantic_settings`, `ortools`, `google-genai`, `onnxruntime`, `pytest`, `ultralytics`, `torch`, `torchvision`) are **not installed** in `C:\Users\Dharshan\AppData\Local\Python\pythoncore-3.14-64\python.exe`.
   - Frontend dependencies (`frontend/node_modules`) are **not installed** (`vitest`, `tsc`, and `vite` fail immediately).
   - No `.env` file or `clashmind.db` SQLite database exists in `clashmind-ai/`.
2. **Even when core dependencies are installed, out-of-the-box Module 2 is human-assisted and deterministic, NOT automatic AI building detection:**
   - `COC_DETECTOR_MODEL_PATH` defaults to `""` (`backend/app/core/config.py#L54`), so `build_building_detector()` instantiates `HonestOpenCVScoutDetector`, which returns **at most 16 generic OpenCV HSV/Sobel/contour ROI proposals** (`building_class="unclassified_structure"`, confidence capped at `0.55`). It **cannot** identify Clash of Clans building classes on its own.
   - `GEMINI_API_KEY` defaults to `""` (`backend/app/core/config.py#L40`), so `GeminiStructuredProvider.is_configured()` is `False`. Multimodal Gemini Vision, Tactician LLM enrichment, and Critic LLM enrichment are all inactive in default configuration.
   - `COC_DEPLOY_ZONE_MODEL_PATH` defaults to `""`, so deploy-zone segmentation falls back to a deterministic 1-tile hull around user-confirmed buildings.
   - Bundled Apache-2.0 YOLOv8s weights (`backend/models/coc_base_rec_yolov8s_best.pt`, 22,608,355 bytes, SHA-256 verified) exist on disk, but are **not loaded by default** and **cannot run** without `ultralytics` + `torch` (`backend/requirements-vision.txt`) and `COC_DETECTOR_MODEL_PATH` (or explicit `detector_adapter="coc_base_rec_yolov8s_apache2"`). Even when enabled, they only cover **12 TH12-era building classes** (no Scattershot, Monolith, Spell Tower, Storages, or Hidden Teslas).

---

## 2. Feature-by-Feature Status Table

> **Note on classifications:** Because `pytest`, `vitest`, `tsc`, `vite build`, and FastAPI `TestClient` could not execute in this environment (missing Python/Node packages), **no feature can be certified `WORKING AND TESTED` in this audit session**. Statuses below reflect the exact code implementation and runtime blockers observed.

| Module 2 Feature | Classification | Frontend Path | Backend API & Service | Runtime / Test Evidence & Limitations |
| :--- | :--- | :--- | :--- | :--- |
| **Screenshot upload & session management** | `PARTIALLY WORKING` | `frontend/src/modules/attack-lab/VisualWarRoomView.tsx`, `VisualLabContext.tsx` | `POST /api/v1/visual-lab/sessions`, `POST .../images`, `GET .../media/{asset_id}/file`, `POST .../transform`; `VisualLabService` + `LocalVisualStorage` | Real Pillow + OpenCV binary validation, SHA-256, JPEG/PNG/WEBP storage, and rotate/crop implemented. Blocked from live execution here by missing `pydantic_settings` / `node_modules`. |
| **Video upload & frame extraction** | `PARTIALLY WORKING` | `VisualWarRoomView.tsx`, `VisualLabContext.tsx` | `POST /api/v1/visual-lab/sessions/{id}/videos`, `POST .../videos/process`; `LocalVisualStorage.extract_video_frames` | Real MP4/WebM upload + OpenCV `VideoCapture` frame sampling + 64-bit dHash deduplication implemented. Not runtime-tested here due to missing dependencies. |
| **Live screen capture** | `PARTIALLY WORKING` | `frontend/src/modules/attack-lab/LiveRaidAssistantView.tsx` | `WS /api/v1/visual-lab/sessions/{id}/live` (`backend/app/api/v1/visual_lab.py`), `LiveCalloutEngine` (`backend/app/agents/live_callout_engine.py`) | Real browser `navigator.mediaDevices.getDisplayMedia` + `<canvas>` JPEG frame streaming over WebSocket. Backend only computes dHash scene change + Laplacian sharpness and emits advisory stage text; does **not** detect troops, HP, or live battle state. |
| **Scout detection & manual labelling** | `PARTIALLY WORKING` | `ScoutIntelligenceView.tsx` | `POST /api/v1/visual-lab/sessions/{id}/analyze`, `POST/PATCH/DELETE .../detections`, `POST .../detections/confirm`; `ScoutVisionAgent`, `HonestOpenCVScoutDetector`, `CocBaseRecognitionYoloAdapter` | Default detector is `HonestOpenCVScoutDetector` (16 generic `unclassified_structure` ROIs, no class recognition). Manual click-to-place, relabeling, and confirmation persistence are genuinely implemented in SQLAlchemy (`BaseDetection`, `ConfirmedBaseLayout`). |
| **Threat Intelligence** | `PARTIALLY WORKING` | `ThreatMapView.tsx` | `POST/GET /api/v1/visual-lab/sessions/{id}/threat-map`; `ThreatIntelligenceEngine` (`backend/app/agents/threat_engine.py`) | Strictly filters to `verification_status == "confirmed"` and `building_class != "unclassified_structure"`. Deterministic tile-radius projection (`BUILDING_SPECS`) + grid overlap + CC range guard. Cannot execute tests here. |
| **Army configuration & game-data validation** | `PARTIALLY WORKING` | `ArmyConfigurationView.tsx` | `PUT/GET /api/v1/visual-lab/sessions/{id}/army`, `GET /api/v1/game-data/*`; `CocGameDataRegistry` (`backend/app/domain/coc_game_data.py`) | Genuinely consumes bundled MIT `coc_game_data_snapshot.json` (v0.19.1, 35,872 lines) for housing space and TH limits. Blocked from runtime test here by missing `pydantic_settings`. |
| **Battle Tactician strategy generation** | `PARTIALLY WORKING` | `BattleTacticianView.tsx` | `POST /api/v1/visual-lab/sessions/{id}/strategies/generate`; `BattleTacticianAgent` (`backend/app/agents/battle_tactician.py`) | Deterministic rule-based strategy generator using confirmed detections + army config. Optional Gemini narrative enrichment (`_GeminiTacticalNarrative`) is inactive when `GEMINI_API_KEY` is empty and `google-genai` is missing. |
| **Red Team adversarial review** | `PARTIALLY WORKING` | `RedTeamCriticView.tsx` | `POST /api/v1/visual-lab/sessions/{id}/red-team`; `VisualRedTeamAgent` (`backend/app/agents/visual_red_team_agent.py`) | 100% deterministic geometric/heuristic checks (route vs overlap zones, air vs AD/Sweeper, hypothetical trap zones). No LLM or ML model used. |
| **Critic independent verification** | `PARTIALLY WORKING` | `RedTeamCriticView.tsx` | `POST /api/v1/visual-lab/sessions/{id}/critic`; `VisualCriticAgent` (`backend/app/agents/visual_critic_agent.py`) | Deterministic consistency/contradiction/army-coherence checker; optional Gemini note inactive without `GEMINI_API_KEY` and `google-genai`. |
| **Deterministic strategy validator** | `PARTIALLY WORKING` | `RedTeamCriticView.tsx`, `AttackBlueprintView.tsx` | `POST /api/v1/visual-lab/sessions/{id}/validate`; `VisualStrategyValidator` (`backend/app/agents/visual_validator.py`) | Non-LLM deterministic invariant checker (cross-war isolation, troop/spell housing via `CocGameDataRegistry`, hero/siege availability, coordinate bounds). |
| **Counterfactual scenarios** | `PARTIALLY WORKING` | `CounterfactualLabView.tsx` | `POST /api/v1/visual-lab/sessions/{id}/counterfactuals`; `VisualCounterfactualEngine` (`backend/app/agents/visual_counterfactual_engine.py`) | Deterministic geometric/army perturbation across 8 scenario types (`entry_blocked`, `troop_unavailable`, etc.). Does not simulate real CoC battle physics. |
| **Annotated Attack Blueprint** | `PARTIALLY WORKING` | `AttackBlueprintView.tsx` | `POST/GET /api/v1/visual-lab/sessions/{id}/blueprint`; `AttackBlueprintBuilder` (`backend/app/agents/blueprint_builder.py`) | Deterministic layer assembler combining detections, threat coverage, strategy routes, red-team indicators, and provisional 1-tile no-deploy hull. |
| **Live Raid Callouts** | `PARTIALLY WORKING` | `LiveRaidAssistantView.tsx` | `WS /api/v1/visual-lab/sessions/{id}/live`; `LiveCalloutEngine` | Purely OpenCV dHash + Laplacian sharpness + sequential cursor over pre-computed `deployment_stages_json`. No live troop/building/destruction recognition; explicitly emits uncertainty when blurry or unchanged. |

---

## 3. Exact Scout Pipeline Explanation

Tracing the complete path from upload to human correction:

1. **Screenshot upload:**
   - Frontend: `VisualWarRoomView.tsx` calls `uploadScreenshot(file)` in `VisualLabContext.tsx` (12 MB client-side guard).
   - Backend endpoint: `POST /api/v1/visual-lab/sessions/{session_id}/images` (`backend/app/api/v1/visual_lab.py#L98-L115`) -> `VisualLabService.upload_screenshot()` (`backend/app/services/visual_lab_service.py#L662-L712`).
2. **Image storage and retrieval:**
   - `LocalVisualStorage.save_screenshot()` (`backend/app/vision/storage.py#L157-L229`) validates non-empty bytes, size `<= 12 MB`, Pillow image verification (`PNG`, `JPEG`, `WEBP`), OpenCV `cv2.imdecode`, dimension bounds (`120..8192`), computes Laplacian sharpness/brightness/contrast, and writes to `backend/data/visual_media/session_{id}/{uuid}.{ext}` (path-traversal guarded).
   - Persisted in SQLite table `uploaded_media_assets` (`UploadedMediaAsset`). Served back via `GET /api/v1/visual-lab/sessions/{session_id}/media/{asset_id}/file`.
3. **Scout Analysis button:**
   - Frontend: `VisualWarRoomView.tsx#L335,L449` calls `analyzeVisual(true)` (`detectorAdapter="auto"`). `ScoutIntelligenceView.tsx#L109,L118` also exposes `Re-run OpenCV Proposals` (`opencv_honest`) and, only if `yoloAdapter?.available` is true, `Run Apache-2.0 YOLOv8s (TH12)`.
4. **Backend endpoint and service:**
   - `POST /api/v1/visual-lab/sessions/{session_id}/analyze` (`visual_lab.py#L222-L234`) -> `VisualLabService.analyze_visual_input()` (`visual_lab_service.py#L940-L1137`).
   - Resolves detector via `_resolve_detector_for_request(payload.detector_adapter)` (`auto` uses `self.detector` from `build_building_detector()`).
5. **Actual image-processing/detection implementation:**
   - **What algorithm actually runs by default?** `HonestOpenCVScoutDetector.detect()` (`backend/app/vision/detector.py#L145-L281`):
     - Resizes image to `inference_max_dimension` (1280px).
     - Converts to HSV and LAB, applies CLAHE to L-channel, masks out green grass (`H 26..86`, `S >= 42`, `V 55..220`), computes Sobel gradient magnitude + Canny edges (`65, 160`), applies morphological OPEN (`7x7` ellipse) and CLOSE (`3x3` ellipse), finds external contours, splits oversized clusters via `cv2.distanceTransform`, filters by area (`0.00055..0.035 * img_area`), aspect ratio (`0.38..2.6`), and excludes HUD border zones.
     - Applies `suppress_duplicate_detections()` (IoU `>= 0.45` or center distance `<= 0.035`) and truncates to `max_proposals` (default **16** in `HonestOpenCVScoutDetector.detect`, up to 24 in `AnalyzeVisualRequest`).
   - **Is it OpenCV, YOLO, another trained model, or Gemini vision?**
     - Default runtime: **OpenCV ROI/contour/colour/gradient analysis only**.
     - Gemini Vision (`ScoutVisionAgent.analyze_image` step 2): only runs if `GEMINI_API_KEY` is non-empty AND `google-genai` is installed (both absent here).
     - YOLOv8s (`CocBaseRecognitionYoloAdapter`): only runs if `COC_DETECTOR_MODEL_PATH` is set (or `detector_adapter="coc_base_rec_yolov8s_apache2"`) AND `ultralytics` + `torch` are installed (absent here).
   - **Which exact model weights are loaded?**
     - Default runtime: **None**.
     - On disk (unused by default): `backend/models/coc_base_rec_yolov8s_best.pt` (YOLOv8s, 22,608,355 bytes, SHA-256 `0173D33066925A82679A6484F65E7F725119CD1B0E2CDB337AD02D66858FA0DC`).
   - **Which building classes can it identify?**
     - Default `HonestOpenCVScoutDetector`: **0 building classes** — every proposal is `building_class="unclassified_structure"`, `label="Unclassified Salient ROI"`.
     - Optional `CocBaseRecognitionYoloAdapter` (when enabled + `ultralytics` installed): **12 TH12-era classes** (`air_defense`, `archer_tower`, `bomb_tower`, `cannon`, `clan_castle`, `eagle_artillery`, `inferno_tower`, `mortar`, `air_sweeper`, `town_hall`, `wizard_tower`, `x_bow`). Lacks Scattershot, Monolith, Spell Tower, Storages, Hidden Tesla, Builder's Hut, and Walls.
   - **Does it return class labels, bounding boxes, confidence scores, and normalized coordinates?**
     - Yes: `bbox_x`, `bbox_y`, `bbox_w`, `bbox_h`, `center_x`, `center_y` normalized to `[0, 1]`, plus `confidence` (capped at `0.55` for OpenCV ROI proposals), `building_class`, `label`, `detection_source`, `verification_status`, `observation_status`.
   - **Are the 16 ROI proposals generic regions or verified building detections?**
     - **Generic unlabeled structural ROI proposals** (`detection_source="opencv_roi_proposal"`, `verification_status="needs_classification"`, `observation_status="UNCERTAIN"`). They are **not** verified building detections.
6. **Detection records saved to the database:**
   - **Where are detections stored?** SQLite table `base_detections` (`BaseDetection` in `backend/app/models/visual_lab.py`), with confirmed snapshots in `confirmed_base_layouts` (`ConfirmedBaseLayout`) and Scout summaries in `scout_report_snapshots` (`ScoutReportSnapshot`).
   - Prior unconfirmed automatic detections (`is_manual_override == False` and `verification_status != "confirmed"`) are replaced on re-analysis; manual/confirmed detections are preserved.
7. **Frontend display and human correction:**
   - **Can a user correct a building label and persist that correction?** Yes. `ScoutIntelligenceView.tsx` renders bounding boxes on `BattleMapCanvas` and allows selecting a detection, changing `building_class`/`label`/`observation_status`/`estimated_level`/`notes` (`PATCH /api/v1/visual-lab/sessions/{id}/detections/{det_id}` -> `VisualLabService.update_detection`), click-to-place manual detections (`POST .../detections`), deleting (`DELETE .../detections/{det_id}`), and locking a layout snapshot (`POST .../detections/confirm`).
   - **Does Threat Intelligence consume confirmed detections or merely image regions?**
     - **Strictly confirmed detections.** `ThreatIntelligenceEngine.build_threat_map()` (`backend/app/agents/threat_engine.py#L40-L44`) explicitly filters:
       `if d.verification_status == "confirmed" and d.building_class != "unclassified_structure"`.
       Unverified proposals and `unclassified_structure` ROIs are excluded from defensive coverage and reported in `missing_information`.

---

## 4. Actual Output from the Screenshot Test

**Live End-to-End Screenshot-to-Scout Test Status: COULD NOT EXECUTE (ENVIRONMENT DEPENDENCY BLOCKER).**

- Attempted to import `app.main` using the installed Python interpreter (`C:\Users\Dharshan\AppData\Local\Python\pythoncore-3.14-64\python.exe`, Python 3.14.3):
  ```text
  ModuleNotFoundError: No module named 'pydantic_settings'
  ```
- Dependency check across `backend/requirements.txt` and `backend/requirements-vision.txt`:
  - **Installed:** `cv2` (5.0.0.93), `PIL` (12.3.0), `fastapi` (0.141.1), `sqlalchemy` (2.0.52), `scikit-learn` (1.9.1), `scipy` (1.18.1), `joblib` (1.6.0), `numpy` (2.5.3), `httpx` (0.28.1), `uvicorn` (0.52.4).
  - **Missing:** `pydantic_settings`, `ortools`, `google.genai`, `onnxruntime`, `ultralytics`, `torch`, `pytest`.
- Frontend `node_modules` is absent (`Test-Path clashmind-ai\frontend\node_modules` -> `False`), so the frontend UI could not be started or tested.
- Additionally, no Clash of Clans base screenshot fixture is present in `clashmind-ai/` (only agent portrait/emblem PNGs in `frontend/public/assets/`).
- Per audit rules, **no synthetic test was substituted** and **no packages were installed**.

---

## 5. Six-Repository Integration Table

| Repository | Status | Local Path & Version/Commit | Imported / Called by ClashMind? | Weights / Datasets Present & Loaded at Runtime? | Consuming Module & Test Evidence | License / Access Restrictions |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1. `JawadAhmadKhan04/COC` | `INTEGRATED BUT NOT RUNTIME-VERIFIED` | Not cloned as git repo. Bundled artifacts in `backend/models/`: `coc_base_rec_yolov8s_best.pt`, `coc_base_rec_yolov8s_best.sha256`, `coc_base_rec_reference_coords.json`, `APACHE_2.0_ATTRIBUTION_JawadAhmadKhan04_COC.txt` | **Yes:** `backend/app/vision/coc_yolov8_adapter.py` (`CocBaseRecognitionYoloAdapter`) and `backend/app/vision/similar_base_matcher.py` (`SimilarBaseProcrustesMatcher`) | Weights (22.6 MB, SHA-256 verified) & 205-layout coordinate JSON are present. **Not loaded at runtime by default** (`COC_DETECTOR_MODEL_PATH=""`, `ultralytics`/`torch` missing). `SimilarBaseProcrustesMatcher` uses `scipy` (installed). | Module 2 Scout (`analyze`) & Similar Base Search (`GET .../similar-bases`). Tests exist in `backend/tests/test_external_integrations.py` (not run due to missing `pytest`/`pydantic_settings`). | **Apache-2.0**. Original base PNGs not distributed upstream; TH12-era 12-class limit. |
| 2. `nihatxp/clash-of-clans-vision` | `BLOCKED BY ACCESS / LICENCE / CREDENTIALS` | Not cloned. Boundary adapter at `backend/app/vision/deploy_zone_adapter.py` | `DeployZoneSegmentationAdapter` is called by `VisualLabService` (`get_capabilities`, `generate_blueprint`). | **No weights present.** Official `nihatxp/clash-of-clans-deploy-zone` ONNX/PyTorch weights are purchase-gated (HTTP 401); HF Space weights (`model.enc`) are encrypted. Falls back to deterministic 1-tile hull. | Module 2 Blueprint & Capabilities (`test_external_integrations.py`, not run). | **Custom Paid/Gated (`coc-vision-licence`)**. Commercial purchase required. |
| 3. `neuralrajath/ClashOfClans_YOLOv8_Detection` | `NOT SUITABLE` | Not cloned. Audited in `backend/app/vision/coc_yolov8_adapter.py#L242-L250` | **No** (listed as `available: False, mode: "not_suitable"` in `get_audited_detector_registry()`). | **No.** Upstream repo lacked trained `runs/.../best.pt` (only base COCO `yolov8n.pt` committed). | Excluded from runtime. | **NONE_DECLARED** (no LICENSE file; dataset API key exposed upstream). |
| 4. `chiefpansancolt/clash-of-clans-data` | `INTEGRATED BUT NOT RUNTIME-VERIFIED` | Snapshot at `backend/app/data/coc_game_data_snapshot.json` (v0.19.1, 35,872 lines, retrieved `2026-12-05`) | **Yes:** `backend/app/domain/coc_game_data.py` (`CocGameDataRegistry`) called by `compute_army_metrics`, `VisualStrategyValidator`, and `backend/app/api/v1/game_data.py`. | **Yes:** JSON data is present and parsed in Python. Artwork paths stripped. Runtime API tests blocked by missing `pydantic_settings`/`pytest`. | Module 2 Army Config (`ArmyConfigurationView.tsx#L371`), Validator, and `/api/v1/game-data/*`. | **MIT** (Copyright 2026 Christopher Pezza). Supercell artwork excluded per Fan Content Policy. |
| 5. `scrodden/th18-war-hub` | `BLOCKED BY ACCESS / LICENCE / CREDENTIALS` | Not cloned. Provenance record in `backend/app/domain/external_strategy_references.py` | **No** strategy data or HTML prose imported. Only metadata audit record returned by `get_external_strategy_reference_audits()`. | **No.** | Metadata only (`test_external_integrations.py`, not run). | **No LICENSE file**; scrapes third-party sites (AllClash, Blueprint CoC, TrophyCoach); TH18-only static HTML. |
| 6. `just-anuj/COC_war_attack_predictor` | `NOT PRESENT` | Not present anywhere in workspace. | **No.** | **No.** | ClashMind implements an original `PreAttackPredictorEngine` (`backend/app/ml/war_attack_predictor.py`). | N/A (not present). |

### MIT GameData Reference Inspection (`ArmyConfigurationView.tsx`)
- **UI Location:** `frontend/src/modules/attack-lab/ArmyConfigurationView.tsx#L369-L374` displays `MIT GameData ({thLimits.source_version}) TH{thLimits.town_hall}: Max Army Camp ... · Max Spell Cap ... · Max Siege ...`.
- **Exact Source:** `https://github.com/chiefpansancolt/clash-of-clans-data` v0.19.1 (MIT), snapshotted into `backend/app/data/coc_game_data_snapshot.json`.
- **Genuinely Consumed?** **Yes.** `CocGameDataRegistry` parses the JSON snapshot and is genuinely called by:
  1. `GET /api/v1/game-data/town-halls/{town_hall}/limits` (consumed by `ArmyConfigurationView.tsx`).
  2. `compute_army_metrics()` in `backend/app/agents/battle_tactician.py#L28-L65` (housing space & TH unlock validation).
  3. `VisualStrategyValidator.validate()` in `backend/app/agents/visual_validator.py#L90-L94`.

---

## 6. Model / Dataset / Weights Inventory

| Artifact Path | Size / Scale | Integrity / Format | Used at Runtime? | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `backend/models/coc_base_rec_yolov8s_best.pt` | 22,608,355 bytes | PyTorch YOLOv8s `.pt`; SHA-256 matches `coc_base_rec_yolov8s_best.sha256` | **No (by default)** | Requires `COC_DETECTOR_MODEL_PATH` + `ultralytics` + `torch`. 12 TH12-era classes only. |
| `backend/models/coc_base_rec_reference_coords.json` | 205 base layouts | Valid JSON (`id_0`..`id_14` TH-relative coords) | **Yes (on demand)** | Used by `SimilarBaseProcrustesMatcher` via `GET .../similar-bases`. |
| `backend/app/data/coc_game_data_snapshot.json` | 35,872 lines | Valid JSON (v0.19.1, TH1–TH18) | **Yes** | Used by `CocGameDataRegistry` for army housing/TH limits. |
| `backend/models/predictor/` (War Predictor `.joblib`) | **Does not exist** | N/A | **No** | No pre-trained War Attack Predictor model or historical dataset is bundled in the repo. |
| Deploy-Zone ONNX model (`COC_DEPLOY_ZONE_MODEL_PATH`) | **Does not exist** | N/A | **No** | Purchase-gated upstream (`nihatxp/clash-of-clans-deploy-zone`). |

---

## 7. API and Database Evidence

- **Module 2 API Router:** `backend/app/api/v1/visual_lab.py` (prefix `/api/v1/visual-lab`) exposes 25+ endpoints covering capabilities, sessions, image/video upload, transform, frame extraction, `/analyze`, detections CRUD + `/confirm`, `/threat-map`, `/army`, `/strategies/generate`, `/orchestrate`, `/red-team`, `/critic`, `/validate`, `/counterfactuals`, `/blueprint`, `/similar-bases`, `/scout-report`, and WebSocket `/live`.
- **Module 2 Database Models:** `backend/app/models/visual_lab.py` defines SQLAlchemy ORM tables (`VisualSession`, `UploadedMediaAsset`, `ExtractedVideoFrame`, `BaseDetection`, `ConfirmedBaseLayout`, `ScoutReportSnapshot`, `ThreatMapSnapshot`, `ArmyConfiguration`, `TacticalStrategy`, `VisualRedTeamFinding`, `VisualCriticReview`, `VisualValidationReport`, `VisualCounterfactualScenario`, `AttackBlueprint`, `VisualOrchestrationRun`, `LiveCalloutEvent`).
- **War Attack Predictor (`Module 1 Extension`):**
  - **Code:** `backend/app/ml/war_attack_predictor.py`, `backend/app/services/war_predictor_service.py`, `backend/app/api/v1/war_predictor.py` (`/api/v1/war-predictor/*`), `backend/app/models/war_predictor.py`.
  - **Historical data & saved model:** **0 rows / no database / no saved `.joblib` model** exist in the workspace. Training requires ingesting `>= 30` verified attack records across `>= 3` distinct wars (via CoC API `/currentwar` with `CLASH_OF_CLANS_API_TOKEN` or `POST /ingest/verified-records`).
  - **Leakage check:** `POST_ATTACK_FORBIDDEN_FEATURES = ("stars", "destruction_pct", "duration_seconds", "is_three_star")` are excluded from `PRE_ATTACK_FEATURE_NAMES` (16 pre-attack features). Evaluation uses `StratifiedGroupKFold` grouped by `war_key` with out-of-fold empirical Bayes player rates.
  - **Mode 2 (In-Attack Live Predictor):** Explicitly returns `NOT_IMPLEMENTED`.
  - **Accuracy:** No accuracy is reported because no real historical dataset or trained model exists in the workspace.

---

## 8. Test Commands and Results

| Check | Command Run | Exit / Result | Root Cause |
| :--- | :--- | :--- | :--- |
| **Python App Import** | `python.exe -c "import app.main"` | **FAILED** (`ModuleNotFoundError: No module named 'pydantic_settings'`) | Backend pip dependencies (`requirements.txt`) not installed in Python 3.14.3. |
| **Backend Tests (`pytest`)** | Not runnable (`pytest` missing in `pip list`) | **BLOCKED** | `pytest`, `pydantic-settings`, `ortools`, `google-genai`, `onnxruntime` not installed. |
| **Frontend Tests (`vitest`)** | `npm test -- --run` (in `clashmind-ai/frontend`) | **FAILED** (`'vitest' is not recognized`) | `frontend/node_modules` not installed. |
| **TypeScript Check (`tsc`)** | `npx tsc --noEmit` (in `clashmind-ai/frontend`) | **FAILED** (`403 Forbidden` from npm registry) | `frontend/node_modules` not installed; offline/sandboxed npm blocked. |
| **Production Build (`vite build`)** | `npm run build` (in `clashmind-ai/frontend`) | **FAILED** (`'tsc' is not recognized`) | `frontend/node_modules` not installed. |
| **Live Screenshot-to-Scout** | Blocked by `app.main` import failure | **BLOCKED** | Backend cannot start without `requirements.txt` installed; no `.env` or base screenshot fixture present. |

---

## 9. Critical Blockers Ranked by Priority

1. **[P0 — Environment] Missing Backend & Frontend Dependencies:** `backend/requirements.txt` packages (`pydantic-settings`, `ortools`, `google-genai`, `onnxruntime`, `pytest`) and `frontend/node_modules` are not installed, preventing app startup, builds, and all automated tests.
2. **[P0 — Vision Capability] No Automatic Multi-TH Building Detector Active by Default:** `HonestOpenCVScoutDetector` only proposes 16 generic `unclassified_structure` ROIs. Bundled YOLOv8s weights (`coc_base_rec_yolov8s_best.pt`) are disabled by default (`COC_DETECTOR_MODEL_PATH=""`), lack `ultralytics`/`torch` in `requirements.txt`, and only cover 12 TH12-era classes.
3. **[P1 — Credentials] Missing Optional AI & CoC API Keys:** `GEMINI_API_KEY` and `CLASH_OF_CLANS_API_TOKEN` are empty, leaving Gemini Multimodal Vision, LLM narrative enrichment, and live CoC API war ingestion inactive.
4. **[P1 — War Predictor Data] No Historical War Dataset or Trained Model:** `backend/models/predictor/` does not exist; War Attack Predictor cannot predict until `>= 30` verified war attacks across `>= 3` wars are ingested and trained.
5. **[P2 — Licensed Segmentation] Deploy-Zone ONNX Weights Blocked:** `nihatxp/clash-of-clans-deploy-zone` weights require commercial purchase; only provisional 1-tile hulls are available.

---

## 10. Exact Next Implementation Steps (Dependency Order)

1. **Install core runtime & test dependencies:** Create a Python venv and install `backend/requirements.txt`; run `npm install` in `frontend/`.
2. **Verify baseline tests & build:** Run `pytest` in `backend/` and `npm test -- --run`, `npx tsc --noEmit`, `npm run build` in `frontend/` to establish a verified runtime baseline.
3. **Run live Screenshot-to-Scout verification:** Start backend + frontend, upload a real Clash of Clans base screenshot, and verify `POST /analyze`, `BaseDetection` persistence, manual labeling, and `ThreatMapSnapshot` generation.
4. **Enable optional vision/AI as needed:**
   - Install `backend/requirements-vision.txt` and set `COC_DETECTOR_MODEL_PATH=models/coc_base_rec_yolov8s_best.pt` for TH12-era 12-class YOLOv8s proposals (or train/supply a multi-TH13–18 detector).
   - Configure `GEMINI_API_KEY` in `.env` for multimodal Scout Vision and LLM tactical/critic enrichment.
   - Configure `CLASH_OF_CLANS_API_TOKEN` in `.env` and ingest `>= 30` war attacks across `>= 3` wars before training the Mode 1 War Attack Predictor.

---

## 11. Final Truth Summary

- **What works today (in code, pending dependency installation):** Full Module 2 FastAPI + SQLite + React architecture, image/video upload & dHash deduplication, manual detection placement/editing/confirmation, deterministic Threat Map, MIT `clash-of-clans-data` v0.19.1 housing/TH validation, deterministic Tactician/Red Team/Critic/Validator/Counterfactual/Blueprint engines, Hungarian+Procrustes similar-base matcher, and pre-attack ML pipeline with anti-leakage guards.
- **What only looks implemented in the UI:** Automatic building recognition out of the box (without `GEMINI_API_KEY` or `COC_DETECTOR_MODEL_PATH` + `ultralytics`, "Run Scout Analysis" only draws generic OpenCV ROI boxes labeled `Unclassified Salient ROI`), Live Raid Assistant troop/battle awareness (it only checks frame sharpness/dHash and steps through pre-planned stages), and Deploy-Zone pixel segmentation (falls back to a 1-tile buffer).
- **What is genuinely AI-powered:** `ScoutVisionAgent` multimodal vision, `BattleTacticianAgent` narrative enrichment, and `VisualCriticAgent` observation **only when `GEMINI_API_KEY` is configured**; `CocBaseRecognitionYoloAdapter` (12 TH12 classes) **only when `COC_DETECTOR_MODEL_PATH` + `ultralytics`/`torch` are configured**; and `PreAttackPredictorEngine` **only after ingesting >= 30 attacks and training**. None of these are active in the current default workspace.
- **What is deterministic or human-assisted:** OpenCV ROI proposal (`HonestOpenCVScoutDetector`), human building labeling & confirmation (`ScoutIntelligenceView`), `ThreatIntelligenceEngine`, `VisualRedTeamAgent`, `VisualStrategyValidator`, `VisualCounterfactualEngine`, `AttackBlueprintBuilder`, `LiveCalloutEngine`, `SimilarBaseProcrustesMatcher`, and `CocGameDataRegistry`.
- **What requires credentials, datasets, weights, or manual approval:**
  - **Credentials:** `GEMINI_API_KEY` (Gemini Vision/LLM), `CLASH_OF_CLANS_API_TOKEN` (official CoC API war ingestion).
  - **Weights:** `ultralytics`+`torch` for bundled `coc_base_rec_yolov8s_best.pt` (TH12-only); commercial license for `nihatxp/clash-of-clans-deploy-zone` ONNX weights; new labeled dataset/weights for TH13–18 building detection.
  - **Datasets:** `>= 30` verified war attack records across `>= 3` wars for War Attack Predictor training.
  - **Manual approval:** Human confirmation of all Scout detections on Screen 2 before Threat Map / Strategy grounding.
