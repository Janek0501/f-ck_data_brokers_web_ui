# Privacy Desk direkt im Debian-CT

Die folgenden Befehle laufen als root **im vorhandenen Container**. Unterstützt wird ein Debian-CT mit systemd, Python ab 3.11 und Internetzugang, beispielsweise Debian 12 oder 13. Für den Start nach einem Neustart des Hosts bei diesem CT in Proxmox „Beim Booten starten“ einschalten. Das separate Hilfsskript für die CT-Erstellung wird hier nicht gebraucht.

## Installation und Umstieg

**Für den ersten Wechsel auf verschlüsselte Speicherung den folgenden neuen Installer direkt aus dem geprüften Klon verwenden.** Die ältere lokale Kopie von `privacy-desk-update` könnte sonst einmalig ein weiteres Klartextarchiv mit vertraulichen Dateien erstellen. Die Automatik vor dem Wechsel pausieren. Den bisherigen Schlüssel und eine aktuelle CT-Sicherung geschützt verwahren. Ein vollständiger CT-Snapshot kann Daten und Schlüssel zusammen enthalten. Alte Archive, Kopien und Snapshots bleiben unverändert und können Klartext, Passwörter oder private Schlüssel enthalten. Prüfe ihren Aufbewahrungsort und Zugriff separat. Anwendungen auf dem gleichen Port vorher prüfen. Der Installer verwendet standardmäßig Port 8787 und übernimmt einen vorhandenen Port. Die neue Oberfläche verwendet **HTTPS**, auch bei einem Update von HTTP. Einen vorhandenen Reverse Proxy entsprechend anpassen.

```bash
apt-get update
apt-get install -y git ca-certificates
export FDB_BRANCH=feature/privacy-desk-mail-automation
work="$(mktemp -d)"
git clone --depth 1 --branch "$FDB_BRANCH" https://github.com/Janek0501/f-ck_data_brokers_web_ui.git "$work/desk" &&
  FDB_COMMIT="$(git -C "$work/desk" rev-parse HEAD)" bash "$work/desk/deploy/proxmox/install-in-ct.sh"
```

Der Befehl verwendet den Entwicklungszweig von PR #1. Nach Übernahme der Änderungen kann `FDB_BRANCH=main` verwendet werden. Für eine bestimmte geprüfte Version vor Ausführung die Commit-ID des lokalen Klons kontrollieren. Der Installer bricht ab, wenn der Zweig beim zweiten Abruf einen anderen Stand hat.

1. Adresse, Login und Kennwort bei der Neuinstallation sicher aufbewahren. Vorhandene Webzugänge bleiben erhalten. Die Konfigurationsdatei enthält auch den Schlüssel für Daten, Gmail und neue Installationsarchive und gehört in keinen Chat.
2. Das Zertifikat über einen vertrauenswürdigen Weg prüfen. Im CT zeigt `openssl x509 -in /etc/privacy-desk-tls/crt -noout -fingerprint -sha256` den Fingerabdruck. Das selbstsignierte Zertifikat für das eigene Gerät als vertrauenswürdig einrichten oder einen TLS-Proxy mit überprüftem Backend einsetzen. Zugriff in der Firewall auf das eigene Netz oder VPN begrenzen.
3. Die ausgegebene HTTPS-Adresse öffnen und auf der eigenen Privacy-Desk-Loginseite anmelden. Der bisherige Benutzername und das alte Passwort gelten bis zur ersten Änderung. Die Sitzung verwendet ein sicheres HTTPS-Cookie, endet nach 12 Stunden oder beim Neustart des Webdienstes und kann über „Abmelden“ beendet werden.
4. Den Assistenten vollständig durchlaufen. „Automatik aktivieren“ erst nach Prüfung der Daten wählen. **Ohne Gmail fortfahren** erlaubt den manuellen Betrieb. Vor dem ersten Versand kann man die Liste im Bereich Datenbroker aktualisieren, nach Firmen suchen und geeignete Adressen einzeln freigeben. [Datenschutz, Online-Check und Fortschritt](docs/privacy-check.md)
5. Unter **System & Wartung** das Timersignal kontrollieren. Es kann bis zum nächsten Fünfminutentakt dauern.

## Anmeldung und Passwort ändern

Unter **Einstellungen → Sicherheit & Zugang → Passwort ändern** das bisherige
Passwort sowie zweimal das neue (16–128 Zeichen) eingeben. Danach bleibt die
aktuelle Sitzung angemeldet; alle anderen Sitzungen und das alte Passwort
werden ungültig. Das neue Passwort wird nur als gesalzener PBKDF2-Verifier im
privaten Datenverzeichnis gespeichert, nicht in der Umgebungsdatei.
Die ursprüngliche Umgebungsdatei bleibt für die Einrichtung sowie zum Schutz
der übrigen Schlüssel unverändert. **Nach der Änderung gilt das Passwort aus
der Umgebungsdatei nicht mehr.** Eine Rückkehr zu Versionen, die den neuen
Verifier nicht kennen, ist nach einer Passwortänderung gesperrt.
Explizite Basic-Header für API-Clients bleiben kompatibel, jedoch ohne
Browser-Challenge. Home Assistant nutzt unverändert seinen separaten Status-Token.

