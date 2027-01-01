import test from "node:test";
import assert from "node:assert/strict";
import {rangeFor, validatePassage, editList, exportCsv} from "../web/passages.js";

test("Un passage OCR sans fin est limité à la durée de la vidéo", () => {
  assert.deepEqual(rangeFor({debut_s: 9.6, fin_s: null}, 10), {debut_s: 9.6, fin_s: 10});
});

test("Valider les deux bornes et les actions autorisées", () => {
  for (const [start, end] of [["", 1], [-1, 1], [3, 3], [3, 2], [3, 10.01], [0, Infinity]]) {
    assert.equal(validatePassage(start, end, 10, "muet"), null);
  }
  assert.equal(validatePassage(0, 10, 10, "autre"), null);
  assert.deepEqual(validatePassage("0", "10", 10, "muet"), {debut_s: 0, fin_s: 10, action: "muet"});
});

test("Le plan conserve uniquement les intervalles validés et les trie", () => {
  const alert = {categorie: "langage_grossier", element: "audio", preuve: "Extrait privé"};
  const edits = editList([
    {...alert, montage: validatePassage(5, 6, 10, "couper")}, alert,
    {...alert, montage: validatePassage(1, 2, 10, "muet")}
  ]);
  assert.deepEqual(edits.map(item => item.debut_s), [1, 5]);
  const csv = exportCsv(edits);
  assert.match(csv, /1\.00;2\.00;muet;audio;langage_grossier/);
  assert.doesNotMatch(csv, /privé/);
});
