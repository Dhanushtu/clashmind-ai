"""War context management, SharedWarState construction, and synthetic fixture loading."""

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.base import (
    AssessmentSnapshot,
    EnemyTargetSnapshot,
    SharedWarState,
    WarPlayerSnapshot,
)
from app.core.exceptions import ConflictError, NotFoundError
from app.models.war import CompatibilityAssessment, EnemyTarget, Player, War
from app.schemas.war import WarCreate

REPO_ROOT = Path(__file__).resolve().parents[3]
_SHARED_FIXTURE_PATH = REPO_ROOT / "shared" / "examples" / "synthetic-war-scenario.json"
_BUNDLED_FIXTURE_PATH = Path(__file__).resolve().parents[1] / "data" / "synthetic-war-scenario.json"
SYNTHETIC_FIXTURE_PATH = (
    _SHARED_FIXTURE_PATH if _SHARED_FIXTURE_PATH.exists() else _BUNDLED_FIXTURE_PATH
)


def get_or_create_default_war(db: Session) -> War:
    """Return the latest active war, or initialize a clean default war context."""
    war = db.execute(select(War).order_by(War.id.desc())).scalars().first()
    if war is not None:
        return war

    war = War(
        name="Active War Room #1",
        clan_name="Allied War Clan",
        opponent_name="Opponent Clan",
        team_size=15,
        status="active",
        is_synthetic_fixture=False,
    )
    db.add(war)
    db.commit()
    db.refresh(war)
    return war


def resolve_war(db: Session, war_id: int | None) -> War:
    """Resolve an explicit war_id or fall back to the active default war."""
    if war_id is None:
        return get_or_create_default_war(db)
    war = db.get(War, war_id)
    if war is None:
        raise NotFoundError("War", war_id)
    return war


def list_wars(db: Session) -> list[War]:
    """Return all wars ordered newest-first."""
    return list(db.execute(select(War).order_by(War.id.desc())).scalars().all())


def create_war(db: Session, payload: WarCreate) -> War:
    """Create a new Clan War context."""
    war = War(
        name=payload.name,
        clan_name=payload.clan_name,
        opponent_name=payload.opponent_name,
        team_size=payload.team_size,
        status=payload.status,
        is_synthetic_fixture=payload.is_synthetic_fixture,
    )
    db.add(war)
    db.commit()
    db.refresh(war)
    return war


def delete_war(db: Session, war_id: int) -> None:
    """Delete a war context and its dependent records."""
    war = db.get(War, war_id)
    if war is None:
        raise NotFoundError("War", war_id)
    db.delete(war)
    db.commit()


def build_shared_war_state(db: Session, war_id: int | None = None) -> SharedWarState:
    """Assemble an immutable SharedWarState snapshot from SQLite for Module 1 (and future modules)."""
    war = resolve_war(db, war_id)
    players = list(
        db.execute(
            select(Player).where(Player.war_id == war.id).order_by(Player.town_hall.desc(), Player.id)
        )
        .scalars()
        .all()
    )
    targets = list(
        db.execute(
            select(EnemyTarget)
            .where(EnemyTarget.war_id == war.id)
            .order_by(EnemyTarget.map_position.asc(), EnemyTarget.id)
        )
        .scalars()
        .all()
    )
    assessments = list(
        db.execute(
            select(CompatibilityAssessment)
            .where(CompatibilityAssessment.war_id == war.id)
            .order_by(CompatibilityAssessment.id.asc())
        )
        .scalars()
        .all()
    )

    return SharedWarState(
        war_id=war.id,
        war_name=war.name,
        clan_name=war.clan_name,
        opponent_name=war.opponent_name,
        team_size=war.team_size,
        status=war.status,
        is_synthetic_fixture=war.is_synthetic_fixture,
        players=[
            WarPlayerSnapshot(
                id=p.id,
                name=p.name,
                player_tag=p.player_tag,
                town_hall=p.town_hall,
                remaining_attacks=p.remaining_attacks,
                notes=p.notes,
            )
            for p in players
        ],
        targets=[
            EnemyTargetSnapshot(
                id=t.id,
                map_position=t.map_position,
                name=t.name,
                town_hall=t.town_hall,
                is_available=t.is_available,
                attack_capacity=t.attack_capacity,
                stars_earned=t.stars_earned,
                destruction_pct=t.destruction_pct,
                base_notes=t.base_notes,
            )
            for t in targets
        ],
        assessments=[
            AssessmentSnapshot(
                id=a.id,
                player_id=a.player_id,
                enemy_target_id=a.enemy_target_id,
                utility_score=a.utility_score,
                is_eligible=a.is_eligible,
                eligibility_reason=a.eligibility_reason,
                confidence_label=a.confidence_label,
                verified_by=a.verified_by,
                notes=a.notes,
            )
            for a in assessments
        ],
        captured_at=datetime.now(timezone.utc),
    )


