from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None

def _load_env_file(path: Path) -> None:
    if not path.exists() or not path.is_file():
        return
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            raw = line.strip()
            if not raw or raw.startswith("#") or "=" not in raw:
                continue
            key, value = raw.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and not (os.environ.get(key) or "").strip():
                os.environ[key] = value
    except Exception:
        return

if load_dotenv is not None:
    _HERE = Path(__file__).resolve().parent
    load_dotenv(_HERE / ".env", override=True)
    load_dotenv(_HERE.parent / ".env", override=True)
else:
    _HERE = Path(__file__).resolve().parent
    _load_env_file(_HERE / ".env")
    _load_env_file(_HERE.parent / ".env")


class NangoService:
    def __init__(self) -> None:
        self.base_url = (os.getenv("NANGO_BASE_URL") or "https://api.nango.dev").strip().rstrip("/")
        self.secret_key = (os.getenv("NANGO_SECRET_KEY") or "").strip()

    @staticmethod
    def _read_key_from_env_file() -> str:
        here = Path(__file__).resolve().parent
        candidates = [here / ".env", here.parent / ".env"]
        for path in candidates:
            if not path.exists() or not path.is_file():
                continue
            try:
                for line in path.read_text(encoding="utf-8").splitlines():
                    raw = line.strip()
                    if not raw or raw.startswith("#") or "=" not in raw:
                        continue
                    key, value = raw.split("=", 1)
                    if key.strip() != "NANGO_SECRET_KEY":
                        continue
                    parsed = value.strip().strip('"').strip("'")
                    if parsed:
                        return parsed
            except Exception:
                continue
        return ""

    def _headers(self) -> Dict[str, str]:
        if not self.secret_key:
            self.secret_key = (os.getenv("NANGO_SECRET_KEY") or "").strip() or self._read_key_from_env_file()
        if not self.secret_key:
            raise RuntimeError("NANGO_SECRET_KEY is required")
        return {
            "Authorization": f"Bearer {self.secret_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def key_loaded(self) -> bool:
        if self.secret_key:
            return True
        self.secret_key = (os.getenv("NANGO_SECRET_KEY") or "").strip() or self._read_key_from_env_file()
        return bool(self.secret_key)

    def create_connect_session(
        self,
        *,
        user_id: str,
        org_id: str,
        allowed_integrations: List[str],
    ) -> Dict[str, Any]:
        payload = {
            "tags": {
                "end_user_id": user_id,
                "organization_id": org_id,
            },
            "allowed_integrations": allowed_integrations,
        }

        timeout = httpx.Timeout(25.0, connect=5.0)
        with httpx.Client(timeout=timeout) as client:
            response = client.post(
                f"{self.base_url}/connect/sessions",
                headers=self._headers(),
                json=payload,
            )

        if response.status_code >= 400:
            detail = response.text or "Nango connect session request failed"
            raise RuntimeError(detail)

        data = response.json() if response.content else {}
        if not isinstance(data, dict):
            raise RuntimeError("Nango returned an invalid session payload")
        return data

    def get_connection_details(self, *, connection_id: str) -> Dict[str, Any]:
        cleaned = str(connection_id or "").strip()
        if not cleaned:
            raise RuntimeError("connection_id is required")

        timeout = httpx.Timeout(25.0, connect=5.0)
        with httpx.Client(timeout=timeout) as client:
            response = client.get(
                f"{self.base_url}/connection/{cleaned}",
                headers=self._headers(),
            )

        if response.status_code >= 400:
            detail = response.text or "Nango connection details request failed"
            raise RuntimeError(detail)

        data = response.json() if response.content else {}
        if not isinstance(data, dict):
            raise RuntimeError("Nango returned an invalid connection payload")
        return data

    def execute_proxy_request(
        self,
        *,
        connection_id: str,
        provider: str,
        endpoint: str,
        method: str = "GET",
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        cloud_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a Nango proxy request with proper cloudId handling for Jira."""
        if provider == "jira" and cloud_id:
            proxy_url = f"{self.base_url}/proxy/ex/jira/{cloud_id}{endpoint}"
        else:
            proxy_url = f"{self.base_url}/proxy/{provider}{endpoint}"

        headers = self._headers()
        headers["Connection-Id"] = connection_id

        timeout = httpx.Timeout(25.0, connect=5.0)
        with httpx.Client(timeout=timeout) as client:
            if method.upper() == "GET":
                response = client.get(proxy_url, headers=headers, params=params or {})
            elif method.upper() == "POST":
                response = client.post(proxy_url, headers=headers, json=json_body or {})
            elif method.upper() == "PUT":
                response = client.put(proxy_url, headers=headers, json=json_body or {})
            elif method.upper() == "DELETE":
                response = client.delete(proxy_url, headers=headers)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

        if response.status_code >= 400:
            detail = response.text or f"Nango proxy request failed with status {response.status_code}"
            raise RuntimeError(detail)

        return response.json() if response.content else {}


nango_service = NangoService()
