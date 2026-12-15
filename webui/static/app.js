"use strict";
const $ = selector => document.querySelector(selector);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c =>
  ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
const icons = {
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
  lock:"M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
  send:"m3 10 18-7-7 18-3-8zM11 13 21 3", play:"M7 4v16l13-8z", pause:"M8 5v14m8-14v14",
  person:"M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 1 1 16 0",
  search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  alert:"M12 4 2 21h20zM12 10v4m0 3v.2"
};
const icon = name => `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor"
  stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
const routes = {overview:"Übersicht", brokers:"Datenbroker", requests:"Anfragen", inbox:"Posteingang",
  review:"KI & Sonderfälle", activity:"Aktivitätsprotokoll", settings:"Einstellungen", system:"System & Wartung"};
const words = {draft:"Entwurf", sent:"Wartet auf Antwort", acknowledged:"Eingang bestätigt", answered:"Geantwortet",
  refused:"Abgelehnt", bounced:"Unzustellbar", done:"Löschung bestätigt", no_record:"Kein Eintrag", form:"Formular",
  id_wall:"Ausweis gefordert", received:"Eingang bestätigt", moved:"Neue Adresse", click_link:"Link prüfen",
  wants_id:"Identitätsnachweis", wants_details:"Weitere Daten", extension:"Fristverlängerung", use_form:"Formular",
  unclear:"Unklar", stranger:"Absender prüfen", unconfirmed:"Unbestätigt", unreadable:"Nicht lesbar", delayed:"Zustellung verzögert",
  daily:"Fristen prüfen", weekly:"Wochenlauf", inbox:"Postfach prüfen", refresh:"Brokerliste aktualisieren", all:"Gesamtlauf"};
const days = ["Montag","Dienstag","Mittwoch","Donnerstag","Freitag","Samstag","Sonntag"];
const labels = Object.assign({}, {
  name:"Vollständiger Name", email:"E-Mail-Adresse", email2:"Weitere E-Mail-Adressen", city:"Ort",
  region:"Bundesland", country:"Land", place:"Rechtsraum", reply_only:"Nur als Absender verwenden",
  alias_domain:"Catch-all-Domain", text:"Text oder Suchbegriff", limit:"Anzahl", match:"Brokername enthält",
  ref:"Referenz", url:"Formular-URL", website:"Website", refs:"Referenzen", kind:"Antwortkategorie",
  phrase:"Wortgruppe", on:"Geschäftliche Datenbroker einbeziehen", undo:"Wieder aufnehmen", read_inbox:"Postfach prüfen"
});
const toolNames = {fdb_status:"Status", fdb_setup:"Datenschutzprofil", fdb_import_brokers:"Liste aktualisieren",
  fdb_add_broker:"Broker hinzufügen", fdb_find_brokers:"Broker suchen", fdb_skip_brokers:"Broker auslassen",
  fdb_write_letters:"Briefe entwerfen", fdb_forms:"Formulare vorbereiten", fdb_check_form:"Formular prüfen",
  fdb_form_demands_id:"Ausweisforderung melden", fdb_mark_sent:"Versand vermerken", fdb_check_inbox:"Postfach prüfen",
  fdb_read_reply:"Antwort einfügen", fdb_routine:"Entwurfsrunde", fdb_teach:"Antwortregel anlegen",
  fdb_more:"Weitere Datenschutzmaßnahmen", fdb_apps:"Plattformen", fdb_business:"Geschäftskontakte", fdb_chase:"Erinnerungen entwerfen"};
const steps = ["Profil","Gmail","Automatik","Lokale KI","Abschluss"];
let D, tools, view, step = 0, selectedPlan, brokerList, page = 1, filter = "", query = "", current, preview, formBeforeAI;
const fmt = n => Number(n).toLocaleString("de-DE");
const date = (n,short=false) => n ? new Date(n*1000).toLocaleString("de-DE", {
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
const mailText = () => !D.mail.configured?"Nicht verbunden":!D.mail.sender_matches?"Absender prüfen":
  !mailReady()?"Test erforderlich":D.schedule.jobs.inbox?.ok===false?"Abruf prüfen":"Geprüft";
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
  const data = await res.json().catch(()=>({}));
  if (!res.ok || (data.ok===false && !data.results)) throw Error(data.detail || data.error || "Anfrage fehlgeschlagen. Systemstatus prüfen.");
  return data;
}
const tool = async (name,args={}) => (await api("tools/"+name,{arguments:args})).result;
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
    (id==="overview"?'<small>Arbeitsbereich</small>':id==="settings"?'<small>Verwaltung</small>':"")+
    `<a href="#${id}" ${view===id?'aria-current="page"':""}>${icon(id)}${title}${id==="review" && D.counts.review?`<b>${D.counts.review}</b>`:""}</a>`).join("");
  $("#section").textContent=routes[view] || "Einrichtung";
  $("#status").innerHTML=pill(D.schedule.enabled?"Automatik aktiv":"Automatik pausiert",D.schedule.enabled?"green":"");
  $("#server").innerHTML=`${icon("system")}<div>Lokaler Betrieb<small>${D.system.timer?"Timer erreichbar":"Timer prüfen"}</small></div>`;
  document.title=($("#section").textContent)+" · Privacy Desk";
}
function scheduleLine(key) {
  const s=D.schedule;
  return line(words[key],s.next[key]?date(s.next[key]):"Pausiert");
}
function overview(){
  const c=D.counts,s=D.schedule, resolved=c.deleted+c.empty, all=D.rows.length;
  const stats=[["Bekannte Broker",c.known,"brokers","brokers",""],["Kontaktiert",c.contacted,"send","requests","contacted"],
    ["Löschung bestätigt",c.deleted,"check","requests","done"],["Offene Anfragen",c.open,"requests","requests","open"]];
  const needs=D.rows.filter(r=>r.review||r.overdue);
  const next=needs.slice(0,5).map(r=>caseButton(r)).join("") || empty("Derzeit ist keine Entscheidung erforderlich.");
  const progress=all?Math.round(resolved*100/all):0;
  return heading("Übersicht","Deine Anfragen und die nächsten Schritte auf einen Blick.",
    btnRow((s.enabled?btn("Pausieren","pause","","pause"):btn("Einrichten","setup","","settings"))+btn("Lauf starten","run","all","play","primary")))+
    (!D.setup?note("Die Einrichtung ist noch offen. "+btn("Fortsetzen","setup","","right","flat")):"")+
    (!D.system.timer && s.enabled?note("Kein aktuelles Signal vom Zeitgeber. "+btn("System prüfen","go","system","","flat"),"alert"):"")+
    (s.last_result.ok===false?note(esc(s.last_result.summary)+" "+btn("Protokoll","go","activity","","flat"),"alert"):"")+
    `<div class="stats">${stats.map(([label,n,i,to,f])=>`<button class="stat" data-action="go" data-value="${to}/${f}"><span>${icon(i)}${label}</span><strong>${fmt(n)}</strong></button>`).join("")}</div>
    <div class="columns"><div class="stack">
    ${card("Fortschritt",`<div class="meter"><strong>${progress} %</strong><span>${fmt(resolved)} von ${fmt(all)} Vorgängen abgeschlossen</span></div>
      <progress max="100" value="${progress}"></progress><p>${fmt(c.deleted)} Löschbestätigungen · ${fmt(c.empty)} ohne Eintrag</p>
      <div class="breakdown">${[["Warten auf Antwort",c.waiting,"requests/waiting"],["Überfällig",c.overdue,"requests/late"],["Zu prüfen",c.review,"review"]].map(([l,n,t])=>
      `<button data-action="go" data-value="${t}"><strong>${n}</strong>${l}</button>`).join("")}</div>`)}
    ${card("Handlungsbedarf",next,btn("Alle öffnen","go","review","right","flat"))}</div><div class="stack">
    ${card("Wochenbudget",`<div class="meter"><strong>${s.used} / ${s.weekly_limit}</strong>Erstanschreiben</div>
      <progress max="${s.weekly_limit}" value="${s.used}"></progress><p>${days[s.weekday]} um ${s.time} Uhr · ${esc(s.timezone)}</p>`,icon("send"))}
    ${card("Nächste Aufgaben",["inbox","daily","weekly"].map(scheduleLine).join("")+line("Letzter Lauf",date(s.last_run)),icon("time"))}
    ${card("Verbindungen",line("Gmail",pill(mailText(),mailReady()?"green":""))+line("Lokale KI",pill(D.ai.enabled?"Eingerichtet":"Aus",D.ai.enabled?"green":""))+
      line("Zeitgeber",pill(D.system.timer?"Aktiv":"Prüfen",D.system.timer?"green":"amber")),btn("Details","go","system","","flat"))}
    </div></div>`;
}
function caseButton(r){
  return `<button class="case" data-action="case" data-value="${esc(r.ref)}"><span>${esc(r.company)}<small>${esc(r.ref)}</small></span>${statePill(r)}${icon("right")}</button>`;
}
function statePill(r){
  return pill(r.pending?"Versand unklar":r.form?"Formular":r.review?(words[r.kind] || "Prüfen"):r.overdue?"Überfällig":words[r.state]||r.state,
    r.pending||r.overdue||r.review?"amber":r.settled?"green":"");
}
function listPage(){
  const broker=view==="brokers", inbox=view==="inbox", review=view==="review", activity=view==="activity";
  const actions=broker?btn("Broker hinzufügen","tool","fdb_add_broker")+btn("Liste aktualisieren","run","refresh","reload","primary"):
    inbox?btn("Antwort einfügen","tool","fdb_read_reply")+btn("Jetzt abrufen","run","inbox","reload","primary"):
    review?D.ai.enabled?btn("Alle offenen Fälle prüfen","ai","all","review","primary"):"":
    activity?"":btn("Formulare","tool","fdb_forms")+btn("Briefe entwerfen","tool","fdb_write_letters","requests","primary");
  const descriptions={requests:"Entwürfe, Fristen und der Verlauf jeder Anfrage.",brokers:"Suche nach Anbietern und entscheide, wen du kontaktieren möchtest.",
    inbox:"Zugeordnete Antworten mit gekürzten Auszügen. Die Originale bleiben im Postfach.",review:"Sensible Fälle und manuelle Entscheidungen. Jeder Antwortentwurf bleibt unter deiner Kontrolle.",
    activity:"Die letzten 300 Einträge ohne Mailtexte oder Zugangsdaten."};
  const filters=broker?[["mail","Mit E-Mail"],["form","Ohne E-Mail"],["skip","Ausgeschlossen"],["new","Unkontaktiert"]]:
    activity?[["fail","Fehler"],["ok","Erfolgreich"]]:inbox?[["review","Zu prüfen"],["done","Löschung bestätigt"]]:
    [["open","Offen"],["contacted","Kontaktiert"],["waiting","Warten auf Antwort"],["late","Überfällig"],["draft","Entwürfe"],["form","Formulare"],["done","Löschung bestätigt"],["review","Zu prüfen"]];
  if(review&&D.ai.enabled) filters.push(["aiReady","KI-Vorschlag vorhanden"],["aiWait","In der KI-Warteschlange"]);
  return heading(routes[view],descriptions[view],btnRow(actions))+
    (review&&D.ai.enabled&&D.ai.automatic?`<div class="columns ai-overview">${aiQueueCard()}${resourceCard()}</div>`:"")+
    (review&&!D.ai.enabled?note("KI ist optional. Du kannst jeden Fall selbst bearbeiten. "+btn("KI einrichten","setup","3","","flat"),"review"):"")+
    `<article class="list"><div class="controls"><div class="search">${icon("search")}<input type="search" aria-label="Suchen" id="search" placeholder="Suchen …" value="${esc(query)}"></div>
      <select aria-label="Filtern" id="filter">${[["","Alle anzeigen"],...filters].map(([key,title])=>option(key,title,filter)).join("")}</select></div>
      <div id="rows"></div></article>`+
    (view==="requests"?btnRow(link("Sendeseite","/outbox/send.html")+link("Formularseite","/outbox/forms.html")+btn("Weitere Aktionen","tools","","settings")):"")+
    (review?laws():"");
}
function listRows(){
  const broker=view==="brokers", inbox=view==="inbox", activity=view==="activity";
  const pendingAI=new Set(D.ai_queue.refs);
  const rows=broker?brokerList:activity?D.activity:inbox?D.inbox.map(m=>({...m,r:D.rows.find(r=>r.ref===m.ref)})):
    D.rows.filter(r=>view!=="review"||r.review);
  const selected=rows.filter(r=>{
    const f={mail:!!r.email,form:broker?!r.email:r.form,skip:r.skip,new:!r.refs?.length&&!r.skip,
      aiReady:r.has_ai,aiWait:pendingAI.has(r.ref),
      fail:!r.ok,ok:r.ok,review:r.review||r.r?.review,done:r.state==="done"||r.kind==="done",draft:r.state==="draft",
      contacted:r.sent,open:!r.settled,waiting:["sent","acknowledged","answered"].includes(r.state),late:r.overdue};
    const text=[r.ref,r.name,r.email,r.company,r.r?.company,r.summary,r.action,r.theirs,r.excerpt,words[r.kind]].join(" ");
    return (!filter||f[filter])&&text.toLowerCase().includes(query.toLowerCase().trim());
  });
  const pages=Math.max(1,Math.ceil(selected.length/18));
  page=Math.min(pages,Math.max(1,page));
  const titles=broker?["Datenbroker","Kontakt","Anfragen","Auswahl"]:activity?["Zeit","Aktion","Ergebnis","Status"]:
    inbox?["Eingang","Broker","Einordnung","Vorgang"]:["Datenbroker","Status","Gesendet","Antwort bis"];
  function cells(r){
    const refLink=ref=>btn(ref,"case",ref,"","flat");
    if (broker) return [`<b>${esc(r.name)}</b><small>${esc(r.source)}</small>`,esc(r.email||"")+(r.url?link("Website",r.url):"")||"–",
      r.refs.map(refLink).join("")||"–",btn(r.skip?"Aufnehmen":"Auslassen","skip",r.key,"",r.skip?"warn":"")];
    if (activity) return [date(r.at),esc(r.action),esc(r.summary)+" "+(r.ref?refLink(r.ref):""),pill(r.ok?"OK":"Fehler",r.ok?"green":"amber")];
    if (inbox) return [date(r.at),esc(r.r?.company||"–"),pill(words[r.kind]||r.kind,r.r?.review?"amber":"")+
      `<small>${esc(r.excerpt?.slice(0,150))}</small>`,refLink(r.ref)];
    const ai=r.has_ai?"<small>KI-Vorschlag vorhanden</small>":pendingAI.has(r.ref)?"<small>KI-Prüfung vorgemerkt</small>":"";
    return [btn(r.company,"case",r.ref,"","flat company")+`<small>${esc(r.ref)} ${esc(r.theirs)}</small>`,statePill(r)+ai,date(r.sent,true),r.settled?"–":date(r.due,true)];
  }
  $("#rows").innerHTML=(selected.length?`<table><thead><tr>${titles.map(t=>`<th>${t}</th>`).join("")}</tr></thead>
    <tbody>${selected.slice((page-1)*18,page*18).map(r=>`<tr>${cells(r).map((c,i)=>`<td data-label="${titles[i]}"><div>${c}</div></td>`).join("")}</tr>`).join("")}</tbody></table>`:
    empty(query||filter?"Keine passenden Einträge.":broker?"Noch keine Broker geladen. Über „Liste aktualisieren“ starten.":"Hier gibt es aktuell keine Einträge."))+
    `<div class="row footer"><span>${fmt(selected.length)} Einträge · Seite ${page} von ${pages}</span>
      ${btnRow((page>1?btn("Zurück","page","-1"):"")+(page<pages?btn("Weiter","page","1"):""))}</div>`;
}
function laws() {
  return `<details><summary>Rechtsgrundlagen der EU-Prüfung</summary><p>Kurznotizen zur Orientierung. Eine Einzelfallprüfung kann erforderlich sein.</p>
    ${Object.entries(D.law).map(([k,v])=>`<p><b>Art. ${esc(k)}</b> · ${esc(v)}</p>`).join("")}${link("DSGVO bei EUR-Lex",D.source)}</details>`;
}
function system(){
  const s=D.system;
  return heading("System & Wartung","Dienstzustand, Speicher und Version deines Containers.",btn("Aktualisieren","reload","","reload"))+
    `<div class="columns"><div class="stack">${card("Systemprüfung",
      line("Webdienst",pill("Erreichbar","green"))+line("Letztes Timersignal",date(s.heartbeat))+
      line("Datenordner",pill(s.private?"Privat":"Rechte prüfen",s.private?"green":"amber"))+
      line("Gmail-Schlüssel",s.external_key?"Vom CT bereitgestellt":"Lokale Schlüsseldatei")+
      line("Freier Speicher",fmt(s.free_mb)+" MiB")+line("Zeitzone",esc(D.schedule.timezone))+
      note("Der Zeitgeber prüft alle fünf Minuten. Bei mehr als 15 Minuten ohne Signal den Dienst im CT prüfen.","time"))}
    ${card("Installation",line("Zweig",esc(s.branch))+line("Aktueller Stand",esc(s.version.slice(0,12)||"Entwicklung"))+
      line("Letzte Update-Sicherung",esc(s.backup||"Keine vermerkt"))+
      `<p>Die Prüfung fragt nur den Versionsstand des Zweigs bei GitHub ab. Für das Update im CT als root ausführen.</p>
      <code class="block">privacy-desk-update</code><p id="update-info"></p>`+
      btn("Auf Updates prüfen","update","","reload","primary"))}</div><div class="stack">
    ${D.ai.enabled?resourceCard():""}
    ${card("Manuell ausführen",["inbox","daily","weekly","refresh"].map(k=>btn(words[k],"run",k,"play","wide")).join("")+
      "<p>Ein manueller Lauf kann bei aktiver Automatik Standardpost versenden. Das Wochenlimit gilt weiterhin.</p>")}
    ${card("Sicherung & Rückkehr","<p>Vor jedem Update wird im CT eine private Sicherung vorbereitet. Programm und Dienste lassen sich zurücksetzen.</p><code class='block'>privacy-desk-update --rollback</code><p>Versandhistorie vor jeder Datenwiederherstellung abgleichen.</p>")}
    </div></div>`;
}
function settings(){
  const s=D.schedule;
  return heading("Einstellungen","Profil, Postfach und Automatik verwalten.",btn("Assistent öffnen","setup","","settings","primary"))+
    `<div class="columns"><div class="stack">${card("Datenschutzprofil",line("Name",esc(D.profile.name||"–"))+line("Absender",esc(D.profile.email||"–"))+
    line("Rechtsraum",D.profile.place==="eu"?"Deutschland / EU / EWR":esc(D.profile.place)),btn("Bearbeiten","setup","0","","flat"))}
    ${card("Gmail",line("Verbindung",pill(mailText(),mailReady()?"green":""))+line("Zuletzt geprüft",date(D.mail.verified))+
      btnRow(btn("Verbindung testen","test-mail")+(D.mail.configured?btn("Zugang entfernen","remove-mail","","","warn"):"")),btn("Einrichten","setup","1","","flat"))}
    ${card("Lokale KI",line("Modell",esc(D.ai.model||"Aus"))+line("Server",esc(D.ai.enabled?D.ai.endpoint:"–"))+line("Geprüft",date(D.ai_test))+
      line("Automatische Prüfung",D.ai.automatic?(D.ai.automatic_excerpt?"Mit maskiertem Auszug":"Nur Status und Kategorie"):"Aus"),btn("Bearbeiten","setup","3","","flat"))}
    </div><div class="stack">${card("Zeitplan",line("Postfach",s.read_inbox?`Alle ${s.inbox_minutes} Min.`:"Aus")+
      line("Tägliche Prüfung",esc(s.daily_time))+line("Wochenlauf",days[s.weekday]+" · "+esc(s.time))+
      line("Neue Schreiben",s.weekly_limit+" pro Woche")+line("Versand",s.send_automatically?"Automatisch":"Entwürfe")+
      line("Erinnerungen",s.reminders?"Aktiviert":"Aus")+btnRow(s.enabled?btn("Pausieren","pause","","pause"):btn("Aktivierung prüfen","setup","4","play","primary")),
      btn("Bearbeiten","setup","2","","flat"))}
      ${card("Weitere Funktionen","<p>Formulare, Plattformen, Kontaktregeln und Werkzeuge der ursprünglichen Anwendung.</p>"+btn("Werkzeuge öffnen","tools","","settings"))}</div></div>`+laws();
}
function wizard(){
  const p=D.profile, s=selectedPlan||D.schedule, a=D.ai;
  const places=tools.find(t=>t.name==="fdb_setup").choices.place.map(o=>[o.value,o.value==="eu"?"Deutschland / EU / EWR":o.label]);
  const data=Object.entries({Name:p.name,"E-Mail":p.email,Weitere:p.email2,Ort:[p.city,p.region,p.country].filter(Boolean).join(", ")}).filter(([,v])=>v);
  const title=["Dein Datenschutzprofil","Gmail verbinden","Läufe planen","Lokale KI einrichten","Einstellungen prüfen"][step];
  const intro=["Für die erste Anfrage genügen Name, E-Mail und Rechtsraum.","Die Anmeldung wird für Versand und Empfang getestet. Dabei geht keine Nachricht raus.",
    "Du bestimmst, wie oft Privacy Desk arbeitet und welche Standardpost es versenden darf.",
    "Dieser Schritt ist optional. Standardanfragen und Fristen funktionieren auch ohne KI.",
    "Prüfe die Zusammenfassung und entscheide, ob Privacy Desk im Hintergrund arbeiten darf."][step];
  let main="",side="",action="Weiter";
  if(step===0){
    main=(D.schedule.enabled?note("Profiländerungen erst nach einer Pause. "+btn("Pausieren","pause","","pause","flat"),"alert"):"")+
      field("name","Vollständiger Name",p.name,"text",'required autocomplete="name" maxlength="160"')+
      field("email","Absenderadresse",p.email,"email",'required autocomplete="email" placeholder="Gmail-Adresse für die Automatik"')+
      select("place","Rechtsraum",places,p.place||"eu")+
      `<details ${p.email2||p.city||p.region||p.country||p.alias_domain?"open":""}><summary>Zusätzliche Angaben · optional</summary>
      ${field("email2","Weitere bekannte E-Mail-Adressen, mit Komma getrennt",p.email2)}
      ${toggle("reply_only","Absender nur für Antworten nutzen",p.reply_only,"Für die Suche werden nur die weiteren E-Mail-Adressen genannt.")}
      ${field("alias_domain","Eigene Catch-all-Domain · nur manuelle Entwürfe",p.alias_domain)}<small>Für Gmail leer lassen. Bei einer Catch-all-Domain erhält jeder Broker einen eigenen Alias für den manuellen Versand.</small>${field("city","Ort",p.city)}${field("region","Region",p.region)}${field("country","Land",p.country)}</details>`;
    side=card("Welche Daten gehen raus?",note("Name und E-Mail stehen in der Anfrage. Jede zusätzliche Angabe kann ebenfalls im Schreiben erscheinen.")+
      "<p>Der Rechtsraum bestimmt den Brieftext. Eine Adresse, Telefonnummer oder Ausweiskopie ist hier nicht erforderlich.</p>"+
      "<p>Für die Gmail-Automatik muss die Absenderadresse mit dem Gmail-Konto übereinstimmen.</p>",icon("person"));
  } else if(step===1){
    main=field("address","Gmail-Adresse",p.email||D.mail.address,"email","required")+
      field("app_password","Google-App-Passwort","","password",`autocomplete="new-password" placeholder="${D.mail.configured?"Leer lassen zum Beibehalten":"16 Zeichen"}"`)+
      note("Verschlüsselt im CT gespeichert. Das normale Google-Passwort wird nicht benötigt.")+
      btn("Ohne Gmail fortfahren","no-mail","","","flat");
    side=card("Google vorbereiten",`<ol><li>Bestätigung in zwei Schritten im Google-Konto einschalten.</li>
      <li>App-Passwort für „Privacy Desk“ erzeugen.</li><li>Code hier eingeben. Leerzeichen werden entfernt.</li></ol>${link("Google-App-Passwörter","https://myaccount.google.com/apppasswords")}
      <p>Bei manchen Google-Konten ist diese Funktion gesperrt. Tuta bleibt manuell nutzbar.</p>`,icon("inbox"));
    action="Testen & weiter";
  } else if(step===2){
    main=toggle("send_automatically","Standardanfragen automatisch versenden",s.send_automatically,"Nur geprüfte Listeneinträge und EU-Standardbriefe.")+
      toggle("reminders","Einmal an offene Anfragen erinnern",s.reminders,"Nach Fristprüfung und erfolgreichem Postfachabruf.")+
      toggle("read_inbox","Postfach automatisch prüfen",s.read_inbox)+
      `<div class="pair">${select("inbox_minutes","Postfachabruf",[15,30,60,120,360].map(n=>[n,`Alle ${n} Min.`]),s.inbox_minutes)}
      ${field("daily_time","Tägliche Fristenprüfung",s.daily_time,"time","required")}
      ${select("weekday","Wochentag",days.map((d,i)=>[i,d]),s.weekday)}
      ${field("time","Uhrzeit",s.time,"time","required")}
      ${field("weekly_limit","Neue Anfragen pro Woche",s.weekly_limit,"number",'min="1" max="20" required')}
      ${field("timezone","Zeitzone",s.timezone,"text","required")}</div>`;
    side=card("Sicherheitsregeln",note("Sonderfälle bleiben gesperrt, bis du sie prüfst.")+
      "<p>Das Wochenlimit umfasst manuelle und automatische Erstsendungen im Web. Versäumte Termine werden beim nächsten Lauf nachgeholt.</p>"+
      "<p>Formulare, CAPTCHA, Identitätsnachweise und frei formulierte Antworten werden nie automatisch versendet.</p>",icon("time"));
  } else if(step===3){
    main=aiFields(a);
    side=aiSide();
  } else {
    main=line("Profil",esc(p.name||"Fehlt"))+line("Gmail",pill(mailText(),mailReady()?"green":""))+
      line("Postfach",s.read_inbox?`Alle ${s.inbox_minutes} Min.`:"Manuell")+line("Fristen",esc(s.daily_time)+" Uhr")+
      line("Wochenlauf",days[s.weekday]+" · "+esc(s.time))+line("Versand",s.send_automatically?`Automatisch · max. ${s.weekly_limit} neu`:"Nur Entwürfe")+
      line("Erinnerungen",s.send_automatically&&s.reminders?"Einmalig":"Manuell")+line("KI",esc(a.enabled?a.model:"Aus"))+
      line("Zeitgeber",pill(D.system.timer?"Erreichbar":"Noch kein Signal",D.system.timer?"green":"amber"))+
      (!D.system.timer?note("Ohne Timersignal ist der automatische Betrieb nicht bestätigt. Unter System & Wartung prüfen.","alert"):"")+
      toggle("activate","Automatik aktivieren",s.enabled,"Der erste Versand erfolgt zum Wochentermin oder durch einen bestätigten manuellen Lauf.");
    side=card("Daten im Schreiben",data.map(([k,v])=>line(k,esc(v))).join("")+
      note("Diese Daten können für die Zuordnung an Broker übertragen werden. Nur erforderliche Angaben behalten."),icon("send"));
    action="Einrichtung speichern";
  }
  return heading("Einrichtung",`Schritt ${step+1} von 5`,btn("Zur Übersicht","go","overview"))+
    `<div class="steps">${steps.map((t,i)=>`<div class="${i===step?"current":i<step?"past":""}"><b>${i<step?icon("check"):i+1}</b><span>${t}</span></div>`).join("")}</div>
    ${D.schedule.migration?note("Bisherige Konfiguration übernommen. Bitte Gmail testen und die Automatik erneut aktivieren.","alert"):""}
    <div class="columns setup"><article><h2>${title}</h2><p>${intro}</p><form id="wizard">${main}
    <div class="row footer">${step?btn("Zurück","back"):"<span></span>"}<button type="submit" class="primary">${action}${icon("right")}</button></div></form></article>
    <div class="stack">${side}</div></div>`;
}
const fields=["weekly_limit","time","weekday","timezone","read_inbox","daily_time","inbox_minutes","send_automatically","reminders"];
const scheduleData=s=>Object.fromEntries(fields.map(k=>[k,s[k]]));
async function advance(form){
  const f=form.elements, data=Object.fromEntries(new FormData(form));
  if(step===0){
    const args=Object.fromEntries(Object.entries(data).filter(([k,v])=>k!=="reply_only" && v.trim()));
    if (f.reply_only.checked) args.reply_only="yes";
    if(!D.schedule.enabled) await api("profile",args);
    else if (["name","email","email2","alias_domain","city","region","country","place","reply_only"].some(k=>
      (args[k]||"")!==(k==="reply_only"?D.profile[k]?"yes":"":D.profile[k]||""))) throw Error("Vor Profiländerungen zuerst die Automatik pausieren.");
  }
  if(step===1) {
    await api("mail",data);
    f.app_password.value="";
    toast("SMTP und IMAP erfolgreich geprüft.");
  }
  if(step===2) {
    const plan=scheduleData(data);
    for(const k of ["weekly_limit","weekday","inbox_minutes"]) plan[k]=Number(data[k]);
    for(const k of ["send_automatically","read_inbox","reminders"]) plan[k]=f[k].checked;
    if(plan.send_automatically && (!plan.read_inbox || D.profile.place!=="eu" || !mailReady())) throw Error("Für den Automatikversand EU-Profil, Gmail-Test und Postfachabruf aktivieren.");
    if(plan.read_inbox&&!mailReady()) throw Error("Gmail zuerst testen oder Postfachabruf deaktivieren.");
    selectedPlan={...plan,enabled:D.schedule.enabled};
  }
  if(step===3) await api("ai/settings",aiForm(f));
  if(step===4){
    if(!D.profile.name) throw Error("Bitte zuerst ein Profil einrichten.");
    await api("automation",{...scheduleData(selectedPlan||D.schedule),enabled:f.activate.checked,complete:true},"PUT");
    selectedPlan=null;
    return go("overview",true);
  }
  step++; await reload(); window.scrollTo(0,0);
}
function caseDialog(r){
  current=r;
  const decision=(label,action,style="")=>btn(label,"decide",action,"",style);
  const reviewBtn=D.ai.enabled&&r.law==="gdpr"?btn("KI-Prüfung","ai",r.ref,"review")+
    (D.second_ai?btn("Zweitmeinung","second-ai",r.ref,"review"):""):"";
  let html=`<div class="row">${statePill(r)}<code>${esc(r.ref)}</code></div>`+
    line("Empfänger",esc(r.to||"Kein E-Mail-Kontakt"))+line("Antwort bis (geschätzt)",date(r.due))+
    (r.theirs?line("Broker-Referenz",esc(r.theirs)):"")+
    `<details ${!r.sent?"open":""}><summary>${esc(r.subject)}</summary><pre>${esc(r.body)}</pre></details>`;
  if(r.kind) html+=`<h3>${esc(words[r.kind]||r.kind)}</h3><pre>${esc(r.excerpt||"Original im Gmail-Postfach prüfen.")}</pre>`;
  if(r.pending){
    html+=note("Zustellung unklar. Vor der Entscheidung im Gmail-Ordner „Gesendet“ nachsehen. Keine automatische Wiederholung.","alert")+
      line("Versandversuch",date(r.pending.at))+line("Message-ID",esc(r.pending.id))+
      btnRow(decision("War versendet","sent")+decision("Sicher nicht versendet","not_sent","warn"));
  }else if(!r.sent||r.form){
    html+=btnRow((r.form && r.form_url?link("Formular öffnen",r.form_url):"")+decision("Extern versendet","mark")+
      (r.form?btn("Nachweis gefordert","id",r.ref):reviewBtn+(mailReady()&&!r.skipped?decision("Einzeln freigeben & senden","send","primary"):"")));
   }else if(r.settled && r.review){
    html+=btnRow(decision("Gelöscht","done")+decision("Kein Eintrag","no_record")+decision("Wieder öffnen","wait"));
  }else if(!r.settled){
    html+=btnRow(decision("Gelöscht","done")+decision("Kein Eintrag","no_record")+decision("Abwarten","wait")+
      (r.law==="gdpr"?decision("Um 2 Monate verlängert","extend"):""))+
      '<details><summary>Frist korrigieren</summary><p>Versandtag und Eingang können abweichen. Bei Feiertagen oder einer anderen bestätigten Frist das Datum selbst wählen.</p>'+
      field("until","Antwort bis","","date",'id="until"')+decision("Datum speichern","deadline")+'</details>'+
      (r.ai_result?`<h3>KI-Vorschlag · ${r.ai_result.with_excerpt?"mit maskiertem Auszug":"nur Statusdaten"}</h3>
      ${r.ai_result.at?`<small>${esc(r.ai_result.model)} · ${date(r.ai_result.at)} · Angaben und Rechtsgrundlagen prüfen</small>`:""}<pre>${esc(r.ai_result.analyse)}</pre><pre>${esc(r.ai_result.entwurf)}</pre>${btn("Vorschlag übernehmen","auto-draft")}`:"")+
      `<label>Antwortentwurf<textarea maxlength="5000" rows="7" id="draft" placeholder="Antwort prüfen, dann separat speichern …">${esc(r.draft)}</textarea></label>`+
      btnRow((r.suggestion?btn("Textvorlage einsetzen","suggest"):"")+reviewBtn+decision("Entwurf speichern","save")+(r.draft&&mailReady()&&!r.skipped?decision("Freigeben & senden","send","primary"):""))+
      "<small>Nur der gespeicherte Text wird nach deiner Freigabe übermittelt. Keine Anhänge. Platzhalter und Rechtsgrundlagen vor dem Senden prüfen.</small>";
  }
  html+=`<details><summary>Verlauf</summary>${r.log.map(entry=>`<p>${esc(entry)}</p>`).join("")}</details>`;
  dialog(r.company,html);
}
async function openCase(ref){
  caseDialog(await api("cases/"+encodeURIComponent(ref)));
}
async function decide(action){
  const r=current, body=$("#draft")?.value||"";
  const until=action==="deadline"?$("#until").value:null;
  if(action==="deadline"&&!until) throw Error("Bitte ein Datum wählen.");
  const prompt={deadline:"Antwortfrist für diesen Vorgang ändern?",send:`Genau diese Nachricht von ${D.profile.email} an ${r.to} senden? Auch bei pausierter Automatik wird sie jetzt verschickt.`,
    sent:"Verbindlich als bereits gesendet vermerken?",not_sent:"Sicher, dass Gmail diese Nachricht nicht angenommen hat?",
    mark:"Externen Versand als erledigt vermerken?",extend:"Begründete Verlängerung auf insgesamt drei Monate vermerken?",
    wait:"Als wartend markieren und den bisherigen Antwortentwurf verwerfen?",done:"Löschung als bestätigt vermerken?",
    no_record:"Als „kein Eintrag“ abschließen?"};
  if(action!=="save"&&!confirm(prompt[action])) return;
  await api("cases/"+encodeURIComponent(r.ref),{action,revision:r.revision,body,until,confirm:action!=="save"});
  await reload();
  if(action==="save") await openCase(r.ref);
  else $("#modal").close();
  toast(action==="send"?"Von Gmail angenommen.":"Entscheidung gespeichert.");
}
async function aiPreview(ref,second=false){
  formBeforeAI=$("#draft")?.value||"";
  const input={ref:ref==="all"?"":ref,draft:formBeforeAI,second};
  preview={input,data:await api("ai/preview",input)};
  const {payload,endpoint,refs}=preview.data;
  dialog(second?"Zweitmeinung prüfen":"KI-Vorschau",line("Lokaler Server",esc(endpoint))+line("Modell",esc(payload.model))+
    note("Nur die folgenden Inhalte werden an dein Modell gesendet. Prüfe den Auszug auf verbliebene persönliche Angaben.")+
    `<h3>Falldaten</h3><pre>${esc(JSON.stringify(JSON.parse(payload.messages[1].content),null,2))}</pre>
    <details><summary>Vollständige Übertragung anzeigen</summary><pre>${esc(JSON.stringify(payload,null,2))}</pre></details>`+
    btnRow((refs?"":btn("Zurück","return"))+btn("Lokale Prüfung starten","analyze","","review","primary")));
}
function restoreCase(text){
  caseDialog(current);
  if($("#draft")) $("#draft").value=text;
}
async function analyze(){
  const {input,data}=preview;
  const answer=await api("ai/review",{...input,digest:data.digest});
  preview.answer=answer;
  dialog("KI-Prüfung",note("Maschineller Vorschlag. Rechtsgrundlagen und Daten vor jeder Verwendung prüfen.","alert")+
    `<h3>Einschätzung</h3><pre>${esc(answer.analyse)}</pre>`+
    (data.refs?`<details open><summary>Fallnummern · nur lokal</summary>${data.refs.map((ref,i)=>btn((i+1)+" · "+ref,"case",ref,"","flat")).join(" ")}</details>`:
    `<h3>Entwurf</h3><pre>${esc(answer.entwurf)}</pre>`+
      btnRow(btn("Zurück","return")+(current.sent&&answer.entwurf?btn("Als Entwurf übernehmen","adopt","","","primary"):"")))+laws());
}
function openTool(name,ref=""){
  const t=tools.find(t=>t.name===name);
  const fields=Object.entries(t.fields).map(([k,desc])=>{
    const title=labels[k]||k, req=t.required.includes(k)?"required":"";
    if(t.choices[k]) return select(k,title,t.choices[k].map(o=>[o.value,words[o.value]||o.label]),"");
    if(k==="text"&&name==="fdb_read_reply")return `<label>Antwort mit Betreff<textarea rows="7" maxlength="20000" required name="text"></textarea></label>`;
    return field(k,title,k==="ref"?ref:"",k==="limit"?"number":k==="email"?"email":"text",req+(k==="limit"?' min="1" max="500"':""));
  }).join("");
  dialog(toolNames[name],`<form id="tool" data-name="${name}">${fields}${name==="fdb_read_reply"?note("Nur passende Brokerantworten einfügen. Sie können den Fallstatus ändern."):""}
    <button class="primary" type="submit">Ausführen</button></form>`);
}
function displayResult(value,level=0){
  if (level>5) return "";
  if (Array.isArray(value)) return value.length?value.slice(0,100).map(row=>`<div class="result">${displayResult(row,level+1)}</div>`).join(""):empty("Keine Einträge");
  if (value && typeof value==="object") return Object.entries(value).map(([key,v])=>{
    if(["draft","send_page","forms_page","page_for_the_person"].includes(key))return "";
    const names={...labels,ref:"Referenz",subject:"Betreff",body:"Schreiben",to:"Empfänger",broker:"Broker",meaning:"Bedeutung",kind:"Kategorie",
      added:"Hinzugefügt",marked_sent:"Als versendet markiert",letters:"Entwürfe",forms:"Formulare",requests:"Anfragen",status:"Status",added_to:"Ergänzt"};
    const content=key==="ref"?btn(v,"case",v,"","flat"):displayResult(v,level+1);
    return `<div class="entry"><small>${esc(names[key]||key.replaceAll("_"," "))}</small>${content}</div>`;
  }).join("");
  return `<span>${esc(typeof value==="string"&&Object.hasOwn(words,value)?words[value]:value)}</span>`;
}
async function executeTool(form){
  const name=form.dataset.name;
  const result=await tool(name,Object.fromEntries([...new FormData(form)].filter(([,v])=>v.trim())));
  dialog(toolNames[name],btnRow((result?.send_page?link("Sendeseite","/outbox/send.html"):"")+
    (result?.forms_page||result?.page_for_the_person?link("Formularseite","/outbox/forms.html"):""))+displayResult(result));
  await reload();
}
async function run(task){
  const sends=D.schedule.enabled&&D.schedule.send_automatically&&["all","daily","weekly"].includes(task);
  if(sends&&!confirm("Der Lauf kann Standardpost über Gmail versenden. Jetzt starten?")) return;
  const result=await api("automation/run",{task,confirm_send:sends});
  await reload();
  dialog("Lauf abgeschlossen", result.results.map(r=>line(words[r.task],pill(r.ok?"OK":"Fehler",r.ok?"green":"amber"))+`<p>${esc(r.summary)}</p>`).join(""));
}
function draw(){
  navigation();
  $("#page").innerHTML= view==="setup"?wizard():view==="overview"?overview():view==="settings"?settings():view==="system"?system():listPage();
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
  draw();
}
async function go(target,refresh=false){
  const [next,f]=target.split("/");
  if (!Object.hasOwn(routes,next)) return;
  closeMenu();
  $("#modal").close();
  view=next; query=""; filter=f||""; page=1; selectedPlan=null;
  history.replaceState(null,"","#"+next);
  if (refresh||view==="brokers") await reload(); else draw();
  window.scrollTo(0,0);
}
async function action(key,v){
  switch(key){
    case "go": return go(v,true);
    case "setup": step=Number(v||0); view="setup"; selectedPlan=null; draw(); window.scrollTo(0,0); break;
    case "back": step--; draw(); break;
    case "no-mail":
      selectedPlan={...D.schedule,send_automatically:false,read_inbox:false,reminders:false};
      step=2; draw(); break;
    case "pause":
      await api("automation/pause",{}); await reload(); toast("Automatik pausiert. Laufende Übertragungen können noch abgeschlossen werden."); break;
    case "test-mail": await api("mail/test",{}); await reload(); toast("SMTP und IMAP erfolgreich geprüft."); break;
    case "remove-mail":
      if(confirm("Automatik stoppen und gespeicherten Gmail-Zugang entfernen?")){await api("mail/remove",{});await reload();}
      break;
    case "run": return run(v);
    case "case": return openCase(v);
    case "decide": return decide(v);
    case "id": openTool("fdb_form_demands_id",v);break;
    case "tool": openTool(v); break;
    case "tools":
      dialog("Weitere Werkzeuge",`<div class="pair">${tools.filter(t=>toolNames[t.name]&&t.name!=="fdb_setup").map(t=>btn(toolNames[t.name],"tool",t.name)).join("")}</div>`);break;
    case "skip": {
      const row=brokerList.find(b=>b.key===v);
      if(!row.skip&&!confirm(`${row.name} ausschließen? Offene Entwürfe für diesen Broker werden entfernt.`)) return;
      await api("brokers",{key:v,skip:!row.skip});await reload();break;
    }
    case "page": page+=Number(v);listRows();window.scrollTo(0,0);break;
    case "ai": return aiPreview(v);
    case "second-ai": return aiPreview(v,true);
    case "analyze": return analyze();
    case "return": return restoreCase(formBeforeAI);
    case "adopt": restoreCase(preview.answer.entwurf.replaceAll("[NAME]",()=>D.profile.name));break;
    case "suggest": if(!$("#draft").value || confirm("Aktuellen Entwurf durch Textvorlage ersetzen?")) $("#draft").value=current.suggestion; break;
    case "auto-draft": $("#draft").value=current.ai_result.entwurf.replaceAll("[NAME]",()=>D.profile.name);break;
    case "ai-resources": return showResources();
    case "ai-test":
      toast("Test läuft. Der erste Modellstart kann etwas dauern.");
      await api("ai/test",aiForm($("#wizard").elements));
      toast("Test mit erfundenem Fall erfolgreich. Antwortformat stimmt.");return showResources();
    case "ai-select": return applyModel(v);
    case "ai-load":
      if(managed($("#wizard").elements)&&confirm(v+" auf dieses Gerät herunterladen? Ollama verbindet sich dafür mit der Modell-Registry.")){
        monitorDownload(await api("ai/pull",{model:v,confirm:true}));
      }
      break;
    case "models": {
      const f=$("#wizard").elements;
      if(managed(f)) return detectAI();
      const data=await api("ai/models",aiForm(f));
      if(!data.models.length)throw Error("Keine lokalen Modelle gefunden.");
      chooseModels(f,data.models);toast("Modellliste geladen.");break;
    }
    case "update": {
      const u=await api("system/updates",{});
      $("#update-info").textContent=u.different?`Abweichender Stand auf GitHub · ${u.latest.slice(0,12)}. Änderungen vor dem Update prüfen.`:"Zweig ist aktuell."; break;
    }
    case "reload": await reload();toast("Ansicht aktualisiert.");break;
  }
}
async function busy(el,work){
  if(el?.disabled) return;
  if(el){el.disabled=true;el.setAttribute("aria-busy","true");}
  try{await work();}
  catch(e){toast(e.message,true);}
  finally{if(el){el.disabled=false;el.removeAttribute("aria-busy");}}
}
document.addEventListener("submit",e=>{
  e.preventDefault();
  busy(e.submitter,()=>e.target.id==="wizard"?advance(e.target):executeTool(e.target));
});
document.addEventListener("click",e=>{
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
    f.model.innerHTML=option("","Modell wählen","");
    if(!isLocal(f)) f.guard.value="off";
    else if(f.guard.value==="off") f.guard.value="local";
  }
  syncAI();
  if(["enabled","provider","endpoint"].includes(e.target.name)) initAI();
  else if(["guard","min_local_mib","min_host_mib","max_cpu"].includes(e.target.name))
    showResources().catch(e=>toast(e.message,true));
});
for(const k of ["menu","close","reload"]) $("#"+k).innerHTML=icon(k);
$("#menu").onclick=()=>{document.body.classList.add("expanded");$("#shade").hidden=false;$("#menu").setAttribute("aria-expanded","true");};
$("#shade").onclick=closeMenu;
$("#close").onclick=()=>$("#modal").close();
$("#reload").onclick=()=>busy($("#reload"),()=>action("reload"));
window.addEventListener("keydown",e=>{if(e.key==="Escape") closeMenu();});
reload().catch(e=>{ $("#page").textContent=e.message+" Bitte Ansicht aktualisieren."; });
