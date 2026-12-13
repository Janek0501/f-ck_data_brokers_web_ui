"""Hourly systemd worker; runs the configured weekly routine at most once per scheduled week."""
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python 3.8
    from backports.zoneinfo import ZoneInfo

from fuck_data_brokers import mcp_server

HOME = Path(os.environ.get("FDB_HOME") or Path.home() / ".fuck_data_brokers")
def read(name, default):
    try:
        return json.loads((HOME / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default

def main():
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    cfg = read("automation-config.json", {"enabled": False})
    if not cfg.get("enabled"):
        return 0
    now = datetime.now(ZoneInfo(cfg.get("timezone", "Europe/Berlin")))
    try:
        hour, minute = map(int, cfg.get("time", "08:00").split(":"))
        weekday = int(cfg.get("weekday", 0))
    except (ValueError, TypeError):
        return 2
    monday = now.date() - timedelta(days=now.weekday())
    scheduled_date = monday + timedelta(days=weekday)
    scheduled = now.replace(year=scheduled_date.year, month=scheduled_date.month, day=scheduled_date.day,
                            hour=hour, minute=minute, second=0, microsecond=0)
    if now < scheduled:
        return 0
    state = read("automation-state.json", {})
    last = state.get("last_run")
    if last:
        try:
            previous = datetime.fromisoformat(last).astimezone(now.tzinfo)
            if previous.isocalendar()[:2] == now.isocalendar()[:2]:
                return 0
        except ValueError:
            pass
    mail = read("mail-config.json", {})
    from fuck_data_brokers import storage
    profile = storage.load().get("profile") or {}
    mail_ready = bool(mail.get("app_password")) and str(profile.get("email") or "").strip().lower() == str(mail.get("address") or "").strip().lower()
    if mail_ready:
        os.environ.update({"FDB_SMTP_USER": mail["smtp_user"], "FDB_SMTP_PASS": mail["app_password"],
                           "FDB_SMTP_HOST": mail["smtp_host"], "FDB_SMTP_PORT": str(mail["smtp_port"]),
                           "FDB_IMAP_HOST": mail["imap_host"]})
    result = mcp_server.call_tool("fdb_routine", {"limit": min(50, max(1, int(cfg.get("limit", 20)))),
                                                  "read_inbox": "yes" if cfg.get("read_inbox") and mail_ready else ""})
    state.update(last_run=now.isoformat(), result=result)
    temp = HOME / "automation-state.tmp"
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.chmod(0o600)
    temp.replace(HOME / "automation-state.json")
    with (HOME / "automation.log").open("a", encoding="utf-8") as log:
        log.write(now.isoformat() + " " + json.dumps(result, ensure_ascii=False) + "\n")
    return 0

if __name__ == "__main__":
    sys.exit(main())
