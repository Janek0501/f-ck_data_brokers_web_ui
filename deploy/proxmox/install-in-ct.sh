#!/usr/bin/env bash
# Run as root inside a Debian LXC. The web service never runs the updater.
set -Eeuo pipefail
umask 077
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
APP=/opt/privacy-desk
RELEASES=/opt/privacy-desk-releases
DATA=/var/lib/fuck_data_brokers
BACKUPS=/var/backups/privacy-desk
ENV=/etc/privacy-desk.env
META=/etc/privacy-desk-release.env
TLS=/etc/privacy-desk-tls
UNITS=/etc/systemd/system
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEPLOY="$RELEASES/$STAMP"
BACK="$BACKUPS/$STAMP"
SERVICE=privacy-desk
TIMER=privacy-desk-automation.timer
WORKER=privacy-desk-automation.service
BACKGROUND=(privacy-desk-ai.service privacy-desk-monitor.service privacy-desk-backup.service)
BG_TIMERS=(privacy-desk-ai.timer privacy-desk-monitor.timer privacy-desk-backup.timer)

die() { echo "$*" >&2; exit 1; }
[[ $EUID == 0 ]] || die "Im Debian-CT als root ausführen."
[[ ! -d /etc/pve && ! -x /usr/bin/pveversion ]] || die "Abbruch auf dem PVE-Host. Bitte im CT ausführen."
[[ -d /run/systemd/system ]] || die "Laufendes systemd im CT erforderlich."
exec 9>/run/privacy-desk-install.lock
flock -n 9 || die "Ein Update läuft bereits."
install -d -m 700 "$BACKUPS"
install -d -m 755 "$RELEASES"

