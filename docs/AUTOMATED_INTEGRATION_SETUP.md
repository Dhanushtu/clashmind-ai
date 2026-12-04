# Automated Integration & Deployment Setup Guide

This guide documents environment variables, optional computer-vision dependencies, model weight integrity checks, and database migrations for ClashMind AI.

---

## 1. Python Environments (Vercel Serverless vs Local Full Vision)

1. **Core & ML Dependencies (`backend/requirements.txt`):**
   Used by default and compatible with Vercel's slim Python serverless bundle:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
   Includes FastAPI, SQLAlchemy, OR-Tools, OpenCV headless, Pillow, `scikit-learn`, `scipy`, `joblib`, and `onnxruntime`.

2. **Optional Heavy Vision Runtime (`backend/requirements-vision.txt`):**
   Required **only** when running local PyTorch/Ultralytics YOLOv8s (`coc_base_rec_yolov8s_apache2`):
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pip install -r requirements-vision.txt
   ```
   > Keeps Vercel deployments fast and under serverless bundle limits while supporting full local YOLOv8s evaluation when installed.

---

## 2. Environment Variables (`.env.example`)

Copy `.env.example` to `.env` inside `clashmind-ai/` or `backend/` (`.env` is gitignored and never tracked):

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `GEMINI_API_KEY` | Optional | `""` | Enables Gemini multimodal Scout & narrative summaries (falls back cleanly to deterministic agents when blank). |
| `CLASH_OF_CLANS_API_TOKEN` | Optional | `""` | Supercell Clash of Clans API Bearer token used strictly backend-side for `/api/v1/war-predictor/ingest/coc-war`. |
| `COC_API_BASE_URL` | No | `https://api.clashofclans.com/v1` | Supercell API endpoint root. |
| `COC_DETECTOR_MODEL_PATH` | No | `""` | Keep empty to preserve default Honest OpenCV Scout mode; UI/API callers can still choose `detector_adapter="coc_base_rec_yolov8s_apache2"` explicitly on `/analyze`, or set to `models/coc_base_rec_yolov8s_best.pt` to make YOLOv8s default. |
| `COC_DEPLOY_ZONE_MODEL_PATH` | No | `""` | Path to legitimately licensed `.onnx` deploy-zone segmentation model (`nihatxp/clash-of-clans-vision`). Without this file, ClashMind reports `BLOCKED_BY_LICENCE_PURCHASE_REQUIRED` and falls back to provisional 1-tile building hulls. |
| `WAR_PREDICTOR_MODEL_DIR` | No | `models/predictor` | Directory storing serialized `.joblib` Pre-Attack Predictor artifacts. |

---

## 3. Staged Model & Game-Data Assets (`backend/models/` & `backend/app/data/`)

- `backend/models/coc_base_rec_yolov8s_best.pt` (`22,608,355` bytes)
- `backend/models/coc_base_rec_yolov8s_best.sha256` — Verified at runtime by `CocBaseRecognitionYoloAdapter._ensure_loaded()`:
  ```
  0173D33066925A82679A6484F65E7F725119CD1B0E2CDB337AD02D66858FA0DC
  ```
- `backend/models/coc_base_rec_reference_coords.json` (`908,483` bytes, 205 TH-relative layouts) & `backend/models/APACHE_2.0_ATTRIBUTION_JawadAhmadKhan04_COC.txt`.
- `backend/app/data/coc_game_data_snapshot.json` (`967.4 KB` image-free MIT `clash-of-clans-data v0.19.1` snapshot).

---

## 4. Database Schema Migrations (SQLite)

Run automatically via FastAPI lifespan `init_database(engine)` cleanly and idempotently:
- Latest version: `2026_12_05_006_external_integrations_war_predictor`
- Added tables: `coc_api_snapshots`, `historical_war_attacks` (with unique constraint `uq_hist_attack_war_attacker_order`), `war_predictor_model_artifacts`, and `war_attack_prediction_logs`.

---

## 5. Verification Commands (Sequential Execution Recommended on Windows)

```powershell
# 1. Backend tests (56 tests across Modules 1, 2, 3, Vercel config & External Integrations)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# 2. Frontend static & runtime checks
cd ..\frontend
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd test -- --run
npm.cmd run build
```
