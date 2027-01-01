import {compareReports} from "./comparison.js";
import {actions, editList, exportCsv, rangeFor, validatePassage} from "./passages.js";

const $ = (id) => document.getElementById(id);
const upload = $("upload");
const preview = $("preview");
const question = $("question");
let apiKey = "";
let report = null;
let submittedText = {};
let comparison = null;
let previewUrl = null;
let videoChanged = false;
let playbackEnd = null;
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
  const response = await fetch(path, {...options, headers, redirect: "error", cache: "no-store"});
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const retry = Number(response.headers.get("Retry-After"));
    if (response.status === 429 && retry > 0) {
      throw new Error("Limite atteinte. Réessayez dans " + retry + " s.");
    }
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

$("disconnect").addEventListener("click", () => {
  apiKey = "";
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  upload.reset();
  $("access").reset();
  $("ask").reset();
  window.location.replace("/");
});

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
    $("disconnect").hidden = false;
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
  $("speech-options").hidden = !video;
  playbackEnd = null;
  preview.pause();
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
  const compare = report && $("compare-next").checked;
  if (!$("video").files.length) body.delete("langue");
  const inputs = {titre: body.get("titre").trim(), description: body.get("description").trim(),
                  video: Boolean($("video").files.length), miniature: Boolean($("thumbnail").files.length)};
  $("compare-next").disabled = true;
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
    const next = await api("/api/analyser", {method: "POST", body});
    comparison = compare ? compareReports(report, submittedText, next, inputs) : null;
    report = next;
    submittedText = inputs;
    $("compare-option").hidden = false;
    $("compare-next").checked = false;
    videoChanged = false;
    playbackEnd = null;
    preview.pause();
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
    $("compare-next").disabled = false;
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

function comparisonContent() {
  const content = node("div", "", "comparison-content");
  content.append(node("h3", "Avant et après"));
  content.append(node("p", "Alertes détectées : " + comparison.avant + " → " + comparison.apres));
  const groups = [
    ["disparues", "Disparues"], ["persistantes", "Persistantes"],
    ["nouvelles", "Nouvelles"], ["non_comparables", "Non comparables"]
  ];
  const counts = node("dl", "", "comparison-counts");
  const details = node("ul", "", "comparison-list");
  for (const [key, label] of groups) {
    const rows = comparison[key];
    const card = node("div", "");
    card.dataset.group = key;
    card.append(node("dt", label), node("dd", String(rows.length)));
    counts.append(card);
    for (const {avant, apres} of rows) {
      const item = apres || avant;
      const description = [label, elements[item.element], categories[item.categorie]];
      if (item.objet) description.push(item.objet);
      if (item.debut_s != null) {
        const time = interval => interval.debut_s.toFixed(2)
          + (interval.fin_s != null ? "–" + interval.fin_s.toFixed(2) : "") + " s";
        description.push(avant && apres && time(avant) !== time(apres)
          ? time(avant) + " → " + time(apres) : time(item));
      }
      details.append(node("li", description.join(" · ")));
    }
  }
  content.append(counts, details);
  if (comparison.non_comparables.length) {
    content.append(node("p", "Un élément ou un contrôle manque dans l’une des deux analyses.", "secondary"));
  }
  return content;
}

