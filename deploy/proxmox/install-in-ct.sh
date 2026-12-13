#!/usr/bin/env bash
set -Eeuo pipefail
REPO="https://github.com/Janek0501/f-ck_data_brokers_web_ui.git"
APP_DIR="/opt/privacy-desk"
DATA_DIR="/var/lib/fuck_data_brokers"
APP_USER="privacydesk"
WEB_PORT="${WEB_PORT:-8787}"
WEB_USER="${WEB_USER:-admin}"
if [[ $EUID -ne 0 ]]; then echo "Bitte als root ausführen." >&2; exit 1; fi
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends git python3 python3-venv python3-pip ca-certificates openssl
if ! id "$APP_USER" >/dev/null 2>&1; then useradd --system --home-dir "$DATA_DIR" --create-home --shell /usr/sbin/nologin "$APP_USER"; fi
install -d -o "$APP_USER" -g "$APP_USER" -m 0700 "$DATA_DIR"
if [[ -d "$APP_DIR/.git" ]]; then git -C "$APP_DIR" fetch --all --prune; git -C "$APP_DIR" reset --hard origin/main; else git clone --depth 1 "$REPO" "$APP_DIR"; fi
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --upgrade pip
"$APP_DIR/.venv/bin/pip" install -e "$APP_DIR" -r "$APP_DIR/webui/requirements.txt"
if [[ ! -s /etc/privacy-desk.env ]]; then
  WEB_PASSWORD="$(openssl rand -base64 30 | tr -d '/+=' | cut -c1-32)"
  cat > /etc/privacy-desk.env <<EOF
FDB_HOME=$DATA_DIR
FDB_WEB_USER=$WEB_USER
FDB_WEB_PASSWORD=$WEB_PASSWORD
WEB_PORT=$WEB_PORT
EOF
  chmod 600 /etc/privacy-desk.env
  echo "Login: $WEB_USER"
  echo "Passwort: $WEB_PASSWORD"
  echo "Bitte jetzt sicher speichern; wird bei Updates nicht erneut ausgegeben."
fi
cat > /etc/systemd/system/privacy-desk.service <<EOF
[Unit]
Description=Privacy Desk Web UI
After=network-online.target
Wants=network-online.target
[Service]
Type=simple
User=$APP_USER
Group=$APP_USER
WorkingDirectory=$APP_DIR
EnvironmentFile=/etc/privacy-desk.env
Environment=PYTHONUNBUFFERED=1
ExecStart=$APP_DIR/.venv/bin/uvicorn webui.app:app --app-dir $APP_DIR --host 0.0.0.0 --port ${WEB_PORT}
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=$DATA_DIR
[Install]
WantedBy=multi-user.target
EOF
cat > /etc/systemd/system/privacy-desk-weekly.service <<EOF
[Unit]
Description=Privacy Desk weekly broker and email automation
After=network-online.target privacy-desk.service
Wants=network-online.target
[Service]
Type=oneshot
User=$APP_USER
Group=$APP_USER
WorkingDirectory=$APP_DIR
EnvironmentFile=/etc/privacy-desk.env
Environment=PYTHONUNBUFFERED=1
ExecStart=$APP_DIR/.venv/bin/python $APP_DIR/webui/automation_runner.py
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=$DATA_DIR
EOF
cat > /etc/systemd/system/privacy-desk-weekly.timer <<'EOF'
[Unit]
Description=Run Privacy Desk automation every Sunday at 03:15

[Timer]
OnCalendar=Sun *-*-* 03:15:00
Persistent=true
RandomizedDelaySec=10m
Unit=privacy-desk-weekly.service

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now privacy-desk
systemctl enable --now privacy-desk-weekly.timer
echo "Privacy Desk installiert. Status: systemctl status privacy-desk"
echo "Port: $WEB_PORT"
echo "Wochenlauf: jeden Sonntag zwischen 03:15 und 03:25 (wenn in der Weboberfläche aktiviert)."
