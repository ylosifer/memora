"""Demo scenario seeding and reset endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.demo_service import DemoService

router = APIRouter(prefix="/demo", tags=["demo"])
demo_service = DemoService()


@router.post("/seed")
def seed_demo_data(
    reset: bool = Query(default=False, description="Reset existing database before seeding"),
    db: Session = Depends(get_db),
):
    """Populate the database with the preconfigured infrastructure demonstration scenario."""
    return demo_service.seed_demo(db, reset_first=reset)


@router.post("/reset")
def reset_demo_data(db: Session = Depends(get_db)):
    """Clear all stored memories, sources, conflicts, and audit logs."""
    demo_service.reset_database(db)
    return {"reset": True, "message": "Database cleared."}
