"use strict";

const $ = (id) => document.getElementById(id);
const upload = $("upload");
const preview = $("preview");
const question = $("question");
let apiKey = "";
let report = null;
let previewUrl = null;
let videoChanged = false;
let reviewCursor = -1;

const categories = {langage_grossier: "Langage grossier", violence_visuelle: "Violence visuelle", objet_sensible: "Objet sensible (YOLO)"};
const elements = {titre: "Titre", description: "Description", miniature: "Miniature", "image_vidéo": "Image vidéo", audio: "Audio"};
const states = {"analysé": "analysé", non_fourni: "non fourni", indisponible: "indisponible"};

function node(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

async function api(path, options = {}, key = apiKey) {
  if (!key) throw new Error("Connectez la clé d’accès.");
  const headers = new Headers(options.headers);
  headers.set("Authorization", "Bearer " + key);
  const response = await fetch(path, {...options, headers});
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "La requête a échoué.");
  }
  return response.status === 204 ? null : response.json();
}

function json(data) {
  return {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)};
}

function status(target, message, error = false) {
  target.textContent = message;
  target.classList.toggle("error", error);
}

$("access").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = $("api-key");
  const submit = event.submitter;
  submit.disabled = true;
  try {
    await api("/api/monitoring", {}, input.value);
    apiKey = input.value;
    input.value = "";
    $("access").classList.add("connected");
    status($("access-status"), "Accès connecté pour cet onglet.");
    refreshMonitoring();
  } catch (error) {
    status($("access-status"), error.message, true);
  } finally {
    submit.disabled = false;
  }
});

$("video").addEventListener("change", () => {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  const video = $("video").files[0];
  previewUrl = video ? URL.createObjectURL(video) : null;
  preview.hidden = !video;
  if (previewUrl) preview.src = previewUrl;
  else preview.removeAttribute("src");
  videoChanged = true;
  for (const button of $("alerts").querySelectorAll(".passage-action")) button.hidden = true;
});

$("example").addEventListener("click", () => {
  $("title").value = "Merde, tout le tournage est perdu !";
  $("description").value = "Exemple fictif pour vérifier les alertes avant publication.";
  $("title").focus();
});

upload.addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = new FormData(upload);
  for (const input of [$("video"), $("thumbnail")]) {
    if (!input.files.length) body.delete(input.name);
    input.disabled = true;
  }
  upload.setAttribute("aria-busy", "true");
  $("analyze").disabled = true;
  $("analyze").textContent = "Analyse en cours…";
  if (!report) {
    $("report-empty").classList.add("loading");
    $("report-empty-title").textContent = "Analyse en cours";
    $("report-empty-detail").textContent = "Les résultats s’afficheront ici.";
  }
  status($("upload-status"), "Analyse en cours. Le premier chargement des modèles peut prendre quelques minutes.");
  try {
    report = await api("/api/analyser", {method: "POST", body});
    videoChanged = false;
    reviewCursor = -1;
    $("filter-status").value = "";
    $("filter-element").value = "";
    renderReport();
    status($("upload-status"), "Rapport disponible.");
    refreshMonitoring();
  } catch (error) {
    status($("upload-status"), error.message, true);
  } finally {
    upload.removeAttribute("aria-busy");
    $("analyze").disabled = false;
    $("analyze").textContent = "Analyser";
    $("report-empty").classList.remove("loading");
    if (!report) {
      $("report-empty-title").textContent = "Aucune analyse pour le moment";
      $("report-empty-detail").textContent = "Ajoute un fichier ou du texte, puis lance l’analyse.";
    }
    $("video").disabled = false;
    $("thumbnail").disabled = false;
  }
});

function decision(alert) {
  return alert.avis || alert.statut || "à vérifier";
}

