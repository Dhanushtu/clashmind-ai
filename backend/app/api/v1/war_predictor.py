"""FastAPI endpoints for Official CoC API Ingestion & War Attack Predictor (`/api/v1/war-predictor`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.database.session import get_db
from app.schemas.war_predictor import (
    CocApiIngestRequest,
    HistoricalWarAttackRead,
    IngestResultResponse,
    VerifiedBatchIngestRequest,
    WarAttackPredictionRequest,
    WarAttackPredictionResponse,
    WarPredictorModelRead,
    WarPredictorStatusRead,
    WarPredictorTrainRequest,
)
from app.services.war_predictor_service import WarPredictorService

router = APIRouter(prefix="/war-predictor", tags=["Module 1 — War Attack Predictor"])
_service = WarPredictorService()


@router.get("/status", response_model=WarPredictorStatusRead)
def get_war_predictor_status(db: Session = Depends(get_db)) -> WarPredictorStatusRead:
    """Return official CoC API readiness, dataset counts, Mode 1/Mode 2 status, and latest artifact."""
    return _service.get_status(db)


@router.post("/ingest/coc-war", response_model=IngestResultResponse)
def ingest_current_war_from_coc_api(
    payload: CocApiIngestRequest,
    db: Session = Depends(get_db),
) -> IngestResultResponse:
    """Poll official Clash of Clans `/currentwar` on backend, store snapshot, and deduplicate attacks."""
    return _service.ingest_from_coc_api(db, clan_tag=payload.clan_tag)


@router.post("/ingest/verified-records", response_model=IngestResultResponse)
def ingest_verified_war_records(
    payload: VerifiedBatchIngestRequest,
    db: Session = Depends(get_db),
) -> IngestResultResponse:
    """Store user-verified historical war attack records with unique (war_key, attacker_tag, attack_order)."""
    return _service.ingest_verified_records(db, payload)


@router.get("/records", response_model=list[HistoricalWarAttackRead])
def list_historical_war_records(
    war_key: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[HistoricalWarAttackRead]:
    """List ingested historical war attacks stored in ClashMind SQLite."""
    return _service.list_records(db, war_key=war_key, limit=limit)


@router.post("/train", response_model=WarPredictorModelRead, status_code=status.HTTP_201_CREATED)
def train_pre_attack_predictor(
    payload: WarPredictorTrainRequest | None = None,
    db: Session = Depends(get_db),
) -> WarPredictorModelRead:
    """Train & persist calibrated Mode 1 Pre-Attack Predictor using StratifiedGroupKFold by war_key."""
    req = payload or WarPredictorTrainRequest()
    return _service.train_pre_attack_model(db, notes=req.notes)


@router.get("/model", response_model=WarPredictorModelRead)
def get_latest_war_predictor_model(db: Session = Depends(get_db)) -> WarPredictorModelRead:
    """Return latest trained Pre-Attack Predictor model metadata, CV metrics, and feature importances."""
    model = _service.get_latest_model(db)
    if model is None:
        raise NotFoundError("WarPredictorModelArtifact", "latest")
    return model


@router.post("/predict", response_model=WarAttackPredictionResponse)
def predict_war_attack_outcome(
    payload: WarAttackPredictionRequest,
    db: Session = Depends(get_db),
) -> WarAttackPredictionResponse:
    """Predict pre-attack 3-star likelihood (Mode 1) or return explicit NOT_IMPLEMENTED for Mode 2."""
    return _service.predict_war_attack(db, payload)


@router.get("/predictions")
def list_war_attack_predictions(
    war_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List persisted War Attack Predictor decision logs."""
    return _service.list_prediction_logs(db, war_id=war_id, limit=limit)
