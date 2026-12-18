# Privacy Desk im Alltag

## Erste Einrichtung

1. **Profil** benötigt eine Bezeichnung, Absenderadresse und den Rechtsraum. Für EU-Standardbriefe reicht ein Kürzel. Die Grundvorlage verwendet die Absenderadresse zur Zuordnung. Du kannst bis zu 20 weitere eigene Adressen hinterlegen. Den Profilnamen und einzelne Adressen kannst du pro EU-Brokerbrief freigeben. Ortsangaben bleiben dabei außen vor. Andere Rechtsräume und Plattformen können in manuellen Entwürfen zusätzliche Daten enthalten. Catch-all bleibt manuell. Eine reine Antwortadresse benötigt mindestens eine eigene Suchadresse im Schreiben und den Modus mit einzeln freigegebenen Kontakten. [Beide Sprachen, Online-Check und Fortschritt](privacy-check.md).
2. **Gmail** erfordert dieselbe Adresse wie im Profil, ohne Catch-all. [Bestätigung in zwei Schritten](https://support.google.com/accounts/answer/185839?hl=de) aktivieren und [Google-App-Passwort](https://support.google.com/accounts/answer/185833?hl=de) erstellen. Den 16-stelligen Code im Assistenten hinterlegen. Ein Test meldet sich an SMTP und IMAP an und öffnet INBOX lesend. Es wird keine Testmail zugestellt. Manche Konten unterstützen keine App-Passwörter. Tuta bleibt manuell.
3. **Automatik** bietet standardmäßig stündlichen Abruf, tägliche Prüfung um 08:00 und sonntags um 03:15 Uhr bis zu 20 neue Erstanschreiben in Europe/Berlin. Zeiten, Wochentag und Intervall sind änderbar.
4. **Lokale KI** ist optional. [Ollama im CT und Hostmessung einrichten](lokale-ki.md). Ohne Modell funktionieren Mail und Fristen weiter.
5. **Abschluss** zeigt Angaben, Dienste und Zeitplan. Erst das Aktivieren und Speichern startet die geplanten Läufe. Für den Testbetrieb die Aktivierung auslassen oder „Standardanfragen automatisch versenden“ ausschalten.

## Welche Nachricht geht wann raus?

| Situation | Verhalten im Webdienst |
| --- | --- |
| EU-Standardanfrage | Nur selbst erzeugte, unveränderte Standardvorlagen an Listenkontakte, deren Adresse auch im mitgelieferten Bestand steht. Deutsch und Englisch stehen zur Wahl. Standardmäßig ist jede Empfängeradresse einzeln freizugeben. Die breitere Auswahl teilt die Adresse auch potenziell unbekannten Firmen mit. |
| Zusätzliche Angaben im Erstbrief | Unter **Datenbroker → Freigeben** einzeln auswählen und den genauen Text für den Versandlauf bestätigen. Zusatzangaben werden im Modus für die gesamte Liste niemals automatisch verschickt. Ist bereits ein Entwurf vorhanden, diesen direkt öffnen. Eine geänderte Auswahl im bestehenden Entwurf braucht eine eigene Sendefreigabe. |
| Frühere Adresse nachreichen | Den offenen Vorgang aufrufen, Angaben auswählen und als Ergänzung speichern. Erst **Freigeben & senden** nach erneuter Prüfung verschickt genau diese Fassung. Bei neuen Antworten wird der vorbereitete Zusatzentwurf verworfen. |
| Manuelle Entwürfe, zusätzliche Plattformen, abweichende Empfänger, neue Quellen | Kein automatischer Versand. Empfänger und Text prüfen. |
| Gmail-Abruf misslingt | Automatischer Versand des Laufs gesperrt. Wiederholungen mit Wartezeiten von 15 Minuten, 1, 4 und anschließend 12 Stunden. |
| Frist abgelaufen | Höchstens eine automatische Erinnerung je geeigneter Standardanfrage, standardmäßig bis zu 20 pro Fristenprüfung. Die Erinnerung wiederholt keine früheren Adressen oder Namen. |
| Formulare, Links, Identitätsnachweise, Ablehnung oder unklare Antworten | Fall öffnen und Original im Postfach prüfen. Keine automatische Linkverfolgung, keine Ausweiskopien, keine CAPTCHA-Bearbeitung. |
| Verbindungsabbruch während der Zustellung | Vor SMTP liegt eine dauerhafte Versandmarkierung vor. Im Ordner „Gesendet“ nach der Message-ID suchen, dann den Versandstatus im Fall bestätigen. |
| KI schlägt Text vor | Standardmäßig bleibt ein freier Entwurf lokal. Bei ausdrücklicher Aktivierung eigener Antworttexte bearbeiten, separat speichern und genau diesen Stand einzeln freigeben. Änderungen am Vorgang machen eine alte Freigabe ungültig. |

## Anzahl und Abstände einstellen

Unter **Einstellungen → Zeitplan → Bearbeiten** lassen sich die Werte ändern. **Zeitplan prüfen** führt direkt zur Zusammenfassung. Die bisherigen Werte bleiben beim Update erhalten.

- **Neue E-Mails je Zeitraum** begrenzt Erstanfragen. **Abstand in Minuten** mit 0 verwendet den Wochentag und die Uhrzeit. Mit 120 und einer Anzahl von 5 sind bis zu fünf Erstanfragen in den zurückliegenden zwei Stunden erlaubt. Ein manueller Lauf startet das Zeitfenster nicht neu. Der nächste geplante Lauf folgt auf den letzten erfolgreichen Lauf oder eine neue Aktivierung. Es gibt keine garantierte Pause zwischen einzelnen Nachrichten im selben Lauf.
- **Offene Formularentwürfe** ist ein Zielbestand. Bei 10 und drei offenen Formularentwürfen entstehen höchstens sieben weitere. 0 stoppt die Vorbereitung. Bereits vorhandene Fälle bleiben verfügbar. Antworten mit Formularhinweis können zusätzlich anfallen.
- **Weitere Intervalle und Limits** enthält Postfach, Fristen, Erinnerungen je Prüfung, KI, Zurückstellen und Nachkontrolle. 0 Minuten bei Fristen verwendet die tägliche Uhrzeit. 0 Erinnerungen schaltet den automatischen Erinnerungsversand ab. Den Online-Check separat in ganzen Tagen einstellen.
- Der Timer prüft minutengenau, laufende Arbeiten und Fehler können Termine verzögern. Kurze Abstände erhöhen die Zahl der Postfachabrufe. Bei eigenen Intervallen nutzt die geplante Verarbeitung einen weniger als einen Tag alten Katalog erneut. Eine manuelle Aktualisierung bleibt möglich. Anbieterlimits gelten unabhängig vom Zeitplan.

Das Wochenlimit zählt ab Montag 00:00 in der eingestellten Zeitzone. Offene Versandmarkierungen zählen vorsorglich mit. Manuell in Privacy Desk verschickte Erstanfragen zählen ebenfalls. Externe Mailprogramme, CLI und MCP haben eigene Regeln und können die Sperren der Weboberfläche nicht garantieren. Den automatischen Versand deshalb nur an einer Stelle betreiben. Der generische Webaufruf von `fdb_send` ist durch Einzelfreigaben ersetzt.

Der systemd-Zeitgeber prüft jede Minute. Versäumte Termine werden pro Aufgabe in einem Lauf zusammengefasst. Ein Neustart über einen Wochenwechsel hinweg verliert einen bereits fälligen Wochentermin nicht. Eine neue Aktivierung beginnt mit dem nächsten Termin. „Pausieren“ stoppt den nächsten automatischen Versand auch während eines Stapels. Eine bereits übertragene Mail lässt sich nicht zurückholen. Manuell gestartete Aufgaben funktionieren weiter. Eine ausdrücklich freigegebene Einzelmail kann auch bei Pause versendet werden.

## Zuordnung und Aufbewahrung

Der IMAP-Abruf liest Kopfzeilen seit dem ersten Versand. Volltexte werden nur bei passenden Referenzen, möglichen Rückläufern und eindeutigen Brokerdomains begrenzt abgerufen. Der Webdienst prüft Referenz, Absenderdomain und Gmail-Authentifizierungsergebnis, bevor eine Antwort automatisch einen Fall abschließen darf. Klassifikationen können irren. Eine Bestätigung ist die Aussage des Brokers. Sie ist kein unabhängiger Löschbeleg.

Das lokale Datenverzeichnis enthält das Profil, Brieftexte, Freigaben, eigene Aufgaben, Prüfstände, Vorgänge, Kennungen, maximal 500 Posteingangszeilen und 300 Aktivitätseinträge. Zusätzlich zum automatisch maskierten KI-Zitat (bis 1.600 Zeichen, personenbezogene Angaben können verbleiben) wird für die angemeldete lokale Anzeige ein lesbarer Nachrichtentext bis 12.000 Zeichen mit Namen, Daten, E-Mail-Adressen und Ticketnummern gespeichert. HTML, Mail-URLs und erkannte Zugangscodes werden nicht in dieser Textansicht aufbewahrt; Originale und Anhänge bleiben im Postfach. Die lokale Anzeige wird nicht als KI-Eingabe genutzt. Pro Vorgang bleiben die letzte Textansicht, das letzte Zitat und gegebenenfalls ein Vorschlag gespeichert. Die Vorgangshistorie und die ID-Liste haben keinen automatischen Löschtermin. Die Webversion verschlüsselt Daten und Vorgängerkopie sowie Einstellungen in `desk.json`. Auch ältere Sicherungen schützen. Der Installer hält den Schlüssel getrennt in der root-lesbaren Dienstkonfiguration, Entwicklungsinstallationen nutzen eine geschützte lokale Schlüsseldatei. Root und der laufende Dienst können entschlüsseln. „Zugang entfernen“ stoppt die Automatik und entfernt den aktiven Zugang. Alte Sicherungen und das App-Passwort bei Google separat verwalten.

## Lokale Modelle

[Ollama](https://docs.ollama.com/api/chat) verwendet `/api/tags` und `/api/chat`. [LM Studio](https://lmstudio.ai/docs/developer/openai-compat) und andere kompatible Server verwenden `/v1/models` und `/v1/chat/completions`. Ein JSON-fähiges Modell auswählen. Zugelassen sind localhost, private IPv4-Netze und lokale IPv6-Adressen einschließlich ULA auf den Ports 11434, 1234, 8000, 8080 und 13305. Die App akzeptiert keine beliebigen DNS-Namen, Redirects, Umgebungsproxys oder Cloud-Modelle mit erkennbarer Markierung. HTTPS mit gültigem Zertifikat bevorzugen. HTTP ist nur für ein abgeschottetes Netz geeignet.

Ein lokaler Server kann selbst an Cloud-Dienste weiterleiten. Nur eigene Offline-Modelle einsetzen, [Ollama-Cloud abschalten](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features) und ausgehenden Internetzugang des Modellservers bei Bedarf unterbinden. Prüfungen erhalten keine Mailzugangsdaten, Anhangdateien oder Werkzeuge. Automatische Vorschläge erhalten standardmäßig nur Kategorie, Status und Erinnerungskennzeichen. Für ein Modell auf demselben Gerät kann man zusätzlich maskierte Auszüge freigeben. Auch manuelle Auszüge sind auf Loopback-Verbindungen beschränkt. Weiterleitungen auf diesem Gerät prüfen. Die Gesamtschau verwendet nummerierte offene EU-Fälle. Vorschläge, insbesondere Rechtsaussagen und Zitate, immer im Original überprüfen.

## Rechtsgrundlagen und Grenzen

Die lokale Wissensbasis in `webui/local_ai.py` fasst Art. 5, 12, 15–19, 21 und 77 [DSGVO im Amtsblatt der EU](https://eur-lex.europa.eu/eli/reg/2016/679/oj/deu) zusammen. Bei einer Änderung zuerst Normtext und [EDSA-Leitlinien](https://www.edpb.europa.eu/system/files/documents/2025-09/right-of-access-guidelines-summary_en.pdf) abgleichen, dann Vorlagen, Notizen und Tests gemeinsam anpassen.

Die Oberfläche schätzt die Antwortfrist ab Versand anhand eines Kalendermonats, korrigiert Monatsende und Wochenende. Maßgeblich ist der tatsächliche Eingang. Lokale Feiertage, Identitätszweifel und Einzelumstände werden nicht automatisch abschließend bewertet. Eine begründete Verlängerung um zwei Monate lässt sich nach Prüfung vermerken. Im geöffneten Fall kann man das geschätzte Datum unter **Frist korrigieren** anpassen. Für Ausweisforderungen, Ablehnungen und weitere Sonderfälle steht unter **Textvorlage einsetzen** auch ohne KI eine kurze deutsche oder englische Antwort zur manuellen Prüfung bereit. Die Erinnerung behauptet keinen Rechtsverstoß. Ob die DSGVO für einen einzelnen ausländischen Broker gilt und die Voraussetzungen der Löschung vorliegen, muss im Einzelfall geklärt werden. Modelltexte sind keine Rechtsberatung.

## Entwicklung und Prüflauf

In einer Python-Umgebung ab 3.11 im Repository ausführen.

```bash
python -m pip install -r webui/requirements.txt httpx
python -m unittest -q
python -m unittest discover -s webui/tests -p 'test_webui.py' -v
node --check webui/static/app.js
bash -n deploy/proxmox/install-in-ct.sh
```

Die Webtests arbeiten mit temporären Daten und simulierten Mail- und HIBP-Diensten. Sie prüfen unter anderem Vorschau, Widerruf, Empfängerbindung, Adressauswahl, Aufgaben und das Ausbleiben einer zweiten Abfrage bei Widerruf. Mit Chrome und passendem ChromeDriver testen sie den manuellen Assistenten und die Navigation auf zwei Fensterbreiten. Ein produktiver CT, echte Mailkonten und ein konkreter lokaler Inferenzserver müssen separat geprüft werden.
