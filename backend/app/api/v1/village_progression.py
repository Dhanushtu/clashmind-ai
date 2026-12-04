"""FastAPI routes for Module 3: Chief Command & Village Progression."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.village_progression import (
    ALL_MEMORY_CATEGORIES,
    ChiefReviewerReportRead,
    ChiefReviewRequest,
    MemoryPatternSummary,
    MemoryRecordCreate,
    MemoryRecordRead,
    MemoryRecordUpdate,
    MemorySyncRequest,
    MemorySyncResponse,
    Module3OrchestrateRequest,
    Module3OrchestrationRunRead,
    ProgressionPlanRead,
    ProgressionPlanRequest,
    ResourceSnapshotCreate,
    ResourceSnapshotRead,
    VillageProfileCreate,
    VillageProfileRead,
    VillageProfileUpdate,
    VillageUpgradeItemCreate,
    VillageUpgradeItemRead,
    VillageUpgradeItemUpdate,
    VillageWorkspaceDetail,
)
from app.services.village_progression_service import VillageProgressionService

router = APIRouter(
    prefix="/village-progression",
    tags=["Module 3 — Chief Command & Village Progression"],
)
_service = VillageProgressionService()


@router.get("/metadata")
def get_module3_metadata() -> dict[str, Any]:
    """Return supported Memory categories, progression goals, and honest agent readiness."""
    return {
        "module_id": "module_3",
        "name": "Chief Command & Village Progression",
        "implemented": True,
        "memory_categories": list(ALL_MEMORY_CATEGORIES),
        "progression_goals": [
            "balanced",
            "war_ready",
            "strategic_rush",
            "hero_max",
            "th_push",
        ],
        "verification_statuses": [
            "USER_CONFIRMED_FACT",
            "OBSERVED_OUTCOME",
            "AI_RECOMMENDATION",
            "UNVERIFIED_INFO",
        ],
        "agents": ["economy_agent", "memory_agent", "chief_reviewer"],
    }


@router.post(
    "/profiles",
    response_model=VillageProfileRead,
    status_code=status.HTTP_201_CREATED,
)
def create_village_profile(
    payload: VillageProfileCreate,
    db: Session = Depends(get_db),
) -> VillageProfileRead:
    return _service.create_profile(db, payload)


@router.get("/profiles", response_model=list[VillageProfileRead])
def list_village_profiles(
    war_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> list[VillageProfileRead]:
    return _service.list_profiles(db, war_id=war_id)


@router.get("/profiles/{profile_id}", response_model=VillageProfileRead)
def get_village_profile(
    profile_id: int,
    db: Session = Depends(get_db),
) -> VillageProfileRead:
    return _service.get_profile(db, profile_id)


@router.patch("/profiles/{profile_id}", response_model=VillageProfileRead)
def update_village_profile(
    profile_id: int,
    payload: VillageProfileUpdate,
    db: Session = Depends(get_db),
) -> VillageProfileRead:
    return _service.update_profile(db, profile_id, payload)


@router.delete("/profiles/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_village_profile(
    profile_id: int,
    db: Session = Depends(get_db),
) -> None:
    _service.delete_profile(db, profile_id)


@router.get("/profiles/{profile_id}/workspace", response_model=VillageWorkspaceDetail)
def get_village_workspace(
    profile_id: int,
    db: Session = Depends(get_db),
) -> VillageWorkspaceDetail:
    return _service.get_workspace(db, profile_id)


@router.post(
    "/resources",
    response_model=ResourceSnapshotRead,
    status_code=status.HTTP_201_CREATED,
)
def record_resource_snapshot(
    payload: ResourceSnapshotCreate,
    db: Session = Depends(get_db),
) -> ResourceSnapshotRead:
    return _service.add_resource_snapshot(db, payload)


@router.post(
    "/upgrades",
    response_model=VillageUpgradeItemRead,
    status_code=status.HTTP_201_CREATED,
)
def add_upgrade_item(
    payload: VillageUpgradeItemCreate,
    db: Session = Depends(get_db),
) -> VillageUpgradeItemRead:
    return _service.add_upgrade_item(db, payload)


@router.patch("/upgrades/{item_id}", response_model=VillageUpgradeItemRead)
def update_upgrade_item(
    item_id: int,
    payload: VillageUpgradeItemUpdate,
    db: Session = Depends(get_db),
) -> VillageUpgradeItemRead:
    return _service.update_upgrade_item(db, item_id, payload)


@router.delete("/upgrades/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_upgrade_item(
    item_id: int,
    db: Session = Depends(get_db),
) -> None:
    _service.delete_upgrade_item(db, item_id)


@router.get("/memories", response_model=list[MemoryRecordRead])
def list_memories(
    profile_id: int | None = Query(default=None, ge=1),
    war_id: int | None = Query(default=None, ge=1),
    category: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[MemoryRecordRead]:
    return _service.list_memories(
        db,
        profile_id=profile_id,
        war_id=war_id,
        category=category,
        verification_status=verification_status,
    )


@router.post(
    "/memories",
    response_model=MemoryRecordRead,
    status_code=status.HTTP_201_CREATED,
)
def create_memory(
    payload: MemoryRecordCreate,
    db: Session = Depends(get_db),
) -> MemoryRecordRead:
    return _service.create_memory(db, payload)


@router.patch("/memories/{memory_id}", response_model=MemoryRecordRead)
def update_memory(
    memory_id: int,
    payload: MemoryRecordUpdate,
    db: Session = Depends(get_db),
) -> MemoryRecordRead:
    return _service.update_memory(db, memory_id, payload)


@router.delete("/memories/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_memory(
    memory_id: int,
    db: Session = Depends(get_db),
) -> None:
    _service.delete_memory(db, memory_id)


@router.post("/memories/sync", response_model=MemorySyncResponse)
def sync_memories(
    payload: MemorySyncRequest,
    db: Session = Depends(get_db),
) -> MemorySyncResponse:
    return _service.sync_memories(db, payload)


@router.get("/memories/patterns", response_model=MemoryPatternSummary)
def get_memory_patterns(
    profile_id: int | None = Query(default=None, ge=1),
    war_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> MemoryPatternSummary:
    return _service.get_memory_patterns(db, profile_id=profile_id, war_id=war_id)


@router.post(
    "/economy/plan",
    response_model=ProgressionPlanRead,
    status_code=status.HTTP_201_CREATED,
)
def generate_economy_plan(
    payload: ProgressionPlanRequest,
    db: Session = Depends(get_db),
) -> ProgressionPlanRead:
    return _service.generate_economy_plan(db, payload)


@router.post(
    "/chief-review",
    response_model=ChiefReviewerReportRead,
    status_code=status.HTTP_201_CREATED,
)
def run_chief_review(
    payload: ChiefReviewRequest,
    db: Session = Depends(get_db),
) -> ChiefReviewerReportRead:
    return _service.run_chief_review(db, payload)


@router.post(
    "/orchestrate",
    response_model=Module3OrchestrationRunRead,
    status_code=status.HTTP_201_CREATED,
)
def orchestrate_module3(
    payload: Module3OrchestrateRequest,
    db: Session = Depends(get_db),
) -> Module3OrchestrationRunRead:
    return _service.orchestrate(db, payload)
