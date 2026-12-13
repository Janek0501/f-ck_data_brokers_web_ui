#!/usr/bin/env python3
"""Weekly Privacy Desk automation. Called by the systemd timer."""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from fuck_data_brokers import mcp_server

HOME = Path(os.environ.get("FDB_HOME") or Path.home() / ".fuck_data_brokers")
CONFIG = HOME / "automation.json"
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def main() -> int:
    if not CONFIG.exists():
        logging.info("No automation configuration; nothing to do.")
        return 0
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    if not config.get("enabled"):
        logging.info("Automation is disabled.")
        return 0
    password = config.get("app_password", "")
    address = config.get("gmail_address", "")
    if not password or not address:
        raise RuntimeError("Gmail credentials are missing; refusing to run.")
    os.environ.update({
        "FDB_SMTP_PASS": password,
        "FDB_SMTP_USER": address,
        "FDB_SMTP_HOST": "smtp.gmail.com",
        "FDB_SMTP_PORT": "587",
        "FDB_IMAP_HOST": "imap.gmail.com",
    })
    limit = max(1, min(int(config.get("weekly_limit", 20)), 20))
    result = {"started": datetime.now(timezone.utc).isoformat(), "weekly_limit": limit}
    try:
        # First read and classify replies, refresh the list, prepare letters and reminders.
        result["routine"] = mcp_server.call_tool("fdb_routine", {"limit": str(limit), "read_inbox": "yes"})
        # Then send queued follow-ups and no more than the configured number of first letters.
        result["sending"] = mcp_server.call_tool("fdb_send", {"limit": str(limit)})
        result["ok"] = True
        logging.info("Weekly run completed: %s", json.dumps({
            "new_brokers": result["routine"].get("new_brokers"),
            "letters_written": result["routine"].get("letters_written"),
            "new_replies": result["routine"].get("notes"),
            "sent": len(result["sending"].get("sent", [])),
        }, ensure_ascii=False))
    except Exception as exc:
        result["ok"] = False
        result["error"] = f"{type(exc).__name__}: {str(exc)[:500]}"
        logging.exception("Weekly automation failed")
    finally:
        result["finished"] = datetime.now(timezone.utc).isoformat()
        config["last_run"] = result["finished"]
        config["last_result"] = {
            "ok": result["ok"],
            "started": result["started"],
            "finished": result["finished"],
            "letters_written": result.get("routine", {}).get("letters_written", 0),
            "sent": len(result.get("sending", {}).get("sent", [])),
            "error": result.get("error", ""),
        }
        temp = CONFIG.with_suffix(".tmp")
        temp.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
        os.chmod(temp, 0o600)
        os.replace(temp, CONFIG)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
