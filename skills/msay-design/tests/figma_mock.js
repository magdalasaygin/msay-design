#!/usr/bin/env node
// msay-design · a small in-memory stand-in for the Figma Plugin API, enough to run the cw_figma.py chunks
// offline (tests/test_figma.py). It copies the behaviour the chunks rely on:
//   - each call starts on the first page, with no fonts loaded;
//   - numbers and colour channels are stored as float32, as Figma stores them;
//   - descriptions read back HTML-escaped (the quirk in the project memory);
//   - a text property can only change while the style's font is loaded, and binding fontFamily needs the new
//     family loaded (figma-use rule 8); a new value for a variable a text style reads needs that style's font too;
//   - page backgrounds refuse a colour with 'a'; a page named only with dashes is a divider;
//   - addMode fails past the plan's mode limit (a Starter team allows 1, D29);
//   - setBoundVariableForEffect and setBoundVariableForLayoutGrid return new objects.
// The file state is kept as JSON between runs, so one test can build, change the file and verify.
//
// Usage:
//   node figma_mock.js run --state S.json [--fresh] [--fonts F.json] [--mode-limit N] [--out R.json] CHUNK.js...
// Prints, and writes to --out, [{file, ok, ret, error, bytes}] (bytes: pretty JSON, non-ASCII as \u escapes).
'use strict';
const fs = require('fs');
const path = require('path');

const f32 = x => (typeof x === 'number' ? Math.fround(x) : x);
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const clone = x => (x === undefined ? undefined : JSON.parse(JSON.stringify(x)));
const bl = s => { let n = 0; for (let i = 0; i < s.length; i++) n += s.charCodeAt(i) < 128 ? 1 : 6; return n; };
const col32 = c => ({r: f32(c.r), g: f32(c.g), b: f32(c.b), a: f32(c.a === undefined ? 1 : c.a)});

