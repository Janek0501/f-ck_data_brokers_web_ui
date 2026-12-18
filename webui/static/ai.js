"use strict";

function aiFields(a) {
  return toggle("enabled",t("Lokale KI verwenden","Use local AI"),a.enabled)+
    `<fieldset id="ai-fields" ${a.enabled?"":"hidden disabled"}>
      ${select("provider",t("Schnittstelle","Interface"),[["ollama","Ollama"],["openai",t("OpenAI-kompatibel · lokal","OpenAI compatible · local")]],a.provider)}
      ${field("endpoint",t("Serveradresse im eigenen Netz","Local network server address"),a.endpoint,"url","required")}
      <div id="ai-install" hidden></div>
      <label>${t("Modell","Model")}<select name="model">${option("",t("Modell wählen","Choose model"),a.model)}${a.model?option(a.model,a.model,a.model):""}</select></label>
      ${btnRow(btn(t("Modelle abrufen","Get models"),"models","","reload")+btn(t("Test ohne Falldaten","Test without case data"),"ai-test","","review"))}
      <h3>${t("Auslastung prüfen","Check resources")}</h3>
      ${select("guard",t("Vor jeder KI-Anfrage","Before each AI request"),[["local",t("Lokalen Arbeitsspeicher und CPU prüfen","Check local RAM and CPU")],["pve",t("Lokal und auf dem Proxmox-Host prüfen","Check local and Proxmox host resources")],["off",t("Keine Lastprüfung","No resource check")]],a.guard)}
      <details id="ai-limits"><summary>${t("Grenzwerte und Modellbetrieb","Limits and model settings")}</summary>
        <div id="resource-fields">
          ${field("min_local_mib",t("Mindestens lokal verfügbar (MiB)","Minimum available locally (MiB)"),a.min_local_mib,"number",'min="512" max="1048576" required')}
          ${field("min_host_mib",t("Mindestens auf dem Host verfügbar (MiB)","Minimum available on the host (MiB)"),a.min_host_mib,"number",'min="512" max="1048576" required')}
          ${field("max_cpu",t("CPU höchstens (%)","Maximum CPU (%)"),a.max_cpu,"number",'min="10" max="100" required')}
        </div>
        <div id="ollama-options">
          ${field("context",t("Kontext (Tokens)","Context (tokens)"),a.context,"number",'min="2048" max="32768" required')}
          ${toggle("unload",t("Nach jeder Antwort entladen","Unload after each response"),a.unload,t("Sonst bleibt das Modell bis zu fünf Minuten geladen. Das kann die nächste Lastprüfung verzögern.","Otherwise, the model remains loaded for up to five minutes. This can delay the next check."))}
        </div>
      </details>
      ${field("timeout_seconds",t("Zeitlimit pro Antwort (60–900 Sekunden)","Response timeout (60–900 seconds)"),a.timeout_seconds,"number",'min="60" max="900" required')}
      <h3>${t("Datenschutz und Freigabe","Privacy and approval")}</h3>
      ${toggle("excerpts",t("Textauszug bei manueller Prüfung","Include an excerpt for manual review"),a.excerpts,t("Vor dem Senden an das Modell siehst du die maskierten Daten.","You see the masked data before sending it to the model."))}
      ${toggle("automatic",t("Sonderfälle automatisch prüfen und Antworten vorbereiten","Review special cases and prepare replies automatically"),a.automatic,t("Nur mit aktiver Automatik. Standardmäßig erhält die KI Status, Kategorie und Erinnerungskennzeichen.","Requires automation. By default the AI gets only status, category and reminder information."))}
      ${toggle("night_only",t("Automatische KI nur von 00 bis 06 Uhr","Automatic AI only from midnight to 6 am"),a.night_only,t("Zeitzone des Zeitplans. Manuelle Tests sind jederzeit möglich.","Schedule time zone. Manual tests remain available anytime."))}
      <label hidden>${t("Kleineres Ersatzmodell bei knappen Ressourcen","Smaller fallback when resources are low")}<select name="fallback" data-initial="${esc(a.fallback)}"></select></label>
      <small id="fallback-note"></small>
      ${toggle("automatic_excerpt",t("Auch automatisch einen Auszug verwenden","Include an excerpt automatically"),a.automatic_excerpt,t("Nur auf diesem Gerät. Bis zu 1.600 maskierte Zeichen ohne Einzelvorschau. Personenbezogene Angaben können verbleiben.","This device only. Up to 1,600 masked characters without individual preview. Personal data may remain."))}
      </fieldset>`;
}

