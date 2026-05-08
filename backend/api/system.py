from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

try:
    from database import SessionLocal
    from services.orchestrator import get_orchestrator_health, run_orchestrator_once
except ImportError:
    from backend.database import SessionLocal
    from backend.services.orchestrator import get_orchestrator_health, run_orchestrator_once


router = APIRouter(prefix="/system", tags=["system"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/orchestrator-run")
def run_orchestrator(db: Session = Depends(get_db)) -> dict:
    return run_orchestrator_once(db)


@router.get("/orchestrator-health")
def orchestrator_health(db: Session = Depends(get_db)) -> dict:
    return get_orchestrator_health(db)
