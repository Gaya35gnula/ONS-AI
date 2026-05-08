from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

try:
    from database import SessionLocal
    from models.artifact import Artifact
except ImportError:
    from backend.database import SessionLocal
    from backend.models.artifact import Artifact


router = APIRouter(prefix="/artifacts", tags=["artifacts"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/")
def list_artifacts(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.query(Artifact).order_by(Artifact.created_at.desc()).limit(100).all()
    return [
        {
            "id": str(row.id),
            "task_id": str(row.task_id),
            "employee_id": str(row.employee_id),
            "artifact_type": row.artifact_type,
            "content": row.content,
        }
        for row in rows
    ]
