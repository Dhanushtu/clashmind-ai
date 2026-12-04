# Module 2 Final QA & Verification Report — Visual Counterfactual Attack Lab

**Date:** 2026-12-05  
**Scope:** End-to-end audit, defect resolution, automated verification, and honest status classification for ClashMind AI Module 2 (and Module 1 regression).

---

## 1. Executive Summary & Feature Status Matrix

| Area / Feature | Status | Notes & Evidence |
|---|---|---|
| Visual Session Management (`POST/GET /visual-lab/sessions`) | **VERIFIED WORKING** | War-scoped & cross-war target isolation verified in backend pytest and UI. |
| Screenshot Upload, Validation & Retrieval (`PNG/JPG/WEBP`) | **VERIFIED WORKING** | Pillow + OpenCV binary verification rejects spoofed payloads and `<120px` images; exact bytes served via `/media/{asset_id}/file` (tested with real TH13 Clash of Clans screenshot `7cf62f95d032486e8b8ddd255e7f7308.jpg`). |
| Image Transform (Rotate & Crop preserving original) | **VERIFIED WORKING** | Creates transformed PNG working copy, marks active, keeps original media asset untouched. |
| OpenCV Structural ROI Proposer (`HonestOpenCVScoutDetector`) | **VERIFIED WORKING** | Extracts bounded `[0..1]` `unclassified_structure` ROIs on synthetic and real TH13 screenshots without fabricating building classes. |
| Multimodal Vision AI (`GeminiStructuredProvider` + `ScoutVisionAgent`) | **MOCKED TEST ONLY** / **BLOCKED** (live API) | `GEMINI_API_KEY` is not configured in the workspace (`deterministic_baseline` active). Multimodal image-part dispatch, JSON validation, API error, and timeout fallback verified via deterministic test doubles; live external Gemini Vision call **BLOCKED** (no API key). |
| Pre-trained ONNX Clash of Clans Classifier (`ConfiguredOpenCVDnnDetector`) | **BLOCKED** | `COC_DETECTOR_MODEL_PATH` is empty; no licensed multi-TH CoC object-detection weights are bundled. Human-assisted CV pipeline handles classification honestly. |
| Detection Editing, Confirmation & `user_confirmed_layouts` | **VERIFIED WORKING** | Supports manual click-to-place, class/label/level/observation-status edits, bounded coordinate nudging, and immutable confirmation snapshots. |
| Threat Map Generation (`ThreatIntelligenceEngine`) | **VERIFIED WORKING** | Computes tile-projected defense coverage (`coc_home_village_2026.1`), overlaps, 8 ranked perimeter entry sectors, and withholds CC trigger radius until CC is confirmed. |
| Army Configuration & Housing Validation | **VERIFIED WORKING** | Persists troops, heroes/equipment, spells, sieges, and offensive CC troops; computes housing space and flags unrecognized units; `VisualStrategyValidator` blocks over-capacity plans. |
| Battle Tactician, Red Team, Critic & Deterministic Validator | **VERIFIED WORKING** | Competing plans bounded by supplied inventory; Red Team never emits `CONFIRMED_TRAP` on static images; Critic checks contradictions; deterministic validator enforces hard constraints. LLM enrichment paths are **MOCKED TEST ONLY**. |
| Counterfactual Lab (All 8 Scenarios) | **VERIFIED WORKING** | Non-mutating baseline diffs across all 8 perturbations without fabricated star/destruction predictions. |
| Interactive Attack Blueprint & JSON Export | **VERIFIED WORKING** | Toggleable SVG/image overlays, stage stepper, evidence inspector, and JSON export persisted to `attack_blueprints`. |
| Video Upload, Frame Extraction & dHash Deduplication | **VERIFIED WORKING** | Tested on generated MP4 (`mp4v`), rejects corrupt containers (`422`), extracts timestamped frames, marks near-duplicates via dHash, serves frame JPEGs, and links multi-frame Scout detections. |
| Live Screen Sharing & WebSocket Callouts (`/live`) | **PARTIALLY WORKING** | Backend WebSocket handler, dHash transitions, blur warnings, and frontend denial/teardown tests verified (`MOCKED TEST ONLY` for browser `getDisplayMedia` + `MockWebSocket` in Vitest; real OS screen-sharing capture requires manual desktop browser verification). |
| SQLite Persistence Across App Restarts | **VERIFIED WORKING** | Full real-TH13 E2E session verified across two separate SQLite engine + FastAPI `TestClient` lifecycles. |

