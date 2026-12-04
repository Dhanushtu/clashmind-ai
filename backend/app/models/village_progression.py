"""SQLAlchemy ORM models for Module 3: Chief Command & Village Progression."""

from __future__ import annotations

from datetime import datetime
from typing import Any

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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.war import utc_now


class VillageProfile(Base):
    """Persisted Clash of Clans village state entered and maintained by the player."""

    __tablename__ = "village_profiles"
    __table_args__ = (
        CheckConstraint("town_hall >= 1 AND town_hall <= 19", name="ck_village_th_range"),
        CheckConstraint(
            "builders_total >= 1 AND builders_total <= 6",
            name="ck_village_builders_range",
        ),
        CheckConstraint("gold IS NULL OR gold >= 0", name="ck_village_gold_nonneg"),
        CheckConstraint("elixir IS NULL OR elixir >= 0", name="ck_village_elixir_nonneg"),
        CheckConstraint(
            "dark_elixir IS NULL OR dark_elixir >= 0",
            name="ck_village_dark_elixir_nonneg",
        ),
        CheckConstraint("gems IS NULL OR gems >= 0", name="ck_village_gems_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    war_id: Mapped[int | None] = mapped_column(
        ForeignKey("wars.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    player_id: Mapped[int | None] = mapped_column(
        ForeignKey("players.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    player_name: Mapped[str] = mapped_column(String(80), nullable=False)
    profile_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    town_hall: Mapped[int] = mapped_column(Integer, nullable=False)
    builders_total: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    builder_assignments_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    lab_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    current_research_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON,
        nullable=True,
    )
    gold: Mapped[int | None] = mapped_column(Integer, nullable=True)
    elixir: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dark_elixir: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gems: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gold_storage_cap: Mapped[int | None] = mapped_column(Integer, nullable=True)
    elixir_storage_cap: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dark_elixir_storage_cap: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hero_levels_json: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    troop_levels_json: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    spell_levels_json: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    siege_levels_json: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    building_levels_json: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    magic_items_json: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    preferred_army: Mapped[str | None] = mapped_column(String(120), nullable=True)
    progression_goal: Mapped[str] = mapped_column(String(40), nullable=False, default="balanced")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    resource_snapshots: Mapped[list[ResourceSnapshot]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="ResourceSnapshot.created_at.desc()",
    )
    upgrade_items: Mapped[list[VillageUpgradeItem]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="VillageUpgradeItem.id.asc()",
    )
    progression_plans: Mapped[list[ProgressionPlanSnapshot]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="ProgressionPlanSnapshot.id.desc()",
    )
    memory_records: Mapped[list[MemoryRecord]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="MemoryRecord.id.desc()",
    )
    chief_reports: Mapped[list[ChiefReviewerReport]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="ChiefReviewerReport.id.desc()",
    )
    agent_runs: Mapped[list[Module3AgentRun]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="Module3AgentRun.id.desc()",
    )


class ResourceSnapshot(Base):
    """Historical log of user-recorded village resource levels."""

    __tablename__ = "resource_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("village_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gold: Mapped[int | None] = mapped_column(Integer, nullable=True)
    elixir: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dark_elixir: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gems: Mapped[int | None] = mapped_column(Integer, nullable=True)
    captured_source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="manual_user_input",
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    profile: Mapped[VillageProfile] = relationship(back_populates="resource_snapshots")


class VillageUpgradeItem(Base):
    """Individual building, hero, troop, spell, or siege upgrade item in a village queue."""

    __tablename__ = "village_upgrade_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("village_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    from_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    to_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    resource_type: Mapped[str] = mapped_column(String(24), nullable=False, default="unknown")
    resource_cost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    builder_slot: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    profile: Mapped[VillageProfile] = relationship(back_populates="upgrade_items")


class ProgressionPlanSnapshot(Base):
    """Persisted Economy Agent progression plan and 7-day village blueprint."""

    __tablename__ = "progression_plan_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("village_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    war_id: Mapped[int | None] = mapped_column(
        ForeignKey("wars.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    planning_mode: Mapped[str] = mapped_column(
        String(48),
        nullable=False,
        default="deterministic_economy_engine",
    )
    is_provisional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    economy_summary: Mapped[str] = mapped_column(Text, nullable=False)
    builder_schedule_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    lab_recommendations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    hero_recommendations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    resource_analysis_json: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )
    magic_item_recommendations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    seven_day_blueprint_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    warnings_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    explanations_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    profile: Mapped[VillageProfile] = relationship(back_populates="progression_plans")


class MemoryRecord(Base):
    """Structured long-term tactical, outcome, and progression memory across modules."""

    __tablename__ = "memory_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    memory_uid: Mapped[str] = mapped_column(String(40), nullable=False, unique=True, index=True)
    profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("village_profiles.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    war_id: Mapped[int | None] = mapped_column(
        ForeignKey("wars.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    visual_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    source: Mapped[str] = mapped_column(String(80), nullable=False, default="user_input")
    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="USER_CONFIRMED_FACT",
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    content_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    user_corrected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    correction_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    profile: Mapped[VillageProfile | None] = relationship(back_populates="memory_records")


class ChiefReviewerReport(Base):
    """Persisted cross-module strategic governance review produced by Chief Reviewer."""

    __tablename__ = "chief_reviewer_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("village_profiles.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    war_id: Mapped[int | None] = mapped_column(
        ForeignKey("wars.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    visual_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    progression_plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("progression_plan_snapshots.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    overall_verdict: Mapped[str] = mapped_column(String(40), nullable=False)
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False)
    cross_module_inputs_json: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )
    conflicts_detected_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    unsupported_claims_json: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    missing_information_json: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    tradeoffs_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    recommendations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    decisions_requiring_approval_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.75)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    profile: Mapped[VillageProfile | None] = relationship(back_populates="chief_reports")


class Module3AgentRun(Base):
    """Persisted multi-agent Module 3 orchestration run with structured AgentExecutionRecord payloads."""

    __tablename__ = "module3_agent_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("village_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    war_id: Mapped[int | None] = mapped_column(
        ForeignKey("wars.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    visual_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("visual_analysis_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    progression_plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("progression_plan_snapshots.id", ondelete="SET NULL"),
        nullable=True,
    )
    chief_report_id: Mapped[int | None] = mapped_column(
        ForeignKey("chief_reviewer_reports.id", ondelete="SET NULL"),
        nullable=True,
    )
    pipeline_stages_json: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    agent_outputs_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    profile: Mapped[VillageProfile] = relationship(back_populates="agent_runs")
