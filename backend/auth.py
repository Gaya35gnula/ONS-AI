from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer
from jose import jwt

from security import ALGORITHM, SECRET_KEY

security = HTTPBearer()


def get_current_user(token=Depends(security)):
    try:
        payload = jwt.decode(token.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except Exception as exc:  # Catch decode errors and propagate as 401
        raise HTTPException(status_code=401, detail="Invalid token") from exc
