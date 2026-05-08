import uuid

from sqlalchemy import Column, ForeignKey, String
from sqlalchemy.dialects.postgresql import ARRAY, UUID

from backend.database import Base


class TrainingToolSkill(Base):
    __tablename__ = "training_tool_skills"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    training_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("employee_training_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    tool_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tool_registry.id"),
        nullable=True,
    )
    allowed_operations = Column(ARRAY(String), nullable=True)
