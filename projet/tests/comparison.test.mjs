import test from "node:test";
import assert from "node:assert/strict";
import {compareReports} from "../web/comparison.js";

const inputs = {titre: "Titre", description: "Description", miniature: true, video: true};
const report = (alertes, missing = "") => ({
  alertes,
  controles: ["Métadonnées", "Paroles", "Texte à l’image", "Violence visuelle", "Objets sensibles (YOLO)"]
    .map(nom => ({nom, statut: nom === missing ? "indisponible" : "analysé"}))
});
const alert = (element, debut_s = null, fin_s = null, categorie = "langage_grossier") =>
  ({element, categorie, debut_s, fin_s, preuve: "Donnée privée", note_relecture: "Note privée"});

test("Une correction de titre disparaît, la description persiste et une nouvelle alerte apparaît", () => {
  const before = report([alert("titre"), alert("description")]);
  const after = report([alert("description"), alert("audio", 2, 3)]);
  const result = compareReports(before, inputs, after, inputs);
  assert.equal(result.disparues[0].avant.element, "titre");
  assert.equal(result.persistantes[0].apres.element, "description");
  assert.equal(result.nouvelles[0].apres.element, "audio");
  assert.doesNotMatch(JSON.stringify(result), /privée/);
});

test("Un fichier retiré, un champ vidé ou un contrôle indisponible ne comptent pas comme corrections", () => {
  const before = report([alert("titre"), alert("audio", 1, 2), alert("miniature")]);
  const after = report([], "Paroles");
  const result = compareReports(before, inputs, after, {...inputs, titre: "", miniature: false});
  assert.equal(result.disparues.length, 0);
  assert.equal(result.non_comparables.length, 3);
  const added = compareReports(after, {...inputs, titre: "", miniature: false}, before, inputs);
  assert.equal(added.nouvelles.length, 0);
  assert.equal(added.non_comparables.length, 3);
});

test("Un intervalle ajusté est rapproché une seule fois et un passage éloigné reste distinct", () => {
  const before = report([alert("audio", 1, 2), alert("audio", 4, 5)]);
  const after = report([alert("audio", 2.5, 3), alert("audio", 9, 10)]);
  const result = compareReports(before, inputs, after, inputs);
  assert.equal(result.persistantes.length, 1);
  assert.equal(result.disparues[0].avant.debut_s, 4);
  assert.equal(result.nouvelles[0].apres.debut_s, 9);
});

test("Les classes YOLO sont comparées séparément", () => {
  const object = classe => ({...alert("miniature", null, null, "objet_sensible"), objets: [{classe}]});
  const result = compareReports(report([object("couteau")]), inputs, report([object("ciseaux")]), inputs);
  assert.equal(result.disparues[0].avant.objet, "couteau");
  assert.equal(result.nouvelles[0].apres.objet, "ciseaux");
});
