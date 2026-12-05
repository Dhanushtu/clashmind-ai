# CLASHMIND AI — MODULE 2 LIVE TEST REPORT

**Test Date:** 2026-12-05  
**Workspace:** `C:\Users\Dharshan\OneDrive\Desktop\ordinus\clashmind-ai` (`develop` @ `e54c260 v4`)  
**Policy:** Read-only live test. No code modified, no prerequisites bypassed, no outputs fabricated.

---

## Executive Summary

**Overall Live Test Status: FAILED / BLOCKED BY PREREQUISITE**

1. **Frontend on port `3002` is NOT running** (`http://127.0.0.1:3002` and `http://localhost:3002` time out).
   - An older/separate Vite dev server (`ClashMind AI — Tactical War Room`, serving `/src/App.tsx` rather than this workspace's `src/app/App.tsx`) IS running on port **`5173`**, and contains **no Module 2 / Visual Attack Lab / Scout routes**.
2. **Backend on port `8001` is running an older v1.0.0 app WITHOUT Module 2:**
   - `GET http://127.0.0.1:8001/health` returns `200 {"status":"healthy","app":"ClashMind AI","database":"connected","ai_configured":true}`.
   - However, `GET http://127.0.0.1:8001/openapi.json` reports `version: "1.0.0"` with only `/api/v1/auth/*`, `/api/v1/clans/*`, `/api/v1/players/*`, `/api/v1/wars/*`, `/api/v1/opponents/*`, `/api/v1/strategy/*`, and `/api/v1/settings/*`.
   - **All Module 2 endpoints (`/api/v1/visual-lab/*`) return `404 Not Found`**, and `GET /api/v1/health` returns `404 Not Found`.
3. **The workspace `clashmind-ai` Module 2 app cannot be started or tested** without installing missing Python (`pydantic-settings`, `ortools`, `google-genai`, `onnxruntime`, `pytest`, `ultralytics`, `torch`) and Node (`frontend/node_modules`) dependencies.

---

## Stage-by-Stage Test Results

| Step | Test Stage | Status | Exact Evidence / Endpoint Response / Error |
| :--- | :--- | :--- | :--- |
| **1** | **Check frontend (port 3002) & backend** | **FAIL** | `http://127.0.0.1:3002` & `http://localhost:3002`: `The operation has timed out.`<br>Port `5173`: `200 OK` (serves `/src/App.tsx` from a different/older ClashMind v1 app; `clashmind-ai/frontend/node_modules` does not exist).<br>Port `8001`: `200 OK` on `/health`, but OpenAPI `version: "1.0.0"` is a different/older backend without Module 2. |
| **2** | **Check backend health & all Module 2 API endpoints** | **FAIL** | `GET http://127.0.0.1:8001/health` -> `200 {"status":"healthy","app":"ClashMind AI","database":"connected","ai_configured":true}`.<br>`GET http://127.0.0.1:8001/api/v1/health` -> `404 Not Found`.<br>`GET http://127.0.0.1:8001/api/v1/visual-lab/capabilities` -> `404 Not Found`.<br>`GET http://127.0.0.1:5173/api/v1/visual-lab/capabilities` -> `404 Not Found`.<br>`GET http://127.0.0.1:8001/openapi.json` confirms `/api/v1/visual-lab/*` is completely absent on the running server. |
| **3** | **Upload actual CoC base screenshot in Visual War Room** | **BLOCKED BY PREREQUISITE** | Port `3002` frontend is down; port `5173` frontend has no Visual War Room / Module 2 routes; port `8001` backend returns `404` for `/api/v1/visual-lab/sessions`; no CoC base screenshot fixture exists in `clashmind-ai/`. |
| **4** | **Click Run Scout Analysis & capture request/response/logs/DB** | **BLOCKED BY PREREQUISITE** | Blocked by Step 1–3 (`POST /api/v1/visual-lab/sessions/{id}/analyze` does not exist on running `127.0.0.1:8001`; workspace backend cannot boot due to `ModuleNotFoundError: No module named 'pydantic_settings'`). |
| **5** | **Verify Scout building classes vs generic OpenCV ROI proposals** | **BLOCKED BY PREREQUISITE** | Live execution blocked by Step 4. Code inspection (`backend/app/vision/detector.py`) confirms default `COC_DETECTOR_MODEL_PATH=""` uses `HonestOpenCVScoutDetector` (up to 16 `unclassified_structure` ROIs, max confidence `0.55`), and `ultralytics`/`torch` are not installed. |
| **6** | **Label & confirm a building + verify persistence on refresh** | **BLOCKED BY PREREQUISITE** | Blocked by Step 1–4 (`PATCH .../detections/{id}` and `POST .../detections/confirm` unavailable on running server). |
| **7** | **Test Threat Intelligence on confirmed detections** | **BLOCKED BY PREREQUISITE** | Blocked by Step 1–6 (`POST/GET .../threat-map` unavailable on running server). |
| **8** | **Configure army & test Battle Tactician** | **BLOCKED BY PREREQUISITE** | Blocked by Step 1–7 (`PUT .../army` and `POST .../strategies/generate` unavailable on running server). |
| **9** | **Test Red Team, Critic, Validator, Counterfactual Lab & Blueprint** | **BLOCKED BY PREREQUISITE** | Blocked by Step 1–8 (`.../red-team`, `.../critic`, `.../validate`, `.../counterfactuals`, `.../blueprint` unavailable on running server). |
| **10** | **Overall Module 2 live end-to-end pipeline** | **BLOCKED BY PREREQUISITE** | Cannot execute any Module 2 stage against the currently running servers (wrong/v1.0.0 backend on `8001`, no frontend on `3002`, missing dependencies in workspace). |
| **11a** | **Backend tests (`pytest`)** | **FAIL** | `python.exe -m pytest -q` -> `No module named pytest`. Also `import app.main` -> `ModuleNotFoundError: No module named 'pydantic_settings'`. |
| **11b** | **Frontend tests (`vitest`)** | **FAIL** | `npm test -- --run` -> `'vitest' is not recognized as an internal or external command` (`frontend/node_modules` missing). |
| **11c** | **TypeScript check (`tsc --noEmit`)** | **FAIL** | `npx tsc --noEmit` -> `npm error code E403: 403 Forbidden - GET https://registry.npmjs.org/tsc` (`frontend/node_modules` missing). |
| **11d** | **Frontend production build (`npm run build`)** | **FAIL** | `npm run build` -> `'tsc' is not recognized as an internal or external command` (`frontend/node_modules` missing). |

---

## Raw Probe & Command Outputs

### 1. Port & Health Probes
```text
http://127.0.0.1:3002 -> ERR: The operation has timed out.
http://localhost:3002 -> ERR: The operation has timed out.
http://[::1]:3002 -> ERR: Unable to connect to the remote server
http://127.0.0.1:5173 -> 200 (ClashMind AI — Tactical War Room, serves /src/App.tsx)
http://127.0.0.1:5173/api/v1/visual-lab/capabilities -> ERR: (404) Not Found.
http://127.0.0.1:8001/health -> 200 {"status":"healthy","app":"ClashMind AI","database":"connected","ai_configured":true}
http://127.0.0.1:8001/api/v1/health -> ERR: (404) Not Found.
http://127.0.0.1:8001/api/v1/visual-lab/capabilities -> ERR: (404) Not Found.
```

### 2. Running `127.0.0.1:8001/openapi.json` Registered Paths
```text
/health
/api/v1/auth/register
/api/v1/auth/login
/api/v1/auth/me
/api/v1/clans
/api/v1/clans/{clan_id}/players
/api/v1/players/{player_id}
/api/v1/wars
/api/v1/wars/{war_id}
/api/v1/wars/{war_id}/opponents
/api/v1/opponents/{opponent_id}
/api/v1/opponents/{opponent_id}/scouting
/api/v1/wars/{war_id}/optimize
/api/v1/wars/{war_id}/optimization-runs
/api/v1/wars/{war_id}/assignments
/api/v1/assignments/{assignment_id}
/api/v1/wars/{war_id}/war-room/overview
/api/v1/wars/{war_id}/war-room/analyze
/api/v1/wars/{war_id}/war-room/recommendations
/api/v1/strategy/catalog
/api/v1/wars/{war_id}/strategy/plans
/api/v1/wars/{war_id}/strategy/outcomes
/api/v1/strategy/analytics
/api/v1/settings/status
/api/v1/settings/seed-sample
```

### 3. Workspace Backend & Frontend Test/Build Outputs
```text
> python.exe -m pytest -q
C:\Users\Dharshan\AppData\Local\Python\pythoncore-3.14-64\python.exe: No module named pytest

> python.exe -c "import app.main"
ModuleNotFoundError: No module named 'pydantic_settings'

> npm test -- --run
'vitest' is not recognized as an internal or external command

> npx tsc --noEmit
npm error code E403
npm error 403 403 Forbidden - GET https://registry.npmjs.org/tsc

> npm run build
'tsc' is not recognized as an internal or external command
```

---

## Summary of Failures & Blockers

1. **Wrong servers running / port 3002 down:** Port `3002` is not listening. Ports `5173` and `8001` are serving an older v1.0.0 ClashMind AI application with zero Module 2 (`/api/v1/visual-lab/*`) endpoints or routes.
2. **Workspace dependencies missing:** Neither `backend/requirements.txt` (plus `requirements-vision.txt`) nor `frontend/node_modules` are installed in the workspace, preventing the actual `clashmind-ai` Module 2 backend, frontend, tests, type checks, and production build from running.