Wenn das neue Passwort vergessen wurde, als root direkt im CT zurücksetzen
(keine Zugangsdaten ausgeben oder in Befehlsargumenten mitgeben):

```bash
systemd-run --quiet --wait --collect --pty -p User=privacydesk -p WorkingDirectory=/opt/privacy-desk -p EnvironmentFile=/etc/privacy-desk.env /opt/privacy-desk/.venv/bin/python -m webui.web_auth reset
```

Der Befehl fragt das neue Passwort zweimal verdeckt ab. Ein Neustart des
Webdienstes ist nicht erforderlich. Alle alten Sitzungen werden ungültig.
Der geänderte Verifier wird in den verschlüsselten täglichen und Installations-
Sicherungen mitgeführt; der Datenverschlüsselungsschlüssel bleibt separat.

## E-Mails einzeln freigeben

Im Bereich **E-Mails freigeben** lässt sich die automatische Vorbereitung mit Einzelfreigabe aktivieren. Der Zeitplan prüft das Gmail-Postfach, bereitet Standardanfragen und fällige Erinnerungen vor und lässt Sonderfälle durch das lokale CT-Modell prüfen. Dazu erhält das Modell maskierte Antwortauszüge, in denen persönliche Angaben verbleiben können. Unveränderte Ressourcenlimits und der bestehende Zeitplan gelten weiterhin. Der automatische E-Mail-Versand wird dabei deaktiviert.

In der Liste erscheinen versandfertige E-Mails. Nach dem Öffnen sind Absender, Empfänger, Betreff und vollständiger Text sichtbar. **Bestätigen & senden** verschickt genau diese Nachricht. Eine geänderte Fallinformation macht die Freigabe ungültig. Eine leere oder durch den Datenschutzfilter blockierte KI-Antwort bleibt zur Prüfung am Vorgang. Formulare, Identitätsnachweise und unklare Zustellungen benötigen weiterhin eine persönliche Entscheidung. Individuelle KI-Entwürfe sind Vorschläge und müssen vor dem Versand inhaltlich und rechtlich geprüft werden.

## Updates

Für einen eigenen öffentlichen GitHub-Fork beim Installieren und Klonen dieselbe Quelle verwenden. Der Installer übernimmt `FDB_REPOSITORY` im Format `Besitzer/Repository` sowie `FDB_BRANCH` und merkt sich beide für Updates und Versionsprüfung. Ohne eigene Quelle bleibt dieses Repository voreingestellt. Beim Wechsel von einer älteren Installation auf einen eigenen Fork einmal dessen neuen Installer direkt aus dem geprüften Klon ausführen.

Die Schaltfläche **Auf Updates prüfen** fragt bei GitHub den aktuellen Commit des installierten Zweigs ab. Dabei erhält GitHub die übliche Verbindungsinformation. Die Anwendung gibt keine Profil- oder Fallinhalte weiter. Die Installation benötigt root im CT. Der Webdienst hat keine Berechtigung, Software zu installieren.

```bash
privacy-desk-update
```

Der letzte Zweig wird beibehalten. Nach dem Merge kann einmalig `FDB_BRANCH=main privacy-desk-update` verwendet werden. Optional mit `FDB_COMMIT` eine erwartete Commit-ID festlegen. Jede Installation landet separat unter `/opt/privacy-desk-releases`. Der Installer prüft Python-Import und Syntax vor dem Wechsel, stoppt die alten Timer, wartet auf laufende Hintergrundaufgaben und sichert Programmverweis, Units, Release-Metadaten und Daten unter `/var/backups/privacy-desk`. Der Datenstrom wird direkt als `data.tar.gz.pd` mit AES-256-GCM verschlüsselt und geprüft. Die Datei `/etc/privacy-desk.env` und der TLS-Schlüssel werden nicht mitkopiert. Für sie eine eigene verschlüsselte Sicherung erstellen. Ohne den ursprünglichen Wert von `FDB_SECRET_KEY` sind die verschlüsselten Daten und Archive nicht wiederherstellbar. Nach dem Wechsel muss der HTTPS-Endpunkt ohne Anmeldung HTTP 401 liefern. Alte Versionen und Sicherungen bleiben erhalten. Speicherverbrauch regelmäßig prüfen.

