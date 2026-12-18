"use strict";
const $ = selector => document.querySelector(selector);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c =>
  ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
const icons = {
  approvals:"M3 5h18v14H3zM4 6l8 7 8-7M15 16l2 2 4-4",
  tasks:"M3 6l2 2 4-5M12 6h9M3 14l2 2 4-5M12 14h9M12 20h9",
  progress:"M3 3v18h18M7 17v-5m5 5V6m5 11V9",
  monitor:"M21 21l-5-5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0M7 10l2 2 4-4",
  overview:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  brokers:"M3 21h18M5 21V4h10v17M15 10h4v11M8 8h1m2 0h1M8 12h1m2 0h1M9 21v-5h2v5",
  requests:"M5 3h10l4 4v14H5z M14 3v6h5M8 13h8M8 17h5",
  inbox:"M3 5h18v14H3zM4 6l8 7 8-7",
  review:"M12 2 14.6 9.4 22 12l-7.4 2.6L12 22l-2.6-7.4L2 12l7.4-2.6zM19 2v4m-2-2h4",
  activity:"M3 12h4l3-9 4 18 3-9h4",
  settings:"M3 6h3m5 0h10M3 12h11m5 0h2M3 18h5m5 0h8M6 4h5v4H6zM14 10h5v4h-5zM8 16h5v4H8z",
  system:"M3 4h18v6H3zM3 14h18v6H3zM7 7h1m-1 10h1",
  reload:"M20 5v5h-5M4 19v-5h5M5 9a8 8 0 0 1 14-2l1 3M4 14l1 3a8 8 0 0 0 14-2",
  close:"m6 6 12 12M18 6 6 18", menu:"M3 6h18M3 12h18M3 18h18",
  right:"m9 6 6 6-6 6", check:"m5 12 4 4L19 6", time:"M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
  logout:"M10 17l5-5-5-5M15 12H3M12 3h8v18h-8",
  lock:"M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
  send:"m3 10 18-7-7 18-3-8zM11 13 21 3", play:"M7 4v16l13-8z", pause:"M8 5v14m8-14v14",
  person:"M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 1 1 16 0",
  search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  alert:"M12 4 2 21h20zM12 10v4m0 3v.2"
};
const icon = name => `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor"
  stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
const routes = {overview:t("Übersicht","Overview"), tasks:t("Meine Aufgaben","My tasks"), approvals:t("E-Mails freigeben","Approve emails"), progress:t("Fortschritt","Progress"), monitor:t("Online-Check","Exposure checks"), brokers:t("Datenbroker","Data brokers"), requests:t("Anfragen","Requests"), inbox:t("Posteingang","Inbox"),
  review:t("KI & Sonderfälle","AI & case review"), activity:t("Aktivitätsprotokoll","Activity log"), settings:t("Einstellungen","Settings"), system:t("System & Wartung","System & maintenance")};
const words = {cancelled:t("Beendet","Stopped"),retention:t("Aufbewahrungspflicht","Record retention"), draft:t("Entwurf","Draft"), sent:t("Wartet auf Antwort","Awaiting reply"), acknowledged:t("Eingang bestätigt","Receipt confirmed"), answered:t("Geantwortet","Replied"),
  refused:t("Abgelehnt","Refused"), bounced:t("Unzustellbar","Undeliverable"), done:t("Löschung gemeldet","Erasure reported"), no_record:t("Kein Eintrag","No record"), form:t("Formular","Form"),
  id_wall:t("Ausweis gefordert","ID requested"), received:t("Eingang bestätigt","Receipt confirmed"), moved:t("Neue Adresse","New address"), click_link:t("Link prüfen","Check link"),
  wants_id:t("Identitätsnachweis","Identity verification"), wants_details:t("Weitere Daten","More details"), extension:t("Fristverlängerung","Deadline extended"), use_form:t("Formular","Form"),
  document:t("Datenkopie/Anhang prüfen","Review document"),unclear:t("Unklar","Unclear"), stranger:t("Absender prüfen","Check sender"), unconfirmed:t("Unbestätigt","Unconfirmed"), unreadable:t("Nicht lesbar","Unreadable"), delayed:t("Zustellung verzögert","Delivery delayed"),
  daily:t("Fristen prüfen","Check deadlines"), weekly:t("Neue Anfragen","New requests"), inbox:t("Postfach prüfen","Check inbox"), refresh:t("Brokerliste aktualisieren","Refresh broker list"), all:t("Gesamtlauf","Full run")};
const days = [t("Montag","Monday"),t("Dienstag","Tuesday"),t("Mittwoch","Wednesday"),t("Donnerstag","Thursday"),t("Freitag","Friday"),t("Samstag","Saturday"),t("Sonntag","Sunday")];
const labels = Object.assign({}, {
  name:t("Vollständiger Name","Full name"), email:t("E-Mail-Adresse","Email address"), email2:t("Weitere E-Mail-Adressen","Other email addresses"), city:t("Ort","City"),
  region:t("Bundesland","State or region"), country:t("Land","Country"), place:t("Rechtsraum","Jurisdiction"), reply_only:t("Nur als Absender verwenden","Reply address only"),
  alias_domain:t("Catch-all-Domain","Catch-all domain"), text:t("Text oder Suchbegriff","Text or search term"), limit:t("Anzahl","Number"), match:t("Brokername enthält","Broker name contains"),
  ref:t("Referenz","Reference"), url:t("Formular-URL","Form URL"), website:t("Website","Website"), refs:t("Referenzen","References"), kind:t("Antwortkategorie","Reply type"),
  phrase:t("Wortgruppe","Phrase"), on:t("Geschäftliche Datenbroker einbeziehen","Include B2B brokers"), undo:t("Wieder aufnehmen","Reinstate"), read_inbox:t("Postfach prüfen","Check inbox")
});
const toolNames = {fdb_status:"Status", fdb_setup:t("Datenschutzprofil","Privacy profile"), fdb_import_brokers:t("Liste aktualisieren","Refresh list"),
  fdb_add_broker:t("Broker hinzufügen","Add broker"), fdb_find_brokers:t("Broker suchen","Find broker"), fdb_skip_brokers:t("Broker auslassen","Skip broker"),
  fdb_write_letters:t("Briefe entwerfen","Draft letters"), fdb_forms:t("Formulare vorbereiten","Prepare forms"), fdb_check_form:t("Formular prüfen","Check form"),
  fdb_form_demands_id:t("Ausweisforderung melden","Report ID request"), fdb_mark_sent:t("Versand vermerken","Record delivery"), fdb_check_inbox:t("Postfach prüfen","Check inbox"),
  fdb_read_reply:t("Antwort einfügen","Paste reply"), fdb_routine:t("Entwurfsrunde","Draft round"), fdb_teach:t("Antwortregel anlegen","Add response rule"),
  fdb_more:t("Weitere Datenschutzmaßnahmen","More privacy options"), fdb_apps:t("Plattformen","Platforms"), fdb_business:t("Geschäftskontakte","Business contacts"), fdb_chase:t("Erinnerungen entwerfen","Draft reminders")};
const steps = [t("Profil","Profile"),t("Gmail","Gmail"),t("Automatik","Automation"),t("Lokale KI","Local AI"),t("Abschluss","Finish")];
let D, tools, view, step = 0, selectedPlan, brokerList, page = 1, filter = "", query = "", current, preview, formBeforeAI;
const fmt = n => Number(n).toLocaleString(locale);
const date = (n,short=false) => n ? new Date(n*1000).toLocaleString(locale, {
  timeZone:D.schedule.timezone, day:"2-digit", month:"2-digit", year:short?undefined:"numeric",
  hour:short?undefined:"2-digit", minute:short?undefined:"2-digit"}) : "–";
const pill = (text, tone="") => `<span class="pill ${tone}">${esc(text)}</span>`;
const btn = (label, action, value="", name="", cls="") => `<button type="button" class="${cls}" data-action="${action}" data-value="${esc(value)}">${name?icon(name):""}${esc(label)}</button>`;
const link = (label,href) => /^(?:https?:\/\/|\/outbox\/)/i.test(href) ? `<a class="button" href="${esc(href)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>` : "";
const btnRow = html => `<div class="buttons">${html}</div>`;
const card = (title, html, right="") => `<article><div class="row heading"><h2>${esc(title)}</h2>${right}</div>${html}</article>`;
const empty = text => `<p class="empty">${esc(text)}</p>`;
const heading = (title,desc,extra="") => `<div class="row top"><div><h1>${esc(title)}</h1><p>${esc(desc)}</p></div>${extra}</div>`;
const option = (val,title,active) => `<option value="${esc(val)}" ${String(val)===String(active)?"selected":""}>${esc(title)}</option>`;
const select = (name,label,opts,val) => `<label>${esc(label)}<select name="${name}">${opts.map(([k,v])=>option(k,v,val)).join("")}</select></label>`;
const field = (name,label,value="",type="text",attrs="") => `<label>${esc(label)}<input name="${name}" type="${type}" value="${esc(value)}" ${attrs}></label>`;
const toggle = (name,label,on,desc="") => `<label class="toggle"><input type="checkbox" name="${name}" ${on?"checked":""}><span>${esc(label)}${desc?`<small>${esc(desc)}</small>`:""}</span></label>`;
const note = (text,name="lock") => `<div class="note">${icon(name)}<div>${text}</div></div>`;
const line = (label,info) => `<div class="row line"><span>${esc(label)}</span><strong>${info}</strong></div>`;
const mailReady = () => D.mail.verified && D.mail.sender_matches && !D.mail.error;
const mailText = () => !D.mail.configured?t("Nicht verbunden","Not connected"):!D.mail.sender_matches?t("Absender prüfen","Check sender"):
  !mailReady()?t("Test erforderlich","Test required"):D.schedule.jobs.inbox?.ok===false?t("Abruf prüfen","Check retrieval"):t("Geprüft","Verified");
