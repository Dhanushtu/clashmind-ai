# ClashMind AI — Multi-Agent Clash of Clans War Room Platform

**Sprint 01 Deliverable:** Project Foundation + **Module 1: War Intelligence & Allocation**

ClashMind AI is a full-stack tactical War Room intelligence platform built with **FastAPI**, **Google OR-Tools CP-SAT**, **SQLAlchemy + SQLite**, and a **React + TypeScript + Tailwind CSS + Recharts** Command Center.

> **Honest Scope & Data Policy:** Sprint 01 implements Module 1 (Deterministic War Intelligence Processor, Google OR-Tools War Allocation Optimizer, Independent Greedy Baseline, Explainable War Allocation, and SQLite persistence). Future Modules 2 (*Counterfactual Attack Lab*) and 3 (*Chief Command & Village Progression*) have clean shared-state interfaces only—no fake agents or mocked optimization numbers exist anywhere in this codebase.

---

## Architecture & Tech Stack

- **Backend (`127.0.0.1:8001`):** Python, FastAPI, Pydantic v2, SQLAlchemy 2.0, SQLite (`PRAGMA foreign_keys=ON`, WAL mode), Structured JSON Logging, Global Error Handlers.
- **Optimization Engine:** Google OR-Tools (`cp_model.CpModel` / `CpSolver`) solving a constrained binary assignment problem alongside an independent deterministic Greedy Baseline.
- **Frontend (`127.0.0.1:3000`):** React 19, TypeScript, Vite (with `/api` proxy to `127.0.0.1:8001`), Tailwind CSS v4, Lucide Icons, Recharts.
- **Testing:** Pytest + FastAPI TestClient (API, DB, optimizer correctness, brute-force verification) and Vitest + React Testing Library.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API_CONTRACTS.md](docs/API_CONTRACTS.md), and [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md) for complete technical documentation.

---

## Setup & Execution

### 1. Environment Configuration
Copy `.env.example` to `.env` if you want to customize settings (default development values work out of the box):
```powershell
Copy-Item .env.example .env
```

### 2. Backend Setup & Run (Port 8001)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```
- Health check: `http://127.0.0.1:8001/api/v1/health`
- Interactive API docs: `http://127.0.0.1:8001/docs`

### 3. Frontend Setup & Run (Port 3000)
> Note on Windows PowerShell: if script execution policy blocks `npm`, use `npm.cmd`.
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open `http://127.0.0.1:3000` in your browser. Vite proxies `/api/*` directly to `http://127.0.0.1:8001`.

### 4. Production Frontend Build
```powershell
cd frontend
npm.cmd run build
```

---

## Automated Verification Suites

### Backend Tests (Pytest)
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend Tests (Vitest + React Testing Library)
```powershell
cd frontend
npm.cmd test
```

---

## Synthetic Test Fixtures Notice

The repository includes a clearly labelled synthetic scenario at `shared/examples/synthetic-war-scenario.json` (accessible in the UI via **"Load Synthetic 5v5 Fixture"** or `POST /api/v1/wars/synthetic-fixture`). Every war loaded from this fixture is explicitly flagged `is_synthetic_fixture=true` and badged `SYNTHETIC TEST FIXTURE`—it never represents live Clash of Clans gameplay data.
