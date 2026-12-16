#!/bin/bash
set -eu
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
cd /opt/privacy-desk
if [[ ${1:-} == --check ]]; then
  exec systemd-run --quiet --wait --collect --pipe -p User=privacydesk \
    -p WorkingDirectory=/opt/privacy-desk -p EnvironmentFile=/etc/privacy-desk.env \
    -p NoNewPrivileges=yes -p UMask=0077 \
    /opt/privacy-desk/.venv/bin/python -Bu -m webui.ai_console "$@"
fi
exec runuser -u privacydesk -- env FDB_HOME=/var/lib/fuck_data_brokers \
  /opt/privacy-desk/.venv/bin/python -Bu -m webui.ai_console "$@"