function renderSummary() {
  const count = report.alertes.length;
  const partial = report.controles.some((check) => check.statut === "indisponible");
  const pending = report.alertes.filter((alert) => !alert.avis).length;
  $("alert-total").textContent = count;
  $("alert-pending").textContent = pending;
  $("alert-reviewed").textContent = count - pending;
  $("summary").textContent = (count ? count + (count === 1 ? " alerte détectée. " : " alertes détectées. ")
    + pending + " à vérifier." : "Aucune alerte sur les éléments analysés.") + (partial ? " Certains contrôles sont indisponibles." : "");
}

function renderReport() {
  renderSummary();
  $("summary").hidden = false;
  $("report-empty").hidden = true;
  $("report-metrics").hidden = false;
  $("export").hidden = false;
  $("export-html").hidden = false;
  $("checks").hidden = false;
  $("checks").replaceChildren(...report.controles.map((check) => {
    const item = node("li", "");
    item.append(node("span", check.nom), node("span", states[check.statut], "check-state"));
    item.dataset.state = check.statut;
    if (check.note) item.append(node("small", check.note, "check-note"));
    return item;
  }));
  $("review-tools").hidden = !report.alertes.length;
  $("alerts").replaceChildren(...report.alertes.map(renderAlert));
  applyFilters();
}

function applyFilters() {
  const decisionFilter = $("filter-status").value;
  const elementFilter = $("filter-element").value;
  let visible = 0;
  let hasPending = false;
  for (const [index, card] of Array.from($("alerts").children).entries()) {
    const alert = report.alertes[index];
    const matches = (!decisionFilter || decision(alert) === decisionFilter)
      && (!elementFilter || alert.element === elementFilter);
    card.hidden = !matches;
    if (matches) {
      visible++;
      hasPending ||= !alert.avis;
    }
  }
  $("alerts").hidden = visible === 0;
  $("next-alert").disabled = !hasPending;
  $("filtered-alerts").hidden = !report.alertes.length || !(decisionFilter || elementFilter);
  $("filtered-alerts").textContent = visible ? visible + " sur " + report.alertes.length + " affichée(s)."
    : "Aucune alerte ne correspond aux filtres.";
}

for (const id of ["filter-status", "filter-element"]) {
  $(id).addEventListener("change", () => {
    reviewCursor = -1;
    applyFilters();
  });
}

$("next-alert").addEventListener("click", () => {
  const cards = Array.from($("alerts").children);
  const pending = cards.map((card, index) => index).filter((index) => !cards[index].hidden && !report.alertes[index].avis);
  if (!pending.length) return;
  reviewCursor = pending.find((index) => index > reviewCursor) ?? pending[0];
  cards[reviewCursor].focus();
});

function action(text, run) {
  const button = node("button", text, "outline");
  button.type = "button";
  button.addEventListener("click", run);
  return button;
}

function evidence(alert, item) {
  const end = alert.fin_s !== null && alert.fin_s > alert.debut_s
    ? "–" + alert.fin_s.toFixed(1)
    : "";
  const timestamp = alert.debut_s === null ? "" : " · " + alert.debut_s.toFixed(1) + end + " s";
  item.append(node("strong", categories[alert.categorie] + " · " + elements[alert.element] + timestamp));
  item.append(node("p", alert.preuve));
  if (alert.objets?.length) {
    const text = alert.objets.map((object) => object.classe + " · " + Math.round(object.confiance * 100) + " %").join(" / ");
    item.append(node("p", text, "secondary"));
  }
  if (alert.contexte === "ordinaire_possible") {
    item.append(node("p", "Contexte ordinaire possible. Examiner le passage avant de décider.", "secondary"));
  }
  if (/^[A-Za-z0-9+/]+={0,2}$/.test(alert.image_jpeg_base64 || "")) {
    const image = node("img", "", "evidence-image");
    image.src = "data:image/jpeg;base64," + alert.image_jpeg_base64;
    image.alt = alert.image_seconde == null ? "Miniature analysée" : "Image échantillonnée à " + alert.image_seconde + " s";
    image.loading = "lazy";
    const figure = node("figure", "", "evidence-figure");
    figure.append(image, node("figcaption", image.alt, "secondary"));
    item.append(figure);
  }
  if (alert.source && /^https:\/\//.test(alert.source.url)) {
    const link = node("a", alert.source.titre);
    link.href = alert.source.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    const line = node("p", "", "secondary");
    line.append(link);
    item.append(line);
  }
}

