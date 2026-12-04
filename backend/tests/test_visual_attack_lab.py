"""Comprehensive backend integration and unit tests for Module 2: Visual Counterfactual Attack Lab.

All screenshots, videos, detections, and armies below are clearly labelled SYNTHETIC TEST FIXTURES.
These tests verify contract mechanics, storage safety, persistence, validation invariants,
counterfactual math, and UI/API wiring -- never claiming real-world CoC object detector mAP.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from pydantic import BaseModel
from sqlalchemy.orm import sessionmaker

from app.agents.gemini_provider import GeminiStructuredProvider
from app.api.v1 import visual_lab as visual_lab_router_mod
from app.core.config import Settings
from app.core.exceptions import LLMProviderError
from app.database.init_db import init_database
from app.database.session import build_engine, get_db
from app.main import create_app
from app.vision.storage import LocalVisualStorage


def _make_synthetic_base_png(width: int = 640, height: int = 400, variant: int = 0) -> bytes:
    """Create a synthetic high-contrast RGB test image encoded as PNG bytes."""
    img = np.full((height, width, 3), 42, dtype=np.uint8)
    # Draw synthetic green grass field & rectangular high-contrast structures inside playfield
    cv2.rectangle(img, (40, 40), (width - 40, height - 60), (45, 95, 45), -1)
    shift = (variant % 5) * 18
    for idx, (rx, ry, rw, rh, col) in enumerate(
        [
            (160 + shift, 130, 56, 56, (210, 190, 90)),
            (290, 175 + shift, 64, 64, (230, 120, 70)),
            (410 - shift, 140, 52, 52, (120, 170, 240)),
            (250, 260, 58, 58, (180, 110, 220)),
        ]
    ):
        cv2.rectangle(img, (rx, ry), (rx + rw, ry + rh), col, -1)
        cv2.rectangle(img, (rx, ry), (rx + rw, ry + rh), (250, 250, 250), 2)
        cv2.putText(img, f"B{idx}", (rx + 8, ry + 32), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (20, 20, 20), 2)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_synthetic_jpeg(width: int = 640, height: int = 400, variant: int = 0) -> bytes:
    img = np.full((height, width, 3), 35, dtype=np.uint8)
    cv2.rectangle(img, (70, 70), (540, 330), (50, 110, 60), -1)
    if variant == 0:
        cv2.circle(img, (180, 160), 55, (240, 210, 100), -1)
        cv2.rectangle(img, (340, 140), (480, 250), (220, 90, 90), -1)
    else:
        cv2.rectangle(img, (100, 90), (290, 290), (90, 200, 250), -1)
        cv2.circle(img, (460, 250), 75, (240, 120, 210), -1)
        cv2.line(img, (70, 320), (540, 80), (255, 255, 255), 8)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    assert ok
    return buf.tobytes()


def _make_synthetic_mp4_bytes(tmp_path: Path) -> bytes:
    """Generate a real short MP4 with duplicate stationary frames + 1 shifted frame."""
    vid_path = tmp_path / "synthetic_scout.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(vid_path), fourcc, 10.0, (320, 200))
    assert writer.isOpened()

    frame_a = np.full((200, 320, 3), 40, dtype=np.uint8)
    cv2.rectangle(frame_a, (60, 50), (140, 130), (220, 180, 90), -1)
    frame_b = np.full((200, 320, 3), 40, dtype=np.uint8)
    cv2.rectangle(frame_b, (180, 60), (260, 150), (90, 200, 240), -1)

    for _ in range(12):  # ~1.2s stationary
        writer.write(frame_a)
    for _ in range(10):  # ~1.0s distinct shift
        writer.write(frame_b)
    writer.release()
    return vid_path.read_bytes()


@pytest.fixture()
def isolated_visual_storage(tmp_path: Path):
    """Redirect LocalVisualStorage in router service to an isolated temporary directory."""
    orig_storage = visual_lab_router_mod._service.storage
    orig_live_storage = visual_lab_router_mod._service.live_engine._storage

    temp_settings = Settings(visual_media_dir=str(tmp_path / "visual_media"))
    temp_storage = LocalVisualStorage(settings=temp_settings)
    visual_lab_router_mod._service.storage = temp_storage
    visual_lab_router_mod._service.live_engine._storage = temp_storage
    try:
        yield temp_storage
    finally:
        visual_lab_router_mod._service.storage = orig_storage
        visual_lab_router_mod._service.live_engine._storage = orig_live_storage


def _setup_war_and_session(api_client: TestClient) -> tuple[int, int, int]:
    war_resp = api_client.post(
        "/api/v1/wars",
        json={
            "name": "Synthetic Visual Lab Test War",
            "clan_name": "Alpha",
            "opponent_name": "Omega",
            "team_size": 15,
        },
    )
    assert war_resp.status_code == 201
    war_id = war_resp.json()["id"]

    target_resp = api_client.post(
        "/api/v1/targets",
        json={
            "war_id": war_id,
            "map_position": 1,
            "name": "Omega Anchor #1",
            "town_hall": 16,
            "attack_capacity": 1,
            "is_available": True,
            "stars_earned": 0,
            "destruction_percentage": 0.0,
        },
    )
    assert target_resp.status_code == 201
    target_id = target_resp.json()["id"]

    sess_resp = api_client.post(
        "/api/v1/visual-lab/sessions",
        json={
            "war_id": war_id,
            "enemy_target_id": target_id,
            "title": "Target #1 Visual Scan",
            "input_mode": "screenshot",
        },
    )
    assert sess_resp.status_code == 201
    return war_id, target_id, sess_resp.json()["id"]


def test_screenshot_upload_validation_replace_and_honest_scout(
    api_client: TestClient, isolated_visual_storage: LocalVisualStorage
) -> None:
    _, _, sess_id = _setup_war_and_session(api_client)

    # Capabilities report honestly that automatic CoC model is not bundled
    caps = api_client.get("/api/v1/visual-lab/capabilities").json()
    assert caps["automatic_model_available"] is False
    assert "scattershot" in caps["supported_classes"]

    # Reject non-image spoofed with .png extension
    bad_upload = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images",
        files={"file": ("spoof.png", b"MZ-NOT-A-REAL-PNG-PAYLOAD", "image/png")},
    )
    assert bad_upload.status_code == 422

    # Reject undersized image (<120px)
    tiny_img = np.zeros((50, 50, 3), dtype=np.uint8)
    _, tiny_buf = cv2.imencode(".png", tiny_img)
    tiny_upload = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images",
        files={"file": ("tiny.png", tiny_buf.tobytes(), "image/png")},
    )
    assert tiny_upload.status_code == 422

    # Path traversal check on LocalVisualStorage
    with pytest.raises(Exception):
        isolated_visual_storage.resolve_safe_path("../../etc/passwd")

    # Valid PNG upload + replace with JPG
    png_bytes = _make_synthetic_base_png()
    up1 = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images",
        files={"file": ("../evil/base1.png", png_bytes, "image/png")},
    )
    assert up1.status_code == 201
    asset1 = up1.json()
    assert asset1["width"] == 640
    assert asset1["height"] == 400
    assert ".." not in asset1["original_filename"]

    # Fetch stored image binary safely
    dl1 = api_client.get(asset1["image_url"])
    assert dl1.status_code == 200
    assert dl1.headers["content-type"].startswith("image/png")

    # Replace screenshot cleanly
    jpg_bytes = _make_synthetic_jpeg(variant=1)
    up2 = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images",
        files={"file": ("base2.jpg", jpg_bytes, "image/jpeg")},
    )
    assert up2.status_code == 201
    detail = api_client.get(f"/api/v1/visual-lab/sessions/{sess_id}").json()
    assert detail["active_media"]["id"] == up2.json()["id"]

    # Run Scout Analysis -> never fabricates specific CoC classes when no weights exist
    analyze_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/analyze",
        json={"include_unclassified_proposals": True, "max_proposals": 12},
    )
    assert analyze_resp.status_code == 200
    analyzed = analyze_resp.json()
    assert analyzed["capabilities"]["automatic_model_available"] is False
    for det in analyzed["detections"]:
        assert det["building_class"] == "unclassified_structure"
        assert det["verification_status"] == "needs_classification"
        assert 0.0 <= det["center_x"] <= 1.0
        assert 0.0 <= det["center_y"] <= 1.0


def test_detection_correction_confirmation_and_cc_missing_vs_confirmed_threat_map(
    api_client: TestClient, isolated_visual_storage: LocalVisualStorage
) -> None:
    _, _, sess_id = _setup_war_and_session(api_client)
    api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images",
        files={"file": ("base.png", _make_synthetic_base_png(), "image/png")},
    )

    # Threat map BEFORE any confirmed buildings -> zero coverage & explicit CC missing disclosure
    tm_empty = api_client.get(f"/api/v1/visual-lab/sessions/{sess_id}/threat-map").json()
    assert tm_empty["confirmed_building_count"] == 0
    assert tm_empty["cc_range"]["available"] is False
    assert tm_empty["cc_range"]["status"] == "missing_cc"
    assert tm_empty["cc_range"]["normalized_radius"] is None

    # Add unverified CC -> Threat map MUST withhold CC range until user confirms it
    unv_cc = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/detections",
        json={
            "building_class": "clan_castle",
            "bbox_x": 0.45,
            "bbox_y": 0.45,
            "bbox_w": 0.08,
            "bbox_h": 0.08,
            "confirm_immediately": False,
        },
    )
    assert unv_cc.status_code == 201
    tm_unv = api_client.get(f"/api/v1/visual-lab/sessions/{sess_id}/threat-map").json()
    assert tm_unv["cc_range"]["available"] is False
    assert tm_unv["cc_range"]["status"] == "unverified_cc_provisional"

    # Reclassify/confirm CC + add Town Hall, Scattershot, Inferno Tower, Air Defense
    cc_id = unv_cc.json()["id"]
    patched = api_client.patch(
        f"/api/v1/visual-lab/sessions/{sess_id}/detections/{cc_id}",
        json={"verification_status": "confirmed", "notes": "Verified centered CC"},
    )
    assert patched.status_code == 200
    assert patched.json()["is_manual_override"] is True

    for cls_name, bx, by in [
        ("town_hall", 0.48, 0.40),
        ("scattershot", 0.40, 0.42),
        ("inferno_tower", 0.56, 0.42),
        ("air_defense", 0.34, 0.36),
        ("eagle_artillery", 0.46, 0.54),
    ]:
        res = api_client.post(
            f"/api/v1/visual-lab/sessions/{sess_id}/detections",
            json={
                "building_class": cls_name,
                "bbox_x": bx,
                "bbox_y": by,
                "bbox_w": 0.07,
                "bbox_h": 0.07,
            },
        )
        assert res.status_code == 201

    confirm = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/confirm-detections",
        json={"confirmed_by": "chief_tester"},
    )
    assert confirm.status_code == 200
    assert len(confirm.json()["confirmed_buildings"]) == 6

    tm_full = api_client.get(f"/api/v1/visual-lab/sessions/{sess_id}/threat-map").json()
    assert tm_full["confirmed_building_count"] == 6
    assert tm_full["mechanics_version"] == "coc_home_village_2026.1"
    assert tm_full["cc_range"]["available"] is True
    assert tm_full["cc_range"]["trigger_range_tiles"] == 12.0
    assert tm_full["cc_range"]["normalized_radius"] > 0.0
    assert len(tm_full["overlapping_zones"]) >= 1
    assert len(tm_full["candidate_entry_zones"]) == 8


def test_full_strategy_red_team_critic_validator_counterfactual_and_blueprint_workflow(
    api_client: TestClient, isolated_visual_storage: LocalVisualStorage
) -> None:
    _, _, sess_id = _setup_war_and_session(api_client)
    api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images",
        files={"file": ("base.png", _make_synthetic_base_png(), "image/png")},
    )

    for cls_name, bx, by in [
        ("town_hall", 0.48, 0.44),
        ("clan_castle", 0.42, 0.48),
        ("scattershot", 0.36, 0.40),
        ("inferno_tower", 0.56, 0.46),
        ("air_defense", 0.32, 0.32),
        ("air_defense", 0.62, 0.34),
        ("eagle_artillery", 0.48, 0.60),
    ]:
        api_client.post(
            f"/api/v1/visual-lab/sessions/{sess_id}/detections",
            json={
                "building_class": cls_name,
                "bbox_x": bx,
                "bbox_y": by,
                "bbox_w": 0.07,
                "bbox_h": 0.07,
            },
        )
    api_client.post(f"/api/v1/visual-lab/sessions/{sess_id}/confirm-detections", json={})

    # Configure player army
    army_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/army",
        json={
            "troop_capacity_limit": 320,
            "spell_capacity_limit": 11,
            "troops": [
                {"name": "Dragon", "quantity": 10, "level": 11},
                {"name": "Balloon", "quantity": 12, "level": 11},
                {"name": "Healer", "quantity": 4, "level": 9},
            ],
            "heroes": [
                {"name": "Barbarian King", "level": 95, "equipment": []},
                {"name": "Archer Queen", "level": 95, "equipment": []},
                {"name": "Grand Warden", "level": 70, "equipment": []},
                {"name": "Royal Champion", "level": 45, "equipment": []},
            ],
            "spells": [
                {"name": "Rage", "quantity": 3, "level": 6},
                {"name": "Freeze", "quantity": 4, "level": 7},
                {"name": "Poison", "quantity": 1, "level": 10},
            ],
            "siege_machines": [{"name": "Battle Blimp", "quantity": 1, "level": 5}],
            "clan_castle_troops": [],
            "strategy_preference": "air",
        },
    )
    assert army_resp.status_code == 200
    assert army_resp.json()["computed_troop_housing"] == 10 * 20 + 12 * 5 + 4 * 14

    # Generate competing strategies
    strat_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/strategies/generate",
        json={"max_strategies": 3, "use_llm_enrichment": False},
    )
    assert strat_resp.status_code == 200
    strategies = strat_resp.json()
    assert len(strategies) >= 2
    strat_id = strategies[0]["id"]
    # Verify all 6 explanations populated & relative spell windows used (no fake second predictions)
    assert "why_entry_point" in strategies[0]["explanations"]
    assert "why_army_composition" in strategies[0]["explanations"]
    assert len(strategies[0]["spell_stages"]) == 3

    # Red Team analysis -> predicted trap zones must NEVER be CONFIRMED_TRAP on static image
    rt_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/red-team",
        json={"strategy_id": strat_id},
    )
    assert rt_resp.status_code == 200
    findings = rt_resp.json()
    assert len(findings) >= 1
    assert all(f["trap_classification"] != "CONFIRMED_TRAP" for f in findings)
    assert any(f["trap_classification"] == "PREDICTED_TRAP_ZONE" for f in findings)

    # Critic review
    critic_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/critic-review",
        json={"strategy_id": strat_id},
    )
    assert critic_resp.status_code == 200
    assert critic_resp.json()["review_status"] in {"accept", "revise", "reject"}

    # Deterministic Validator
    val_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/validate",
        json={"strategy_id": strat_id},
    )
    assert val_resp.status_code == 200
    assert val_resp.json()["status"] in {"VALID", "VALID_WITH_WARNINGS"}

    # Execute ALL 8 Counterfactual scenario types while verifying baseline remains unchanged
    all_scenarios = [
        "entry_blocked",
        "troop_unavailable",
        "tank_removed",
        "opposite_side_entry",
        "avoid_trap_zone",
        "early_cc_trigger",
        "key_defense_active",
        "funnel_fails",
    ]
    for sc in all_scenarios:
        cf_resp = api_client.post(
            f"/api/v1/visual-lab/sessions/{sess_id}/counterfactuals",
            json={"baseline_strategy_id": strat_id, "scenario_type": sc, "troop_name": "Balloon"},
        )
        assert cf_resp.status_code == 200
        cf = cf_resp.json()
        assert cf["provenance_tag"] == "HYPOTHETICAL_SCENARIO"
        assert len(cf["changed_decisions"]) >= 1
        assert "NOT claimed" in cf["comparison_delta"]["outcome_claim_disclosure"]

    # Blueprint generation
    bp_resp = api_client.get(
        f"/api/v1/visual-lab/sessions/{sess_id}/blueprint",
        params={"strategy_id": strat_id},
    )
    assert bp_resp.status_code == 200
    layers = bp_resp.json()["layers"]
    assert layers["coordinate_system"] == "normalized_0_to_1"
    assert len(layers["buildings"]) == 7
    assert layers["cc_range"]["available"] is True
    assert len(layers["main_route"]) >= 2
    assert len(layers["spell_markers"]) == 3


def test_deterministic_validator_rejects_over_capacity_missing_info_and_cross_war_leakage(
    api_client: TestClient,
    isolated_db_session,
    isolated_visual_storage: LocalVisualStorage,
) -> None:
    # Check cross-war EnemyTarget rejection at session creation
    war1 = api_client.post("/api/v1/wars", json={"name": "W1", "clan_name": "A", "opponent_name": "B"}).json()
    war2 = api_client.post("/api/v1/wars", json={"name": "W2", "clan_name": "C", "opponent_name": "D"}).json()
    t2 = api_client.post(
        "/api/v1/targets",
        json={"war_id": war2["id"], "map_position": 1, "name": "W2 Target", "town_hall": 15},
    ).json()
    cross_sess = api_client.post(
        "/api/v1/visual-lab/sessions",
        json={"war_id": war1["id"], "enemy_target_id": t2["id"], "title": "Illegal Cross War"},
    )
    assert cross_sess.status_code == 422

    # Valid session in War 1 with zero confirmed buildings & exceeding camp capacity
    sess = api_client.post(
        "/api/v1/visual-lab/sessions",
        json={"war_id": war1["id"], "title": "Capacity Violation Test"},
    ).json()
    sid = sess["id"]

    # Save over-capacity army (400 housing vs 200 cap)
    api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/army",
        json={
            "troop_capacity_limit": 200,
            "spell_capacity_limit": 4,
            "troops": [{"name": "Dragon", "quantity": 20, "level": 10}],  # 400 > 200!
            "heroes": [],
            "spells": [{"name": "Rage", "quantity": 3, "level": 5}],  # 6 > 4!
            "siege_machines": [],
            "clan_castle_troops": [],
            "strategy_preference": "air",
        },
    )
    strats = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/strategies/generate",
        json={"max_strategies": 2, "use_llm_enrichment": False},
    ).json()
    val = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/validate",
        json={"strategy_id": strats[0]["id"]},
    ).json()
    assert val["status"] == "INVALID"
    assert len(val["blocking_errors"]) >= 2

    # Now fix capacity cleanly, still ZERO confirmed buildings -> NEEDS_MORE_INFORMATION
    api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/army",
        json={
            "troop_capacity_limit": 300,
            "spell_capacity_limit": 11,
            "troops": [{"name": "Dragon", "quantity": 10, "level": 10}],
            "heroes": [],
            "spells": [{"name": "Rage", "quantity": 2, "level": 5}],
            "siege_machines": [],
            "clan_castle_troops": [],
            "strategy_preference": "air",
        },
    )
    strats2 = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/strategies/generate",
        json={"max_strategies": 2, "use_llm_enrichment": False},
    ).json()
    val2 = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/validate",
        json={"strategy_id": strats2[0]["id"]},
    ).json()
    assert val2["status"] == "NEEDS_MORE_INFORMATION"


def test_video_frame_extraction_dedup_and_websocket_live_callouts(
    api_client: TestClient, tmp_path: Path, isolated_visual_storage: LocalVisualStorage
) -> None:
    _, _, sess_id = _setup_war_and_session(api_client)
    mp4_bytes = _make_synthetic_mp4_bytes(tmp_path)

    up_vid = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/videos",
        files={"file": ("scout_vid.mp4", mp4_bytes, "video/mp4")},
    )
    assert up_vid.status_code == 201
    assert up_vid.json()["media_type"] == "video"

    proc_vid = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/videos/process",
        json={"media_asset_id": up_vid.json()["id"], "sample_fps": 2.0, "max_frames": 8},
    )
    assert proc_vid.status_code == 200
    frames = proc_vid.json()
    assert len(frames) >= 2
    assert any(f["is_duplicate"] for f in frames)  # stationary frames deduplicated!
    assert any(not f["is_duplicate"] for f in frames)

    # Setup confirmed layout & strategy so WebSocket emits grounded callouts
    for cls_name, bx, by in [("town_hall", 0.5, 0.5), ("scattershot", 0.38, 0.42)]:
        api_client.post(
            f"/api/v1/visual-lab/sessions/{sess_id}/detections",
            json={"building_class": cls_name, "bbox_x": bx, "bbox_y": by, "bbox_w": 0.08, "bbox_h": 0.08},
        )
    api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/army",
        json={
            "troop_capacity_limit": 300,
            "spell_capacity_limit": 11,
            "troops": [{"name": "Dragon", "quantity": 12, "level": 10}],
            "heroes": [{"name": "Barbarian King", "level": 80, "equipment": []}],
            "spells": [{"name": "Freeze", "quantity": 2, "level": 7}],
            "siege_machines": [],
            "clan_castle_troops": [],
            "strategy_preference": "air",
        },
    )
    strats = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/strategies/generate",
        json={"max_strategies": 2, "use_llm_enrichment": False},
    ).json()

    # Live WebSocket stream test
    frame1 = _make_synthetic_jpeg(variant=0)
    frame2 = _make_synthetic_jpeg(variant=3)
    with api_client.websocket_connect(f"/api/v1/visual-lab/sessions/{sess_id}/live") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "session_ready"

        ws.send_json({"type": "select_strategy", "strategy_id": strats[0]["id"]})
        ack = ws.receive_json()
        assert ack["type"] == "control_ack"

        ws.send_bytes(frame1)
        res1 = ws.receive_json()
        assert res1["type"] == "callout"
        assert res1["callout"]["processing_mode"] == "opencv_dhash_stage_advisor"

        # Identical stationary frame -> explicit uncertain/unchanged frame callout
        ws.send_bytes(frame1)
        res_dup = ws.receive_json()
        assert res_dup["type"] == "callout"
        assert res_dup["callout"]["is_uncertain"] is True

        # Shifted scene frame -> advances stage
        ws.send_bytes(frame2)
        res2 = ws.receive_json()
        assert res2["type"] == "callout"
        assert res2["callout"]["is_uncertain"] is False

        ws.send_json({"type": "stop"})
        stopped = ws.receive_json()
        assert stopped["type"] == "stopped"


def test_sqlite_restart_persistence_and_gemini_failure_modes(
    tmp_path: Path, isolated_visual_storage: LocalVisualStorage
) -> None:
    db_file = tmp_path / "restart_visual.db"
    eng1 = build_engine(f"sqlite:///{db_file}")
    init_database(eng1)
    sl1 = sessionmaker(bind=eng1, autoflush=False, autocommit=False, expire_on_commit=False)

    app1 = create_app()
    app1.dependency_overrides[get_db] = lambda: (db := sl1()) and db  # simple generator below

    def gen1():
        d = sl1()
        try:
            yield d
        finally:
            d.close()

    app1.dependency_overrides[get_db] = gen1
    with TestClient(app1) as c1:
        war_id, _, sess_id = _setup_war_and_session(c1)
        c1.post(
            f"/api/v1/visual-lab/sessions/{sess_id}/images",
            files={"file": ("persist.png", _make_synthetic_base_png(), "image/png")},
        )
        c1.post(
            f"/api/v1/visual-lab/sessions/{sess_id}/detections",
            json={"building_class": "town_hall", "bbox_x": 0.45, "bbox_y": 0.45, "bbox_w": 0.08, "bbox_h": 0.08},
        )
        c1.post(f"/api/v1/visual-lab/sessions/{sess_id}/confirm-detections", json={})
    eng1.dispose()

    # Simulate backend restart with brand new FastAPI instance + SQLite engine
    eng2 = build_engine(f"sqlite:///{db_file}")
    init_database(eng2)
    sl2 = sessionmaker(bind=eng2, autoflush=False, autocommit=False, expire_on_commit=False)

    def gen2():
        d = sl2()
        try:
            yield d
        finally:
            d.close()

    app2 = create_app()
    app2.dependency_overrides[get_db] = gen2
    with TestClient(app2) as c2:
        listed = c2.get(f"/api/v1/visual-lab/sessions?war_id={war_id}").json()
        assert len(listed) == 1
        detail = c2.get(f"/api/v1/visual-lab/sessions/{sess_id}").json()
        assert detail["confirmed_layout"]["confirmed_buildings"][0]["building_class"] == "town_hall"
    eng2.dispose()

    # Gemini Provider error handling tests (unconfigured, APIError, Timeout, Malformed JSON, Valid JSON)
    class _DummySchema(BaseModel):
        note: str

    unconf = GeminiStructuredProvider(Settings(gemini_api_key=""))
    assert unconf.is_configured() is False
    assert unconf.provider_status().mode == "deterministic_baseline"
    with pytest.raises(LLMProviderError):
        unconf.generate_structured(
            system_instruction="sys", prompt="p", response_schema=_DummySchema
        )

    def _factory_malformed(_key: str, _to: float):
        return SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **_kw: SimpleNamespace(parsed=None, text="{not_valid_json")
            )
        )

    mal_provider = GeminiStructuredProvider(
        Settings(gemini_api_key="fake-test-key"), client_factory=_factory_malformed
    )
    with pytest.raises(LLMProviderError, match="malformed JSON"):
        mal_provider.generate_structured(
            system_instruction="sys", prompt="p", response_schema=_DummySchema
        )

    def _factory_timeout(_key: str, _to: float):
        def _raise_timeout(**_kw):
            raise TimeoutError("simulated timeout")

        return SimpleNamespace(models=SimpleNamespace(generate_content=_raise_timeout))

    to_provider = GeminiStructuredProvider(
        Settings(gemini_api_key="fake-test-key"), client_factory=_factory_timeout
    )
    with pytest.raises(LLMProviderError, match="timed out"):
        to_provider.generate_structured(
            system_instruction="sys", prompt="p", response_schema=_DummySchema
        )

    def _factory_api_err(_key: str, _to: float):
        def _raise_api(**_kw):
            raise genai_errors.APIError(429, {"error": {"message": "rate limit"}})

        return SimpleNamespace(models=SimpleNamespace(generate_content=_raise_api))

    api_err_provider = GeminiStructuredProvider(
        Settings(gemini_api_key="fake-test-key"), client_factory=_factory_api_err
    )
    with pytest.raises(LLMProviderError, match="Gemini API call failed"):
        api_err_provider.generate_structured(
            system_instruction="sys", prompt="p", response_schema=_DummySchema
        )

    def _factory_ok(_key: str, _to: float):
        return SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **_kw: SimpleNamespace(
                    parsed=None, text='{"note": "Valid Gemini structured output"}'
                )
            )
        )

    ok_provider = GeminiStructuredProvider(
        Settings(gemini_api_key="fake-test-key"), client_factory=_factory_ok
    )
    parsed_res = ok_provider.generate_structured(
        system_instruction="sys", prompt="p", response_schema=_DummySchema
    )
    assert parsed_res.note == "Valid Gemini structured output"


def test_screenshot_transform_crop_rotate_and_preserves_original(
    api_client: TestClient, isolated_visual_storage: LocalVisualStorage
) -> None:
    _, _, sess_id = _setup_war_and_session(api_client)
    up_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images",
        files={"file": ("orig_base.png", _make_synthetic_base_png(640, 400), "image/png")},
    )
    assert up_resp.status_code == 201
    orig_id = up_resp.json()["id"]

    tr_resp = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images/{orig_id}/transform",
        json={"rotate_degrees": 90, "crop_x": 0.1, "crop_y": 0.1, "crop_w": 0.8, "crop_h": 0.8},
    )
    assert tr_resp.status_code == 201
    transformed = tr_resp.json()
    assert transformed["id"] != orig_id
    assert transformed["is_active"] is True
    assert transformed["width"] == 320  # 400 * 0.8 after 90-degree rotation
    assert transformed["height"] == 512  # 640 * 0.8

    # Both original file & transformed working copy remain accessible on disk/detail
    detail = api_client.get(f"/api/v1/visual-lab/sessions/{sess_id}").json()
    assert len(detail["media_assets"]) == 2
    assert detail["active_media"]["id"] == transformed["id"]


def test_multimodal_scout_agent_test_double_timeout_fallback_and_report_persistence(
    api_client: TestClient, isolated_visual_storage: LocalVisualStorage
) -> None:
    from app.agents.scout_vision_agent import ScoutVisionAgent
    from app.vision.detector import HonestOpenCVScoutDetector

    # 1. Explicit SYNTHETIC TEST DOUBLE simulating configured Gemini Multimodal Vision API
    captured_parts: list[object] = []

    def _multimodal_ok_factory(_key: str, _to: float):
        def _gen(**kwargs):
            captured_parts.append(kwargs.get("contents"))
            payload_json = """{
              "town_hall_level_estimate": 13,
              "base_archetype_layout": "Centralized Box",
              "symmetry_assessment": "Symmetric core compartment with exposed lower Town Hall",
              "wall_and_compartment_notes": "Closed center compartments around Eagle & Inferno core",
              "central_structures": ["Clan Castle", "Inferno Tower", "Eagle Artillery"],
              "exposed_structures": ["Town Hall", "Scattershot"],
              "possible_entry_directions": ["South-East (4-5 o'clock)"],
              "funnel_opportunities": ["Trim outer collectors SW & SE"],
              "uncertain_or_obscured_areas": ["Hidden traps unobservable"],
              "structures": [
                {"building_class": "town_hall", "label": "Town Hall 13", "bbox_x": 0.48, "bbox_y": 0.64, "bbox_w": 0.08, "bbox_h": 0.10, "confidence": 0.91, "estimated_level": 13, "evidence_note": "Blue TH13 fortress lower core"},
                {"building_class": "eagle_artillery", "label": "Eagle Artillery", "bbox_x": 0.48, "bbox_y": 0.28, "bbox_w": 0.07, "bbox_h": 0.08, "confidence": 0.87, "estimated_level": 4, "evidence_note": "Upper core eagle"},
                {"building_class": "clan_castle", "label": "Clan Castle", "bbox_x": 0.48, "bbox_y": 0.44, "bbox_w": 0.07, "bbox_h": 0.08, "confidence": 0.85, "estimated_level": null, "evidence_note": "Central clan badge structure"}
              ]
            }"""
            return SimpleNamespace(parsed=None, text=payload_json)

        return SimpleNamespace(models=SimpleNamespace(generate_content=_gen))

    gemini_mock = GeminiStructuredProvider(
        Settings(gemini_api_key="synthetic-test-key", gemini_model="gemini-test-vision"),
        client_factory=_multimodal_ok_factory,
    )
    scout = ScoutVisionAgent(detector=HonestOpenCVScoutDetector(), gemini_provider=gemini_mock)

    img = cv2.imdecode(np.frombuffer(_make_synthetic_base_png(), dtype=np.uint8), cv2.IMREAD_COLOR)
    res = scout.analyze_image(img, include_unclassified_proposals=False, max_proposals=12)
    assert res["image_passed_to_model"] is True
    assert len(captured_parts) == 1
    assert isinstance(captured_parts[0], list) and len(captured_parts[0]) == 2  # [Part(image), prompt]
    assert res["provider_used"] == "gemini_vision:gemini-test-vision"
    assert len(res["candidates"]) == 3
    # Crucially, multimodal vision predictions NEVER auto-mark as confirmed without human review
    assert all(c.observation_status == "PROBABLE" for c in res["candidates"])
    assert all(c.verification_status == "unverified" for c in res["candidates"])

    # 2. Gemini timeout gracefully degrades to DEGRADED_PROVIDER_FALLBACK + OpenCV ROIs
    def _timeout_factory(_key: str, _to: float):
        def _raise(**_kw):
            raise TimeoutError("vision request timed out")

        return SimpleNamespace(models=SimpleNamespace(generate_content=_raise))

    scout_to = ScoutVisionAgent(
        detector=HonestOpenCVScoutDetector(),
        gemini_provider=GeminiStructuredProvider(Settings(gemini_api_key="k"), client_factory=_timeout_factory),
    )
    res_to = scout_to.analyze_image(img, include_unclassified_proposals=True, max_proposals=12)
    assert res_to["provider_error"] is not None
    assert "falling back" in res_to["provider_error"]
    assert all(c.building_class == "unclassified_structure" for c in res_to["candidates"])

    # 3. Verify ScoutReport endpoint & persistence via API
    _, _, sess_id = _setup_war_and_session(api_client)
    api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images",
        files={"file": ("scout_rep.png", _make_synthetic_base_png(), "image/png")},
    )
    an_resp = api_client.post(f"/api/v1/visual-lab/sessions/{sess_id}/analyze", json={})
    assert an_resp.status_code == 200
    body = an_resp.json()
    assert body["scout_report"] is not None
    assert "limitations" in body["scout_report"]["report"]
    rep_get = api_client.get(f"/api/v1/visual-lab/sessions/{sess_id}/scout-report")
    assert rep_get.status_code == 200


def test_orchestrate_pipeline_end_to_end_and_real_base_screenshot(
    api_client: TestClient, isolated_visual_storage: LocalVisualStorage
) -> None:
    _, _, sess_id = _setup_war_and_session(api_client)
    api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/images",
        files={"file": ("e2e_base.png", _make_synthetic_base_png(), "image/png")},
    )
    # 1. Calling orchestrate BEFORE army config should honestly block at Tactical stage without fake strategy
    blocked = api_client.post(f"/api/v1/visual-lab/sessions/{sess_id}/orchestrate", json={}).json()
    assert blocked["status"] == "BLOCKED_MISSING_ARMY"
    assert any(s["stage"] == "TACTICIAN" and s["status"] == "SKIPPED" for s in blocked["steps"])

    # 2. Confirm core buildings & configure real Army with TH context + hero equipment + objective
    for cls_name, bx, by in [
        ("town_hall", 0.50, 0.52),
        ("clan_castle", 0.48, 0.42),
        ("scattershot", 0.36, 0.38),
        ("inferno_tower", 0.62, 0.44),
        ("eagle_artillery", 0.50, 0.28),
        ("air_defense", 0.28, 0.68),
    ]:
        api_client.post(
            f"/api/v1/visual-lab/sessions/{sess_id}/detections",
            json={
                "building_class": cls_name,
                "bbox_x": bx,
                "bbox_y": by,
                "bbox_w": 0.07,
                "bbox_h": 0.07,
                "confirm_immediately": True,
            },
        )

    api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/army",
        json={
            "player_town_hall": 15,
            "target_town_hall": 15,
            "attack_objective": "3_star_push",
            "troop_capacity_limit": 300,
            "spell_capacity_limit": 11,
            "troops": [
                {"name": "Dragon", "quantity": 10, "level": 10},
                {"name": "Balloon", "quantity": 14, "level": 10},
            ],
            "heroes": [
                {"name": "Barbarian King", "level": 85, "available": True, "equipment": ["Giant Gauntlet", "Rage Vial"]},
                {"name": "Archer Queen", "level": 85, "available": True, "equipment": ["Magic Mirror", "Frozen Arrow"]},
                {"name": "Royal Champion", "level": 35, "available": False, "equipment": []},
            ],
            "spells": [
                {"name": "Rage", "quantity": 3, "level": 6},
                {"name": "Freeze", "quantity": 4, "level": 7},
                {"name": "Poison", "quantity": 1, "level": 8},
            ],
            "siege_machines": [{"name": "Battle Blimp", "quantity": 1, "level": 4}],
            "clan_castle_troops": [],
            "strategy_preference": "air",
        },
    )

    # 3. Full orchestrated pipeline executes Scout -> Threat -> Tactician -> Red Team -> Critic -> Validator -> Blueprint
    orch = api_client.post(
        f"/api/v1/visual-lab/sessions/{sess_id}/orchestrate",
        json={"max_revisions": 2, "use_llm_enrichment": False, "run_default_counterfactual": True},
    )
    assert orch.status_code == 200
    orch_body = orch.json()
    assert orch_body["status"] == "COMPLETED"
    stages_run = [s["stage"] for s in orch_body["steps"]]
    assert {"SCOUT", "THREAT_INTELLIGENCE", "TACTICIAN", "RED_TEAM", "CRITIC", "VALIDATOR", "COUNTERFACTUAL", "BLUEPRINT"}.issubset(
        set(stages_run)
    )
    # Royal Champion had available=False -> excluded cleanly from hero sequence and valid
    detail = api_client.get(f"/api/v1/visual-lab/sessions/{sess_id}").json()
    assert detail["latest_blueprint"] is not None
    bp_layers = detail["latest_blueprint"]["layers"]
    assert len(bp_layers["hero_markers"]) == 2
    assert len(bp_layers["siege_path"]) == 2

    # 4. Validate OpenCV detector produces discrete bounded ROIs on real workspace screenshot when present
    real_shot = Path(__file__).resolve().parents[1] / "data" / "visual_media" / "session_4" / "7cf62f95d032486e8b8ddd255e7f7308.jpg"
    if real_shot.exists():
        real_bgr = cv2.imread(str(real_shot))
        assert real_bgr is not None
        from app.vision.detector import HonestOpenCVScoutDetector

        real_rois = HonestOpenCVScoutDetector().detect(real_bgr, max_proposals=20)
        assert len(real_rois) >= 8
        for roi in real_rois:
            assert roi.building_class == "unclassified_structure"
            assert roi.observation_status == "UNCERTAIN"
            assert 0.0 <= roi.bbox_x <= 1.0 and 0.0 <= roi.bbox_y <= 1.0