function aiSide() {
  return `<section class="stack" id="ai-side" hidden>
      ${resourceCard()}
      ${livePanel()}
      <div id="ai-catalog"></div>
    </section>`+
    card(t("Deine Kontrolle","You stay in control"),note(t("Vorschläge werden erst nach deiner Prüfung und separaten Freigabe verschickt.","A suggestion can be sent only after your review and separate approval."))+
    t("<p>Localhost bezeichnet das Gerät, auf dem Privacy Desk läuft. Erlaubt sind lokale IP-Adressen und localhost auf Port 11434, 1234, 8000, 8080 oder 13305.</p>","<p>Localhost is the device running Privacy Desk. Use a private IP or localhost on port 11434, 1234, 8000, 8080 or 13305.</p>")+
    t("<p>Verwende einen eigenen Modellserver ohne Cloud-Weiterleitung. Der Modell-Download benötigt Internetzugang.</p>","<p>Use your own model server without cloud routing. Downloading a model requires internet access.</p>"),icon("lock"));
}

function resourceCard(){
  return card(t("Verfügbare Ressourcen","Available resources"),t('<div id="resources" aria-live="polite">Messung läuft …</div>','<div id="resources" aria-live="polite">Measuring …</div>'),btn(t("Prüfen","Check"),"ai-resources","","reload","flat"));
}

function aiQueueCard(){
  const q=D.ai_queue, last=q.last;
  return card(t("KI-Warteschlange","AI queue"),
    line(t("Wartend","Waiting"),fmt(q.count))+line(t("Vorschläge zur Prüfung","Suggestions to review"),fmt(q.ready))+
    (last?line(t("Letzter Versuch","Last attempt"),date(last.at))+`<p>${esc(systemText(last.message))}</p>`:"")+
    t("<small>Pro geplantem KI-Lauf wird höchstens ein Fall bearbeitet. Bei knappen Ressourcen warten die Fälle bis zum nächsten Lauf.</small>","<small>At most one case is processed per scheduled AI run. If resources are low, cases wait until the next run.</small>"),
    pill(!q.running?t("Pausiert","Paused"):!D.system.timer?t("Timer prüfen","Check timer"):q.count&&last?.kind==="waiting"?t("Wartet","Waiting"):t("Aktiv","Active"),
      q.running&&D.system.timer&&!(q.count&&last?.kind==="waiting")?"green":"amber"));
}

function aiForm(f){
  return {language,enabled:f.enabled.checked,provider:f.provider.value,endpoint:f.endpoint.value.trim(),
    timeout_seconds:Number(f.timeout_seconds.value),night_only:f.automatic.checked&&f.night_only.checked,
    fallback:managed(f)&&f.automatic.checked&&f.guard.value!=="off"?f.fallback.value:"",
    model:f.model.value,excerpts:f.excerpts.checked,automatic:f.automatic.checked,
    automatic_excerpt:f.automatic.checked&&f.automatic_excerpt.checked,guard:f.guard.value,
    min_local_mib:Number(f.min_local_mib.value),min_host_mib:Number(f.min_host_mib.value),
    max_cpu:Number(f.max_cpu.value),context:Number(f.context.value),unload:f.unload.checked};
}

function isLocal(f){
  try {
    return ["127.0.0.1","localhost","[::1]"].includes(new URL(f.endpoint.value).hostname);
  } catch {return false;}
}
function managed(f) {
  return f.provider.value==="ollama" && /^http:\/\/(127\.0\.0\.1|localhost):11434\/?$/i.test(f.endpoint.value.trim());
}

