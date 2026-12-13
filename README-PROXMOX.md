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

Weboberfläche: `http://IP-DES-CT:8787`. Für den ersten Betrieb nur im vertrauenswürdigen Heimnetz oder VPN freigeben. HTTP Basic über unverschlüsseltes HTTP schützt das Passwort nicht auf dem Transportweg. Für externen Zugriff TLS über einen Reverse Proxy verwenden und den Dienst nicht direkt ins Internet exponieren.

## Erster Start

1. Mit den Zugangsdaten aus `/etc/privacy-desk.env` anmelden.
2. Unter „Profil einrichten“ Name, E-Mail und den passenden Rechtsraum auswählen. Die Auswahl ist absichtlich nicht vorbelegt.
3. Unter „Broker & Daten“ die Brokerliste importieren und durchsuchen.
4. Unter „Aktionen“ zuerst Briefe erstellen. Es wird dabei nichts versendet.
5. Die Schaltfläche „Briefentwürfe öffnen“ zeigt die persönliche Sendeseite direkt in der Weboberfläche. Dort jeden Brief prüfen und über das eigene Mailprogramm versenden. Danach in „Aktionen“ `fdb_mark_sent` mit den gesendeten Referenzen ausführen. Alternativ kann die Versandfunktion konfiguriert werden.

Die Formularseite wird nach `fdb_forms` ebenfalls direkt über „Formulare öffnen“ erreichbar. CAPTCHA und Absenden bleiben manuelle Schritte.

## Optional: Versand über das eigene Postfach

Der integrierte SMTP-Versand benötigt ein App-Passwort des Mailproviders. Das normale Kontopasswort nicht verwenden. Im CT:

```bash
nano /etc/privacy-desk.env
```

Dort ergänzen:

```ini
FDB_SMTP_PASS=DEIN_APP_PASSWORT
```

Optional, falls der Server nicht automatisch erkannt wird:

```ini
FDB_SMTP_USER=deine-mailadresse@example.net
FDB_SMTP_HOST=smtp.example.net
FDB_SMTP_PORT=587
# Für implizites TLS auf Port 465:
# FDB_SMTP_PORT=465
```

Danach:

```bash
systemctl restart privacy-desk
```

Die Datei enthält ein Geheimnis und muss root-only bleiben (`chmod 600 /etc/privacy-desk.env`). Der Versand über das Dashboard erfordert weiterhin eine gesonderte Bestätigung. Outlook.com/Hotmail/Live werden vom SMTP-Login des Originalprojekts nicht unterstützt; dafür die manuelle Sendeseite verwenden. Ohne SMTP-Konfiguration bleibt der manuelle Weg vollständig nutzbar.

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

Die Web-API prüft Anmeldung, Pflichtfelder und unbekannte Eingaben; Versand ist zusätzlich durch eine explizite Bestätigung geschützt. Die erzeugten Send- und Formularseiten sind nur nach Anmeldung abrufbar. GitHub Actions prüft Python-Import, Shell-Syntax sowie zentrale API-Sicherheits- und Validierungsfälle. Ein echter Proxmox-CT-Installations- und End-to-End-Mailtest steht weiterhin aus. Vor dem produktiven Einsatz deshalb zunächst einen CT-Backup erstellen und den vollständigen Ablauf mit einem Testprofil bzw. wenigen ausgewählten Brokern durchspielen.


## Gmail-Automatisierung

Die Weboberfläche enthält unter **Automatisierung** die Gmail-Konfiguration. Voraussetzungen:

1. Im Privacy-Desk-Profil muss als Absender die Gmail-Adresse stehen, über die tatsächlich versendet werden soll.
2. Für das Google-Konto muss die Bestätigung in zwei Schritten aktiviert sein.
3. Ein Google-App-Passwort für die Anwendung erstellen. Das normale Google-Kontopasswort nicht verwenden.
4. IMAP muss in Gmail verfügbar/aktiviert sein.
5. Gmail-Adresse und App-Passwort in der Weboberfläche speichern. Beim Aktivieren werden SMTP und IMAP direkt geprüft.

Das App-Passwort wird mit Dateirechten 0600 unter `$FDB_HOME/automation.json` im CT gespeichert und in der Oberfläche nicht wieder ausgegeben. Es wird nicht in die GitHub-Dateien geschrieben.

Der systemd-Timer `privacy-desk-weekly.timer` ist für Sonntag 03:15 Uhr (lokale CT-Zeit) eingerichtet. Der Lauf ist standardmäßig deaktiviert und wird erst nach erfolgreicher Gmail-Prüfung in der Weboberfläche aktiviert. Er liest neue Antworten, aktualisiert die Brokerliste, erstellt bis zu 20 neue Schreiben, erstellt fällige Erinnerungen und versendet wartende E-Mails. Nachfassungen können zusätzlich zu den 20 neuen Erstanschreiben versendet werden.

Tuta bietet keinen normalen IMAP-/SMTP-Zugang. Das Tuta-Postfach wird von dieser direkten Gmail-Anbindung daher nicht gelesen oder als Absender verwendet. Wenn Gmail als automatischer Versandkanal gewählt ist, muss die primäre Absenderadresse im Privacy-Desk-Profil dieselbe Gmail-Adresse sein. Eine Tuta-Adresse kann nicht einfach als Gmail-Absender ausgegeben werden.

Timer prüfen:

```bash
systemctl status privacy-desk-weekly.timer --no-pager
systemctl list-timers privacy-desk-weekly.timer
journalctl -u privacy-desk-weekly.service -n 100 --no-pager
```

Der erste echte Versandlauf sollte nach erfolgreichem Verbindungstest bewusst manuell über **Jetzt einmal ausführen** gestartet und anhand der Protokolle kontrolliert werden. Automatische Wochenläufe erst danach eingeschaltet lassen. Der Lauf ist nicht auf Formulare/CAPTCHAs oder das Hochladen von Ausweisdokumenten ausgelegt; solche Schritte bleiben manuell.
