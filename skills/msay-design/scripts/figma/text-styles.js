// msay-design · text styles chunk (figma.md 1.7; type.md): Role/Size styles bound to the Responsive role tokens.
// D = {k: chunk, after: the last style name of the previous chunk or null, s: [[name, family, style, size, lineHeight, letterSpacing, case, bound, description, extra], ...]}
//   lineHeight: a number = PIXELS, 'AUTO', or [unit, value]; letterSpacing: a number = PERCENT, or [unit, value];
//   case: '' = ORIGINAL, 'U' = UPPER, else the TextCase name; bound: 0 = the house bindings derived from the name
//   (Responsive font-family/<role>, font-weight/<role>, font-size/<role>/<size>, line-height/<role>/<size>,
//   LESSON L11) or [fontFamily, fontWeight, fontSize, lineHeight] as 'R:name'; extra: {td, ps, pi, lt} only when
//   not NONE, 0, 0, NONE.
// H = the hash of [D] as cw_figma.py wrote it (TRANSCRIPTION_MISMATCH stops a changed copy before any write).
// Pre-checks (variables and fonts) run before any write and throw, so a failure leaves the file untouched.
// Idempotent: finds each style by name, writes only what differs, never deletes a style.
const D = __D__;
const H = __H__;
//@include core.js
const got = b36(JSON.stringify([D]));
if (got !== H) throw new Error('TRANSCRIPTION_MISMATCH: the code sent differs from the chunk file cw_figma.py wrote (hash ' + got + ', file ' + H + '). Nothing was written. Read the chunk file again and send its full text unchanged.');
const CN = {P: 'Primitives', T: 'Theme', R: 'Responsive', C: 'Component'};
const FIELDS = ['fontFamily', 'fontWeight', 'fontSize', 'lineHeight'];
const KIND = {fontFamily: 'STRING', fontWeight: 'FLOAT', fontSize: 'FLOAT', lineHeight: 'FLOAT'};
const out = {k: D.k, created: 0, updated: 0, unchanged: 0, errors: []};
const err = m => { if (out.errors.length < 10) out.errors.push(String(m).slice(0, 200)); else out.moreErrors = (out.moreErrors || 0) + 1; };
const full = x => { const i = x.indexOf(':'); return CN[x.slice(0, i)] + x.slice(i); };
const bref = r => {
  if (r[7]) return r[7].map(full);
  const p = r[0].toLowerCase().split('/');
  return ['Responsive:font-family/' + p[0], 'Responsive:font-weight/' + p[0], 'Responsive:font-size/' + p[0] + '/' + p[1], 'Responsive:line-height/' + p[0] + '/' + p[1]];
};
const W = await CW();
const {cs, byId, byRef} = W;
// ---- pre-check 1: the bound variables exist and have the right type ----
const missV = [];
for (const r of D.s) bref(r).forEach((x, i) => { const v = byRef.get(x); if (!v || v.resolvedType !== KIND[FIELDS[i]]) missV.push(x); });
if (missV.length) throw new Error('MISSING_VARIABLES: ' + [...new Set(missV)].slice(0, 8).join(', ') + '. Run the variable chunks first, in order. Nothing was written.');
// ---- pre-check 2: every font exists in Figma (never guess style names, figma-use rule 8) ----
const fl = await figma.listAvailableFontsAsync();
const key = f => f.family + '\u0000' + f.style;
const have = new Set(fl.map(f => key(f.fontName)));
const need = new Map();
for (const r of D.s) need.set(key({family: r[1], style: r[2]}), {family: r[1], style: r[2]});
const missF = [...need.values()].filter(f => !have.has(key(f)));
if (missF.length) throw new Error('MISSING_FONTS: ' + missF.map(f => { const av = fl.filter(x => x.fontName.family === f.family).map(x => x.fontName.style); return f.family + ' ' + f.style + ' (Figma has ' + (av.length ? av.slice(0, 10).join(', ') : 'no such family') + ')'; }).join('; ').slice(0, 1500) + '. Use a stand-in or another style, rebuild the model and the chunks, then run this chunk again. Nothing was written.');
// Load the style fonts, the current fonts of the styles about to change, and the same style in every family a bound
// font-family variable resolves to in any mode (figma-use rule 8).
const local = await figma.getLocalTextStylesAsync();
const byName = new Map();
for (const s of local) if (!byName.has(s.name)) byName.set(s.name, s);
const cmode = new Map(cs.map(c => [c.id, c.modes.map(m => m.modeId)]));
const lits = (v, depth) => {
  const r = [];
  if (!v || depth > 8) return r;
  for (const m of cmode.get(v.variableCollectionId) || []) {
    const x = v.valuesByMode[m];
    if (x && typeof x === 'object' && x.type === 'VARIABLE_ALIAS') r.push(...lits(byId.get(x.id), depth + 1)); else if (typeof x === 'string') r.push(x);
  }
  return r;
};
const load = new Map(need);
for (const r of D.s) {
  const s = byName.get(r[0]);
  if (s && have.has(key(s.fontName))) load.set(key(s.fontName), s.fontName);
  for (const f of lits(byRef.get(bref(r)[0]), 0)) if (have.has(key({family: f, style: r[2]}))) load.set(key({family: f, style: r[2]}), {family: f, style: r[2]});
}
await Promise.all([...load.values()].map(f => figma.loadFontAsync(f)));
// ---- create or update, in house order ----
const lhs = h => h.unit === 'AUTO' ? 'AUTO' : h.unit + ':' + n4(h.value);
const pre = local.length > 0;
// Figma moves a style only inside its own folder (the name up to the last slash).
const folderOf = n => { const i = String(n).lastIndexOf('/'); return i < 0 ? '' : String(n).slice(0, i); };
const sameFolder = (a, b) => folderOf(a.name) === folderOf(b.name);
let prev = D.after ? byName.get(D.after) || null : null;   // the last style of the previous chunk
for (const r of D.s) {
  try {
    let s = byName.get(r[0]), isNew = false, ch = 0;
    if (!s) { s = figma.createTextStyle(); s.name = r[0]; byName.set(r[0], s); isNew = true; }
    const lh = typeof r[4] === 'number' ? {unit: 'PIXELS', value: r[4]} : r[4] === 'AUTO' ? {unit: 'AUTO'} : {unit: r[4][0], value: r[4][1]};
    const ls = typeof r[5] === 'number' ? {unit: 'PERCENT', value: r[5]} : {unit: r[5][0], value: r[5][1]};
    const tc = r[6] === '' ? 'ORIGINAL' : r[6] === 'U' ? 'UPPER' : r[6];
    const x = r[9] || {};
    if (s.fontName.family !== r[1] || s.fontName.style !== r[2]) { s.fontName = {family: r[1], style: r[2]}; ch++; }
    if (n4(s.fontSize) !== n4(r[3])) { s.fontSize = r[3]; ch++; }
    if (lhs(s.lineHeight) !== lhs(lh)) { s.lineHeight = lh; ch++; }
    if (s.letterSpacing.unit !== ls.unit || n4(s.letterSpacing.value) !== n4(ls.value)) { s.letterSpacing = ls; ch++; }
    if ((s.textCase || 'ORIGINAL') !== tc) { s.textCase = tc; ch++; }
    if ((s.textDecoration || 'NONE') !== (x.td || 'NONE')) { s.textDecoration = x.td || 'NONE'; ch++; }
    if (n4(s.paragraphSpacing || 0) !== n4(x.ps || 0)) { s.paragraphSpacing = x.ps || 0; ch++; }
    if (n4(s.paragraphIndent || 0) !== n4(x.pi || 0)) { s.paragraphIndent = x.pi || 0; ch++; }
    if ((s.leadingTrim || 'NONE') !== (x.lt || 'NONE')) { s.leadingTrim = x.lt || 'NONE'; ch++; }
    if (unesc(s.description) !== r[8]) { s.description = r[8]; ch++; }
    const refs = bref(r);
    FIELDS.forEach((f, i) => { const b = (s.boundVariables || {})[f]; const t = byRef.get(refs[i]); if (!b || b.id !== t.id) { s.setBoundVariable(f, t); ch++; } });
    if (isNew) { out.created++; if (pre && prev && sameFolder(s, prev) && typeof figma.moveLocalTextStyleAfter === 'function') { try { figma.moveLocalTextStyleAfter(s, prev); } catch (e) { /* the order in the panel is cosmetic; styles are created in house order */ } } }
    else if (ch) { out.updated++; out.u = (out.u || []); if (out.u.length < 12) out.u.push(r[0]); }
    else out.unchanged++;
    prev = s;
  } catch (e) { err(r[0] + ': ' + String(e && e.message || e)); }
}
out.total = (await figma.getLocalTextStylesAsync()).length;
return out;
