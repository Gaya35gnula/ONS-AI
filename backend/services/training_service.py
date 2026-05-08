from typing import Any

from sqlalchemy import text


def get_training_profile_bundle(db: Any, training_profile_id: Any) -> dict[str, Any] | None:
    profile = db.execute(
        text(
            """
            SELECT id, workspace_id, name, role, instructions, autonomy_level
            FROM employee_training_profiles
            WHERE id = :profile_id
            LIMIT 1
            """
        ),
        {"profile_id": training_profile_id},
    ).fetchone()

    if profile is None:
        return None

    knowledge = db.execute(
        text(
            """
            SELECT title, content
            FROM training_knowledge
            WHERE training_profile_id = :profile_id
            ORDER BY title
            """
        ),
        {"profile_id": training_profile_id},
    ).fetchall()

    skills = db.execute(
        text(
            """
            SELECT tool_id, allowed_operations
            FROM training_tool_skills
            WHERE training_profile_id = :profile_id
            """
        ),
        {"profile_id": training_profile_id},
    ).fetchall()

    return {
        "id": str(profile[0]),
        "workspace_id": str(profile[1]) if profile[1] else None,
        "name": profile[2],
        "role": profile[3],
        "instructions": profile[4],
        "autonomy_level": profile[5],
        "knowledge": [{"title": row[0], "content": row[1]} for row in knowledge],
        "tool_skills": [
            {
                "tool_id": str(row[0]) if row[0] else None,
                "allowed_operations": row[1] or [],
            }
            for row in skills
        ],
    }
