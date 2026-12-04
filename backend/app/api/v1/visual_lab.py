"""FastAPI endpoints and live WebSocket streaming route for Module 2: Visual Attack Lab."""

from __future__ import annotations

import json
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.exceptions import DomainValidationError, NotFoundError
from app.database.session import get_db
from app.schemas.visual_lab import (
    AnalyzeVisualRequest,
    AnalyzeVisualResponse,
    ArmyConfigurationRead,
    ArmyConfigurationUpsertRequest,
    AttackBlueprintRead,
    ConfirmDetectionsRequest,
    ConfirmedLayoutRead,
    CounterfactualRunRequest,
    DeployZoneAnalysisRead,
    DetectionCreateRequest,
    DetectionRead,
    DetectionUpdateRequest,
    DetectorCapabilitiesRead,
    ExtractedVideoFrameRead,
    ImageTransformRequest,
    MediaAssetRead,
    OrchestrateRequest,
    ScoutReportRead,
    SimilarBaseSearchResponse,
    StrategyGenerateRequest,
    TacticalStrategyRead,
    ThreatMapRead,
    VideoProcessRequest,
    VisualCounterfactualRead,
    VisualCriticReviewRead,
    VisualOrchestrationRunRead,
    VisualRedTeamFindingRead,
    VisualSessionCreate,
    VisualSessionDetail,
    VisualSessionSummary,
    VisualStrategyScopedRequest,
    VisualValidationReportRead,
)
from app.services.visual_lab_service import VisualLabService

router = APIRouter(prefix="/visual-lab", tags=["Module 2 — Visual Attack Lab"])
_service = VisualLabService()


@router.get("/capabilities", response_model=DetectorCapabilitiesRead)
def get_detector_capabilities() -> DetectorCapabilitiesRead:
    """Return honest Scout CV detector metadata, license, and limitations."""
    return _service.get_capabilities()


