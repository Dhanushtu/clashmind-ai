# ClashMind AI — Multi-Agent Clash of Clans War Room & Progression Platform

ClashMind AI is an honest, full-stack multi-agent strategy & analytics workspace built with **FastAPI**, **Google OR-Tools CP-SAT**, **SQLAlchemy + SQLite**, **scikit-learn**, **PyTorch/Ultralytics (optional)**, and **React 19 + TypeScript + Vite + Tailwind CSS v4 + Recharts**.

> **Zero Fabrication & Strict Signal Provenance:** ClashMind separates **Verified Inputs**, **Statistical ML Probabilities**, **Visual CV Observations**, **AI Tactical Recommendations**, **Deterministic Validator Rules**, and **Missing Information**. Nothing invents hidden traps, unentered player levels, missing assessments, or live raid probabilities (`Mode 2` returns explicit `NOT_IMPLEMENTED`).

---

## Multi-Agent & Module Architecture (PS-AI-03)

### Scenario 1 — Battle & War Prep (`Module 1` + `Module 2`)

1. **Module 1: War Intelligence, Allocation & Attack Predictor**
   - **War Command, Roster, Enemy Targets & Compatibility Matrix:** SQLite-persisted Clan War workflow using Google OR-Tools (`CpModel`) vs independent Greedy baseline comparison (`POST /api/v1/optimizer/run`).
   - **Pre-Attack Predictor & Official CoC API (`WarAttackPredictorView`):**
     - **Official Clash of Clans API Client (`coc_api_client.py`):** Server-side polling of `/clans/{tag}`, `/currentwar`, `/members` storing raw snapshots (`coc_api_snapshots`) and deduplicated attacks (`historical_war_attacks`).
     - **Mode 1 (`Pre-Attack Predictor`):** Calibrated `RandomForestClassifier` trained with war-grouped `StratifiedGroupKFold(group=war_key)` strictly on pre-attack features (`th_diff`, positions, optional hero sum, smoothed out-of-fold attacker rates, prior cleanup status). Enforces `INSUFFICIENT_DATA` under 30 attacks / 3 distinct wars.
     - **Mode 2 (`In-Attack Live Predictor`):** Explicitly returns `NOT_IMPLEMENTED`.

2. **Module 2: Visual Counterfactual Attack Lab**
   - Supports enemy base screenshot upload (`PNG`/`JPEG`/`WEBP` with client-side Canvas `<=1024px` JPEG `0.8` compression + backend Pillow/OpenCV binary decoding), MP4/WEBM raid clip frame extraction with perceptual dHash deduplication, and live WebSocket callouts.
   - **Scout Agent:** Default honest OpenCV ROI proposer (`unclassified_structure`) or explicit selectable **Apache-2.0 `JawadAhmadKhan04/COC` YOLOv8s** TH12-era building detector (`coc_base_rec_yolov8s_apache2`) + Gemini multimodal vision + Hungarian/Procrustes **Similar-Base Retrieval** (`POST /api/v1/visual-lab/sessions/{id}/similar-bases`). Every detection stays `unverified` until human confirmation on Screen 2.
   - **Threat Map Engine:** Deterministic tile-range coverage circles, CC trigger range (withheld unless CC is confirmed), and overlapping threat zones.
   - **Battle Tactician Agent:** Generates strategies constrained strictly to the user's configured troops, spells, heroes, and siege machines (validated against MIT **`clash-of-clans-data v0.19.1`** TH limits).
   - **Red Team & Critic Agents:** Challenge blind spots, hypothetical trap corridors (`PREDICTED_TRAP_ZONE` only), and hero/spell timing flaws before automated revision.
   - **Strategy Validator:** Non-LLM deterministic rule checker enforcing cross-war isolation, housing capacities, coordinate `[0..1]` bounds, monotonic stages, and MIT Town Hall limits.
   - **Attack Blueprint & Deploy-Zone Layer:** Interactive zoomable SVG canvas (`AttackBlueprintView`) with **provisional 1-tile no-deploy hull estimation** (plus ONNX deploy-zone hook when user-licensed `COC_DEPLOY_ZONE_MODEL_PATH` weights are configured), **JSON export**, and client-side Canvas/MediaRecorder **annotated `.webm` export**.

### Scenario 2 — Normal Village Progression & Chief Command (`Module 3`)

