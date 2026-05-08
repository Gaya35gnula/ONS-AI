import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from models.role_template import RoleTemplate  # noqa: E402


ROLE_TEMPLATES = [
    {
        "name": "Analyst",
        "description": "Analyzes information and prepares summaries or insights.",
        "default_behavior_profile": {
            "style": "analytical",
            "initiative": "low",
            "output": "drafts",
        },
        "default_approval_posture": "always_ask",
        "risk_level": "low",
    },
    {
        "name": "Operator",
        "description": "Executes defined tasks carefully under instruction.",
        "default_behavior_profile": {
            "style": "procedural",
            "initiative": "medium",
            "output": "actions",
        },
        "default_approval_posture": "always_ask",
        "risk_level": "medium",
    },
    {
        "name": "Coordinator",
        "description": "Tracks progress, follows up, and keeps work moving.",
        "default_behavior_profile": {
            "style": "organizational",
            "initiative": "medium",
            "output": "updates",
        },
        "default_approval_posture": "always_ask",
        "risk_level": "medium",
    },
    {
        "name": "Manager",
        "description": "Reviews, approves, and escalates decisions.",
        "default_behavior_profile": {
            "style": "judgment",
            "initiative": "low",
            "output": "decisions",
        },
        "default_approval_posture": "always_ask",
        "risk_level": "high",
    },
    {
        "name": "Auditor",
        "description": "Checks compliance and flags anomalies.",
        "default_behavior_profile": {
            "style": "skeptical",
            "initiative": "none",
            "output": "findings",
        },
        "default_approval_posture": "always_ask",
        "risk_level": "high",
    },
    {
        "name": "ExecutiveAssistant",
        "description": "Prepares briefings, summaries, and drafts for leaders.",
        "default_behavior_profile": {
            "style": "supportive",
            "initiative": "low",
            "output": "briefs",
        },
        "default_approval_posture": "always_ask",
        "risk_level": "medium",
    },
]


def main() -> None:
    env_path = ROOT / ".env"
    load_dotenv(dotenv_path=env_path)

    engine = create_engine(os.environ["DATABASE_URL"])
    Session = sessionmaker(bind=engine)
    session = Session()

    created = 0
    try:
        for template in ROLE_TEMPLATES:
            existing = (
                session.query(RoleTemplate)
                .filter(RoleTemplate.name == template["name"])
                .one_or_none()
            )
            if existing:
                continue

            record = RoleTemplate(**template)
            session.add(record)
            created += 1

        if created:
            session.commit()
        else:
            session.rollback()
    finally:
        session.close()

    if created:
        print(f"Inserted {created} role templates.")
    else:
        print("Role templates already present. No changes made.")


if __name__ == "__main__":
    main()
