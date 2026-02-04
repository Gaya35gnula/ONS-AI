from fastapi import Depends, FastAPI
from sqlalchemy.orm import Session

from dependencies import get_db
from models.organization import Organization

app = FastAPI(title="AI Workforce Platform")


@app.get("/health")
def health() -> dict[str, str]:
    # Simple heartbeat endpoint for Day 1 smoke checks
    return {"status": "ok"}


@app.post("/orgs")
def create_org(name: str, db: Session = Depends(get_db)) -> dict[str, str]:
    # Minimal Day 2 endpoint to validate database writes
    org = Organization(name=name)
    db.add(org)
    db.commit()
    db.refresh(org)

    return {"id": str(org.id), "name": org.name}