Bestehende Daten liegen weiterhin unter `/var/lib/fuck_data_brokers`. Die erste Offline-Migration verschlüsselt die Falldateien, die Vorgängerkopie, vorhandene EML- und HTML-Dateien im Postausgang sowie die Einstellungen. Die Anwendung erzeugt anschließend keine neuen EML- oder HTML-Entwurfsdateien. Frühere Gmail-Einstellungen aus `automation.json` oder der zweiteiligen Konfiguration werden übernommen. Alte Zugangskonfigurationen entfernt der Import nach erfolgreichem Speichern und Prüfen. Physische Reste auf dem Datenträger und Kopien außerhalb des Verzeichnisses bleiben möglich.

Beim ersten Umstieg ist der Zeitplan pausiert. Unter **Einstellungen** Gmail testen, Empfängermodus und Briefe prüfen und den Zeitplan bewusst reaktivieren. Alte Standardbriefe mit weiteren Identifikatoren bleiben blockiert. Im offenen Entwurf kann **Minimieren** den Text ersetzen. Bei späteren Updates eines bereits verschlüsselten Systems bleibt die Aktivierung erhalten. Der alte Wochen-Timer bleibt aus.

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

Ein Rückweg ist nur zu einem Programmstand mit Unterstützung für den verschlüsselten Bestand möglich. Das Werkzeug erhält die Versandhistorie, setzt eine Pause und lässt den Timer aus. Vor der erneuten Aktivierung Zugang, Timer und letzte Sendungen kontrollieren. Nach einer ersten Migration zu einem verschlüsselten Datenformat ist der alte Programmstand gesperrt.

### Archiv prüfen und in ein getrenntes Verzeichnis retten

Die folgenden Schritte sind **nur für eine Wiederherstellung** gedacht. Im CT als root zuerst die Automatik pausieren. Einen laufenden Versand beenden lassen. Den aktuellen Datenbestand separat schützen. Als Quelle wird die letzte erfolgreiche Installationssicherung verwendet. Sie bildet den Zustand **vor** diesem Update ab. Die gesicherte Version kann deshalb noch unverschlüsselte Dateien enthalten. Ein anderer Zeitstempel muss auf ein bekanntes, vertrauenswürdiges Archiv zeigen.

```bash
(
  set -euo pipefail
  umask 077
  systemctl stop privacy-desk-automation.timer
  systemctl stop privacy-desk-automation.service privacy-desk.service
  base=/var/backups/privacy-desk
  stamp="$(cat "$base/last")"
  [[ "$stamp" =~ ^[0-9]{8}T[0-9]{6}Z$ ]]
  archive="$base/$stamp/data.tar.gz.pd"
  rescue="$(mktemp -d "$base/restore.XXXXXXXX")"
  FDB_SECRET_KEY="$(sed -n 's/^FDB_SECRET_KEY=//p' /etc/privacy-desk.env | tail -n 1)"
  export FDB_SECRET_KEY
  /opt/privacy-desk/.venv/bin/python -I /opt/privacy-desk/webui/backup.py verify "$archive"
  /opt/privacy-desk/.venv/bin/python -I /opt/privacy-desk/webui/backup.py recover "$archive" "$rescue/data.tar.gz"
  unset FDB_SECRET_KEY
  tar -xzf "$rescue/data.tar.gz" -C "$rescue" --no-same-owner --no-same-permissions
  printf 'Entpackt zur Prüfung unter %s\n' "$rescue"
)
```

Der Befehl stoppt die Dienste und lässt sie ausgeschaltet. Er überschreibt keine Live-Daten. Ein falscher Schlüssel oder ein beschädigtes Archiv verhindert die Ausgabe eines gültigen Wiederherstellungsarchivs. Bei einem Fehler den Originalschlüssel aus der gesonderten Sicherung wiederherstellen und die richtige Archivversion prüfen. Keine alte Versandhistorie ungeprüft aktivieren. Vor der Wiederinbetriebnahme mit dem Gmail-Ordner „Gesendet“ abgleichen, offene Übergaben manuell klären und eine kompatible Installation verwenden. Bei älteren Klartextständen zuerst die Offline-Migration mit dem neuen Installer durchführen. Für den Datenordner Eigentümer `privacydesk` und Modus 0700, für private Dateien 0600 verwenden. Den Rettungsordner separat absichern und nach erfolgreicher Prüfung bereinigen. Bei möglichem Schlüsselverlust Gmail-App-Passwort widerrufen.

## Diagnose im CT

```bash
systemctl status privacy-desk.service privacy-desk-automation.timer --no-pager
systemctl list-timers privacy-desk-automation.timer
journalctl -u privacy-desk-automation.service -n 40 --no-pager
```

Bei Einschränkungen des Containers die Unit-Fehler prüfen. Erforderliche Ziele sind die HTTPS-Brokerquellen, Gmail über TLS auf 465 und 993 und gegebenenfalls der lokale Modellserver. [Mail, KI, Fristen und Tests](docs/privacy-desk-mail-automation.md)

## Deutschland-Workflow

[Einzelfreigaben, regionale Broker-Auswahl, getrennte Dienste, Sicherungen und Home Assistant](docs/deutschland-workflow.md).