def load_synthetic_fixture_war(db: Session, *, war_id: int | None = None) -> War:
    """Load the clearly-labelled synthetic 5v5 test fixture into SQLite.

    If war_id is omitted, creates a brand-new synthetic fixture War.
    If war_id is provided and empty, populates it; otherwise raises ConflictError
    to protect existing user-entered war data.
    """
    fixture_path = SYNTHETIC_FIXTURE_PATH if SYNTHETIC_FIXTURE_PATH.exists() else _BUNDLED_FIXTURE_PATH
    raw = json.loads(fixture_path.read_text(encoding="utf-8"))
    war_meta = raw["war"]

    if war_id is not None:
        war = db.get(War, war_id)
        if war is None:
            raise NotFoundError("War", war_id)
        has_players = db.execute(select(Player.id).where(Player.war_id == war.id)).first()
        has_targets = db.execute(select(EnemyTarget.id).where(EnemyTarget.war_id == war.id)).first()
        if has_players or has_targets:
            raise ConflictError(
                f"War id={war.id} already contains players or targets. Create a new war before loading a fixture."
            )
        war.is_synthetic_fixture = True
    else:
        existing_count = len(list_wars(db))
        suffix = f" #{existing_count + 1}" if existing_count > 0 else ""
        war = War(
            name=f"{war_meta['name']}{suffix}",
            clan_name=war_meta["clan_name"],
            opponent_name=war_meta["opponent_name"],
            team_size=war_meta["team_size"],
            status=war_meta["status"],
            is_synthetic_fixture=True,
        )
        db.add(war)
        db.flush()

    player_map: dict[str, Player] = {}
    for p_data in raw["players"]:
        player = Player(
            war_id=war.id,
            name=p_data["name"],
            player_tag=p_data.get("player_tag"),
            town_hall=p_data["town_hall"],
            remaining_attacks=p_data["remaining_attacks"],
            notes=p_data.get("notes"),
        )
        db.add(player)
        db.flush()
        player_map[player.name] = player

    target_map: dict[int, EnemyTarget] = {}
    for t_data in raw["targets"]:
        target = EnemyTarget(
            war_id=war.id,
            map_position=t_data["map_position"],
            name=t_data["name"],
            town_hall=t_data["town_hall"],
            is_available=t_data["is_available"],
            attack_capacity=t_data["attack_capacity"],
            stars_earned=t_data.get("stars_earned", 0),
            destruction_pct=t_data.get("destruction_pct", 0.0),
            base_notes=t_data.get("base_notes"),
        )
        db.add(target)
        db.flush()
        target_map[target.map_position] = target

    for a_data in raw["assessments"]:
        player = player_map[a_data["player_name"]]
        target = target_map[a_data["target_position"]]
        db.add(
            CompatibilityAssessment(
                war_id=war.id,
                player_id=player.id,
                enemy_target_id=target.id,
                utility_score=a_data["utility_score"],
                is_eligible=a_data["is_eligible"],
                eligibility_reason=a_data.get("eligibility_reason"),
                confidence_label=a_data.get("confidence_label", "synthetic_verified"),
                verified_by="SYNTHETIC_FIXTURE_LOADER",
                notes="Loaded from shared/examples/synthetic-war-scenario.json",
            )
        )

    db.commit()
    db.refresh(war)
    return war
