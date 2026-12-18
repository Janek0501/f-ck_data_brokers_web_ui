"use strict";

function profileEmails(){
  return [D.profile.email,...(D.profile.email2||"").split(",")].filter(Boolean).map(s=>s.trim().toLowerCase()).filter(Boolean);
}
function addressOptions(name,addresses,selected=[]){
  return addresses.map(a=>`<label class="toggle"><input type="checkbox" name="${name}" value="${esc(a)}" ${selected.includes(a)?"checked":""}><span>${esc(a)}</span></label>`).join("");
}
function sharedDetails(choice){
  return choice?`<small>${esc([choice.name,...choice.aliases].filter(Boolean).join(" · "))}</small>`:"";
}
let letterChoice;
function chooseLetter(b,r=null,previous=null){
  const extras=profileEmails().slice(1);
  letterChoice={b,r};
  dialog(b.name,line(t("An","To"),esc(b.email))+line(t("Von","From"),esc(D.profile.email))+
    note(t("Der Empfänger sieht immer die Absenderadresse. Zusätzliche Angaben können ihm erlauben, bisher getrennte Profile zu verbinden. Gib möglichst nur eine Adresse frei, die dieser Anbieter bereits kennt.",
      "The recipient always sees the sender. More details could let them connect previously separate profiles. Ideally select only one address they already know."),"alert")+
    `<form id="letter">
      <h3>${t("Nur für dieses Schreiben","Only for this letter")}</h3>
      ${D.profile.reply_only?note(t("Absender nur für Antworten. Wähle mindestens eine frühere Adresse.","Reply-only sender. Choose at least one previous address.")):""}
      ${addressOptions("alias",extras,previous?.aliases)}
      ${!extras.length?`<small>${t("Frühere Adressen kannst du im Profil ergänzen.","You can add former addresses in your profile.")}</small>`:""}
      ${toggle("include_name",t("Profilnamen mitteilen","Include profile name"),previous?.include_name,D.profile.name)}
      <small>${r?.sent?t("Die Ergänzung ersetzt den aktuellen Antwortentwurf. Sie wird erst nach zusätzlicher Sendefreigabe verschickt.","This supplement replaces the reply draft. Sending needs separate approval."):
        t("Ohne Auswahl wird nur die Absenderadresse zur Zuordnung verwendet.","With no selection, only the sender address is used for matching.")}</small>
      <button type="submit" class="primary">${t("Schreiben prüfen","Review letter")}</button>
    </form>`);
}
async function reviewLetter(form){
  const {b,r}=letterChoice;
  const data={key:b.key,recipient:b.email,aliases:new FormData(form).getAll("alias"),include_name:form.elements.include_name.checked};
  if(r) Object.assign(data,{ref:r.ref,revision:r.revision});
  if(D.profile.reply_only&&!data.aliases.length) throw Error(t("Bitte mindestens eine frühere Adresse auswählen.","Select at least one previous address."));
  if(r?.sent&&!data.aliases.length&&!data.include_name) throw Error(t("Wähle die Angaben für die Ergänzung aus.","Select details to include in your supplement."));
  const result=await api("brokers/letter",data);
  letterChoice={b,r,data,result};
  const label=result.automatic?t("Für Versandlauf freigeben","Approve for scheduled run"):t("Als Entwurf übernehmen","Save as draft");
  dialog(result.company,line(t("Von","From"),esc(result.from))+line(t("An","To"),esc(result.recipient))+
    line(t("Betreff","Subject"),esc(result.subject))+`<pre id="letter-body">${esc(result.body)}</pre>`+
    note(result.automatic?t("Bei aktivem Automatikversand kann dieser Brief im nächsten Versandlauf versendet werden. Vor dem Versand kannst du die Freigabe zurücknehmen.",
        "With automatic delivery on, this letter can go out during the next scheduled run. Revoke the approval before sending if needed."):
      t("Nur lokal speichern. Dieser Entwurf erfordert eine separate Sendefreigabe.","Save locally. This draft needs separate approval to send."))+
    btnRow(btn(t("Ändern","Edit"),"letter-back")+btn(label,"letter-confirm","","check","primary")));
}
async function confirmLetter(){
  const {data,result}=letterChoice;
  const saved=await api("brokers/letter",{...data,reserved:result.reserved,digest:result.digest,confirm:true});
  letterChoice=null;
  $("#modal").close();
  await reload();
  if(!result.automatic) await openCase(saved.ref);
  toast(result.automatic?t("Freigabe gespeichert. Der Versand folgt deinem Zeitplan.","Approval saved. Your delivery schedule applies."):t("Entwurf lokal gespeichert.","Draft saved locally."));
}

