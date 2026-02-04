from database import Base, engine
from models.ai_employee import AIEmployee
from models.execution_log import ExecutionLog
from models.organization import Organization
from models.task import Task
from models.user import User

Base.metadata.create_all(bind=engine)