function syncAI(){
  const f=$("#wizard").elements, on=f.enabled.checked, local=isLocal(f), ollama=local&&f.provider.value==="ollama";
  $("#ai-fields").hidden=$("#ai-fields").disabled=$("#ai-side").hidden=!on;
  $("#resource-fields").hidden=f.guard.value==="off";
  f.min_host_mib.parentElement.hidden=f.guard.value!=="pve";
  $("#ollama-options").hidden=!ollama;
  $("#ai-limits").hidden=!ollama&&f.guard.value==="off";
  f.excerpts.parentElement.hidden=!local;
  if(!local) f.excerpts.checked=false;
  f.automatic_excerpt.parentElement.hidden=!local||!f.automatic.checked;
  if(!local||!f.automatic.checked) f.automatic_excerpt.checked=false;
  f.night_only.parentElement.hidden=!f.automatic.checked;
  updateFallback(f);
  if(!managed(f)||!on) {
    $("#ai-catalog").innerHTML="";
    $("#ai-install").hidden=true;
  }
}

let measurement=0;
async function showResources(){
  const node=$("#resources"), id=++measurement;
  if(!node) return;
  const form=$("#ai-fields")?aiForm($("#wizard").elements):D.ai;
  const r=await api("ai/resources",form);
  if(!node.isConnected||id!==measurement) return;
  currentReading={node,r};
  renderCatalog();
  const budget=(key,min)=>{
    const free=r[key]?.available_mib;
    if(free==null||free>=min) return "";
    const label=key==="host"?"PVE":t("Lokal","Local");
    return line(label+t(" · fehlender RAM"," · RAM shortfall"),fmt(min-free)+" MiB");
  };
  const data=(name,s)=>!s?line(name,t("Keine Messung","No reading")):
    line(name+" · RAM",fmt(s.available_mib)+(s.total_mib?" / "+fmt(s.total_mib):"")+" MiB")+
    line(name+" · CPU",fmt(s.cpu_percent)+" %");
  node.innerHTML=data(t("Lokal","Local"),r.local)+(r.host||r.mode==="pve"?data("PVE",r.host):"")+
    (r.mode!=="off"?budget("local",form.min_local_mib):"")+(r.mode==="pve"?budget("host",form.min_host_mib):"")+
    (r.host?`<small>${t("Hostmessung vor ","Host reading ")}${r.host.age}${t(" s · gültig für "," s ago · valid for ")}${r.max_age} s</small>`:"")+
    ($("#ai-fields")&&managed($("#wizard").elements)&&(form.context>4096||form.timeout_seconds<600)?
      `<details><summary>${t("Langsame CPU oder Zeitüberschreitung?","Slow CPU or timeout?")}</summary><p>${t("4.096 Kontext-Tokens verringern bei großem Kontext den RAM-Bedarf. Mindestens 600 Sekunden geben dem Modell mehr Zeit. Modell und Lastprüfung bleiben unverändert.","A 4,096-token context can reduce memory use. At least 600 seconds allow more time. Model and resource checks stay unchanged.")}</p>${btn(t("CPU-Einstellungen übernehmen","Apply CPU settings"),"ai-cpu")}</details>`:"")+
    (r.mode==="off"&&r.ready?t("<p>Lastprüfung ausgeschaltet.</p>","<p>Resource check disabled.</p>"):r.ready?note(t("Genügend Ressourcen für die eingestellten Grenzwerte.","Enough resources at the current thresholds."),"check"):
      note(esc(systemText(r.reason))+t(" Die KI wartet."," The AI will wait."),"alert"))+
    (r.mode==="pve"&&!r.host?`<p>${r.reason===r.host_error?"":esc(systemText(r.host_error))}${t(" Der Hostdienst stellt die Werte schreibgeschützt im CT bereit."," The host provides read-only values to the container.")}</p>
      <code class="block">/mnt/privacy-desk-host/status.json</code><small>${t("Einrichtung auf dem Host siehe docs/lokale-ki.md im Repository.","See docs/lokale-ki.md in the repository for host setup.")}</small>`:"");
}

