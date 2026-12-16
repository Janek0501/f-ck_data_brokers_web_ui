# Lokale KI mit Lastprüfung

Privacy Desk funktioniert ohne KI. Ein Modell kann Sonderfälle einschätzen und einen Antwortentwurf vorschlagen. Du prüfst den Text, speicherst den Entwurf und gibst die einzelne Antwort frei. Ein KI-Lauf hat keine Versandfunktion.

## KI live und Fehlersuche im CT

Unter **KI & Sonderfälle → KI live** oder im KI-Einrichtungsschritt **Status verfolgen** wählen. Für die Textansicht **Fragen und Antworten anzeigen** bestätigen. Dann im selben Fenster die Prüfung starten oder auf eine automatische Aufgabe warten. Die Anzeige zeigt Modell, Quelle, Laufzeit und je nach Auswahl die an das Modell übergebenen Falldaten, den vorläufigen Antworttext und das geprüfte Antwortformat. Die festen Systemanweisungen sind in der manuellen Vorschau sichtbar. Der Monitor erfasst nur Anfragen von Privacy Desk. Ollama liefert Zwischenstände, OpenAI-kompatible Server liefern die Antwort nach Abschluss.

Als root im aktualisierten CT jeweils einen Befehl ausführen.

```bash
privacy-desk-live
privacy-desk-live --text
privacy-desk-live --check
privacy-desk-live --check qwen2.5:3b
```

- Ohne Option erscheinen Status und Fehler. `--text` zeigt zusätzlich die Anfrage und den generierten Text. Mit Strg+C die Beobachtung beenden. Im Terminal können Texte im Scrollback oder in einer Sitzungsaufzeichnung verbleiben. Diese Ausgabe nicht weitergeben.
- `--check` testet die gespeicherte aktive lokale KI im CT. Optional testet `--check MODELL` ein installiertes Katalogmodell auf dem lokalen Ollama-Standardport. Dieser separate Test verwendet die RAM-Empfehlungen des gewählten Modells, 4.096 Kontext-Tokens und mindestens 600 Sekunden. Eine aktive PVE-Prüfung bleibt erhalten. In der Weboberfläche bietet **Langsame CPU oder Zeitüberschreitung?** die entsprechenden Kontext- und Zeiteinstellungen zur Übernahme an. Der Test verwendet erfundene Daten, prüft Modellliste, Ressourcen und Antwortformat. Er kann ein Modell laden und Arbeitsspeicher beanspruchen. Er ändert keine Einstellungen. Für die Live-Ansicht vorher in einem zweiten Terminal `privacy-desk-live --text` starten.
- Zeitüberschreitung beim Modellabruf, bei der Inferenz, Verbindungsfehler, vorzeitiger Abbruch und ungültiges JSON werden getrennt gemeldet. Bei Abbrüchen `systemctl show privacy-desk-ollama.service -p MemoryCurrent -p MemoryPeak -p MemoryMax -p NRestarts` prüfen. Ein leerer Eintrag in `/api/ps` nach dem Entladen ist erwartbar.
- Die Live-Ansicht nutzt private Unix-Sockets im Datenverzeichnis (Eigentümer des Dienstes, Modus 700). Sie legt keine Mitschrift an. Bereits bestehende Speicherung von freigegebenen Falldaten und automatischen Vorschlägen bleibt unverändert. Zwischenstände sind ungeprüft und können sensible Angaben enthalten. Bei langsamer Anzeige können einzelne Zwischenstände fehlen. Die Anzeige endet nach 20 Minuten, im Browser auch beim Ausblenden des Tabs oder Wechsel der Ansicht. Ein abgeschlossener Beitrag verschwindet nach einer Minute aus dem Live-Feld. Das Abschalten des Monitors bricht die Modellanfrage nicht ab.

### Live AI and diagnostics

