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
  if(document.querySelector("form")&&!confirm(t("Sprache wechseln? Nicht gespeicherte Änderungen gehen verloren.","Switch languages? Unsaved changes will be lost."))) return;
  const url=new URL(location.href);
  url.search="";
  try { localStorage.setItem("desk-language",next); }
  catch { url.searchParams.set("lang",next); }
  if(location.href===url.href) location.reload();
  else location.replace(url.href);
});
if(language==="en"){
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
  ["Eingaben prüfen. Zeit als HH:MM, Wochenlimit von 1 bis 20 und gültige Zeitzone verwenden.","Check input, time (HH:MM), weekly cap (1–20) and time zone."],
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
  ["Wochenlimit erreicht.","Weekly limit reached."],["Gerade erst gesendet. Bitte eine Minute warten.","Just sent. Wait one minute."],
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
  ["Ausgeschlossen","Excluded"],["Wieder aufgenommen","Included"],["Wochenlauf","Weekly run"],
  ["Löschung bestätigt","Erasure reported"],["Kein Eintrag","No record"],["Selbst nachgeprüft","Checked by you"],
  ["Wiedergefunden, Folgeentwurf erstellt","Found again, follow-up drafted"],["Antwortentwurf gespeichert","Reply draft saved"],
  ["Antwortfrist angepasst","Deadline adjusted"],["Manuell versendet","Sent manually"],["Antwort abwarten","Await reply"],
  ["Verlängerung vermerkt","Extension recorded"],["Versand ausgeschlossen","Delivery ruled out"]
]);
function systemText(text){
  if(language!=="en"||typeof text!=="string") return text;
  if(messages.has(text)) return messages.get(text);
  if(/^Gmail lehnt /.test(text)) return "Gmail rejected sign-in. Check app password and account permissions.";
  if(text.includes("konnte keine sichere Verbindung herstellen")) return "Secure connection failed. Check network and clock.";
  return text.replace("neue Broker","new brokers").replace("neue Antworten","new replies")
    .replace("neue Entwürfe","new drafts").replace("lokale Liste als Ersatz","local fallback")
    .replace("überfällig","overdue").replace("versendet","sent").replace("Antwort erfasst","Reply received").replace("Versand bestätigt","Delivery accepted");
}