---

## 2. Test Commands & Observed Results

| Suite | Command | Result |
|---|---|---|
| Backend Pytest (Module 1 + Module 2 + Vercel) | `cd backend; .\.venv\Scripts\python.exe -m pytest -v` | **40 passed in 8.94s** (exit code `0`) |
| TypeScript Type Check | `cd frontend; .\node_modules\.bin\tsc.cmd --noEmit` | **Passed** (exit code `0`, 0 diagnostics) |
| Frontend Vitest | `cd frontend; npm.cmd test` | **3 test files passed, 14 tests passed in 16.01s** (exit code `0`) |
| Production Frontend Build | `cd frontend; npm.cmd run build` | **Built cleanly in 29.40s** (exit code `0`) |

---

## 3. Defects Discovered & Fixed in Phase A

### Backend Defects Fixed
1. **Video upload did not update `session.active_media_id` or deactivate prior videos** (`backend/app/services/visual_lab_service.py` — `upload_video`): Switching from screenshot to video left `active_media_id` pointing at the prior image. Fixed so uploading a video deactivates prior active video entries and sets `session.active_media_id = asset.id`.
2. **Reclassifying a detection with an empty label kept stale `"Unclassified Salient ROI"` text** (`backend/app/services/visual_lab_service.py` — `update_detection`): When `building_class` changed and `label` was whitespace/empty, the old label remained. Fixed to reset `det.label` to the formatted `building_class` title.
3. **Confirming detections left `observation_status` stale in DB, missed updating `ScoutReportSnapshot`, and allowed 0-building snapshots** (`backend/app/services/visual_lab_service.py` — `confirm_detections`): Now updates `d.observation_status = "CONFIRMED"`, saves a refreshed `ScoutReportSnapshot`, and raises `422 DomainValidationError` if zero classified detections are eligible.
4. **Unavailable heroes included in `deployment_stages[2]["units"]` & strategy revision ping-pong** (`backend/app/agents/battle_tactician.py`): Filtered `deployment_stages[2]["units"]` to `active_heroes` (`available != False`), prevented `revise_strategy_from_feedback` from ping-ponging back to the same two entry zones across revisions, and updated revised Stage 1 action + mid-push spell targets to match the revised entry vector.
5. **Duplicate troop/spell names & non-positive spell quantity gaps in Validator** (`backend/app/agents/visual_validator.py`): Aggregated duplicate troop/spell entries consistently with `compute_army_metrics` and added explicit `qty <= 0` error check on recommended spells.
6. **Unhandled exception resilience in Live WebSocket loop** (`backend/app/api/v1/visual_lab.py`): Added graceful `error` frame + clean close handling on unexpected runtime exceptions inside `live_screen_share_ws`.

