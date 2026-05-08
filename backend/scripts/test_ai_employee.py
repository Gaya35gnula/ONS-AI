from backend.database import SessionLocal
from backend.models.ai_employee import AIEmployee


def main() -> None:
    db = SessionLocal()
    try:
        employees = db.query(AIEmployee).order_by(AIEmployee.created_at.asc()).all()
        for emp in employees:
            print(emp.id, emp.name, emp.role, emp.status)
    finally:
        db.close()


if __name__ == "__main__":
    main()
