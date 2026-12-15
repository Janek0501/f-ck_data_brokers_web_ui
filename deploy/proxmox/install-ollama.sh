#!/usr/bin/env bash
# Optional Debian CT component. No caller-supplied command or URL, no host access.
set -Eeuo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
umask 022
service=privacy-desk-ollama.service
unit=/etc/systemd/system/$service
target=/opt/privacy-desk-ollama
data=/var/lib/privacy-desk-ollama
source_dir="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
die() { echo "$*" >&2; exit 1; }
[[ $EUID == 0 && -f /etc/debian_version && -d /run/systemd/system ]] || die "Im Debian-CT als root ausführen."
[[ ! -d /etc/pve && ! -x /usr/bin/pveversion ]] || die "Auf dem PVE-Host wird kein Ollama installiert."
[[ -f "$source_dir/$service" && -d /opt/privacy-desk ]] || die "Zuerst Privacy Desk installieren."
[[ $# == 0 || ( $# == 1 && $1 == --update ) ]] || die "Ohne Argumente installieren oder mit --update aktualisieren."
exec 9>/run/privacy-desk-ollama.lock
flock -n 9 || die "Installation läuft bereits."
case "$(dpkg --print-architecture)" in
  amd64) arch=amd64 ;;
  arm64) arch=arm64 ;;
  *) die "Automatische Installation nur für amd64 oder arm64. Externen Modellserver verwenden." ;;
esac
if command -v ollama >/dev/null || systemctl cat ollama.service >/dev/null 2>&1; then
  die "Vorhandenes Ollama unverändert. Dessen Einstellungen prüfen und die Modellliste im Assistenten laden."
fi
[[ ! -L "$data" && ! -L "$target" && ! -L "$unit" ]] || die "Unerwarteter Symlink im Installationspfad."
if [[ -f "$unit" && -f "$target/.managed" ]]; then
  if [[ $# == 0 ]]; then
    systemctl enable --now "$service"
    echo "Lokaler Dienst bereits installiert. Modelle in Privacy Desk auswählen."
    exit 0
  fi
elif [[ -e "$target" || -e "$unit" || $# != 0 ]]; then
  die "Vorhandene Pfade oder unvollständige Installation prüfen."
else
  python3 -c 'import socket; socket.socket().bind(("127.0.0.1",11434))' || die "Port 11434 bereits belegt."
fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends curl ca-certificates zstd
work="$(mktemp -d /opt/.desk-ollama.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
curl --fail --show-error --location --proto '=https' --proto-redir '=https' --retry 2 \
  "https://ollama.com/download/ollama-linux-$arch.tar.zst" -o "$work/archive.tar.zst"
if [[ -n "${OLLAMA_SHA256:-}" ]]; then
  [[ "$OLLAMA_SHA256" =~ ^[a-fA-F0-9]{64}$ ]] || die "Ungültige SHA-256-Prüfsumme."
  printf '%s  %s\n' "$OLLAMA_SHA256" "$work/archive.tar.zst" | sha256sum --check
fi
mkdir "$work/stage"
tar --zstd --no-same-owner --no-same-permissions -xf "$work/archive.tar.zst" -C "$work/stage"
[[ -x "$work/stage/bin/ollama" ]] || die "Das Ollama-Paket ist unvollständig."
touch "$work/stage/.managed"
if ! id deskollama >/dev/null 2>&1; then
  useradd --system --user-group --home-dir "$data" --shell /usr/sbin/nologin deskollama
fi
[[ "$(id -u deskollama)" != 0 && "$(getent passwd deskollama | cut -d: -f6)" == "$data" ]] || die "Dienstkonto prüfen."
install -d -m 700 -o deskollama -g deskollama "$data"
if [[ -f "$target/.managed" ]]; then
  cp "$unit" "$work/old.service"
  systemctl stop "$service"
  mv "$target" "$work/old"
fi
restore() {
  trap - ERR
  if [[ -d "$work/old" ]]; then
    systemctl stop "$service" || true
    if [[ -d "$target" ]]; then mv "$target" "$work/failed"; fi
    mv "$work/old" "$target"
    install -m 644 "$work/old.service" "$unit"
    systemctl daemon-reload
    systemctl start "$service"
  fi
  die "Ollama startet nicht. journalctl -u $service prüfen."
}
trap restore ERR
mv "$work/stage" "$target"
install -m 644 "$source_dir/$service" "$unit"
systemctl daemon-reload
systemctl enable --now "$service"
for ((i=0;i<30;i++)); do
  if curl --silent --fail --noproxy '*' --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null; then
    echo "Ollama bereit. In Privacy Desk unter Einstellungen → Lokale KI ein Modell laden."
    exit 0
  fi
  sleep 1
done
restore
