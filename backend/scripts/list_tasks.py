from backend.database import SessionLocal
from backend.models.task import Task


def main() -> None:
    db = SessionLocal()
    try:
        tasks = db.query(Task).order_by(Task.created_at.desc()).all()
        for task in tasks:
            print(task.id, task.task_type, task.status, task.payload)
    finally:
        db.close()


if __name__ == "__main__":
    main()
