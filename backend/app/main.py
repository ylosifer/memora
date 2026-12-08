"""FastAPI application entrypoint for Memora."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.routes import audit, conflicts, demo, health, memories
from app.services.demo_service import DemoService

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite schema and seed demo data on initial empty startup."""
    init_db()
    db = SessionLocal()
    try:
        # Seed preconfigured demo scenario only if the database is completely empty
        DemoService().seed_demo(db, reset_first=False)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Conflict-Aware Temporal Memory Engine for AI Agents",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api")
app.include_router(memories.router, prefix="/api")
app.include_router(conflicts.router, prefix="/api")
app.include_router(audit.router, prefix="/api")
app.include_router(demo.router, prefix="/api")


@app.get("/")
def root():
    """Root metadata endpoint."""
    return {
        "name": "Memora",
        "tagline": "An AI memory that evolves, remembers context, resolves contradictions, and knows what is true now.",
        "docs": "/docs",
        "health": "/api/health",
    }
