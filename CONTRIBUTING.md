# Contributing to ClashMind AI

## Development Principles
1. **No Fake Intelligence**: Never masquerade deterministic rules or hardcoded heuristics as autonomous LLM reasoning.
2. **Real Math, Real Persistence**: Optimization results must come from the actual OR-Tools solver over verified SQLite state.
3. **Clear Epistemic Boundaries**: Always distinguish verified inputs, derived calculations, missing information, and unverified assumptions.
4. **Security & Official Rules**: Keep API keys in `.env` (never commit `.env`), validate all inputs, and do not automate unauthorized gameplay.

## Running Checks Before Committing
- Backend tests: `cd backend && .\.venv\Scripts\python.exe -m pytest -v`
- Frontend tests: `cd frontend && npm.cmd test`
- Frontend build: `cd frontend && npm.cmd run build`
