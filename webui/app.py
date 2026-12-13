"""Authenticated local web interface for f*ck_data_brokers."""
from __future__ import annotations

import hmac
import logging
import os
import json
import re
import imaplib
import smtplib
import ssl
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, ConfigDict, Field
from starlette.staticfiles import StaticFiles

from fuck_data_brokers import errors, laws, mcp_server, replies

log = logging.getLogger("privacy_desk")
BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
USERNAME = os.environ.get("FDB_WEB_USER", "admin")
PASSWORD = os.environ.get("FDB_WEB_PASSWORD", "")
if len(PASSWORD) < 20:
    raise RuntimeError("FDB_WEB_PASSWORD must be set to a random value of at least 20 characters")

security = HTTPBasic(auto_error=False)
app = FastAPI(title="Privacy Desk", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
SEND_TOOL = "fdb_send"

AUTOMATION_FILE = Path(os.environ.get("FDB_HOME") or Path.home() / ".fuck_data_brokers") / "automation.json"
GMAIL_DOMAIN = re.compile(r"@(gmail\\.com|googlemail\\.com)$", re.I)


def load_automation() -> dict[str, Any]:
    try:
        data = json.loads(AUTOMATION_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_automation(data: dict[str, Any]) -> None:
    AUTOMATION_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = AUTOMATION_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(temp, 0o600)
    os.replace(temp, AUTOMATION_FILE)
    os.chmod(AUTOMATION_FILE, 0o600)


def verify_gmail(address: str, password: str) -> None:
    context = ssl.create_default_context()
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as smtp:
        smtp.ehlo()
        smtp.starttls(context=context)
        smtp.ehlo()
        smtp.login(address, password)
    with imaplib.IMAP4_SSL("imap.gmail.com", 993, ssl_context=context, timeout=20) as imap:
        imap.login(address, password)
        imap.logout()



class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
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


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    if request.url.path.startswith("/outbox/"):
        response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    else:
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/", include_in_schema=False)
def index(_: str = Depends(require_auth)):
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health(_: str = Depends(require_auth)):
    return {"ok": True, "app": "privacy-desk"}


@app.get("/api/tools")
def tools(_: str = Depends(require_auth)):
    definitions = []
    for name, description, fields, required in mcp_server.TOOLS:
        choices = {}
        if "place" in fields:
            choices["place"] = [{"value": key, "label": value[0]} for key, value in laws.PLACES.items()]
        if "kind" in fields:
            choices["kind"] = [{"value": key, "label": key.replace("_", " ")}
                               for key in replies.MEANING if key != "unclear"]
        if "reply_only" in fields:
            choices["reply_only"] = [{"value": "", "label": "Nein (Standard)"}, {"value": "yes", "label": "Ja"}]
        if "undo" in fields:
            choices["undo"] = [{"value": "", "label": "Nicht wieder aufnehmen"}, {"value": "yes", "label": "Wieder aufnehmen"}]
        if "read_inbox" in fields:
            choices["read_inbox"] = [{"value": "", "label": "Nein"}, {"value": "yes", "label": "Ja, vorher Postfach prüfen"}]
        if "on" in fields:
            choices["on"] = [{"value": "", "label": "Nur Status anzeigen"},
                             {"value": "yes", "label": "Ja, einschließen"}, {"value": "no", "label": "Nein, ausschließen"}]
        definitions.append({
            "name": name, "description": description, "fields": fields, "required": required,
            "choices": choices, "requires_confirmation": name == SEND_TOOL,
        })
    return definitions


@app.get("/api/status")
def status_view(_: str = Depends(require_auth)):
    return mcp_server.call_tool("fdb_status", {})


@app.post("/api/tools/{name}")
def run_tool(name: str, request: ToolRequest, _: str = Depends(require_auth)):
    definition = next((item for item in mcp_server.TOOLS if item[0] == name), None)
    if definition is None:
        raise HTTPException(404, "Unbekannte Aktion")
    _, _, fields, required = definition
    unknown = set(request.arguments) - set(fields)
    if unknown:
        raise HTTPException(422, "Unbekannte Eingabefelder: " + ", ".join(sorted(unknown)))
    missing = [key for key in required if not str(request.arguments.get(key, "")).strip()]
    if missing:
        raise HTTPException(422, "Bitte Pflichtfelder ausfüllen: " + ", ".join(missing))
    for key, value in request.arguments.items():
        if not isinstance(value, (str, int, float, bool)) or len(str(value)) > 20000:
            raise HTTPException(422, f"Ungültiger oder zu langer Wert für {key}")
        value = str(value).strip()
        if key == "limit":
            try:
                number = int(value)
            except ValueError:
                raise HTTPException(422, "Die Anzahl muss eine ganze Zahl sein.") from None
            if not 1 <= number <= 500:
                raise HTTPException(422, "Die Anzahl muss zwischen 1 und 500 liegen.")
            value = str(number)
        if key == "place" and value not in laws.PLACES:
            raise HTTPException(422, "Bitte einen gültigen Rechtsraum auswählen.")
        if key == "kind" and value not in replies.MEANING:
            raise HTTPException(422, "Bitte eine gültige Antwortkategorie auswählen.")
        if key in {"reply_only", "undo", "read_inbox", "on"} and value not in {"yes", "no"}:
            raise HTTPException(422, f"Bitte für {key} Ja oder Nein auswählen.")
        request.arguments[key] = value
    if name == SEND_TOOL and not request.confirm_send:
        raise HTTPException(400, "Versand erfordert eine ausdrückliche Bestätigung.")
    try:
        return {"ok": True, "result": mcp_server.call_tool(name, request.arguments)}
    except errors.Oops as exc:
        return {"ok": False, "error": str(exc)}
    except Exception:
        log.exception("Unexpected error while running tool %s", name)
        return {"ok": False, "error": "Unerwarteter interner Fehler. Details stehen im Dienstprotokoll."}




@app.get("/api/automation")
def automation_status(_: str = Depends(require_auth)):
    config = load_automation()
    return {
        "enabled": bool(config.get("enabled")),
        "weekly_limit": int(config.get("weekly_limit", 20)),
        "weekday": "Sonntag", "time": "03:15",
        "gmail_address": config.get("gmail_address", ""),
        "password_configured": bool(config.get("app_password")),
        "last_run": config.get("last_run", ""),
        "last_result": config.get("last_result", {}),
    }


class AutomationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = True
    weekly_limit: int = Field(default=20, ge=1, le=20)
    gmail_address: str = Field(min_length=6, max_length=254)
    app_password: str | None = Field(default=None, max_length=100)


@app.post("/api/automation")
def save_automation_settings(request: AutomationRequest, _: str = Depends(require_auth)):
    address = request.gmail_address.strip().lower()
    if not GMAIL_DOMAIN.search(address):
        raise HTTPException(422, "Bitte eine Gmail-Adresse (@gmail.com oder @googlemail.com) eintragen.")
    from fuck_data_brokers import storage
    profile = storage.load().get("profile") or {}
    if profile.get("email", "").strip().lower() != address:
        raise HTTPException(422, "Die Absenderadresse im Privacy-Desk-Profil muss mit dieser Gmail-Adresse übereinstimmen. Bitte zuerst das Profil aktualisieren.")
    current = load_automation()
    password = (request.app_password or "").replace(" ", "").strip() or current.get("app_password", "")
    if request.enabled and not password:
        raise HTTPException(422, "Bitte zuerst ein Gmail-App-Passwort hinterlegen.")
    if request.enabled:
        try:
            verify_gmail(address, password)
        except Exception:
            raise HTTPException(400, "Gmail-Anmeldung fehlgeschlagen. Prüfe App-Passwort, 2-Faktor-Anmeldung und IMAP-Einstellung.") from None
    current.update({"enabled": request.enabled, "weekly_limit": request.weekly_limit,
                    "gmail_address": address, "app_password": password,
                    "provider": "gmail", "weekday": 6, "hour": 3, "minute": 15})
    save_automation(current)
    return {"ok": True, "enabled": current["enabled"], "password_configured": bool(password)}


@app.post("/api/automation/test")
def test_gmail_connection(_: str = Depends(require_auth)):
    config = load_automation()
    if not config.get("gmail_address") or not config.get("app_password"):
        raise HTTPException(400, "Bitte zuerst Gmail-Adresse und App-Passwort speichern.")
    try:
        verify_gmail(config["gmail_address"], config["app_password"])
        return {"ok": True, "message": "Gmail SMTP und IMAP erfolgreich authentifiziert."}
    except Exception:
        log.warning("Gmail connection test failed")
        raise HTTPException(400, "Gmail-Verbindung fehlgeschlagen. Prüfe App-Passwort, 2-Faktor-Anmeldung und IMAP-Einstellung.") from None


@app.post("/api/automation/run")
def run_automation_now(_: str = Depends(require_auth)):
    config = load_automation()
    if not config.get("gmail_address") or not config.get("app_password"):
        raise HTTPException(400, "Bitte zuerst Gmail-Zugangsdaten speichern.")
    os.environ.update({
        "FDB_SMTP_PASS": config["app_password"],
        "FDB_SMTP_USER": config["gmail_address"],
        "FDB_SMTP_HOST": "smtp.gmail.com",
        "FDB_SMTP_PORT": "587",
        "FDB_IMAP_HOST": "imap.gmail.com",
    })
    limit = max(1, min(int(config.get("weekly_limit", 20)), 20))
    try:
        routine = mcp_server.call_tool("fdb_routine", {"limit": str(limit), "read_inbox": "yes"})
        sending = mcp_server.call_tool("fdb_send", {"limit": str(limit)})
        result = {"ok": True, "routine": routine, "sending": sending}
        config["last_run"] = datetime.now(timezone.utc).isoformat()
        config["last_result"] = {"ok": True, "last_run": config["last_run"],
                                 "letters_written": routine.get("letters_written", 0),
                                 "sent": len(sending.get("sent", []))}
        save_automation(config)
        return result
    except Exception as exc:
        log.exception("Manual automation run failed")
        raise HTTPException(500, "Automatiklauf fehlgeschlagen: " + str(exc)[:300]) from None


@app.get("/api/requests")
def requests_view(query: str = Query(default="", max_length=120), page: int = Query(default=1, ge=1),
                  _: str = Depends(require_auth)):
    from fuck_data_brokers import storage, tracker
    with storage.one_at_a_time():
        state = storage.load()
        return tracker.listing(state, text=query, page=page, hide=False, size=50)


@app.get("/outbox/{page}", include_in_schema=False)
def outbox_page(page: str, _: str = Depends(require_auth)):
    if page not in {"send.html", "forms.html"}:
        raise HTTPException(404, "Seite nicht gefunden")
    from fuck_data_brokers import storage
    file = storage.outbox(page)
    if not file.is_file():
        raise HTTPException(404, "Noch keine Seite vorhanden. Bitte zuerst die passenden Entwürfe erstellen.")
    return FileResponse(file, media_type="text/html", headers={
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    })


@app.get("/api/profile")
def profile(_: str = Depends(require_auth)):
    from fuck_data_brokers import storage
    state = storage.load()
    return state.get("profile") or {}
