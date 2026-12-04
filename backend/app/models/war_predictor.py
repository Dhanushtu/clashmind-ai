"""SQLAlchemy 2.0 ORM models for Official CoC API Ingestion & War Attack Predictor."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class CocApiSnapshot(Base):
    """Raw snapshot audit log from official Clash of Clans API fetches."""

    __tablename__ = "coc_api_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clan_tag: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(120), nullable=False)
    war_key: Mapped[Optional[str]] = mapped_column(String(140), nullable=True, index=True)
    http_status: Mapped[int] = mapped_column(Integer, nullable=False)
    war_state: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    extracted_attack_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class HistoricalWarAttack(Base):
    """Normalized deduplicated historical war attack observation with strict pre/post column separation."""

    __tablename__ = "historical_war_attacks"
    __table_args__ = (
        UniqueConstraint(
            "war_key",
            "attacker_tag",
            "attack_order",
            name="uq_hist_attack_war_attacker_order",
        ),
        CheckConstraint("stars >= 0 AND stars <= 3", name="ck_hist_attack_stars"),
        CheckConstraint(
            "destruction_pct >= 0.0 AND destruction_pct <= 100.0",
            name="ck_hist_attack_destruction",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    war_key: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="coc_official_api")
    snapshot_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("coc_api_snapshots.id", ondelete="SET NULL"), nullable=True
    )

    clan_tag: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    opponent_tag: Mapped[str] = mapped_column(String(40), nullable=False)
    war_state: Mapped[str] = mapped_column(String(40), nullable=False, default="warEnded")
    war_size: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    attacks_per_member: Mapped[int] = mapped_column(Integer, nullable=False, default=2)

    # Pre-attack identifiers and state (available prior to battle execution)
    attacker_tag: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    attacker_name: Mapped[str] = mapped_column(String(120), nullable=False)
    attacker_th: Mapped[int] = mapped_column(Integer, nullable=False)
    attacker_map_pos: Mapped[int] = mapped_column(Integer, nullable=False)
    attacker_hero_sum: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    attacker_exp_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    defender_tag: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    defender_name: Mapped[str] = mapped_column(String(120), nullable=False)
    defender_th: Mapped[int] = mapped_column(Integer, nullable=False)
    defender_map_pos: Mapped[int] = mapped_column(Integer, nullable=False)
    defender_hero_sum: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    attack_order: Mapped[int] = mapped_column(Integer, nullable=False)
    is_cleanup_attempt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    prior_best_stars_on_defender: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    prior_best_destruction_on_defender: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Post-attack ground truth outcomes (TARGET LABEL ONLY — FORBIDDEN IN MODE 1 INFERENCE FEATURES)
    stars: Mapped[int] = mapped_column(Integer, nullable=False)
    destruction_pct: Mapped[float] = mapped_column(Float, nullable=False)
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class WarPredictorModelArtifact(Base):
    """Versioned trained Pre-Attack ML Predictor artifact metadata and War-grouped CV metrics."""

    __tablename__ = "war_predictor_model_artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    mode: Mapped[str] = mapped_column(String(40), nullable=False, default="pre_attack")
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(120), nullable=False)
    artifact_path: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)

    dataset_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    distinct_wars: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    positive_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    feature_names_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    forbidden_post_attack_features_json: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    feature_importances_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class WarAttackPredictionLog(Base):
    """Audit log of every Pre-Attack / Mode-2 War Attack prediction request and output."""

    __tablename__ = "war_attack_prediction_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    war_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("wars.id", ondelete="SET NULL"), nullable=True, index=True
    )
    mode: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    model_version: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    three_star_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence_band: Mapped[str] = mapped_column(String(64), nullable=False)
    provenance_tag: Mapped[str] = mapped_column(String(48), nullable=False)
    input_features_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    explanation_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