Open **AI & case review → Live AI**. Choose status only or explicitly enable request and response text. Start monitoring before a review. Ollama shows partial output. OpenAI-compatible servers return the full answer at completion. Use `privacy-desk-live` for status, `privacy-desk-live --text` for private text, and `privacy-desk-live --check` for a synthetic local test. An optional installed model name tests local Ollama. No additional transcript is saved. Terminal history and recordings may retain sensitive text. The monitor stops after 20 minutes or on leaving the browser view. Stopping the display does not cancel inference.


## Den passenden Betrieb wählen

| Umgebung | Einstellung unter **Lokale KI** | Voraussetzung |
| --- | --- | --- |
| Debian-CT oder Linux-Rechner | Lokalen Arbeitsspeicher und CPU prüfen | Lesbares Linux-procfs |
| Proxmox LXC mit Hostmessung | Lokal und auf dem Proxmox-Host prüfen | Zusätzlicher Nur-Lese-Mount, siehe unten |
| Separater Modellserver im Heimnetz | Keine Lastprüfung oder bewusst die lokale Umgebung prüfen | Vertrauenswürdige lokale IP und bestehende Modell-API |

Die lokale Messung bezieht sich auf die Umgebung von Privacy Desk. Eine Messung auf einem anderen Modellserver ist damit nicht möglich. Bestehende aktivierte KI-Konfigurationen ohne Lastprüfung behalten ihre Einstellung. Bei einer Ersteinrichtung wird die lokale Prüfung vorgeschlagen, bei vorhandenem Messverzeichnis der PVE-Modus. Die Auswahl vor dem Speichern kontrollieren.

## 1. Ollama einmalig im vorhandenen CT einrichten

Bei einem bereits erreichbaren Modellserver direkt zu Schritt 3 gehen. Für die CPU-Variante mit kleinem Textmodell sind vier vCPU, 4.096 MiB CT-Limit und 16 GiB Festplatte ein Startwert. Der Platzbedarf hängt auch von Sicherungen und Updates ab. Speicher auf dem Host und im CT getrennt prüfen. Der Installer erhöht keine Limits eines bestehenden CT.

Nach dem [Privacy-Desk-Update](../README-PROXMOX.md) im Debian-CT als root ausführen.

```bash
bash /opt/privacy-desk/deploy/proxmox/install-ollama.sh
```

