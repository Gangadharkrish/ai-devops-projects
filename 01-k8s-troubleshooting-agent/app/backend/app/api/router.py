"""Collects every route module into one router that main.py includes."""

from fastapi import APIRouter

from app.api.routes import clusters, health, history, investigate

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(investigate.router)
api_router.include_router(history.router)
api_router.include_router(clusters.router)
