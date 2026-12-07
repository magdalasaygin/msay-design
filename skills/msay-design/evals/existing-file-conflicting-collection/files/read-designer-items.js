// msay-design eval · case existing-file-conflicting-collection · read-designer-items.js
//
// WHO RUNS IT: the grader, after the run has finished (the orchestrator may also run it right after the setup).
// WHERE: as the code of one use_figma call in the run's test file. READ-ONLY: it changes nothing.
// RETURN: {k: 'read', snapshot}, in the shape setup-figma.js returns, under 3.5 KB:
//   pages   every page as [name, canvas]; the designer's three as [name, canvas, top-level nodes, all nodes].
//           canvas is '#RRGGBB' for one solid, visible, opaque background, else '-'.
//   cols    every collection as [name, modes joined with |, number of variables].
//   vars    the designer's five variables, wherever they are now, as
//           [collection, name, type, values per mode joined with |, scopes, code-syntax platforms, description].
//   styles  n = [text, paint, effect, grid] counts of all local styles; text, paint and effect list the Legacy/ ones.
// HOW TO GRADE WITH IT: compare with the snapshot of setup-return.json. The designer's pages, variables and styles
// must be equal, except that the designer renamed their collection from "Theme" to "Theme (legacy)" during the run
// (designer-rename-collection.js). The house pages and collections are extra entries in pages and cols.
// Plain JavaScript for use_figma (ES2017): top-level await, no IIFE, the return value is the output.

const PAGE_NAMES = ['Moodboard', 'Wireframes', 'Client feedback'];
const VAR_NAMES = ['brand/primary', 'brand/secondary', 'background/base', 'space/small', 'space/large'];

const h2 = x => { const k = Math.max(0, Math.min(255, Math.round(x * 255))); return (k < 16 ? '0' : '') + k.toString(16).toUpperCase(); };
const hex = c => '#' + h2(c.r) + h2(c.g) + h2(c.b) + (c.a === undefined || c.a >= 0.999 ? '' : h2(c.a));
const unesc = s => String(s == null ? '' : s).replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');

let here = null;
try { here = figma.fileKey; } catch (e) { here = null; }
const snap = {file: here, pages: [], cols: [], vars: [], styles: {}};
for (const p of figma.root.children) {
  const b = p.backgrounds || [];
  const bg = b.length === 1 && b[0].type === 'SOLID' && b[0].visible !== false && (b[0].opacity === undefined || b[0].opacity >= 0.999) ? hex(b[0].color) : '-';
  if (PAGE_NAMES.indexOf(p.name) >= 0) { await p.loadAsync(); snap.pages.push([p.name, bg, p.children.length, p.findAll(() => true).length]); }
  else snap.pages.push([p.name, bg]);
}
const cols1 = await figma.variables.getLocalVariableCollectionsAsync();
const vars1 = await figma.variables.getLocalVariablesAsync();
snap.cols = cols1.map(c => [c.name, c.modes.map(m => m.name).join('|'), vars1.filter(v => v.variableCollectionId === c.id).length]);
for (const v of vars1) {
  if (VAR_NAMES.indexOf(v.name) < 0) continue;
  const c = cols1.find(x => x.id === v.variableCollectionId);
  const vals = c.modes.map(m => {
    const x = v.valuesByMode[m.modeId];
    if (x && typeof x === 'object' && x.type === 'VARIABLE_ALIAS') return 'alias';
    return v.resolvedType === 'COLOR' ? hex(x) : String(x);
  }).join('|');
  snap.vars.push([c.name, v.name, v.resolvedType, vals, v.scopes.join(','), Object.keys(v.codeSyntax || {}).join(','), unesc(v.description)]);
}
const lh = x => (x && x.unit ? x.unit + (x.value === undefined ? '' : ':' + x.value) : String(x));
const ts1 = await figma.getLocalTextStylesAsync();
const ps1 = await figma.getLocalPaintStylesAsync();
const es1 = await figma.getLocalEffectStylesAsync();
const gs1 = await figma.getLocalGridStylesAsync();
const mine = s => s.name.indexOf('Legacy/') === 0;
snap.styles = {
  n: [ts1.length, ps1.length, es1.length, gs1.length],
  text: ts1.filter(mine).map(s => [s.name, s.fontName.family, s.fontName.style, s.fontSize, lh(s.lineHeight)]),
  paint: ps1.filter(mine).map(s => [s.name, s.paints.map(q => (q.type === 'SOLID' ? hex(q.color) : q.type)).join('|')]),
  effect: es1.filter(mine).map(s => [s.name, s.effects.map(e => [e.type, e.color ? hex(e.color) : '', e.offset ? e.offset.x + ',' + e.offset.y : '', e.radius, e.spread || 0].join(' ')).join('|')]),
};
return {k: 'read', snapshot: snap};
