"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1 import (
    assessments,
    game_data,
    health,
    intelligence,
    optimizer,
    players,
    targets,
    village_progression,
    visual_lab,
    war_predictor,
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
api_router.include_router(village_progression.router)
api_router.include_router(game_data.router)
api_router.include_router(war_predictor.router)
