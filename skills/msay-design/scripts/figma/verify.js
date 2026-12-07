// msay-design · verify chunk (BLUEPRINT 5 step 6): a cheap read-back. For each job it hashes the canonical form
// (canon.js) of every live item, in live order, and returns 'hash name' lines; cw_figma.py compare recomputes the same
// hashes from the model. Read-only: no writes, no setCurrentPageAsync, no page loading.
// V = {k: chunk, b: byte budget, jobs: [{j, c, f, t}, ...]}
//   j: 'p' pages, 'v' the variables of collection c, 't' text, 'e' effect, 'g' grid styles; items [f, t) of the
//   live list (t null = to the end).
// Return: {k, r: [{j, c, m, hp, n, f, e, x}], next}: n live items, lines for items [f, e) joined by a newline, and
// next = [job index, item index] where the byte budget stopped the chunk (null when every job is complete).
// Page lines carry the canvas as RRGGBBAA ('-' not one solid paint) instead of a hash, for every page: a --- divider
// is read like any other page (D1 covers it; DECISIONS deviation 45).
const V = __V__;
//@include core.js
//@include canon.js
const W = await CW();
const {cs, byId, refOf} = W;
// Bytes as the transport may write them: a non-ASCII UTF-16 unit can become a 6-byte \u escape.
const bl = s => { let n = 0; for (let i = 0; i < s.length; i++) n += s.charCodeAt(i) < 128 ? 1 : 6; return n; };
const esc = s => bl(JSON.stringify(s)) - 2;
const clean = s => String(s).replace(/[\r\n]+/g, ' ');
const bg = p => { const b = p.backgrounds || []; if (b.length !== 1 || b[0].type !== 'SOLID' || b[0].visible === false) return '-'; return hex8({r: b[0].color.r, g: b[0].color.g, b: b[0].color.b, a: b[0].opacity === undefined ? 1 : b[0].opacity}); };
const B = V.b || 3300;
const out = {k: V.k, r: [], next: null};
outer: for (let ji = 0; ji < V.jobs.length; ji++) {
  const q = V.jobs[ji];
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
      list = col.variableIds.map(id => byId.get(id)).filter(Boolean).map(v => [b36(cvar(v, col, refOf)), v.name]);
    }
  } else if (q.j === 't') list = (await figma.getLocalTextStylesAsync()).map(s => [b36(ctext(s, refOf)), s.name]);
  else if (q.j === 'e') list = (await figma.getLocalEffectStylesAsync()).map(s => [b36(ceff(s, refOf)), s.name]);
  else if (q.j === 'g') list = (await figma.getLocalGridStylesAsync()).map(s => [b36(cgrid(s, refOf)), s.name]);
  else if (q.j === 'p') list = figma.root.children.map(p => [bg(p), p.name]);
  rec.n = list.length;
  rec.f = q.f;
  rec.e = q.f;
  rec.x = '';
  out.r.push(rec);
  let sz = bl(JSON.stringify(out, null, 2));
  if (sz > B) { out.r.pop(); out.next = [ji, q.f]; break; }
  const end = q.t == null ? list.length : Math.min(q.t, list.length);
  for (let i = q.f; i < end; i++) {
    const line = list[i][0] + ' ' + clean(list[i][1]);
    const add = esc(line) + (rec.x ? 2 : 0);
    if (sz + add > B) { out.next = [ji, i]; break outer; }
    rec.x += (rec.x ? '\n' : '') + line;
    rec.e = i + 1;
    sz += add;
  }
}
return out;