1. **Upgrade & Economy Agent (`EconomyPlannerPanel`):** Schedules non-overlapping builders, Laboratory research, Hero progression (with War Day / remaining war attack conflict risk flagging), storage balance shortfall checks, owned Magic Item opportunity cost (ONLY owned counts `> 0`), and a 7-day blueprint. Includes **CSV export with OWASP formula-injection neutralization** (`=`, `+`, `-`, `@`, `\t`, `\r`) and **JSON export**.
2. **Memory Agent (`MemoryArchivePanel`):** Indexed 9-category strategic memory store separating `USER_CONFIRMED_FACT` / `OBSERVED_OUTCOME` from `AI_RECOMMENDATION`, rejecting raw API keys/secrets.
3. **Chief Reviewer Agent (`ChiefCommandPanel`):** Audits Modules 1, 2, and 3 together while preserving explicit `signal_separation` across Statistical Probabilities, Visual Observations, Deterministic Game Data, and Unverified Assumptions, raising explicit Human Chief Approval Gates (such as delaying Hero upgrades until War Day hits finish).

---

## Security & Accessibility Controls

- **Server-Side Key Isolation:** `GEMINI_API_KEY` and `CLASH_OF_CLANS_API_TOKEN` live exclusively in backend environment variables (`.env` gitignored via `.gitignore`) and are never exposed in client bundles, API responses, or logs.
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin` enforced via FastAPI middleware (`backend/app/main.py`) and top-level Vercel configuration (`vercel.json`).
- **Upload & Export Safety:** Binary Pillow + OpenCV pixel verification, path-traversal isolation (`os.path.commonpath`), 12 MB image / 80 MB video caps, client-side Canvas downscaling (`<=1024px`), `AbortController` API request timeouts, and OWASP CSV formula-injection neutralization (`sanitizeCsvCell`).
- **WCAG AA Compliance:** Skip-to-content link (`#main-content`), semantic `<header>`, `<nav>`, `<main>`, `<aside>` landmarks, `aria-live="polite"` status announcements, WAI-ARIA `role="tablist"`/`role="tab"`/`role="tabpanel"` keyboard navigation (`ArrowLeft`, `ArrowRight`, `Home`, `End`), explicit `<label htmlFor>` bindings, and high-contrast `:focus-visible` outlines.

---

## Documentation & Reports

- [docs/EXTERNAL_AI_INTEGRATION_REPORT.md](docs/EXTERNAL_AI_INTEGRATION_REPORT.md) — Licensing, benchmark, and integration audit of the 6 external Clash of Clans repositories.
- [docs/WAR_ATTACK_PREDICTOR_REPORT.md](docs/WAR_ATTACK_PREDICTOR_REPORT.md) — Anti-leakage War Attack Predictor ML design, leakage reproduction vs `StratifiedGroupKFold` CV metrics, and Official CoC API ingestion.
- [docs/AUTOMATED_INTEGRATION_SETUP.md](docs/AUTOMATED_INTEGRATION_SETUP.md) — Deployment, dependencies (`requirements.txt` vs `requirements-vision.txt`), SHA-256 weight verification, and env setup.
- [docs/MODULE_2_FINAL_QA_REPORT.md](docs/MODULE_2_FINAL_QA_REPORT.md) & [docs/MODULE_3_IMPLEMENTATION_REPORT.md](docs/MODULE_3_IMPLEMENTATION_REPORT.md).

---

## Setup, Development & Verification Commands

### 1. Backend (FastAPI, Port `8001`)
```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Optional for local PyTorch/Ultralytics YOLOv8s inference:
.\.venv\Scripts\python.exe -m pip install -r requirements-vision.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```
- API Docs: `http://127.0.0.1:8001/docs` · Health: `http://127.0.0.1:8001/api/v1/health`

### 2. Frontend (React + Vite, Port `3000`)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

### 3. Tests, Lint, Typecheck & Build
```powershell
# Backend Pytest suite
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend Lint, Typecheck, Vitest & Build
cd frontend
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd test -- --run
npm.cmd run build
```

> **Note on Synthetic Test Fixtures:** The optional `"Load Synthetic 5v5 Fixture"` action (`POST /api/v1/wars/synthetic-fixture`) is explicitly triggered only on user demand and tagged `is_synthetic_fixture=true` (`SYNTHETIC TEST FIXTURE`). No synthetic village plans or fake live raid scores are auto-generated before user input.
