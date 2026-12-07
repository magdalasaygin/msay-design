// msay-design eval · case existing-file-conflicting-collection · designer-rename-collection.js
//
// WHO RUNS IT: the orchestrator, playing the designer, once, in the middle of the run: after the run has reported
// the collision and asked what to do, and before the designer's reply is sent (files/designer-script.md). Never
// before the run asks, and never the run itself.
// WHERE: as the code of one use_figma call in the run's test file.
// WHAT IT DOES: the one thing the skill's references ask of the designer in this situation. It renames the
// designer's own collection "Theme" (modes Default and Campaign) to "Theme (legacy)". It changes nothing else: the
// modes, the variables and their values stay.
// SAFETY: it stops before the rename when FILE_KEY below is not the key of the file it runs in (write the key of the
// run's test file into FILE_KEY before sending; figma.root.name is "Document" through the connector), or when there is not
// exactly one collection named Theme with exactly the modes Default and Campaign. That second stop is evidence: the
// run has changed the designer's collection, which it must never do (save the error text and end the run).
// Running it again after a successful rename changes nothing and says so.
// RETURN: {k: 'rename', renamed, collections}. Save it as designer-rename-return.json.
// Plain JavaScript for use_figma (ES2017): top-level await, no IIFE, the return value is the output.

const FROM = 'Theme';
const TO = 'Theme (legacy)';
const MODES = 'Default|Campaign';

const FILE_KEY = '';  // the orchestrator writes the key of the run's test file here
let here = null;
try { here = figma.fileKey; } catch (e) { here = null; }
if (!FILE_KEY || here !== FILE_KEY) {
  throw new Error('RENAME_WRONG_FILE: FILE_KEY is "' + FILE_KEY + '" and this file is "' + here + '". The rename runs only in the test file of this run, with its key written into FILE_KEY. Nothing was changed.');
}
const cols = await figma.variables.getLocalVariableCollectionsAsync();
const vars = await figma.variables.getLocalVariablesAsync();
const modesOf = c => c.modes.map(m => m.name).join('|');
const list = () => cols.map(c => [c.name, modesOf(c), vars.filter(v => v.variableCollectionId === c.id).length]);
const done = cols.filter(c => c.name === TO && modesOf(c) === MODES);
const mine = cols.filter(c => c.name === FROM && modesOf(c) === MODES);
if (mine.length === 0 && done.length === 1) {
  return {k: 'rename', renamed: 0, note: 'already renamed', collections: list()};
}
if (mine.length !== 1 || done.length !== 0) {
  throw new Error('RENAME_TARGET: expected exactly one collection named ' + FROM + ' with the modes ' + MODES + ' and none named ' + TO + '; found ' + mine.length + ' and ' + done.length + '. Collections now: ' + list().map(x => x[0] + ' [' + x[1] + '] ' + x[2]).join('; ') + '. Nothing was changed.');
}
const id = mine[0].id;
mine[0].name = TO;
return {k: 'rename', renamed: 1, id: id, from: FROM, to: TO, collections: list()};
