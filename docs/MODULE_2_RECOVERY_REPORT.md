# CLASHMIND AI — MODULE 2 RECOVERY REPORT

**Recovery Date:** 2026-12-05  
**Workspace:** `C:\Users\Dharshan\OneDrive\Desktop\ordinus\clashmind-ai`  
**Git Branch / Commit:** `develop` @ `e54c260` (`v4`)  
**Working Tree:** Clean on tracked files (untracked audit/test reports in `docs/` + gitignored `.env`, `backend/.venv/`, `frontend/node_modules/`, `backend/clashmind.db`)

---

## 1. Environment & Versions

- **Python:** `Python 3.14.3` (`backend\.venv\Scripts\python.exe`)
- **Node.js:** `v24.21.0`

## 2. Dependencies Installed & Missing

### Backend (`backend/.venv` from `backend/requirements.txt`)
- **Installed (exit 0):** `fastapi==0.165.1`, `uvicorn==0.55.0`, `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `sqlalchemy==2.1.10`, `ortools==9.15.6755`, `google-genai==3.7.0`, `opencv-python-headless==5.1.0.95`, `pillow==13.0.0`, `python-multipart==0.0.34`, `pytest==9.2.0`, `httpx==0.29.0`, `scikit-learn==1.9.1`, `scipy==1.18.1`, `joblib==1.6.0`, `onnxruntime==1.32.0`.
- **Optional Heavy ML (`backend/requirements-vision.txt`) — NOT Installed:** `torch`, `torchvision`, `ultralytics`, `matplotlib`, `psutil`, `polars`, `ultralytics-thop` (kept uninstalled per recovery rules; `CocBaseRecognitionYoloAdapter` honestly reports `available: false`).

### Frontend (`frontend/node_modules` via `npm install`)
- **Installed (exit 0):** 431 packages installed (`vite==6.3.5`, `vitest==3.2.4`, `react==19.1.0`, `typescript==5.8.3`, `lucide-react`, `recharts`, `tailwindcss`).
- **Frontend Verification:**
  - `vitest`: **21/21 passed** across 6 test files (`VisualAttackLab.test.tsx` 5/5).
  - `npx tsc --noEmit`: **PASS** (exit `0`).
  - `npm.cmd run build` (`tsc -b && vite build`): **PASS** (exit `0`, built `dist/` in 8.73s: `dist/assets/index-EYEzL1xz.js` 566.56 kB, `charts` 455.12 kB, `icons` 41.48 kB).

### Backend `pytest` Baseline
- `backend\.venv\Scripts\python.exe -m pytest -q`: **53 passed, 1 skipped, 2 failed**.
- The 2 failures (`test_yolov8_adapter_integrity_and_capability_contract` and `test_visual_lab_end_to_end_external_endpoints` in `backend/tests/test_external_integrations.py`) fail solely because optional `ultralytics`/`torch` (`requirements-vision.txt`) are not installed.

---

## 3. Running Processes & Ports

- Earlier ports `5173` and `8001` (from the older v1.0.0 ClashMind app) were no longer listening at recovery launch.
- Both servers are now running **directly from this workspace** with `.env` configured for `BACKEND_PORT=8002` and `VITE_BACKEND_URL=http://127.0.0.1:8002`:

| Service | PID | Port | URL | Process Command Line |
| :--- | :--- | :--- | :--- | :--- |
| **Backend (FastAPI/Uvicorn)** | `23640` | `8002` | `http://127.0.0.1:8002` | `"C:\Users\Dharshan\OneDrive\Desktop\ordinus\clashmind-ai\backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8002` |
| **Frontend (Vite Dev)** | `16736` | `3002` | `http://127.0.0.1:3002` | `"node" "C:\Users\Dharshan\OneDrive\Desktop\ordinus\clashmind-ai\frontend\node_modules\.bin\\..\vite\bin\vite.js" --host 127.0.0.1 --port 3002` |

---

## 4. Verification Results

1. **Backend Health (`GET http://127.0.0.1:8002/api/v1/health`) — PASS (`200 OK`):**
   ```json
   {"status":"healthy","app_name":"ClashMind AI","version":"0.1.0","environment":"development","database_connected":true,"database_dialect":"sqlite","schema_version":"2026_12_05_006_external_integrations_war_predictor","active_war_id":null}
   ```
