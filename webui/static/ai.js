"use strict";

function aiFields(a) {
  return toggle("enabled","Lokale KI verwenden",a.enabled)+
    `<fieldset id="ai-fields" ${a.enabled?"":"hidden disabled"}>
      ${select("provider","Schnittstelle",[["ollama","Ollama"],["openai","OpenAI-kompatibel · lokal"]],a.provider)}
      ${field("endpoint","Serveradresse im eigenen Netz",a.endpoint,"url","required")}
      <div id="ai-install" hidden></div>
      <label>Modell<select name="model">${option("","Modell wählen",a.model)}${a.model?option(a.model,a.model,a.model):""}</select></label>
      ${btnRow(btn("Modelle abrufen","models","","reload")+btn("Test ohne Falldaten","ai-test","","review"))}
      <h3>Auslastung prüfen</h3>
      ${select("guard","Vor jeder KI-Anfrage",[["local","Lokalen Arbeitsspeicher und CPU prüfen"],["pve","Lokal und auf dem Proxmox-Host prüfen"],["off","Keine Lastprüfung"]],a.guard)}
      <details id="ai-limits"><summary>Grenzwerte und Modellbetrieb</summary>
        <div id="resource-fields">
          ${field("min_local_mib","Mindestens lokal verfügbar (MiB)",a.min_local_mib,"number",'min="512" max="1048576" required')}
          ${field("min_host_mib","Mindestens auf dem Host verfügbar (MiB)",a.min_host_mib,"number",'min="512" max="1048576" required')}
          ${field("max_cpu","CPU höchstens (%)",a.max_cpu,"number",'min="10" max="100" required')}
        </div>
        <div id="ollama-options">
          ${field("context","Kontext (Tokens)",a.context,"number",'min="2048" max="32768" required')}
          ${toggle("unload","Nach jeder Antwort entladen",a.unload,"Sonst bleibt das Modell bis zu fünf Minuten geladen. Das kann die nächste Lastprüfung verzögern.")}
        </div>
      </details>
      <h3>Datenschutz und Freigabe</h3>
      ${toggle("excerpts","Textauszug bei manueller Prüfung",a.excerpts,"Vor dem Senden an das Modell siehst du die maskierten Daten.")}
      ${toggle("automatic","Sonderfälle automatisch vorprüfen",a.automatic,"Nur mit aktiver Automatik. Standardmäßig erhält die KI Status, Kategorie und Erinnerungskennzeichen.")}
      ${toggle("automatic_excerpt","Auch automatisch einen Auszug verwenden",a.automatic_excerpt,"Nur auf diesem Gerät. Bis zu 1.600 maskierte Zeichen ohne Einzelvorschau. Personenbezogene Angaben können verbleiben.")}
      </fieldset>`;
}

function aiSide() {
  return `<section class="stack" id="ai-side" hidden>
      ${resourceCard()}
      <div id="ai-catalog"></div>
    </section>`+
    card("Deine Kontrolle",note("Vorschläge werden erst nach deiner Prüfung und separaten Freigabe verschickt.")+
    "<p>Localhost bezeichnet das Gerät, auf dem Privacy Desk läuft. Erlaubt sind lokale IP-Adressen und localhost auf Port 11434, 1234, 8000, 8080 oder 13305.</p>"+
    "<p>Verwende einen eigenen Modellserver ohne Cloud-Weiterleitung. Der Modell-Download benötigt Internetzugang.</p>",icon("lock"));
}

function resourceCard(){
  return card("Verfügbare Ressourcen",'<div id="resources" aria-live="polite">Messung läuft …</div>',btn("Prüfen","ai-resources","","reload","flat"));
}

function aiQueueCard(){
  const q=D.ai_queue, last=q.last;
  return card("KI-Warteschlange",
    line("Wartend",fmt(q.count))+line("Vorschläge zur Prüfung",fmt(q.ready))+
    (last?line("Letzter Versuch",date(last.at))+`<p>${esc(last.message)}</p>`:"")+
    "<small>Pro Fünfminutenlauf wird höchstens ein Fall bearbeitet. Bei knappen Ressourcen warten die Fälle bis zum nächsten Lauf.</small>",
    pill(!q.running?"Pausiert":!D.system.timer?"Timer prüfen":q.count&&last?.kind==="waiting"?"Wartet":"Aktiv",
      q.running&&D.system.timer&&!(q.count&&last?.kind==="waiting")?"green":"amber"));
}