Der optionale Installer für amd64 und arm64 lädt das offizielle [Linux-Archiv](https://docs.ollama.com/linux) per HTTPS. Für eine vorab geprüfte Version kann der erwartete SHA-256-Wert des Archivs über die Umgebungsvariable `OLLAMA_SHA256` vorgegeben werden. Ein abweichender Wert stoppt die Installation. Vorhandene reguläre Ollama-Installationen werden nicht umkonfiguriert. Bei einem vorhandenen Dienst selbst auf lokale Bindung, deaktivierte Cloud-Funktionen und Speichergrenzen achten.

Der neue Dienst heißt `privacy-desk-ollama.service`. Er läuft als eigener Benutzer ohne GPU-Freigabe, hört auf `127.0.0.1:11434` und verwendet `OLLAMA_NO_CLOUD=1`. Ein Modell und eine Anfrage zur Zeit, niedrige CPU-Priorität, höchstens vier CPU-Kerne an Rechenzeit und ein Speicherlimit von 3.584 MiB sind voreingestellt. Das Limit umfasst auch Speicher für den Dienst und Dateicache. Unabhängig davon muss Platz für Webdienst, Automatik und Betriebssystem bleiben. Bei einer anderen CT-Größe mit `systemctl edit privacy-desk-ollama.service` anpassen. Nur vertrauenswürdige Programme und Benutzer im selben CT betreiben. Der lokale Modellserver hat keinen eigenen Anmeldeschutz.

## 2. Optional die Auslastung des PVE-Knotens bereitstellen

In einem CT können die procfs-Werte virtualisiert sein. Der optionale Helfer liest auf dem **zuständigen Proxmox-Host** ausschließlich die Speicher- und CPU-Zähler für die Messung. Er benötigt keine PVE-API-Zugangsdaten. Die Webanwendung kann keine Hostbefehle starten. Der Dienst hat ein eigenes Netzwerk und keine Netzwerkaufgabe.

Den geprüften Stand des Repositorys auf dem Host verwenden. Es genügt auch die einzelne Datei [host_metrics.py](../deploy/proxmox/host_metrics.py) aus demselben Stand. Die folgenden Befehle im Hauptverzeichnis des Klons als root ausführen. `--plan` zeigt den vorgesehenen Mount. `--install` richtet Dienst und Mount ein.

```bash
pct list
read -r -p "ID des vorhandenen Privacy-Desk-CT " CTID
python3 deploy/proxmox/host_metrics.py --plan "$CTID"
python3 deploy/proxmox/host_metrics.py --install "$CTID"
systemctl status privacy-desk-host.service --no-pager
pct config "$CTID" | grep '^mp'
```

Der Helfer verwendet einen freien Platz unter `mp0` bis `mp9` und bindet nur das separate Verzeichnis `/run/privacy-desk-host` nach `/mnt/privacy-desk-host` mit `ro=1` ein. Vorhandene Mounts bleiben erhalten. Ein bereits korrekt eingerichteter Mount wird wiederverwendet. Der CT wird nicht automatisch neu gestartet. Ist der Mount noch ausstehend, den CT im Wartungsfenster vollständig herunterfahren und wieder starten. Bei Bedarf den Dienst mit demselben Installationsbefehl aktualisieren.

Nach einigen Sekunden auf dem Host kontrollieren.

```bash
cat /run/privacy-desk-host/status.json
pct exec "$CTID" -- cat /mnt/privacy-desk-host/status.json
pct exec "$CTID" -- findmnt -no TARGET,OPTIONS /mnt/privacy-desk-host
```

Es müssen aktuelle Messwerte und ein schreibgeschützter Mount sichtbar sein. `--sample` zeigt einmalig die Hostwerte ohne Installation. Die Datei enthält ausschließlich Formatversion, Unix-Zeit, verfügbaren Speicher in MiB und CPU-Auslastung in Prozent. Sie wird im flüchtigen Verzeichnis unter `/run` atomar ersetzt. systemd-tmpfiles legt das Verzeichnis nach einem Neustart vor dem Start der Gäste an. Die erste CPU-Messung umfasst eine Sekunde, danach jeweils etwa 30 Sekunden. I/O-Wartezeit zählt vorsichtshalber zur Last.

**Cluster, Migration und Sicherungen** beachten. Der Bind-Mount ist lokal und sein Inhalt gehört nicht zur CT-Sicherung. Er kann die Migration einschränken und bei fehlender Quelle den CT-Start verhindern. Vor einem Hostwechsel den Mount entfernen und auf dem Zielknoten neu einrichten. Für frei migrierbare Gäste kann man ausschließlich lokal prüfen. Niemals das Host-procfs, das Wurzelverzeichnis oder die gesamte PVE-Konfiguration einbinden. Hinweise zu [Bind-Mounts bei Proxmox](https://github.com/proxmox/pve-docs/blob/master/pct.adoc#bind-mount-points).

## 3. Im Assistenten testen und aktivieren

1. **Einstellungen → Lokale KI → Bearbeiten** öffnen und die lokale KI einschalten. Für Ollama im CT die voreingestellte Adresse beibehalten. Die Weboberfläche erkennt den Dienst und zeigt geladene Modelle und deren gemeldeten Speicherbedarf.
2. Unter **Ollama vor Ort** ein Modell ausdrücklich laden und nach dem Download auswählen. Der Download ändert kein gespeichertes Modell. Der Download benötigt Internet, die Prüfung mit dem installierten Modell läuft lokal. Der Downloadstatus zeigt den Fortschritt der größten Modelldatei. Nach einem Neustart erneut die Modellliste abrufen. Für andere Modelle die bestehende Modellverwaltung des eigenen Servers verwenden.
3. Unter **Vor jeder KI-Anfrage** den gewünschten Modus wählen. Über **Grenzwerte und Modellbetrieb** anpassen und rechts **Prüfen** anklicken. Die Katalogschaltflächen übernehmen die RAM-Grenzwerte der Tabelle. Eine reine Auswahl aus der allgemeinen Modellliste behält deine Grenzen bei.
4. **Test ohne Falldaten** sendet einen erfundenen Fall und prüft das JSON-Format. Die inhaltliche Qualität mit unkritischen eigenen Beispielen beurteilen.
5. Nach Wunsch **Sonderfälle automatisch vorprüfen** einschalten. Mit **Weiter** die KI-Einstellungen speichern. Zum Schluss die Automatik prüfen und die Einrichtung abschließen. Für manuelle Prüfungen darf die Automatik pausiert bleiben.

| Katalogmodell | Download ungefähr | Lokal mindestens verfügbar | Auf dem Host mindestens verfügbar |
| --- | ---: | ---: | ---: |
| [Qwen2.5 3B](https://ollama.com/library/qwen2.5:3b) | 1,9 GB | 3.328 MiB | 5.120 MiB |
| [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b) | 986 MB | 2.304 MiB | 4.096 MiB |

Die Werte sind konservative Startschwellen vor dem Laden. Der tatsächliche Spitzenverbrauch hängt vom Modell, Kontext und der Ollama-Version ab. Beide Prüfungen müssen einzeln bestehen. Lokaler und Hostwert können denselben physischen Speicher beschreiben und werden deshalb nicht addiert. Standardmäßig liegt die CPU-Grenze bei 70 %. Auf einem Server mit wechselnden 4–6 GiB verfügbarem RAM zuerst 3B in einer ruhigen Phase testen. Bei häufigen Wartezeiten das kleinere Modell mit seinen Grenzen wählen.

## Katalog, größere Modelle und Nachtbetrieb

**Einstellungen → Lokale KI → Bearbeiten** zeigt für Ollama unter `http://127.0.0.1:11434` einen Katalog mit 17 Modellen. Filtere nach Familie, installierten Modellen oder **Passt zur Messung**. Mit **Prüfen** aktualisierst du die Momentaufnahme. Weitere bereits installierte lokale Modellnamen bleiben über **Modelle abrufen** wählbar.

| Familie | Größen |
| --- | --- |
| [Qwen2.5](https://ollama.com/library/qwen2.5) | 1.5B, 3B, 7B, 14B, 32B, 72B |
| [Qwen3](https://ollama.com/library/qwen3) | 1.7B, 4B, 8B, 14B, 30B, 32B |
| [Gemma 3](https://ollama.com/library/gemma3) | 4B, 12B, 27B |
| [Llama 3.1](https://ollama.com/library/llama3.1) | 8B |
| [Mistral Small 3.2](https://ollama.com/library/mistral-small3.2) | 24B |

Die Weboberfläche prüft den Platz auf dem Datenträger des verwalteten Dienstes mit 768 MiB Reserve. Bei eigenen Modellverzeichnissen den tatsächlichen Speicher separat prüfen. Die angezeigten Modellgrößen sind Schätzungen. Ein Download nutzt die externe Registry. Die Modellauswahl setzt die empfohlenen Startschwellen. Die Liste enthält auch Varianten für größere Server. Über **Test ohne Falldaten** das Antwortformat prüfen. Für Qwen3 setzt der lokale Ollama-Aufruf `think=false`.

Ein CT mit 8.192 MiB und nur 3.584 MiB Ollama-Limit kann trotz freiem RAM an der Dienstgrenze scheitern. Die Anwendung liest bei laufendem Projekt-Dienst dessen cgroup-v2-Datei `memory.max`. Ein unbekanntes Limit muss selbst geprüft werden. Der Katalog zeigt bei zu niedrigem Limit und ausreichend großem CT unter **Limit im CT anpassen** einen Befehl für root. Vor dem Ausführen den Download abwarten. Der Befehl ersetzt ausschließlich die dafür vorgesehene Datei `zz-privacy-desk-memory.conf` und startet Ollama neu. Anschließend die Ressourcen erneut prüfen. Für Qwen2.5 7B sind 6.656 MiB lokal und 7.936 MiB auf dem Host Startwerte. Ein ausgelasteter Host kann nach dem Start weniger Speicher zur Verfügung haben.

Für langsame CPUs ist das Antwortzeitlimit von 60 bis 900 Sekunden einstellbar. Standard sind 180 Sekunden. **Automatische KI nur von 00 bis 06 Uhr** verwendet die Zeitzone des Zeitplans. Manuelle Prüfungen bleiben möglich. Der Nachtbetrieb betrifft ausschließlich KI-Aufträge.

Ein **kleineres Ersatzmodell** ist freiwillig und nur bei eingeschalteter Lastprüfung für die automatische Vorprüfung auf demselben lokalen Ollama-Dienst verfügbar. Beide Modelle müssen installiert sein. Für den Ersatz gelten die angezeigten niedrigeren RAM-Schwellen, die CPU-Grenze und der Prüfmodus bleiben erhalten. Bei fehlender PVE-Messung im Hostmodus wartet auch das Ersatzmodell. Die Wahl erfolgt vor der Anfrage. Fehlerhafte Antworten lösen keine zweite Übermittlung aus. Der Fall zeigt das tatsächlich verwendete Modell.

### English quick guide

In **Settings → Local AI → Edit**, use the default local Ollama endpoint. Filter the catalog by family, installed models or current readings. Downloading and selecting a model are separate actions. Check the service memory cap and available disk space first. For the dedicated service, **Adjust cap in CT** shows a command for the CT administrator when the container is large enough. This overwrites the dedicated memory override and restarts Ollama. Recheck resources and run **Test without case data** before saving. For slow CPUs set a response timeout up to 900 seconds. Optional night mode runs automatic reviews from midnight to 6 am in the schedule time zone. Only explicit opt-in permits a smaller installed model on the same local service to use lower RAM thresholds. Manual requests keep the selected primary model.

## Was bei wenig Speicher passiert

- Die lokale Prüfung verwendet [MemAvailable](https://docs.kernel.org/filesystems/proc.html) und begrenzt den Wert zusätzlich durch sichtbare [cgroup-v2-Limits](https://docs.kernel.org/admin-guide/cgroup-v2.html). Inaktive Dateiseiten werden als potenziell freigebbar berücksichtigt. Die lokale CPU-Messung ist eine Momentaufnahme der sichtbaren Zähler.
- Im PVE-Modus müssen zusätzlich aktuelle Hostwerte vorliegen. Eine fehlende, defekte, mehr als 90 Sekunden alte oder deutlich in der Zukunft liegende Messung verschiebt automatische Aufträge. Manuelle Prüfungen zeigen den Grund und lassen sich erneut starten. Die Lastprüfung entscheidet vor dem Modellstart. Ein späterer Lastanstieg beendet eine laufende Antwort nicht.
- Der Timer prüft standardmäßig alle fünf Minuten (unter Zeitplan einstellbar) einen offenen DSGVO-Sonderfall, zuerst die früheste bekannte Frist. Die offenen Vorgänge bilden die dauerhafte Warteschlange. Fälle mit eigenem Antwortentwurf, fertigem Vorschlag oder unklarem Versand werden übersprungen. Bei Modellfehlern wartet der betroffene Fall 15 Minuten. Der nächste Postabruf ist keine Voraussetzung. Die Automatik muss aktiv sein.
- Während der Inferenz bleibt der Postversand unabhängig bedienbar. Ändert sich der Fall, das Profil oder die KI-Konfiguration während der Antwort, wird das veraltete Ergebnis verworfen. Unter **KI & Sonderfälle** nach wartenden Prüfungen oder fertigen Vorschlägen filtern. Neue Antworten setzen die KI-Prüfung zurück.
- Standardmäßig nutzt die Vorprüfung nur Status, Kategorie und Erinnerungskennzeichen. Ein maskierter Textauszug bis 1.600 Zeichen erfordert eine getrennte Freigabe und ist auch nach manueller Vorschau nur über die Loopback-Adresse möglich. Es können identifizierende Angaben verbleiben. Der automatische Lauf übergibt keinen eigenen Antworttext und keine Anhänge. Manuelle Vorschauen bleiben separat steuerbar.
- Lokales Ollama erhält standardmäßig `num_ctx=4096` und [`keep_alive=0`](https://docs.ollama.com/faq). Dateicache kann nach dem Entladen sichtbar bleiben. Remote-Server behalten ihre eigene Modellverwaltung. Es gibt keine automatische Cloud-Ausweichverbindung.

## Optionale Zweitmeinung auf einem anderen Gerät

Für einen einzelnen Fall kann zusätzlich ein OpenAI-kompatibler Server wie [Lemonade](https://lemonade-server.ai/docs/dev/specs/http-server/) genutzt werden. Die automatische Warteschlange nutzt nur das Hauptmodell oder das ausdrücklich freigegebene lokale Ersatzmodell. Der zweite Server darf ausgeschaltet sein. Es gibt keine automatische Weiterleitung. Die Lastprüfung für Privacy Desk bleibt auch bei manuellen Anfragen aktiv.

Im CT kann der Administrator in der geschützten Datei `/etc/privacy-desk.env` die folgenden Variablen ergänzen. Das Beispiel setzt eine bereits eingerichtete lokale Weiterleitung vom CT zum Modellserver voraus. Die private GAIA-Instanz ist kein allgemein erreichbarer Netzwerkdienst. Die [GAIA-Einstellungen für einen gemeinsamen Modellserver](https://github.com/amd/gaia/blob/main/docs/guides/install.mdx) und die Modell-ID unter `/v1/models` prüfen.

```ini
FDB_SECOND_AI_URL=http://127.0.0.1:13305/v1
FDB_SECOND_AI_MODEL=Qwen3.5-4B-GGUF
```

Auf anderen Geräten sind private IP-Adressen über HTTPS mit gültigem Zertifikat möglich. Bei erforderlicher Anmeldung zusätzlich `FDB_SECOND_AI_KEY` mit dem API-Schlüssel setzen. Den Schlüssel keinem Webformular und keiner URL hinzufügen. Nach `systemctl restart privacy-desk.service` erscheint im einzelnen DSGVO-Vorgang **Zweitmeinung**. Ziel, Modell und Vorschau kontrollieren und den Aufruf einzeln bestätigen. Der Schlüssel wird nur bei diesem zweiten Server für Modellliste und Chat als Bearer-Token verwendet. Der Webdienst setzt keinen Tunnel auf und öffnet keinen Port am Laptop.

## Wartung

Im CT lassen sich der Modellstatus sowie der gemessene Speicherbedarf des Dienstes abfragen.

```bash
curl -fsS http://127.0.0.1:11434/api/ps
systemctl show privacy-desk-ollama.service -p MemoryCurrent -p MemoryPeak -p MemoryMax
journalctl -u privacy-desk-ollama.service -n 25 --no-pager
```

Für ein bewusstes Ollama-Update ohne laufende Modellaufträge im CT `bash /opt/privacy-desk/deploy/proxmox/install-ollama.sh --update` ausführen. Privacy-Desk-Updates lassen die Ollama-Installation und die Modelle in `/var/lib/privacy-desk-ollama` bestehen.

Für den Rückbau zuerst die Lastprüfung in der Oberfläche auf lokal stellen und speichern. Auf dem Host mit `pct config "$CTID"` den tatsächlichen Mount-Schlüssel nachsehen. Ausschließlich diesen Mount im Bereich **Ressourcen** entfernen. Bei ausstehender Konfiguration den CT kontrolliert neu starten. Erst wenn kein Gast die Quelle mehr verwendet, den Dienst mit `systemctl disable --now privacy-desk-host.service` abschalten. Die installierten Dateien sind `/usr/local/sbin/privacy-desk-host`, `/etc/systemd/system/privacy-desk-host.service` und `/etc/tmpfiles.d/privacy-desk-host.conf`. Zum Abschalten von Ollama die KI deaktivieren und im CT `systemctl disable --now privacy-desk-ollama.service` ausführen. Die Modelldateien bleiben erhalten.
