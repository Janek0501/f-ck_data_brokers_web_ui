# Privacy Desk – Deutschland-Workflow

## Aktualisieren und starten

Im bestehenden CT als root die getestete Commit-ID festlegen und den vorhandenen
Installer aus dem neuen Stand starten (der alte Updater kennt die neuen Dienste noch nicht). Der Installer sichert die verschlüsselten Daten, behält den
Schlüssel, die Historie und die Ollama-Konfiguration, trennt die Hintergrunddienste
und migriert bestehende Zeitpläne auf Einzelfreigabe.

```bash
(
  set -e
  REV="GETESTETE_COMMIT_ID"
  BRANCH=feature/privacy-desk-mail-automation
  installer=$(mktemp)
  trap 'rm -f "$installer"' EXIT
  git -C /opt/privacy-desk fetch --depth=1 origin "$BRANCH"
  test "$(git -C /opt/privacy-desk rev-parse FETCH_HEAD)" = "$REV"
  git -C /opt/privacy-desk show "$REV:deploy/proxmox/install-in-ct.sh" > "$installer"
  FDB_BRANCH="$BRANCH" FDB_COMMIT="$REV" bash "$installer"
)
systemctl list-timers 'privacy-desk-*'
```

Spätere Aktualisierungen können wieder über den installierten `privacy-desk-update` erfolgen.

Danach in der Weboberfläche „E-Mails freigeben“ öffnen und bei Bedarf
„Vorbereitung aktivieren“ sowie „Vorbereitung jetzt starten“ wählen.
Die bisherige 20er-Wochengrenze bleibt erhalten, wenn sie bisher so eingestellt war.
Kein automatischer Versand ist erforderlich. Das Passwort, die Kontoauswahl und
die Modellressourcen bleiben erhalten. Nur freigegebene lokale Modelle werden
als Fallback eingesetzt. Für 8 GiB CT-RAM zunächst 4096 Kontext, 600 Sekunden und
Qwen2.5 3B einsetzen; größere Modelle nur bei ausreichender PVE-Reserve.

## Deutschland-Auswahl

Die US-Register und anderen Länder bleiben zur Information und für bestehende
Historie enthalten. Für neue deutsche Web-Anfragen sind positiv dokumentierter
Marktbezug, offizieller Kontakt, Nachweis und Prüfdatum erforderlich.
Datenbroker werden von B2B-Anbietern, Auskunfteien und Werbetracking getrennt.
Bei Auskunfteien und Tracking sind die offiziellen individuellen Rechte-Seiten
verlinkt; kein standardmäßiger Löschversand. Ein Treffer wird nie vorausgesetzt.
Der bisherige CLI-Modus für andere Rechtsräume bleibt eigenständig.

Die Daten werden mit den Repository-Releases versioniert. Wöchentliche Läufe
übernehmen neue geprüfte Einträge lokal ohne US-Registry-Netzabruf. Bei abweichenden
Kontakten bleiben alte Daten erhalten; nur ein ausdrücklich bestätigter offizieller
Kontakt darf für noch nicht verschickte Fälle übernommen werden. Nach einem Jahr
ohne erneute inhaltliche Überprüfung wird ein Kontakt für neue E-Mails gesperrt.
Eine erreichbare Webseite allein ist keine neue inhaltliche Bestätigung. Neue
Kontakte müssen anhand ihrer offiziellen Datenschutzseite redaktionell geprüft
werden; die KI darf keine Kontaktdaten erfinden.

Alte unversandte Entwürfe ohne Deutschlandbezug bleiben erhalten und zählen nicht
gegen neue Entwürfe. Versendete Fälle werden weiterhin empfangen und dokumentiert.
Bekannte persönliche Kennungen nur gezielt über die separate Auswahl ergänzen.
Auch eine negative Antwort bedeutet bei unpassenden Suchkennungen nicht, dass
der Anbieter sicher keine anderen Daten besitzt.

