"""Tests for Phase 2-6 External Repository Integrations (Vision, Similar-Base, Deploy-Zone, Game Data, Ref Audit)."""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from app.agents.battle_tactician import compute_army_metrics
from app.domain.coc_game_data import CocGameDataRegistry, get_game_data_registry
from app.domain.external_strategy_references import get_external_strategy_reference_audits
from app.models.visual_lab import ArmyConfiguration
from app.vision.coc_yolov8_adapter import (
    DEFAULT_COC_YOLO_PATH,
    DEFAULT_COC_YOLO_SHA_PATH,
    CocBaseRecognitionYoloAdapter,
    get_audited_detector_registry,
)
from app.vision.deploy_zone_adapter import DeployZoneSegmentationAdapter
from app.vision.detector import build_building_detector
from app.vision.similar_base_matcher import SimilarBaseProcrustesMatcher


def _make_synthetic_base_png() -> bytes:
    img = np.full((400, 640, 3), 42, dtype=np.uint8)
    cv2.rectangle(img, (40, 40), (600, 340), (45, 95, 45), -1)
    cv2.rectangle(img, (280, 170), (340, 230), (220, 180, 70), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_yolov8_adapter_integrity_and_capability_contract():
    """Verify Apache-2.0 YOLOv8s model weights SHA-256 & audited detector registry honesty."""
    assert DEFAULT_COC_YOLO_PATH.exists(), "Apache-2.0 YOLOv8s weights missing at backend/models/"
    assert DEFAULT_COC_YOLO_SHA_PATH.exists(), "SHA-256 manifest missing"
    expected_sha = DEFAULT_COC_YOLO_SHA_PATH.read_text(encoding="utf-8").strip().upper()
    actual_sha = hashlib.sha256(DEFAULT_COC_YOLO_PATH.read_bytes()).hexdigest().upper()
    assert actual_sha == expected_sha

    adapter = CocBaseRecognitionYoloAdapter()
    avail, reason = adapter.is_available()
    has_ultralytics = importlib.util.find_spec("ultralytics") is not None
    caps = adapter.get_capabilities()
    assert "Apache-2.0" in caps.model_license
    assert "town_hall" in caps.supported_classes
    assert "scattershot" not in caps.supported_classes

    registry = get_audited_detector_registry()
    by_id = {r["adapter_id"]: r for r in registry}
    if has_ultralytics:
        assert avail is True
        assert "Apache-2.0" in reason
        assert caps.detector_mode == "coc_base_rec_yolov8s_apache2"
        assert by_id["coc_base_rec_yolov8s_apache2"]["available"] is True
    else:
        assert avail is False
        assert "ultralytics/torch runtime unavailable" in reason
        assert caps.detector_mode == "coc_base_rec_yolov8s_unavailable"
        assert by_id["coc_base_rec_yolov8s_apache2"]["available"] is False
    assert by_id["neuralrajath_yolov8_detection"]["available"] is False
    assert by_id["nihatxp_deploy_zone_onnx"]["available"] is False

    # Default build_building_detector() must stay honest OpenCV when COC_DETECTOR_MODEL_PATH == ""
    default_det = build_building_detector()
    assert default_det.get_capabilities().automatic_model_available is False


def test_yolov8_adapter_runs_on_real_workspace_screenshot_and_preserves_unverified():
    """When an actual CoC screenshot is present in backend/data/visual_media, run real YOLOv8s inference."""
    sample_jpgs = list((Path(__file__).resolve().parent.parent / "data" / "visual_media").glob("*/*.jpg"))
    adapter = CocBaseRecognitionYoloAdapter()
    if sample_jpgs and adapter.is_available()[0]:
        bgr = cv2.imread(str(sample_jpgs[0]))
        assert bgr is not None
        cands = adapter.detect(bgr, include_unclassified_proposals=False, max_proposals=40)
        assert len(cands) > 0
        # Singleton cap: <= 1 Town Hall, <= 1 Clan Castle, <= 1 Eagle Artillery
        th_cnt = sum(1 for c in cands if c.building_class == "town_hall")
        cc_cnt = sum(1 for c in cands if c.building_class == "clan_castle")
        assert th_cnt <= 1
        assert cc_cnt <= 1
        for c in cands:
            assert c.verification_status == "unverified"
            assert c.detection_source == "coc_base_rec_yolov8s_apache2"
            assert 0.0 <= c.center_x <= 1.0 and 0.0 <= c.center_y <= 1.0


def test_similar_base_matcher_guards_and_hungarian_procrustes():
    """Verify TH anchor guard, insufficient detections guard, and Procrustes matching against 205 layouts."""
    matcher = SimilarBaseProcrustesMatcher()

    no_th = matcher.find_similar_bases(
        [{"building_class": "inferno_tower", "center_x": 0.4, "center_y": 0.4}]
    )
    assert no_th["status"] == "AWAITING_TOWN_HALL_ANCHOR"
    assert no_th["matches"] == []

    too_few = matcher.find_similar_bases(
        [
            {"building_class": "town_hall", "center_x": 0.5, "center_y": 0.5},
            {"building_class": "inferno_tower", "center_x": 0.4, "center_y": 0.4},
        ]
    )
    assert too_few["status"] == "INSUFFICIENT_DETECTIONS"

    matched = matcher.find_similar_bases(
        [
            {"building_class": "town_hall", "center_x": 0.50, "center_y": 0.50},
            {"building_class": "inferno_tower", "center_x": 0.43, "center_y": 0.45},
            {"building_class": "inferno_tower", "center_x": 0.57, "center_y": 0.45},
            {"building_class": "eagle_artillery", "center_x": 0.50, "center_y": 0.62},
            {"building_class": "air_defense", "center_x": 0.36, "center_y": 0.42},
            {"building_class": "x_bow", "center_x": 0.44, "center_y": 0.55},
        ],
        top_k=3,
    )
    assert matched["status"] == "MATCHED"
    assert matched["reference_count"] == 205
    assert len(matched["matches"]) == 3
    assert matched["matches"][0]["disparity"] <= matched["matches"][1]["disparity"]


def test_deploy_zone_adapter_honesty_onnx_mock_and_provisional_hull(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Verify purchase-gated status without weights, ONNX path with mock session, and 1-tile fallback."""
    adapter = DeployZoneSegmentationAdapter()
    status = adapter.get_status()
    assert status["model_available"] is False
    assert status["license_status"] == "BLOCKED_BY_LICENCE_PURCHASE_REQUIRED"

    # Empty buildings returns MISSING_INFORMATION cleanly
    empty_dz = adapter.estimate_from_confirmed_buildings([])
    assert empty_dz["provenance_tag"] == "MISSING_INFORMATION"

    # Provisional 1-tile no-deploy hull checks marker inside vs outside perimeter
    dz = adapter.estimate_from_confirmed_buildings(
        [
            {"building_class": "town_hall", "bbox_x": 0.45, "bbox_y": 0.45, "bbox_w": 0.09, "bbox_h": 0.09},
            {"building_class": "inferno_tower", "bbox_x": 0.35, "bbox_y": 0.45, "bbox_w": 0.07, "bbox_h": 0.07},
        ],
        marker_points=[(0.49, 0.49), (0.05, 0.05)],
    )
    assert dz["mode"] == "provisional_confirmed_footprint_estimate"
    assert dz["provenance_tag"] == "HYPOTHETICAL_SCENARIO"
    assert len(dz["no_deploy_polygons"]) >= 1
    assert dz["deployable_markers_check"][0]["status"] == "NO_DEPLOY_COLLISION"
    assert dz["deployable_markers_check"][1]["status"] == "DEPLOYABLE_PERIMETER_OK"

    # Mocked ONNX session execution when valid file exists
    fake_onnx = tmp_path / "deploy_zone.onnx"
    fake_onnx.write_bytes(b"fake_onnx")

    class _FakeSess:
        def get_inputs(self):
            return [SimpleNamespace(name="images", shape=[1, 3, 64, 64])]

        def run(self, _out, feed):
            assert "images" in feed
            mask = np.zeros((1, 1, 64, 64), dtype=np.float32)
            mask[0, 0, 16:48, 16:48] = 0.9
            return [mask]

    import onnxruntime

    monkeypatch.setattr(onnxruntime, "InferenceSession", lambda *args, **kwargs: _FakeSess())
    custom_settings = SimpleNamespace(coc_deploy_zone_model_path=str(fake_onnx))
    onnx_adapter = DeployZoneSegmentationAdapter(settings=custom_settings)  # type: ignore[arg-type]
    assert onnx_adapter.get_status()["model_available"] is True
    out = onnx_adapter.analyze_image_onnx(np.zeros((120, 160, 3), dtype=np.uint8))
    assert out["mode"] == "onnx_deploy_zone_segmentation"
    assert out["provenance_tag"] == "DERIVED_RESULT"
    assert len(out["no_deploy_polygons"]) >= 1


def test_mit_game_data_registry_and_external_reference_audit(api_client):
    """Verify MIT clash-of-clans-data lookup, TH19 honesty, and TH18 reference provenance endpoints."""
    reg: CocGameDataRegistry = get_game_data_registry()
    meta = reg.get_metadata()
    assert meta["code_data_license"].startswith("MIT")
    assert meta["source_version"] == "0.19.1"

    rr = reg.lookup("Root Rider", group="troops")
    assert rr is not None and rr["housingSpace"] == 20
    edrag = reg.lookup("edrag", group="troops")
    assert edrag is not None and edrag["name"] == "Electro Dragon"
    th15 = reg.get_town_hall_limits(15)
    assert th15["supported_in_snapshot"] is True
    assert th15["max_army_camp_housing"] == 320
    th19 = reg.get_town_hall_limits(19)
    assert th19["supported_in_snapshot"] is False

    # Check army housing computation falls back to MIT game data cleanly
    dummy_army = ArmyConfiguration(
        session_id=1,
        war_id=1,
        player_town_hall=15,
        troop_capacity_limit=320,
        spell_capacity_limit=11,
        troops_json=[{"name": "Thrower", "quantity": 2}],
        spells_json=[{"name": "Revive", "quantity": 1}],
        siege_machines_json=[],
        heroes_json=[],
    )
    t_h, s_h, warns = compute_army_metrics(dummy_army)
    assert t_h > 0 and s_h > 0
    assert any("unlocks at TH" in w or "TH15" in w for w in warns)

    # HTTP Game Data & Strategy Reference Audit routes
    r_meta = api_client.get("/api/v1/game-data/metadata")
    assert r_meta.status_code == 200
    r_th = api_client.get("/api/v1/game-data/town-hall/19/limits")
    assert r_th.status_code == 200 and r_th.json()["supported_in_snapshot"] is False
    r_refs = api_client.get("/api/v1/game-data/strategy-references")
    assert r_refs.status_code == 200
    audits = r_refs.json()["audits"]
    assert audits[0]["repository"] == "scrodden/th18-war-hub"
    assert audits[0]["license_found"] is False
    assert get_external_strategy_reference_audits()[0]["reuse_decision"].startswith("EVALUATED ONLY")


def test_visual_lab_end_to_end_external_endpoints(api_client):
    """Test capabilities, explicit YOLOv8s analysis, similar-base endpoint, deploy-zone, and blueprint layer."""
    cap = api_client.get("/api/v1/visual-lab/capabilities")
    assert cap.status_code == 200
    cap_body = cap.json()
    assert cap_body["automatic_model_available"] is False  # Module 2 QA contract preserved!
    assert len(cap_body["available_adapters"]) == 4
    assert cap_body["deploy_zone_status"]["license_status"] == "BLOCKED_BY_LICENCE_PURCHASE_REQUIRED"

    war = api_client.post(
        "/api/v1/wars",
        json={"name": "External Integration War", "clan_name": "Alpha", "opponent_name": "Beta", "team_size": 5},
    ).json()
    sess = api_client.post(
        "/api/v1/visual-lab/sessions",
        json={"war_id": war["id"], "title": "YOLO & Similar Base Test", "input_mode": "screenshot"},
    ).json()
    sid = sess["id"]

    up = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/images",
        files={"file": ("base.png", _make_synthetic_base_png(), "image/png")},
    )
    assert up.status_code == 201

    # Explicitly select Apache-2.0 YOLOv8s adapter on /analyze when ultralytics is installed,
    # otherwise verify the honest 422 unavailable guard and exercise opencv_honest.
    an = api_client.post(
        f"/api/v1/visual-lab/sessions/{sid}/analyze",
        json={"detector_adapter": "coc_base_rec_yolov8s_apache2", "use_multimodal_vision": False},
    )
    if importlib.util.find_spec("ultralytics") is not None:
        assert an.status_code == 200
        assert an.json()["capabilities"]["detector_mode"] == "coc_base_rec_yolov8s_apache2"
    else:
        assert an.status_code == 422
        fallback_an = api_client.post(
            f"/api/v1/visual-lab/sessions/{sid}/analyze",
            json={"detector_adapter": "opencv_honest", "use_multimodal_vision": False},
        )
        assert fallback_an.status_code == 200
        assert fallback_an.json()["capabilities"]["detector_mode"] == "human_assisted_cv_pipeline"

    # Annotate TH + 3 defenses manually & confirm, then query /similar-bases & /deploy-zone
    for b_cls, cx, cy in [
        ("town_hall", 0.50, 0.50),
        ("inferno_tower", 0.42, 0.46),
        ("eagle_artillery", 0.50, 0.62),
        ("x_bow", 0.56, 0.46),
    ]:
        api_client.post(
            f"/api/v1/visual-lab/sessions/{sid}/detections",
            json={
                "building_class": b_cls,
                "bbox_x": cx - 0.03,
                "bbox_y": cy - 0.03,
                "bbox_w": 0.06,
                "bbox_h": 0.06,
                "confirm_immediately": True,
            },
        )
    api_client.post(f"/api/v1/visual-lab/sessions/{sid}/confirm-detections", json={"confirmed_by": "qa"})

    sb = api_client.post(f"/api/v1/visual-lab/sessions/{sid}/similar-bases?top_k=3")
    assert sb.status_code == 200
    sb_body = sb.json()
    assert sb_body["status"] == "MATCHED"
    assert sb_body["reference_count"] == 205
    assert len(sb_body["matches"]) == 3

    dz = api_client.get(f"/api/v1/visual-lab/sessions/{sid}/deploy-zone")
    assert dz.status_code == 200
    assert dz.json()["mode"] == "provisional_confirmed_footprint_estimate"
    assert len(dz.json()["no_deploy_polygons"]) >= 1