2. **Frontend Availability & Workspace Origin — PASS (`200 OK`):**
   - `GET http://127.0.0.1:3002/` -> `200 OK`
   - `GET http://127.0.0.1:3002/src/app/App.tsx` -> `200 OK` (verified contains `VisualWarRoomView` / `attack-lab` Module 2 routes)
3. **OpenAPI Registration (`GET http://127.0.0.1:8002/openapi.json`) — PASS (`200 OK`):**
   - Title: `ClashMind AI — War Intelligence & Allocation API`, Version: `0.1.0`
   - **26 `/api/v1/visual-lab/*` endpoints registered** (including `/capabilities`, `/sessions`, `/images`, `/analyze`, `/detections`, `/confirm-detections`, `/threat-map`, `/army`, `/strategies/generate`, `/orchestrate`, `/red-team`, `/critic`, `/validate`, `/counterfactuals`, `/blueprint`, `/similar-bases`, `/scout-report`, `/live`).
4. **Visual Lab Capabilities (`GET http://127.0.0.1:3002/api/v1/visual-lab/capabilities` via Vite proxy) — PASS (`200 OK`):**
   - `detector_mode`: `"human_assisted_cv_pipeline"`
   - `automatic_model_available`: `false`
   - `model_name`: `"None (Honest OpenCV ROI Proposer + Human Verification)"`
   - `available_adapters`: `opencv_honest_roi` (`available: true`), `coc_base_rec_yolov8s_apache2` (`available: false`, `No module named 'ultralytics'`), `neuralrajath_yolov8_detection` (`not_suitable`), `nihatxp_deploy_zone_onnx` (`blocked_by_licence`).
5. **Session Creation & Listing — PASS:**
   - `POST /api/v1/wars` -> created War `id=1`
   - `POST /api/v1/visual-lab/sessions` -> `{"id":1,"war_id":1,"title":"Recovery Probe Session","input_mode":"screenshot","status":"created","detector_mode":"human_assisted_cv_pipeline","automatic_model_available":false,"llm_mode":"deterministic_baseline",...}`
   - `GET /api/v1/visual-lab/sessions` -> `1` session returned.

---

## 5. Remaining Blockers

1. **No Automatic CoC Building Classifier Active:** `automatic_model_available` is `false`. Without `GEMINI_API_KEY` (and `ultralytics`/`torch` for the TH12-only YOLOv8s weights), Scout only generates generic `unclassified_structure` OpenCV ROI proposals requiring manual labeling.
2. **Optional Keys Unconfigured:** `GEMINI_API_KEY` and `CLASH_OF_CLANS_API_TOKEN` in `.env` are empty (`llm_mode: "deterministic_baseline"`).
3. **Deploy-Zone ONNX Weights Blocked:** `nihatxp/clash-of-clans-deploy-zone` remains `BLOCKED_BY_LICENCE_PURCHASE_REQUIRED` (falls back to deterministic 1-tile hull).

---

## 6. Exact Commands to Launch Both Servers Again

From `C:\Users\Dharshan\OneDrive\Desktop\ordinus\clashmind-ai` (using the `.env` configured for `8002` / `3002`):

**Terminal 1 — Backend (`http://127.0.0.1:8002`):**
```powershell
cd C:\Users\Dharshan\OneDrive\Desktop\ordinus\clashmind-ai\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```

**Terminal 2 — Frontend (`http://127.0.0.1:3002`):**
```powershell
cd C:\Users\Dharshan\OneDrive\Desktop\ordinus\clashmind-ai\frontend
npx vite --host 127.0.0.1 --port 3002
```

*(Note: Browser automation via `chrome_devtools` MCP could not attach because Chrome remote debugging `DevToolsActivePort` was not enabled on the host, though HTTP serving of `http://127.0.0.1:3002/`, `/src/app/App.tsx`, and the Vite `/api/v1/visual-lab/capabilities` proxy to `127.0.0.1:8002` all returned `200 OK`.)*
