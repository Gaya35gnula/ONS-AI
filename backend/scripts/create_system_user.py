"""Create the system user for background task execution."""
from uuid import UUID

from backend.database import SessionLocal
from backend.models.organization import Organization  # noqa: F401 — register FK table
from backend.models.user import User
from backend.security import hash_password

SYSTEM_USER_ID = UUID("11111111-1111-1111-1111-111111111111")


def run():
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.id == SYSTEM_USER_ID).first()
        if existing:
            print("System user already exists")
            return

        user = User(
            id=SYSTEM_USER_ID,
            email="system@ai.internal",
            password_hash=hash_password("__system_no_login__"),
            role="system",
        )
        db.add(user)
        db.commit()
        print(f"System user created: {SYSTEM_USER_ID}")
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    run()
