import uuid

from sqlalchemy import Column, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID

from backend.database import Base


class TrainingKnowledge(Base):
    __tablename__ = "training_knowledge"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    training_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("employee_training_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = Column(String, nullable=True)
    content = Column(Text, nullable=True)
