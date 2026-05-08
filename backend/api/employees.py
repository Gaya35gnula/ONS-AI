from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

try:
    from database import SessionLocal
    from models.ai_employee import AIEmployee
    from models.employee_training_profile import EmployeeTrainingProfile
except ImportError:
    from backend.database import SessionLocal
    from backend.models.ai_employee import AIEmployee
    from backend.models.employee_training_profile import EmployeeTrainingProfile


router = APIRouter(prefix="/employees", tags=["employees"])


class EmployeeCreateRequest(BaseModel):
    workspace_id: UUID | None = None
    name: str | None = None
    training_profile_id: UUID | None = None
    role: str | None = None
    system_prompt: str | None = None


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/")
def list_employees(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.query(AIEmployee).order_by(AIEmployee.created_at.desc()).limit(100).all()
    return [{"id": str(row.id), "name": row.name, "role": row.role, "status": row.status} for row in rows]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    from backend.services.rag_service import rag_service
    
    profile = None
    if payload.training_profile_id:
        profile = (
            db.query(EmployeeTrainingProfile)
            .filter(EmployeeTrainingProfile.id == payload.training_profile_id)
            .first()
        )
        if not profile:
            raise HTTPException(status_code=404, detail="Training profile not found")

    employee = AIEmployee(
        workspace_id=payload.workspace_id or (profile.workspace_id if profile else None),
        name=payload.name,
        role=payload.role or (profile.role if profile else "Data Analyst"),
        system_prompt=payload.system_prompt or "You are an AI employee.",
        training_profile_id=(profile.id if profile else None),
        status="active" if profile else "draft",
        tools=[],
        permissions={},
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)
    
    # Process custom training documents with RAG if provided
    rag_status = None
    if hasattr(payload, 'custom_training') and payload.custom_training:
        custom = payload.custom_training
        documents = custom.get('documents', [])
        
        if documents and len(documents) > 0:
            try:
                rag_result = rag_service.process_documents(
                    file_paths=documents,
                    employee_id=str(employee.id),
                    metadata={
                        "tool_name": custom.get('tool_name'),
                        "instructions": custom.get('instructions'),
                        "api_endpoint": custom.get('api_endpoint'),
                        "auth_type": custom.get('auth_type')
                    }
                )
                rag_status = {
                    "success": True,
                    "chunks": rag_result["chunks_created"],
                    "documents": len(documents)
                }
            except Exception as e:
                print(f"Warning: RAG processing failed for employee {employee.id}: {e}")
                rag_status = {
                    "success": False,
                    "error": str(e)
                }

    response = {
        "id": str(employee.id),
        "workspace_id": str(employee.workspace_id) if employee.workspace_id else None,
        "name": employee.name,
        "role": employee.role,
        "training_profile_id": str(employee.training_profile_id) if employee.training_profile_id else None,
    }
    
    if rag_status:
        response["rag_processing"] = rag_status
    
    return response


class EmployeeStatusUpdate(BaseModel):
    is_active: bool


@router.patch("/{employee_id}/status")
def update_employee_status(
    employee_id: UUID,
    payload: EmployeeStatusUpdate,
    db: Session = Depends(get_db)
) -> dict[str, Any]:
    """
    Update employee active/paused status
    """
    employee = db.query(AIEmployee).filter(AIEmployee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    employee.is_active = payload.is_active
    employee.status = "active" if payload.is_active else "paused"
    db.commit()
    db.refresh(employee)
    
    return {
        "id": str(employee.id),
        "name": employee.name,
        "is_active": employee.is_active,
        "status": employee.status
    }


@router.delete("/{employee_id}")
def delete_employee(
    employee_id: UUID,
    db: Session = Depends(get_db)
) -> dict[str, Any]:
    """
    Delete an employee
    """
    employee = db.query(AIEmployee).filter(AIEmployee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    db.delete(employee)
    db.commit()
    
    return {"success": True, "id": str(employee_id)}

