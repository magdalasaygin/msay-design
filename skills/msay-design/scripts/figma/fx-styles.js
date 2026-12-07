// msay-design · effect and grid styles chunk (figma.md 1.8, 1.9; layout.md effects; D6). One chunk carries both
// kinds when they fit, so one copy of this code goes through the conversation instead of two.
// K = chunk key. D = [part, ...], part = {j: 'e' (effect) or 'g' (grid), after: the last style name of the previous
// part of that kind or null, s: rows}.
//   effect row = [name, description, [layer, ...]], layer = [type, visible 1|0, x, y, blur, spread, colour, bound colour
//     ref, blend mode]: Shadow/* styles whose colour is bound to a primitive (color/black-alpha/10, LESSON L12).
//   grid row = [name, description, [grid, ...]], grid = [pattern, visible 1|0, colour, alignment, gutterSize, count,
//     offset, sectionSize, bindings {field: 'R:name'} or 0]: Grid/Responsive, whose count, offset and gutter are bound
//     to grid/columns, grid/margin and grid/gutter. STRETCH leaves sectionSize out and CENTER leaves offset out
//     (typings). The grid colour cannot be bound (VariableBindableLayoutGridField has no colour): a raw value.
//   Colours are '#RRGGBB[AA]' or '~r,g,b,a'; refs are 'P:name' (P T R C as in vars.js).
// H = the hash of [K, D] as cw_figma.py wrote them (TRANSCRIPTION_MISMATCH stops a changed copy before any write).
// Pre-check (throws before any write): every bound variable exists, COLOR for effects and FLOAT for grids.
// Idempotent: finds each style by name, compares the canonical form (canon.js) and writes only what differs.
const K = __K__;
const D = __D__;
const H = __H__;
//@include core.js
//@include canon.js
const got = b36(JSON.stringify([K, D]));
if (got !== H) throw new Error('TRANSCRIPTION_MISMATCH: the code sent differs from the chunk file cw_figma.py wrote (hash ' + got + ', file ' + H + '). Nothing was written. Read the chunk file again and send its full text unchanged.');
const CN = {P: 'Primitives', T: 'Theme', R: 'Responsive', C: 'Component'};
let out = null;
const err = m => { if (out.errors.length < 10) out.errors.push(String(m).slice(0, 200)); else out.moreErrors = (out.moreErrors || 0) + 1; };
const full = x => { const i = x.indexOf(':'); return CN[x.slice(0, i)] + x.slice(i); };
const rgba = x => {
  if (x[0] === '#') { const p = i => parseInt(x.slice(i, i + 2), 16) / 255; return {r: p(1), g: p(3), b: p(5), a: x.length > 7 ? p(7) : 1}; }
  const q = x.slice(1).split(',').map(Number);
  return {r: q[0], g: q[1], b: q[2], a: q[3]};
};
const W = await CW();
const {byRef, refOf} = W;
const KIND = {
  e: {label: 'effect', type: 'COLOR', list: () => figma.getLocalEffectStylesAsync(), create: () => figma.createEffectStyle(), move: 'moveLocalEffectStyleAfter',
      refs: r => r[2].filter(l => l[7]).map(l => l[7]),
      want: r => r[2].map(l => {
        let e;
        if (l[0] === 'DROP_SHADOW' || l[0] === 'INNER_SHADOW') {
          e = {type: l[0], color: rgba(l[6]), offset: {x: l[2], y: l[3]}, radius: l[4], spread: l[5] || 0, visible: l[1] !== 0, blendMode: l[8] || 'NORMAL'};
          if (l[0] === 'DROP_SHADOW') e.showShadowBehindNode = false;
        } else e = {type: l[0], blurType: 'NORMAL', radius: l[4], visible: l[1] !== 0};
        // setBoundVariableForEffect returns a new effect (figma-use api-reference); the binding keeps the colour live.
        return l[7] ? figma.variables.setBoundVariableForEffect(e, 'color', byRef.get(full(l[7]))) : e;
      }),
      get: s => s.effects, set: (s, x) => { s.effects = x; }, canon: x => x.map(e => ceff1(e, refOf)).join(';')},
  g: {label: 'grid', type: 'FLOAT', list: () => figma.getLocalGridStylesAsync(), create: () => figma.createGridStyle(), move: 'moveLocalGridStyleAfter',
      refs: r => [].concat(...r[2].map(a => Object.keys(a[8] || {}).map(f => a[8][f]))),
      want: r => r[2].map(a => {
        let g;
        if (a[0] === 'GRID') g = {pattern: 'GRID', sectionSize: a[7], visible: a[1] !== 0};
        else {
          g = {pattern: a[0], alignment: a[3], gutterSize: a[4], count: a[5], visible: a[1] !== 0};
          if (a[3] !== 'CENTER') g.offset = a[6] || 0;
          if (a[3] !== 'STRETCH') g.sectionSize = a[7];
        }
        if (a[2]) g.color = rgba(a[2]);
        // setBoundVariableForLayoutGrid returns a new grid (figma-use api-reference).
        for (const f of Object.keys(a[8] || {})) g = figma.variables.setBoundVariableForLayoutGrid(g, f, byRef.get(full(a[8][f])));
        return g;
      }),
      get: s => s.layoutGrids, set: (s, x) => { s.layoutGrids = x; }, canon: x => x.map(g => cgrid1(g, refOf)).join(';')},
};
// ---- pre-check of every part (no writes yet) ----
const miss = [];
for (const P of D) for (const r of P.s) for (const ref of KIND[P.j].refs(r)) { const v = byRef.get(full(ref)); if (!v || v.resolvedType !== KIND[P.j].type) miss.push(full(ref)); }
if (miss.length) throw new Error('MISSING_VARIABLES: ' + [...new Set(miss)].slice(0, 8).join(', ') + '. Run the variable chunks first, in order. Nothing was written.');
const outs = [];
for (const P of D) {
  const kd = KIND[P.j];
  out = {k: K, kind: kd.label, created: 0, updated: 0, unchanged: 0, errors: []};
  const local = await kd.list();
  const byName = new Map();
  for (const s of local) if (!byName.has(s.name)) byName.set(s.name, s);
  const pre = local.length > 0;
  // Figma moves a style only inside its own folder (the name up to the last slash).
  const folderOf = n => { const i = String(n).lastIndexOf('/'); return i < 0 ? '' : String(n).slice(0, i); };
  const sameFolder = (a, b) => folderOf(a.name) === folderOf(b.name);
  let prev = P.after ? byName.get(P.after) || null : null;   // the last style of the previous part of this kind
  for (const r of P.s) {
    try {
      const want = kd.want(r);
      let s = byName.get(r[0]), isNew = false, ch = 0;
      if (!s) { s = kd.create(); s.name = r[0]; byName.set(r[0], s); isNew = true; }
      if (isNew || kd.canon(kd.get(s)) !== kd.canon(want)) { kd.set(s, want); ch++; }
      if (unesc(s.description) !== r[1]) { s.description = r[1]; ch++; }
      if (isNew) { out.created++; if (pre && prev && sameFolder(s, prev) && typeof figma[kd.move] === 'function') { try { figma[kd.move](s, prev); } catch (e) { /* the order in the panel is cosmetic */ } } }
      else if (ch) { out.updated++; out.u = (out.u || []); if (out.u.length < 12) out.u.push(r[0]); }
      else out.unchanged++;
      prev = s;
    } catch (e) { err(r[0] + ': ' + String(e && e.message || e)); }
  }
  out.total = (await kd.list()).length;
  outs.push(out);
}
if (outs.length === 1) return outs[0];
// Both kinds: the sums and every error at the top, the counts of each kind under parts.
const sum = f => outs.reduce((n, o) => n + (o[f] || 0), 0);
const all = {k: K, kind: outs.map(o => o.kind).join(', '), created: sum('created'), updated: sum('updated'), unchanged: sum('unchanged'), errors: [], total: sum('total')};
for (const o of outs) for (const e of o.errors) if (all.errors.length < 10) all.errors.push(o.kind + ': ' + e);
if (sum('moreErrors')) all.moreErrors = sum('moreErrors');
const u = [].concat(...outs.map(o => o.u || [])).slice(0, 12);
if (u.length) all.u = u;
all.parts = outs.map(o => ({kind: o.kind, created: o.created, updated: o.updated, unchanged: o.unchanged, total: o.total}));
return all;