const manualKinds={
  new_broker:t("Neuer Datenbroker","New broker"),closed_source:t("Geschlossene Datenbank","Closed database"),
  disputed:t("Löschung zweifelhaft","Questionable erasure"),security:t("Verdacht auf Servervorfall","Possible server incident"),
  general:t("Eigene Aufgabe","Personal task")
};
function taskGuide(i){
  const instructions={
    wants_id:t("Im Vorgang findest du eine Rückfrage zur Identitätsprüfung. Bitte erst um eine Alternative ohne Ausweiskopie.","Use the case template to request a verification method that avoids sending ID."),
    wants_details:t("Prüfe, was wirklich fehlt. Frage nach dem Grund oder gib gezielt eine frühere Adresse frei.","Check what is missing. Request a reason or select a specific previous address."),
    use_form:t("Prüfe den offiziellen Formularweg oder nutze die Rückfrage im Vorgang.","Check the official form or use the reply template in the case."),
    form:t("Öffne das offizielle Formular, prüfe die Pflichtfelder und vermerke erst danach den Versand.","Check required fields in the official form. Record submission only once you have sent it."),
    captcha:t("Öffne die offizielle Website selbst und löse das CAPTCHA. Alternativ kannst du um Bearbeitung per E-Mail bitten.","Open the official website yourself and complete the CAPTCHA, or ask for email processing."),
    retention:t("Frage nach Rechtsgrundlage, Datenarten und Löschdatum. Die Vorlage ist vorbereitet. Trage eine bestätigte Frist im Vorgang ein.","Use the template to ask for legal grounds, retained data and erasure date. Record a confirmed deadline in the case."),
    pending:t("Vergleiche die Message-ID mit Gmail unter „Gesendet“. Erst danach den Versandstatus entscheiden.","Compare the message ID with Gmail Sent before confirming delivery."),
    disputed:t("Vergleiche die Bestätigung mit der ursprünglichen Quelle. Bei erneutem Fund im Vorgang „Wiedergefunden“ wählen.","Compare the confirmation with the original source. Choose “Found again” in the case if appropriate."),
    recheck:t("Kontrolliere die ursprüngliche Quelle. Bestätige deine Prüfung oder erstelle bei einem Treffer einen Folgeentwurf.","Check the original source and record your review, or create a follow-up draft for a new finding."),
    overdue:t("Prüfe Postfach, Frist und bisherige Erinnerung. Entscheide über eine Rückfrage oder passe die Frist an.","Check the inbox, deadline and any prior reminder. Decide whether to follow up or adjust the deadline."),
    draft:t("Prüfe Empfänger und Brief. Ergänze bei Bedarf frühere Adressen vor der Einzelfreigabe.","Review the recipient and letter. Add previous addresses if needed before approving individually."),
    supplement:t("Prüfe die ausgewählten Angaben vor der separaten Sendefreigabe.","Check the selected details before approving delivery separately."),
    refused:t("Prüfe die Begründung und nutze bei Bedarf die vorbereitete Rückfrage.","Review the reason and use the prepared reply if appropriate."),
    bounced:t("Suche den Datenschutzkontakt auf der offiziellen Seite. Prüfe den Empfänger vor einem weiteren Versuch.","Find the official privacy contact. Verify the address before trying again."),
    click_link:t("Öffne die offizielle Website unabhängig von Links in der Nachricht und prüfe dort die Anfrage.","Visit the official site independently of email links to check the request."),
    extension:t("Prüfe die Begründung und trage die bestätigte Frist ein.","Check the reason and enter the confirmed deadline."),
    incomplete:t("Öffne die Prüfungen, kontrolliere die betroffene Quelle und ihren nächsten Versuch.","Open exposure checks and review the affected source and next attempt."),
    forms:t("Prüfe die passenden Formulare. Du entscheidest selbst, ob du sie abschickst.","Review relevant forms. You decide whether to submit them."),
    closed_source:t("Prüfe dein Kundenkonto oder frage beim offiziellen Datenschutzkontakt nach. Halte die Antwort im zugehörigen Vorgang fest.","Check your account or contact the official privacy team. Record their response in the relevant case."),
    security:t("Bei Verdacht keine Geheimnisse hier eingeben. Isoliere den Server und prüfe Zugänge und Sicherungen von einem vertrauenswürdigen Gerät aus.","Do not enter secrets here. Isolate the server and review credentials and backups from a trusted device."),
    new_broker:t("Prüfe den Betreiber und die Datenschutzadresse auf seiner offiziellen Website. Füge nur einen bestätigten Kontakt hinzu.","Verify the official operator and privacy address before adding the contact."),
    general:t("Bearbeite die Aufgabe selbst. Erledigen entfernt nur diesen lokalen Eintrag.","Handle this task yourself. Completing it removes this local note only.")
  };
  if(i.source==="mail") return t("Prüfe die erkannte Datenschutzantwort und ordne sie dem passenden Vorgang zu.","Review the discovered privacy reply and match it to the correct case.");
  if(i.source==="finding") return i.kind==="account"?t("HIBP führt diese Adresse beim genannten Vorfall. Prüfe das betroffene Konto beim Dienst.","HIBP lists this address in the incident. Check your account with the provider."):
    t("Prüfe die Quelle und lege den Hinweis anschließend als geprüft ab.","Review the source, then mark the finding as reviewed.");
  if(i.source==="catalog"&&i.kind==="manual") return instructions.new_broker;
  return instructions[i.kind]||t("Prüfe die Originalnachricht, den Verlauf und die nächste Aktion im Vorgang.","Review the original message, history and next action in this case.");
}
function taskTitle(i){
  const titles={unmatched:t("Antwort zuordnen","Match reply"),pending:t("Versand unklar","Delivery uncertain"),recheck:t("Nachkontrolle","Recheck"),overdue:t("Frist prüfen","Review deadline"),
    supplement:t("Ergänzung prüfen","Review supplement"),captcha:"CAPTCHA",account:t("Adress-Treffer","Address match"),
    incomplete:t("Prüfung unvollständig","Incomplete check"),manual:t("Hinweis","Finding"),notice:t("HIBP-Mail","HIBP email"),
    contact:t("Bekannte Domain","Known domain"),breach:t("Leck beim Dienst","Service breach"),web:"Google Alerts"};
  return (i.source==="catalog"?groups[i.kind]:titles[i.kind]||manualKinds[i.kind]||words[i.kind])||t("Prüfen","Review");
}
function taskEntry(i){
  const checks={catalog:t("Öffentliche Leckliste","Public breach catalog"),alerts:t("Warnmails","Alert emails"),contacts:t("Posteingang","Inbox"),accounts:t("Eigene Adressen","My addresses")};
  const label=i.title||checks[i.check]||(i.total?fmt(i.total)+t(" Kontakte"," contacts"):taskTitle(i));
  const meta=[i.ref,i.account,i.due?t("Frist oder Nachprüfung · ","Deadline or recheck · ")+date(i.due):date(i.at),
    i.until?t("Zurück bis ","Deferred until ")+date(i.until):""].filter(x=>x&&x!=="–");
  let next="";
  if(i.source==="case") next=btn(i.kind==="form"?t("Formular bearbeiten","Process form"):t("Vorgang öffnen","Open case"),"case",i.ref,"right","primary")+
    (i.kind==="pending"?"":btn(t("Beenden","Stop case"),"stop-case",i.ref,"","warn"));
  if(i.source==="mail") next=btn(t("Antwort prüfen","Review reply"),"unmatched",i.mail,"inbox","primary");
  if(i.source==="finding") next=btn(t("Hinweis öffnen","Open finding"),"show-finding",i.finding,"monitor");
  if(i.source==="monitor") next=btn(routes.monitor,"go","monitor","monitor");
  if(i.source==="catalog") next=i.kind==="forms"?formButton():btn(routes.brokers,"go","brokers/"+i.kind,"brokers");
  if(i.source==="note"){
    if(i.kind==="new_broker") next=btn(toolNames.fdb_add_broker,"tool","fdb_add_broker");
    if(["closed_source","disputed"].includes(i.kind)) next=btn(routes.requests,"go","requests");
    if(i.kind==="security"&&D.schedule.enabled) next=btn(t("Automatik pausieren","Pause automation"),"pause","","pause","warn");
    next+=btn(t("Erledigen","Complete"),"task-remove",i.id,"check");
  }
  if(i.priority) next+=btn(i.until?t("Jetzt anzeigen","Show now"):t(`${D.schedule.defer_days} Tage zurückstellen`,`Defer ${D.schedule.defer_days} days`),i.until?"task-restore":"task-defer",i.id,"","flat");
  return `<div class="finding"><div class="row"><strong>${esc(label)}</strong>${pill(taskTitle(i),i.priority<=1?"amber":"")}</div>
    <small>${esc(meta.join(" · "))}</small><p>${esc(taskGuide(i))}</p>${btnRow(next)}</div>`;
}
function tasksPage(){
  const {items,active}=D.tasks, later=items.filter(i=>i.until);
  const tabs=[["",t("Alle","All")],["case",t("Vorgänge","Cases")],["mail",t("Postfach","Inbox")],["finding",t("Hinweise","Findings")],["monitor",t("Prüffehler","Check failures")],
    ["catalog",t("Kontakte","Contacts")],["note",t("Eigene","Personal")]];
  const rows=items.filter(i=>!i.until&&(!filter||i.source===filter));
  const forms=rows.filter(i=>i.kind==="form"&&i.source==="case");
  const others=rows.filter(i=>i.kind!=="form"||i.source!=="case");
  const group=forms.length?`<details><summary>${t("Vorbereitete Formulare","Prepared forms")} · ${fmt(forms.length)}</summary>${forms.map(taskEntry).join("")}</details>`:"";
  const controls=tabs.filter(([key])=>!key||key===filter||items.some(i=>!i.until&&i.source===key)).map(([key,title])=>btn(title+" · "+fmt(items.filter(i=>!i.until&&(!key||i.source===key)).length),"task-filter",key,"",key===filter?"primary":"flat")).join("");
  return heading(routes.tasks,t("Zurückstellen blendet eine Aufgabe vorübergehend aus. Beenden stoppt den Vorgang.","Defer hides a task temporarily. Stop ends the case."),formButton())+
    `<div class="columns"><div class="stack">${card(t("Jetzt bearbeiten","To do"),btnRow(controls)+group+(rows.length?others.map(taskEntry).join(""):empty(t("Hier ist gerade alles erledigt.","Nothing to do here."))),pill(fmt(active),active?"amber":"green"))}
      <details><summary>${t("Zurückgestellt","Deferred")} (${later.length})</summary>${later.map(taskEntry).join("")}</details></div>
      <div class="stack">${card(t("Selbst vormerken","Add a task"),`<form id="own-task">
        ${select("kind",t("Thema","Topic"),Object.entries(manualKinds),"general")}
        ${field("title",t("Kurztitel ohne vertrauliche Angaben","Short title without sensitive details"),"","text",'required autocomplete="off" maxlength="140"')}
        <button type="submit">${t("Aufgabe hinzufügen","Add task")}</button></form>`)}
      ${note(t("Fristen laufen beim Zurückstellen weiter. Neue Antworten können eine Aufgabe früher zurückholen.","Deadlines still apply to deferred tasks. New replies may bring a task back sooner."),"time")}
      </div></div>`;
}
async function ownTask(form){
  await api("tasks",{action:"add",...Object.fromEntries(new FormData(form))});
  filter="";await reload();
}
async function changeTask(action,id){
  if(action==="remove"&&!confirm(t("Diese eigene Aufgabe aus der Liste entfernen?","Remove this personal task from the list?"))) return;
  await api("tasks",{action,id});await reload();
}
