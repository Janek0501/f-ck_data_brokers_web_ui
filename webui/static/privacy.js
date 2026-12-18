"use strict";

const groups={
  available:t("Für E-Mail verfügbar","Available for email"),
  approved:t("Freigegeben","Approved"),
  forms:t("Nur Formular","Form only"),
  manual:t("Kontakt prüfen","Check contact"),
  started:t("Vorgang vorhanden","Case started"),
  region:t("Deutschlandbezug nicht belegt","German market not verified"),
  credit:t("Auskunftei – individuelle Auskunft","Credit agency – individual access"),
  tracking:t("Werbetracking – individuelle Rechte","Advertising tracking – individual rights"),
  excluded:t("Ausgeschlossen","Excluded"),
  platform:t("Plattformen","Platforms")
};
let watch;
function scopeNote(s){
  if(!s.send_automatically) return t("Nur Entwürfe","Drafts only");
  return s.scope==="approved"?t("Nur freigegebene Empfänger","Approved recipients only"):t("Alle geeigneten Listenkontakte","All eligible catalog contacts");
}
function coverageCard(){
  const p=D.progress, urgent=p.recheck+p.new_findings;
  return card(t("Schutz im Überblick","Privacy overview"),
    line(t("Versandbereich","Recipients"),esc(scopeNote(D.schedule)))+
    (D.schedule.send_automatically&&D.schedule.scope==="approved"&&!p.ready&&p.channels.available?
      note(t("Keine neue Adresse freigegeben. ","No new address approved. ")+btn(t("Empfänger auswählen","Choose recipients"),"go","brokers/available","","flat")):"")+
    line(t("Neue Empfänger verfügbar","New eligible recipients"),fmt(p.ready))+
    line(t("Nachkontrollen fällig","Rechecks due"),fmt(p.recheck))+
    line(t("Offene Fundhinweise","Open findings"),fmt(p.new_findings))+
    btnRow(btn(t("Fortschritt ansehen","View progress"),"go","progress","progress")+
      btn(t("Online-Check","Exposure checks"),"go","monitor","monitor")),
    urgent?pill(fmt(urgent)+" "+t("offen","open"),"amber"):"");
}
function deliveryPreview(){
  if(!D.schedule.send_automatically) return "";
  const rows=D.delivery_preview;
  return card(t("Versandvorschau","Delivery preview"),
    "<p>"+t("Diese Adressen kämen bei einem Lauf jetzt infrage. Das aktuelle Versandlimit ist berücksichtigt. Antworten, Listenänderungen oder ein neuer Zeitraum können die Auswahl ändern.","These recipients would be eligible now, within the sending limit. Replies, catalog changes or a new period can change the selection.")+"</p>"+
    (!D.schedule.enabled?note(t("Automatik pausiert. Es läuft kein geplanter Versand.","Automation is paused. No scheduled delivery."),"time"):"")+
    (rows.length?`<details><summary>${t("Empfänger anzeigen","Show recipients")} (${rows.length})</summary>`+
      rows.map(r=>`<div class="finding"><strong>${esc(r.name)}</strong><small>${esc(r.email)} · ${r.kind==="initial"?t("Erstanfrage","Initial request"):t("Erinnerung","Reminder")}</small>${sharedDetails(r.disclosure)}</div>`).join("")+"</details>":
      empty(t("Derzeit keine passenden Empfänger.","Currently no eligible recipients.")))+
    btnRow(btn(t("Auswahl prüfen","Review selection"),"go","brokers")));
}
function addressProgress(){
  if(!D.alias_coverage.length) return "";
  const byRef=new Map(D.rows.map(r=>[r.ref,r]));
  const details=D.alias_coverage.map(a=>`<details><summary>${esc(a.address)}</summary>`+
    [[a.sent,t("Versand vermerkt","Delivery recorded")],[a.drafts,t("Im Entwurf","In a draft")]].map(([refs,label])=>
      line(label,fmt(refs.length))+refs.map(ref=>caseButton(byRef.get(ref))).join("")).join("")+"</details>").join("");
  return card(t("Frühere Adressen","Previous addresses"),
    `<p>${t("Hier siehst du je Adresse die Vorgänge mit ausdrücklicher Auswahl. Ein Versand belegt noch keine Prüfung jeder Adresse durch den Anbieter.",
      "See the cases in which you explicitly selected each address. Sending a letter does not confirm the provider checked each address.")}</p>`+details);
}
function progressPage(){
  const p=D.progress,c=D.counts;
  const coverage=Object.entries(groups).map(([k,l])=>
    `<button class="metric" data-action="go" data-value="brokers/${k}"><span>${esc(l)}</span><strong>${fmt(p.channels[k]||0)}</strong>${icon("right")}</button>`).join("");
  const headingText=t("Jeder Listeneintrag zählt einmal. Ein Kontaktweg belegt keinen Datensatz über dich.","Each catalog entry counts once. An available contact does not prove that a company holds your data.");
  const outcomes=[
    ["contacted",t("Mindestens einmal kontaktiert","Contacted at least once"),p.contacted],
    ["done",t("Löschung gemeldet","Erasure reported"),c.deleted],
    ["empty",t("Kein Eintrag gemeldet","No record reported"),c.empty],
    ["checked",t("Von dir nachgeprüft","Checked by you"),p.checked],
    ["check",t("Nachkontrolle fällig","Recheck due"),p.recheck],
    ["late",t("Antwort überfällig","Reply overdue"),c.overdue],
    ["reminded",t("Erinnerung verschickt","Reminder sent"),p.reminders],
    ["pending",t("Zustellung ungeklärt","Delivery uncertain"),p.unconfirmed],
    ["returned",t("Wiedergefunden","Found again"),p.returned]];
  const highest=Math.max(1,...p.history.flatMap(r=>[r.sent,r.done,r.empty]));
  const bars=p.history.map(r=>`<div class="history-row"><span>${date(r.end,true)}</span>${["sent","done","empty"].map(k=>
    `<div><progress class="bar-${k}" value="${r[k]}" max="${highest}" aria-label="${esc(k)}"></progress><b>${r[k]}</b></div>`).join("")}</div>`).join("");
  return heading(t("Fortschritt","Progress"),headingText,btn(t("Zahlen exportieren","Export counts"),"export-counts","","","primary"))+
    `<div class="columns"><div class="stack">${card(t("Ergebnisse","Outcomes"),outcomes.map(([k,l,n])=>
      `<button class="metric" data-action="go" data-value="requests/${k}"><span>${l}</span><strong>${fmt(n)}</strong>${icon("right")}</button>`).join("")+
      "<small>"+t("Kontakte zählen einzelne Firmen, Ergebnisse zählen Vorgänge. Ein Vorgang kann in mehreren Zeilen erscheinen. Eine gemeldete Löschung ist kein unabhängiger Nachweis.","Contacts count distinct companies. Outcomes count cases and may overlap. A reported erasure is not independently verified.")+"</small>")}
      ${coverageCard()}
      ${card(t("Die letzten acht Wochen","Last eight weeks"),`<div class="history-row legend"><span>${t("Bis","Ending")}</span><span>${t("Versand","Sent")}</span><span>${t("Gemeldet","Reported")}</span><span>${t("Kein Eintrag","No record")}</span></div>`+bars+
        "<small>"+t("Gleitende Siebentageszeiträume. Historische Abschlüsse ohne Zeitstempel fehlen im Verlauf.","Rolling seven-day periods. Older outcomes without a timestamp are omitted.")+"</small>")}</div>
      <div class="stack">${card(t("Abdeckung der Liste","Catalog coverage"),coverage,pill(fmt(p.catalog)))}
      ${addressProgress()}
      ${deliveryPreview()}
      ${card(t("Nächste Schritte","Next steps"),line(t("Empfängerauswahl","Recipient scope"),esc(scopeNote(D.schedule)))+
       line(t("Noch unkontaktiert und bereit","Uncontacted and eligible"),fmt(p.ready))+
       line(t("Nachkontrolle nach","Recheck after"),D.schedule.recheck_days+t(" Tagen"," days"))+
       note(t("Freigaben sind an die konkrete E-Mail-Adresse gebunden. Bei einer Nachkontrolle entscheidest du, ob eine Folgeanfrage nötig ist.","Approvals are tied to the exact email address. When a recheck is due, you decide if another request is necessary."))+
       btnRow(btn(t("Empfänger auswählen","Choose recipients"),"go","brokers/available")+btn(t("Nachprüfen","Recheck"),"go","requests/check")))}
      </div></div>`;
}
function exportCounts(){
  const data={version:1,as_of:new Date().toISOString().slice(0,10),counts:D.counts,progress:D.progress};
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
  link.download="privacy-desk-"+data.as_of+".json";link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
function byteSize(n){
  if(n<1024) return fmt(n)+" B";
  const mib=n>=1048576;
  return (n/(mib?1048576:1024)).toLocaleString(locale,{maximumFractionDigits:2})+(mib?" MiB":" KiB");
}
function storageSummary(){
  const last=watch.checks.catalog,lastAddress=watch.checks.accounts;
  return (last?.entries?line(t("Katalog beim letzten Abruf","Last catalog response"),fmt(last.entries)+" · "+byteSize(last.received_bytes)):"")+
    (lastAddress?.received_bytes?line(t("Adressabgleich · Antworten","Address check responses"),byteSize(lastAddress.received_bytes)):"")+
    `<p>${t("Der Katalog enthält Dienste, Vorfallsdaten und betroffene Datenarten wie Passwörter. Er enthält keine einzelnen Konten oder Passwörter. Abruf bis 12 MiB, Verarbeitung im Arbeitsspeicher. Gespeichert werden passende Hinweise und Prüfstände.",
      "The catalog describes services, incident dates and affected fields such as passwords. It contains no individual accounts or passwords. Up to 12 MiB is read into memory. Matching findings and check summaries are saved.")}</p>`+
    line(t("Hinweise belegt","Findings stored"),fmt(watch.items.length)+" / "+fmt(watch.max_findings))+
    line(t("Gesamter lokaler Datenstand","Total local data files"),byteSize(Object.values(watch.sizes).reduce((a,b)=>a+b,0)))+
    `<small>${t("Verschlüsselte Daten einschließlich Profil, Broker, Vorgängen, letztem Sicherungsstand und Einstellungen. Zusätzliche Archive und KI-Modelle sind nicht enthalten.","Encrypted data including the profile, catalog, cases, previous copy and settings. Separate archives and AI models are excluded.")}</small>`;
}
function personalOptions(s){
  const emails=profileEmails();
  return `<details ${s.accounts.length?"open":""}><summary>${t("Eigene Adressen mit HIBP abgleichen","Check my addresses with HIBP")} · ${s.accounts.length}</summary>
    <p>${t("Freiwilliger Adressabgleich mit kostenpflichtigem HIBP-Tarif Pro oder High RPM. Ohne passenden Tarif kannst du stattdessen die Warnmails verwenden.","Optional address check requiring a paid HIBP Pro or High RPM plan. Without a suitable plan you can use notification emails.")} <a href="https://haveibeenpwned.com/Subscription" target="_blank" rel="noopener noreferrer">${t("Tarife","Plans")} ↗</a></p>
    ${note(t("Nur eigene Adressen auswählen. HIBP sieht die ersten sechs Zeichen des SHA-1-Hashes je Adresse, deinen API-Schlüssel und die Server-IP. Diese Angaben können zusammengehörige Anfragen erkennbar machen. Der genaue Vergleich erfolgt lokal.",
      "Only select your own addresses. HIBP sees six SHA-1 characters per address, your API key and the server IP. It may link requests together. Exact matching happens locally."),"alert")}
    ${addressOptions("account",emails,s.accounts)||btn(t("Profil einrichten","Set up profile"),"setup")}
    ${field("api_key",watch.key_saved?t("Schlüssel gespeichert · leer lassen zum Behalten","Key saved · leave blank to keep"):t("HIBP-API-Schlüssel","HIBP API key"),"","password",'maxlength="32" autocomplete="new-password" spellcheck="false"')}
    ${watch.key_saved?toggle("forget_key",t("Schlüssel entfernen","Remove key"),false,t("Dafür alle Adressen abwählen. Bisherige Hinweise bleiben erhalten.","Deselect all addresses first. Existing findings are kept.")):""}
  </details>`;
}
function checkWarning(row){
  const reason={
    rate:t("HIBP-Abfragelimit erreicht.","HIBP rate limit reached."),
    access:t("HIBP-Schlüssel und Tarif prüfen. Für diesen Abgleich reicht Core nicht aus.","Check HIBP key and plan. Core does not support this check."),
    full:t("Fundliste voll. Geprüfte Hinweise bereinigen.","Finding list full. Clear reviewed findings."),
    format:t("Unerwartetes Antwortformat oder Größenlimit erreicht.","Unexpected response format or size limit exceeded.")
  };
  return note((reason[row.reason]||t("Quelle und Verbindung prüfen.","Check the source and connection."))+" "+t("Nächster automatischer Versuch frühestens ","Next scheduled retry no earlier than ")+date(row.next),"alert");
}
function accountResults(s,checks){
  const rows=checks.accounts?.accounts||[];
  if(!s.accounts.length) return "";
  return s.accounts.map(a=>{
    const row=rows.find(x=>x.account===a);
    return line(a,row?row.matches?pill(fmt(row.matches)+t(" Treffer"," matches"),"amber"):t("Kein öffentlicher Treffer","No public match"):t("Noch ungeprüft","Unchecked"));
  }).join("")+`<small>${t("Nur öffentlich abfragbare HIBP-Vorfälle. Sensible oder zurückgezogene Einträge fehlen. Ein Treffer kann auch eine unbestätigte Meldung betreffen.","Publicly searchable HIBP incidents only. Sensitive and retired entries are excluded. Results may include unverified incidents.")}</small>`;
}
function monitorPage(){
  const {settings:s,checks,items}=watch;
  const sources={account:t("HIBP-Adress-Treffer","HIBP address match"),contact:t("Bekannte Absenderdomain","Known sender domain"),manual:t("Selbst erfasst","Added manually"),web:"Google Alerts",notice:t("HIBP-Benachrichtigung","HIBP notification"),breach:t("Öffentliche Leckmeldung","Public breach report")};
  const status=k=>{
    const last=checks[k];
    if(k==="accounts"?!s.accounts.length:!s[k]) return pill(t("Aus","Off"));
    if(!last) return pill(t("Noch nicht geprüft","Not checked yet"),"amber");
    return pill(last.ok?t("Geprüft","Checked"):t("Unvollständig","Incomplete"),last.ok?"green":"amber");
  };
  const labels={accounts:t("Eigene Adressen","My addresses"),contacts:t("Broker im Posteingang","Brokers in your inbox"),catalog:t("Öffentliche Leckliste","Public breach catalog"),alerts:t("Warnmails im Posteingang","Alert emails in inbox")};
  const sourceCard=Object.entries(labels).map(([k,l])=>{
    const row=checks[k];
    return line(l,status(k))+(row&&(k==="accounts"?s.accounts.length:s[k])?`<small>${date(row.at)} · ${row.new} ${t("neu","new")}${D.schedule.enabled?" · "+t("Nächster Versuch","Next attempt")+" "+date(row.next):""}</small>`+
      (row.ok?"":checkWarning(row)):"")+(k==="accounts"?accountResults(s,checks):"");
  }).join("");
  const list=resolved=>items.filter(x=>x.resolved===resolved).map(x=>
    `<div class="finding" tabindex="-1" id="finding-${esc(x.id)}"><div class="row"><strong>${esc(x.service||x.domain||sources[x.source])}</strong>${pill(sources[x.source],resolved?"":"amber")}</div>
    <small>${t("Erfasst","Recorded")} ${date(x.at)} ${x.day?" · "+t("Leck vom","Breach dated")+" "+esc(x.day):""}</small>
    ${x.account?`<small>${esc(x.account)}</small>`:""}
    ${x.classes?.length?`<small>${esc(x.domain)} · ${esc(x.classes.join(" · "))}</small>`:""}
    <p>${x.source==="account"?t("HIBP führt die Adresse bei diesem Vorfall. Prüfe das Konto direkt beim Anbieter, besonders bei wiederverwendeten Passwörtern. Die Datenarten einzelner Konten sind hier unbekannt.","HIBP lists this address in the incident. Check the account directly with the provider, especially if you reused passwords. Individual affected fields are unknown."):
      x.source==="breach"?t("Der Dienst meldet ein Datenleck. Ob dein Konto betroffen war, ist damit offen.","A breach was reported for this service. Your own account may or may not be involved."):
       x.source==="contact"?t("Eine Mail dieser Domain war an deine Adresse gerichtet. Sie belegt weder Datenhandel noch einen öffentlichen Eintrag. Prüfe den Absender vor der Freigabe.","Mail from this domain was addressed to you. This does not prove a listing or data trading. Check the sender before approving contact."):
       x.source==="manual"?t("Dein eigener Hinweis. Prüfe Quelle und Ansprechpartner.","Your own finding. Check the source and contact."):
       t("Benachrichtigung im Postfach prüfen. Die Zuordnung ist noch offen.","Review the original email. A match to you is unconfirmed.")}</p>
    ${btnRow((x.domain?btn(t("Broker suchen","Find broker"),"find-broker",x.domain,"brokers"):"")+
      btn(resolved?t("Erneut öffnen","Reopen"):t("Als geprüft ablegen","Mark reviewed"),"resolve",x.id,"check","flat"))}</div>`).join("");
  return heading(t("Online-Check","Exposure checks"),t("Hier siehst du Hinweise auf mögliche Fundstellen. Jede Quelle ist freiwillig.","Review possible exposures here. Each source is optional."),
    s.catalog||s.alerts||s.contacts||s.accounts.length?btn(t("Jetzt prüfen","Check now"),"watch-run","","reload","primary"):"")+
    `<div class="columns"><div class="stack">
    ${card(t("Offene Hinweise","Open findings"),list(false)||empty(t("Keine offenen Hinweise. Das belegt keine vollständige Löschung.","No open findings. This does not confirm complete removal.")),pill(String(watch.open)))}
    ${card(t("Fundstelle festhalten","Record a finding"),`<form id="finding">${field("domain",t("Nur Domain, ohne persönlichen Link","Domain only, no personal URL"),"","text",'placeholder="example.org" required maxlength="253"')}<button type="submit">${t("Lokal erfassen","Save locally")}</button></form>`)}
    <details><summary>${t("Geprüfte Hinweise","Reviewed findings")} (${items.length-watch.open})</summary>${list(true)}${items.length>watch.open?btn(t("Geprüfte Hinweise bereinigen","Clear reviewed findings"),"watch-prune","","","flat"):""}</details>
    ${card(t("Was wird tatsächlich geprüft?","What gets checked?"),"<p>"+t("Keine Namenssuche und kein Zugriff auf Darkweb-Foren oder gestohlene Daten. Dienste können fehlen. Ein fehlender Treffer ist keine Entwarnung.","No name searches or access to dark web forums or stolen records. Coverage is incomplete. An empty result does not mean you are safe.")+"</p>"+
      "<p>"+t("Die Suche nach einem Broker bleibt im lokalen Katalog. Quellen werden nie automatisch angeschrieben.","Broker searches use your local catalog. Findings never trigger automatic contact.")+"</p>")}
    </div><div class="stack">
    ${card(t("Regelmäßige Prüfungen","Recurring checks"),sourceCard+
      (!D.schedule.enabled?note(t("Die Automatik ist pausiert. Gespeicherte Quellen kannst du manuell prüfen.","Automation is paused. You can check saved sources manually."),"time"):"")+
      `<form id="watch">
       ${field("days",t("Alle … Tage prüfen","Check every … days"),s.days,"number",'min="1" step="1" required')}
       ${toggle("catalog",labels.catalog,s.catalog,t("Die komplette öffentliche Liste wird abgerufen. Der Dienst sieht deine IP-Adresse. Der Abgleich deiner Domains erfolgt lokal.","Fetch the full public catalog. The provider sees your IP address. Domain matching happens locally."))}
       <label>${t("Eigene Dienste · eine Domain je Zeile","Your services · one domain per line")}<textarea name="domains" rows="3" placeholder="example.org" spellcheck="false">${esc(s.domains.join("\n"))}</textarea></label>
       ${toggle("contacts",labels.contacts,s.contacts,t("Prüft in Gmail nur Absender, Empfänger und Authentifizierung der letzten 500 Eingangsmails aus bis zu 32 Tagen. Vergleicht Domains lokal, ohne Betreff oder Inhalt. Keine automatische Freigabe.","Checks only sender, recipient and authentication headers for the latest 500 inbox emails over up to 32 days in Gmail. Matches domains locally. No subjects, bodies or automatic approvals."))}
       ${toggle("alerts",labels.alerts,s.alerts,t("Liest vorhandene Google-Alerts- und HIBP-Hinweise in Gmail. Keine Anmeldung bei diesen Diensten. Gmail muss eingerichtet sein.","Reads existing Google Alerts and HIBP notices in Gmail. No sign-ups. Requires Gmail setup."))}
       <small>${t("Kostenlose HIBP-Warnmails musst du pro Adresse separat bestätigen. Dabei erfährt HIBP die vollständige Adresse. Die Mail muss im verbundenen Postfach ankommen.","Verify each address separately for free HIBP alerts. This gives HIBP the full address. Mail must arrive in your connected inbox.")} <a href="https://haveibeenpwned.com/NotifyMe" target="_blank" rel="noopener noreferrer">HIBP Notify Me ↗</a></small>
       ${personalOptions(s)}
       <button class="primary" type="submit">${t("Quellen speichern","Save sources")}</button></form>
       <p>${t("Datenquelle","Source")} · <a href="https://haveibeenpwned.com/" target="_blank" rel="noopener noreferrer">Have I Been Pwned</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a></p>`)}
     ${card(t("Speicherbedarf","Storage"),storageSummary()+"<p>"+t("Zurücksetzen entfernt Fundliste, Domains, HIBP-Schlüssel und Zeitplan aus dem aktuellen Stand. Frühere Sicherungen und das Originalpostfach bleiben bestehen.","Reset removes findings, domains, HIBP key and schedules from live data. Existing backups and original emails remain.")+"</p>"+btn(t("Check zurücksetzen","Reset checks"),"watch-clear","","","warn"))}
    </div></div>`;
}

async function saveWatch(form){
  const f=form.elements;
  if(form.id==="watch"){
    const values={contacts:f.contacts.checked,catalog:f.catalog.checked,alerts:f.alerts.checked,days:Number(f.days.value),domains:f.domains.value.split(/[\s,;]+/).filter(Boolean)};
    values.accounts=new FormData(form).getAll("account");
    values.forget_key=!!f.forget_key?.checked;
    if(f.api_key.value.trim()) values.api_key=f.api_key.value.trim();
    if(values.accounts.length&&(values.api_key||values.accounts.some(a=>!watch.settings.accounts.includes(a)))){
      values.consent=confirm(t("Nur meine eigenen Adressen prüfen. Ich stimme der wiederkehrenden Übertragung von sechs Hash-Zeichen, Server-IP und API-Schlüssel an HIBP für diese Auswahl zu.","Only check my own addresses. I consent to recurring transmission of six hash characters, server IP and API key to HIBP for this selection.")+"\n\n"+values.accounts.join("\n"));
      if(!values.consent) return;
    }
    await api("monitor",values,"PUT");
    f.api_key.value="";
  }else await api("monitor/add",{domain:f.domain.value});
  await reload();toast(t("Lokal gespeichert.","Saved locally."));
}