function makeFigma(state) {
  let seq = state.seq || 1;
  const nid = p => p + (seq++);
  const loaded = new Set();
  const fkey = f => f.family + '\u0000' + f.style;
  const available = new Set((state.fonts || []).map(fkey));
  const needFont = (f, where) => {
    if (!loaded.has(fkey(f))) throw new Error('in ' + where + ': Cannot use unloaded font "' + f.family + ' ' + f.style + '". Please call figma.loadFontAsync({ family: "' + f.family + '", style: "' + f.style + '" }) and await the returned promise first.');
  };

  // ---- variables ----
  const cols = [];
  const vars = [];
  const colById = id => cols.find(c => c.id === id);
  const varById = id => vars.find(v => v.id === id);
  const resolve = (v, depth) => {
    const c = colById(v.variableCollectionId);
    const x = v._values[c._modes[0].modeId];
    if (x && x.type === 'VARIABLE_ALIAS' && (depth || 0) < 10) return resolve(varById(x.id), (depth || 0) + 1);
    return x;
  };
  const reaches = (id, target, depth) => {
    if (id === target) return true;
    const v = varById(id);
    if (!v || depth > 10) return false;
    return Object.values(v._values).some(x => x && x.type === 'VARIABLE_ALIAS' && reaches(x.id, target, depth + 1));
  };
  const DEFAULT = {FLOAT: 0, STRING: '', BOOLEAN: false, COLOR: {r: 0, g: 0, b: 0, a: 1}};
  const norm = (val, type) => {
    if (val && typeof val === 'object' && val.type === 'VARIABLE_ALIAS') {
      const t = varById(val.id);
      if (!t) throw new Error('Alias target ' + val.id + ' does not exist');
      if (t.resolvedType !== type) throw new Error('Cannot alias a ' + t.resolvedType + ' variable from a ' + type + ' variable');
      return {type: 'VARIABLE_ALIAS', id: val.id};
    }
    if (type === 'FLOAT') { if (typeof val !== 'number' || !isFinite(val)) throw new Error('Expected a number, got ' + JSON.stringify(val)); return f32(val); }
    if (type === 'STRING') { if (typeof val !== 'string') throw new Error('Expected a string'); return val; }
    if (type === 'BOOLEAN') { if (typeof val !== 'boolean') throw new Error('Expected a boolean'); return val; }
    if (!val || typeof val.r !== 'number' || typeof val.g !== 'number' || typeof val.b !== 'number') throw new Error('Expected a colour');
    return col32(val);
  };
  class Collection {
    constructor(o) { Object.assign(this, {id: o.id, _name: o.name, _modes: o.modes, _varIds: o.varIds || [], _hp: !!o.hp}); }
    get name() { return this._name; }
    set name(v) { this._name = String(v); }
    get modes() { return clone(this._modes); }
    get defaultModeId() { return this._modes[0].modeId; }
    get variableIds() { return this._varIds.slice(); }
    get hiddenFromPublishing() { return this._hp; }
    set hiddenFromPublishing(v) { this._hp = !!v; }
    renameMode(id, name) { const m = this._modes.find(x => x.modeId === id); if (!m) throw new Error('No mode ' + id); m.name = String(name); }
    addMode(name) {
      if (this._modes.length >= (state.modeLimit || 40)) throw new Error('in addMode: Limited to ' + (state.modeLimit || 40) + ' modes only');
      const id = nid('m:');
      this._modes.push({modeId: id, name: String(name)});
      for (const vid of this._varIds) { const v = varById(vid); v._values[id] = clone(v._values[this._modes[0].modeId]); }
      return id;
    }
    remove() {
      for (const vid of this._varIds) { const i = vars.findIndex(v => v.id === vid); if (i >= 0) vars.splice(i, 1); }
      cols.splice(cols.indexOf(this), 1);
    }
  }
  class Variable {
    remove() {
      const c = cols.find(x => x.id === this.variableCollectionId);
      if (c) c._varIds = c._varIds.filter(id => id !== this.id);
      const i = vars.indexOf(this); if (i >= 0) vars.splice(i, 1);
    }
    constructor(o) { Object.assign(this, {id: o.id, _name: o.name, resolvedType: o.type, variableCollectionId: o.col, _values: o.values || {}, _scopes: o.scopes || ['ALL_SCOPES'], _code: o.code || {}, _desc: o.desc || '', _hp: !!o.hp}); }
    get name() { return this._name; }
    set name(v) { if (/[.{}]/.test(v)) throw new Error('Invalid variable name'); this._name = String(v); }
    get valuesByMode() { return clone(this._values); }
    get scopes() { return this._scopes.slice(); }
    set scopes(s) { if (!Array.isArray(s)) throw new Error('scopes must be an array'); this._scopes = s.slice(); }
    get codeSyntax() { return clone(this._code); }
    setVariableCodeSyntax(p, v) { if (!['WEB', 'ANDROID', 'iOS'].includes(p)) throw new Error('Bad platform'); this._code[p] = String(v); }
    get description() { return esc(this._desc); }
    set description(v) { this._desc = String(v); }
    get hiddenFromPublishing() { return this._hp; }
    set hiddenFromPublishing(v) { this._hp = !!v; }
    setValueForMode(modeId, val) {
      const c = colById(this.variableCollectionId);
      if (!c._modes.find(m => m.modeId === modeId)) throw new Error('Mode ' + modeId + ' is not in the collection');
      const nv = norm(val, this.resolvedType);
      // A changed value re-lays the text styles that read this variable (directly or through aliases), so their
      // fonts must be loaded (gotchas: setValueForMode on bound text needs its fonts; figma-use rule 8).
      if (JSON.stringify(nv) !== JSON.stringify(this._values[modeId])) {
        for (const s of texts) if (Object.values(s._bound || {}).some(b => b && reaches(b.id, this.id, 0))) needFont(s._font, 'setValueForMode');
      }
      this._values[modeId] = nv;
    }
  }
  // ---- styles ----
  const texts = [], effects = [], grids = [], paints = [];
  class TextStyle {
    remove() { const i = texts.indexOf(this); if (i >= 0) texts.splice(i, 1); }
    constructor(o) {
      Object.assign(this, {id: o.id, type: 'TEXT', _name: o.name, _font: o.font || {family: 'Inter', style: 'Regular'}, _size: o.size || 12, _lh: o.lh || {unit: 'AUTO'}, _ls: o.ls || {unit: 'PERCENT', value: 0}, _case: o.tc || 'ORIGINAL', _deco: o.td || 'NONE', _ps: o.ps || 0, _pi: o.pi || 0, _lt: o.lt || 'NONE', _desc: o.desc || '', _bound: o.bound || {}});
    }
    get name() { return this._name; }
    set name(v) { this._name = String(v); }
    get description() { return esc(this._desc); }
    set description(v) { this._desc = String(v); }
    get fontName() { return clone(this._font); }
    set fontName(f) { needFont(f, 'set_fontName'); this._font = {family: f.family, style: f.style}; }
    get fontSize() { return this._size; }
    set fontSize(v) { needFont(this._font, 'set_fontSize'); if (typeof v !== 'number' || v < 1) throw new Error('Bad fontSize'); this._size = f32(v); }
    get lineHeight() { return clone(this._lh); }
    set lineHeight(v) { needFont(this._font, 'set_lineHeight'); this._lh = v.unit === 'AUTO' ? {unit: 'AUTO'} : {unit: v.unit, value: f32(v.value)}; }
    get letterSpacing() { return clone(this._ls); }
    set letterSpacing(v) { needFont(this._font, 'set_letterSpacing'); this._ls = {unit: v.unit, value: f32(v.value)}; }
    get textCase() { return this._case; }
    set textCase(v) { needFont(this._font, 'set_textCase'); this._case = v; }
    get textDecoration() { return this._deco; }
    set textDecoration(v) { needFont(this._font, 'set_textDecoration'); this._deco = v; }
    get paragraphSpacing() { return this._ps; }
    set paragraphSpacing(v) { needFont(this._font, 'set_paragraphSpacing'); this._ps = f32(v); }
    get paragraphIndent() { return this._pi; }
    set paragraphIndent(v) { needFont(this._font, 'set_paragraphIndent'); this._pi = f32(v); }
    get leadingTrim() { return this._lt; }
    set leadingTrim(v) { needFont(this._font, 'set_leadingTrim'); this._lt = v; }
    get boundVariables() { return clone(this._bound); }
    setBoundVariable(field, v) {
      if (!['fontFamily', 'fontStyle', 'fontWeight', 'fontSize', 'lineHeight', 'letterSpacing', 'paragraphSpacing', 'paragraphIndent'].includes(field)) throw new Error('Bad field ' + field);
      const val = resolve(v);
      if (field === 'fontFamily') { const f = {family: val, style: this._font.style}; needFont(f, 'setBoundVariable'); this._font = f; }
      else needFont(this._font, 'setBoundVariable');
      if (field === 'fontSize') this._size = f32(val);
      if (field === 'lineHeight') this._lh = {unit: 'PIXELS', value: f32(val)};
      this._bound[field] = {type: 'VARIABLE_ALIAS', id: v.id};
    }
  }
  const effNorm = e => {
    if (e.type === 'DROP_SHADOW' || e.type === 'INNER_SHADOW') {
      if (!e.color || !e.offset || typeof e.radius !== 'number' || typeof e.visible !== 'boolean' || !e.blendMode) throw new Error('Invalid shadow effect');
      const o = {type: e.type, color: col32(e.color), offset: {x: f32(e.offset.x), y: f32(e.offset.y)}, radius: f32(e.radius), spread: f32(e.spread || 0), visible: e.visible, blendMode: e.blendMode};
      if (e.type === 'DROP_SHADOW') o.showShadowBehindNode = !!e.showShadowBehindNode;
      if (e.boundVariables) o.boundVariables = clone(e.boundVariables);
      return o;
    }
    if (typeof e.radius !== 'number' || typeof e.visible !== 'boolean') throw new Error('Invalid blur effect');
    return {type: e.type, blurType: 'NORMAL', radius: f32(e.radius), visible: e.visible};
  };
  class EffectStyle {
    remove() { const i = effects.indexOf(this); if (i >= 0) effects.splice(i, 1); }
    constructor(o) { Object.assign(this, {id: o.id, type: 'EFFECT', _name: o.name, _eff: o.effects || [], _desc: o.desc || ''}); }
    get name() { return this._name; }
    set name(v) { this._name = String(v); }
    get description() { return esc(this._desc); }
    set description(v) { this._desc = String(v); }
    get effects() { return clone(this._eff); }
    set effects(a) { this._eff = a.map(effNorm); }
  }
  const gridNorm = g => {
    const o = {pattern: g.pattern, visible: g.visible !== false, color: col32(g.color || {r: 1, g: 0, b: 0, a: 0.1})};
    if (g.pattern === 'GRID') { if (typeof g.sectionSize !== 'number') throw new Error('GRID needs sectionSize'); o.sectionSize = f32(g.sectionSize); }
    else {
      if (!['MIN', 'MAX', 'STRETCH', 'CENTER'].includes(g.alignment)) throw new Error('Bad alignment');
      o.alignment = g.alignment; o.gutterSize = f32(g.gutterSize); o.count = f32(g.count);
      if (g.alignment !== 'STRETCH') { if (typeof g.sectionSize !== 'number') throw new Error('sectionSize needed'); o.sectionSize = f32(g.sectionSize); }
      if (g.alignment !== 'CENTER') o.offset = f32(g.offset || 0);
    }
    if (g.boundVariables) o.boundVariables = clone(g.boundVariables);
    return o;
  };
  class GridStyle {
    remove() { const i = grids.indexOf(this); if (i >= 0) grids.splice(i, 1); }
    constructor(o) { Object.assign(this, {id: o.id, type: 'GRID', _name: o.name, _grids: o.grids || [], _desc: o.desc || ''}); }
    get name() { return this._name; }
    set name(v) { this._name = String(v); }
    get description() { return esc(this._desc); }
    set description(v) { this._desc = String(v); }
    get layoutGrids() { return clone(this._grids); }
    set layoutGrids(a) { this._grids = a.map(gridNorm); }
  }
  // ---- pages ----
  class Page {
    constructor(o) { Object.assign(this, {id: o.id, type: 'PAGE', _name: o.name, _bg: o.bg || [{type: 'SOLID', visible: true, opacity: 1, blendMode: 'NORMAL', color: col32({r: 0.9607843, g: 0.9607843, b: 0.9607843})}], children: new Array(o.kids || 0).fill(null).map((_, i) => ({id: 'n' + i}))}); }
    get name() { return this._name; }
    set name(v) { this._name = String(v); }
    get isPageDivider() { return /^[-–—]+$/.test(this._name.trim()); }
    get backgrounds() { return clone(this._bg); }
    set backgrounds(a) {
      this._bg = a.map(p => {
        if (p.type !== 'SOLID') throw new Error('Only SOLID page backgrounds in the mock');
        if ('a' in p.color) throw new Error('in set_backgrounds: Expected "color.a" to be undefined (use opacity)');
        return {type: 'SOLID', visible: p.visible !== false, opacity: f32(p.opacity === undefined ? 1 : p.opacity), blendMode: 'NORMAL', color: {r: f32(p.color.r), g: f32(p.color.g), b: f32(p.color.b)}};
      });
    }
  }
  const pages = [];
  const root = {
    type: 'DOCUMENT', name: state.name || 'Untitled',
    get children() { return pages.slice(); },
    insertChild(i, p) { const at = pages.indexOf(p); if (at >= 0) pages.splice(at, 1); pages.splice(Math.min(i, pages.length), 0, p); },
    appendChild(p) { this.insertChild(pages.length, p); },
  };
  // ---- load the state ----
  for (const p of state.pages || [{id: '0:0', name: 'Page 1'}]) pages.push(new Page(p));
  for (const c of state.collections || []) cols.push(new Collection(c));
  for (const v of state.variables || []) vars.push(new Variable(v));
  for (const s of state.textStyles || []) texts.push(new TextStyle(s));
  for (const s of state.effectStyles || []) effects.push(new EffectStyle(s));
  for (const s of state.gridStyles || []) grids.push(new GridStyle(s));
  // Figma keeps local styles in folders (the part of the name before the last slash) and refuses a move
  // across folders. Seen in a real file on 2026-12-07.
  const folderOf = n => { const i = String(n).lastIndexOf('/'); return i < 0 ? '' : String(n).slice(0, i); };
  const move = (list, s, ref) => {
    if (ref && folderOf(s.name) !== folderOf(ref.name)) throw new Error('Target and reference node must live in the same folder');
    const i = list.indexOf(s); list.splice(i, 1); list.splice(ref ? list.indexOf(ref) + 1 : 0, 0, s);
  };
  const figma = {
    editorType: 'figma', fileKey: state.fileKey || 'mockFileKey00000000000000', root,
    currentPage: pages[0],
    async setCurrentPageAsync(p) { this.currentPage = p; },
    createPage() { const p = new Page({id: nid('0:'), name: 'Page ' + (pages.length + 1)}); pages.push(p); return p; },
    async listAvailableFontsAsync() { return (state.fonts || []).map(f => ({fontName: {family: f.family, style: f.style}})); },
    async loadFontAsync(f) { if (!available.has(fkey(f))) throw new Error('The font "' + f.family + ' ' + f.style + '" could not be loaded'); loaded.add(fkey(f)); },
    async getLocalTextStylesAsync() { return texts.slice(); },
    async getLocalEffectStylesAsync() { return effects.slice(); },
    async getLocalGridStylesAsync() { return grids.slice(); },
    async getLocalPaintStylesAsync() { return paints.slice(); },
    createTextStyle() { const s = new TextStyle({id: 'S:' + nid('t'), name: 'Text style'}); texts.push(s); return s; },
    createEffectStyle() { const s = new EffectStyle({id: 'S:' + nid('e'), name: 'Effect style'}); effects.push(s); return s; },
    createGridStyle() { const s = new GridStyle({id: 'S:' + nid('g'), name: 'Grid style'}); grids.push(s); return s; },
    moveLocalTextStyleAfter(s, ref) { move(texts, s, ref); },
    moveLocalEffectStyleAfter(s, ref) { move(effects, s, ref); },
    moveLocalGridStyleAfter(s, ref) { move(grids, s, ref); },
    loadAllPagesAsync() { throw new Error('loadAllPagesAsync is not supported (use_figma)'); },
    variables: {
      async getLocalVariableCollectionsAsync() { return cols.slice(); },
      async getLocalVariablesAsync() { return vars.slice(); },
      createVariableCollection(name) { const c = new Collection({id: 'VariableCollectionId:' + nid(''), name: String(name), modes: [{modeId: nid('m:'), name: 'Mode 1'}]}); cols.push(c); return c; },
      createVariable(name, col, type) {
        const c = typeof col === 'string' ? colById(col) : col;
        if (!c || !colById(c.id)) throw new Error('createVariable needs a collection');
        if (!DEFAULT.hasOwnProperty(type)) throw new Error('Bad type ' + type);
        if (/[.{}]/.test(name)) throw new Error('in createVariable: Invalid variable name');
        if (vars.some(v => v.variableCollectionId === c.id && v.name === name)) throw new Error('in createVariable: A variable named ' + name + ' already exists in this collection');
        const v = new Variable({id: 'VariableID:' + nid(''), name, type, col: c.id});
        for (const m of c._modes) v._values[m.modeId] = clone(DEFAULT[type]);
        vars.push(v); c._varIds.push(v.id);
        return v;
      },
      createVariableAlias(v) { return {type: 'VARIABLE_ALIAS', id: v.id}; },
      setBoundVariableForEffect(e, field, v) {
        if (field !== 'color' || v.resolvedType !== 'COLOR') throw new Error('Bad effect binding');
        const o = clone(e); o.color = col32(resolve(v)); o.boundVariables = Object.assign({}, o.boundVariables, {color: {type: 'VARIABLE_ALIAS', id: v.id}}); return o;
      },
      setBoundVariableForLayoutGrid(g, field, v) {
        if (!['sectionSize', 'count', 'offset', 'gutterSize'].includes(field) || v.resolvedType !== 'FLOAT') throw new Error('Bad grid binding');
        const o = clone(g); o[field] = resolve(v); o.boundVariables = Object.assign({}, o.boundVariables, {[field]: {type: 'VARIABLE_ALIAS', id: v.id}}); return o;
      },
    },
  };
  const save = () => ({
    name: state.name, fileKey: state.fileKey, fonts: state.fonts, modeLimit: state.modeLimit, seq,
    pages: pages.map(p => ({id: p.id, name: p._name, bg: p._bg, kids: p.children.length})),
    collections: cols.map(c => ({id: c.id, name: c._name, modes: c._modes, varIds: c._varIds, hp: c._hp})),
    variables: vars.map(v => ({id: v.id, name: v._name, type: v.resolvedType, col: v.variableCollectionId, values: v._values, scopes: v._scopes, code: v._code, desc: v._desc, hp: v._hp})),
    textStyles: texts.map(s => ({id: s.id, name: s._name, font: s._font, size: s._size, lh: s._lh, ls: s._ls, tc: s._case, td: s._deco, ps: s._ps, pi: s._pi, lt: s._lt, desc: s._desc, bound: s._bound})),
    effectStyles: effects.map(s => ({id: s.id, name: s._name, effects: s._eff, desc: s._desc})),
    gridStyles: grids.map(s => ({id: s.id, name: s._name, grids: s._grids, desc: s._desc})),
  });
  return {figma, save};
}

