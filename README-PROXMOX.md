# Privacy Desk direkt im Debian-CT

Die folgenden Befehle laufen als root **im vorhandenen Container**. Unterstützt wird ein Debian-CT mit systemd, Python ab 3.11 und Internetzugang, beispielsweise Debian 12 oder 13. Für den Start nach einem Neustart des Hosts bei diesem CT in Proxmox „Beim Booten starten“ einschalten. Das separate Hilfsskript für die CT-Erstellung wird hier nicht gebraucht.

## Installation und Umstieg

Vor einem Umstieg einen aktuellen CT-Snapshot oder eine Sicherung anlegen. Den bisherigen Dienst möglichst in der Oberfläche pausieren. Anwendungen auf dem gleichen Port vorher prüfen. Der Installer verwendet standardmäßig Port 8787 und übernimmt einen vorhandenen Port. Die neue Oberfläche verwendet **HTTPS**, auch bei einem Update von HTTP. Einen vorhandenen Reverse Proxy entsprechend anpassen.

```bash
apt-get update
apt-get install -y git ca-certificates
export FDB_BRANCH=feature/privacy-desk-mail-automation
work="$(mktemp -d)"
git clone --depth 1 --branch "$FDB_BRANCH" https://github.com/Janek0501/f-ck_data_brokers_web_ui.git "$work/desk" &&
  FDB_COMMIT="$(git -C "$work/desk" rev-parse HEAD)" bash "$work/desk/deploy/proxmox/install-in-ct.sh"
```

Der Befehl verwendet den Entwicklungszweig von PR #1. Nach Übernahme der Änderungen kann `FDB_BRANCH=main` verwendet werden. Für eine bestimmte geprüfte Version vor Ausführung die Commit-ID des lokalen Klons kontrollieren. Der Installer bricht ab, wenn der Zweig beim zweiten Abruf einen anderen Stand hat.

1. Adresse, Login und Kennwort bei der Neuinstallation sicher aufbewahren. Vorhandene Webzugänge bleiben erhalten. Die Konfigurationsdatei enthält auch den Schlüssel für Gmail und gehört in keinen Chat.
2. Das Zertifikat über einen vertrauenswürdigen Weg prüfen. Im CT zeigt `openssl x509 -in /etc/privacy-desk-tls/crt -noout -fingerprint -sha256` den Fingerabdruck. Das selbstsignierte Zertifikat für das eigene Gerät als vertrauenswürdig einrichten oder einen TLS-Proxy mit überprüftem Backend einsetzen. Zugriff in der Firewall auf das eigene Netz oder VPN begrenzen.
3. Die ausgegebene HTTPS-Adresse öffnen und mit HTTP Basic anmelden. Die Sitzung bleibt im Browser zwischengespeichert. Auf gemeinsam genutzten Geräten ein privates Fenster öffnen und anschließend schließen.
4. Den Assistenten vollständig durchlaufen. „Automatik aktivieren“ erst nach Prüfung der Daten wählen. **Ohne Gmail fortfahren** erlaubt den manuellen Betrieb. Vor dem ersten Versand kann man die Liste im Bereich Datenbroker aktualisieren, nach Firmen suchen und einzelne auslassen.
5. Unter **System & Wartung** das Timersignal kontrollieren. Es kann bis zum nächsten Fünfminutentakt dauern.

## Updates

Für einen eigenen öffentlichen GitHub-Fork beim Installieren und Klonen dieselbe Quelle verwenden. Der Installer übernimmt `FDB_REPOSITORY` im Format `Besitzer/Repository` sowie `FDB_BRANCH` und merkt sich beide für Updates und Versionsprüfung. Ohne eigene Quelle bleibt dieses Repository voreingestellt. Beim Wechsel von einer älteren Installation auf einen eigenen Fork einmal dessen neuen Installer direkt aus dem geprüften Klon ausführen.

Die Schaltfläche **Auf Updates prüfen** fragt bei GitHub den aktuellen Commit des installierten Zweigs ab. Dabei erhält GitHub die übliche Verbindungsinformation. Die Anwendung gibt keine Profil- oder Fallinhalte weiter. Die Installation benötigt root im CT. Der Webdienst hat keine Berechtigung, Software zu installieren.

```bash
privacy-desk-update
```

Der letzte Zweig wird beibehalten. Nach dem Merge kann einmalig `FDB_BRANCH=main privacy-desk-update` verwendet werden. Optional mit `FDB_COMMIT` eine erwartete Commit-ID festlegen. Jede Installation landet separat unter `/opt/privacy-desk-releases`. Der Installer prüft Python-Import und Syntax vor dem Wechsel, stoppt die alten Timer, wartet auf laufende Hintergrundaufgaben und sichert Programmverweis, Units, Konfiguration, TLS-Dateien und Daten unter `/var/backups/privacy-desk`. Nach dem Wechsel muss der HTTPS-Endpunkt ohne Anmeldung HTTP 401 liefern. Alte Versionen und Sicherungen bleiben erhalten. Speicherverbrauch regelmäßig prüfen.