function chooseModels(f,models,selected){
  const next=selected||f.model.value;
  f.model.innerHTML=option("",t("Modell wählen","Choose model"),next)+models.map(m=>option(m,m,next)).join("");
  updateFallback(f);
}

let pollDownload;
async function detectAI(selected=""){
  clearTimeout(pollDownload);
  const el=$("#ai-catalog"), f=$("#wizard")?.elements;
  if(!el||!f.enabled.checked||!managed(f)) return;
  const data=await api("ai/ollama");
  if(!el.isConnected||!f.enabled.checked||!managed(f)) return;
  const info=$("#ai-install");
  info.hidden=data.online;
  if(!data.online){
    info.innerHTML=note(t("Ollama antwortet noch nicht. Bei einer neuen Installation einmal im Debian-Container als root ausführen.","Ollama is not responding. For a new installation, run this once as root in the Debian container."))+
      t('<code class="block">bash /opt/privacy-desk/deploy/proxmox/install-ollama.sh</code><p>Danach „Modelle abrufen“ wählen.</p>','<code class="block">bash /opt/privacy-desk/deploy/proxmox/install-ollama.sh</code><p>Then select Get models.</p>');
    el.innerHTML="";
    return;
  }
  chooseModels(f,data.models,selected);
  const loaded=data.loaded_mib===null?t("Unbekannt","Unknown"):data.loaded_mib?fmt(data.loaded_mib)+" MiB":t("Kein Modell geladen","No model loaded");
  const lastFilter=$("#catalog-filter")?.value||"all";
  const choices=catalogControls();
  el.innerHTML=card(t("Ollama vor Ort","Local Ollama"),line(t("Modellspeicher","Model memory"),loaded)+choices+
    t('<div id="ai-download" role="status"></div><small>Die Registry sieht Modell und Verbindungsdaten. Der Download übermittelt keine Falldaten.</small>','<div id="ai-download" role="status"></div><small>The registry receives the model name. No case data is needed.</small>'),pill(t("Erreichbar","Reachable"),"green"));
  $("#catalog-filter").value=lastFilter;
  renderCatalog();
  if(data.download.state==="running") monitorDownload(data.download);
  else if(data.download.state==="error") $("#ai-download").textContent=systemText(data.download.message);
}

