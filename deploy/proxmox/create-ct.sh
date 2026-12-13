#!/usr/bin/env bash
# Auf dem Proxmox-Host als root ausführen.
set -Eeuo pipefail
CTID="${CTID:-230}"
CT_HOSTNAME="${CT_HOSTNAME:-privacy-desk}"
STORAGE="${STORAGE:-local-lvm}"
TEMPLATE_STORAGE="${TEMPLATE_STORAGE:-local}"
BRIDGE="${BRIDGE:-vmbr0}"
CORES="${CORES:-2}"
MEMORY="${MEMORY:-2048}"
DISK="${DISK:-12}"
REPO_RAW="https://raw.githubusercontent.com/Janek0501/f-ck_data_brokers_web_ui/main/deploy/proxmox/install-in-ct.sh"
if [[ $EUID -ne 0 ]] || ! command -v pct >/dev/null; then echo "Dieses Skript muss als root auf dem Proxmox-Host laufen." >&2; exit 1; fi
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
pct start "$CTID"
NETWORK_OK=0
for i in {1..30}; do
  if pct exec "$CTID" -- getent hosts deb.debian.org >/dev/null 2>&1; then NETWORK_OK=1; break; fi
  sleep 2
done
if [[ "$NETWORK_OK" -ne 1 ]]; then echo "CT hat keine DNS-/Netzwerkverbindung. Abbruch; CT $CTID bleibt zur Diagnose bestehen." >&2; exit 1; fi
pct exec "$CTID" -- bash -lc "apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y curl ca-certificates"
pct exec "$CTID" -- bash -lc "curl -fsSL '$REPO_RAW' -o /root/install-in-ct.sh && bash /root/install-in-ct.sh"
echo
echo "CT $CTID wurde erstellt."
echo "Root-Passwort wurde bereits vor dem Installationsschritt ausgegeben."
echo "Web-Login anzeigen: pct exec $CTID -- cat /etc/privacy-desk.env"
echo "IP anzeigen: pct exec $CTID -- hostname -I"
