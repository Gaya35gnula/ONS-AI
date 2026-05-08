from backend.database import SessionLocal
from backend.services.orchestrator import get_orchestrator_health, run_orchestrator_once


def main() -> None:
    db = SessionLocal()
    try:
        before = get_orchestrator_health(db)
        result = run_orchestrator_once(db)
        after = get_orchestrator_health(db)

        print("health_before:", before)
        print("orchestrator_result:", result)
        print("health_after:", after)
    finally:
        db.close()


if __name__ == "__main__":
    main()