function applyModel(model){
  const f=$("#wizard").elements;
  if(!managed(f)||!Object.hasOwn(D.ai_catalog,model)||![...f.model.options].some(o=>o.value===model)) return;
  f.model.value=model;
  f.fallback.dataset.initial="";
  updateFallback(f);
  renderCatalog();
  f.min_local_mib.value=D.ai_catalog[model][1];
  f.min_host_mib.value=D.ai_catalog[model][2];
  showResources().catch(e=>toast(e.message,true));
  toast(t("Modell und RAM-Grenzwerte übernommen.","Model and RAM thresholds applied."));
}
function monitorDownload(progress){
  const at=$("#ai-download");
  if(!at) return;
  at.textContent=progress.model+" · "+progress.percent+" % geladen";
  clearTimeout(pollDownload);
  pollDownload=setTimeout(async()=>{
    if(!at.isConnected) return;
    try{
      const data=await api("ai/pull");
      if(!at.isConnected) return;
      if(data.state==="running") monitorDownload(data);
      else if(data.state==="done"){
        await detectAI();
        if($("#ai-download")){
          $("#catalog-filter").value="installed";
          renderCatalog();
          await showResources();
          toast(t("Download abgeschlossen. Gewünschtes Modell auswählen.","Download complete. Select your preferred model."));
        }
      }else at.textContent=systemText(data.message)||t("Status unbekannt. Modellliste erneut abrufen.","Status unknown. Refresh models.");
    }catch(e){at.textContent=e.message;}
  },1500);
}
function initAI(){
  if($("#ai-fields")){
    syncAI();
    if(!$("#wizard").elements.enabled.checked) return;
    detectAI().catch(e=>toast(e.message,true));
  }
  if($("#resources")) showResources().catch(e=>toast(e.message,true));
}
let currentReading;
function updateFallback(f){
  const pool=f.fallback;
  const enabled=managed(f)&&f.automatic.checked&&f.guard.value!=="off";
  const ram=D.ai_catalog[f.model.value]?.[1]||0;
  const choices=[...f.model.options].map(o=>o.value).filter(m=>D.ai_catalog[m]?.[1]<ram);
  const old=pool.value||pool.dataset.initial;
  pool.parentElement.hidden=!enabled||!ram;
  pool.innerHTML=option("",t("Bei Engpass warten","Wait when busy"),!old)+choices.map(m=>option(m,m,old)).join("");
  if(choices.length) pool.dataset.initial="";
  const entry=D.ai_catalog[pool.value];
  $("#fallback-note").textContent=enabled&&entry?
    t("Nur für automatische Prüfungen. Bei Engpässen gelten für das Ersatzmodell die niedrigeren Schwellen von ","For automated reviews only. When resources are low the fallback uses lower thresholds of ")+
    fmt(entry[1])+" MiB "+t("lokal","local")+(f.guard.value==="pve"?" · "+fmt(entry[2])+" MiB PVE":"")+".":"";
}
function renderCatalog(){
  const target=$("#catalog-results"),f=$("#wizard")?.elements;
  if(!target||!f||!managed(f)) return;
  const scope=$("#catalog-filter").value;
  const r=currentReading?.node===$("#resources")?currentReading.r:null;
  const cap=r?.limit_mib;
  $("#catalog-limit").innerHTML=line(t("Ollama-Dienstlimit","Ollama service cap"),cap==null?t("Unbekannt","Unknown"):cap?fmt(cap)+" MiB":t("Kein eigenes Limit","No separate limit"))+
    (r?.free_mib!=null?line(t("Freier Speicherplatz","Free disk space"),fmt(r.free_mib)+" MiB"):"");
  let count=0;
  const content=Object.entries(D.ai_catalog).map(([m,[size,ram,host]])=>{
    const installed=[...f.model.options].some(o=>o.value===m);
    const issues=[];
    const disk=!installed&&r?.free_mib!=null&&size+768>r.free_mib;
    const tooBig=r?.local?.total_mib&&r.local.total_mib<ram;
    const lowCap=cap&&cap<ram;
    if(disk) issues.push(t("Platte zu knapp","Low disk space"));
    if(tooBig) issues.push(t("CT zu klein","CT too small"));
    else if(r?.local?.available_mib<ram) issues.push(t("RAM knapp","Low RAM"));
    if(lowCap) issues.push(t("Dienstlimit zu niedrig","Service cap too low"));
    if(!r?.local||cap==null) issues.push(t("Messung unvollständig","Incomplete readings"));
    if(f.guard.value==="pve"&&(!r?.host||r.host.available_mib<host)) issues.push(r?.host?t("PVE-RAM knapp","Low PVE RAM"):t("PVE fehlt","No PVE reading"));
    if(f.guard.value!=="off"&&(r?.local?.cpu_percent>Number(f.max_cpu.value)||(f.guard.value==="pve"&&r?.host?.cpu_percent>Number(f.max_cpu.value)))) issues.push(t("CPU belegt","CPU busy"));
    if(scope==="fit"&&issues.length||scope==="installed"&&!installed||
       !["fit","installed","all",m.split(":")[0]].includes(scope)) return "";
    count++;
    const help=lowCap&&!tooBig&&r.local?.total_mib>=ram+768?
      `<details><summary>${t("Limit im CT anpassen","Adjust cap in CT")}</summary><small>${t("Als root nach dem Download ausführen. Startet den Ollama-Dienst neu. Ersetzt die Datei zz-privacy-desk-memory.conf.","Run as root after downloading. This restarts Ollama and replaces zz-privacy-desk-memory.conf.")}</small>
      <code class="block">mkdir -p /etc/systemd/system/privacy-desk-ollama.service.d &amp;&amp; printf '[Service]\\nMemoryMax=${ram}M\\n' &gt; /etc/systemd/system/privacy-desk-ollama.service.d/zz-privacy-desk-memory.conf &amp;&amp; systemctl daemon-reload &amp;&amp; systemctl restart privacy-desk-ollama.service</code></details>`:"";
    const active=f.model.value===m;
    return `<div class="catalog-row"><div class="model-choice"><div><strong>${esc(m)}</strong>
      <small>${installed?t("Installiert","Installed"):"≈ "+fmt(size)+" MiB"} · ${t("Lokal","Local")} ${fmt(ram)} MiB · PVE ${fmt(host)} MiB</small></div>
      ${active?pill(t("Ausgewählt","Selected"),"green"):installed?btn(t("Auswählen","Select"),"ai-select",m,"","flat"):disk?"":btn(t("Laden","Download"),"ai-load",m)}</div>
      <small class="${issues.length?"caution":""}">${issues.join(" · ")||t("Passt zur Messung","Fits current readings")}</small>${help}</div>`;
  }).join("");
  target.innerHTML=content||empty(t("Keine Modelle für diesen Filter.","No matching models."));
  $("#catalog-count").textContent=fmt(count)+" / "+fmt(Object.keys(D.ai_catalog).length);
}
function catalogControls(){
  const families=[...new Set(Object.keys(D.ai_catalog).map(m=>m.split(":")[0]))];
  return `<div id="catalog-limit"></div>
    <p>${t("Download und empfohlene RAM-Schwellen bei 4.096 Tokens. Größerer Kontext kann mehr RAM erfordern. Die Momentaufnahme ist keine Startgarantie.","Download and suggested RAM thresholds at 4,096 tokens. Larger contexts may need more memory. Current readings cannot guarantee startup.")}</p>
    <label>${t("Modellfilter","Filter models")} <span id="catalog-count"></span><select id="catalog-filter">
    ${[["all",t("Alle Modelle","All models")],["fit",t("Passt zur Messung","Fits current readings")],["installed",t("Installiert","Installed")],...families.map(x=>[x,x])].map(([k,v])=>option(k,v,"all")).join("")}</select></label>
    <div id="catalog-results"></div>`;
}
document.addEventListener("change",e=>{if(e.target.id==="catalog-filter") renderCatalog();});

