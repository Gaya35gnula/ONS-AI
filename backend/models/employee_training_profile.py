import uuid

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from backend.database import Base


class EmployeeTrainingProfile(Base):
    __tablename__ = "employee_training_profiles"
    __table_args__ = (
        CheckConstraint("autonomy_level IN ('low','medium','high')", name="ck_training_autonomy"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    name = Column(String, nullable=False)
    role = Column(String, nullable=False)
    instructions = Column(Text, nullable=True)
    autonomy_level = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
