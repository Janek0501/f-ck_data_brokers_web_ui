const $ = (s) => document.querySelector(s);
let tools = [];
let activeTool = null;
let requestPage = 1;
const titles = { overview: "Übersicht", brokers: "Broker & Daten", requests: "Anfragen", actions: "Aktionen", automation: "Automatisierung" };
const labels = {
  name: "Vollständiger Name", email: "E-Mail-Adresse", email2: "Weitere bekannte E-Mail-Adressen",
  city: "Ort / Stadt", region: "Region / Bundesland", country: "Land", place: "Rechtsraum",
  reply_only: "Neue E-Mail nur für Datenschutzanfragen", alias_domain: "Eigene Catch-all-Domain",
  text: "Text / Suchbegriff", limit: "Anzahl", match: "Nur Broker mit diesem Namen",
  ref: "Anfrage-Referenz", url: "Formular-URL", refs: "Referenzen", kind: "Bedeutung der Antwort",
  phrase: "Wortgruppe aus der Antwort", on: "Geschäftliche Datenbroker einbeziehen",
  undo: "Übersprungene Broker wieder aufnehmen", read_inbox: "Postfach vorher lesen"
};

function toast(message) {
  const el = $("#toast");
  el.textContent = message;
  el.classList.remove("hidden");
  window.clearTimeout(toast.timer);
  toast.timer = window.setTimeout(() => el.classList.add("hidden"), 3200);
}
async function api(url, opts = {}) {
  const response = await fetch(url, { ...opts, headers: { ...(opts.body ? { "Content-Type": "application/json" } : {}), ...(opts.headers || {}) } });
  if (response.status === 401) {
    toast("Anmeldung fehlgeschlagen oder Sitzung abgelaufen.");
    throw new Error("Nicht angemeldet");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Anfrage fehlgeschlagen");
  return data;
}
function esc(value) {
  return String(value).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function show(view) {
  document.querySelectorAll(".view").forEach(el => el.classList.add("hidden"));
  $("#" + view).classList.remove("hidden");
  document.querySelectorAll(".nav").forEach(el => el.classList.toggle("active", el.dataset.view === view));
  $("#page-title").textContent = titles[view] || "Privacy Desk";
  if (view === "requests") loadRequests(false);\n  if (view === "automation") loadAutomation();
}
document.querySelectorAll(".nav").forEach(button => button.addEventListener("click", () => show(button.dataset.view)));

function displayResult(target, data) {
  target.textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  target.classList.remove("hidden");
}
function addPageLinks(data) {
  document.querySelectorAll(".result-page-link").forEach(el => el.remove());
  const result = data?.result || data;
  const links = [];
  if (result?.send_page) links.push(["/outbox/send.html", "Briefentwürfe öffnen"]);
  if (result?.forms_page || result?.page_for_the_person) links.push(["/outbox/forms.html", "Formulare öffnen"]);
  for (const [href, label] of links) {
    const link = document.createElement("a");
    link.className = "button secondary result-page-link";
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = label;
    $("#tool-output").insertAdjacentElement("afterend", link);
  }
}
async function loadStatus(showMessage = false) {
  try {
    const data = await api("/api/status");
    const statLabels = {
      brokers_known: "BROKER IN DER LISTE",
      brokers_with_email: "BROKER MIT E-MAIL",
      requests: "ANFRAGEN GESAMT",
      overdue: "ÜBERFÄLLIGE ANFRAGEN"
    };
    const stats = Object.entries(statLabels)
      .filter(([key]) => ["string", "number"].includes(typeof data[key]))
      .map(([key, label]) => [label, data[key]]);
    $("#stats").innerHTML = stats.slice(0, 4).map(([key, value]) =>
      '<article class="stat"><small>' + esc(key) +
      '</small><strong>' + esc(value) + '</strong><span>Aktueller Stand</span></article>').join("") ||
      '<article class="stat"><small>STATUS</small><strong>Bereit</strong><span>API erreichbar</span></article>';
    await loadRequests(false);
    if (showMessage) toast("Status aktualisiert");
  } catch (error) {
    $("#stats").innerHTML = '<article class="stat"><small>VERBINDUNG</small><strong>Fehler</strong><span>' + esc(error.message) + '</span></article>';
    toast(error.message);
  }
}
async function loadRequests(resetPage = false) {
  if (resetPage) requestPage = 1;
  const query = $("#request-search")?.value.trim() || "";
  const target = $("#request-results");
  try {
    const params = new URLSearchParams({ query, page: String(requestPage) });
    const data = await api("/api/requests?" + params.toString());
    requestPage = data.page;
    target.innerHTML = '<div class="request-count">' + esc(data.requests) + ' Anfragen insgesamt</div>' +
      (data.rows.length ? data.rows.map(item =>
        '<article class="request-item"><div><b>' + esc(item.company) + '</b><span class="request-state">' +
        esc(item.state) + '</span></div><div class="request-meta">Referenz: <code>' + esc(item.ref) +
        '</code> · Gesendet: ' + esc(item.sent || "noch nicht versendet") +
        (item.theirs ? ' · Broker-Referenz: ' + esc(item.theirs) : '') +
        '</div></article>').join("") : '<p class="muted">Noch keine passenden Anfragen vorhanden.</p>');
    $("#request-pagination").classList.toggle("hidden", data.pages <= 1);
    $("#request-page-info").textContent = "Seite " + data.page + " von " + data.pages;
    $("#request-prev").disabled = data.page <= 1;
    $("#request-next").disabled = data.page >= data.pages;
  } catch (error) {
    target.textContent = "Anfragen konnten nicht geladen werden: " + error.message;
    $("#request-pagination").classList.add("hidden");
  }
}
function fieldMarkup(tool, key, description) {
  const id = "f-" + key;
  const required = tool.required.includes(key);
  const title = labels[key] || key.replaceAll("_", " ");
  const choices = tool.choices?.[key];
  let control;
  if (choices) {
    control = '<select id="' + id + '" name="' + key + '"' + (required ? " required" : "") + '>' +
      (required ? '<option value="" selected disabled>Bitte auswählen …</option>' : '') +
      choices.map(option => '<option value="' + esc(option.value) + '">' + esc(option.label) + '</option>').join("") + '</select>';
  } else if (key === "limit") {
    control = '<input id="' + id + '" name="' + key + '" type="number" min="1" max="500" inputmode="numeric" placeholder="20">';
  } else if ((key === "text" && tool.name === "fdb_read_reply") || (["text", "phrase"].includes(key) && description.length > 100)) {
    control = '<textarea id="' + id + '" name="' + key + '" rows="7"' + (required ? " required" : "") + ' placeholder="Antwort inklusive Betreff hier einfügen …"></textarea>';
  } else {
    const inputType = key === "email" ? "email" : key === "url" || key === "website" ? "url" : "text";
    control = '<input id="' + id + '" name="' + key + '" type="' + inputType + '" autocomplete="off" placeholder="' + esc(description) + '"' + (required ? " required" : "") + '>';
  }
  return '<div class="field"><label for="' + id + '">' + esc(title) + (required ? " *" : "") +
    '</label>' + control + '<small>' + esc(description) + '</small></div>';
}
async function loadTools() {
  try {
    tools = await api("/api/tools");
    $("#tool-list").innerHTML = tools.map(tool =>
      '<button class="tool-item" data-name="' + esc(tool.name) + '"><b>' + esc(tool.name) +
      (tool.requires_confirmation ? " · Versand mit Bestätigung" : "") + '</b><span>' +
      esc(tool.description) + '</span></button>').join("");
    document.querySelectorAll(".tool-item").forEach(button =>
      button.addEventListener("click", () => openTool(button.dataset.name)));
  } catch (error) { $("#tool-list").textContent = error.message; }
}
function openTool(name) {
  activeTool = tools.find(tool => tool.name === name);
  if (!activeTool) return;
  $("#dialog-title").textContent = activeTool.name;
  $("#dialog-description").textContent = activeTool.description;
  $("#fields").innerHTML = Object.entries(activeTool.fields).map(([key, description]) =>
    fieldMarkup(activeTool, key, description)).join("");
  $("#confirm-wrap").classList.toggle("hidden", !activeTool.requires_confirmation);
  $("#confirm-send").checked = false;
  $("#tool-output").classList.add("hidden");
  $("#tool-form").querySelector('button[type="submit"]').disabled = false;
  $("#dialog").classList.remove("hidden");
  const first = $("#fields input, #fields select, #fields textarea");
  if (first) first.focus();
}
$("#close").addEventListener("click", () => $("#dialog").classList.add("hidden"));
$("#dialog").addEventListener("click", event => {
  if (event.target.id === "dialog") $("#dialog").classList.add("hidden");
});
$("#tool-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (!activeTool) return;
  const args = {};
  new FormData(event.currentTarget).forEach((value, key) => { if (value !== "") args[key] = value; });
  const confirmed = $("#confirm-send").checked;
  if (activeTool.requires_confirmation && !confirmed) {
    toast("Bitte den Versand ausdrücklich bestätigen.");
    return;
  }
  if (activeTool.name === "fdb_setup" && !args.place) {
    toast("Bitte den Rechtsraum auswählen.");
    return;
  }
  const button = event.currentTarget.querySelector('button[type="submit"]');
  button.disabled = true;
  button.textContent = "Wird ausgeführt …";
  try {
    const data = await api("/api/tools/" + encodeURIComponent(activeTool.name), {
      method: "POST", body: JSON.stringify({ arguments: args, confirm_send: confirmed })
    });
    displayResult($("#tool-output"), data);
    addPageLinks(data);
    if (data.ok) {
      toast("Aktion abgeschlossen");
      await loadStatus(false);
    } else toast(data.error || "Aktion fehlgeschlagen");
  } catch (error) {
    displayResult($("#tool-output"), { error: error.message });
    addPageLinks(null);
    toast(error.message);
  } finally {
    button.disabled = false;
    button.textContent = "Aktion ausführen";
  }
});
document.querySelectorAll("[data-tool]").forEach(button =>
  button.addEventListener("click", () => openTool(button.dataset.tool)));
$("#refresh").addEventListener("click", () => loadStatus(true));
$("#requests-refresh").addEventListener("click", () => loadRequests(false));
$("#search-requests").addEventListener("click", () => loadRequests(true));
$("#request-search").addEventListener("keydown", event => {
  if (event.key === "Enter") loadRequests(true);
});
$("#request-prev").addEventListener("click", () => { requestPage = Math.max(1, requestPage - 1); loadRequests(false); });
$("#request-next").addEventListener("click", () => { requestPage += 1; loadRequests(false); });
function displayBrokerResults(response) {
  const target = $("#broker-results");
  const data = response?.result;
  if (!response?.ok || !data || !Array.isArray(data.brokers)) {
    displayResult(target, response);
    return;
  }
  target.classList.remove("hidden");
  target.innerHTML = '<div class="broker-count">' + esc(data.matching) + ' Treffer · maximal ' + data.brokers.length + ' angezeigt</div>' +
    (data.brokers.length ? data.brokers.map(broker => {
      const website = ((broker.website || "").startsWith("https://") || (broker.website || "").startsWith("http://")) ?
        '<a href="' + esc(broker.website) + '" target="_blank" rel="noopener noreferrer">Website öffnen</a>' : "";
      const email = broker.email ? '<span>' + esc(broker.email) + '</span>' : '<span class="muted">Keine E-Mail hinterlegt</span>';
      const requests = Array.isArray(broker.requests) && broker.requests.length ?
        '<small>Anfragen: ' + broker.requests.map(item => esc(item.ref) + ' – ' + esc(item.state)).join(", ") + '</small>' : "";
      return '<article class="broker-result"><div><b>' + esc(broker.name) + '</b><span class="broker-status">' +
        esc(broker.status) + '</span></div><div class="broker-meta">' + email + (website ? ' · ' + website : '') + '</div>' + requests + '</article>';
    }).join("") : '<p class="muted">Keine passenden Broker gefunden.</p>');
}
$("#search-brokers").addEventListener("click", async () => {
  const query = $("#broker-search").value.trim();
  try {
    const data = await api("/api/tools/fdb_find_brokers", {
      method: "POST", body: JSON.stringify({ arguments: { text: query } })
    });
    displayBrokerResults(data);
  } catch (error) { displayResult($("#broker-results"), { error: error.message }); }
});
$("#broker-search").addEventListener("keydown", event => {
  if (event.key === "Enter") $("#search-brokers").click();
});
loadTools();
loadStatus(false);


async function loadAutomation() {
  try {
    const data = await api("/api/automation");
    $("#automation-enabled").checked = data.enabled;
    $("#gmail-address").value = data.gmail_address || "";
    $("#weekly-limit").value = String(data.weekly_limit || 20);
    $("#gmail-app-password").placeholder = data.password_configured ? "App-Passwort ist gespeichert" : "16-stelliges App-Passwort";
    $("#automation-state").textContent = data.enabled ? "Aktiv" : "Deaktiviert";
    $("#automation-state").classList.toggle("success", data.enabled);
    $("#automation-last-run").textContent = data.last_run || "Noch kein Lauf protokolliert.";
    $("#automation-last-result").textContent = data.last_result ? JSON.stringify(data.last_result, null, 2) : "Noch keine Ergebnisse.";
  } catch (error) { toast(error.message); }
}

$("#automation-form")?.addEventListener("submit", async event => {
  event.preventDefault();
  const button = event.submitter;
  button.disabled = true;
  try {
    const payload = {
      enabled: $("#automation-enabled").checked,
      gmail_address: $("#gmail-address").value.trim(),
      weekly_limit: Number($("#weekly-limit").value),
      app_password: $("#gmail-app-password").value
    };
    await api("/api/automation", { method: "POST", body: JSON.stringify(payload) });
    $("#gmail-app-password").value = "";
    toast("Automatisierungseinstellungen gespeichert.");
    await loadAutomation();
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; }
});

$("#gmail-test")?.addEventListener("click", async () => {
  try {
    await api("/api/automation/test", { method: "POST", body: "{}" });
    toast("Gmail SMTP und IMAP funktionieren.");
  } catch (error) { toast(error.message); }
});

$("#automation-run")?.addEventListener("click", async () => {
  const button = $("#automation-run");
  button.disabled = true;
  button.textContent = "Lauf wird ausgeführt …";
  try {
    const result = await api("/api/automation/run", { method: "POST", body: "{}" });
    $("#automation-last-result").textContent = JSON.stringify(result, null, 2);
    toast("Automatiklauf abgeschlossen.");
    await loadAutomation();
    await loadStatus(false);
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; button.textContent = "Jetzt einmal ausführen"; }
});
