"""Collects every route module into one router that main.py includes."""

from fastapi import APIRouter

from app.api.routes import health

api_router = APIRouter()
api_router.include_router(health.router)
# Future: api_router.include_router(investigations.router)
