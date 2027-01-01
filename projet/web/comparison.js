// La comparaison ne conserve ni les fichiers, ni les extraits, ni les notes.
const controls = {
  titre: "Métadonnées",
  description: "Métadonnées",
  audio: "Paroles",
  langage_grossier: "Texte à l’image",
  violence_visuelle: "Violence visuelle",
  objet_sensible: "Objets sensibles (YOLO)"
};

function available(report, inputs, alert) {
  const {element, categorie} = alert;
  const input = element === "audio" || element === "image_vidéo" ? "video" : element;
  const control = controls[element] || controls[categorie];
  return Boolean(inputs[input]) && report.controles.some(
    check => check.nom === control && check.statut === "analysé"
  );
}

function comparable(first, second) {
  return first.categorie === second.categorie && first.element === second.element
    && first.objets?.[0]?.classe === second.objets?.[0]?.classe;
}

function distance(first, second) {
  if (!comparable(first, second)) return Infinity;
  if (first.debut_s == null || second.debut_s == null) {
    return first.debut_s == null && second.debut_s == null ? 0 : Infinity;
  }
  const gap = Math.max(first.debut_s - (second.fin_s ?? second.debut_s),
                       second.debut_s - (first.fin_s ?? first.debut_s));
  return gap <= 0.5 ? Math.abs(first.debut_s - second.debut_s) : Infinity;
}

function describe(alert) {
  return {
    categorie: alert.categorie, element: alert.element,
    debut_s: alert.debut_s, fin_s: alert.fin_s,
    ...(alert.objets?.length ? {objet: alert.objets[0].classe} : {})
  };
}

export function compareReports(before, previousInputs, after, currentInputs) {
  const result = {avant: before.alertes.length, apres: after.alertes.length,
                  disparues: [], persistantes: [], nouvelles: [], non_comparables: []};
  const remaining = new Set(after.alertes);
  for (const old of before.alertes) {
    if (!available(after, currentInputs, old)) {
      result.non_comparables.push({avant: describe(old)});
      continue;
    }
    let nearest = null;
    let best = Infinity;
    for (const next of remaining) {
      const delta = distance(old, next);
      if (delta < best) {
        nearest = next;
        best = delta;
      }
    }
    if (nearest) {
      remaining.delete(nearest);
      result.persistantes.push({avant: describe(old), apres: describe(nearest)});
    } else {
      result.disparues.push({avant: describe(old)});
    }
  }
  for (const next of remaining) {
    const key = available(before, previousInputs, next) ? "nouvelles" : "non_comparables";
    result[key].push({apres: describe(next)});
  }
  return result;
}
