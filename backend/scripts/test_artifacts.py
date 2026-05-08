from backend.database import SessionLocal
from backend.models.artifact import Artifact


def main() -> None:
    db = SessionLocal()
    try:
        artifacts = db.query(Artifact).order_by(Artifact.created_at.desc()).all()
        for artifact in artifacts:
            print(artifact.artifact_type, artifact.content)
    finally:
        db.close()


if __name__ == "__main__":
    main()
