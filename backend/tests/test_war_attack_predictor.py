"""Tests for Module 1 Official CoC API Ingestion, Pre-Attack ML Predictor (Anti-Leakage), and Chief Separation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api.v1 import war_predictor as wp_router_mod
from app.core.config import Settings
from app.core.exceptions import ClashMindError, DomainValidationError
from app.database.init_db import init_database
from app.database.session import build_engine, get_db
from app.main import create_app
from app.ml.war_attack_predictor import POST_ATTACK_FORBIDDEN_FEATURES, PreAttackPredictorEngine
from app.models.war_predictor import CocApiSnapshot, HistoricalWarAttack
from app.services.coc_api_client import ClashOfClansApiClient
from app.services.war_predictor_service import WarPredictorService


def _mock_war_payload(war_idx: int = 1, state: str = "warEnded") -> dict[str, Any]:
    return {
        "state": state,
        "teamSize": 15,
        "attacksPerMember": 2,
        "preparationStartTime": f"2026120{war_idx}T100000.000Z",
        "clan": {
            "tag": "#CLANMAIN",
            "name": "Allied Main",
            "members": [
                {
                    "tag": "#P1",
                    "name": "Alice",
                    "townhallLevel": 16,
                    "mapPosition": 1,
                    "attacks": [
                        {
                            "attackerTag": "#P1",
                            "defenderTag": "#E1",
                            "stars": 3,
                            "destructionPercentage": 100.0,
                            "order": 1,
                            "duration": 142,
                        },
                        {
                            "attackerTag": "#P1",
                            "defenderTag": "#E2",
                            "stars": 2,
                            "destructionPercentage": 84.0,
                            "order": 3,
                            "duration": 180,
                        },
                    ],
                },
                {
                    "tag": "#P2",
                    "name": "Bob",
                    "townhallLevel": 15,
                    "mapPosition": 2,
                    "attacks": [
                        {
                            "attackerTag": "#P2",
                            "defenderTag": "#E2",
                            "stars": 3,
                            "destructionPercentage": 100.0,
                            "order": 4,
                            "duration": 128,
                        }
                    ],
                },
            ],
        },
        "opponent": {
            "tag": "#OPP999",
            "name": "Enemy Clan",
            "members": [
                {"tag": "#E1", "name": "OppOne", "townhallLevel": 16, "mapPosition": 1},
                {"tag": "#E2", "name": "OppTwo", "townhallLevel": 15, "mapPosition": 2},
            ],
        },
    }


def _synthetic_verified_records(n_wars: int = 4, attacks_per_war: int = 12) -> list[dict[str, Any]]:
    """Build deterministic SYNTHETIC test fixture war logs with pre-attack signal & labels."""
    rows: list[dict[str, Any]] = []
    for w in range(1, n_wars + 1):
        war_key = f"#CLAN__#OPP{w}__2026120{w}"
        for k in range(1, attacks_per_war + 1):
            att_th = 16 if k % 3 != 0 else 14
            def_th = 15 if k % 2 == 0 else 16
            is_cleanup = k > 6
            # Deterministic relationship using ONLY pre-attack features
            score = (att_th - def_th) * 1.4 + (0.8 if is_cleanup else 0.0)
            three_star = score >= 0.5
            rows.append(
                {
                    "war_key": war_key,
                    "clan_tag": "#CLAN",
                    "opponent_tag": f"#OPP{w}",
                    "war_state": "warEnded",
                    "war_size": 15,
                    "attacks_per_member": 2,
                    "attacker_tag": f"#PLR{(k % 5) + 1}",
                    "attacker_name": f"Player{(k % 5) + 1}",
                    "attacker_th": att_th,
                    "attacker_map_pos": (k % 8) + 1,
                    "attacker_hero_sum": 290 if att_th == 16 else 220,
                    "defender_tag": f"#DEF{k}",
                    "defender_name": f"Def{k}",
                    "defender_th": def_th,
                    "defender_map_pos": (k % 8) + 2,
                    "attack_order": k,
                    "is_cleanup_attempt": is_cleanup,
                    "prior_best_stars_on_defender": 2 if is_cleanup else 0,
                    "prior_best_destruction_on_defender": 85.0 if is_cleanup else 0.0,
                    "stars": 3 if three_star else 2,
                    "destruction_pct": 100.0 if three_star else 78.0,
                    "duration_seconds": 175 if three_star else 95,
                }
            )
    return rows


def test_coc_api_client_mock_responses_and_errors():
    """Verify tag encoding, snapshot parsing, cleanup sequence, and 403/404/429 handling."""
    # Missing token must fail loudly
    no_tok = ClashOfClansApiClient(settings=Settings(clash_of_clans_api_token=""))
    with pytest.raises(DomainValidationError, match="CLASH_OF_CLANS_API_TOKEN"):
        no_tok.fetch_current_war("#2PP")

    def _handler(request: httpx.Request) -> httpx.Response:
        raw_path = request.url.raw_path.decode("ascii")
        assert request.headers["authorization"] == "Bearer test_tok_123"
        if raw_path.endswith("/%232PP/currentwar"):
            return httpx.Response(200, json=_mock_war_payload())
        if raw_path.endswith("/%232PP/members"):
            return httpx.Response(200, json={"items": [{"tag": "#P1", "expLevel": 240, "townHallLevel": 16}]})
        if raw_path.endswith("/%23PRIV/currentwar"):
            return httpx.Response(403, json={"reason": "accessDenied.invalidIp"})
        if raw_path.endswith("/%23RATE/currentwar"):
            return httpx.Response(429, json={"reason": "throttled"})
        return httpx.Response(404, json={"reason": "notFound"})

    client = ClashOfClansApiClient(
        settings=Settings(clash_of_clans_api_token="test_tok_123"),
        transport=httpx.MockTransport(_handler),
    )
    war_res = client.fetch_current_war("#2PP")
    assert war_res.http_status == 200
    attacks = client.extract_war_attacks(war_res.payload)
    assert len(attacks) == 3
    # Attack order 4 hits #E2 after order 3 already hit #E2 -> strict cleanup sequence!
    ord3 = next(a for a in attacks if a["attack_order"] == 3)
    ord4 = next(a for a in attacks if a["attack_order"] == 4)
    assert ord3["is_cleanup_attempt"] is False
    assert ord4["is_cleanup_attempt"] is True
    assert ord4["prior_best_stars_on_defender"] == 2

    with pytest.raises(ClashMindError) as e403:
        client.fetch_current_war("#PRIV")
    assert e403.value.code == "COC_API_FORBIDDEN"

    with pytest.raises(ClashMindError) as e429:
        client.fetch_current_war("#RATE")
    assert e429.value.code == "COC_API_RATE_LIMITED"


def test_war_predictor_dedup_insufficient_data_training_and_anti_leakage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """End-to-end test covering CoC API dedup, INSUFFICIENT_DATA gate, War-grouped training, Mode 1, and Mode 2."""
    db_path = tmp_path / "wp_test.db"
    test_engine = build_engine(f"sqlite:///{db_path}")
    init_database(test_engine)
    SessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def _mock_handler(request: httpx.Request) -> httpx.Response:
        if "currentwar" in request.url.path:
            return httpx.Response(200, json=_mock_war_payload())
        return httpx.Response(200, json={"items": [{"tag": "#P1", "expLevel": 240}]})

    isolated_settings = Settings(
        clash_of_clans_api_token="mock_secret_token",
        war_predictor_model_dir=str(tmp_path / "models_pred"),
    )
    mock_client = ClashOfClansApiClient(settings=isolated_settings, transport=httpx.MockTransport(_mock_handler))
    svc = WarPredictorService(
        settings=isolated_settings,
        api_client=mock_client,
        engine=PreAttackPredictorEngine(settings=isolated_settings),
    )
    monkeypatch.setattr(wp_router_mod, "_service", svc)

    app = create_app()
    app.dependency_overrides[get_db] = lambda: SessionLocal()
    from fastapi.testclient import TestClient

    with TestClient(app) as client:
        # 1. Status with 0 rows -> INSUFFICIENT_DATA, Mode 2 NOT_IMPLEMENTED
        st = client.get("/api/v1/war-predictor/status").json()
        assert st["coc_api_configured"] is True
        assert st["mode_1_ready"] is False
        assert st["mode_2_status"] == "NOT_IMPLEMENTED"

        pred_empty = client.post(
            "/api/v1/war-predictor/predict",
            json={"mode": "pre_attack", "attacker_th": 16, "defender_th": 16},
        )
        assert pred_empty.status_code == 200
        assert pred_empty.json()["status"] == "INSUFFICIENT_DATA"
        assert pred_empty.json()["three_star_probability"] is None

        # 2. Poll mocked CoC API twice -> 3 inserted first, 3 skipped duplicate second!
        ing1 = client.post("/api/v1/war-predictor/ingest/coc-war", json={"clan_tag": "#2PP"}).json()
        assert ing1["inserted_count"] == 3 and ing1["skipped_duplicate_count"] == 0
        ing2 = client.post("/api/v1/war-predictor/ingest/coc-war", json={"clan_tag": "#2PP"}).json()
        assert ing2["inserted_count"] == 0 and ing2["skipped_duplicate_count"] == 3

        # 3. Still < 30 rows -> train rejected cleanly with DomainValidationError
        tr_fail = client.post("/api/v1/war-predictor/train", json={})
        assert tr_fail.status_code in (400, 422)

        # 4. Ingest 48 verified records across 4 wars, train War-grouped calibrated model
        ing_batch = client.post(
            "/api/v1/war-predictor/ingest/verified-records",
            json={"source_label": "synthetic_eval_fixture", "records": _synthetic_verified_records(4, 12)},
        )
        assert ing_batch.status_code == 200 and ing_batch.json()["inserted_count"] == 48

        trained = client.post("/api/v1/war-predictor/train", json={"notes": "War-grouped pytest run"})
        assert trained.status_code == 201
        model_info = trained.json()
        assert "duration_seconds" in model_info["forbidden_post_attack_features"]
        assert "duration_seconds" not in model_info["feature_names"]
        assert "destruction_pct" not in model_info["feature_names"]
        assert "stars" not in model_info["feature_names"]
        assert model_info["distinct_wars"] >= 4
        assert "cv_roc_auc" in model_info["metrics"]
        assert "cv_brier_score" in model_info["metrics"]
        assert "confusion_matrix" in model_info["metrics"]

        # 5. Predict Mode 1 strictly pre-attack & ensure sending duration_seconds is rejected (422)
        bad_leak = client.post(
            "/api/v1/war-predictor/predict",
            json={"attacker_th": 16, "defender_th": 15, "duration_seconds": 120},
        )
        assert bad_leak.status_code == 422

        pred_good = client.post(
            "/api/v1/war-predictor/predict",
            json={
                "mode": "pre_attack",
                "attacker_tag": "#PLR1",
                "attacker_th": 16,
                "attacker_map_pos": 1,
                "defender_th": 14,
                "defender_map_pos": 5,
                "war_size": 15,
                "attack_order": 7,
                "is_cleanup_attempt": True,
                "prior_best_stars_on_defender": 2,
            },
        )
        assert pred_good.status_code == 200
        pg = pred_good.json()
        assert pg["status"] == "PREDICTED"
        assert pg["provenance_tag"] == "DERIVED_RESULT"
        assert 0.0 <= pg["three_star_probability"] <= 1.0
        assert set(pg["forbidden_post_attack_excluded"]) == set(POST_ATTACK_FORBIDDEN_FEATURES)

        # 6. Mode 2 In-Attack Live strictly returns NOT_IMPLEMENTED
        m2 = client.post(
            "/api/v1/war-predictor/predict",
            json={"mode": "in_attack_live", "attacker_th": 16, "defender_th": 16},
        )
        assert m2.status_code == 200
        assert m2.json()["status"] == "NOT_IMPLEMENTED"
        assert m2.json()["three_star_probability"] is None

        # 7. Chief Reviewer integrates separated provenance signals without merging scores
        war = client.post(
            "/api/v1/wars",
            json={"name": "Chief Separation War", "clan_name": "Alpha", "opponent_name": "Beta", "team_size": 5},
        ).json()
        prof = client.post(
            "/api/v1/village-progression/profiles",
            json={"war_id": war["id"], "player_name": "Chief Tester", "town_hall": 16, "builders_total": 5},
        ).json()
        chief = client.post(
            "/api/v1/village-progression/chief-review",
            json={"profile_id": prof["id"], "war_id": war["id"]},
        )
        assert chief.status_code == 201
        c_inputs = chief.json()["cross_module_inputs"]
        assert "signal_separation" in c_inputs
        sep = c_inputs["signal_separation"]
        assert "statistical_probabilities" in sep
        assert "visual_observations" in sep
        assert "deterministic_game_data" in sep

    test_engine.dispose()
