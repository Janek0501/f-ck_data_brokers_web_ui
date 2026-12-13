"""Private mail and weekly automation settings for the local Privacy Desk."""
from __future__ import annotations

import imaplib
import json
import os
import smtplib
import ssl
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter(prefix="/api")


def home() -> Path:
    path = Path(os.environ.get("FDB_HOME") or Path.home() / ".fuck_data_brokers")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        path.chmod(0o700)
    except OSError:
        pass
    return path


def read_json(name: str, default: dict[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads((home() / name).read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else default.copy()
    except (OSError, ValueError):
        return default.copy()


def write_json(name: str, value: dict[str, Any]) -> None:
    target = home() / name
    temp = target.with_suffix(target.suffix + ".tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, target)
    target.chmod(0o600)


class MailConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: str = "gmail"
    address: str = Field(min_length=3, max_length=254)
    smtp_user: str = Field(min_length=3, max_length=254)
    app_password: str = Field(min_length=8, max_length=256)
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = Field(default=587, ge=1, le=65535)
    imap_host: str = "imap.gmail.com"


class AutomationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    weekday: int = Field(default=0, ge=0, le=6)
    time: str = "08:00"
    timezone: str = "Europe/Berlin"
    limit: int = Field(default=20, ge=1, le=50)
    read_inbox: bool = True


@router.get("/mail")
def get_mail():
    data = read_json("mail-config.json", {})
    from fuck_data_brokers import storage
    profile_email = str((storage.load().get("profile") or {}).get("email") or "").strip().lower()
    sender_matches = bool(profile_email and profile_email == str(data.get("address") or "").strip().lower())
    return {"configured": bool(data.get("app_password")), "sender_matches": sender_matches, "provider": data.get("provider", "gmail"),
            "address": data.get("address", ""), "smtp_host": data.get("smtp_host", "smtp.gmail.com"),
            "imap_host": data.get("imap_host", "imap.gmail.com"), "smtp_port": data.get("smtp_port", 587),
            "password_saved": bool(data.get("app_password")),
            "tuta_supported": False, "note": "Tuta bietet keinen normalen IMAP-/SMTP-Zugang."}


@router.post("/mail")
def save_mail(config: MailConfig):
    if config.provider != "gmail":
        raise HTTPException(422, "Direkter IMAP-/SMTP-Zugriff wird hier nur für Gmail unterstützt. Tuta bleibt manuell.")
    if config.smtp_host != "smtp.gmail.com" or config.imap_host != "imap.gmail.com":
        raise HTTPException(422, "Für diese erste Version sind ausschließlich die offiziellen Gmail-Server zugelassen.")
    if config.address.lower() != config.smtp_user.lower():
        raise HTTPException(422, "Gmail-Absender und SMTP-Anmeldename müssen übereinstimmen.")
    from fuck_data_brokers import storage
    profile = (storage.load().get("profile") or {})
    profile_address = str(profile.get("email") or "").strip().lower()
    if profile_address and profile_address != config.address.lower():
        raise HTTPException(409, "Die Gmail-Adresse muss der im Privacy-Desk-Profil hinterlegten Absenderadresse entsprechen. Bitte ändere zuerst das Profil über „Profil einrichten“ oder verwende die dort eingetragene Gmail-Adresse. So wird kein falscher Absender vorgetäuscht.")
    write_json("mail-config.json", config.model_dump())
    return {"ok": True, "configured": True, "address": config.address, "password_saved": True}


@router.post("/mail/test")
def test_mail():
    data = read_json("mail-config.json", {})
    if not data.get("app_password"):
        raise HTTPException(409, "Noch keine Gmail-Verbindung eingerichtet.")
    result = {"smtp": False, "imap": False}
    password = data["app_password"].replace(" ", "")
    try:
        with smtplib.SMTP_SSL(data["smtp_host"], 465, timeout=15, context=ssl.create_default_context()) if data["smtp_port"] == 465 else smtplib.SMTP(data["smtp_host"], data["smtp_port"], timeout=15) as server:
            if data["smtp_port"] != 465:
                server.starttls(context=ssl.create_default_context())
            server.login(data["smtp_user"], password)
        result["smtp"] = True
    except Exception as exc:
        result["smtp_error"] = str(exc)[:240]
    try:
        with imaplib.IMAP4_SSL(data["imap_host"], 993, ssl_context=ssl.create_default_context(), timeout=15) as mailbox:
            mailbox.login(data["smtp_user"], password)
            mailbox.logout()
        result["imap"] = True
    except Exception as exc:
        result["imap_error"] = str(exc)[:240]
    return {"ok": result["smtp"] and result["imap"], **result}


@router.get("/automation")
def get_automation():
    cfg = read_json("automation-config.json", AutomationConfig().model_dump())
    mail = read_json("mail-config.json", {})
    from fuck_data_brokers import storage
    profile_email = str((storage.load().get("profile") or {}).get("email") or "").strip().lower()
    sender_matches = bool(profile_email and profile_email == str(mail.get("address") or "").strip().lower())
    return {**cfg, "last_run": read_json("automation-state.json", {}).get("last_run"),
            "timer": "hourly-check", "send_automatically": False,
            "mail_configured": bool(mail.get("app_password")) and sender_matches}


@router.put("/automation")
def save_automation(config: AutomationConfig):
    try:
        try:
            from zoneinfo import ZoneInfo
        except ImportError:  # Python 3.8
            from backports.zoneinfo import ZoneInfo
        ZoneInfo(config.timezone)
    except Exception:
        raise HTTPException(422, "Ungültige Zeitzone.") from None
    try:
        datetime.strptime(config.time, "%H:%M")
    except ValueError:
        raise HTTPException(422, "Uhrzeit bitte als HH:MM angeben.") from None
    write_json("automation-config.json", config.model_dump())
    return {"ok": True, **config.model_dump(), "send_automatically": False}


@router.post("/automation/run")
def run_now():
    from fuck_data_brokers import mcp_server
    mail = read_json("mail-config.json", {})
    from fuck_data_brokers import storage
    profile = storage.load().get("profile") or {}
    mail_ready = bool(mail.get("app_password")) and str(profile.get("email") or "").strip().lower() == str(mail.get("address") or "").strip().lower()
    if mail_ready:
        os.environ.update({"FDB_SMTP_USER": mail["smtp_user"], "FDB_SMTP_PASS": mail["app_password"],
                           "FDB_SMTP_HOST": mail["smtp_host"], "FDB_SMTP_PORT": str(mail["smtp_port"]),
                           "FDB_IMAP_HOST": mail["imap_host"]})
    else:
        for key in ("FDB_SMTP_USER", "FDB_SMTP_PASS", "FDB_SMTP_HOST", "FDB_SMTP_PORT", "FDB_IMAP_HOST"):
            os.environ.pop(key, None)
    cfg = read_json("automation-config.json", AutomationConfig().model_dump())
    result = mcp_server.call_tool("fdb_routine", {"limit": min(50, max(1, int(cfg.get("limit", 20)))),
                                                  "read_inbox": "yes" if cfg.get("read_inbox") and mail_ready else ""})
    stamp = datetime.now(timezone.utc).astimezone().isoformat()
    state = read_json("automation-state.json", {})
    state.update(last_run=stamp, result=result)
    write_json("automation-state.json", state)
    with (home() / "automation.log").open("a", encoding="utf-8") as log:
        log.write(stamp + " " + json.dumps(result, ensure_ascii=False) + "\n")
    return {"ok": True, "result": result}


@router.get("/automation/log")
def automation_log():
    path = home() / "automation.log"
    if not path.exists():
        return {"lines": []}
    return {"lines": path.read_text(encoding="utf-8", errors="replace").splitlines()[-100:]}
