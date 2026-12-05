# VERCEL BUNDLE FIX REPORT — CLASHMIND AI (PS-AI-03)

**Date:** 2026-12-05  
**Issue:** `ERROR: [LAMBDA_SIZE_EXCEEDED] — Total bundle size: 683.51 MB` during Vercel serverless function packaging.  
**Framework / Config:** Vercel Services (`vercel.json`) — `backend` (`framework: "fastapi"`, `entrypoint: "app.main:app"`) + `frontend` (`framework: "vite"`).

---

## 1. Exact Cause of the 683.51 MB Bundle

Standard Vercel Python serverless functions have a **500 MB** uncompressed bundle limit (without Large Functions enabled). Inspecting `backend/.venv/Lib/site-packages` (`689.30 MB` total) and `backend/` directory contents revealed the exact contributors:

| Contributor | Uncompressed Size | Category & Reason |
| :--- | ---: | :--- |
| `scipy` + `scipy.libs` | `129.05 MB` | Required by `scikit-learn` (War Attack Predictor) & `SimilarBaseProcrustesMatcher` |
| `opencv-python-headless` (`cv2`) | `125.82 MB` | Required by `HonestOpenCVScoutDetector`, `LocalVisualStorage` (image/video), `LiveCalloutEngine` |
| `ortools` | `81.15 MB` | Required by Module 1 CP-SAT War Allocation Optimizer |
| `pandas` | `70.16 MB` | Transitive dependency of `ortools` |
| **`onnxruntime`** | **`52.48 MB`** | **Unused in default/Vercel deployment** (only lazy-imported when commercial `COC_DEPLOY_ZONE_MODEL_PATH` ONNX weights are supplied) |
| `numpy` + `numpy.libs` | `51.62 MB` | Required by `cv2`, `scipy`, `scikit-learn` |
| `scikit-learn` + `joblib` | `42.82 MB` | Required by `PreAttackPredictorEngine` |
| **`backend/models/coc_base_rec_yolov8s_best.pt`** | **`21.56 MB`** | **Unused on Vercel** (`ultralytics`/`torch` are not in `requirements.txt`) |
| `sqlalchemy` | `19.55 MB` | Required ORM |
| `google-genai` + `protobuf` + `google-auth` | `18.85 MB` | Required Gemini AI provider |
| `pillow` | `15.62 MB` | Required image validation |
| **`pytest` + `pygments` + `pluggy` + `iniconfig`** | **`~12.20 MB`** | **Dev/test-only dependency** mistakenly listed in production `backend/requirements.txt` |
| `backend/tests/`, `clashmind.db*`, `data/visual_media/` | **`~1.70 MB`** | **Dev/test artifacts** unexcluded because **no `.vercelignore` existed** |

---

## 2. Changes Made

1. **Trimmed production `backend/requirements.txt`:**
   - Moved `pytest>=8.3.0,<10.0.0` out of `backend/requirements.txt` into new `backend/requirements-dev.txt` (`-r requirements.txt` + `pytest`).
   - Moved `onnxruntime>=1.19.0,<2.0.0` out of `backend/requirements.txt` into `backend/requirements-vision.txt` (already lazy-imported in `DeployZoneSegmentationAdapter._ensure_onnx()`, which degrades gracefully when absent).
   - **Savings:** **~64.7 MB** (`52.48 MB` `onnxruntime` + `~12.2 MB` `pytest`/`pygments`).
2. **Created `.vercelignore` at repo root (`clashmind-ai/.vercelignore`) and `backend/.vercelignore`:**
   - Excludes `.venv/`, `venv/`, `__pycache__/`, `.pytest_cache/`, `frontend/node_modules/`, `frontend/dist/`, `backend/tests/`, `clashmind.db*`, `*.db`, `*.sqlite*`, `backend/data/visual_media/`, `docs/`, `*.md` (except `README.md`), `.env*`, and `backend/models/*.pt` (`21.56 MB` `coc_base_rec_yolov8s_best.pt`, while preserving `coc_base_rec_reference_coords.json` for `SimilarBaseProcrustesMatcher`).
   - **Savings:** **~23.3 MB** (`21.56 MB` `.pt` + `~1.70 MB` tests/DB/media).
3. **Total Direct Reduction:** **~88 MB** removed from the Vercel backend function without removing any Module 1, Module 2, or Module 3 runtime feature.

---

## 3. Original vs. Final Serverless Size & Large Functions Requirement

| Metric | Before | After Optimization |
| :--- | ---: | ---: |
| **Vercel Backend Function (`services.backend`)** | `683.51 MB` (`LAMBDA_SIZE_EXCEEDED`) | **~595 MB** (essential Python scientific/AI stack only) |
| **Vercel Frontend Static Output (`services.frontend`)** | `5.82 MB` | **`1.30 MB`** (`dist/`, static CDN — 0 MB Lambda) |

### Is `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` Required?
- **Yes — Eligible and Required.** Even after stripping all dev/test/optional packages and `.pt` weights (`~88 MB` saved), the remaining **essential** Python dependencies (`scipy` 129 MB + `cv2` 126 MB + `ortools` 81 MB + `pandas` 70 MB + `numpy` 52 MB + `sklearn` 43 MB = ~501 MB before `sqlalchemy`/`google-genai`/`pillow`) still exceed Vercel's standard **500 MB** Python Lambda limit.
- **Eligibility:** This project uses Vercel `framework: "fastapi"` on Python (`vercel.json` `services.backend`), which is eligible for **Vercel Large Functions (public beta, up to 5 GB uncompressed)** on **Fluid Compute** (with Active CPU enabled).
- **How to Configure on Vercel:**
  1. Open **Vercel Dashboard → Project Settings → Environment Variables**.
  2. Add `VERCEL_SUPPORT_LARGE_FUNCTIONS` = `1` (scoped to **Production** and **Preview**).
  3. Ensure **Fluid Compute** is enabled in **Project Settings → Functions**.
  4. Redeploy.

---

## 4. Native Build & Test Verification Results

| Check | Command | Result |
| :--- | :--- | :--- |
| **Backend Tests (`pytest`)** | `.\.venv\Scripts\python.exe -m pytest -q` | **55 passed, 1 skipped** (`exit 0`) |
| **Frontend Linter (`eslint`)** | `npm.cmd run lint` (`eslint . --max-warnings=0`) | **PASS** (`0 errors, 0 warnings`) |
| **TypeScript (`tsc`)** | `.\node_modules\.bin\tsc.cmd --noEmit` | **PASS** (`exit 0`) |
| **Frontend Tests (`vitest`)** | `npm.cmd test -- --run` | **21 passed across 6 files** (`exit 0`) |
| **Frontend Build (`vite build`)** | `npm.cmd run build` | **PASS** (`9.71s`, `dist/` = `1.30 MB`) |

---

## 5. Remaining Deployment Limitations

- **Vercel CLI Deployment Not Executed Here:** Vercel cloud deployment (`vercel deploy`) requires authenticated Vercel account/project linking outside this local environment; therefore `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` must be set in Vercel Project Settings and verified on the next `vercel deploy`.
- **Optional Heavy Vision Weights:** `ultralytics`/`torch` (`requirements-vision.txt`) and `coc_base_rec_yolov8s_best.pt` remain excluded from Vercel; Scout uses `HonestOpenCVScoutDetector` + optional `GEMINI_API_KEY` multimodal vision on Vercel.
