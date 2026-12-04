"""SQLAlchemy 2.0 ORM models for War Intelligence & Allocation."""

from datetime import datetime, timezone
from typing import Any, List, Optional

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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class War(Base):
    """Represents a Clan War context shared across all ClashMind AI modules."""

    __tablename__ = "wars"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    clan_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Allied Clan")
    opponent_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Enemy Clan")
    team_size: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    is_synthetic_fixture: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    players: Mapped[List["Player"]] = relationship(
        back_populates="war", cascade="all, delete-orphan"
    )
    targets: Mapped[List["EnemyTarget"]] = relationship(
        back_populates="war", cascade="all, delete-orphan"
    )
    assessments: Mapped[List["CompatibilityAssessment"]] = relationship(
        back_populates="war", cascade="all, delete-orphan"
    )
    optimization_runs: Mapped[List["OptimizationRun"]] = relationship(
        back_populates="war", cascade="all, delete-orphan"
    )


class Player(Base):
    """Allied clan war participant and remaining attack capacity."""

    __tablename__ = "players"
    __table_args__ = (
        UniqueConstraint("war_id", "name", name="uq_player_war_name"),
        CheckConstraint("town_hall >= 1", name="ck_player_town_hall_min"),
        CheckConstraint("remaining_attacks >= 0", name="ck_player_remaining_attacks_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    war_id: Mapped[int] = mapped_column(ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    player_tag: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    town_hall: Mapped[int] = mapped_column(Integer, nullable=False)
    remaining_attacks: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    war: Mapped["War"] = relationship(back_populates="players")
    assessments: Mapped[List["CompatibilityAssessment"]] = relationship(
        back_populates="player", cascade="all, delete-orphan"
    )


class EnemyTarget(Base):
    """Enemy war base target, availability, and attack slot capacity."""

    __tablename__ = "enemy_targets"
    __table_args__ = (
        UniqueConstraint("war_id", "map_position", name="uq_target_war_position"),
        CheckConstraint("map_position >= 1", name="ck_target_map_position_min"),
        CheckConstraint("town_hall >= 1", name="ck_target_town_hall_min"),
        CheckConstraint("attack_capacity >= 0", name="ck_target_capacity_nonneg"),
        CheckConstraint("stars_earned >= 0 AND stars_earned <= 3", name="ck_target_stars_bounds"),
        CheckConstraint(
            "destruction_pct >= 0.0 AND destruction_pct <= 100.0",
            name="ck_target_destruction_bounds",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    war_id: Mapped[int] = mapped_column(ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True)
    map_position: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    town_hall: Mapped[int] = mapped_column(Integer, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    attack_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    stars_earned: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    destruction_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    base_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    war: Mapped["War"] = relationship(back_populates="targets")
    assessments: Mapped[List["CompatibilityAssessment"]] = relationship(
        back_populates="enemy_target", cascade="all, delete-orphan"
    )


class CompatibilityAssessment(Base):
    """Verified compatibility & utility score for a specific (player, enemy_target) pair."""

    __tablename__ = "compatibility_assessments"
    __table_args__ = (
        UniqueConstraint("war_id", "player_id", "enemy_target_id", name="uq_assessment_pair"),
        CheckConstraint("utility_score >= 0.0 AND utility_score <= 100.0", name="ck_assessment_utility_bounds"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    war_id: Mapped[int] = mapped_column(ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True)
    enemy_target_id: Mapped[int] = mapped_column(
        ForeignKey("enemy_targets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    utility_score: Mapped[float] = mapped_column(Float, nullable=False)
    is_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    eligibility_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    confidence_label: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    verified_by: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    war: Mapped["War"] = relationship(back_populates="assessments")
    player: Mapped["Player"] = relationship(back_populates="assessments")
    enemy_target: Mapped["EnemyTarget"] = relationship(back_populates="assessments")


class OptimizationRun(Base):
    """Persisted record of an OR-Tools optimization execution and baseline comparison."""

    __tablename__ = "optimization_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    war_id: Mapped[int] = mapped_column(ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True)
    solver_name: Mapped[str] = mapped_column(String(64), nullable=False, default="OR-Tools CP-SAT")
    solver_status: Mapped[str] = mapped_column(String(40), nullable=False)
    require_full_target_coverage: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    total_utility: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    assignment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unassigned_player_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unassigned_target_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    optimizer_execution_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    greedy_total_utility: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    greedy_assignment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    greedy_unassigned_target_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    greedy_execution_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    utility_delta: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    outperformed_baseline: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    result_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    war: Mapped["War"] = relationship(back_populates="optimization_runs")
    assignments: Mapped[List["AttackAssignment"]] = relationship(
        back_populates="optimization_run", cascade="all, delete-orphan"
    )


class AttackAssignment(Base):
    """Individual player-to-target assignment emitted by an OptimizationRun."""

    __tablename__ = "attack_assignments"
    __table_args__ = (
        UniqueConstraint(
            "optimization_run_id",
            "player_id",
            "enemy_target_id",
            name="uq_run_player_target",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    optimization_run_id: Mapped[int] = mapped_column(
        ForeignKey("optimization_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    war_id: Mapped[int] = mapped_column(ForeignKey("wars.id", ondelete="CASCADE"), nullable=False, index=True)
    player_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    enemy_target_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("enemy_targets.id", ondelete="SET NULL"), nullable=True
    )

    player_name_snapshot: Mapped[str] = mapped_column(String(80), nullable=False)
    player_th_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    target_name_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    target_position_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    target_th_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)

    utility_score: Mapped[float] = mapped_column(Float, nullable=False)
    explanation_summary: Mapped[str] = mapped_column(Text, nullable=False)
    explanation_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    optimization_run: Mapped["OptimizationRun"] = relationship(back_populates="assignments")
