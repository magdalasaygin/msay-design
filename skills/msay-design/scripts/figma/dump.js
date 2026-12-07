// msay-design · dump chunk (BLUEPRINT 5 step 6): full records of live variables and styles, paged under 3.5 KB,
// for a targeted look at mismatches (dump --names) or a full sync after the designer edited Figma (dump --all, then
// ingest). Read-only: no writes, no setCurrentPageAsync, no page loading.
// D = {k: chunk, b: byte budget, inv: 1 for the inventory, jobs: [{j, c, f, t, names}, ...]}
//   j: 'v' the variables of collection c, 'V' every collection (inventory), 't' text, 'e' effect, 'g' grid styles;
//   items [f, t) of the live list (t null = to the end), or only the listed names, in that order.
// Return: {k, cols, r: [{j, c, m, hp, n, f, e, r | z, miss}], next}. Each record is a JSON string (it survives
// pretty printing at a small cost); the inventory returns z instead: the size of every record in 16-byte units,
// two base-36 digits each, so cw_figma.py can plan pages that fit. next = [job index, item index] where the budget
// stopped the chunk, null when every job is complete. Aliases are '@Collection:name' (LESSON L10), a string value
// starting with '@' gets a second '@', colours are [r, g, b, a] at 4 decimals (dump_v4.js precision), other numbers
// keep 7 significant digits (float32).
const D = __D__;
//@include core.js
const W = await CW();
const {cs, byId, refOf} = W;
const bl = s => { let n = 0; for (let i = 0; i < s.length; i++) n += s.charCodeAt(i) < 128 ? 1 : 6; return n; };
const esc = s => bl(JSON.stringify(s)) - 2;
const p7 = x => typeof x === 'number' && isFinite(x) ? Number(x.toPrecision(7)) : x;
const r4 = x => Math.round(x * 10000) / 10000;
const col4 = c => [r4(c.r), r4(c.g), r4(c.b), r4(c.a === undefined ? 1 : c.a)];
const val = (x, t) => {
  if (x && typeof x === 'object' && x.type === 'VARIABLE_ALIAS') return '@' + refOf(x.id);
  if (t === 'COLOR') return col4(x);
  if (t === 'FLOAT') return p7(x);
  if (t === 'STRING') return String(x)[0] === '@' ? '@' + x : x;
  return x;
};
const bmap = bv => { const o = {}; for (const f of Object.keys(bv || {}).sort()) if (bv[f] && bv[f].id) o[f] = refOf(bv[f].id); return o; };
const und = x => x === undefined ? null : p7(x);
const recV = (v, col) => JSON.stringify(['v', v.name, v.resolvedType, (v.codeSyntax || {}).WEB || '', v.scopes.join(','), v.hiddenFromPublishing ? 1 : 0, unesc(v.description), col.modes.map(m => val(v.valuesByMode[m.modeId], v.resolvedType))]);
const recT = s => JSON.stringify(['t', s.name, s.fontName.family, s.fontName.style, p7(s.fontSize), s.lineHeight.unit === 'AUTO' ? 'AUTO' : [s.lineHeight.unit, p7(s.lineHeight.value)], [s.letterSpacing.unit, p7(s.letterSpacing.value)], s.textCase || 'ORIGINAL', s.textDecoration || 'NONE', p7(s.paragraphSpacing || 0), p7(s.paragraphIndent || 0), s.leadingTrim || 'NONE', bmap(s.boundVariables), unesc(s.description)]);
const recE = s => JSON.stringify(['e', s.name, unesc(s.description), s.effects.map(e => (e.type === 'DROP_SHADOW' || e.type === 'INNER_SHADOW') ? [e.type, e.visible === false ? 0 : 1, p7(e.offset.x), p7(e.offset.y), p7(e.radius), p7(e.spread || 0), col4(e.color), e.boundVariables && e.boundVariables.color ? refOf(e.boundVariables.color.id) : '', e.blendMode || 'NORMAL'] : [e.type, e.visible === false ? 0 : 1, p7(e.radius)])]);
const recG = s => JSON.stringify(['g', s.name, unesc(s.description), s.layoutGrids.map(g => [g.pattern, g.visible === false ? 0 : 1, g.color ? col4(g.color) : null, g.alignment || null, und(g.gutterSize), g.count === undefined ? null : isFinite(g.count) ? p7(g.count) : -1, und(g.offset), und(g.sectionSize), bmap(g.boundVariables)])]);
const B = D.b || 3300;
const out = {k: D.k, r: [], next: null};
const jobs = [];
for (const q of D.jobs) {
  if (q.j === 'V') { out.cols = cs.map(c => c.name); for (const c of cs) jobs.push({j: 'v', c: c.name, f: 0, t: null}); }
  else jobs.push(q);
}
outer: for (let ji = 0; ji < jobs.length; ji++) {
  const q = jobs[ji];
  const rec = {j: q.j};
  let list = [];
  if (q.j === 'v') {
    rec.c = q.c;
    const same = cs.filter(c => c.name === q.c);
    if (!same.length) rec.none = 1;
    else {
      const col = same[0];
      if (same.length > 1) rec.dup = same.length;
      rec.m = col.modes.map(m => m.name);
      rec.hp = col.hiddenFromPublishing ? 1 : 0;
      list = col.variableIds.map(id => byId.get(id)).filter(Boolean).map(v => [v.name, () => recV(v, col)]);
    }
  } else if (q.j === 't') list = (await figma.getLocalTextStylesAsync()).map(s => [s.name, () => recT(s)]);
  else if (q.j === 'e') list = (await figma.getLocalEffectStylesAsync()).map(s => [s.name, () => recE(s)]);
  else if (q.j === 'g') list = (await figma.getLocalGridStylesAsync()).map(s => [s.name, () => recG(s)]);
  if (q.names) {
    const by = new Map();
    for (const it of list) if (!by.has(it[0])) by.set(it[0], it);
    const miss = q.names.filter(n => !by.has(n));
    if (miss.length) rec.miss = miss;
    list = q.names.filter(n => by.has(n)).map(n => by.get(n));
  }
  rec.n = list.length;
  rec.f = q.f || 0;
  rec.e = rec.f;
  if (D.inv) rec.z = ''; else rec.r = [];
  out.r.push(rec);
  let sz = bl(JSON.stringify(out, null, 2));
  if (sz > B) { out.r.pop(); out.next = [ji, rec.f]; break; }
  const end = q.t == null ? list.length : Math.min(q.t, list.length);
  for (let i = rec.f; i < end; i++) {
    const s = list[i][1]();
    if (D.inv) {
      if (sz + 2 > B) { out.next = [ji, i]; break outer; }
      const c = Math.min(1295, Math.ceil((esc(s) + 10) / 16));
      rec.z += (c < 36 ? '0' : '') + c.toString(36);
      sz += 2;
    } else {
      rec.r.push(s);
      let nz = bl(JSON.stringify(out, null, 2));
      // A record that cannot fit even alone in a page is replaced by ['big', name, bytes], so paging never stalls.
      if (nz > B && out.r.length === 1 && rec.r.length === 1) { rec.r[0] = JSON.stringify(['big', list[i][0], esc(s)]); nz = bl(JSON.stringify(out, null, 2)); }
      if (nz > B) { rec.r.pop(); out.next = [ji, i]; break outer; }
      sz = nz;
    }
    rec.e = i + 1;
  }
}
return out;