function aiForm(f){
  return {enabled:f.enabled.checked,provider:f.provider.value,endpoint:f.endpoint.value.trim(),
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
  f.automatic_excerpt.parentElement.hidden=!local||!f.automatic.checked;
  if(!local||!f.automatic.checked) f.automatic_excerpt.checked=false;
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
  const data=(name,s)=>!s?line(name,"Keine Messung"):
    line(name+" · RAM",fmt(s.available_mib)+(s.total_mib?" / "+fmt(s.total_mib):"")+" MiB")+
    line(name+" · CPU",fmt(s.cpu_percent)+" %");
  node.innerHTML=data("Lokal",r.local)+(r.host||r.mode==="pve"?data("PVE",r.host):"")+
    (r.host?`<small>Hostmessung vor ${r.host.age} s · gültig für ${r.max_age} s</small>`:"")+
    (r.mode==="off"?"<p>Lastprüfung ausgeschaltet.</p>":r.ready?note("Genügend Ressourcen für die eingestellten Grenzwerte.","check"):
      note(esc(r.reason)+" Die KI wartet.","alert"))+
    (r.mode==="pve"&&!r.host?`<p>${r.reason===r.host_error?"":esc(r.host_error)} Der Hostdienst stellt die Werte schreibgeschützt im CT bereit.</p>
      <code class="block">/mnt/privacy-desk-host/status.json</code><small>Einrichtung auf dem Host siehe docs/lokale-ki.md im Repository.</small>`:"");
}

function chooseModels(f,models,selected){
  const next=selected||f.model.value;
  f.model.innerHTML=option("","Modell wählen",next)+models.map(m=>option(m,m,next)).join("");
  if(!models.includes(next)&&models.length===1) f.model.value=models[0];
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
    info.innerHTML=note("Ollama antwortet noch nicht. Bei einer neuen Installation einmal im Debian-Container als root ausführen.")+
      '<code class="block">bash /opt/privacy-desk/deploy/proxmox/install-ollama.sh</code><p>Danach „Modelle abrufen“ wählen.</p>';
    el.innerHTML="";
    return;
  }
  chooseModels(f,data.models,selected);
  const loaded=data.loaded_mib===null?"Unbekannt":data.loaded_mib?fmt(data.loaded_mib)+" MiB":"Kein Modell geladen";
  const choices=Object.entries(D.ai_catalog).map(([m,[size,ram,host]])=>
    `<div class="model-choice"><div><strong>${esc(m)}</strong><small>ca. ${fmt(size)} MiB Download · RAM-Grenzwerte<br>Lokal ${fmt(ram)} MiB · PVE ${fmt(host)} MiB</small></div>
    ${data.models.includes(m)?btn("Auswählen","ai-select",m,"","flat"):btn("Laden","ai-load",m)}</div>`).join("");
  el.innerHTML=card("Ollama vor Ort",line("Modellspeicher",loaded)+choices+
    '<div id="ai-download" role="status"></div><small>Nur die Modellbezeichnung geht beim Download an die Registry. Es werden keine Falldaten benötigt.</small>',pill("Erreichbar","green"));
  if(data.download.state==="running") monitorDownload(data.download);
  else if(data.download.state==="error") $("#ai-download").textContent=data.download.message;
}

function applyModel(model){
  const f=$("#wizard").elements;
  f.model.value=model;
  f.min_local_mib.value=D.ai_catalog[model][1];
  f.min_host_mib.value=D.ai_catalog[model][2];
  showResources().catch(e=>toast(e.message,true));
  toast("Modell und RAM-Grenzwerte übernommen.");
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
        await detectAI(data.model);
        if($("#ai-download")) applyModel(data.model);
      }else at.textContent=data.message||"Status unbekannt. Modellliste erneut abrufen.";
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