async function runChunk(state, code) {
  const {figma, save} = makeFigma(state);
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  let ret, error = null;
  try { ret = await new AsyncFunction('figma', code)(figma); } catch (e) { error = String(e && e.message || e); }
  return {state: save(), ret, error};
}

async function main() {
  const argv = process.argv.slice(2);
  if (argv[0] !== 'run' || argv.includes('--help')) {
    process.stdout.write('usage: node figma_mock.js run --state S.json [--fresh] [--fonts F.json] [--mode-limit N] [--name NAME] [--out R.json] CHUNK.js...\n');
    process.exit(argv.includes('--help') ? 0 : 2);
  }
  const opt = {files: []};
  for (let i = 1; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--fresh') opt.fresh = true;
    else if (['--state', '--fonts', '--mode-limit', '--out', '--name'].includes(a)) opt[a.slice(2)] = argv[++i];
    else opt.files.push(a);
  }
  let state = {};
  if (opt.state && fs.existsSync(opt.state) && !opt.fresh) state = JSON.parse(fs.readFileSync(opt.state, 'utf8'));
  if (opt.fonts) state.fonts = JSON.parse(fs.readFileSync(opt.fonts, 'utf8'));
  if (opt['mode-limit']) state.modeLimit = Number(opt['mode-limit']);
  if (opt.name) state.name = opt.name;
  const results = [];
  for (const f of opt.files) {
    const r = await runChunk(state, fs.readFileSync(f, 'utf8'));
    state = r.state;
    const text = r.ret === undefined ? '' : JSON.stringify(r.ret, null, 2);
    results.push({file: path.basename(f), ok: !r.error, ret: r.ret === undefined ? null : r.ret, error: r.error, bytes: bl(text)});
  }
  if (opt.state) fs.writeFileSync(opt.state, JSON.stringify(state));
  const out = JSON.stringify(results);
  if (opt.out) fs.writeFileSync(opt.out, out);
  else process.stdout.write(out + '\n');
}

main().catch(e => { process.stderr.write(String(e && e.stack || e) + '\n'); process.exit(1); });