### Frontend Defects Fixed
1. **Stale closure on unexpected WebSocket disconnect in Live Raid Assistant** (`frontend/src/modules/attack-lab/LiveRaidAssistantView.tsx`): `ws.onclose` captured `isSharing` as `false` from `startSharing()`, preventing cleanup of `MediaStream` and timer when the socket dropped unexpectedly. Fixed with `isSharingRef`.
2. **Army Configuration leaked previous session state & hid Clan Castle/Siege quantity/warnings** (`frontend/src/modules/attack-lab/ArmyConfigurationView.tsx`): Switching to a new session with `army_config = null` retained the prior session's troops/notes; `clan_castle_troops` was hardcoded `[]`; siege `quantity` and `unknown_unit_warnings` had no UI; and `handleSave` could produce unhandled rejections. Fixed all four and added live draft troop/spell housing indicators.
3. **Incomplete Detection Inspector & edge nudge overflow** (`frontend/src/modules/attack-lab/ScoutIntelligenceView.tsx`): Added controls for `label`, `observation_status`, and `estimated_level`; clamped Right/Down coordinate nudges against `1 - bbox_w` / `1 - bbox_h` so nudges near edges cannot trigger `422` bounds errors; reset `selectedId` on session change.
4. **Redundant double fetch on session selection & unhandled promise rejections** (`frontend/src/modules/attack-lab/VisualLabContext.tsx`, `VisualWarRoomView.tsx`, `CounterfactualLabView.tsx`, `BattleTacticianView.tsx`, `RedTeamCriticView.tsx`, `VisualLabHeader.tsx`): Removed `activeSessionId` from `refreshSessions` dependency array using `activeSessionIdRef`, added client-side `sampleFps`/`maxFrames` bounds validation, and caught `withBusy` rejections cleanly at UI event handlers.
5. **Blueprint strategy mismatch & video frame selection consistency** (`frontend/src/modules/attack-lab/AttackBlueprintView.tsx`, `ThreatMapView.tsx`): Added explicit warning banner + one-click re-render button when `latest_blueprint.strategy_id !== selectedStrategyId`, and aligned extracted-frame fallback to prefer non-duplicate frames.

---

## 4. End-to-End Verification Details (Step A4 & A5)

- **Real Base Screenshot E2E (`test_real_th13_screenshot_end_to_end_and_reopen_persistence`):**
  - Uploaded the real TH13 Clash of Clans screenshot (`7cf62f95d032486e8b8ddd255e7f7308.jpg`), verified exact binary retrieval, ran OpenCV Scout analysis (`>= 8` bounded ROIs), corrected/confirmed core defenses (TH13, CC, Eagle, Scattershots, Infernos, Air Defense), generated Threat Map (`cc_range.available == True`), saved 300-housing / 11-spell Army + CC troops, generated 3 strategies, ran Red Team + Critic + Deterministic Validator + Counterfactual + Annotated Blueprint, disposed the SQLite engine & FastAPI app, and verified all persisted outputs upon reopen.
- **Video & Live WebSocket Verification (`test_video_frame_extraction_dedup_and_websocket_live_callouts` & `test_video_invalid_input_frame_analysis_and_ai_fallback_guards`):**
  - Verified invalid MP4 rejection (`422`), MP4 upload updating `active_media_id`, OpenCV frame extraction with monotonic timestamps and dHash duplicate detection, JPEG frame download, multi-frame Scout detection persistence, WebSocket `session_ready` / `select_strategy` / `callout` / `frame_error` / `stop` messages.

---

## 5. Remaining Blockers & Manual Checks Required

1. **Live Multimodal Gemini Vision API (`BLOCKED` — external credentials missing):** `GEMINI_API_KEY` is not present in `.env` or environment variables. Live API behavior against Google Gemini models remains **UNVERIFIED** in this environment; all Gemini tests used explicit deterministic test doubles.
2. **Automatic CoC Object-Detection Model (`BLOCKED` — weights absent):** `COC_DETECTOR_MODEL_PATH` is unset because no validated multi-TH open-licensed CoC weights exist in the repo.
3. **Interactive Browser `getDisplayMedia` Screen Capture (`PARTIALLY WORKING`):** Headless jsdom cannot grant real OS display capture; WebSocket + stream teardown was verified with mocked browser APIs. Manual verification in desktop Chrome/Edge on Screen 9 is recommended.
4. **Module 1 Regression Confirmation:** All Module 1 backend (`test_api_integration.py`, `test_audit_verification.py`, `test_health_and_db.py`, `test_intelligence_service.py`, `test_optimizer_corrections.py`, `test_optimizer_engine.py`, `test_players_targets_assessments.py`) and frontend (`WarRoom.test.tsx`) tests passed after the final Phase A edits.
