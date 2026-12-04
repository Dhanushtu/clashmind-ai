# ClashMind AI — API Contracts (v1)

Base URL: `http://127.0.0.1:8001/api/v1`  
Interactive Swagger UI: `http://127.0.0.1:8001/docs`  
Machine-readable contract summary: [war-intelligence-v1.json](../shared/api-contracts/war-intelligence-v1.json)

## Endpoints

### 1. `GET /api/v1/health`
Verifies backend liveness, SQLite connectivity (`SELECT 1`), schema migration version, and active war ID.

**Response `200 OK`:**
```json
{
  "status": "healthy",
  "app_name": "ClashMind AI",
  "version": "0.1.0",
  "environment": "development",
  "database_connected": true,
  "database_dialect": "sqlite",
  "schema_version": "2026_12_04_001_sprint01_war_intelligence",
  "active_war_id": 1
}
```

### 2. War Contexts
- `GET /api/v1/wars` — List wars (creates a clean empty default war if database has none).
- `POST /api/v1/wars` — Create a fresh war context.
- `POST /api/v1/wars/synthetic-fixture` — Explicitly load the clearly labelled 5v5 synthetic test fixture from `shared/examples/synthetic-war-scenario.json`.
- `DELETE /api/v1/wars/{war_id}` — Delete a war and cascade dependent records.

### 3. Players
- `GET /api/v1/players?war_id=...`
- `POST /api/v1/players`

**Request Example (`POST /api/v1/players`):**
```json
{
  "name": "Ares",
  "player_tag": "#2PP98VQ",
  "town_hall": 17,
  "remaining_attacks": 2,
  "notes": "Root Rider / Valkyrie smash"
}
```
Validation: `1 <= town_hall <= 19`, `0 <= remaining_attacks <= 2`, unique `(war_id, name)`.

- `PATCH /api/v1/players/{player_id}`
- `DELETE /api/v1/players/{player_id}`

### 4. Enemy Targets
- `GET /api/v1/targets?war_id=...`
- `POST /api/v1/targets`

**Request Example (`POST /api/v1/targets`):**
```json
{
  "map_position": 1,
  "name": "Enemy Citadel",
  "town_hall": 17,
  "is_available": true,
  "attack_capacity": 1,
  "stars_earned": 0,
  "destruction_pct": 0.0,
  "base_notes": "Double poison spell towers"
}
```
Validation: `1 <= map_position <= 50`, `1 <= town_hall <= 19`, `0 <= attack_capacity <= 10`, unique `(war_id, map_position)`.

- `PATCH /api/v1/targets/{target_id}`
- `DELETE /api/v1/targets/{target_id}`

### 5. Compatibility Assessments
- `GET /api/v1/assessments?war_id=...`
- `POST /api/v1/assessments` (upserts by `(war_id, player_id, enemy_target_id)`; returns `201` on create, `200` on update)

**Request Example (`POST /api/v1/assessments`):**
```json
{
  "player_id": 1,
  "enemy_target_id": 1,
  "utility_score": 91.5,
  "is_eligible": true,
  "eligibility_reason": "Verified TH17 smash matchup",
  "confidence_label": "manual_verified",
  "verified_by": "Co-Leader"
}
```
Validation: `0.0 <= utility_score <= 100.0` (finite only; rejects `NaN`/`Inf`). Note: `utility_score` is an assignment weight, **not** an attack success probability.

- `DELETE /api/v1/assessments/{assessment_id}`

### 6. Deterministic Intelligence Report
- `GET /api/v1/intelligence/report?war_id=...` — Returns `WarIntelligenceReport` including `processor_mode: "deterministic"`, `gemini_adapter_status`, coverage %, missing pairs, and provenance notes.
- `GET /api/v1/intelligence/modules` — Reports implementation status across Modules 1, 2, and 3.

### 7. War Allocation Optimizer & History
- `POST /api/v1/optimizer/run`

**Request Example:**
```json
{
  "war_id": 1,
  "require_full_target_coverage": false,
  "time_limit_seconds": 10.0
}
```

Returns `OptimizerRunResponse` with `solver_status` (`OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `NO_ELIGIBLE_ASSIGNMENTS`, `MODEL_INVALID`, `UNKNOWN`, `ERROR`), `assignments` with full explainability payloads, `unassigned_players`, `unassigned_targets`, and `baseline_comparison` against the independent Greedy Baseline.

- `GET /api/v1/optimizer/history?war_id=...&limit=25`
- `GET /api/v1/optimizer/history/{run_id}`
- `GET /api/v1/optimizer/evaluation?war_id=...` — Dedicated Real War Evaluation summary (separated from synthetic benchmarks, reporting shared `unassigned_available_targets`, single-run timing note, and honest tie/advantage explanations).
- `GET /api/v1/optimizer/benchmark/synthetic?warmup_runs=3&repetitions=25` — Executes the isolated 2×2 `SYNTHETIC ADVERSARIAL BENCHMARK` with warm-up runs, `time.perf_counter_ns()` median/average timings, and independent exhaustive verification without modifying `optimization_runs`.

### 8. Module 2 — Visual Counterfactual Attack Lab (`/api/v1/visual-lab`)
- `GET /api/v1/visual-lab/capabilities` — Honest Scout CV metadata, license, supported classes, and limitations.
- `POST /api/v1/visual-lab/sessions`, `GET /api/v1/visual-lab/sessions`, `GET /api/v1/visual-lab/sessions/{session_id}`
- `POST /api/v1/visual-lab/sessions/{session_id}/images` & `GET .../media/{asset_id}/file`
- `POST /api/v1/visual-lab/sessions/{session_id}/videos`, `POST .../videos/process` & `GET .../frames/{frame_id}/file`
- `POST /api/v1/visual-lab/sessions/{session_id}/analyze` — OpenCV preprocessing + normalized ROI proposals (`unclassified_structure` unless external ONNX weights configured).
- `GET/POST /api/v1/visual-lab/sessions/{session_id}/detections`, `PATCH/DELETE .../detections/{detection_id}`, `POST .../confirm-detections`
- `GET /api/v1/visual-lab/sessions/{session_id}/threat-map`
- `POST /api/v1/visual-lab/sessions/{session_id}/army`
- `POST /api/v1/visual-lab/sessions/{session_id}/strategies/generate`, `POST .../revise`
- `POST /api/v1/visual-lab/sessions/{session_id}/red-team`, `POST .../critic-review`, `POST .../validate`
- `POST /api/v1/visual-lab/sessions/{session_id}/counterfactuals` (8 hypothetical scenario types)
- `GET /api/v1/visual-lab/sessions/{session_id}/blueprint`
- `WebSocket /api/v1/visual-lab/sessions/{session_id}/live`

## Error Envelope
All validation and domain errors return structured JSON:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Input validation failed. Review field errors.",
    "details": [...]
  }
}
```