function renderReport() {
  renderSummary();
  renderPlan();
  const section = $("comparison");
  section.hidden = !comparison;
  section.replaceChildren();
  if (comparison) {
    section.append(comparisonContent(), action("Effacer la comparaison", () => {
      comparison = null;
      section.replaceChildren();
      section.hidden = true;
    }));
  }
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

function correctionAction(alert, owner, panel) {
  const field = {titre: $("title"), description: $("description")}[alert.element];
  const original = field ? submittedText[alert.element] : "";
  const button = action("Proposer une correction", async () => {
    if (field && original !== field.value.trim()) {
      status(panel, "Le texte a changé. Relancez l’analyse.", true);
      return;
    }
    button.disabled = true;
    status(panel, "Préparation de la proposition…");
    try {
      const proposal = await api("/api/correction", json({
        categorie: alert.categorie, element: alert.element, texte: original,
        debut_s: alert.debut_s, fin_s: alert.fin_s
      }));
      if (report !== owner) return;
      panel.replaceChildren(node("p", proposal.conseil));
      if (!proposal.proposition || !field) return;
      const candidate = node("textarea", "");
      candidate.value = proposal.proposition;
      candidate.maxLength = field.maxLength;
      candidate.rows = 3;
      candidate.setAttribute("aria-label", "Proposition modifiable");
      const apply = action("Appliquer au formulaire", () => {
        if (report !== owner || field.value.trim() !== original || !candidate.value.trim()) {
          status(panel, "Vérifiez le texte et relancez l’analyse.", true);
          return;
        }
        field.value = candidate.value.trim();
        alert.correction_appliquee = field.value;
        $("compare-next").checked = true;
        field.focus();
        status(panel, "Texte appliqué. Relancez l’analyse pour vérifier la modification.");
        status($("upload-status"), "Le rapport correspond à la version précédente. Relancez l’analyse.");
      });
      panel.append(candidate, apply, action("Ignorer", () => panel.replaceChildren()));
    } catch (error) {
      status(panel, error.message, true);
    } finally {
      button.disabled = false;
    }
  });
  return button;
}

function planList(items) {
  const list = node("ol", "");
  for (const item of items) {
    const bounds = item.debut_s.toFixed(2) + "–" + item.fin_s.toFixed(2) + " s";
    list.append(node("li", bounds + " · " + actions[item.action] + " · " + elements[item.element]));
  }
  return list;
}

function renderPlan() {
  const plan = editList(report.alertes);
  $("edit-plan").hidden = !plan.length;
  $("edit-list").replaceChildren(...planList(plan).children);
}

$("export-plan").addEventListener("click", () => {
  const items = editList(report.alertes);
  if (items.length) downloadReport(exportCsv(items), "text/csv;charset=utf-8", "plan-montage.csv");
});

preview.addEventListener("timeupdate", () => {
  if (playbackEnd !== null && preview.currentTime >= playbackEnd) {
    preview.pause();
    preview.currentTime = playbackEnd;
    playbackEnd = null;
  }
});
preview.addEventListener("ended", () => { playbackEnd = null; });

function passageEditor(alert) {
  const duration = report.duree_s;
  const panel = node("details", "", "passage-editor");
  const summary = node("summary", "Éditer le passage");
  const row = node("div", "", "passage-fields");
  const initial = alert.montage || rangeFor(alert, duration);
  function seconds(label, value) {
    const wrapper = node("label", label);
    const input = node("input", "");
    input.type = "number";
    input.min = "0";
    input.max = String(duration);
    input.step = "0.01";
    input.value = value.toFixed(2);
    wrapper.append(input);
    row.append(wrapper);
    return input;
  }
  const start = seconds("Début (s)", initial.debut_s);
  const end = seconds("Fin (s)", initial.fin_s);
  const label = node("label", "Action");
  const choice = node("select", "");
  for (const [value, text] of Object.entries(actions)) {
    const option = node("option", text);
    option.value = value;
    choice.append(option);
  }
  choice.value = alert.element === "audio" ? "muet" : "flouter";
  label.append(choice);
  row.append(label);
  const info = node("p", "", "secondary");
  info.setAttribute("role", "status");
  function read() {
    const edit = validatePassage(start.value, end.value, duration, choice.value);
    if (!edit) status(info, "Choisissez un début et une fin dans la vidéo (0 à " + duration + " s).", true);
    return edit;
  }
  const buttons = node("div", "", "alert-actions");
  const listen = action("Écouter avec contexte", async () => {
    const edit = read();
    if (!edit || videoChanged || preview.hidden) return;
    preview.pause();
    preview.currentTime = Math.max(0, edit.debut_s - 2);
    playbackEnd = Math.min(duration, edit.fin_s + 2);
    try {
      await preview.play();
      status(info, "Lecture avec 2 secondes de contexte de chaque côté.");
    } catch {
      playbackEnd = null;
      status(info, "Lecture indisponible pour ce format vidéo.", true);
    }
  });
  listen.classList.add("passage-action");
  const remove = action("Retirer du plan", () => {
    delete alert.montage;
    remove.hidden = true;
    summary.textContent = "Éditer le passage";
    renderPlan();
    status(info, "Passage retiré du plan.");
  });
  remove.hidden = true;
  buttons.append(listen, action("Enregistrer dans le plan", () => {
    const edit = read();
    if (!edit) return;
    alert.montage = edit;
    summary.textContent = "Passage enregistré · " + actions[edit.action];
    remove.hidden = false;
    renderPlan();
    status(info, "Modification enregistrée dans le plan de montage.");
  }), remove);
  panel.append(summary, row, buttons, info);
  return panel;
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
      playbackEnd = null;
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
  const correction = node("div", "", "correction");
  correction.setAttribute("aria-live", "polite");
  actions.append(correctionAction(alert, owner, correction));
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
  item.append(actions, message, correction);
  if (alert.debut_s !== null && report.duree_s > alert.debut_s) item.append(passageEditor(alert));
  item.append(notes);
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
  const data = {...report, alertes};
  if (comparison) data.comparaison = comparison;
  const plan = editList(report.alertes);
  if (plan.length) data.plan_montage = plan;
  downloadReport(JSON.stringify(data, null, 2), "application/json", "rapport-youtube.json");
});

