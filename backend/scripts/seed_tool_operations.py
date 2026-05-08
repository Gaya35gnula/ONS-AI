import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from models.tool import ToolDefinition, ToolOperation  # noqa: E402


def ensure_accounting_system(session) -> ToolDefinition:
    tool = (
        session.query(ToolDefinition)
        .filter(ToolDefinition.name == "AccountingSystem")
        .first()
    )
    if tool:
        return tool

    tool = ToolDefinition(
        name="AccountingSystem",
        description="Read-only finance data mirror used for audits and draft invoices.",
        allowed_operations=[
            "read_transactions",
            "view_reports",
            "create_invoice",
            "update_invoice",
            "issue_refund",
            "delete_invoice",
        ],
        blocked_operations=[],
        risk_level="medium",
        approval_required=True,
        executor_key=None,
    )
    session.add(tool)
    session.commit()
    session.refresh(tool)
    print("Created AccountingSystem tool definition")
    return tool


def seed_operations(session, tool: ToolDefinition) -> None:
    definitions = [
        {
            "operation_name": "read_transactions",
            "description": "List posted transactions for read-only reconciliation.",
            "risk_level": "low",
            "requires_approval_default": False,
            "is_reversible": True,
            "is_read_only": True,
        },
        {
            "operation_name": "view_reports",
            "description": "Render income, cash flow, and balance sheet reports.",
            "risk_level": "low",
            "requires_approval_default": False,
            "is_reversible": True,
            "is_read_only": True,
        },
        {
            "operation_name": "create_invoice",
            "description": "Draft an invoice in a pending state for human review.",
            "risk_level": "medium",
            "requires_approval_default": True,
            "is_reversible": True,
            "is_read_only": False,
        },
        {
            "operation_name": "update_invoice",
            "description": "Modify an existing invoice prior to approval.",
            "risk_level": "medium",
            "requires_approval_default": True,
            "is_reversible": True,
            "is_read_only": False,
        },
        {
            "operation_name": "issue_refund",
            "description": "Initiate a refund to a customer account (irreversible).",
            "risk_level": "high",
            "requires_approval_default": True,
            "is_reversible": False,
            "is_read_only": False,
        },
        {
            "operation_name": "delete_invoice",
            "description": "Delete an issued invoice (only for voided documents).",
            "risk_level": "high",
            "requires_approval_default": True,
            "is_reversible": False,
            "is_read_only": False,
        },
    ]

    for definition in definitions:
        record = (
            session.query(ToolOperation)
            .filter(
                ToolOperation.tool_id == tool.id,
                ToolOperation.operation_name == definition["operation_name"],
            )
            .first()
        )
        if record:
            updated = False
            for field, value in definition.items():
                if getattr(record, field) != value:
                    setattr(record, field, value)
                    updated = True
            if updated:
                session.add(record)
                print(f"Updated operation {definition['operation_name']}")
            continue

        record = ToolOperation(tool_id=tool.id, **definition)
        session.add(record)
        print(f"Created operation {definition['operation_name']}")

    session.commit()


def main() -> None:
    env_path = ROOT / ".env"
    load_dotenv(dotenv_path=env_path)

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")

    engine = create_engine(database_url)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        tool = ensure_accounting_system(session)
        seed_operations(session, tool)
    finally:
        session.close()


if __name__ == "__main__":
    main()
