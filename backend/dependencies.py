try:
    from database import SessionLocal
except ImportError:
    from backend.database import SessionLocal


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
