"""Health check endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Verify API, database connectivity, and Gemini availability."""
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "healthy" if db_ok else "degraded",
        "service": "memora-backend",
        "version": settings.app_version,
        "database": "connected" if db_ok else "error",
        "llm_mode": "gemini" if settings.has_gemini_key else "deterministic_fallback",
        "gemini_model": settings.gemini_model if settings.has_gemini_key else None,
    }
