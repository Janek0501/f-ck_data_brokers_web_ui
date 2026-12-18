"""Write a verified encrypted snapshot, without copying the external key."""
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fuck_data_brokers import storage
from . import backup, control

def run(target):
    target = Path(target)
    target.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = "privacy-desk-" + datetime.now(timezone.utc).strftime("%Y%m%d") + ".pd"
    with control.exclusive():
        home = storage.home()
        storage.load()
        control.load()
        names = [name for name in ("state.json", "state.bak", "desk.json", ".sealed", "paused", "web-auth.json", ".web-auth-configured")
                 if (home / name).is_file() and not (home / name).is_symlink()]
        if not {"state.json", "desk.json"}.issubset(names):
            return False
        with tempfile.NamedTemporaryFile(dir=target, prefix=".snapshot-") as temp:
            with subprocess.Popen(["tar", "-C", str(home), "-czf", "-", *names],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
                backup.seal(proc.stdout, temp)
                proc.stdout.close()
                if proc.wait() != 0:
                    raise control.Problem("Datensicherung fehlgeschlagen.")
            temp.flush()
            os.fsync(temp.fileno())
            temp.seek(0)
            backup.verify(temp)
            # Publish only authenticated archives and never overwrite an existing daily snapshot.
            try:
                os.link(temp.name, target / name)
            except FileExistsError:
                with (target / name).open("rb") as previous:
                    backup.verify(previous)
        for old in sorted((p for p in target.iterdir() if re.fullmatch(r"privacy-desk-\d{8}\.pd", p.name)), reverse=True)[14:]:
            old.unlink()
        control.write_json("backup-status.json", {"ok": True, "at": int(datetime.now(timezone.utc).timestamp())})
    return True


if __name__ == "__main__":
    os.umask(0o077)
    run(os.environ.get("STATE_DIRECTORY", "/var/lib/privacy-desk-backups"))