## Fallbearbeitung

- Eindeutige bestätigte Antworten und Empfangsbestätigungen werden nach den
  vorhandenen Vertrauensregeln eingeordnet. Löschbestätigungen sind Angaben des
  Unternehmens und kein unabhängiger Löschbeweis.
- Für Identitätsnachweise, notwendige Zusatzdaten, Ablehnungen und Fristfragen
  erzeugt die Anwendung sichere feste Rückfragen. Unklare Antworten gehen zur
  lokalen KI, mit begrenzten Wiederholungsversuchen und optionalem kleinerem Modell.
- Jede versandfertige Nachricht enthält den exakten Text, Empfänger und Betreff.
  Vor dem Versand erfolgt ein neuer Postfachabruf; Änderungen machen die Freigabe
  ungültig. Ein unklarer SMTP-Status wird nur bei positiver, exakter Bestätigung
  durch den Gmail-Gesendet-Ordner automatisch aufgelöst.
- Gmail-Ordner werden über die offiziellen SPECIAL-USE-Flags ermittelt, damit auch
  archivierte Antworten berücksichtigt werden. Nachrichten bleiben unverändert.
  Nachrichten mit passender Thread-Referenz müssen weiterhin die Absenderprüfung
  bestehen.
- Kleine, nicht verschlüsselte Text-PDFs aus verifizierten Nachrichten werden lokal
  in einem zeit- und speicherbegrenzten Prozess extrahiert. MIME-Nachrichten sind
  auf 2 MiB begrenzt, PDFs auf 1 MiB und 10 Seiten. Keine OCR, keine Passwortumgehung.
  Originale bleiben im Postfach. Der Fall zeigt eine begrenzte lesbare Textfassung
  des Nachrichtentextes; extrahierter PDF-Text erscheint nur als maskierter
  Auszug bzw. Hinweis. PDF-Text ist keine Bestätigung der Löschung.
- Erwähnte bekannte Anbieter werden als Hinweise angezeigt, nie als Beweis der
  Weitergabe. Beschwerden nach Art. 77 werden lediglich als lokale Entwürfe
  vorbereitet, mit Link zur Prüfung der Zuständigkeit beim BayLDA.

## Systeme und Sicherungen

Die Automation, KI und Monitoring laufen in getrennten systemd-Timern. Die
Mailabfrage wartet nicht auf laufende Inferenz. Temporäre Sperrkonflikte werden
beim nächsten Lauf erneut versucht. Ein weiterer Timer erzeugt täglich einen
authentifiziert verschlüsselten Snapshot unter
`/var/lib/privacy-desk-backups` (14 tägliche Stände). Dieser enthält nur die
dauerhaften Zustands- und Konfigurationsdateien, nicht den externen Schlüssel.
Der Installer erstellt weiterhin vor jedem Update eine vollständige
verschlüsselte Datensicherung. Separates Backup des Schlüssels und ein regelmäßiger
Wiederherstellungstest auf einer Test-CT bleiben notwendig.

## Home Assistant (optional)

Der Installer erzeugt einen eigenen read-only Bearer-Token in
`/etc/privacy-desk.env` (`FDB_STATUS_TOKEN`). Token ausschließlich lokal in
Home Assistant Secrets speichern. Niemals ins Terminalprotokoll eines Chats
kopieren. Die ausschließliche Status-API gibt Zahlen und keine E-Mails, Namen,
Empfänger, Zugangsdaten oder Textinhalte zurück. HTTPS-Zertifikat des CT in
Home Assistant vertrauen, TLS-Prüfung nicht deaktivieren.

Beispiel für `configuration.yaml`:

```yaml
rest:
  - resource: https://privacy-desk.example.org:8443/api/ha/status
    scan_interval: 60
    verify_ssl: true
    headers:
      Authorization: !secret privacy_desk_status_header
    sensor:
      - name: Privacy Desk Freigaben
        value_template: "{{ value_json.approvals }}"
        json_attributes:
          - tasks
          - held
          - waiting
          - timer
          - ai_failed
```

