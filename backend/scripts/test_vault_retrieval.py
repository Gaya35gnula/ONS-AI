from sqlalchemy.orm import Session
from backend.database import SessionLocal
from backend.models.tool_connection import ToolConnection
from backend.models.tool_secret import ToolSecret
from backend.utils.encryption import decrypt_value

WORKSPACE_ID = "2a17df27-a92d-40da-953e-6e2bb61aaf07"
CONNECTION_ID = "16d821a5-826a-4bc6-aaca-1698bc3972ce"

def run():
    db: Session = SessionLocal()
    try:
        # 1️⃣ Fetch connection
        connection = db.query(ToolConnection).filter(
            ToolConnection.id == CONNECTION_ID,
            ToolConnection.workspace_id == WORKSPACE_ID
        ).first()

        if not connection:
            print("Connection not found")
            return

        print("Connection loaded ✔")

        # 2️⃣ Fetch secrets
        secrets = db.query(ToolSecret).filter(
            ToolSecret.tool_connection_id == CONNECTION_ID
        ).all()

        print(f"Secrets found: {len(secrets)}")

        # 3️⃣ Decrypt each secret
        for s in secrets:
            decrypted = decrypt_value(s.encrypted_value)
            print(f"Secret key: {s.secret_key}")
            print(f"Decrypted value matches? {'Yes' if decrypted else 'No'}")

    finally:
        db.close()


if __name__ == "__main__":
    run()
