from backend.database import SessionLocal
from backend.models.task_plan import TaskPlan


def main() -> None:
    db = SessionLocal()
    try:
        plans = db.query(TaskPlan).order_by(TaskPlan.step_order).all()
        for plan in plans:
            print(plan.step_order, plan.step_type, plan.status)
    finally:
        db.close()


if __name__ == "__main__":
    main()
