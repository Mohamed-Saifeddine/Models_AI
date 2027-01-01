export const actions = {couper: "Couper", muet: "Couper le son", flouter: "Flouter", revoir: "Revoir"};

export function rangeFor(alert, duration) {
  const start = Math.max(0, alert.debut_s);
  const end = alert.fin_s > start ? alert.fin_s : start + 1;
  return {debut_s: start, fin_s: Math.min(duration, end)};
}

export function validatePassage(start, end, duration, action) {
  if (start === "" || end === "" || !Number.isFinite(duration) || duration <= 0) return null;
  const debut_s = Number(start);
  const fin_s = Number(end);
  if (!Number.isFinite(debut_s) || !Number.isFinite(fin_s) || debut_s < 0
      || fin_s <= debut_s || fin_s > duration || !Object.hasOwn(actions, action)) return null;
  return {debut_s, fin_s, action};
}

export function editList(alerts) {
  return alerts.filter(alert => alert.montage)
    .map(alert => ({...alert.montage, element: alert.element, categorie: alert.categorie}))
    .sort((a, b) => a.debut_s - b.debut_s);
}

export function exportCsv(items) {
  const lines = ["debut_s;fin_s;action;element;categorie"];
  for (const item of items) {
    lines.push([item.debut_s.toFixed(2), item.fin_s.toFixed(2), item.action, item.element, item.categorie].join(";"));
  }
  return "\uFEFF" + lines.join("\r\n") + "\r\n";
}
