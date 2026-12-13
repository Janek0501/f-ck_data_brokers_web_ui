# Privacy Desk auf Proxmox VE

Dieses Repository erweitert [gary23w/f-ck_data_brokers](https://github.com/gary23w/f-ck_data_brokers) um eine lokale Weboberfläche. Die Original-CLI, Datenmodelle und MCP-Toolimplementierung bleiben die fachliche Quelle. Die Oberfläche ruft die vorhandenen MCP-Tools direkt auf; sie dupliziert keine Lösch-/Brokerlogik.

## Installation

Auf dem PVE-Host als root:

```bash
apt update
apt install -y curl openssl
bash -c "$(curl -fsSL https://raw.githubusercontent.com/Janek0501/f-ck_data_brokers_web_ui/main/deploy/proxmox/create-ct.sh)"
```

Standardwerte: CTID 230, Debian 13, 2 vCPU, 2 GiB RAM, 12 GiB Disk, vmbr0, DHCP. Variablen lassen sich vor dem Aufruf setzen:

```bash
CTID=231 CORES=2 MEMORY=3072 DISK=16 STORAGE=local-lvm BRIDGE=vmbr0 bash -c "$(curl -fsSL https://raw.githubusercontent.com/Janek0501/f-ck_data_brokers_web_ui/main/deploy/proxmox/create-ct.sh)"
```

Danach Zugangsdaten und IP anzeigen:

```bash
pct exec 230 -- cat /etc/privacy-desk.env
pct exec 230 -- hostname -I
pct exec 230 -- systemctl status privacy-desk --no-pager
```

Weboberfläche: `http://IP-DES-CT:8787`. Für den ersten Betrieb nur im vertrauenswürdigen Heimnetz oder VPN freigeben. Für externen Zugriff TLS über einen Reverse Proxy verwenden und den Dienst nicht direkt ins Internet exponieren.

## Updates

Im CT:

```bash
cd /opt/privacy-desk
git pull --ff-only
.venv/bin/pip install -e . -r webui/requirements.txt
systemctl restart privacy-desk
```

## Daten und Sicherheit

- Nutzerdaten und Anfragen liegen in `/var/lib/fuck_data_brokers`, nicht im Git-Checkout.
- Zugangsdaten liegen in `/etc/privacy-desk.env` (root-only).
- `fdb_send` ist in der UI zusätzlich durch eine explizite Bestätigungscheckbox geschützt.
- Das Original erzeugt Briefe als Entwürfe; CAPTCHA- und Identitätsdokument-Anforderungen werden nicht automatisiert umgangen.
- Vor Updates und vor größeren Aktionen CT-Backup erstellen.
- Ein LXC-Backup schützt nicht automatisch vor kompromittiertem Zugriff; sichere den CT nur mit vertrauenswürdigem Zugriff.

## Architektur und Grenzen

FastAPI stellt die vorhandenen MCP-Tools bereit. Die Oberfläche ist bewusst ein schlanker, dynamischer Tool-Client. Die Formulare übernehmen die Felddefinitionen aus dem Original. Damit bleiben auch neue MCP-Funktionen sichtbar, ohne die Geschäftslogik erneut zu implementieren.

Die erste Version ist ein funktionsfähiges Integrationsgerüst. Vor produktivem Versand müssen Installation, Anmeldung, Profileinrichtung, Statusabfrage und die Entwurfserstellung im Ziel-CT getestet werden. E-Mail-Versand bleibt bis dahin manuell bzw. separat bestätigt.