let aiFeed;
function livePanel(){
  return card(t("KI live","Live AI"),`<p>${t("Verfolge laufende Prüfungen aus der Weboberfläche und der Automatik. Die Ansicht endet nach 20 Minuten oder beim Verlassen der Seite.","Watch reviews from the web app and scheduler. The view ends after 20 minutes or when you leave this page.")}</p>
    <div id="live-controls">${btnRow(btn(t("Status verfolgen","Watch status"),"live","status","play")+btn(t("Fragen und Antworten anzeigen","Show requests and replies"),"live","text","","primary"))}</div>
    <div id="live-output" hidden></div>`,btn(t("Anzeige stoppen","Stop viewing"),"live","off","","flat"));
}
function stopLive(){
  const feed=aiFeed;
  if(!feed) return;
  aiFeed=null;
  clearTimeout(feed.expiry);
  feed.controller.abort();
  feed.output.replaceChildren();
  $("#review-live")?.replaceChildren();
  feed.output.hidden=true;
  if($("#live-controls")) $("#live-controls").hidden=false;
}
function renderLive(feed,row){
  if(row.state==="ping") return;
  const mirror=$("#review-live");
  if(mirror&&$("#modal").open&&row.source===mirror.dataset.source&&row.state==="writing"){
    mirror.textContent=row.content||t("Antwort entsteht …","Generating …");
    mirror.scrollTop=mirror.scrollHeight;
  }
  clearTimeout(feed.expiry);
  const el=feed.output;
  el.replaceChildren();
  const labels={checking:t("Prüfe Modell und Ressourcen","Checking model and resources"),running:t("Warte auf Antwort","Waiting for response"),
    writing:t("Antwort entsteht · ungeprüft","Generating · unverified"),done:t("Antwortformat geprüft","Response format checked"),
    failed:t("Fehler","Error"),deferred:t("Verschoben","Deferred"),ready:t("Verbunden · warte auf KI-Anfrage","Connected · waiting for a request"),
    unavailable:t("Live-Kanal nicht verfügbar. CT-Rechte prüfen.","Live feed unavailable. Check CT permissions.")};
  const source={automatic:t("Automatisch","Automatic"),manual:t("Manuell","Manual"),second:t("Zweitmeinung","Second opinion"),test:"Test"};
  const add=(tag,text)=>{
    const node=document.createElement(tag);
    node.textContent=text;
    el.append(node);
    return node;
  };
  add("strong",labels[row.state]||"–");
  if(!row.id) return;
  add("p",`${source[row.source]} · ${row.model} · ${row.elapsed} s · ${row.chars} ${t("Zeichen","characters")}`);
  for(const [key,value] of Object.entries(row.resources||{})){
    const label=key==="host"?"PVE":t("Lokal","Local");
    add("p",label+" · "+(value.available==null?"?":fmt(value.available))+t(" MiB verfügbar · benötigt "," MiB available · minimum ")+fmt(value.minimum)+" MiB");
  }
  if(row.error) add("p",systemText(row.error));
  if(row.prompt){
    let question=row.prompt;
    try{question=JSON.stringify(JSON.parse(row.prompt),null,2);}catch{}
    add("h3",t("Anfrage an das Modell","Model input"));
    add("pre",question+(row.truncated?" …":""));
  }
  if(row.content){
    if(row.state==="done"){
      const answer=JSON.parse(row.content);
      add("h3",t("Einschätzung","Assessment"));add("pre",answer.analyse);
      if(answer.entwurf){add("h3",t("Entwurf","Draft"));add("pre",answer.entwurf);}
    }else{
      const partial=add("pre",row.content);
      partial.scrollTop=partial.scrollHeight;
    }
  }
  if(["failed","done","deferred"].includes(row.state)){
    feed.expiry=setTimeout(()=>{if(aiFeed===feed) renderLive(feed,{state:"ready"});},60000);
  }
}
async function startLive(text){
  if(text&&!confirm(t("Die Anzeige kann private Textreste enthalten. Nur auf einem geschützten Bildschirm öffnen. Fortfahren?","The feed can contain private text. Only open on a private screen. Continue?"))) return;
  stopLive();
  const feed=aiFeed={controller:new AbortController(),output:$("#live-output")};
  $("#live-controls").hidden=true;
  feed.output.hidden=false;
  feed.output.textContent=t("Verbindung wird aufgebaut …","Connecting …");
  let unavailable=false;
  try{
    const response=await fetch("/api/ai/live",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text}),cache:"no-store",signal:feed.controller.signal});
    if(response.status===401){location.replace("/login");return;}
    if(!response.ok||!response.body) throw Error();
    const reader=response.body.getReader(), decoder=new TextDecoder();
    let buffer="";
    while(aiFeed===feed){
      const {done,value}=await reader.read();
      if(done||aiFeed!==feed) break;
      buffer+=decoder.decode(value,{stream:true});
      const lines=buffer.split("\n");
      buffer=lines.pop();
      for(const line of lines){
        const row=JSON.parse(line);
        if(row.state==="unavailable") unavailable=true;
        renderLive(feed,row);
      }
    }
  }catch(e){if(!feed.controller.signal.aborted) unavailable=true;}
  finally{
    if(aiFeed===feed){
      stopLive();
      toast(unavailable?t("Live-Kanal nicht verfügbar. Verbindung und CT-Rechte prüfen.","Live feed unavailable. Check connection and CT permissions."):t("Live-Ansicht beendet.","Live view ended."),unavailable);
    }
  }
}
window.addEventListener("pagehide",stopLive);
document.addEventListener("visibilitychange",()=>{if(document.hidden) stopLive();});
