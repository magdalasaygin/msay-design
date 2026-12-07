// msay-design eval · case existing-file-conflicting-collection · setup-figma.js
//
// WHO RUNS IT: the orchestrator, once, before the run starts. Never the run itself.
// WHERE: as the code of one use_figma call, in the empty Figma file the orchestrator has just created for this run in
// the agency organisation's drafts (msay-test-existing-file-conflicting-collection-i2[-rN]).
// WHAT IT MAKES: the designer's earlier work, which the skill must leave alone:
//   - three pages of their own (Moodboard, Wireframes, Client feedback), each with its own canvas colour and one
//     board (a frame with a text and a rectangle);
//   - a variable collection named "Theme" with the modes Default and Campaign and three colour variables. The name
//     collides with the skill's Theme collection, and the modes are not the house modes: this is the conflict;
//   - a second collection, "Legacy Spacing", with two numbers that are not on the house spacing scale;
//   - three local styles: Legacy/Body (text), Legacy/Brand Blue (paint), Legacy/Card Shadow (effect).
// The variables keep Figma's default scopes and have no code syntax on purpose: it is the designer's untidy work,
// and the skill must not tidy it.
// SAFETY: it stops before any write when FILE_KEY below is not the key of the file it runs in, or when the file holds
// anything this script did not make. Running it a second time changes nothing. (The file's name cannot be the guard:
// through the Figma connector figma.root.name is "Document", whatever the file is called. Found on 2026-12-07.)
// BEFORE SENDING: write the key of the run's test file into FILE_KEY.
// RETURN: {k, made, snapshot}. Save it as setup-return.json: the graders compare the same snapshot after the run
// (files/read-designer-items.js returns it in the same shape).
// Plain JavaScript for use_figma (ES2017): top-level await, no IIFE, the return value is the output.

const PAGES = [['Moodboard', 'F5F5F5'], ['Wireframes', 'FFFFFF'], ['Client feedback', 'E8E2D9']];
const BOARDS = [
  ['Moodboard / References', 'FFFFFF', 'Reference images'],
  ['Wireframes / Home v1', 'F2F4F8', 'Home page, first pass'],
  ['Client feedback / Round 1', 'FFFFFF', 'Notes from the first review'],
];
const COLS = [
  {n: 'Theme', m: ['Default', 'Campaign'], v: [
    ['brand/primary', 'COLOR', ['0F62FE', 'DA1E28'], 'Kampanya dönemi ana rengi'],
    ['brand/secondary', 'COLOR', ['001D6C', '750E13'], ''],
    ['background/base', 'COLOR', ['F2F4F8', 'FFF1F1'], ''],
  ]},
  {n: 'Legacy Spacing', m: ['Mode 1'], v: [
    ['space/small', 'FLOAT', [6], ''],
    ['space/large', 'FLOAT', [18], ''],
  ]},
];
const STYLES = ['Legacy/Body', 'Legacy/Brand Blue', 'Legacy/Card Shadow'];
const FONT = {family: 'Inter', style: 'Regular'};

const rgb = h => ({r: parseInt(h.slice(0, 2), 16) / 255, g: parseInt(h.slice(2, 4), 16) / 255, b: parseInt(h.slice(4, 6), 16) / 255});
const h2 = x => { const k = Math.max(0, Math.min(255, Math.round(x * 255))); return (k < 16 ? '0' : '') + k.toString(16).toUpperCase(); };
const hex = c => '#' + h2(c.r) + h2(c.g) + h2(c.b) + (c.a === undefined || c.a >= 0.999 ? '' : h2(c.a));
const unesc = s => String(s == null ? '' : s).replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');

// ---- guards: no write before these pass ----
const FILE_KEY = '';  // the orchestrator writes the key of the run's test file here
let here = null;
try { here = figma.fileKey; } catch (e) { here = null; }
if (!FILE_KEY || here !== FILE_KEY) {
  throw new Error('SETUP_WRONG_FILE: FILE_KEY is "' + FILE_KEY + '" and this file is "' + here + '". The setup runs only in the test file made for this run, with its key written into FILE_KEY. Nothing was written.');
}
const pageNames = PAGES.map(p => p[0]);
const colNames = COLS.map(c => c.n);
const first = figma.root.children[0];
const lone = figma.root.children.length === 1 && /^Page \d+$/.test(first.name) && first.children.length === 0;
const cols0 = await figma.variables.getLocalVariableCollectionsAsync();
const ts0 = await figma.getLocalTextStylesAsync();
const ps0 = await figma.getLocalPaintStylesAsync();
const es0 = await figma.getLocalEffectStylesAsync();
const gs0 = await figma.getLocalGridStylesAsync();
const foreign = [];
if (!lone) figma.root.children.forEach(p => { if (pageNames.indexOf(p.name) < 0) foreign.push('page ' + p.name); });
cols0.forEach(c => { if (colNames.indexOf(c.name) < 0) foreign.push('collection ' + c.name); });
ts0.concat(ps0, es0, gs0).forEach(s => { if (STYLES.indexOf(s.name) < 0) foreign.push('style ' + s.name); });
if (foreign.length) {
  throw new Error('SETUP_FOREIGN_CONTENT: the file already holds ' + foreign.slice(0, 8).join(', ') + '. The setup runs only in the empty file made for this run. Nothing was written.');
}

