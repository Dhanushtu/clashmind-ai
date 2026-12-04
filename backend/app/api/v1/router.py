"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1 import (
    assessments,
    health,
    intelligence,
    optimizer,
    players,
    targets,
    visual_lab,
    wars,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(wars.router)
api_router.include_router(players.router)
api_router.include_router(targets.router)
api_router.include_router(assessments.router)
api_router.include_router(intelligence.router)
api_router.include_router(optimizer.router)
api_router.include_router(visual_lab.router)