$("export-html").addEventListener("click", () => {
  if (!report) return;
  const doc = document.implementation.createHTMLDocument("Rapport avant publication");
  doc.documentElement.lang = "fr";
  const charset = doc.createElement("meta");
  charset.setAttribute("charset", "utf-8");
  doc.head.prepend(charset);
  const style = node("style", "body{font:16px system-ui;max-width:52rem;margin:2rem auto;padding:0 1rem;color:#172b27}li.alert{border:1px solid #ccd8d1;margin:1rem 0;padding:1rem;list-style:none;break-inside:avoid}img{max-width:100%;height:auto}figure{margin:0}a{color:#1d694e}span.decision{display:block;font-weight:700;margin-bottom:.4rem}.review-note{white-space:pre-wrap;overflow-wrap:anywhere}");
  style.textContent += ".comparison-counts{display:flex;flex-wrap:wrap;gap:20px}.comparison-counts dd{margin:0;font-weight:bold}";
  doc.head.append(style);
  const checks = node("ul", "");
  for (const check of report.controles) {
    checks.append(node("li", check.nom + " · " + states[check.statut] + (check.note ? " · " + check.note : "")));
  }
  doc.body.append(node("h1", "Rapport avant publication"), node("p", $("summary").textContent),
    node("h2", "Contrôles"), checks);
  if (comparison) doc.body.append(comparisonContent());
  const plan = editList(report.alertes);
  if (plan.length) doc.body.append(node("h2", "Plan de montage"), planList(plan));
  if (report.alertes.length) {
    const list = node("ul", "");
    for (const alert of report.alertes) {
      const item = node("li", "", "alert");
      item.append(node("span", decision(alert), "decision"));
      evidence(alert, item);
      if (alert.correction_appliquee) {
        item.append(node("h3", "Texte appliqué au formulaire"), node("p", alert.correction_appliquee));
      }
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
    $("security-summary").hidden = false;
    $("security-denied").textContent = data.securite.acces_refuses || 0;
    $("security-limited").textContent = data.securite.limites || 0;
    $("security-body").textContent = data.securite.corps_refuses || 0;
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
