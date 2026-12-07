// msay-design · variables chunk: runs of variables in house order, one collection per part (figma.md 1.2-1.6).
// K = chunk key. D = [part, ...]: consecutive parts in run order. cw_figma.py packs parts of different collections
// into one chunk while it stays under 30,000 characters, so fewer copies of this code go through the conversation.
// part = {c: collection, m: modes in order, hp: collection hiddenFromPublishing, after: name that must already exist
//      (the last variable of the previous part of this collection) or null, s: scope sets,
//      v: [[name, type F|C|S|B, scope set index, WEB, description, value or one value per mode, 1 if hidden], ...]}
// WEB: '--x' means var(--x); '=text' is the literal text. Values: '@P:name' is an alias (P T R C = Primitives,
// Theme, Responsive, Component), '#RRGGBB[AA]' and '~r,g,b,a' are colours, '@@x' is the string '@x'.
// H = the hash of [K, D] as cw_figma.py wrote them: a chunk copied with a changed character stops before any write
// (TRANSCRIPTION_MISMATCH).
// Idempotent: finds each collection and every variable by name, writes only what differs, never deletes anything.
// The pre-checks of every part run before any write and throw, so a failed pre-check leaves the file untouched.
const K = __K__;
const D = __D__;
const H = __H__;
//@include core.js
const got = b36(JSON.stringify([K, D]));
if (got !== H) throw new Error('TRANSCRIPTION_MISMATCH: the code sent differs from the chunk file cw_figma.py wrote (hash ' + got + ', file ' + H + '). Nothing was written. Read the chunk file again and send its full text unchanged.');
const TY = {F: 'FLOAT', C: 'COLOR', S: 'STRING', B: 'BOOLEAN'};
const CN = {P: 'Primitives', T: 'Theme', R: 'Responsive', C: 'Component'};
let out = null;
const err = m => { if (out.errors.length < 10) out.errors.push(String(m).slice(0, 200)); else out.moreErrors = (out.moreErrors || 0) + 1; };
const msg = e => String(e && e.message || e);
const dv = (x, t) => {
  if (typeof x === 'string') {
    if (x[0] === '@' && x[1] !== '@') { const i = x.indexOf(':'); return {a: CN[x.slice(1, i)] + x.slice(i)}; }
    if (t === 'STRING') return {v: x[0] === '@' ? x.slice(1) : x};
    if (t === 'COLOR' && x[0] === '#') { const p = i => parseInt(x.slice(i, i + 2), 16) / 255; return {v: {r: p(1), g: p(3), b: p(5), a: x.length > 7 ? p(7) : 1}}; }
    if (t === 'COLOR' && x[0] === '~') { const q = x.slice(1).split(',').map(Number); return {v: {r: q[0], g: q[1], b: q[2], a: q[3]}}; }
  }
  return {v: x};
};
const per = (r, i) => Array.isArray(r[5]) ? r[5][i] : r[5];
const W = await CW();
const {cs, cn, byId, byRef, refOf} = W;
// ---- pre-checks of every part (no writes yet) ----
const own = new Set();
for (const P of D) for (const r of P.v) own.add(P.c + ':' + r[0]);
const cols = [];
for (const P of D) {
  const same = cs.filter(c => c.name === P.c);
  if (same.length > 1) throw new Error('DUPLICATE_COLLECTION: the file has ' + same.length + ' collections named ' + P.c + '. Nothing was written. Do not build over either: the designer renames or removes the one that is theirs, or names another file; then run this chunk again.');
  const col = same[0] || null;
  const lost = new Set();
  for (const r of P.v) for (let i = 0; i < P.m.length; i++) { const d = dv(per(r, i), TY[r[1]]); if (d.a && !own.has(d.a) && !byRef.has(d.a)) lost.add(d.a); }
  if (lost.size) throw new Error('MISSING_ALIAS_TARGETS: ' + [...lost].slice(0, 8).join(', ') + '. Run the earlier chunks first, in order.');
  if (P.after && !byRef.has(P.c + ':' + P.after) && !own.has(P.c + ':' + P.after)) throw new Error('ORDER: ' + P.c + ':' + P.after + ' does not exist yet. Run the earlier chunks of ' + P.c + ' first, in order.');
  const clash = P.v.filter(r => { const v = byRef.get(P.c + ':' + r[0]); return v && v.resolvedType !== TY[r[1]]; }).map(r => r[0]);
  if (clash.length) throw new Error('TYPE_CLASH: ' + clash.slice(0, 8).join(', ') + ' already exist in ' + P.c + ' with another type. Nothing was written. Do not change them: the designer renames or removes them (or that collection), or names another file; then run this chunk again.');
  if (col) {
    const bad = col.modes.filter((m, i) => i < P.m.length && m.name !== P.m[i] && !/^Mode \d+$/.test(m.name));
    if (bad.length) throw new Error('MODES: ' + P.c + ' has the modes ' + col.modes.map(m => m.name).join(', ') + '; the house needs ' + P.m.join(', ') + ', in this order. Nothing was written. Do not build over this collection: the designer renames or removes it (or gives the house modes back their names, if it is the house collection), or names another file; then run this chunk again.');
    // A collection an earlier build made holds house-named variables. One that has variables and none of the first house
    // names is the designer's own under a house name, often with Figma's default mode: it is never built over.
    if (!P.after && col.variableIds.length && !P.v.some(r => byRef.has(P.c + ':' + r[0]))) throw new Error('FOREIGN_COLLECTION: ' + P.c + ' already exists with ' + col.variableIds.length + ' variable(s) and none under a house name, so it is not from an earlier build. Nothing was written. Do not build over this collection: the designer renames or removes it, or names another file; then run this chunk again.');
  }
  cols.push(col);
}
// ---- writes, part by part ----
const TYPE_SCOPE = /^(FONT_|LINE_HEIGHT|LETTER_SPACING|PARAGRAPH_)/;
const sameSet = (a, b) => a.length === b.length && a.slice().sort().join() === b.slice().sort().join();
const outs = [];
let fontsLoaded = false;
for (let pi = 0; pi < D.length; pi++) {
  const P = D[pi];
  let col = cols[pi];
  out = {k: K, c: P.c, created: 0, updated: 0, unchanged: 0, errors: []};
  // ---- collection and modes ----
  if (!col) { col = figma.variables.createVariableCollection(P.c); cn.set(col.id, col.name); out.collection = 'created'; }
  if (col.hiddenFromPublishing !== P.hp) col.hiddenFromPublishing = P.hp;
  const mid = [];
  for (let i = 0; i < P.m.length; i++) {
    const ms = col.modes;
    let md = ms.find(m => m.name === P.m[i]);
    if (!md && i < ms.length) { col.renameMode(ms[i].modeId, P.m[i]); md = {modeId: ms[i].modeId}; out.modes = (out.modes || 0) + 1; }
    if (!md) {
      try { md = {modeId: col.addMode(P.m[i])}; out.modes = (out.modes || 0) + 1; }
      catch (e) {
        // D29: a Starter team allows one mode. Take back the collection this call created, so the file stays as it was.
        let undone = false;
        if (out.collection === 'created') { try { col.remove(); undone = true; } catch (x) { undone = false; } }
        const before = pi ? ' The earlier parts of this chunk (' + D.slice(0, pi).map(x => x.c).join(', ') + ') were written.' : '';
        throw new Error('MODE_LIMIT: ' + P.c + ' needs the modes ' + P.m.join(', ') + ', but Figma refused to add ' + P.m[i] + ' (' + msg(e) + '). The plan of this file limits the modes per collection: move the file to a paid team, such as the agency organisation, then run this chunk again.' + (undone && !pi ? ' Nothing was written.' : before));
      }
    }
    mid.push(md.modeId);
  }
  // ---- pass 1: create the missing variables in house order (the Plugin API cannot reorder them later, LESSON L1) ----
  const its = [];
  for (const r of P.v) {
    const ref = P.c + ':' + r[0];
    let v = byRef.get(ref), isNew = false;
    if (!v) { v = figma.variables.createVariable(r[0], col, TY[r[1]]); byRef.set(ref, v); byId.set(v.id, v); isNew = true; }
    its.push([r, v, isNew]);
  }
  // Font families about to change must be loaded first (figma-use rule 8: FONT_FAMILY variables and setValueForMode).
  const fams = new Set();
  for (const [r, v] of its) {
    if (TY[r[1]] !== 'STRING' || (r[0].indexOf('font-family') !== 0 && P.s[r[2]].indexOf('FONT_FAMILY') < 0)) continue;
    for (let i = 0; i < mid.length; i++) {
      const d = dv(per(r, i), 'STRING');
      const t = d.a ? byRef.get(d.a) : null;
      const f = d.a ? (t ? t.valuesByMode[Object.keys(t.valuesByMode)[0]] : null) : d.v;
      if (typeof f === 'string' && cval(v.valuesByMode[mid[i]], 'STRING', refOf) !== (d.a ? 'alias:' + d.a : f)) fams.add(f);
    }
  }
  if (fams.size) { const fl = await figma.listAvailableFontsAsync(); await Promise.all(fl.filter(f => fams.has(f.fontName.family)).map(f => figma.loadFontAsync(f.fontName).catch(() => null))); }
  // A type token about to change on an existing variable (font family, size, line height, weight, tracking, or a
  // size a text glyph binds) re-lays the text bound to it, which needs the current fonts loaded (figma-use rule 8;
  // gotchas: setValueForMode on bound text). Load the fonts of every local text style, each on its own so one
  // missing font cannot stop the others.
  const typeRow = r => (TY[r[1]] === 'FLOAT' || TY[r[1]] === 'STRING') && (/^(font-family|font-size|font-weight|line-height|letter-spacing)(\/|$)/.test(r[0]) || P.s[r[2]].some(x => TYPE_SCOPE.test(x)));
  const typeChange = its.some(([r, v, isNew]) => !isNew && typeRow(r) && mid.some((m, i) => {
    const d = dv(per(r, i), TY[r[1]]);
    return cval(v.valuesByMode[m], TY[r[1]], refOf) !== (d.a ? 'alias:' + d.a : cval(d.v, TY[r[1]], refOf));
  }));
  if (typeChange && !fontsLoaded) {
    const seen = new Map();
    for (const st of await figma.getLocalTextStylesAsync()) { const f = st.fontName; if (f && typeof f.family === 'string') seen.set(f.family + '\u0000' + f.style, f); }
    await Promise.all([...seen.values()].map(f => figma.loadFontAsync(f).catch(() => null)));
    out.fonts = seen.size;
    fontsLoaded = true;
  }
  // ---- pass 2: scopes, WEB code syntax, description, publishing flag and the value of every mode ----
  for (const [r, v, isNew] of its) {
    try {
      const t = TY[r[1]];
      let ch = 0;
      const sc = P.s[r[2]];
      if (!sameSet(v.scopes, sc)) { v.scopes = sc.slice(); ch++; }
      const web = r[3][0] === '=' ? r[3].slice(1) : r[3].slice(0, 2) === '--' ? 'var(' + r[3] + ')' : r[3];
      if (((v.codeSyntax || {}).WEB || '') !== web) { v.setVariableCodeSyntax('WEB', web); ch++; }
      if (unesc(v.description) !== r[4]) { v.description = r[4]; ch++; }
      const hid = r[6] === 1;
      if (v.hiddenFromPublishing !== hid) { v.hiddenFromPublishing = hid; ch++; }
      for (let i = 0; i < mid.length; i++) {
        const d = dv(per(r, i), t);
        const cur = cval(v.valuesByMode[mid[i]], t, refOf);
        if (d.a) { if (cur === 'alias:' + d.a) continue; v.setValueForMode(mid[i], figma.variables.createVariableAlias(byRef.get(d.a))); }
        else { if (cur === cval(d.v, t, refOf)) continue; v.setValueForMode(mid[i], d.v); }
        ch++;
      }
      if (isNew) out.created++;
      else if (ch) { out.updated++; out.u = (out.u || []); if (out.u.length < 12) out.u.push(r[0]); }
      else out.unchanged++;
    } catch (e) { err(r[0] + ': ' + msg(e)); }
  }
  out.total = col.variableIds.length;
  outs.push(out);
}
if (outs.length === 1) return outs[0];
// Several parts: the sums and every error at the top, the counts of each collection under parts.
const sum = f => outs.reduce((n, o) => n + (o[f] || 0), 0);
const all = {k: K, c: outs.map(o => o.c).join(', '), created: sum('created'), updated: sum('updated'), unchanged: sum('unchanged'), errors: [], total: sum('total')};
for (const o of outs) for (const e of o.errors) if (all.errors.length < 10) all.errors.push(o.c + ': ' + e);
if (sum('moreErrors')) all.moreErrors = sum('moreErrors');
const u = [].concat(...outs.map(o => (o.u || []).map(n => o.c + ':' + n))).slice(0, 12);
if (u.length) all.u = u;
if (sum('fonts')) all.fonts = sum('fonts');
all.parts = outs.map(o => { const p = {c: o.c, created: o.created, updated: o.updated, unchanged: o.unchanged, total: o.total}; if (o.collection) p.collection = o.collection; if (o.modes) p.modes = o.modes; return p; });
return all;
