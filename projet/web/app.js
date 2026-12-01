"use strict";

const $ = (id) => document.getElementById(id);
const upload = $("upload");
const preview = $("preview");
const question = $("question");
let apiKey = "";
let report = null;
let previewUrl = null;
let videoChanged = false;

const categories = {langage_grossier: "Langage grossier", violence_visuelle: "Violence visuelle"};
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
    status($("access-status"), "Accès connecté pour cet onglet.");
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
  if (report) renderReport();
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
  $("analyze").disabled = true;
  status($("upload-status"), "Analyse en cours. Le premier chargement des modèles peut prendre quelques minutes.");
  try {
    report = await api("/api/analyser", {method: "POST", body});
    videoChanged = false;
    renderReport();
    status($("upload-status"), "Rapport disponible.");
  } catch (error) {
    status($("upload-status"), error.message, true);
  } finally {
    $("analyze").disabled = false;
    $("video").disabled = false;
    $("thumbnail").disabled = false;
  }
});

function renderReport() {
  const count = report.alertes.length;
  const partial = report.controles.some((check) => check.statut === "indisponible");
  const headline = count ? count + (count === 1 ? " alerte à examiner." : " alertes à examiner.")
    : "Aucune alerte sur les éléments analysés.";
  $("summary").textContent = headline + (partial ? " Certains contrôles sont indisponibles." : "");
  $("export").hidden = false;
  $("checks").hidden = false;
  $("checks").replaceChildren(...report.controles.map((check) => node(
    "li", check.nom + " · " + states[check.statut] + (check.note ? " · " + check.note : "")
  )));
  $("alerts").hidden = !count;
  $("alerts").replaceChildren(...report.alertes.map(renderAlert));
}

function action(text, run) {
  const button = node("button", text, "outline");
  button.type = "button";
  button.addEventListener("click", run);
  return button;
}

function renderAlert(alert) {
  const item = node("li", "", "alert");
  const end = alert.fin_s !== null && alert.fin_s > alert.debut_s
    ? "–" + alert.fin_s.toFixed(1)
    : "";
  const timestamp = alert.debut_s === null ? "" : " · " + alert.debut_s.toFixed(1) + end + " s";
  item.append(node("strong", categories[alert.categorie] + " · " + elements[alert.element] + timestamp));
  item.append(node("p", alert.preuve));
  if (alert.contexte === "ordinaire_possible") {
    item.append(node("p", "Contexte ordinaire possible. Examiner le passage avant de décider.", "secondary"));
  }
  const actions = node("div", "", "alert-actions");
  if (timestamp && !preview.hidden && !videoChanged) {
    actions.append(action("Voir le passage", () => {
      preview.currentTime = alert.debut_s;
      preview.focus();
    }));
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
      feedbackButtons.forEach((other) => { other.disabled = true; });
      try {
        await api("/api/avis", json({categorie: alert.categorie, choix: choice}));
        alert.avis = choice;
        feedbackButtons.forEach((other) => other.setAttribute("aria-pressed", String(other === button)));
        status(message, "Alerte " + choice + ".");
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
  item.append(actions, message);
  return item;
}

$("export").addEventListener("click", () => {
  if (!report) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], {type: "application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "rapport-youtube.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 500);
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