value_of() {
  if [[ -f "$1" ]]; then sed -n "s/^$2=//p" "$1" | tail -n 1; fi
}
stop_jobs() {
  for timer in "$TIMER" "${BG_TIMERS[@]}" privacy-desk-weekly.timer; do
    if [[ -f "$UNITS/$timer" ]]; then systemctl disable --now "$timer"; fi
  done
  # Let any SMTP handoff finish before taking a consistent snapshot.
  for unit in "$WORKER" "${BACKGROUND[@]}" privacy-desk-weekly.service; do
    for ((i=0;i<600;i++)); do
      state="$(systemctl show -p ActiveState --value "$unit" 2>/dev/null || true)"
      [[ "$state" != activating && "$state" != active && "$state" != deactivating ]] && break
      sleep 2
    done
    [[ $i -lt 600 ]] || die "Aufgabe noch aktiv. Timer gestoppt, später erneut versuchen."
  done
  if [[ -e "$UNITS/$SERVICE.service" ]]; then systemctl stop "$SERVICE"; fi
}
restore_code() {
  local backup="$1" previous
  [[ -s "$backup/previous" ]] || die "Keine Vorgängerversion in dieser Sicherung."
  previous="$(cat "$backup/previous")"
  [[ "$previous" == "$RELEASES/"* && -d "$previous" ]] || die "Vorgängerversion fehlt."
  if { [[ -f "$DATA/.sealed" ]] || [[ "$(head -c 4 "$DATA/desk.json" 2>/dev/null || true)" == PD1. ]]; } && ! grep -q '^class Vault:' "$previous/webui/control.py"; then
    die "Die alte Version unterstützt keine verschlüsselten Daten. Aktuellen Stand und Schlüssel behalten. Wiederherstellung siehe Dokumentation."
  fi
  if [[ -e "$DATA/web-auth.json" || -e "$DATA/.web-auth-configured" ]] && [[ ! -f "$previous/webui/web_auth.py" ]]; then
    die "Die Vorgängerversion kennt das geänderte Webpasswort nicht. Rückkehr gesperrt; Webzugang und Daten behalten."
  fi
  stop_jobs
  ln -s "$previous" "$APP.revert.$$"
  mv -Tf "$APP.revert.$$" "$APP"
  for unit in privacy-desk.service "$WORKER" "$TIMER" "${BACKGROUND[@]}" "${BG_TIMERS[@]}" privacy-desk-weekly.timer privacy-desk-weekly.service; do
    if [[ -f "$backup/$unit" ]]; then
      install -m 644 "$backup/$unit" "$UNITS/$unit"
    else
      rm -f "$UNITS/$unit"
    fi
  done
  if [[ -f "$backup/privacy-desk-release.env" ]]; then
    install -m 600 "$backup/privacy-desk-release.env" "$META"
  else
    rm -f "$META"
  fi
  # Keep the new key and the latest delivery history. Even a legacy timer
  # must not silently restart on old credentials.
  runuser -u privacydesk -- touch "$DATA/paused"
  systemctl daemon-reload
  systemctl enable --now "$SERVICE"
  echo "Vorheriger Programmstand aktiv. Timer aus, Versandhistorie erhalten. Zugang und Dienste prüfen."
}
if [[ "${1:-}" == --rollback ]]; then
  [[ -s "$BACKUPS/last" ]] || die "Keine Sicherung gefunden."
  saved="$(cat "$BACKUPS/last")"
  [[ "$saved" =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || die "Sicherungsverweis ungültig."
  restore_code "$BACKUPS/$saved"
  exit 0
fi
[[ $# == 0 ]] || die "Aufruf ohne Parameter oder mit --rollback."
REPOSITORY="${FDB_REPOSITORY:-$(value_of "$META" FDB_REPOSITORY)}"
REPOSITORY="${REPOSITORY:-Janek0501/f-ck_data_brokers_web_ui}"
[[ "$REPOSITORY" =~ ^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9._-]{0,99}$ ]] || die "GitHub-Quelle als Besitzer/Repository angeben."
REPO="https://github.com/$REPOSITORY.git"
BRANCH="${FDB_BRANCH:-$(value_of "$META" FDB_BRANCH)}"
BRANCH="${BRANCH:-main}"
PORT="${WEB_PORT:-$(value_of "$META" WEB_PORT)}"
PORT="${PORT:-$(value_of "$ENV" WEB_PORT)}"
PORT="${PORT:-8787}"
LOGIN="${WEB_USER:-admin}"
[[ "$PORT" =~ ^[1-9][0-9]{3,4}$ && "$PORT" -le 65535 && "$PORT" -ge 1024 ]] || die "Ungültiger Port."
[[ "$LOGIN" =~ ^[a-zA-Z0-9_.-]+$ && "$BRANCH" =~ ^[a-zA-Z0-9][a-zA-Z0-9._/-]*$ ]] || die "Nutzer oder Zweig ungültig."
[[ ! -e "$DATA" || ! -L "$DATA" ]] || die "Datenpfad darf kein Symlink sein."
if [[ -f "$ENV" ]]; then
  [[ "$(value_of "$ENV" FDB_HOME)" == "$DATA" ]] || die "Abweichendes Datenverzeichnis vor Update prüfen."
fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends git python3 python3-venv ca-certificates openssl tzdata curl util-linux
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || die "Python 3.11 oder neuer erforderlich."
if ! id privacydesk >/dev/null 2>&1; then
  useradd --system --user-group --home-dir "$DATA" --create-home --shell /usr/sbin/nologin privacydesk
fi
install -d -o privacydesk -g privacydesk -m 700 "$DATA"
# Stage in the final location so the venv's absolute paths survive activation.
(
  umask 022
  git clone --single-branch --depth 1 --branch "$BRANCH" "$REPO" "$DEPLOY"
  cd "$DEPLOY"
  if [[ -n "${FDB_COMMIT:-}" && "$(git rev-parse HEAD)" != "$FDB_COMMIT" ]]; then
    die "Der Zweig hat sich geändert. Bitte Commit prüfen."
  fi
  [[ -f webui/control.py && -f deploy/proxmox/privacy-desk.service ]] || die "Dieser Zweig enthält die neue CT-Version noch nicht."
  python3 -m venv .venv
  .venv/bin/python -m pip install --disable-pip-version-check -r webui/requirements.txt
  .venv/bin/python -m compileall -q webui src
  FDB_WEB_PASSWORD="$(openssl rand -hex 24)" .venv/bin/python -c 'from webui.app import app; assert app.title == "Privacy Desk"'
)
REVISION="$(git -C "$DEPLOY" rev-parse HEAD)"
mkdir -m 700 "$BACK"
for file in "$META" "$UNITS"/privacy-desk*.service "$UNITS"/privacy-desk*.timer; do
  if [[ -f "$file" ]]; then cp -a "$file" "$BACK/"; fi
done
if [[ -L "$APP" ]]; then
  readlink -f "$APP" > "$BACK/previous"
elif [[ -d "$APP/.git" ]]; then
  echo "$RELEASES/legacy-$STAMP" > "$BACK/previous"
elif [[ -e "$APP" ]]; then
  die "Unbekannte Installation unter $APP. Abbruch ohne Überschreiben."
fi
IP="$(hostname -I | tr ' ' '\n' | grep -Em1 '^[0-9]+(\.[0-9]+){3}$' || true)"
install -d -o root -g privacydesk -m 750 "$TLS"
if [[ ! -s "$TLS/key" || ! -s "$TLS/crt" ]] || ! openssl x509 -checkend 2592000 -noout -in "$TLS/crt" >/dev/null; then
  openssl req -x509 -newkey rsa:3072 -nodes -days 825 -subj '/CN=privacy-desk' \
    -addext "basicConstraints=critical,CA:FALSE" -addext "subjectAltName=DNS:privacy-desk,DNS:localhost,IP:127.0.0.1${IP:+,IP:$IP}" \
    -out "$TLS/crt" -keyout "$TLS/key" 2>"$BACK/tls.log"
fi
chown root:privacydesk "$TLS/key" "$TLS/crt"
chmod 640 "$TLS/key" "$TLS/crt"
if [[ ! -s "$ENV" ]]; then
  WEB_PASSWORD="$(openssl rand -hex 20)"
  printf 'FDB_HOME=%s\nFDB_WEB_USER=%s\nFDB_WEB_PASSWORD=%s\nWEB_PORT=%s\n' "$DATA" "$LOGIN" "$WEB_PASSWORD" "$PORT" >"$ENV"
  echo "Login $LOGIN"
  echo "Einmaliges Anzeigen des Webpassworts $WEB_PASSWORD"
fi
chmod 600 "$ENV"
if ! grep -q '^FDB_SECRET_KEY=' "$ENV"; then
  printf '\nFDB_SECRET_KEY=%s\n' "$("$DEPLOY/.venv/bin/python" -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')" >> "$ENV"
fi
if ! grep -q '^FDB_STATUS_TOKEN=' "$ENV"; then
  printf '\nFDB_STATUS_TOKEN=%s\n' "$(openssl rand -hex 32)" >> "$ENV"
fi
stop_jobs
archive() {
  FDB_SECRET_KEY="$(value_of "$ENV" FDB_SECRET_KEY)" "$DEPLOY/.venv/bin/python" -I \
    "$DEPLOY/webui/backup.py" "$1" "$BACK/data.tar.gz.pd"
}
tar -C /var/lib -czf - fuck_data_brokers | archive seal
archive verify
if [[ -d "$APP" && ! -L "$APP" ]]; then
  mv "$APP" "$RELEASES/legacy-$STAMP"
fi
recover_install() {
  trap - ERR
  echo "Installation fehlgeschlagen. Daten und Sicherung unter $BACK prüfen." >&2
  if [[ -s "$BACK/previous" ]]; then restore_code "$BACK"; fi
  exit 1
}
trap recover_install ERR
ln -s "$DEPLOY" "$APP.new.$$"
mv -Tf "$APP.new.$$" "$APP"
printf 'FDB_REVISION=%s\nFDB_BRANCH=%s\nFDB_BACKUP=%s\nWEB_PORT=%s\n' "$REVISION" "$BRANCH" "$STAMP" "$PORT" >"$META"
printf 'FDB_REPOSITORY=%s\n' "$REPOSITORY" >>"$META"
(
  cd "$APP"
  export FDB_HOME="$DATA" PYTHONDONTWRITEBYTECODE=1
  FDB_SECRET_KEY="$(value_of "$ENV" FDB_SECRET_KEY)"
  export FDB_SECRET_KEY
  runuser -u privacydesk -p -- "$APP/.venv/bin/python" -m webui.control
)
for unit in privacy-desk.service "$WORKER" "$TIMER" "${BACKGROUND[@]}" "${BG_TIMERS[@]}"; do
  install -m 644 "$APP/deploy/proxmox/$unit" "$UNITS/$unit"
done
systemctl daemon-reload
systemctl enable "$SERVICE"
systemctl restart "$SERVICE"
# A 401 on a pinned loopback connection proves both HTTPS and the auth gate are up.
ready=0
for ((i=0;i<25;i++)); do
  if [[ "$(curl -s --noproxy '*' --cacert "$TLS/crt" --max-time 3 -o /dev/null -w '%{http_code}' "https://127.0.0.1:$PORT/api/health" || true)" == 401 ]]; then
    ready=1
    break
  fi
  sleep 1
done
[[ "$ready" == 1 ]] || recover_install
# Test a real authenticated state read without putting credentials in process arguments.
status_token="$(value_of "$ENV" FDB_STATUS_TOKEN)"
[[ "$status_token" =~ ^[a-f0-9]{64}$ ]] || recover_install
status_code="$(printf 'header = "Authorization: Bearer %s"\n' "$status_token" | curl -s --config - --noproxy '*' --cacert "$TLS/crt" --max-time 10 -o /dev/null -w '%{http_code}' "https://127.0.0.1:$PORT/api/ha/status" || true)"
unset status_token
[[ "$status_code" == 200 ]] || recover_install
install -m 755 "$APP/deploy/proxmox/install-in-ct.sh" /usr/local/sbin/privacy-desk-update
install -m 755 "$APP/deploy/proxmox/ai-console.sh" /usr/local/sbin/privacy-desk-live
systemctl enable --now "$TIMER" "${BG_TIMERS[@]}"
printf '%s\n' "$STAMP" >"$BACKUPS/last"
trap - ERR
echo "Privacy Desk $REVISION unter https://${IP:-localhost}:$PORT"
openssl x509 -in "$TLS/crt" -noout -fingerprint -sha256
echo "Zertifikat über einen vertrauenswürdigen Weg prüfen. Sicherung unter $BACK"
echo "Wichtig: /etc/privacy-desk.env mit dem Schlüssel getrennt und sicher sichern. Nie in einen Chat kopieren."
echo "Der Zeitgeber prüft alle fünf Minuten. Bei der Ersteinrichtung und Migration ist die Automatik pausiert."
