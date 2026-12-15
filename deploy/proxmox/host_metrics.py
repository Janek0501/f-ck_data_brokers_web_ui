#!/usr/bin/env python3
"""Optional standalone PVE helper. Exposes exactly one read-only metrics directory."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

DIRECTORY = Path("/run/privacy-desk-host")
TARGET = "/mnt/privacy-desk-host"
PROGRAM = Path("/usr/local/sbin/privacy-desk-host")
SERVICE = "privacy-desk-host.service"
UNIT = """[Unit]
Description=Publish RAM and CPU for Privacy Desk
After=systemd-tmpfiles-setup.service

[Service]
Type=simple
ExecStart=/usr/bin/python3 -I /usr/local/sbin/privacy-desk-host --publish
Restart=on-failure
RestartSec=10
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateNetwork=yes
PrivateDevices=yes
PrivateTmp=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_UNIX
ReadWritePaths=/run/privacy-desk-host

[Install]
WantedBy=multi-user.target
"""


def ticks():
    with open("/proc/stat", encoding="ascii") as source:
        # The guest columns are already counted in user/nice. Treat I/O wait as busy.
        fields = source.readline().split()
    if fields[0] != "cpu" or len(fields) < 5:
        raise ValueError("Keine CPU-Messwerte.")
    return tuple(map(int, fields[1:9]))


def sample(before, after):
    elapsed = sum(after) - sum(before)
    idle = after[3] - before[3]
    if elapsed <= 0 or not 0 <= idle <= elapsed:
        raise ValueError("Ungültiges Messintervall.")
    info = Path("/proc/meminfo").read_text(encoding="ascii")
    available = int(re.search(r"^MemAvailable:\s+([0-9]+) kB$", info, re.M)[1])
    return {"version": 1, "at": int(time.time()), "available_mib": available // 1024,
            "cpu_percent": round(100 * (elapsed - idle) / elapsed, 1)}


def replace(path, data, mode=0o644):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fchmod(out.fileno(), mode)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def publish():
    before = ticks()
    time.sleep(1)
    while True:
        after = ticks()
        data = sample(before, after)
        replace(DIRECTORY / "status.json", json.dumps(data).encode("ascii"))
        before = after
        time.sleep(30)


def mount_plan(config):
    """Return a free slot, or None when the desired read-only mapping exists."""
    used = set()
    for key, value in re.findall(r"^(mp\d+):\s*(.*)$", config, re.M):
        used.add(key)
        source, *options = value.split(",")
        source = source.removeprefix("volume=")
        targets = [s[3:].rstrip("/") for s in options if s.startswith("mp=")]
        if source == str(DIRECTORY) or TARGET in targets:
            if source == str(DIRECTORY) and targets == [TARGET] and "ro=1" in options:
                return None
            raise SystemExit(f"Belegung von {key} prüfen. Bestehende Mounts bleiben erhalten.")
    for i in range(10):
        if f"mp{i}" not in used:
            return f"mp{i}"
    raise SystemExit("Keine freie Position unter mp0 bis mp9. Mount manuell prüfen.")


def install(ct, dry_run):
    if not re.fullmatch(r"[1-9]\d{2,8}", ct):
        raise SystemExit("Numerische CT-ID angeben.")
    if os.geteuid() or not Path("/etc/pve/lxc").is_dir():
        raise SystemExit("Auf dem zuständigen PVE-Knoten als root aufrufen.")
    config = subprocess.check_output(["pct", "config", ct], text=True)
    slot = mount_plan(config)
    cmd = ["pct", "set", ct, f"-{slot}", f"{DIRECTORY},mp={TARGET},ro=1"]
    print(" ".join(cmd) if slot else "Der Nur-Lese-Mount ist bereits konfiguriert.")
    if dry_run:
        return
    if DIRECTORY.is_symlink() or DIRECTORY.resolve() != DIRECTORY:
        raise SystemExit("Keinen Symlink als Mountquelle verwenden.")
    DIRECTORY.mkdir(mode=0o755, exist_ok=True)
    if (DIRECTORY.stat().st_uid or DIRECTORY.stat().st_mode & 0o022 or
            any(p.name != "status.json" for p in DIRECTORY.iterdir())):
        raise SystemExit("Das Messverzeichnis muss root gehören und für Messwerte reserviert sein.")
    DIRECTORY.chmod(0o755)
    PROGRAM.parent.mkdir(parents=True, exist_ok=True)
    replace(PROGRAM, Path(__file__).read_bytes(), 0o755)
    # tmpfiles creates the same dedicated directory before guests start after a host reboot.
    replace(Path("/etc/tmpfiles.d/privacy-desk-host.conf"), f"d {DIRECTORY} 0755 root root -\n".encode())
    replace(Path("/etc/systemd/system") / SERVICE, UNIT.encode())
    subprocess.run(["systemctl", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "enable", SERVICE], check=True)
    subprocess.run(["systemctl", "restart", SERVICE], check=True)
    if slot:
        if mount_plan(subprocess.check_output(["pct", "config", ct], text=True)) != slot:
            raise SystemExit("Mountbelegung hat sich geändert. Installation erneut aufrufen.")
        subprocess.run(cmd, check=True)
    print(f"Im CT {TARGET}/status.json prüfen. Bei ausstehendem Mount CT kontrolliert neu starten.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--install", metavar="CTID")
    action.add_argument("--plan", metavar="CTID")
    action.add_argument("--publish", action="store_true", help=argparse.SUPPRESS)
    action.add_argument("--sample", action="store_true")
    args = parser.parse_args()
    if args.sample:
        before = ticks()
        time.sleep(1)
        print(json.dumps(sample(before, ticks())))
    elif args.publish:
        publish()
    else:
        install(args.install or args.plan, bool(args.plan))


if __name__ == "__main__":
    main()
