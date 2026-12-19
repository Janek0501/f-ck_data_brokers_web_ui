# Upstream-Wartung

`main` ist der stabile Privacy-Desk-Zweig. Der ursprüngliche Quellcode wird aus
[gary23w/f-ck_data_brokers](https://github.com/gary23w/f-ck_data_brokers) integriert.
Der Workflow **Upstream sync check** vergleicht täglich die Commit-Historie,
ohne Upstream-Code auszuführen. Bei neuen Commits erzeugt beziehungsweise
aktualisiert er ein einzelnes Issue. Er führt keine automatischen Merges oder
CT-Updates aus. Der Workflow ist auch über Actions manuell startbar. Bei einem
Fork muss Actions für geplante Läufe aktiviert sein.

## Neue Version übernehmen

1. Einen separaten Integrationszweig von `main` erstellen. Den aktuellen
   Upstream-Stand als zweiten Elterncommit zusammenführen.
2. Insbesondere Katalog-Ausschlüsse, Datenminimierung, Mailfreigaben,
   verschlüsselte Speicherung und lokale KI prüfen. Keine echten
   personenbezogenen Daten oder Anmeldedaten im Test verwenden.
3. Pull Request öffnen; alle Tests (Linux, Windows, macOS, Lint, Paketbau und
   Web UI) müssen erfolgreich sein. Merge-Commit verwenden, damit die
   Upstream-Historie erhalten bleibt.
4. Erst danach im CT als root auf die **geprüfte** Commit-ID wechseln:

   ```bash
   FDB_BRANCH=main FDB_COMMIT=GEPRUEFTE_COMMIT_ID privacy-desk-update
   ```

   Bei einem Fehler siehe [Installation und Rückkehr](../README-PROXMOX.md).
   Die vorhandene Konfiguration und die verschlüsselten Daten bleiben beim
   normalen Update erhalten. Vorher Daten und Schlüssel geschützt sichern.

## Branchschutz

In GitHub unter Settings → Rules → Rulesets einen aktiven Branch-Ruleset
für `main` erstellen: Löschen und Force-Push blockieren, Pull Requests und
aktuelle erfolgreiche Statusprüfungen vorschreiben. Für ein Einzelprojekt
keine zusätzliche Fremdfreigabe erzwingen. Merge-Commits müssen zulässig
bleiben. Die Regeln gelten erst, nachdem sie in GitHub aktiv gespeichert
wurden.

## Nur beim Originalprojekt aktive Jobs

Die geerbten Jobs für die Veröffentlichung des Originalpakets auf PyPI, automatisches DNS-Feedback, direkte Brokerlisten-Pushs und der externe Codeberg-Spiegel laufen ausdrücklich nur im Upstream-Repository auf dessen `main`, nicht in diesem Fork. Das verhindert unnötige Veröffentlichungsversuche und direkte Pushs auf den geschützten Hauptzweig; die regulären CI-Tests und die monatlichen Prüfhinweise bleiben erhalten. Katalogänderungen werden hier über geprüfte Pull Requests übernommen. Es wird kein Deploy-Key benötigt.