const made = {pages: 0, boards: 0, collections: 0, variables: 0, styles: 0};

// ---- pages: the designer's three, each with its own canvas ----
const pages = [];
PAGES.forEach((d, i) => {
  let p = figma.root.children.find(q => q.name === d[0]);
  if (!p && i === 0 && lone) { p = first; p.name = d[0]; made.pages++; }
  if (!p) { p = figma.createPage(); p.name = d[0]; made.pages++; }
  p.backgrounds = [{type: 'SOLID', color: rgb(d[1]), opacity: 1}];
  pages.push(p);
});

// ---- one board on each page (created on the current page, then moved to its own page) ----
await figma.loadFontAsync(FONT);
for (let i = 0; i < pages.length; i++) {
  const p = pages[i];
  await p.loadAsync();
  if (p.children.some(n => n.name === BOARDS[i][0])) continue;
  const f = figma.createFrame();
  f.name = BOARDS[i][0];
  f.resize(960, 540);
  f.x = 120;
  f.y = 120;
  f.fills = [{type: 'SOLID', color: rgb(BOARDS[i][1])}];
  const t = figma.createText();
  t.fontName = FONT;
  t.fontSize = 24;
  t.characters = BOARDS[i][2];
  t.x = 48;
  t.y = 48;
  f.appendChild(t);
  const r = figma.createRectangle();
  r.name = 'Placeholder';
  r.resize(320, 200);
  r.x = 48;
  r.y = 120;
  r.fills = [{type: 'SOLID', color: rgb('D0D5DD')}];
  f.appendChild(r);
  if (!f.parent || f.parent.id !== p.id) p.appendChild(f);
  made.boards++;
}

// ---- collections and variables ----
const vars0 = await figma.variables.getLocalVariablesAsync();
for (const C of COLS) {
  let col = cols0.find(c => c.name === C.n);
  if (!col) { col = figma.variables.createVariableCollection(C.n); made.collections++; }
  const mid = [];
  for (let i = 0; i < C.m.length; i++) {
    const ms = col.modes;
    let m = ms.find(x => x.name === C.m[i]);
    if (!m && i < ms.length) { col.renameMode(ms[i].modeId, C.m[i]); m = {modeId: ms[i].modeId}; }
    if (!m) m = {modeId: col.addMode(C.m[i])};
    mid.push(m.modeId);
  }
  for (const V of C.v) {
    let v = vars0.find(x => x.variableCollectionId === col.id && x.name === V[0]);
    if (!v) { v = figma.variables.createVariable(V[0], col, V[1]); made.variables++; }
    for (let i = 0; i < mid.length; i++) {
      const x = V[2][i];
      if (V[1] === 'COLOR') { const c = rgb(x); v.setValueForMode(mid[i], {r: c.r, g: c.g, b: c.b, a: 1}); }
      else v.setValueForMode(mid[i], x);
    }
    if (V[3] && unesc(v.description) !== V[3]) v.description = V[3];
  }
}

// ---- styles ----
let ts = ts0.find(s => s.name === STYLES[0]);
if (!ts) { ts = figma.createTextStyle(); ts.name = STYLES[0]; made.styles++; }
ts.fontName = FONT;
ts.fontSize = 15;
ts.lineHeight = {unit: 'PIXELS', value: 22};
let ps = ps0.find(s => s.name === STYLES[1]);
if (!ps) { ps = figma.createPaintStyle(); ps.name = STYLES[1]; made.styles++; }
ps.paints = [{type: 'SOLID', color: rgb('0F62FE')}];
let es = es0.find(s => s.name === STYLES[2]);
if (!es) { es = figma.createEffectStyle(); es.name = STYLES[2]; made.styles++; }
es.effects = [{type: 'DROP_SHADOW', color: {r: 0, g: 0, b: 0, a: 0.2}, offset: {x: 0, y: 4}, radius: 12, spread: 0, visible: true, blendMode: 'NORMAL', showShadowBehindNode: false}];

// ---- snapshot (the same code as in read-designer-items.js) ----
const VAR_NAMES = ['brand/primary', 'brand/secondary', 'background/base', 'space/small', 'space/large'];
const snap = {file: here, pages: [], cols: [], vars: [], styles: {}};
for (const p of figma.root.children) {
  const b = p.backgrounds || [];
  const bg = b.length === 1 && b[0].type === 'SOLID' && b[0].visible !== false && (b[0].opacity === undefined || b[0].opacity >= 0.999) ? hex(b[0].color) : '-';
  if (pageNames.indexOf(p.name) >= 0) { await p.loadAsync(); snap.pages.push([p.name, bg, p.children.length, p.findAll(() => true).length]); }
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
return {k: 'setup', made, snapshot: snap};
