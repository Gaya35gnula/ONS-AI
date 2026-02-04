from typing import Any, Dict, List

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session

from auth import get_current_user
from dependencies import get_db
from models.ai_employee import AIEmployee
from models.organization import Organization
from models.user import User
from security import create_access_token, hash_password, verify_password

app = FastAPI(title="AI Workforce Platform")


@app.get("/health")
def health() -> dict[str, str]:
    # Simple heartbeat endpoint for Day 1 smoke checks
    return {"status": "ok"}


@app.post("/signup")
def signup(
    email: str,
    password: str,
    org_name: str,
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already exists")

    org = Organization(name=org_name)
    db.add(org)
    db.commit()
    db.refresh(org)

    user = User(
        email=email,
        password_hash=hash_password(password),
        org_id=org.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token({"user_id": str(user.id), "org_id": str(org.id)})
    return {"access_token": token}


@app.post("/login")
def login(email: str, password: str, db: Session = Depends(get_db)) -> Dict[str, str]:
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"user_id": str(user.id), "org_id": str(user.org_id)})
    return {"access_token": token}


@app.get("/employees")
def list_employees(
    auth: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    # Enforce organization scoping for every data access
    employees = (
        db.query(AIEmployee)
        .filter(AIEmployee.org_id == auth["org_id"])
        .order_by(AIEmployee.created_at.asc())
        .all()
    )

    result: List[Dict[str, Any]] = []
    for employee in employees:
        result.append(
            {
                "id": str(employee.id),
                "org_id": str(employee.org_id),
                "role": employee.role,
                "system_prompt": employee.system_prompt,
                "tools": employee.tools,
                "permissions": employee.permissions,
                "created_at": employee.created_at.isoformat() if employee.created_at else None,
            }
        )
    return result