@router.post(
    "/sessions",
    response_model=VisualSessionSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_visual_session(
    payload: VisualSessionCreate,
    db: Session = Depends(get_db),
) -> VisualSessionSummary:
    return _service.create_session(db, payload)


@router.get("/sessions", response_model=list[VisualSessionSummary])
def list_visual_sessions(
    war_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> list[VisualSessionSummary]:
    return _service.list_sessions(db, war_id=war_id)


@router.get("/sessions/{session_id}", response_model=VisualSessionDetail)
def get_visual_session_detail(
    session_id: int,
    db: Session = Depends(get_db),
) -> VisualSessionDetail:
    return _service.get_session_detail(db, session_id)


@router.post(
    "/sessions/{session_id}/images",
    response_model=MediaAssetRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_base_screenshot(
    session_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> MediaAssetRead:
    raw_bytes = await file.read()
    return await run_in_threadpool(
        _service.upload_screenshot,
        db,
        session_id=session_id,
        raw_bytes=raw_bytes,
        original_filename=file.filename,
    )


@router.post(
    "/sessions/{session_id}/images/{asset_id}/transform",
    response_model=MediaAssetRead,
    status_code=status.HTTP_201_CREATED,
)
async def transform_session_image(
    session_id: int,
    asset_id: int,
    payload: ImageTransformRequest,
    db: Session = Depends(get_db),
) -> MediaAssetRead:
    """Apply safe rotation/crop creating a new working copy while preserving the original upload."""
    return await run_in_threadpool(
        _service.transform_screenshot,
        db,
        session_id=session_id,
        asset_id=asset_id,
        payload=payload,
    )


@router.get("/sessions/{session_id}/scout-report", response_model=ScoutReportRead)
def get_latest_scout_report(
    session_id: int,
    db: Session = Depends(get_db),
) -> ScoutReportRead:
    """Return latest structured 11-point Scout Intelligence Report for a visual session."""
    return _service.get_latest_scout_report(db, session_id)


@router.post("/sessions/{session_id}/orchestrate", response_model=VisualOrchestrationRunRead)
async def orchestrate_visual_workflow(
    session_id: int,
    payload: OrchestrateRequest | None = None,
    db: Session = Depends(get_db),
) -> VisualOrchestrationRunRead:
    """Run coordinated multi-agent pipeline: Scout -> Threat -> Tactician -> Red Team -> Critic <-> Revision -> Validator -> Blueprint."""
    req = payload or OrchestrateRequest()
    return await run_in_threadpool(
        _service.orchestrate_pipeline,
        db,
        session_id=session_id,
        payload=req,
    )


@router.post(
    "/sessions/{session_id}/videos",
    response_model=MediaAssetRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_raid_video(
    session_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> MediaAssetRead:
    raw_bytes = await file.read()
    return await run_in_threadpool(
        _service.upload_video,
        db,
        session_id=session_id,
        raw_bytes=raw_bytes,
        original_filename=file.filename,
    )


@router.post(
    "/sessions/{session_id}/videos/process",
    response_model=list[ExtractedVideoFrameRead],
)
async def process_video_frames(
    session_id: int,
    payload: VideoProcessRequest | None = None,
    db: Session = Depends(get_db),
) -> list[ExtractedVideoFrameRead]:
    req = payload or VideoProcessRequest()
    return await run_in_threadpool(
        _service.process_video_frames,
        db,
        session_id=session_id,
        payload=req,
    )


@router.get("/sessions/{session_id}/media/{asset_id}/file")
def download_session_media_file(
    session_id: int,
    asset_id: int,
    db: Session = Depends(get_db),
) -> FileResponse:
    path, mime = _service.get_media_file_path(db, session_id, asset_id)
    return FileResponse(path=str(path), media_type=mime)


@router.get("/sessions/{session_id}/frames/{frame_id}/file")
def download_session_frame_file(
    session_id: int,
    frame_id: int,
    db: Session = Depends(get_db),
) -> FileResponse:
    path, mime = _service.get_frame_file_path(db, session_id, frame_id)
    return FileResponse(path=str(path), media_type=mime)


@router.post("/sessions/{session_id}/analyze", response_model=AnalyzeVisualResponse)
async def analyze_visual_session(
    session_id: int,
    payload: AnalyzeVisualRequest | None = None,
    db: Session = Depends(get_db),
) -> AnalyzeVisualResponse:
    req = payload or AnalyzeVisualRequest()
    return await run_in_threadpool(
        _service.analyze_visual_input,
        db,
        session_id=session_id,
        payload=req,
    )


@router.get("/sessions/{session_id}/detections", response_model=list[DetectionRead])
def list_session_detections(
    session_id: int,
    db: Session = Depends(get_db),
) -> list[DetectionRead]:
    return _service.list_detections(db, session_id)


@router.post(
    "/sessions/{session_id}/detections",
    response_model=DetectionRead,
    status_code=status.HTTP_201_CREATED,
)
def add_manual_detection(
    session_id: int,
    payload: DetectionCreateRequest,
    db: Session = Depends(get_db),
) -> DetectionRead:
    return _service.create_manual_detection(db, session_id=session_id, payload=payload)


@router.patch(
    "/sessions/{session_id}/detections/{detection_id}",
    response_model=DetectionRead,
)
def patch_detection(
    session_id: int,
    detection_id: int,
    payload: DetectionUpdateRequest,
    db: Session = Depends(get_db),
) -> DetectionRead:
    return _service.update_detection(
        db, session_id=session_id, detection_id=detection_id, payload=payload
    )


@router.delete(
    "/sessions/{session_id}/detections/{detection_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_detection(
    session_id: int,
    detection_id: int,
    db: Session = Depends(get_db),
) -> None:
    _service.delete_detection(db, session_id=session_id, detection_id=detection_id)


@router.post("/sessions/{session_id}/confirm-detections", response_model=ConfirmedLayoutRead)
def confirm_session_detections(
    session_id: int,
    payload: ConfirmDetectionsRequest | None = None,
    db: Session = Depends(get_db),
) -> ConfirmedLayoutRead:
    req = payload or ConfirmDetectionsRequest()
    return _service.confirm_detections(db, session_id=session_id, payload=req)


@router.get("/sessions/{session_id}/threat-map", response_model=ThreatMapRead)
def get_or_build_threat_map(
    session_id: int,
    refresh: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> ThreatMapRead:
    if refresh:
        return _service.generate_threat_map(db, session_id)
    return _service.get_latest_threat_map(db, session_id)


@router.post("/sessions/{session_id}/army", response_model=ArmyConfigurationRead)
def save_army_configuration(
    session_id: int,
    payload: ArmyConfigurationUpsertRequest,
    db: Session = Depends(get_db),
) -> ArmyConfigurationRead:
    return _service.upsert_army_configuration(db, session_id=session_id, payload=payload)


@router.post(
    "/sessions/{session_id}/strategies/generate",
    response_model=list[TacticalStrategyRead],
)
def generate_tactical_strategies(
    session_id: int,
    payload: StrategyGenerateRequest | None = None,
    db: Session = Depends(get_db),
) -> list[TacticalStrategyRead]:
    req = payload or StrategyGenerateRequest()
    return _service.generate_strategies(db, session_id=session_id, payload=req)


@router.post("/sessions/{session_id}/red-team", response_model=list[VisualRedTeamFindingRead])
def run_red_team_analysis(
    session_id: int,
    payload: VisualStrategyScopedRequest | None = None,
    db: Session = Depends(get_db),
) -> list[VisualRedTeamFindingRead]:
    req = payload or VisualStrategyScopedRequest()
    return _service.run_red_team(db, session_id=session_id, strategy_id=req.strategy_id)


@router.post("/sessions/{session_id}/critic-review", response_model=VisualCriticReviewRead)
def run_critic_review(
    session_id: int,
    payload: VisualStrategyScopedRequest | None = None,
    db: Session = Depends(get_db),
) -> VisualCriticReviewRead:
    req = payload or VisualStrategyScopedRequest()
    return _service.run_critic_review(db, session_id=session_id, strategy_id=req.strategy_id)


@router.post("/sessions/{session_id}/validate", response_model=VisualValidationReportRead)
def run_strategy_validation(
    session_id: int,
    payload: VisualStrategyScopedRequest | None = None,
    db: Session = Depends(get_db),
) -> VisualValidationReportRead:
    req = payload or VisualStrategyScopedRequest()
    return _service.validate_strategy(db, session_id=session_id, strategy_id=req.strategy_id)


@router.post("/sessions/{session_id}/revise", response_model=TacticalStrategyRead)
def revise_strategy(
    session_id: int,
    payload: VisualStrategyScopedRequest | None = None,
    db: Session = Depends(get_db),
) -> TacticalStrategyRead:
    req = payload or VisualStrategyScopedRequest()
    return _service.revise_strategy(db, session_id=session_id, strategy_id=req.strategy_id)


@router.post("/sessions/{session_id}/counterfactuals", response_model=VisualCounterfactualRead)
def run_counterfactual_simulation(
    session_id: int,
    payload: CounterfactualRunRequest,
    db: Session = Depends(get_db),
) -> VisualCounterfactualRead:
    return _service.run_counterfactual(db, session_id=session_id, payload=payload)


@router.get("/sessions/{session_id}/similar-bases", response_model=SimilarBaseSearchResponse)
def get_similar_bases_for_session(
    session_id: int,
    top_k: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
) -> SimilarBaseSearchResponse:
    """Match confirmed/mapped Screen 2 buildings against Apache-2.0 TH12 reference signatures."""
    return _service.find_similar_bases(db, session_id=session_id, top_k=top_k)


@router.post("/sessions/{session_id}/similar-bases", response_model=SimilarBaseSearchResponse)
def run_similar_base_search(
    session_id: int,
    top_k: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
) -> SimilarBaseSearchResponse:
    """Match confirmed/mapped Screen 2 buildings against Apache-2.0 TH12 reference signatures."""
    return _service.find_similar_bases(db, session_id=session_id, top_k=top_k)


@router.get("/sessions/{session_id}/deploy-zone", response_model=DeployZoneAnalysisRead)
def get_session_deploy_zone(
    session_id: int,
    db: Session = Depends(get_db),
) -> DeployZoneAnalysisRead:
    """Inspect deploy-zone segmentation status and provisional no-deploy perimeter for confirmed buildings."""
    return _service.analyze_deploy_zone(db, session_id=session_id)


@router.get("/sessions/{session_id}/blueprint", response_model=AttackBlueprintRead)
def get_attack_blueprint(
    session_id: int,
    strategy_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> AttackBlueprintRead:
    return _service.build_and_save_blueprint(db, session_id=session_id, strategy_id=strategy_id)


@router.websocket("/sessions/{session_id}/live")
async def live_screen_share_ws(
    websocket: WebSocket,
    session_id: int,
    db: Session = Depends(get_db),
) -> None:
    """Receive live browser screen-share frames over WebSocket and emit advisory callouts."""
    await websocket.accept()
    previous_dhash: str | None = None
    stage_cursor = 0
    selected_strategy_id: int | None = None

    try:
        # Validate session exists before processing frames.
        _service._get_session_or_404(db, session_id)
        await websocket.send_json(
            {
                "type": "session_ready",
                "session_id": session_id,
                "message": "Live Raid Assistant connected. Waiting for browser screen-share frames.",
            }
        )

        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break

            if "bytes" in message and message["bytes"] is not None:
                raw_bytes: bytes = message["bytes"]
                try:
                    event_read, next_dhash, next_cursor = await run_in_threadpool(
                        _service.process_and_persist_live_frame,
                        db,
                        session_id=session_id,
                        raw_bytes=raw_bytes,
                        previous_dhash=previous_dhash,
                        stage_cursor=stage_cursor,
                        strategy_id=selected_strategy_id,
                    )
                    previous_dhash = next_dhash
                    stage_cursor = next_cursor
                    await websocket.send_json(
                        {
                            "type": "callout",
                            "callout": event_read.model_dump(mode="json"),
                        }
                    )
                except DomainValidationError as exc:
                    await websocket.send_json(
                        {
                            "type": "frame_error",
                            "message": exc.message,
                        }
                    )
            elif "text" in message and message["text"] is not None:
                try:
                    cmd: dict[str, Any] = json.loads(message["text"])
                except json.JSONDecodeError:
                    await websocket.send_json({"type": "frame_error", "message": "Invalid JSON control frame."})
                    continue
                msg_type = cmd.get("type")
                if msg_type == "select_strategy":
                    selected_strategy_id = cmd.get("strategy_id")
                    stage_cursor = 0
                    await websocket.send_json(
                        {"type": "control_ack", "selected_strategy_id": selected_strategy_id}
                    )
                elif msg_type == "stop":
                    _service.update_session_status(db, session_id, "validated")
                    await websocket.send_json({"type": "stopped", "session_id": session_id})
                    break
    except NotFoundError as exc:
        await websocket.send_json({"type": "error", "message": exc.message})
        await websocket.close(code=1008)
    except WebSocketDisconnect:
        _service.update_session_status(db, session_id, "live_stopped")
    except Exception as exc:
        try:
            await websocket.send_json({"type": "error", "message": f"Live stream error: {exc}"})
            await websocket.close(code=1011)
        except Exception:
            pass
        _service.update_session_status(db, session_id, "live_stopped")
