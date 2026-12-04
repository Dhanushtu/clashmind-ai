"""CRUD and integrity services for Players, Enemy Targets, and Compatibility Assessments."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, DomainValidationError, NotFoundError
from app.models.war import CompatibilityAssessment, EnemyTarget, Player
from app.schemas.assessment import CompatibilityAssessmentCreate
from app.schemas.player import PlayerCreate, PlayerUpdate
from app.schemas.target import EnemyTargetCreate, EnemyTargetUpdate
from app.services.war_service import resolve_war


def list_players(db: Session, war_id: int | None = None) -> list[Player]:
    """List players in the active or specified war."""
    war = resolve_war(db, war_id)
    return list(
        db.execute(
            select(Player).where(Player.war_id == war.id).order_by(Player.town_hall.desc(), Player.id)
        )
        .scalars()
        .all()
    )


def create_player(db: Session, payload: PlayerCreate) -> Player:
    """Persist a new allied player in SQLite."""
    war = resolve_war(db, payload.war_id)
    player = Player(
        war_id=war.id,
        name=payload.name,
        player_tag=payload.player_tag,
        town_hall=payload.town_hall,
        remaining_attacks=payload.remaining_attacks,
        notes=payload.notes,
    )
    db.add(player)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            f"Player named {payload.name!r} already exists in war id={war.id}."
        ) from exc
    db.refresh(player)
    return player


def update_player(db: Session, player_id: int, payload: PlayerUpdate) -> Player:
    """Update an existing player."""
    player = db.get(Player, player_id)
    if player is None:
        raise NotFoundError("Player", player_id)

    update_data = payload.model_dump(exclude_unset=True)
    for field_name, value in update_data.items():
        setattr(player, field_name, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            f"Player name {player.name!r} conflicts with another player in war id={player.war_id}."
        ) from exc
    db.refresh(player)
    return player


def delete_player(db: Session, player_id: int) -> None:
    """Delete a player and cascade their compatibility assessments."""
    player = db.get(Player, player_id)
    if player is None:
        raise NotFoundError("Player", player_id)
    db.delete(player)
    db.commit()


def list_targets(db: Session, war_id: int | None = None) -> list[EnemyTarget]:
    """List enemy targets in the active or specified war."""
    war = resolve_war(db, war_id)
    return list(
        db.execute(
            select(EnemyTarget)
            .where(EnemyTarget.war_id == war.id)
            .order_by(EnemyTarget.map_position.asc(), EnemyTarget.id)
        )
        .scalars()
        .all()
    )


def create_target(db: Session, payload: EnemyTargetCreate) -> EnemyTarget:
    """Persist a new enemy base target in SQLite."""
    war = resolve_war(db, payload.war_id)
    target = EnemyTarget(
        war_id=war.id,
        map_position=payload.map_position,
        name=payload.name,
        town_hall=payload.town_hall,
        is_available=payload.is_available,
        attack_capacity=payload.attack_capacity,
        stars_earned=payload.stars_earned,
        destruction_pct=payload.destruction_pct,
        base_notes=payload.base_notes,
    )
    db.add(target)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            f"Enemy target at map_position={payload.map_position} already exists in war id={war.id}."
        ) from exc
    db.refresh(target)
    return target


def update_target(db: Session, target_id: int, payload: EnemyTargetUpdate) -> EnemyTarget:
    """Update an existing enemy target."""
    target = db.get(EnemyTarget, target_id)
    if target is None:
        raise NotFoundError("EnemyTarget", target_id)

    update_data = payload.model_dump(exclude_unset=True)
    for field_name, value in update_data.items():
        setattr(target, field_name, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            f"Map position {target.map_position} conflicts with another target in war id={target.war_id}."
        ) from exc
    db.refresh(target)
    return target


def delete_target(db: Session, target_id: int) -> None:
    """Delete an enemy target and cascade its compatibility assessments."""
    target = db.get(EnemyTarget, target_id)
    if target is None:
        raise NotFoundError("EnemyTarget", target_id)
    db.delete(target)
    db.commit()


def list_assessments(db: Session, war_id: int | None = None) -> list[CompatibilityAssessment]:
    """List verified compatibility assessments in the active or specified war."""
    war = resolve_war(db, war_id)
    return list(
        db.execute(
            select(CompatibilityAssessment)
            .where(CompatibilityAssessment.war_id == war.id)
            .order_by(CompatibilityAssessment.player_id.asc(), CompatibilityAssessment.enemy_target_id.asc())
        )
        .scalars()
        .all()
    )


def upsert_assessment(
    db: Session, payload: CompatibilityAssessmentCreate
) -> tuple[CompatibilityAssessment, bool]:
    """Create or update a verified compatibility assessment. Returns (record, created_flag)."""
    player = db.get(Player, payload.player_id)
    if player is None:
        raise NotFoundError("Player", payload.player_id)

    target = db.get(EnemyTarget, payload.enemy_target_id)
    if target is None:
        raise NotFoundError("EnemyTarget", payload.enemy_target_id)

    if player.war_id != target.war_id:
        raise DomainValidationError(
            f"Player id={player.id} (war {player.war_id}) and Target id={target.id} "
            f"(war {target.war_id}) belong to different wars."
        )

    if payload.war_id is not None and payload.war_id != player.war_id:
        raise DomainValidationError(
            f"Requested war_id={payload.war_id} does not match player/target war_id={player.war_id}."
        )

    existing = db.execute(
        select(CompatibilityAssessment).where(
            CompatibilityAssessment.war_id == player.war_id,
            CompatibilityAssessment.player_id == player.id,
            CompatibilityAssessment.enemy_target_id == target.id,
        )
    ).scalar_one_or_none()

    if existing is not None:
        existing.utility_score = payload.utility_score
        existing.is_eligible = payload.is_eligible
        existing.eligibility_reason = payload.eligibility_reason
        existing.confidence_label = payload.confidence_label
        existing.verified_by = payload.verified_by
        existing.notes = payload.notes
        db.commit()
        db.refresh(existing)
        return existing, False

    record = CompatibilityAssessment(
        war_id=player.war_id,
        player_id=player.id,
        enemy_target_id=target.id,
        utility_score=payload.utility_score,
        is_eligible=payload.is_eligible,
        eligibility_reason=payload.eligibility_reason,
        confidence_label=payload.confidence_label,
        verified_by=payload.verified_by,
        notes=payload.notes,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, True


def delete_assessment(db: Session, assessment_id: int) -> None:
    """Delete a compatibility assessment by ID."""
    record = db.get(CompatibilityAssessment, assessment_id)
    if record is None:
        raise NotFoundError("CompatibilityAssessment", assessment_id)
    db.delete(record)
    db.commit()