Bestehende Daten liegen weiterhin unter `/var/lib/fuck_data_brokers`. Die Migration übernimmt die bisherige `automation.json` oder die beiden Dateien des Feature-Zweigs. Das erste Schema hat Vorrang. Alte Klartextdateien im Datenverzeichnis werden nach erfolgreicher Migration entfernt. Der vorherige Wochen-Timer bleibt aus. Bei einem normalen Update des neuen Schemas bleiben die Einstellungen und eine bereits erteilte Aktivierung erhalten.

## Optionale lokale KI

Eine [Schritt-für-Schritt-Anleitung](docs/lokale-ki.md) beschreibt die Einrichtung direkt im vorhandenen CT. Für die zusätzliche Hostprüfung wird einmalig auf dem Host ein Dienst und ein schreibgeschützter Mount eingerichtet. Ohne diesen Zusatz bleibt Privacy Desk unabhängig von Proxmox nutzbar.

Nur für die **Erstellung eines weiteren CT** kann man die Optionen schon beim Aufruf des Hilfsskripts setzen. Im überprüften Klon auf dem PVE-Host vorab die lokalen Speicher- und Netzwerknamen kontrollieren. Ohne `CTID` wird die nächste verfügbare Nummer abgefragt.

```bash
LOCAL_AI=1 PVE_METRICS=1 FDB_BRANCH=feature/privacy-desk-mail-automation \
  bash deploy/proxmox/create-ct.sh
```

Beide Zusätze sind standardmäßig aus. `LOCAL_AI=1` installiert den CPU-Dienst und schlägt für neue CTs vier Kerne, 4.096 MiB RAM und 16 GiB Festplatte vor. `PVE_METRICS=1` aktiviert die Messquelle für den neuen CT. Mit `STORAGE`, `TEMPLATE_STORAGE`, `BRIDGE`, `CORES`, `MEMORY`, `DISK`, `CTID`, `CT_HOSTNAME`, `FDB_REPOSITORY` und `FDB_BRANCH` lassen sich die Vorgaben anpassen. Modell, Lastprüfung und Automatik anschließend in der Weboberfläche bestätigen.

## Rückkehr und Datenrettung

Bei einem Fehler nach dem Wechsel versucht der Installer, den vorherigen Programmstand und dessen Dienste zurückzuholen. Wenn die Einrichtung vor dem Wechsel abbricht, Dienstzustand und Sicherung prüfen. Nach einem erfolgreichen Update ist die letzte Vorgängerversion so erreichbar, sofern vorhanden.

```bash
privacy-desk-update --rollback
```

Der Rückweg belässt die aktuelle Versandhistorie auf der Platte, setzt eine Pause und lässt den Timer ausgeschaltet. Beim Wechsel auf die alte HTTP-Version den Zugriff vorher auf ein geschütztes Netz beschränken. Die alte Version kennt die neue Gmail-Konfiguration nicht. Erst nach Prüfung wieder einrichten. Für den Wechsel zurück auf den aktuellen Stand den Installer erneut ausführen.

Bei einer Beschädigung beide Dienste und Timer stoppen, den aktuellen Zustand separat sichern und `data.tar.gz` zuerst in einem **separaten** Verzeichnis entpacken. Vor der Übernahme von `state.json` fehlende Sendungen anhand des Gmail-Ordners „Gesendet“ abgleichen. Eine ältere Historie könnte bereits verschickte Nachrichten wieder als offen führen. Zu `desk.json` gehört der passende Schlüssel aus der Sicherung von `/etc/privacy-desk.env`. Den Eigentümer `privacydesk` und Zugriffsrechte 0700 für den Datenordner und 0600 für private Dateien wiederherstellen. Sicherungen können alte Klartextpasswörter enthalten. Verschlüsselt und nur für Administratoren zugänglich aufbewahren. Bei Verdacht auf Verlust in Google das App-Passwort widerrufen.

## Diagnose im CT

```bash
systemctl status privacy-desk.service privacy-desk-automation.timer --no-pager
systemctl list-timers privacy-desk-automation.timer
journalctl -u privacy-desk-automation.service -n 40 --no-pager
```

Bei Einschränkungen des Containers die Unit-Fehler prüfen. Erforderliche Ziele sind die HTTPS-Brokerquellen, Gmail über TLS auf 465 und 993 und gegebenenfalls der lokale Modellserver. [Mail, KI, Fristen und Tests](docs/privacy-desk-mail-automation.md)
