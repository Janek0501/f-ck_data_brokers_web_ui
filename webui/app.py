"""Authenticated local web interface for f*ck_data_brokers."""
from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field
from starlette.staticfiles import StaticFiles

from fuck_data_brokers import mcp_server

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
USERNAME = os.environ.get("FDB_WEB_USER", "admin")
PASSWORD = os.environ.get("FDB_WEB_PASSWORD", "")
if len(PASSWORD) < 20:
    raise RuntimeError("FDB_WEB_PASSWORD must be set to a random value of at least 20 characters")

security = HTTPBasic(auto_error=False)
app = FastAPI(title="Privacy Desk", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Mail sending is deliberately separated from all other actions.
SEND_TOOL = "fdb_send"


class ToolRequest(BaseModel):
    arguments: dict[str, Any] = Field(default_factory=dict)
    confirm_send: bool = False


def require_auth(credentials: HTTPBasicCredentials | None = Depends(security)) -> str:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, headers={"WWW-Authenticate": "Basic"})
    user_ok = hmac.compare_digest(credentials.username.encode(), USERNAME.encode())
    pass_ok = hmac.compare_digest(credentials.password.encode(), PASSWORD.encode())
    if not (user_ok and pass_ok):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, headers={"WWW-Authenticate": "Basic"})
    return credentials.username


@app.get("/", include_in_schema=False)
def index(_: str = Depends(require_auth)):
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health(_: str = Depends(require_auth)):
    return {"ok": True, "app": "privacy-desk"}


@app.get("/api/tools")
def tools(_: str = Depends(require_auth)):
    return [
        {"name": name, "description": description, "fields": fields, "required": required,
         "requires_confirmation": name == SEND_TOOL}
        for name, description, fields, required in mcp_server.TOOLS
    ]


@app.get("/api/status")
def status_view(_: str = Depends(require_auth)):
    return mcp_server.call_tool("fdb_status", {})


@app.post("/api/tools/{name}")
def run_tool(name: str, request: ToolRequest, _: str = Depends(require_auth)):
    known = {item[0] for item in mcp_server.TOOLS}
    if name not in known:
        raise HTTPException(404, "Unknown action")
    if name == SEND_TOOL and not request.confirm_send:
        raise HTTPException(400, "Sending requires explicit confirmation")
    try:
        return {"ok": True, "result": mcp_server.call_tool(name, request.arguments)}
    except Exception as exc:
        # Keep the service alive; do not expose tracebacks or server paths.
        return {"ok": False, "error": str(exc)}


@app.get("/api/profile")
def profile(_: str = Depends(require_auth)):
    from fuck_data_brokers import storage
    state = storage.load()
    return state.get("profile") or {}
