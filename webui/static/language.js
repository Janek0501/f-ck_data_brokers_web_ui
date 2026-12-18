"use strict";

// Only a two-letter UI preference is kept by the browser. No third-party translations.
const language = (() => {
  const query = new URLSearchParams(location.search).get("lang");
  if (["en","de"].includes(query)) return query;
  try { return localStorage.getItem("desk-language")==="en"?"en":"de"; }
  catch { return "de"; }
})();
const locale=language==="en"?"en-GB":"de-DE";
const t=(de,en)=>language==="en"?en:de;
document.documentElement.lang=language;
const langButton=document.getElementById("language");
langButton.textContent=t("EN","DE");
langButton.addEventListener("click",()=>{
  const next=t("en","de");
  if([...document.querySelectorAll("form:not(#login-form)")].some(form=>form.getClientRects().length>0)&&!confirm(t("Sprache wechseln? Nicht gespeicherte Änderungen gehen verloren.","Switch languages? Unsaved changes will be lost."))) return;
  const url=new URL(location.href);
  url.search="";
  try { localStorage.setItem("desk-language",next); }
  catch { url.searchParams.set("lang",next); }
  if(location.href===url.href) location.reload();
  else location.replace(url.href);
});
if(language==="en" && document.getElementById("page")){
  document.getElementById("page").textContent="Loading local data …";
  document.getElementById("section").textContent="Overview";
  for(const [id,title] of Object.entries({menu:"Open menu",nav:"Main navigation",reload:"Refresh",close:"Close dialog"})){
    document.getElementById(id).setAttribute("aria-label", title);
    if(id==="reload") document.getElementById(id).title=title;
  }
}
const englishRules={
  5:"Purpose limitation and data minimisation. Use only what is necessary.",
  12:"Respond without undue delay, generally within a month of receipt. Up to two additional months may be justified by complexity or number of requests. Explain delays in the first month. Provide reasons and remedies if taking no action. Reasonable doubts about identity may justify requests for necessary additional information.",
  15:"Access and data copy rights are subject to the rights and freedoms of others.",
  16:"Correct inaccurate data and complete incomplete data where applicable.",
  17:"A ground for erasure must apply. Exceptions include legal duties and legal claims.",
  18:"Processing can be restricted in specified circumstances such as an accuracy dispute.",
  19:"Notify recipients of corrections, erasure or restriction unless impossible or disproportionate. Identify recipients on request.",
  21:"Objections under paragraph 1 require individual grounds and consideration of competing interests. You can object to direct marketing and related profiling without giving reasons.",
  77:"You may lodge a complaint with a supervisory authority, including where you live or work or where the alleged violation occurred."
};
const messages = new Map([
  ["Aktuelles Passwort falsch.","Incorrect current password."],
  ["Zu viele Anmeldeversuche. Bitte eine Minute warten.","Too many attempts. Wait one minute."],
  ["Anmeldedaten prüfen. Neues Passwort: 8–128 Zeichen.","Check credentials. New password: 8–128 characters."],
  ["Passwortänderung nur in einer angemeldeten Sitzung.","Sign in to change the password."],
  ["KI-Datenstrom vorzeitig beendet. Dienst und RAM-Limit prüfen.","AI stream ended early. Check service and memory cap."],
  ["Ollama meldet einen Modellfehler. Dienst und RAM-Limit prüfen.","Ollama reported a model error. Check service and memory cap."],
  ["KI-Antwort überschreitet das Größenlimit.","AI response exceeds the size limit."],
  ["KI meldet HTTP 404. Modell und Schnittstellentyp prüfen.","AI returned HTTP 404. Check model and API type."],
  ["KI-Serverfehler. Dienstprotokoll und RAM-Limit prüfen.","AI server error. Check service logs and memory cap."],
  ["Zeitlimit bei der KI-Antwort erreicht. Laufzeit erhöhen oder kleineres Modell testen.","AI response timed out. Increase timeout or try a smaller model."],
  ["KI-Modellliste nach 8 Sekunden nicht verfügbar. Serverlast prüfen.","AI model list unavailable after 8 seconds. Check server load."],
  ["KI-Verbindung abgelehnt. Dienst, Adresse und Port prüfen.","AI connection refused. Check service, host and port."],
  ["KI-TLS-Verbindung fehlgeschlagen. Zertifikat und Protokoll prüfen.","AI TLS connection failed. Check certificate and protocol."],
  ["KI-Server liefert kein gültiges JSON. Anbieter und Schnittstelle prüfen.","Invalid JSON from AI server. Check provider and API type."],
  ["KI-Server nicht erreichbar. Netzwerk und Protokoll prüfen.","AI server unreachable. Check network and protocol."],
  ["Für die Ausweichwahl zwei installierte Katalogmodelle und aktive Lastprüfung verwenden.","Select two installed catalog models and enable resource checks for fallback."],
  ["Keines der freigegebenen Modelle hat ausreichend Ressourcen.","Insufficient resources for either approved model."],
  ["Ollama-Dienstlimit zu niedrig. Kleineres Modell oder höheres Limit wählen.","The Ollama service cap is too low. Choose a smaller model or raise the cap."],
  ["KI-Nachtbetrieb wartet auf 00:00 Uhr.","Night mode waits until midnight."],
  ["Ausweis im Formular verlangt","Form requested ID"],
  ["Formular erneut geöffnet","Form reopened"],
  ["Bis zu 20 weitere gültige Adressen ohne die Absenderadresse eintragen.", "Enter up to 20 valid additional addresses, excluding the sender."],
  ["Vor dem Entfernen des Schlüssels alle Adressen abwählen.", "Deselect all addresses before removing the key."],
  ["Für den persönlichen Abgleich ist ein HIBP-Schlüssel mit K-Anonymität nötig.", "A HIBP key supporting k-anonymity is required for address checks."],
  ["Bitte den Abgleich eigener Adressen per Hash-Präfix bestätigen.", "Confirm hash prefix checks for your own addresses."],
  ["HIBP-Limit erreicht. Bitte den nächsten Prüfzeitpunkt abwarten.", "HIBP rate limit reached. Wait until the next check is due."],
  ["Ungültiger HIBP-API-Schlüssel. Bitte den Schlüssel im HIBP-Konto prüfen.", "Invalid HIBP API key. Check your key in your HIBP account."],
  ["Kurztitel prüfen. Maximal 200 eigene Aufgaben.", "Check the title. Up to 200 personal tasks are allowed."],
  ["Aufgabe inzwischen geändert. Bitte neu laden.", "This task has changed. Please reload."],
  ["Bitte die Aufgabe am zugehörigen Vorgang bearbeiten.", "Handle this task in the linked case."],
  ["Daten oder Einstellungen geändert. Bitte Vorschau neu öffnen.", "Data or settings have changed. Reopen the preview."],
  ["Nur eigene, im Profil gespeicherte Adressen und den geprüften Profilnamen auswählen.", "Select only your own saved addresses and verified profile name."],
  ["Schreiben vorbereitet", "Letter prepared"],
  ["Bitte die geschützte Vorgangsansicht verwenden.", "Use the protected case view."],
  ["Unbekannte Aktion", "Unknown action"],
  ["Versand erfordert eine ausdrückliche Bestätigung.", "Delivery requires explicit confirmation."],
  ["Versand bitte einzeln am Vorgang freigeben oder den Standardlauf verwenden.", "Approve delivery in the individual case or use a standard run."],
  ["Seite nicht gefunden", "Page not found"],
  ["Anfrage nicht gefunden.", "Request not found."],
  ["Bitte einen gültigen Rechtsraum auswählen.", "Select a valid jurisdiction."],
  ["Bitte eine gültige Antwortkategorie auswählen.", "Choose a valid reply category."],
  ["Nur die veröffentlichte Formularseite kann nach Bestätigung geprüft werden.", "Only the published form can be checked after confirmation."],
  ["Zuerst den unklaren Versandstatus im betroffenen Vorgang prüfen.", "Resolve uncertain delivery in the affected case first."],
  ["Bitte Profil im Einrichtungsassistenten bearbeiten.", "Edit your profile in the setup wizard."],
  ["Unbekannter Broker.", "Unknown broker."],
  ["Zweitmeinung nur für einen einzelnen Vorgang verfügbar.", "A second opinion requires a single case."],
  ["Die Anzahl muss eine positive ganze Zahl sein.", "The number must be a positive integer."],
  ["Zuerst den Versand der Anfrage bestätigen.", "Confirm initial delivery first."],
  ["Bitte zuerst unklaren Versand klären.", "Resolve uncertain delivery first."],
  ["Zuerst im Gmail-Ordner „Gesendet“ nachsehen.", "Check Sent in Gmail first."],
  ["Kein ausstehender Versand.", "No delivery pending."],
  ["Die Anzahl muss eine ganze Zahl sein.", "The number must be an integer."],
  ["Antworttext und offene Anfrage erforderlich.", "An open request and a reply are required."],
  ["Datum ab Versandtag wählen.", "Choose a date on or after the sending date."],
  ["Dieser Vorgang hat bereits eine Folgeanfrage.", "This case already has a follow-up."],
  ["Aktion für diese Anfrage nicht möglich.", "Action unavailable for this request."],
  ["Es gibt bereits einen offenen Vorgang.", "Another case is already open."],
  ["Liste unverändert. Zuerst unklaren Versand klären.", "Catalog unchanged. Resolve uncertain delivery first."],
  ["Zuerst das Datenschutzprofil speichern.", "Save your privacy profile first."],
  ["Automatischer Versand braucht ein EU-Profil mit nutzbarer Absenderadresse und Postfachprüfung.", "Automatic delivery requires an EU profile, a usable sender address and inbox checks."],
  ["Bitte zuerst das Profil einrichten.", "Set up your profile first."],
  ["Den manuellen Lauf mit Standardversand bitte bestätigen.", "Confirm the manual run with standard delivery."],
  ["Aufgabe unbekannt.", "Unknown task."],
  ["Diese Anfrage wurde bereits verschickt.", "This message has already been sent."],
  ["Unbekanntes Referenzformat. Bitte manuell prüfen.", "Unknown reference format. Review manually."],
  ["Freie Antworten sind gesperrt. Unveränderte Textvorlage verwenden.", "Custom replies are blocked. Use an unchanged template."],
  ["SMTP hat die Nachricht abgelehnt. Später erneut prüfen.", "SMTP rejected the message. Check again later."],
  ["Unbekannte Konfigurationsversion. Bitte Installation prüfen.", "Unknown configuration version. Check installation."],
  ["Schlüssel fehlt. Bitte CT-Konfiguration wiederherstellen.", "Missing encryption key. Restore the container configuration."],
  ["Ungültiger Schlüssel. Datensicherung prüfen.", "Invalid key. Check your backup."],
  ["Unverschlüsselte Daten nach der Migration. Wiederherstellung prüfen.", "Unencrypted data detected. Check the migration or restore."],
  ["Datei verwechselt. Wiederherstellung prüfen.", "File type mismatch. Check the restore."],
  ["Alten Postausgang vor der Migration prüfen.", "Check the old outbox before migration."],
  ["Leere Konfiguration. Bitte Sicherung prüfen.", "Empty configuration. Check your backup."],
  ["App-Passwort nicht lesbar. Schlüssel prüfen oder Zugang neu einrichten.", "Cannot read app password. Check the key or reconnect Gmail."],
  ["Ein Lauf ist aktiv oder die Dateisperre ist nicht verfügbar.", "Another task is running or the file lock is unavailable."],
  ["Zweiten Modellserver und Modell in der Dienstkonfiguration prüfen.", "Check the second server and model in the service configuration."],
  ["Für die Zweitmeinung HTTPS mit gültigem Zertifikat oder lokalen Tunnel verwenden.", "Use HTTPS with a valid certificate or a local tunnel for the second opinion."],
  ["Zugang zum zweiten Modellserver prüfen.", "Check access to the second model server."],
  ["Keine Modellliste zurückgegeben. Anbieter prüfen.", "No models returned. Check provider."],
  ["Automatische Textauszüge setzen die Vorprüfung auf demselben Gerät voraus.", "Automatic excerpts require review on this device."],
  ["KI-Antwort zu lang. Kürzeren Auszug oder größeren Kontext verwenden.", "The AI reply is too long. Use a smaller excerpt or a larger context."],
  ["Lokale IP oder localhost mit Port 11434, 1234, 8000, 8080 oder 13305 eingeben. Keine Zugangsdaten oder weiteren Pfade.", "Use a local IP or localhost with port 11434, 1234, 8000, 8080 or 13305. Do not include credentials or additional paths."],
  ["Die lokalen Rechtsnotizen decken nur die DSGVO ab.", "Local legal notes cover the GDPR only."],
  ["Modellantwort verworfen. Ein JSON-fähiges lokales Chatmodell verwenden.", "Model response discarded. Select a local chat model with JSON support."],
  ["Eine KI-Prüfung oder ein Download läuft bereits.", "An AI review or a download is already running."],
  ["Nur Modelle aus der lokalen Auswahlliste können geladen werden.", "Only local catalog models can be downloaded."],
  ["Zu wenig Speicherplatz für Download und Reserve.", "Insufficient disk space for the download and reserve."],
  ["Ein Download läuft bereits.", "A download is already running."],
  ["Ungültige GitHub-Quelle. CT-Installation prüfen.", "Invalid GitHub source. Check the container installation."],
  ["Keine CT-Versionsinformation vorhanden. Installer im CT verwenden.", "Missing container version information. Use the installer in the container."],
  ["GitHub ist nicht erreichbar oder das Abfragelimit wurde erreicht.", "GitHub is unreachable or the request limit has been reached."],
  ["Vorschlag mit maskiertem Auszug", "Suggestion with masked excerpt"],
  ["Vorschlag aus Status und Kategorie", "Suggestion based on status and category"],
  ["Lokale KI", "Local AI"],
  ["Quelle nicht erreichbar. Liste beibehalten.", "Source unavailable. Catalog unchanged."],
  ["Aktion fehlgeschlagen. Eingaben und Systemstatus prüfen.", "Action failed. Check your input and system health."],
  ["Download fehlgeschlagen. Ollama, Internet und freien Speicher prüfen.", "Download failed. Check Ollama, internet access and free space."],
  ["Eingaben prüfen. Zeit als HH:MM, positive Anzahl und gültige Zeitzone verwenden.","Check input, time (HH:MM), positive count and time zone."],
  ["Vorgang gesperrt. Bitte Datenbestand und laufende Aufgaben prüfen.","Operation blocked. Check storage and running tasks."],
  ["Nein","No"],["Ja","Yes"],["Nicht wieder aufnehmen","Keep excluded"],["Wieder aufnehmen","Include again"],
  ["Ja, vorher Postfach prüfen","Yes, check inbox first"],["Nur Status anzeigen","Show status only"],
  ["Ja, einschließen","Yes, include"],["Nein, ausschließen","No, exclude"],
  ["Minimierter Standardbrief erstellt","Minimal standard letter prepared"],
  ["Versand gesperrt. Postfachprüfung fehlgeschlagen.","Delivery blocked. Inbox check failed."],
  ["Postfach nicht gelesen. Gmail-Zugang und Netzwerk prüfen.","Cannot read inbox. Check Gmail access and network."],
  ["Lauf unterbrochen. Versandstatus und Verbindung prüfen.","Run interrupted. Check delivery status and connection."],
  ["Vorgang nicht für eine Folgeanfrage geeignet.","This case is not eligible for a follow-up."],
  ["Datenschutz-Check","Exposure check"],["Abgleich abgeschlossen","Check complete"],
  ["Quelle nicht vollständig geprüft. Zugang, Speicher und Verbindung prüfen.","Incomplete check. Check credentials, storage and connectivity."],
  ["Nur Domainnamen wie example.org eingeben, keine URLs, Namen oder E-Mail-Adressen.","Enter domains such as example.org. No URLs, names or email addresses."],
  ["Mindestens eine Domain für den lokalen Abgleich angeben.","Enter at least one domain for local matching."],
  ["Fundliste voll. Bitte abgeschlossene Hinweise prüfen und bereinigen.","Findings list is full. Review and clear old entries."],
  ["Hinweis nicht gefunden.","Finding not found."],
  ["PVE-Messdatei fehlt. Nur-Lese-Mount und Hostdienst prüfen.","PVE metrics file missing. Check the read-only mount and host service."],
  ["PVE-Messdatei nicht lesbar oder ungültig.","PVE metrics file unreadable or invalid."],
  ["PVE-Messung veraltet oder Uhrzeit abweichend. Hostdienst prüfen.","Stale metrics or clock mismatch. Check the host service."],
  ["Lokale Linux-Messung nicht verfügbar.","Local Linux metrics unavailable."],
  ["Zu wenig RAM in der lokalen Umgebung.","Insufficient local RAM."],["Lokale CPU-Auslastung zu hoch.","Local CPU usage too high."],
  ["Zu wenig RAM auf dem PVE-Host.","Insufficient RAM on the PVE host."],["CPU-Auslastung des PVE-Hosts zu hoch.","PVE host CPU usage too high."],
  ["Gmail einrichten und Profiladresse abgleichen. Catch-all bleibt manuell.","Set up Gmail and check that the address matches the profile. Catch-all requires manual operation."],
  ["Gmail und Profil müssen dieselbe Gmail-Adresse ohne Catch-all verwenden.","Use the same Gmail address in the profile and mail settings without catch-all."],
  ["Google-App-Passwort mit 16 Zeichen eingeben. Leerzeichen werden entfernt.","Enter a 16-character Google app password. Spaces will be removed."],
  ["Bitte zuerst Gmail erfolgreich testen.","Test Gmail first."],["Gmail-Posteingang nicht erreichbar.","Cannot reach Gmail inbox."],
  ["Name, E-Mail-Adressen und Domain prüfen. Bei reiner Antwortadresse ist eine andere Suchadresse erforderlich.","Check your profile, addresses and domain. Reply-only mode requires another address."],
  ["Erst die Automatik pausieren und unklaren Versand klären.","Pause automation and resolve uncertain delivery first."],
  ["Ungültige Eingaben. Bitte Felder und Grenzwerte prüfen.","Invalid input. Check fields and limits."],
  ["Eingaben und aktuellen Vorgang prüfen.","Check your input and the current case."],
  ["Empfänger geändert. Liste aktualisieren.","Recipient changed. Refresh the list."],
  ["Empfänger nicht für die Automatik geeignet.","Recipient not eligible for automation."],
  ["Empfänger oder Status ungeeignet. Bitte den Vorgang manuell prüfen.","Check the recipient and case status manually."],
  ["Anfrage inzwischen geändert. Bitte erneut öffnen.","The case has changed. Open it again."],
  ["Bitte die Entscheidung bestätigen.","Please confirm the decision."],
  ["Versandlimit erreicht.","Sending limit reached."],["Gerade erst gesendet. Bitte eine Minute warten.","Just sent. Wait one minute."],
  ["Bitte den aktuellen Antworttext separat speichern und erneut prüfen.","Save the current reply separately and check it again."],
  ["Mögliche private Angaben oder Platzhalter im Text. Vor dem Versand entfernen.","Remove possible personal details and placeholders before sending."],
  ["Dieses Schreiben enthält zusätzliche Daten oder betrifft ein Konto. Bitte manuell prüfen.","This letter contains additional details or concerns an account. Review it manually."],
  ["Versandstatus unklar. Gesendet-Ordner prüfen und den Fall manuell klären.","Delivery uncertain. Check Sent and resolve the case manually."],
  ["Gmail-Versand unterbrochen. Status im Vorgang prüfen.","Gmail delivery interrupted. Check the case."],
  ["Adresse abgelehnt. Bitte Empfänger prüfen.","Address rejected. Check recipient."],
  ["Ein Vorgang läuft bereits. Bitte einen Moment warten.","Another task is running. Please wait."],
  ["Daten oder Einstellungen geändert. Bitte Vorschau neu öffnen.","Data or settings changed. Reopen preview."],
  ["Daten oder Schlüssel ungültig. Automatik gesperrt.","Data or key invalid. Automation blocked."],
  ["Konfiguration beschädigt. Bitte Sicherung prüfen. Versand bleibt gesperrt.","Damaged configuration. Verify backup. Sending is blocked."],
  ["Lokale KI zuerst unter Einstellungen aktivieren.","Enable local AI in Settings first."],
  ["Bitte ein verfügbares lokales Modell auswählen.","Choose an available local model."],
  ["Keine gültige Antwort der lokalen KI. Adresse, Port und Laufzeit prüfen.","No valid local AI response. Check address, port and runtime."],
  ["Lokale KI antwortet nicht erfolgreich. Schnittstelle und Modell prüfen.","Local AI request failed. Check interface and model."],
  ["Keine offenen DSGVO-Fälle vorhanden.","No open GDPR cases."],
  ["Zeitplan","Schedule"],["Automatik aktiviert","Automation enabled"],["Automatik pausiert","Automation paused"],
  ["Fristen","Deadlines"],["Profil","Profile"],["Datenschutzprofil gespeichert","Privacy profile saved"],
  ["Entscheidung","Decision"],["Versand","Delivery"],["Posteingang","Inbox"],["Brokerliste","Broker catalog"],
  ["Erstanfrage","Initial request"],["Erinnerung","Reminder"],["Freigegebene Antwort","Approved reply"],
  ["Freigabe zurückgenommen","Approval revoked"],["Empfänger freigegeben","Recipient approved"],
  ["Vorgang beendet","Case stopped"],["Zur Prüfung wieder geöffnet","Reopened for review"],
  ["Ausgeschlossen","Excluded"],["Wieder aufgenommen","Included"],["Wochenlauf","Weekly run"],["Neue Anfragen","New requests"],["Lokale Liste verwendet","Used local catalog"],
  ["Löschung bestätigt","Erasure reported"],["Kein Eintrag","No record"],["Selbst nachgeprüft","Checked by you"],
  ["Wiedergefunden, Folgeentwurf erstellt","Found again, follow-up drafted"],["Antwortentwurf gespeichert","Reply draft saved"],
  ["Antwortfrist angepasst","Deadline adjusted"],["Manuell versendet","Sent manually"],["Antwort abwarten","Await reply"],
  ["Verlängerung vermerkt","Extension recorded"],["Versand ausgeschlossen","Delivery ruled out"]
]);
function systemText(text){
  if(language!=="en"||typeof text!=="string") return text;
  if(messages.has(text)) return messages.get(text);
  if(text.startsWith("Bitte Pflichtfelder")) return "Complete the required fields.";
  if(text.startsWith("Ungültiger oder zu langer")) return "Invalid input or field too long.";
  if(/^Gmail lehnt /.test(text)) return "Gmail rejected sign-in. Check app password and account permissions.";
  if(text.includes("konnte keine sichere Verbindung herstellen")) return "Secure connection failed. Check network and clock.";
  return text.replace("neue Broker","new brokers").replace("neue Antworten","new replies")
    .replace("neue Entwürfe","new drafts").replace("lokale Liste als Ersatz","local fallback")
    .replace("überfällig","overdue").replace("versendet","sent").replace("Antwort erfasst","Reply received").replace("Versand bestätigt","Delivery accepted");
}
