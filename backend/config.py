import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql://ai_user:strongpassword@localhost:5432/ai_workforce",
    )
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    env: str = os.getenv("ENV", "development")
    orchestrator_max_delegation_depth: int = int(os.getenv("ORCHESTRATOR_MAX_DELEGATION_DEPTH", "5"))


settings = Settings()