function toast(msg, error=false) {
  const box = $("#toast");
  if (error && $("#modal").open) { $("#feedback").textContent=msg; return; }
  box.textContent=msg;
  box.className=error?"warning":"";
  box.hidden=false;
  clearTimeout(toast.timer);
  toast.timer=setTimeout(()=>box.hidden=true,error?9000:4400);
}
async function api(path, body, method="POST") {
  const res = await fetch("/api/"+path, body===undefined?{}:{method,headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(res.status===401){location.replace("/login");throw Error(t("Sitzung abgelaufen.","Session expired."));}
  const data = await res.json().catch(()=>({}));
  if (!res.ok || (data.ok===false && !data.results)) throw Error(systemText(data.detail || data.error) || t("Anfrage fehlgeschlagen. Systemstatus prüfen.","Request failed. Check system status."));
  return data;
}
function dialog(title,html) {
  $("#modal-title").textContent=title;
  $("#content").innerHTML=html;
  $("#feedback").textContent="";
  if (!$("#modal").open) $("#modal").showModal();
  $("#modal").scrollTop=0;
}
function closeMenu(){
  document.body.classList.remove("expanded");
  $("#shade").hidden=true;
  $("#menu").setAttribute("aria-expanded","false");
}
function navigation() {
  $("#nav").innerHTML=Object.entries(routes).map(([id,title])=>
    (id==="overview"?t('<small>Arbeitsbereich</small>','<small>Workspace</small>'):id==="settings"?t('<small>Verwaltung</small>','<small>Administration</small>'):"")+
    `<a href="#${id}" ${view===id?'aria-current="page"':""}>${icon(id)}${title}${id==="tasks" && D.tasks.active?`<b>${D.tasks.active}</b>`:id==="approvals"&&D.approvals.length?`<b>${D.approvals.length}</b>`:id==="inbox"&&D.unmatched_mail?.length?`<b>${D.unmatched_mail.length}</b>`:""}</a>`).join("");
  $("#logout").innerHTML=icon("logout")+esc(t("Abmelden","Sign out"));
  $("#section").textContent=routes[view] || t("Einrichtung","Setup");
  $("#status").innerHTML=pill(D.schedule.enabled?t("Automatik aktiv","Automation on"):t("Automatik pausiert","Automation paused"),D.schedule.enabled?"green":"");
  $("#server").innerHTML=`${icon("system")}<div>${t("Lokaler Betrieb","Local instance")}<small>${D.system.timer?t("Timer erreichbar","Timer online"):t("Timer prüfen","Check timer")}</small></div>`;
  document.title=($("#section").textContent)+" · Privacy Desk";
}
const cadence=(s,deadline=false)=>{
  const minutes=deadline?s.deadline_minutes:s.batch_minutes;
  return minutes?t(`Alle ${minutes} Min.`,`Every ${minutes} min`):deadline?esc(s.daily_time):days[s.weekday]+" · "+esc(s.time);
};
function scheduleLine(key) {
  const s=D.schedule;
  return line(words[key],s.next[key]?date(s.next[key]):t("Pausiert","Paused"));
}
function overview(){
  const c=D.counts,s=D.schedule, resolved=c.deleted+c.empty, all=D.rows.filter(r=>!r.followup&&!r.held&&r.state!=="cancelled").length;
  const stats=[[t("Bekannte Broker","Catalog entries"),c.known,"brokers","brokers",""],[t("Kontaktiert","Contacted"),c.contacted,"send","requests","contacted"],
    [t("Löschung gemeldet","Erasure reported"),c.deleted,"check","requests","done"],[t("Offene Anfragen","Open requests"),c.open,"requests","requests","open"]];
  const needs=D.tasks.items.filter(i=>i.source==="case"&&!i.until&&i.kind!=="form").slice(0,5).map(i=>D.rows.find(r=>r.ref===i.ref));
  const next=needs.map(r=>caseButton(r)).join("")+(formTasks().length?btnRow(formButton()):"") || empty(t("Derzeit keine offenen Vorgangsentscheidungen.","No case decisions due right now."));
  const progress=all?Math.round(resolved*100/all):0;
  return heading(t("Übersicht","Overview"),t("Deine Anfragen und die nächsten Schritte auf einen Blick.","Your requests and next steps at a glance."),
    btnRow((s.enabled?btn(t("Pausieren","Pause"),"pause","","pause"):btn(t("Einrichten","Set up"),"setup","","settings"))+btn(t("Lauf starten","Start run"),"run","all","play","primary")))+
    (!D.setup?note(t("Die Einrichtung ist noch offen. ","Setup is incomplete. ")+btn(t("Fortsetzen","Continue"),"setup","","right","flat")):"")+
    (!D.system.timer && s.enabled?note(t("Kein aktuelles Signal vom Zeitgeber. ","No recent timer signal. ")+btn(t("System prüfen","Check system"),"go","system","","flat"),"alert"):"")+
    (s.last_result.ok===false?note(esc(systemText(s.last_result.summary))+" "+btn(t("Protokoll","Activity log"),"go","activity","","flat"),"alert"):"")+
    `<div class="stats">${stats.map(([label,n,i,to,f])=>`<button class="stat" data-action="go" data-value="${to}/${f}"><span>${icon(i)}${label}</span><strong>${fmt(n)}</strong></button>`).join("")}</div>
    ${card(t("Versandfertige E-Mails","Emails ready to send"),`<p>${fmt(D.approvals.length)} ${t("Nachrichten warten auf deine Freigabe.","messages await your approval.")}</p>`,btn(t("E-Mails prüfen","Review emails"),"go","approvals","send","primary"))}
    ${c.held?note(fmt(c.held)+" "+t("alte Entwürfe wegen fehlendem Deutschlandbezug zurückgestellt. Verlauf bleibt erhalten.","old drafts held due to missing German-market evidence. History preserved.")+btn(t("Ansehen","View"),"go","requests/held","right","flat")):""}
    <div class="columns"><div class="stack">
    ${card(t("Fortschritt","Progress"),`<div class="meter"><strong>${progress} %</strong><span>${fmt(resolved)} ${t("von","of")} ${fmt(all)}${t(" Vorgängen abgeschlossen"," cases closed")}</span></div>
      <progress max="100" value="${progress}"></progress><p>${fmt(c.deleted)}${t(" gemeldete Löschungen · "," reported erasures · ")}${fmt(c.empty)}${t(" ohne Eintrag"," with no record")}</p>
      <div class="breakdown">${[[t("Warten auf Antwort","Awaiting reply"),c.waiting,"requests/waiting"],[t("Überfällig","Overdue"),c.overdue,"requests/late"],[t("Zu prüfen","Review"),c.review,"review"]].map(([l,n,t])=>
      `<button data-action="go" data-value="${t}"><strong>${n}</strong>${l}</button>`).join("")}</div>`)}
    ${card(t("Was jetzt zu tun ist","What to do next"),next,btn(routes.tasks+" · "+D.tasks.active,"go","tasks","right","primary"))}</div><div class="stack">
    ${card(t("Versandlimit","Sending limit"),`<div class="meter"><strong>${s.used} / ${s.weekly_limit}</strong>${t("Erstanschreiben","Initial requests")}</div>
      <progress max="${s.weekly_limit}" value="${s.used}"></progress><p>${cadence(s)} · ${esc(s.timezone)}</p>`,btn(t("Anpassen","Edit"),"setup","2","","flat"))}
    ${card(t("Nächste Aufgaben","Upcoming tasks"),["inbox","daily","weekly"].map(scheduleLine).join("")+line(t("Letzter Lauf","Last run"),date(s.last_run)),icon("time"))}
    </div></div>`;
}
function caseButton(r){
  return `<button class="case" data-action="case" data-value="${esc(r.ref)}"><span>${esc(r.company)}<small>${esc(r.ref)}</small></span>${statePill(r)}${icon("right")}</button>`;
}
function statePill(r){
  if(r.held) return pill(t("Region ungeklärt – gesperrt","Market unverified – blocked"),"amber");
  if(r.disputed) return pill(t("Ergebnis prüfen","Check outcome"),"amber");
  if(r.check_due) return pill(t("Nachprüfung fällig","Recheck due"),"amber");
  if(r.followup) return pill(t("Folgeanfrage","Follow-up"));
  return pill(r.pending?t("Versand unklar","Delivery uncertain"):r.form?t("Formular","Form"):r.review?(words[r.kind] || t("Prüfen","Check")):r.overdue?t("Überfällig","Overdue"):words[r.state]||r.state,
    r.pending||r.overdue||r.review?"amber":r.settled?"green":"");
}
function listPage(){
  const broker=view==="brokers", inbox=view==="inbox", review=view==="review", activity=view==="activity";
  const actions=broker?btn(t("Broker hinzufügen","Add broker"),"tool","fdb_add_broker")+btn(t("Liste aktualisieren","Refresh list"),"run","refresh","reload","primary"):
    inbox?btn(t("Antwort einfügen","Paste reply"),"tool","fdb_read_reply")+btn(t("Fehlende Antwort suchen","Find missing reply"),"recover-mail","")+" "+btn(t("Jetzt abrufen","Fetch now"),"run","inbox","reload","primary"):
    review?D.ai.enabled?btn(t("Alle offenen Fälle prüfen","Review all open cases"),"ai","all","review","primary"):"":
    activity?"":formButton()+btn(t("Briefe entwerfen","Draft letters"),"tool","fdb_write_letters","requests","primary");
  const descriptions={requests:t("Entwürfe, Fristen und der Verlauf jeder Anfrage.","Drafts, deadlines and the history of each request."),brokers:t("Suche nach Anbietern und entscheide, wen du kontaktieren möchtest.","Find providers and choose whom to contact."),
    inbox:t("Antworten und noch nicht eindeutig zuordenbare Nachrichten. Die Originale bleiben im Postfach.","Replies and messages that need matching. Originals stay in your mailbox."),review:t("Sensible Fälle und manuelle Entscheidungen. Jeder Antwortentwurf bleibt unter deiner Kontrolle.","Sensitive cases and manual decisions. You control each reply."),
    activity:t("Die letzten 300 Einträge ohne Mailtexte oder Zugangsdaten.","The last 300 events without message text or credentials.")};
  const filters=broker?[["mail",t("Mit E-Mail","With email")],["form",t("Ohne E-Mail","Without email")],["skip",t("Ausgeschlossen","Excluded")],["new",t("Unkontaktiert","Not yet contacted")]]:
    activity?[["fail",t("Fehler","Error")],["ok",t("Erfolgreich","Successful")]]:inbox?[["review",t("Zu prüfen","Review")],["done",t("Löschung gemeldet","Erasure reported")]]:
    [["open",t("Offen","Open")],["contacted",t("Kontaktiert","Contacted")],["waiting",t("Warten auf Antwort","Awaiting reply")],["late",t("Überfällig","Overdue")],["draft",t("Entwürfe","Drafts")],["form",t("Formulare","Forms")],["done",t("Löschung gemeldet","Erasure reported")],["review",t("Zu prüfen","Review")]];
  if(broker) filters.push(...Object.entries(groups));
  if(view==="requests") filters.push(["held",t("Region ungeklärt","Market unverified")],["cancelled",words.cancelled],["empty",t("Kein Eintrag","No record")],["checked",t("Nachgeprüft","Checked")],["check",t("Nachprüfung fällig","Recheck due")],["reminded",t("Erinnert","Reminded")],["pending",t("Zustellung ungeklärt","Delivery uncertain")],["returned",t("Wiedergefunden","Found again")]);
  if(review&&D.ai.enabled) filters.push(["aiReady",t("KI-Vorschlag vorhanden","AI suggestion ready")],["aiWait",t("In der KI-Warteschlange","In AI queue")]);
  return heading(routes[view],descriptions[view],btnRow(actions))+
    (inbox?unmatchedCard():"")+
    (review?livePanel():"")+
    (review&&D.ai.enabled&&D.ai.automatic?`<div class="columns ai-overview">${aiQueueCard()}${resourceCard()}</div>`:"")+
    (review&&!D.ai.enabled?note(t("KI ist optional. Du kannst jeden Fall selbst bearbeiten. ","AI is optional. You can handle every case yourself. ")+btn(t("KI einrichten","Set up AI"),"setup","3","","flat"),"review"):"")+
    `<article class="list"><div class="controls"><div class="search">${icon("search")}<input type="search" ${t("aria-label=\"Suchen\"","aria-label=\"Search\"")} id="search" placeholder="${t("Suchen …","Search …")}" value="${esc(query)}"></div>
      <select ${t("aria-label=\"Filtern\"","aria-label=\"Filter\"")} id="filter">${[["",t("Alle anzeigen","Show all")],...filters].map(([key,title])=>option(key,title,filter)).join("")}</select></div>
      <div id="rows"></div></article>`+
    (view==="requests"?btnRow(btn(t("Weitere Aktionen","More actions"),"tools","","settings")):"")+
    (review?laws():"");
}
function mailExcerpt(m){
  if(m.legacy_format) return t("Alter HTML-Auszug. Bitte Postfach erneut abrufen oder Original prüfen.","Old HTML extract. Fetch the mailbox again or check the original.");
  return m.display_excerpt||m.excerpt||t("Original im Postfach prüfen.","Review the original message in your mailbox.");
}
function mailDisplayNote(m, pending=false){
  if(m.legacy_masked) return note(pending?t("Dieser Auszug stammt noch aus der anonymisierten Ansicht. Bitte Postfach erneut abrufen.","This extract was saved in the older masked format. Fetch the mailbox again."):t("Dieser ältere Auszug wurde bereits anonymisiert gespeichert. Original in Gmail prüfen oder Antwort erneut erfassen.","This older extract was stored in masked form. Check the original in Gmail or record the reply again."),"alert");
  if(m.display_excerpt) return note(t("Lesbare lokale Textansicht (bis 12.000 Zeichen). Die KI erhält weiterhin nur maskierten Text. Bestätigungslinks bitte im Original in Gmail öffnen.","Readable local text view (up to 12,000 characters). The AI still receives masked text only. Open verification links in the original in Gmail."));
  return "";
}
function gmailSearch(ticket){
  // Use only the independently recorded ticket, never an email-supplied URL.
  if(!/^[A-Za-z0-9][A-Za-z0-9_-]{3,40}$/.test(ticket||"")) return "";
  return link(t("Original in Gmail suchen","Find original in Gmail"),"https://mail.google.com/mail/u/0/#search/"+encodeURIComponent('in:anywhere "'+ticket+'"'));
}
function unmatchedCard(){
  const entries=D.unmatched_mail||[];
  if(!entries.length) return "";
  const content=entries.map(m=>`<div class="finding"><div class="row"><strong>${esc(m.display_subject||m.subject||m.domain||t("Datenschutzantwort","Privacy reply"))}</strong>${pill(words[m.kind]||t("Zuordnen","Match"),m.kind==="click_link"?"amber":"")}</div>
    <small>${esc(m.domain||t("Unbekannter Absender","Unknown sender"))} · ${date(m.at)}${m.external_id?" · "+esc(m.external_id):""}</small>
    <p>${esc(mailExcerpt(m).slice(0,200))}</p>
    ${btn(t("Nachricht zuordnen","Match message"),"unmatched",m.id,"right","primary")}</div>`).join("");
  return `<div class="unmatched-mail">${card(t("Noch nicht zugeordnet","Not yet matched"),note(t("Erkannte Datenschutzantworten ohne sichere Referenz. Bitte nur nach Prüfung des Originals zuordnen. Kein Versand und keine Links werden automatisch ausgelöst.","Privacy replies without a reliable case reference. Match only after checking the original. No messages are sent or links opened automatically."),"alert")+content,pill(fmt(entries.length),"amber"))}</div>`;
}
async function unmatchedDialog(id){
  if(!D.unmatched_mail.some(x=>x.id===id)) return;
  const m=await api("inbox/unmatched/"+encodeURIComponent(id));
  const rows=D.rows.filter(r=>r.sent&&r.state!=="cancelled").sort((a,b)=>Number(m.candidates.includes(b.ref))-Number(m.candidates.includes(a.ref))||a.company.localeCompare(b.company));
  const options=[["",t("Vorgang auswählen","Select a case")],...rows.map(r=>[r.ref,r.company+" · "+r.ref+(m.suggested_ref===r.ref?t(" · Referenz gefunden"," · reference found"):m.candidates.includes(r.ref)?t(" · möglicher Absender"," · possible sender"):"")])];
  dialog(t("Antwort einem Vorgang zuordnen","Match a reply to a case"),
    line(t("Absenderdomain","Sender domain"),esc(m.domain||"–"))+line(t("Betreff","Subject"),esc(m.display_subject||m.subject))+
    (m.external_id?line(t("Externe Request-ID","External request ID"),esc(m.external_id)):"")+
    line(t("Domain-Prüfung","Domain authentication"),m.authenticated?pill(t("DMARC bestätigt","DMARC passed"),"green"):pill(t("Nicht bestätigt","Not confirmed"),"amber"))+
    `<pre class="block">${esc(mailExcerpt(m))}</pre>`+mailDisplayNote(m,true)+((m.external_id||m.suggested_ref)?btnRow(gmailSearch(m.external_id||m.suggested_ref)):"")+
    (m.recovered?note(t("Diese Antwort wurde erneut gefunden. Prüfe die Zuordnung; frühere Fallaktionen werden nicht automatisch wiederholt.","This reply was recovered. Confirm the match; previous case actions are not replayed automatically.")):"")+
    (m.attachments?note(t("Die Nachricht hat Anhänge. Original im Postfach prüfen.","The message has attachments. Review the original in your mailbox."),"alert"):"")+
    note(t("Falls der ursprüngliche Vorgang fehlt: zuerst die bereits versendete Anfrage erfassen. Der Hinweis bleibt bis dahin erhalten.","If the original case is missing, record the request already sent first. This finding will remain available."))+
    `<form id="match-mail" data-id="${esc(m.id)}">${select("ref",t("Versendeter Vorgang","Sent case"),options,rows.some(r=>r.ref===m.suggested_ref)?m.suggested_ref:m.candidates.length===1&&rows.some(r=>r.ref===m.candidates[0])?m.candidates[0]:"")}
      <label class="toggle"><input type="checkbox" name="confirm" required><span>${t("Ich habe das Original geprüft. Die Nachricht gehört zu diesem Vorgang.","I checked the original. This message belongs to the selected case.")}</span></label>
      <div class="buttons"><button type="submit" class="primary" ${m.legacy_format||m.kind==="unreadable"&&!m.attachments?"disabled":""}>${t("Zuordnen & erfassen","Match and record")}</button>${btn(t("Nicht relevant","Not relevant"),"unmatched-dismiss",m.id,"","flat")}</div></form>`);
}
async function matchMail(form){
  if(!form.elements.ref.value||!form.elements.confirm.checked) throw Error(t("Vorgang auswählen und Prüfung bestätigen.","Select a case and confirm the review."));
  await api("inbox/unmatched/"+form.dataset.id,{action:"assign",ref:form.elements.ref.value,confirm:true});
  $("#modal").close();await reload();
  toast(t("Antwort zugeordnet. Kein Versand.","Reply matched. No email sent."));
}
function recoverMailDialog(ref=""){
  const rows=D.rows.filter(r=>r.sent&&r.state!=="cancelled");
  dialog(t("Fehlende Antwort suchen","Find a missing reply"),
    note(t("Durchsucht die letzten 90 Tage nach diesem Vorgang. Auch zuvor ausgeblendete oder schon gelesene Antworten können wiedergefunden werden. Kein Versand und keine automatischen Falländerungen.","Search the last 90 days for this case. Previously dismissed or read replies may be recovered. No messages are sent and cases are not changed automatically."))+
    `<form id="recover-mail">${select("ref",t("Versendeter Vorgang","Sent case"),[["",t("Vorgang auswählen","Select a case")],...rows.map(r=>[r.ref,r.company+" · "+r.ref])],ref)}
    <label>${t("Originalbetreff (optional)","Original subject (optional)")}<input name="subject" maxlength="300" placeholder="${t("Betreff aus Gmail","Subject from Gmail")}" /></label>
    <div class="buttons"><button type="submit" class="primary">${t("Im Postfach suchen","Search mailbox")}</button></div></form>`);
}
async function recoverMail(form){
  if(!form.elements.ref.value) throw Error(t("Vorgang auswählen.","Select a case."));
  const result=await api("inbox/recover",{ref:form.elements.ref.value,subject:form.elements.subject.value.trim()});
  $("#modal").close();await reload();
  if(result.ids.length===1){await go("inbox",true);await unmatchedDialog(result.ids[0]);}
  else {await go("inbox",true);toast(result.ids.length?t("Passende Antworten im Posteingang gefunden.","Matching replies found in the inbox."):t("Keine zusätzliche Antwort gefunden. Betreff oder vorhandene Postfachnachrichten prüfen.","No additional reply found. Check the original subject or existing mailbox messages."));}
}
async function inboxMessage(id){
  const m=await api("inbox/message/"+encodeURIComponent(id));
  const company=D.rows.find(r=>r.ref===m.ref)?.company;
  dialog(m.display_subject||company||t("Postfachantwort","Mailbox reply"),
    line(t("Vorgang","Case"),esc(company||m.ref)+" · "+esc(m.ref))+
    line(t("Erfasst","Recorded"),date(m.at))+
    `<pre class="block">${esc(mailExcerpt(m))}</pre>`+mailDisplayNote(m)+
    btnRow(gmailSearch(m.ref)+btn(t("Vorgang öffnen","Open case"),"case",m.ref,"right","primary")));
}
function listRows(){
  const broker=view==="brokers", inbox=view==="inbox", activity=view==="activity";
  const pendingAI=new Set(D.ai_queue.refs);
  const rows=broker?brokerList:activity?D.activity:inbox?D.inbox.map(m=>({...m,r:D.rows.find(r=>r.ref===m.ref)})):
    D.rows.filter(r=>view!=="review"||r.review);
  const selected=rows.filter(r=>{
    const f={mail:!!r.email,form:broker?!r.email:r.form,skip:r.skip,new:!r.refs?.length&&!r.skip,
      aiReady:r.has_ai,aiWait:pendingAI.has(r.ref),empty:r.state==="no_record"&&!r.followup&&!r.disputed,checked:r.verified&&!r.followup,
      check:r.check_due,reminded:r.reminded,pending:r.pending,returned:r.followup,
      fail:!r.ok,ok:r.ok,review:r.review||r.r?.review,done:inbox?r.kind==="done":r.state==="done"&&!r.followup&&!r.disputed,draft:r.state==="draft",held:r.held,credit:r.channel==="credit",
      contacted:r.sent,cancelled:r.state==="cancelled",open:!r.held&&r.state!=="cancelled"&&(!r.settled||r.disputed),waiting:["sent","acknowledged","answered"].includes(r.state),late:r.overdue};
    const text=[r.ref,r.name,r.email,r.url,r.company,r.r?.company,r.summary,r.action,r.theirs,r.display_subject,r.display_excerpt,r.excerpt,words[r.kind]].join(" ");
    return (!filter||f[filter]||broker&&r.channel===filter)&&text.toLowerCase().includes(query.toLowerCase().trim());
  });
  const pages=Math.max(1,Math.ceil(selected.length/18));
  page=Math.min(pages,Math.max(1,page));
  const titles=broker?[t("Datenbroker","Data brokers"),t("Kontakt","Contact"),t("Anfragen","Requests"),t("Auswahl","Selection")]:activity?[t("Zeit","Time"),t("Aktion","Action"),t("Ergebnis","Result"),"Status"]:
    inbox?[t("Eingang","Received"),t("Broker","Broker"),t("Einordnung","Category"),t("Vorgang","Case")]:[t("Datenbroker","Data brokers"),"Status",t("Gesendet","Sent"),t("Antwort bis","Reply due")];
  function cells(r){
    const refLink=ref=>btn(ref,"case",ref,"","flat");
    if (broker) return [`<b>${esc(r.name)}</b><small>${esc(r.source)}${r.market?.length?" · "+esc(r.market.join(", ")):""}${r.checked?" · "+esc(r.checked):""}</small>${r.evidence?link(t("Quelle","Source"),r.evidence):""}${r.contact_source?link(t("Datenschutzkontakt","Privacy contact"),r.contact_source):""}`,esc(r.email||"")+(r.url?link(t("Website","Website"),r.url):"")||"–",
      r.refs.map(refLink).join("")||"–",`<small>${groups[r.channel]||""}</small>`+btnRow((r.catalog_email&&r.catalog_email!==r.email?btn(t("Aktuellen Kontakt prüfen","Review updated contact"),"catalog-contact",r.key,"","flat"):"")+(r.approved||((D.schedule.scope==="approved"||D.schedule.approval_only)&&["available","approved"].includes(r.channel))?
      btn(r.approved?t("Widerrufen","Revoke"):t("Freigeben","Approve"),"approve",r.key,"","flat"):"")+btn(r.skip?t("Aufnehmen","Include"):t("Auslassen","Skip"),"skip",r.key,"",r.skip?"warn":"flat"))];
    if (activity) return [date(r.at),esc(systemText(r.action)),esc(systemText(r.summary))+" "+(r.ref?refLink(r.ref):""),pill(r.ok?"OK":t("Fehler","Error"),r.ok?"green":"amber")];
    if (inbox) return [date(r.at),esc(r.r?.company||"–")+
      (r.display_subject?`<small>${esc(r.display_subject)}</small>`:""),pill(words[r.kind]||r.kind,r.r?.review?"amber":"")+
      `<small>${esc(mailExcerpt(r).slice(0,150))}</small>`,(r.source_key?btn(t("Nachricht lesen","Read message"),"inbox-message",r.source_key,"","flat"):"")+refLink(r.ref)];
    const ai=r.has_ai?t("<small>KI-Vorschlag vorhanden</small>","<small>AI suggestion available</small>"):pendingAI.has(r.ref)?t("<small>KI-Prüfung vorgemerkt</small>","<small>AI review queued</small>"):"";
    return [btn(r.company,"case",r.ref,"","flat company")+`<small>${esc(r.ref)} ${esc(r.theirs)}</small>`,statePill(r)+ai,date(r.sent,true),r.settled?"–":date(r.due,true)];
  }
  $("#rows").innerHTML=(selected.length?`<table><thead><tr>${titles.map(t=>`<th>${t}</th>`).join("")}</tr></thead>
    <tbody>${selected.slice((page-1)*18,page*18).map(r=>`<tr>${cells(r).map((c,i)=>`<td data-label="${titles[i]}"><div>${c}</div></td>`).join("")}</tr>`).join("")}</tbody></table>`:
    empty(query||filter?t("Keine passenden Einträge.","No matching records."):broker?t("Noch keine Broker geladen. Über „Liste aktualisieren“ starten.","No brokers loaded. Select “Refresh list” to get started."):t("Hier gibt es aktuell keine Einträge.","No entries yet.")))+
    `<div class="row footer"><span>${fmt(selected.length)}${t(" Einträge · Seite "," entries · Page ")}${page} ${t("von","of")} ${pages}</span>
      ${btnRow((page>1?btn(t("Zurück","Back"),"page","-1"):"")+(page<pages?btn(t("Weiter","Next"),"page","1"):""))}</div>`;
}
function laws() {
  return `<details><summary>${t("Rechtsgrundlagen der EU-Prüfung","EU legal references")}</summary><p>${t("Kurznotizen zur Orientierung. Eine Einzelfallprüfung kann erforderlich sein.","These notes are for guidance. Individual circumstances may need review.")}</p>
    ${Object.entries(D.law).map(([k,v])=>`<p><b>Art. ${esc(k)}</b> · ${esc(language==="en"?englishRules[k]||v:v)}</p>`).join("")}${link(t("DSGVO bei EUR-Lex","GDPR on EUR-Lex"),language==="en"?D.source.replace("/deu","/eng"):D.source)}</details>`;
}
function system(){
  const s=D.system;
  return heading(t("System & Wartung","System & maintenance"),t("Dienstzustand, Speicher und Version deines Containers.","Container service health, storage and version."),btn(t("Aktualisieren","Refresh"),"reload","","reload"))+
    `<div class="columns"><div class="stack">${card(t("Systemprüfung","System check"),
      line(t("Webdienst","Web service"),pill(t("Erreichbar","Reachable"),"green"))+line(t("Letztes Timersignal","Last timer signal"),date(s.heartbeat))+
      line(t("Datenordner","Data folder"),pill(s.private?t("Privat","Private"):t("Rechte prüfen","Check permissions"),s.private?"green":"amber"))+
      line(t("Datenschlüssel","Data key"),s.external_key?t("Vom CT bereitgestellt","Provided by container"):t("Lokale Schlüsseldatei","Local key file"))+
      line(t("Freier Speicher","Free disk space"),fmt(s.free_mb)+" MiB")+line(t("Zeitzone","Time zone"),esc(D.schedule.timezone))+
      note(t("Der Zeitgeber prüft jede Minute. Bei mehr als 15 Minuten ohne Signal den Dienst im CT prüfen.","The timer runs every minute. Check the service if no signal arrives for 15 minutes."),"time"))}
    ${card(t("Installation","Installation"),line(t("Zweig","Branch"),esc(s.branch))+line(t("Aktueller Stand","Current version"),esc(s.version.slice(0,12)||t("Entwicklung","Development")))+
      line(t("Letzte Update-Sicherung","Latest update backup"),esc(s.backup||t("Keine vermerkt","None recorded")))+
      `<p>${t("Die Prüfung fragt nur den Versionsstand des Zweigs bei GitHub ab. Für das Update im CT als root ausführen.","The check requests the branch revision from GitHub. Run this command as root in the container to update.")}</p>
      <code class="block">privacy-desk-update</code><p id="update-info"></p>`+
      btn(t("Auf Updates prüfen","Check for updates"),"update","","reload","primary"))}</div><div class="stack">
    ${D.ai.enabled?resourceCard():""}
    ${card(t("Manuell ausführen","Run manually"),["inbox","daily","weekly","refresh"].map(k=>btn(words[k],"run",k,"play","wide")).join("")+
      t("<p>Bei aktiver Automatik kann ein manueller Lauf auch freigegebene Briefe mit Zusatzangaben versenden. Das Versandlimit gilt weiterhin.</p>","<p>With automation on, a manual run can also send approved letters with extra details. The sending limit applies.</p>"))}
    ${card(t("Sicherung & Rückkehr","Backup and rollback"),t("<p>Updates sichern Daten verschlüsselt. Eine Rückkehr ist nur zu kompatiblen Versionen möglich.</p><code class='block'>privacy-desk-update --rollback</code><p>Versandhistorie vor jeder Datenwiederherstellung abgleichen.</p>","<p>Updates create an encrypted data backup. Only compatible versions support rollback.</p><code class='block'>privacy-desk-update --rollback</code><p>Reconcile sent mail before restoring data.</p>"))}
    </div></div>`;
}
function settings(){
  const s=D.schedule;
  return heading(t("Einstellungen","Settings"),t("Zugang, Profil, Postfach und Automatik verwalten.","Manage access, profile, inbox and automation."),btn(t("Assistent öffnen","Open wizard"),"setup","","settings","primary"))+
    `<div class="columns"><div class="stack">${card(t("Datenschutzprofil","Privacy profile"),line("Name",esc(D.profile.name||"–"))+line(t("Absender","Sender"),esc(D.profile.email||"–"))+
    line(t("Weitere Adressen","Other addresses"),fmt(Math.max(0,profileEmails().length-1)))+
    line(t("Rechtsraum","Jurisdiction"),D.profile.place==="eu"?t("Deutschland / EU / EWR","Germany / EU / EEA"):esc(D.profile.place)),btn(t("Bearbeiten","Edit"),"setup","0","","flat"))}
    ${card(t("Gmail","Gmail"),line(t("Verbindung","Connection"),pill(mailText(),mailReady()?"green":""))+line(t("Zuletzt geprüft","Last checked"),date(D.mail.verified))+
      btnRow(btn(t("Verbindung testen","Test connection"),"test-mail")+(D.mail.configured?btn(t("Zugang entfernen","Remove credentials"),"remove-mail","","","warn"):"")),btn(t("Einrichten","Set up"),"setup","1","","flat"))}
    ${card(t("Lokale KI","Local AI"),line(t("Modell","Model"),esc(D.ai.model||t("Aus","Off")))+line(t("Server","Server"),esc(D.ai.enabled?D.ai.endpoint:"–"))+line(t("Geprüft","Verified"),date(D.ai_test))+
      line(t("Automatische Prüfung","Automatic review"),D.ai.automatic?(D.ai.automatic_excerpt?t("Mit maskiertem Auszug","With masked excerpt"):t("Nur Status und Kategorie","Status and category only")):t("Aus","Off")),btn(t("Bearbeiten","Edit"),"setup","3","","flat"))}
    </div><div class="stack">${card(t("Zeitplan","Schedule"),line(t("Postfach","Mailbox"),s.read_inbox?t(`Alle ${s.inbox_minutes} Min.`,`Every ${s.inbox_minutes} minutes`):t("Aus","Off"))+
      line(t("Fristen prüfen","Check deadlines"),cadence(s,true))+line(words.weekly,cadence(s))+
      line(t("Neue Schreiben","New letters"),s.weekly_limit+t(" je Zeitraum"," per period"))+line(t("Versand","Delivery"),s.send_automatically?t("Automatisch","Automatic"):t("Entwürfe","Drafts"))+
      line(t("Erinnerungen","Reminders"),s.reminders&&s.reminder_limit?t("Aktiviert","Enabled"):t("Aus","Off"))+btnRow(s.enabled?btn(t("Pausieren","Pause"),"pause","","pause"):btn(t("Aktivierung prüfen","Review activation"),"setup","4","play","primary")),
      btn(t("Bearbeiten","Edit"),"setup","2","","flat"))}
      ${card(t("Sicherheit & Zugang","Security & access"),note(t("Deine Sitzung endet nach 12 Stunden. Eine Passwortänderung meldet andere Geräte ab.","Your session expires after 12 hours. Changing your password signs out other devices."))+btnRow(btn(t("Passwort ändern","Change password"),"password","","lock"),btn(t("Abmelden","Sign out"),"logout","","logout")))}
      ${card(t("Weitere Funktionen","More features"),t("<p>Formulare, Plattformen, Kontaktregeln und Werkzeuge der ursprünglichen Anwendung.</p>","<p>Forms, platforms, contact rules and advanced tools.</p>")+btn(t("Werkzeuge öffnen","Open tools"),"tools","","settings"))}</div></div>`+laws();
}
function wizard(){
  const p=D.profile, s=selectedPlan||D.schedule, a=D.ai;
  const places=tools.find(t=>t.name==="fdb_setup").choices.place.map(o=>[o.value,o.value==="eu"?t("Deutschland / EU / EWR","Germany / EU / EEA"):o.label]);
  const data=Object.entries(p.place==="eu"?{[t("Absender","Sender")]:p.email,[t("Briefsprache","Letter language")]:p.letter_language||"en"}:
    {Name:p.name,"E-Mail":p.email,[t("Weitere","Other addresses")]:p.email2,[t("Ort","Location")]:[p.city,p.region,p.country].filter(Boolean).join(", ")}).filter(([,v])=>v);
  const title=[t("Dein Datenschutzprofil","Your privacy profile"),t("Gmail verbinden","Connect Gmail"),t("Läufe planen","Schedule tasks"),t("Lokale KI einrichten","Set up local AI"),t("Einstellungen prüfen","Review settings")][step];
  const intro=[t("Für EU-Standardbriefe genügen ein Kürzel, deine Absenderadresse und der Rechtsraum.","For EU broker letters you can use a profile alias, sender address and jurisdiction."),t("Die Anmeldung wird für Versand und Empfang getestet. Dabei geht keine Nachricht raus.","We test sign-in for sending and receiving. No message is sent."),
    t("Du bestimmst, wie oft Privacy Desk arbeitet und welche Standardpost es versenden darf.","Choose how often Privacy Desk runs and which standard letters it can send."),
    t("Dieser Schritt ist optional. Standardanfragen und Fristen funktionieren auch ohne KI.","This step is optional. Standard letters and deadlines work without AI."),
    t("Prüfe die Zusammenfassung und entscheide, ob Privacy Desk im Hintergrund arbeiten darf.","Review the settings and decide whether Privacy Desk may run in the background.")][step];
  let main="",side="",action=t("Weiter","Next");
  if(step===0){
    main=(D.schedule.enabled?note(t("Profiländerungen erst nach einer Pause. ","Pause automation before changing your profile. ")+btn(t("Pausieren","Pause"),"pause","","pause","flat"),"alert"):"")+
      field("name",t("Profilname · für EU-Standardbriefe genügt ein Kürzel","Profile name · an alias is enough for EU broker letters"),p.name,"text",'required autocomplete="off" spellcheck="false" maxlength="160"')+
      field("email",t("Absenderadresse","Sender address"),p.email,"email",'required autocomplete="off" spellcheck="false"')+
      select("place",t("Rechtsraum","Jurisdiction"),places,p.place||"eu")+
      select("letter_language",t("Sprache der EU-Standardbriefe","EU broker letter language"),[["en","English"],["de","Deutsch"]],p.letter_language||"en")+
      `<label>${t("Frühere E-Mail-Adressen · optional","Previous email addresses · optional")}<textarea name="email2" rows="3" maxlength="5200" spellcheck="false" autocomplete="off">${esc((p.email2||"").split(", ").join("\n"))}</textarea>
      <small>${t("Bis zu 20 eigene Adressen. Trenne sie durch Zeilenumbruch, Komma oder Semikolon. Für EU-Broker bestimmst du die Auswahl pro Schreiben.","Up to 20 of your own addresses. Separate by line break, comma or semicolon. Choose what to share per EU broker letter.")}</small></label>
      ${toggle("reply_only",t("Absender nur für Antworten nutzen","Use sender only for replies"),p.reply_only,t("Von jedem Empfänger sichtbar. Für die Zuordnung wählst du mindestens eine frühere Adresse je Schreiben. Nur mit Einzelfreigaben.","Recipients still see the sender. Choose at least one previous address per letter for identification. Requires individual approvals."))}
      <details ${p.city||p.region||p.country||p.alias_domain?"open":""}><summary>${t("Zusätzliche Angaben · optional","Optional details")}</summary>
      ${field("alias_domain",t("Eigene Catch-all-Domain · nur manuelle Entwürfe","Your catch-all domain · manual drafts only"),p.alias_domain)}<small>${t("Für Gmail leer lassen. Bei manueller Nutzung den richtigen Absender im Mailprogramm wählen.","Leave empty for Gmail. For manual letters, select the correct sender in your mail app.")}</small>${field("city",t("Ort","City"),p.city)}${field("region",t("Region","Region"),p.region)}${field("country",t("Land","Country"),p.country)}</details>`;
    side=card(t("Welche Daten gehen raus?","Which data leaves my server?"),note(t("Standardmäßig sehen EU-Broker nur Absender und Referenz. Zusätzliche Adressen und Profilname brauchen eine Auswahl im Schreiben. Andere Rechtsräume und Plattformen können weitere Angaben enthalten.","By default, EU brokers see only your sender and reference. Extra addresses and your profile name need selection per letter. Other jurisdictions and platforms may include more details."))+
      t("<p>Der Rechtsraum bestimmt den Brieftext. Eine Adresse, Telefonnummer oder Ausweiskopie ist hier nicht erforderlich.</p>","<p>Your jurisdiction determines the letter. You do not need a street address, phone number or ID.</p>")+
      t("<p>Für die Gmail-Automatik muss die Absenderadresse mit dem Gmail-Konto übereinstimmen.</p>","<p>Automated delivery requires the sender to match the Gmail account.</p>"),icon("person"));
  } else if(step===1){
    main=field("address",t("Gmail-Adresse","Gmail address"),p.email||D.mail.address,"email","required")+
      field("app_password",t("Google-App-Passwort","Google app password"),"","password",`autocomplete="new-password" placeholder="${D.mail.configured?t("Leer lassen zum Beibehalten","Leave empty to keep it"):t("16 Zeichen","16 characters")}"`)+
      note(t("Verschlüsselt im CT gespeichert. Das normale Google-Passwort wird nicht benötigt.","Encrypted in the container. Your regular Google password is not needed."))+
      btn(t("Ohne Gmail fortfahren","Continue without Gmail"),"no-mail","","","flat");
    side=card(t("Google vorbereiten","Prepare Google"),`<ol><li>${t("Bestätigung in zwei Schritten im Google-Konto einschalten.","Enable two-step verification in your Google account.")}</li>
      <li>${t("App-Passwort für „Privacy Desk“ erzeugen.","Create an app password for Privacy Desk.")}</li><li>${t("Code hier eingeben. Leerzeichen werden entfernt.","Enter it here. Spaces will be removed.")}</li></ol>${link(t("Google-App-Passwörter","Google app passwords"),"https://myaccount.google.com/apppasswords")}
      <p>${t("Bei manchen Google-Konten ist diese Funktion gesperrt. Tuta bleibt manuell nutzbar.","Some Google accounts disable this option. You can still use Tuta manually.")}</p>`,icon("inbox"));
    action=t("Testen & weiter","Test and continue");
  } else if(step===2){
    const number=(key,label,min=1)=>field(key,label,s[key]??s.weekly_limit,"number",`min="${min}" step="1" required`);
    main=`<h3>${t("Wie viele Anfragen?","How many requests?")}</h3><div class="pair">
      ${number("weekly_limit",t("Neue E-Mails je Zeitraum","New emails per period"))}
      ${number("form_limit",t("Offene Formularentwürfe","Pending form drafts"),0)}</div>
      <small>${t("0 Formulare schaltet die Vorbereitung ab. Bereits vorbereitete bleiben verfügbar.","Set forms to 0 to stop preparing new drafts. Existing drafts remain available.")}</small>
      <h3>${t("Wann starten?","When to run")}</h3>
      ${number("batch_minutes",t("Abstand in Minuten · 0 für wöchentlich","Minutes between runs · 0 for weekly"),0)}
      <small>${t("60 = stündlich, 1440 = täglich. Bei 0 zählt die Woche ab Montag.","60 = hourly, 1440 = daily. With 0, the week starts on Monday.")}</small>
      <div id="week-fields" ${s.batch_minutes?"hidden":""}><div class="pair">
      ${select("weekday",t("Wochentag","Day of week"),days.map((d,i)=>[i,d]),s.weekday)}
      ${field("time",t("Uhrzeit","Time"),s.time,"time","required")}</div></div>
      <h3>${t("Was darf automatisch rausgehen?","What can be sent automatically?")}</h3>`+toggle("send_automatically",t("Standardanfragen automatisch versenden","Send standard requests automatically"),s.send_automatically,t("Nur geprüfte Listeneinträge. Persönlich freigegebene Schreiben können Zusatzangaben enthalten.","Only eligible contacts. Letters approved individually may include extra details."))+
      select("scope",t("Empfänger der Automatik","Automatic recipients"),[["approved",t("Nur persönlich freigegebene Kontakte","Only contacts I approve")],...(p.reply_only?[]:[["catalog",t("Alle geeigneten Listenkontakte","All eligible catalog contacts")]])],s.scope)+
      note(t("Jede Mail offenbart die Absenderadresse. Gib unter Datenbroker die passenden Empfänger frei. Bei der gesamten Liste können auch Firmen deine Adresse erfahren, die sie bisher nicht kannten.","Every email reveals your sender address. Approve recipients under Data brokers. Contacting the entire catalog may give your address to companies that never had it."),"alert")+
      toggle("reminders",t("Einmal an offene Anfragen erinnern","Remind once about open requests"),s.reminders,t("Nach Fristprüfung und erfolgreichem Postfachabruf.","After checking deadlines and successfully retrieving mail."))+
      toggle("read_inbox",t("Postfach automatisch prüfen","Check mailbox automatically"),s.read_inbox)+
      `<details><summary>${t("Weitere Intervalle und Limits","Other intervals and limits")}</summary><div class="pair">
        ${number("inbox_minutes",t("Postfach alle … Minuten","Inbox every … minutes"))}
        ${number("reminder_limit",t("Erinnerungen je Lauf · 0 für aus","Reminders per run · 0 for off"),0)}
        ${number("deadline_minutes",t("Fristen alle … Minuten · 0 für täglich","Deadlines every … minutes · 0 for daily"),0)}
        <div id="daily-field" ${s.deadline_minutes?"hidden":""}>${field("daily_time",t("Tägliche Prüfung um","Daily check at"),s.daily_time,"time","required")}</div>
        ${number("recheck_days",t("Nachkontrolle nach … Tagen","Recheck after … days"))}
        ${number("defer_days",t("Aufgabe zurückstellen für … Tage","Defer tasks for … days"))}
        ${number("ai_minutes",t("KI-Prüfung frühestens alle … Minuten","Minimum minutes between scheduled AI reviews"))}
        ${field("timezone",t("Zeitzone","Time zone"),s.timezone,"text","required")}</div></details><details>
        <summary>${t("Eigene Antworttexte","Custom replies")}</summary>${toggle("custom_replies",t("Eigene Antworten einzeln freigeben","Allow individual approval of custom replies"),s.custom_replies,t("Eigene Texte können private Angaben enthalten. Ausgeschaltet sind nur feste Vorlagen erlaubt.","Custom text may contain private data. Leave off to allow fixed templates only."))}</details>`;
    if(D.setup) action=t("Zeitplan prüfen","Review schedule");
    side=card(t("Sicherheitsregeln","Safety rules"),note(t("Sonderfälle bleiben gesperrt, bis du sie prüfst.","Special cases stay blocked until you review them."))+
      t("<p>Bei einem eigenen Intervall zählt der Versand der letzten X Minuten, auch bei manuellem Start. Vor jedem automatischen Versand wird das Postfach geprüft. Kurze Abstände können Anbieterlimits auslösen.</p>","<p>Custom intervals count first emails sent in the last X minutes, including manual runs. The inbox is checked before automatic delivery. Short intervals may hit provider limits.</p>")+
      t("<p>Formulare, CAPTCHA, Identitätsnachweise und frei formulierte Antworten werden nie automatisch versendet.</p>","<p>Forms, CAPTCHAs, identity documents and custom replies are never sent automatically.</p>"),icon("time"));
  } else if(step===3){
    main=aiFields(a);
    side=aiSide();
  } else {
    main=line(t("Profil","Profile"),esc(p.name||t("Fehlt","Missing")))+line(t("Gmail","Gmail"),pill(mailText(),mailReady()?"green":""))+
      line(t("Postfach","Mailbox"),s.read_inbox?t(`Alle ${s.inbox_minutes} Min.`,`Every ${s.inbox_minutes} minutes`):t("Manuell","Manual"))+line(t("Fristen","Deadlines"),cadence(s,true))+
      line(words.weekly,cadence(s))+line(t("Versand","Delivery"),s.send_automatically?t(`Automatisch · max. ${s.weekly_limit} neu`,`Automatic · up to ${s.weekly_limit} new`):t("Nur Entwürfe","Drafts only"))+
      line(t("Formularentwürfe","Form drafts"),fmt(s.form_limit??s.weekly_limit))+line(t("Erinnerungen je Lauf","Reminders per run"),s.reminders?s.reminder_limit:0)+
      line(t("Empfänger","Recipients"),esc(scopeNote(s)))+line(t("Erinnerungen","Reminders"),s.send_automatically&&s.reminders&&s.reminder_limit?t("Einmalig","Once"):t("Manuell","Manual"))+line(t("KI","AI"),esc(a.enabled?a.model:t("Aus","Off")))+
      line(t("Zeitgeber","Scheduler"),pill(D.system.timer?t("Erreichbar","Reachable"):t("Noch kein Signal","No signal yet"),D.system.timer?"green":"amber"))+
      (!D.system.timer?note(t("Ohne Timersignal ist der automatische Betrieb nicht bestätigt. Unter System & Wartung prüfen.","Automated operation has not been confirmed. Check System & maintenance."),"alert"):"")+
      line(t("Eigene Antworttexte","Custom replies"),s.custom_replies?pill(t("Einzelfreigabe","Individual approval"),"amber"):pill(t("Gesperrt","Blocked"),"green"))+
      toggle("activate",t("Automatik aktivieren","Enable automation"),s.enabled,t("Der erste Versand erfolgt zum nächsten Termin oder durch einen bestätigten manuellen Lauf.","First delivery takes place at the next scheduled time or during a confirmed manual run."));
    side=card(t("Daten im Schreiben","Letter details"),data.map(([k,v])=>line(k,esc(v))).join("")+
      note(t("Für einzeln freigegebene Briefe können zusätzliche Adressen und dein Profilname hinzukommen. Prüfe die Versandvorschau unter Fortschritt.","Letters you approve individually may also include previous addresses and your profile name. Check the delivery preview under Progress.")),icon("send"));
    action=t("Einrichtung speichern","Save setup");
  }
  return heading(t("Einrichtung","Setup"),t(`Schritt ${step+1} von 5`,`Step ${step+1} of 5`),btn(t("Zur Übersicht","Overview"),"go","overview"))+
    `<div class="steps">${steps.map((t,i)=>`<div class="${i===step?"current":i<step?"past":""}"><b>${i<step?icon("check"):i+1}</b><span>${t}</span></div>`).join("")}</div>
    ${D.schedule.migration?note(t("Bisherige Konfiguration übernommen. Bitte Gmail testen und die Automatik erneut aktivieren.","Previous configuration imported. Test Gmail and re-enable automation."),"alert"):""}
    <div class="columns setup"><article><h2>${title}</h2><p>${intro}</p><form id="wizard">${main}
    <div class="row footer">${step?btn(t("Zurück","Back"),"back"):"<span></span>"}<button type="submit" class="primary">${action}${icon("right")}</button></div></form></article>
    <div class="stack">${side}</div></div>`;
}
const extraNumbers=["batch_minutes","deadline_minutes","ai_minutes","form_limit","reminder_limit","defer_days"];
const fields=[...extraNumbers,"approval_only","weekly_limit","time","weekday","timezone","read_inbox","daily_time","inbox_minutes","send_automatically","reminders","custom_replies","scope","recheck_days"];
const scheduleData=s=>Object.fromEntries(fields.map(k=>[k,s[k]]));
async function advance(form){
  const f=form.elements, data=Object.fromEntries(new FormData(form));
  if(step===0){
    const args=Object.fromEntries(Object.entries(data).filter(([k,v])=>k!=="reply_only" && v.trim()));
    if(args.email2) args.email2=args.email2.split(/[\s,;]+/).filter(Boolean).join(", ");
    if (f.reply_only.checked) args.reply_only="yes";
    if(!D.schedule.enabled) await api("profile",args);
    else if (args.letter_language!==(D.profile.letter_language||"en") || ["name","email","email2","alias_domain","city","region","country","place","reply_only"].some(k=>
      (args[k]||"")!==(k==="reply_only"?D.profile[k]?"yes":"":D.profile[k]||""))) throw Error(t("Vor Profiländerungen zuerst die Automatik pausieren.","Pause automation before editing your profile."));
  }
  if(step===1) {
    await api("mail",data);
    f.app_password.value="";
    toast(t("SMTP und IMAP erfolgreich geprüft.","SMTP and IMAP checks passed."));
  }
  if(step===2) {
    const plan=scheduleData(data);
    plan.approval_only=!!D.schedule.approval_only&&!f.send_automatically.checked;
    for(const k of [...extraNumbers,"weekly_limit","weekday","inbox_minutes","recheck_days"]) plan[k]=Number(data[k]);
    for(const k of ["send_automatically","read_inbox","reminders","custom_replies"]) plan[k]=f[k].checked;
    if(plan.send_automatically && (!plan.read_inbox || D.profile.place!=="eu" || (D.profile.reply_only&&plan.scope!=="approved") || !mailReady())) throw Error(t("Für den Automatikversand EU-Profil, Gmail-Test und Postfachabruf aktivieren.","Automatic delivery requires an EU profile, a Gmail sender address, a successful test and inbox checks."));
    if(plan.read_inbox&&!mailReady()) throw Error(t("Gmail zuerst testen oder Postfachabruf deaktivieren.","Test Gmail first or disable inbox retrieval."));
    selectedPlan={...plan,enabled:D.schedule.enabled};
    if(D.setup) step=3;
  }
  if(step===3) await api("ai/settings",aiForm(f));
  if(step===4){
    if(!D.profile.name) throw Error(t("Bitte zuerst ein Profil einrichten.","Set up your profile first."));
    if((selectedPlan||D.schedule).custom_replies&&!D.schedule.custom_replies &&
       !confirm(t("Freie Antworten zulassen? Du musst jede Mail selbst auf private Angaben prüfen und einzeln freigeben.","Enable custom replies? You must check each message for personal details and approve it individually."))) return;
    if(f.activate.checked && (selectedPlan||D.schedule).send_automatically && (selectedPlan||D.schedule).scope==="catalog" &&
       !confirm(t("Die gesamte geeignete Liste anschreiben und dabei deine Absenderadresse auch bisher unbekannten Firmen mitteilen?","Contact all eligible recipients even if some companies may learn your address for the first time?"))) return;
    await api("automation",{...scheduleData(selectedPlan||D.schedule),enabled:f.activate.checked,complete:true},"PUT");
    selectedPlan=null;
    return go("overview",true);
  }
  step++; await reload(); window.scrollTo(0,0);
}
const formTasks=()=>D.tasks.items.filter(i=>i.kind==="form"&&i.source==="case"&&!i.until);
const formButton=()=>btn(t("Formulare bearbeiten","Process forms")+(formTasks().length?" · "+fmt(formTasks().length):""),"forms","","right");
async function nextForm(){
  const item=formTasks()[0];
  if(item) return openCase(item.ref);
  $("#modal").close();
  toast(t("Keine weiteren Formulare bereit. Prüfe bei Bedarf das Formularlimit und zurückgestellte Aufgaben.","No more forms ready. Check your form limit and deferred tasks if needed."));
}
function formDialog(r,stop){
  const list=formTasks(), item=list.find(i=>i.ref===r.ref);
  const url=r.catalog_form||r.form_url;
  let host="";
  try{const u=new URL(url);if(u.protocol==="https:"&&!u.username&&!u.password) host=u.hostname;}catch{}
  const approved=host&&r.catalog_form===url&&r.form_url===url;
  const copy=t("Antrag kopieren","Copy request");
  const open=host?link(t("Formular öffnen","Open form"),url):"";
  const shortcut=approved?link(t("Kopieren & Formular öffnen","Copy and open form"),url).replace('<a ','<a data-copy-form '):"";
  dialog(r.company,
    (r.sent?note(t("Der Anbieter verweist auf ein Formular. Prüfe seine Antwort und die Zielseite.","The provider appears to request a form. Check the reply and destination."))+`<pre>${esc(mailExcerpt(r))}</pre>`:"")+
    line(t("Noch offen","Still to do"),fmt(list.length))+line(t("Vorgang","Case"),esc(r.ref))+
    (host?line(t("Zielseite","Destination"),esc(host)):note(t("Keine HTTPS-Adresse verfügbar. Prüfe die Website des Anbieters selbst.","No HTTPS address available. Verify the provider website yourself."),"alert"))+
    (!approved&&host?note(t("Adresse nicht im aktuellen Katalog bestätigt. Prüfe die Domain vor dem Öffnen.","Address not confirmed in the current catalog. Verify the domain before opening."),"alert"):"")+
    `<p>${t("Füge den Antrag auf der Anbieterseite ein. Prüfe die Pflichtfelder und sende dort selbst ab.","Paste the request on the provider’s page. Check required fields and submit there yourself.")}</p>
    <textarea id="form-text" readonly rows="6" aria-label="${t("Antrag","Request")}">${esc(r.form_body)}</textarea>`+
    (shortcut?btnRow(shortcut)+`<details><summary>${t("Kopieren oder Öffnen einzeln","Copy or open separately")}</summary>${btnRow(btn(copy,"copy-form")+open)}</details>`:btnRow(btn(copy,"copy-form")+open))+
    (approved?btn(t("Pflichtfelder vorab prüfen","Check required fields"),"inspect-form","","","flat"):"")+
    '<div id="field-report" role="status"></div>'+
    `<h3>${t("Wie ist es ausgegangen?","What happened?")}</h3>`+
    btnRow(btn(t("Abgeschickt – weiter","Submitted · next"),"decide","mark","","primary")+
    btn(t("Ausweis verlangt","ID requested"),"form-id")+
    (item?btn(t("Später – weiter","Later · next"),"form-later",item.id):"")+stop)+
    `<details><summary>${t("Verlauf","History")}</summary>${r.log.map(entry=>`<p>${esc(systemText(entry))}</p>`).join("")}</details>`);
}
async function copyForm(){
  const area=$("#form-text");
  const manual=()=>{area.focus();area.select();return document.execCommand?.("copy");};
  let copied=false;
  try{
    if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(area.value);copied=true;}
    else copied=manual();
  }catch{try{copied=manual();}catch{}}
  if(area.isConnected) $("#feedback").textContent=copied?t("Antrag kopiert.","Request copied."):t("Bitte den markierten Text selbst kopieren.","Copy the selected text manually.");
}
async function inspectForm(){
  const report=$("#field-report"), ref=current.ref;
  if(!confirm(t("Der Server ruft diese Katalogseite ohne Profilangaben ab. Der Anbieter sieht die Server-IP. Fortfahren?","The server will fetch the catalog page without profile data. The provider sees the server IP. Continue?"))) return;
  const {result}=await api("tools/fdb_check_form",{arguments:{ref},confirm_fetch:true});
  const fresh=await api("cases/"+encodeURIComponent(ref));
  if(!report.isConnected) return;
  caseDialog(fresh);
  if(!$("#field-report")) return;
  const labels={name:"Name",city:"Ort",region:"Region",country:"Land",email:"E-Mail","identity document":"Ausweis","photo of you":"Foto","file upload":"Datei",phone:"Telefon"};
  const required=new Set([...(result.needs||[]),...(result.fields||[]).filter(f=>f.required==="yes"&&f.asks).map(f=>f.asks)]);
  const names=[...required].map(k=>t(labels[k]||k,k)).join(", ");
  $("#field-report").textContent=(names?t("Erkannte Pflichtangaben – ","Detected requirements – ")+names:t("Keine Pflichtfelder sicher erkannt.","No required fields identified reliably."))+
    t(" Bitte auf der Seite nachprüfen. Dynamische Felder können fehlen."," Verify on the page. Dynamic fields may be missing.");
}
function caseDialog(r){
  current=r;
  const decision=(label,action,style="")=>btn(label,"decide",action,"",style);
  const stop=r.pending||r.followup?"":decision(t("Vorgang beenden","Stop case"),"cancel","warn");
  if(r.state==="cancelled") return dialog(r.company,
    note(t("Beendet. Es folgen keine automatischen Nachrichten oder Nachkontrollen. Bereits verschickte Anfragen bleiben beim Anbieter.","Stopped. No automatic messages or rechecks will follow. Requests already sent remain with the provider."))+
    line(t("Vorgang","Case"),esc(r.ref))+line(t("Versendet","Sent"),date(r.sent))+
    btnRow(decision(t("Zur Prüfung wieder öffnen","Reopen for review"),"restore"))+
    `<details><summary>${t("Verlauf","History")}</summary>${r.log.map(entry=>`<p>${esc(systemText(entry))}</p>`).join("")}</details>`);
  if(r.form&&!r.pending) return formDialog(r,stop);
  const reviewBtn=D.ai.enabled&&r.law==="gdpr"?btn(t("KI-Prüfung","AI review"),"ai",r.ref,"review")+
    (D.second_ai?btn(t("Zweitmeinung","Second opinion"),"second-ai",r.ref,"review"):""):"";
  let html=`<div class="row">${statePill(r)}<code>${esc(r.ref)}</code>${stop}</div>`+
    line(t("Empfänger","Recipient"),esc(r.to||t("Kein E-Mail-Kontakt","No email contact")))+line(t("Antwort bis (geschätzt)","Estimated reply deadline"),date(r.due))+
    (r.theirs?line(t("Broker-Referenz","Broker reference"),esc(r.theirs)):"")+
    `<details ${!r.sent?"open":""}><summary>${esc(r.subject)}</summary><pre>${esc(r.body)}</pre></details>`;
  if(r.held) html+=note(t("Dieser alte Entwurf ist gesperrt: Deutschlandbezug oder Datenschutzkontakt nicht belegt.","This historical draft is held: German market or privacy contact unverified."),"alert");
  if(r.documents) html+=card(t("Anhänge","Attachments"),esc(String(r.documents.count))+" · "+(r.documents.status==="text"?t("Text lokal extrahiert; Original im Postfach.","Text extracted locally; original in mailbox."):t("Nicht vollständig lesbar; Original im Postfach prüfen.","Manual review of original required.")));
  if(r.related?.length) html+=card(t("Erwähnte Unternehmen prüfen","Review mentioned companies"),r.related.map(x=>line(esc(x.name),btn(t("Datenbroker öffnen","Open broker"),"go","brokers","right","flat"))).join("")+note(t("Erwähnungen sind kein Nachweis einer Datenweitergabe.","Mentions are not proof of data disclosure.")));
  if(r.complaint) html+=card(t("Beschwerdeentwurf (Art. 77 DSGVO)","Complaint draft (Art. 77 GDPR)"),"<pre>"+esc(r.complaint)+"</pre>"+note(t("Sachverhalt, Zuständigkeit und Belege vor Einreichung prüfen. Kein automatischer Versand.","Verify facts, authority and evidence before submitting. No automatic delivery."))+link(t("BayLDA – zuständige Behörde prüfen","BayLDA – check competent authority"),"https://www.lda.bayern.de/de/beschwerde.html"));
  if(D.approvals.some(m=>m.ref===r.ref)) html+=btnRow(btn(t("Versandfertige E-Mail prüfen","Review ready email"),"approval-preview",r.ref,"send","primary"));
  if(r.disclosure) html+=line(r.sent?t("Im Anschreiben mitgeteilt","Shared in first letter"):t("Für diesen Brief ausgewählt","Selected for this letter"),sharedDetails(r.disclosure));
  for(const entry of r.shared) html+=line(t("Ergänzung versendet","Supplement sent"),sharedDetails(entry));
  if(r.can_select) html+=btnRow(btn(r.sent?t("Frühere Adressen oder Namen nachreichen","Supply previous addresses or name"):t("Adressen und Namen auswählen","Choose addresses and name"),"letter-case","","person"));
  if(r.settled&&((r.shared||[]).length||r.disclosure?.aliases.length)) html+=note(t("Eine allgemeine Bestätigung sagt nicht, welche früheren Adressen geprüft wurden. Prüfe die Antwort vor dem Abschluss deiner Nachkontrolle.","A general confirmation does not tell you which previous addresses were checked. Read the reply before recording your own review."),"alert");
  if(r.kind) html+=`<h3>${esc(words[r.kind]||r.kind)}</h3>${r.display_subject?`<p><b>${esc(r.display_subject)}</b></p>`:""}<pre>${esc(mailExcerpt(r))}</pre>`+mailDisplayNote(r)+(["click_link","use_form","unconfirmed","stranger","unreadable"].includes(r.kind)?btnRow(gmailSearch(r.theirs)||gmailSearch(r.ref)):"");
  if(r.pending){
    html+=note(t("Zustellung unklar. Vor der Entscheidung im Gmail-Ordner „Gesendet“ nachsehen. Keine automatische Wiederholung.","Delivery uncertain. Check Sent in Gmail before deciding. There is no automatic retry."),"alert")+
      line(t("Versandversuch","Delivery attempt"),date(r.pending.at))+line(t("Message-ID","Message ID"),esc(r.pending.id))+
      btnRow(decision(t("War versendet","Already sent"),"sent")+decision(t("Sicher nicht versendet","Definitely not sent"),"not_sent","warn"));
  }else if(r.state==="id_wall"&&!r.sent){
    html+=note(t("Schließe das Formular, wenn du keinen Ausweis hochladen möchtest. Über einen unabhängig geprüften Kontakt kannst du die folgende Rückfrage stellen. Erst den tatsächlich eingereichten Datenschutzantrag als versendet vermerken.",
      "Close the form if you do not want to upload ID. Use the question below through an independently verified contact. Record delivery only after submitting the actual privacy request."),"alert")+
      (r.suggestion?`<h3>${t("Vorlage zum Kopieren","Template to copy")}</h3><pre>${esc(r.suggestion)}</pre>`:"")+
      btnRow(decision(t("Zurück zum Formular","Return to form"),"resume_form")+decision(t("Antrag extern eingereicht","Request submitted externally"),"mark"));
  }else if(!r.sent||r.form){
    html+=(r.can_minimize&&!r.disclosure?note(t("Älterer Entwurf mit abweichendem Text. Für Gmail zuerst durch einen Standardbrief ersetzen.","Older draft with different content. Replace with a standard letter before using Gmail.")+btn(t("Minimieren","Minimize"),"decide","minimal"),"alert"):"")+
      btnRow((r.form && r.form_url?link(t("Formular öffnen","Open form"),r.form_url):"")+decision(t("Extern versendet","Sent externally"),"mark")+
      (r.form?btn(t("Nachweis gefordert","Proof requested"),"id",r.ref):reviewBtn+(mailReady()&&!r.skipped&&r.mail_safe&&!D.schedule.approval_only?decision(t("Einzeln freigeben & senden","Approve and send individually"),"send","primary"):"")));
   }else if(r.settled){
    html+=line(t("Ergebnis erfasst","Outcome logged"),date(r.closed))+
      line(t("Selbst nachgeprüft","Checked by you"),date(r.verified))+
      (r.evidence?line(t("Grundlage","Evidence"),r.evidence==="mail"?t("Antwort automatisch eingeordnet","Reply classified automatically"):t("Manuelle Einordnung","Classified manually")):"")+
      (r.disputed?note(t("Eine weitere Nachricht erfordert deine Prüfung. Der Abschluss zählt derzeit nicht zum Ergebnis.","Another message needs review. This outcome is temporarily excluded from the totals."),"alert"):"")+
      (!r.followup&&!r.disputed?line(t("Nächste Nachprüfung","Next recheck"),date(r.recheck)):"")+
      (r.followup?btn(t("Folgeanfrage öffnen","Open follow-up"),"case",r.followup):
        note(t("Prüfe die ursprüngliche Quelle. Eine Antwort des Anbieters ist kein unabhängiger Löschbeleg.","Check the original source. A reply is not independent proof of erasure."))+
        btnRow(decision(t("Selbst nachgeprüft","I checked"),"verified")+
        (r.can_repeat?decision(t("Wiedergefunden","Found again"),"reappeared"):"")+
        ((r.review||r.state==="no_record")?decision(t("Wieder öffnen","Reopen"),"wait"):"")));
  }else if(!r.settled){
    if(r.kind==="use_form"&&r.catalog_form) html+=btnRow(link(t("Datenschutzseite aus dem Katalog","Catalog privacy page"),r.catalog_form));
    html+=btnRow(decision(t("Löschung gemeldet","Erasure reported"),"done")+decision(t("Kein Eintrag","No record"),"no_record")+decision(t("Abwarten","Wait"),"wait")+
      (r.law==="gdpr"?decision(t("Um 2 Monate verlängert","Extended by 2 months"),"extend"):""))+
      t('<details><summary>Frist korrigieren</summary><p>Versandtag und Eingang können abweichen. Bei Feiertagen oder einer anderen bestätigten Frist das Datum selbst wählen.</p>','<details><summary>Adjust deadline</summary><p>Delivery may differ from the sending date. Adjust for holidays or a confirmed deadline.</p>')+
      field("until",t("Antwort bis","Reply due"),"","date",'id="until"')+decision(t("Datum speichern","Save date"),"deadline")+'</details>'+
      (r.ai_result?`<h3>${t("KI-Vorschlag · ","AI suggestion · ")}${r.ai_result.with_excerpt?t("mit maskiertem Auszug","with masked excerpt"):t("nur Statusdaten","status only")}</h3>
      ${r.ai_result.at?`<small>${esc(r.ai_result.model)} · ${date(r.ai_result.at)} · ${t("Angaben und Rechtsgrundlagen prüfen","Verify details and legal references")}</small>`:""}<pre>${esc(r.ai_result.analyse)}</pre><pre>${esc(r.ai_result.entwurf)}</pre>${btn(t("Vorschlag übernehmen","Use suggestion"),"auto-draft")}`:"")+
      `<label>${t("Antwortentwurf","Reply draft")}<textarea maxlength="8000" rows="7" id="draft" placeholder="${t("Antwort prüfen, dann separat speichern …","Review the reply and save it separately …")}">${esc(r.draft)}</textarea></label>`+
      btnRow((r.suggestion?btn(t("Textvorlage einsetzen","Insert template"),"suggest"):"")+reviewBtn+decision(t("Entwurf speichern","Save draft"),"save")+(!D.schedule.approval_only&&r.draft&&r.to&&mailReady()&&!r.skipped&&(D.schedule.custom_replies||r.draft===r.suggestion||r.supplement)?decision(t("Freigeben & senden","Approve and send"),"send","primary"):""))+
      (!D.schedule.custom_replies?note(t("Schutz aktiv. Versandfertige KI-Antworten werden einzeln im Freigabebereich bestätigt. Eigene bearbeitete Texte bleiben ohne zusätzliche Freigabeeinstellung lokal.","Protection on. Ready AI replies are approved individually in the approval area. Edited custom text stays local unless custom replies are enabled.")):"")+
      t("<small>Nur der gespeicherte Text wird nach deiner Freigabe übermittelt. Keine Anhänge. Platzhalter und Rechtsgrundlagen vor dem Senden prüfen.</small>","<small>Only saved text will be sent after approval. No attachments. Review placeholders and legal references.</small>");
  }
  html+=`<details><summary>${t("Verlauf","History")}</summary>${r.log.map(entry=>`<p>${esc(systemText(entry))}</p>`).join("")}</details>`;
  dialog(r.company,html);
}
async function openCase(ref){
  caseDialog(await api("cases/"+encodeURIComponent(ref)));
}
async function decide(action){
  const r=current, body=$("#draft")?.value||"";
  const until=action==="deadline"?$("#until").value:null;
  if(action==="deadline"&&!until) throw Error(t("Bitte ein Datum wählen.","Choose a date."));
  const prompt={cancel:r.company+" · "+t("Vorgang beenden? Freigaben und Antwortentwürfe werden entfernt. Bereits versendete Anfragen lassen sich nicht zurückholen.","Stop this case? Approvals and reply drafts will be removed. Sent requests cannot be recalled."),
    restore:t("Zur manuellen Prüfung wieder öffnen? Es wird nichts gesendet.","Reopen for manual review? Nothing will be sent."),
    resume_form:t("Das Formular wieder zur manuellen Bearbeitung öffnen?","Reopen the form for manual handling?"),minimal:t("Diesen Entwurf durch den aktuellen Standardbrief ersetzen?","Replace this draft with the current standard letter?"),deadline:t("Antwortfrist für diesen Vorgang ändern?","Change the reply deadline for this case?"),send:t(`Genau diese Nachricht von ${D.profile.email} an ${r.to} senden? Auch bei pausierter Automatik wird sie jetzt verschickt.`,`Send this exact message from ${D.profile.email} to ${r.to} now, even if automation is paused?`),
    sent:t("Verbindlich als bereits gesendet vermerken?","Confirm this message has already been sent?"),not_sent:t("Sicher, dass Gmail diese Nachricht nicht angenommen hat?","Are you sure Gmail did not accept this message?"),
    mark:t("Externen Versand als erledigt vermerken?","Record external delivery as complete?"),extend:t("Begründete Verlängerung auf insgesamt drei Monate vermerken?","Record a justified extension to three months in total?"),
    wait:t("Als wartend markieren und den bisherigen Antwortentwurf verwerfen?","Mark as waiting and discard the current reply draft?"),done:t("Löschung als gemeldet vermerken?","Record reported erasure?"),
    verified:t("Hast du die ursprüngliche Fundstelle selbst nachgeprüft?","Have you checked the original source yourself?"),
    reappeared:t("Eine neue Anfrage als Entwurf vorbereiten? Es wird nichts gesendet.","Prepare a follow-up draft? Nothing will be sent."),
    no_record:t("Als „kein Eintrag“ abschließen?","Close with no record found?")};
  if(action!=="save"&&!confirm(prompt[action])) return;
  await api("cases/"+encodeURIComponent(r.ref),{action,revision:r.revision,body,until,confirm:action!=="save"});
  await reload();
  if(r.form&&["mark","cancel"].includes(action)&&$("#modal").open&&$("#form-text")) return nextForm();
  if(action==="restore"||action==="resume_form"||action==="save"||action==="minimal"||action==="reappeared") await openCase(r.ref);
  else $("#modal").close();
  toast(action==="send"?t("Von Gmail angenommen.","Accepted by Gmail."):t("Entscheidung gespeichert.","Decision saved."));
}
async function aiPreview(ref,second=false){
  formBeforeAI=$("#draft")?.value||"";
  const input={ref:ref==="all"?"":ref,draft:formBeforeAI,second};
  preview={input,data:await api("ai/preview",input)};
  const {payload,endpoint,refs}=preview.data;
  dialog(second?t("Zweitmeinung prüfen","Review second opinion"):t("KI-Vorschau","AI preview"),line(t("Lokaler Server","Local server"),esc(endpoint))+line(t("Modell","Model"),esc(payload.model))+
    note(t("Nur die folgenden Inhalte werden an dein Modell gesendet. Prüfe den Auszug auf verbliebene persönliche Angaben.","Only the following content goes to your model. Check the excerpt for personal details."))+
    `<h3>${t("Falldaten","Case details")}</h3><pre>${esc(JSON.stringify(JSON.parse(payload.messages[1].content),null,2))}</pre>
    <details><summary>${t("Vollständige Übertragung anzeigen","Show complete payload")}</summary><pre>${esc(JSON.stringify(payload,null,2))}</pre></details>`+
    btnRow((refs?"":btn(t("Zurück","Back"),"return"))+btn(t("Lokale Prüfung starten","Start local review"),"analyze","","review","primary")));
}
function restoreCase(text){
  caseDialog(current);
  if($("#draft")) $("#draft").value=text;
}
async function analyze(){
  const {input,data}=preview;
  $("#review-live")?.remove();
  const partial=document.createElement("pre");
  partial.id="review-live";
  partial.dataset.source=input.second?"second":"manual";
  partial.textContent=t("Prüfung läuft …","Review in progress …");
  $("#content").append(partial);
  let answer;
  try{answer=await api("ai/review",{...input,digest:data.digest});}
  finally{partial.textContent="";}
  if(!partial.isConnected||!$("#modal").open||preview.data!==data) return;
  partial.remove();
  preview.answer=answer;
  dialog(t("KI-Prüfung","AI review"),note(t("Maschineller Vorschlag. Rechtsgrundlagen und Daten vor jeder Verwendung prüfen.","Machine suggestion. Check legal references and personal details before use."),"alert")+
    `<h3>${t("Einschätzung","Assessment")}</h3><pre>${esc(answer.analyse)}</pre>`+
    (data.refs?`<details open><summary>${t("Fallnummern · nur lokal","Case references · local only")}</summary>${data.refs.map((ref,i)=>btn((i+1)+" · "+ref,"case",ref,"","flat")).join(" ")}</details>`:
    `<h3>${t("Entwurf","Draft")}</h3><pre>${esc(answer.entwurf)}</pre>`+
      btnRow(btn(t("Zurück","Back"),"return")+(answer.prepared?btn(t("E-Mail prüfen und freigeben","Review and approve email"),"approval-preview",input.ref,"send","primary"):current.sent&&answer.entwurf?btn(t("Als Entwurf übernehmen","Use as draft"),"adopt","","","primary"):"")))+laws());
}
function openTool(name,ref=""){
  const spec=tools.find(spec=>spec.name===name);
  const fields=Object.entries(spec.fields).map(([k,desc])=>{
    if(name==="fdb_check_form"&&k==="url")return "";
    const title=labels[k]||k, req=spec.required.includes(k)?"required":"";
    if(spec.choices[k]) return select(k,title,spec.choices[k].map(o=>[o.value,words[o.value]||systemText(o.label)]),"");
    if(k==="text"&&name==="fdb_read_reply")return `<label>${t("Antwort mit Betreff","Reply with subject")}<textarea rows="7" maxlength="20000" required name="text"></textarea></label>`;
    return field(k,title,k==="ref"?ref:"",k==="limit"?"number":k==="email"?"email":"text",req+(k==="limit"?' min="1"':""));
  }).join("");
  dialog(toolNames[name],`<form id="tool" data-name="${name}">${fields}${name==="fdb_read_reply"?note(t("Nur passende Brokerantworten einfügen. Sie können den Fallstatus ändern.","Only paste relevant broker replies. They can change the case status.")):""}
    <button class="primary" type="submit">${t("Ausführen","Run")}</button></form>`);
}
function displayResult(value,level=0){
  if (level>5) return "";
  if (Array.isArray(value)) return value.length?value.slice(0,100).map(row=>`<div class="result">${displayResult(row,level+1)}</div>`).join(""):empty(t("Keine Einträge","No entries"));
  if (value && typeof value==="object") return Object.entries(value).map(([key,v])=>{
    if(["draft","send_page","forms_page","page_for_the_person"].includes(key))return "";
    const names={...labels,ref:t("Referenz","Reference"),subject:t("Betreff","Subject"),body:t("Schreiben","Letter"),to:t("Empfänger","Recipient"),broker:t("Broker","Broker"),meaning:t("Bedeutung","Meaning"),kind:t("Kategorie","Category"),
      added:t("Hinzugefügt","Added"),marked_sent:t("Als versendet markiert","Marked as sent"),letters:t("Entwürfe","Drafts"),forms:t("Formulare","Forms"),requests:t("Anfragen","Requests"),status:"Status",added_to:t("Ergänzt","Added")};
    const content=key==="ref"?btn(v,"case",v,"","flat"):displayResult(v,level+1);
    return `<div class="entry"><small>${esc(names[key]||key.replaceAll("_"," "))}</small>${content}</div>`;
  }).join("");
  return `<span>${esc(typeof value==="string"&&Object.hasOwn(words,value)?words[value]:value)}</span>`;
}
async function executeTool(form){
  const name=form.dataset.name;
  const args=Object.fromEntries([...new FormData(form)].filter(([,v])=>v.trim()));
  const check=name==="fdb_check_form";
  if(check&&!confirm(t("Die veröffentlichte Formularseite abrufen? Der Betreiber sieht deine IP-Adresse.","Fetch the published form? The operator will see your IP address.")))return;
  const result=(await api("tools/"+name,{arguments:args,confirm_fetch:check})).result;
  dialog(toolNames[name],displayResult(result));
  await reload();
}
async function run(task){
  const sends=D.schedule.enabled&&D.schedule.send_automatically&&["all","daily","weekly"].includes(task);
  if(sends&&!confirm(t("Dieser Lauf kann auch persönlich freigegebene Schreiben mit zusätzlichen Angaben über Gmail versenden. Jetzt starten?","This run can send approved letters including extra details via Gmail. Start now?"))) return;
  const result=await api("automation/run",{task,confirm_send:sends});
  await reload();
  dialog(t("Lauf abgeschlossen","Run complete"), result.results.map(r=>line(words[r.task],pill(r.ok?"OK":t("Fehler","Error"),r.ok?"green":"amber"))+`<p>${esc(systemText(r.summary))}</p>`).join(""));
}
const approvalKinds=()=>({request:t("Erstanfrage","Initial request"),reminder:t("Erinnerung","Reminder"),reply:t("Antwort","Reply"),ai:t("KI-Antwort","AI reply")});
let approvalPreview;
function approvalsPage(){
  const q=D.ai_queue, items=D.approvals, mode=D.schedule.approval_only&&!D.schedule.send_automatically&&q.running&&D.schedule.read_inbox;
  const rows=items.map(m=>`<div class="result">${line(esc(m.company),pill(approvalKinds()[m.kind],m.kind==="ai"?"green":""))}<p>${esc(m.to)} · ${esc(m.subject)}</p>${btnRow(btn(t("E-Mail prüfen","Review email"),"approval-preview",m.ref,"send","primary"),btn(t("Vorgang öffnen","Open case"),"case",m.ref,"right","flat"))}</div>`).join("");
  return heading(routes.approvals,t("Privacy Desk bereitet Nachrichten vor. Du prüfst den fertigen Text und bestätigst jede E-Mail einzeln.","Privacy Desk prepares messages. Review the final text and approve each email individually."),btn(t("Aktualisieren","Refresh"),"go","approvals","reload"))+
    `<div class="columns"><div class="stack">${card(t("Versandfertig","Ready to send"),rows||empty(t("Noch keine E-Mail zur Freigabe. Die Automatik prüft dein Postfach und bereitet die nächsten Vorgänge vor.","No email ready yet. Automation checks your inbox and prepares the next cases.")),pill(fmt(items.length),items.length?"amber":"green"))}</div>
    <div class="stack">${card(t("Automatische Vorbereitung","Automatic preparation"),note(mode?t("Aktiv. Jede E-Mail benötigt deine persönliche Freigabe.","Active. Every email requires your approval."):t("Aktiviere die Vorbereitung mit Einzelfreigabe. Standardversand wird ausgeschaltet, das Postfach bleibt aktiv, und die lokale KI erhält maskierte Antwortauszüge. Persönliche Angaben können in Auszügen verbleiben.","Enable preparation with individual approval. Automatic sending is disabled, inbox checks stay on, and masked reply excerpts go to the local AI. Personal details may remain."))+
    (mode?"":btn(t("Vorbereitung aktivieren","Enable preparation"),"approval-mode","","play","primary"))+
    btnRow(btn(t("Vorbereitung jetzt starten","Prepare now"),"approval-run","","reload")))}
    ${aiQueueCard()}${card(t("Weitere Entscheidungen","Other decisions"),note(t("Formulare, unklare Zustellungen und Fälle ohne sicheren E-Mail-Entwurf bleiben unter Meine Aufgaben.","Forms, uncertain deliveries and cases without a safe email draft remain under My tasks."))+btn(t("Meine Aufgaben","My tasks"),"go","tasks","right","flat"))}</div></div>`;
}
async function openApproval(ref){
  const m=await api("approvals/"+encodeURIComponent(ref));
  approvalPreview=m;
  dialog(m.company, line(t("Von","From"),esc(m.from))+line(t("An","To"),esc(m.to))+line(t("Betreff","Subject"),esc(m.subject))+
    (m.kind==="ai"?note(t("KI-Vorschlag. Bitte prüfe Rechtsgrundlagen und persönliche Angaben vor dem Versand.","AI suggestion. Check legal references and personal details before sending."),"alert"):"")+
    `<p>${t("Empfänger aus geprüfter Deutschland-Auswahl. Versand erst nach Bestätigung.","Recipient from the verified German-market selection. Sending requires confirmation.")}</p><pre>${esc(m.body)}</pre>`+(m.assessment?`<details><summary>${t("Warum diese E-Mail?","Why this email?")}</summary><pre>${esc(m.assessment)}</pre></details>`:"")+btnRow(btn(t("Bestätigen & senden","Approve & send"),"approval-send",m.ref,"send","primary"),btn(t("Vorgang öffnen","Open case"),"case",m.ref,"right","flat")));
}
async function sendApproval(ref){
  const m=approvalPreview;
  if(!m||m.ref!==ref) return;
  await api("approvals/"+encodeURIComponent(ref),{digest:m.digest,confirm:true});
  approvalPreview=null;
  $("#modal").close();
  await reload();
  toast(t("Von Gmail angenommen.","Accepted by Gmail."));
}
function draw(){
  stopLive();
  navigation();
  $("#page").innerHTML= view==="setup"?wizard():view==="overview"?overview():view==="tasks"?tasksPage():view==="approvals"?approvalsPage():view==="progress"?progressPage():view==="monitor"?monitorPage():view==="settings"?settings():view==="system"?system():listPage();
  if($("#rows")) listRows();
  initAI();
}
async function reload(){
  D=await api("desk");
  if(!tools) tools=await api("tools");
  if(!view){
    const hash=location.hash.slice(1);
    view=Object.hasOwn(routes,hash)?hash:D.setup?"overview":"setup";
  }
  if(view==="brokers") brokerList=await api("brokers");
  if(view==="monitor") watch=await api("monitor");
  draw();
}
async function go(target,refresh=false){
  const [next,f]=target.split("/");
  if (!Object.hasOwn(routes,next)) return;
  closeMenu();
  $("#modal").close();
  view=next; query=""; filter=f||""; page=1; selectedPlan=null;
  history.replaceState(null,"","#"+next);
  if (refresh||view==="brokers"||view==="monitor") await reload(); else draw();
  window.scrollTo(0,0);
}
async function changePassword(form){
  const f=form.elements;
  if(f.new_password.value!==f.confirm_password.value){
    throw Error(t("Die neuen Passwörter stimmen nicht überein.","The new passwords do not match."));
  }
  try{
    await api("account/password",{current_password:f.current_password.value,new_password:f.new_password.value});
    $("#modal").close();
    toast(t("Passwort geändert. Andere Sitzungen wurden abgemeldet.","Password changed. Other sessions signed out."));
  }finally{form.reset();}
}
async function accountDialog(){
  const info=await api("account");
  dialog(t("Webpasswort ändern","Change web password"),
    `<form id="password-form"><input type="text" name="username" autocomplete="username" value="${esc(info.username)}" hidden readonly>
    ${field("current_password",t("Aktuelles Passwort","Current password"),"","password",'autocomplete="current-password" required maxlength="256"')}
    ${field("new_password",t("Neues Passwort","New password"),"","password",'autocomplete="new-password" minlength="8" maxlength="128" required')}
    ${field("confirm_password",t("Neues Passwort wiederholen","Repeat new password"),"","password",'autocomplete="new-password" minlength="8" maxlength="128" required')}
    <small>${t("Mindestens 8 Zeichen. Verwende ein eigenes, starkes Passwort.","At least 8 characters. Use a unique, strong password.")}</small>
    <div class="buttons"><button class="primary" type="submit">${t("Passwort speichern","Save password")}</button></div></form>`);
}
async function action(key,v){
  switch(key){
    case "unmatched": return unmatchedDialog(v);
    case "inbox-message": return inboxMessage(v);
    case "recover-mail": return recoverMailDialog(v);
    case "unmatched-dismiss":
      if(confirm(t("Nur den lokalen Hinweis ausblenden? Die Nachricht bleibt in Gmail.","Dismiss the local finding only? The message stays in Gmail."))){
        await api("inbox/unmatched/"+v,{action:"dismiss",confirm:true}); $("#modal").close(); await reload();
      } return;
    case "password": return accountDialog();
    case "logout": await api("logout",{}); location.replace("/login"); return;
    case "go": return go(v,true);
    case "catalog-contact": {
      const b=brokerList.find(x=>x.key===v);
      if(!b||!b.catalog_email) return;
      if(confirm(t("Neuen offiziellen Datenschutzkontakt übernehmen? Kein Versand. ","Use current official privacy contact? No email sent. ")+b.catalog_email)){
        await api("brokers/contact",{key:b.key,recipient:b.catalog_email,confirm:true}); await reload();
      } return;
    }
    case "approval-preview": return openApproval(v);
    case "approval-send": return sendApproval(v);
    case "approval-mode": await api("approvals/mode",{confirm:true}); await reload(); return;
    case "approval-run": if(!D.schedule.approval_only||D.schedule.send_automatically) throw Error(t("Bitte zuerst die Vorbereitung mit Einzelfreigabe aktivieren.","Enable individual approval preparation first.")); return run("all");
    case "export-counts": return exportCounts();
    case "approve":{
      const b=brokerList.find(x=>x.key===v), allow=!b.approved;
      if(allow) return chooseLetter(b);
      if(!confirm(t("Künftige Freigabe zurücknehmen? Ein angereichertes automatisches Anschreiben wird auf den Standard zurückgesetzt.","Revoke future approval? Extra details will be removed from an unsent automatic letter.")+"\n"+b.name+" · "+b.email))return;
      await api("brokers/approve",{key:v,recipient:b.email,allow});await reload();break;
    }
    case "letter-case": return chooseLetter({key:current.key,email:current.to,name:current.company},current);
    case "letter-back": return chooseLetter(letterChoice.b,letterChoice.r,letterChoice.data);
    case "letter-confirm": return confirmLetter();
    case "task-filter": filter=v;draw();break;
    case "task-defer": case "task-restore": case "task-remove": return changeTask(key.slice(5),v);
    case "show-finding": {
      await go("monitor",true);
      const el=document.getElementById("finding-"+v);
      if(el){el.scrollIntoView({block:"center"});el.focus({preventScroll:true});}
      break;
    }
    case "find-broker":
      await go("brokers",true);query=v;$("#search").value=query;listRows();break;
    case "watch-run": await api("monitor/check",{});await reload();break;
    case "resolve": await api("monitor/resolve",{id:v,resolved:!watch.items.find(x=>x.id===v).resolved});await reload();break;
    case "watch-prune":
      if(confirm(t("Alle geprüften Hinweise aus der aktuellen Liste entfernen? Die letzten 2.000 Kennungen bleiben zur Vermeidung von Duplikaten gespeichert.","Remove all reviewed findings? The last 2,000 identifiers are retained to avoid duplicates."))){await api("monitor/prune",{});await reload();} break;
    case "watch-clear":
      if(confirm(t("Alle Check-Einstellungen, Hinweise und den gespeicherten HIBP-Schlüssel entfernen?","Remove all check settings, findings and the saved HIBP key?"))){await api("monitor/clear",{});await reload();} break;
    case "setup": step=Number(v||0); view="setup"; selectedPlan=null; draw(); window.scrollTo(0,0); break;
    case "back": step=step===4&&selectedPlan&&D.setup?2:step-1; draw(); break;
    case "no-mail":
      selectedPlan={...D.schedule,approval_only:false,send_automatically:false,read_inbox:false,reminders:false};
      step=2; draw(); break;
    case "pause":
      await api("automation/pause",{}); await reload(); toast(t("Automatik pausiert. Laufende Übertragungen können noch abgeschlossen werden.","Automation paused. Transmissions already in progress may still complete.")); break;
    case "test-mail": await api("mail/test",{}); await reload(); toast(t("SMTP und IMAP erfolgreich geprüft.","SMTP and IMAP checks passed.")); break;
    case "remove-mail":
      if(confirm(t("Automatik stoppen und gespeicherten Gmail-Zugang entfernen?","Stop automation and remove saved Gmail credentials?"))){await api("mail/remove",{});await reload();}
      break;
    case "run": return run(v);
    case "forms":
      await api("forms/prepare",{});await reload();return nextForm();
    case "copy-form": return copyForm();
    case "inspect-form": return inspectForm();
    case "form-later": await changeTask("defer",v);return nextForm();
    case "form-id":
      if(current.law==="gdpr") await api("cases/"+encodeURIComponent(current.ref),{action:"needs_id",revision:current.revision,confirm:true});
      else await api("tools/fdb_form_demands_id",{arguments:{ref:current.ref}});
      await reload();return nextForm();
    case "stop-case": {
      const row=await api("cases/"+encodeURIComponent(v));
      if(row.pending||row.state==="cancelled"||row.followup) return caseDialog(row);
      current=row;
      return decide("cancel");
    }
    case "case": return openCase(v);
    case "decide": return decide(v);
    case "id": openTool("fdb_form_demands_id",v);break;
    case "tool": openTool(v); break;
    case "tools":
      dialog(t("Weitere Werkzeuge","More tools"),`<div class="pair">${tools.filter(t=>toolNames[t.name]&&t.name!=="fdb_setup").map(t=>btn(toolNames[t.name],"tool",t.name)).join("")}</div>`);break;
    case "skip": {
      const row=brokerList.find(b=>b.key===v);
      if(!row.skip&&!confirm(t(`${row.name} ausschließen? Offene Entwürfe für diesen Broker werden entfernt.`,`Exclude ${row.name}? Open drafts for this provider will be removed.`))) return;
      await api("brokers",{key:v,skip:!row.skip});await reload();break;
    }
    case "page": page+=Number(v);listRows();window.scrollTo(0,0);break;
    case "ai": return aiPreview(v);
    case "second-ai": return aiPreview(v,true);
    case "live": return v==="off"?stopLive():startLive(v==="text");
    case "analyze": return analyze();
    case "return": return restoreCase(formBeforeAI);
    case "adopt": restoreCase(preview.answer.entwurf.replaceAll("[NAME]",""));break;
    case "suggest": if(!$("#draft").value || confirm(t("Aktuellen Entwurf durch Textvorlage ersetzen?","Replace the current draft with the template?"))) $("#draft").value=current.suggestion; break;
    case "auto-draft": $("#draft").value=current.ai_result.entwurf.replaceAll("[NAME]","");break;
    case "ai-resources": return showResources();
    case "ai-cpu": {
      const f=$("#wizard").elements;
      f.context.value=Math.min(Number(f.context.value)||4096,4096);
      f.timeout_seconds.value=Math.max(Number(f.timeout_seconds.value)||600,600);
      toast(t("Zum Behalten die KI-Einstellungen speichern.","Save AI settings to keep these changes."));
      return showResources();
    }
    case "ai-test":
      toast(t("Test läuft. Der erste Modellstart kann etwas dauern.","Testing. The first model load can take some time."));
      await api("ai/test",aiForm($("#wizard").elements));
      toast(t("Test mit erfundenem Fall erfolgreich. Antwortformat stimmt.","Synthetic test passed. Response format is correct."));return showResources();
    case "ai-select": return applyModel(v);
    case "ai-load":
      if(managed($("#wizard").elements)&&confirm(v+t(" auf dieses Gerät herunterladen? Ollama verbindet sich dafür mit der Modell-Registry."," on this device? Ollama will contact the model registry."))){
        monitorDownload(await api("ai/pull",{model:v,confirm:true}));
      }
      break;
    case "models": {
      const f=$("#wizard").elements;
      if(managed(f)) return detectAI();
      const data=await api("ai/models",aiForm(f));
      if(!data.models.length)throw Error(t("Keine lokalen Modelle gefunden.","No local models found."));
      chooseModels(f,data.models);toast(t("Modellliste geladen.","Models loaded."));break;
    }
    case "update": {
      const u=await api("system/updates",{});
      $("#update-info").textContent=u.different?t(`Abweichender Stand auf GitHub · ${u.latest.slice(0,12)}. Änderungen vor dem Update prüfen.`,`Different version on GitHub · ${u.latest.slice(0,12)}. Review changes before updating.`):t("Zweig ist aktuell.","Branch is up to date."); break;
    }
    case "reload": await reload();toast(t("Ansicht aktualisiert.","View refreshed."));break;
  }
}
async function busy(el,work){
  if(el?.disabled) return;
  if(el){el.disabled=true;el.setAttribute("aria-busy","true");}
  try{await work();}
  catch(e){toast(e.message,true);}
  finally{if(el){el.disabled=false;el.removeAttribute("aria-busy");}}
}
document.addEventListener("input",({target})=>{
  if(target.name==="batch_minutes") $("#week-fields").hidden=Number(target.value)>0;
  if(target.name==="deadline_minutes") $("#daily-field").hidden=Number(target.value)>0;
});
document.addEventListener("submit",e=>{
  e.preventDefault();
  busy(e.submitter,()=>e.target.id==="match-mail"?matchMail(e.target):e.target.id==="recover-mail"?recoverMail(e.target):e.target.id==="password-form"?changePassword(e.target):e.target.id==="letter"?reviewLetter(e.target):e.target.id==="own-task"?ownTask(e.target):e.target.id==="wizard"?advance(e.target):["finding","watch"].includes(e.target.id)?saveWatch(e.target):executeTool(e.target));
});
document.addEventListener("click",e=>{
  if(e.target.closest("[data-copy-form]")){void copyForm();return;}
  const a=e.target.closest('a[href^="#"]');
  if(a){e.preventDefault();busy(null,()=>go(a.hash.slice(1),true));return;}
  const b=e.target.closest("[data-action]");
  if(b) busy(b,()=>action(b.dataset.action,b.dataset.value));
});
document.addEventListener("input",e=>{
  if(e.target.id==="search"){query=e.target.value;page=1;listRows();}
});
document.addEventListener("change",e=>{
  if(e.target.id==="filter"){filter=e.target.value;page=1;listRows();}
  if(!$("#ai-fields")||!e.target.closest("#wizard")) return;
  if(e.target.name==="provider"){
    const f=$("#wizard").elements;
    f.endpoint.value=f.provider.value==="openai"?"http://127.0.0.1:1234":"http://127.0.0.1:11434";
  }
  const f=$("#wizard").elements;
  if(["provider","endpoint"].includes(e.target.name)){
    f.model.innerHTML=option("",t("Modell wählen","Choose model"),"");
    if(!isLocal(f)) f.guard.value="off";
    else if(f.guard.value==="off") f.guard.value="local";
  }
  if(e.target.name==="model"&&managed(f)&&Object.hasOwn(D.ai_catalog,f.model.value)) return applyModel(f.model.value);
  syncAI();
  if(["enabled","provider","endpoint"].includes(e.target.name)) initAI();
  else if(["guard","min_local_mib","min_host_mib","max_cpu","model","context","timeout_seconds"].includes(e.target.name))
    showResources().catch(e=>toast(e.message,true));
});
for(const k of ["menu","close","reload"]) $("#"+k).innerHTML=icon(k);
$("#menu").onclick=()=>{document.body.classList.add("expanded");$("#shade").hidden=false;$("#menu").setAttribute("aria-expanded","true");};
$("#shade").onclick=closeMenu;
$("#close").onclick=()=>$("#modal").close();
$("#reload").onclick=()=>busy($("#reload"),()=>action("reload"));
window.addEventListener("keydown",e=>{if(e.key==="Escape") closeMenu();});
window.addEventListener("pageshow",e=>{if(e.persisted) location.reload();});
reload().catch(e=>{ $("#page").textContent=e.message+t(" Bitte Ansicht aktualisieren."," Refresh the view."); });
