#!/usr/bin/env bash
# Auf dem Proxmox-Host als root ausführen.
set -Eeuo pipefail
if [[ $EUID -ne 0 ]] || ! command -v pct >/dev/null; then echo "Dieses Skript muss als root auf dem Proxmox-Host laufen." >&2; exit 1; fi
CTID="${CTID:-$(pvesh get /cluster/nextid)}"
CT_HOSTNAME="${CT_HOSTNAME:-privacy-desk}"
STORAGE="${STORAGE:-local-lvm}"
TEMPLATE_STORAGE="${TEMPLATE_STORAGE:-local}"
BRIDGE="${BRIDGE:-vmbr0}"
LOCAL_AI="${LOCAL_AI:-0}"
PVE_METRICS="${PVE_METRICS:-0}"
FDB_REPOSITORY="${FDB_REPOSITORY:-Janek0501/f-ck_data_brokers_web_ui}"
FDB_BRANCH="${FDB_BRANCH:-main}"
[[ "$LOCAL_AI" =~ ^[01]$ && "$PVE_METRICS" =~ ^[01]$ && "$CTID" =~ ^[1-9][0-9]{2,8}$ ]] || exit 1
[[ "$FDB_REPOSITORY" =~ ^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9._-]{0,99}$ &&
   "$FDB_BRANCH" =~ ^[a-zA-Z0-9][a-zA-Z0-9._/-]*$ ]] || exit 1
if [[ "$PVE_METRICS" == 1 ]]; then
  helper="$(dirname "$(readlink -f "$0")")/host_metrics.py"
  [[ -f "$helper" ]] || { echo "Für Hostmesswerte aus dem geprüften Repository starten." >&2; exit 1; }
fi
if [[ "$LOCAL_AI" == 1 ]]; then
  CORES="${CORES:-4}"
  MEMORY="${MEMORY:-4096}"
  DISK="${DISK:-16}"
fi
CORES="${CORES:-2}"
MEMORY="${MEMORY:-2048}"
DISK="${DISK:-12}"
REPO_RAW="https://raw.githubusercontent.com/$FDB_REPOSITORY/$FDB_BRANCH/deploy/proxmox/install-in-ct.sh"
if pct status "$CTID" >/dev/null 2>&1; then echo "CT $CTID existiert bereits. Abbruch ohne Änderungen." >&2; exit 1; fi
pveam update
TEMPLATE="$(pveam available --section system | awk '/debian-13-standard/ {print $2; exit}')"
if [[ -z "$TEMPLATE" ]]; then echo "Debian-13-Template nicht gefunden. Bitte pveam available prüfen." >&2; exit 1; fi
if ! pveam list "$TEMPLATE_STORAGE" | grep -Fq "$TEMPLATE"; then
  pveam download "$TEMPLATE_STORAGE" "$TEMPLATE"
fi
ROOTPW="$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-24)"
pct create "$CTID" "$TEMPLATE_STORAGE:vztmpl/$TEMPLATE" --hostname "$CT_HOSTNAME" --unprivileged 1 --cores "$CORES" --memory "$MEMORY" --swap 512 --rootfs "$STORAGE:$DISK" --net0 "name=eth0,bridge=$BRIDGE,ip=dhcp,ip6=auto" --onboot 1 --features nesting=0 --password "$ROOTPW"
echo "CT $CTID Root-Passwort (jetzt sicher speichern): $ROOTPW"
if [[ "$PVE_METRICS" == 1 ]]; then python3 "$helper" --install "$CTID"; fi
pct start "$CTID"
NETWORK_OK=0
for i in {1..30}; do
  if pct exec "$CTID" -- getent hosts deb.debian.org >/dev/null 2>&1; then NETWORK_OK=1; break; fi
  sleep 2
done
if [[ "$NETWORK_OK" -ne 1 ]]; then echo "CT hat keine DNS-/Netzwerkverbindung. Abbruch; CT $CTID bleibt zur Diagnose bestehen." >&2; exit 1; fi
pct exec "$CTID" -- bash -lc "apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y curl ca-certificates"
pct exec "$CTID" -- curl -fsSL --proto '=https' --proto-redir '=https' "$REPO_RAW" -o /root/install-in-ct.sh
pct exec "$CTID" -- env FDB_REPOSITORY="$FDB_REPOSITORY" FDB_BRANCH="$FDB_BRANCH" bash /root/install-in-ct.sh
if [[ "$LOCAL_AI" == 1 ]]; then pct exec "$CTID" -- bash /opt/privacy-desk/deploy/proxmox/install-ollama.sh; fi
echo
echo "CT $CTID wurde erstellt."
echo "Root-Passwort wurde bereits vor dem Installationsschritt ausgegeben."
echo "Webzugang sicher aufbewahren. Die Datei /etc/privacy-desk.env enthält auch private Schlüssel."
echo "IP anzeigen: pct exec $CTID -- hostname -I"