In `secrets.yaml` den vollständigen Header `Bearer <Token>` unter
`privacy_desk_status_header` ablegen. In einer Home-Assistant-Automation
bei einem Anstieg des Sensors über null eine Benachrichtigung ohne Falldaten
auslösen. Die Beispieladresse an die eigene TLS-Konfiguration anpassen.


## Datenschutzantworten mit fremder Ticket-ID

Beim Gmail-Postfachabruf werden neben den internen Referenzen und Antwort-Threads
auch typische Datenschutzbetreffe (einschließlich „Request ID“, „Your Privacy
Request“ und Portal-Eingangsbestätigungen) erkannt. Die Suche umfasst auch
die letzten 90 Tage, selbst wenn kein versendeter Vorgang vorliegt. Bereits
früher gelesene, aber nicht verknüpfte Nachrichten können einmalig wieder als
Hinweis erscheinen. Pro Lauf werden höchstens 50 neue Kandidaten verfolgt;
bei 200 offenen Kandidaten wartet die Suche auf deine Entscheidungen.

Unter **Posteingang → Noch nicht zugeordnet** und **Meine Aufgaben** wird der
Anbieter-Ticketcode, die Absenderdomain und der lesbare Betreff angezeigt.
Die lokale, angemeldete Textansicht (bis 12.000 Zeichen) behält Namen, Daten und
Ticketnummern; die separate KI-Fassung bleibt maskiert und auf 1.600 Zeichen
begrenzt. HTML, Tracking- und Bestätigungs-URLs werden nicht übernommen.
Über „Original in Gmail suchen“ kann man bewusst anhand des Ticketcodes im
Postfach suchen. Ein erneuter Abruf aktualisiert ältere, noch nicht zugeordnete
Nachrichten ohne erneute Fallaktionen. Historische bereits zugeordnete Auszüge ohne eindeutige Verbindung zum
Original bleiben als maskiert gekennzeichnet. Bei älteren, bereits als gelesen
markierten Datenschutzantworten werden erkannte Thread- und Fallreferenzen
innerhalb von 90 Tagen erneut berücksichtigt; fehlt der lesbare Inhalt,
erscheint die Antwort als zu bestätigende Zuordnung, ohne alte Fallaktionen
zu wiederholen. Bereits ausgeblendete Hinweise werden nicht neu geöffnet.
Über „Fehlende Antwort suchen“ kann der Nutzer nach einem ausgewählten
versendeten Vorgang und optional seinem Originalbetreff gezielt im Gmail-Postfach
suchen. Dies berücksichtigt ausdrücklich auch vorher ausgeblendete Hinweise,
aber nur bei passender Fallreferenz, Zuordnung oder Absenderdomain und Betreff;
es wird nichts versendet und kein Fall automatisch geändert.
Bei neuen Echtheits- oder Zuordnungszweifeln erscheint der Originaltext
ebenfalls als Hinweis statt als leerer Vorgang. Neue erfasste Nachrichten
sind unter ihrem lesbaren Betreff einzeln im Posteingang zu öffnen.
Nur wenn ein bereits bekannter Ticketcode eindeutig zu einem Vorgang gehört
und die Absenderdomain samt Gmail-DMARC-Prüfung übereinstimmt, darf die Antwort
ohne erneute Zuordnung weiterverarbeitet werden. Eine bloße Anbieterbezeichnung,
ein neuer Ticketcode oder ein externer Dienst genügt nicht. Prüfe bei unklarer
Zuordnung die Originalnachricht in Gmail und wähle den versendeten Vorgang.
Anklicken oder Bestätigen externer Portallinks bleibt manuell. Kein Original
wird in Gmail verändert und durch die Zuordnung wird nichts verschickt.