function renderAlert(alert, index) {
  const owner = report;
  const item = node("li", "", "alert");
  item.tabIndex = -1;
  item.setAttribute("aria-label", categories[alert.categorie] + " · " + elements[alert.element]);
  item.addEventListener("focusin", () => { reviewCursor = index; });
  const decisionLabel = node("span", decision(alert), "decision");
  decisionLabel.dataset.state = decision(alert);
  item.append(decisionLabel);
  evidence(alert, item);
  const actions = node("div", "", "alert-actions");
  if (alert.debut_s !== null && !preview.hidden && !videoChanged) {
    const passage = action("Voir le passage", () => {
      preview.currentTime = alert.debut_s;
      preview.focus();
    });
    passage.classList.add("passage-action");
    actions.append(passage);
  }
  actions.append(action("Pourquoi cette alerte ?", () => {
    question.value = "Pourquoi cette alerte ?";
    question.focus();
    ask({question: question.value, categorie: alert.categorie, element: alert.element});
  }));
  const message = node("small", "");
  message.setAttribute("role", "status");
  const feedbackButtons = [];
  for (const [label, choice] of [["Confirmer", "confirmée"], ["Écarter", "écartée"]]) {
    const button = action(label, async () => {
      if (alert.avis === choice) return;
      const initiatedWithFocus = item.contains(document.activeElement);
      feedbackButtons.forEach((other) => { other.disabled = true; });
      try {
        await api("/api/avis", json({categorie: alert.categorie, choix: choice}));
        alert.avis = choice;
        if (report !== owner) return;
        decisionLabel.textContent = decision(alert);
        decisionLabel.dataset.state = decision(alert);
        renderSummary();
        feedbackButtons.forEach((other) => other.setAttribute("aria-pressed", String(other === button)));
        status(message, "Alerte " + choice + ".");
        const cardHadFocus = item.contains(document.activeElement)
          || (initiatedWithFocus && document.activeElement === document.body);
        applyFilters();
        if (item.hidden && cardHadFocus) {
          const target = $("next-alert").disabled ? $("filter-status") : $("next-alert");
          target.focus();
        }
      } catch (error) {
        status(message, error.message, true);
      } finally {
        feedbackButtons.forEach((other) => { other.disabled = false; });
      }
    });
    button.setAttribute("aria-pressed", String(alert.avis === choice));
    feedbackButtons.push(button);
    actions.append(button);
  }
  const notes = node("details", "", "alert-notes");
  notes.append(node("summary", "Note de relecture"));
  const input = node("textarea", "");
  input.rows = 2;
  input.maxLength = 500;
  input.setAttribute("aria-label", "Note de relecture");
  input.value = alert.note_relecture || "";
  input.addEventListener("input", () => { alert.note_relecture = input.value; });
  notes.append(input);
  item.append(actions, message, notes);
  return item;
}

function downloadReport(body, type, name) {
  const url = URL.createObjectURL(new Blob([body], {type}));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 500);
}

$("export").addEventListener("click", () => {
  if (!report) return;
  const alertes = report.alertes.map((alert) => ({...alert, statut: decision(alert)}));
  downloadReport(JSON.stringify({...report, alertes}, null, 2), "application/json", "rapport-youtube.json");
});

$("export-html").addEventListener("click", () => {
  if (!report) return;
  const doc = document.implementation.createHTMLDocument("Rapport avant publication");
  doc.documentElement.lang = "fr";
  const charset = doc.createElement("meta");
  charset.setAttribute("charset", "utf-8");
  doc.head.prepend(charset);
  const style = node("style", "body{font:16px system-ui;max-width:52rem;margin:2rem auto;padding:0 1rem;color:#172b27}li.alert{border:1px solid #ccd8d1;margin:1rem 0;padding:1rem;list-style:none;break-inside:avoid}img{max-width:100%;height:auto}figure{margin:0}a{color:#1d694e}span.decision{display:block;font-weight:700;margin-bottom:.4rem}.review-note{white-space:pre-wrap;overflow-wrap:anywhere}");
  doc.head.append(style);
  const checks = node("ul", "");
  for (const check of report.controles) {
    checks.append(node("li", check.nom + " · " + states[check.statut] + (check.note ? " · " + check.note : "")));
  }
  doc.body.append(node("h1", "Rapport avant publication"), node("p", $("summary").textContent),
    node("h2", "Contrôles"), checks);
  if (report.alertes.length) {
    const list = node("ul", "");
    for (const alert of report.alertes) {
      const item = node("li", "", "alert");
      item.append(node("span", decision(alert), "decision"));
      evidence(alert, item);
      if (alert.note_relecture?.trim()) {
        item.append(node("h3", "Note de relecture"), node("p", alert.note_relecture, "review-note"));
      }
      const image = item.querySelector("img");
      if (image) image.loading = "eager";
      list.append(item);
    }
    doc.body.append(node("h2", "Alertes et décisions"), list);
  }
  downloadReport("<!doctype html>\n" + doc.documentElement.outerHTML, "text/html;charset=utf-8", "rapport-youtube.html");
});

$("ask").addEventListener("submit", (event) => {
  event.preventDefault();
  ask({question: question.value});
});

async function ask(payload) {
  const target = $("answer");
  const button = $("ask-button");
  if (button.disabled) return;
  button.disabled = true;
  target.replaceChildren(node("p", "Recherche dans la documentation…"));
  try {
    const result = await api("/api/assistant", json(payload));
    target.replaceChildren(node("p", result.reponse));
    if (result.mode === "generatif_local") {
      target.append(node("p", "Réponse générée localement avec Ollama.", "secondary"));
    } else if (result.mode === "extrait_documentaire") {
      target.append(node("p", "Réponse issue directement du corpus documentaire.", "secondary"));
    }
    if (result.sources.length) {
      const sources = node("ul", "");
      for (const source of result.sources) {
        const item = node("li", "");
        const link = node("a", source.titre);
        link.href = source.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        item.append(link);
        sources.append(item);
      }
      target.append(sources);
    }
  } catch (error) {
    target.replaceChildren(node("p", error.message, "error"));
  } finally {
    button.disabled = false;
  }
}

$("monitor-refresh").addEventListener("click", refreshMonitoring);

async function refreshMonitoring() {
  const button = $("monitor-refresh");
  if (button.disabled) return;
  button.disabled = true;
  try {
    const data = await api("/api/monitoring");
    $("monitor-metrics").hidden = false;
    $("monitor-count").textContent = data.compteurs.analyses || 0;
    $("monitor-alerts").textContent = data.compteurs.alertes || 0;
    $("monitor-latency").textContent = data.latence_mediane_s == null ? "—" : data.latence_mediane_s + " s";
    const drift = data.derive;
    const list = $("monitor-indicators");
    list.replaceChildren();
    list.hidden = !drift.indicateurs.length;
    const percentage = (number) => Math.round(number * 100) + " %";
    for (const indicator of drift.indicateurs) {
      const item = node("li", "");
      item.append(node("span", categories[indicator.indicateur] || "Analyses partielles"),
        node("span", percentage(indicator.reference) + " → " + percentage(indicator.recent), "check-state"));
      item.dataset.state = indicator.variation ? "indisponible" : "analysé";
      list.append(item);
    }
    const labels = {
      données_insuffisantes: "La comparaison nécessite 40 analyses terminées.",
      stable: "Taux d’alertes stables sur les deux dernières fenêtres.",
      variation_detectee: "Variation détectée. Examiner les exemples et les seuils.",
    };
    $("monitor-drift").textContent = labels[drift.statut];
    status($("monitor-status"), "Métriques enregistrées localement.");
  } catch (error) {
    status($("monitor-status"), error.message, true);
  } finally {
    button.disabled = false;
  }
}
