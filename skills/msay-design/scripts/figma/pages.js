// msay-design · pages chunk: the house pages in order and the canvas colour on every one of them, the ---
// separators included (D1, assets/pages.json).
// P = page names in order ('---' is a separator); C = canvas as RRGGBBAA; K = chunk name; H = the hash of [P, C, K]
// as cw_figma.py wrote them (TRANSCRIPTION_MISMATCH stops a changed copy before any write).
// Idempotent: finds the house pages by exact name and the --- separators by position (Figma allows duplicate page
// names; of several --- between the same neighbours the one that already has the canvas is the house separator),
// creates only the missing pages, renames only the untouched default page of a new file ('Page 1', empty, alone), and
// never deletes, renames, moves or recolours the designer's own pages (SKILL.md ground rule 3): only the matched
// house pages get the canvas. An existing --- counts as a house separator only when the file already has a house
// page by name (a file this skill built, or a --- next to a house page); in a file with no house page every --- is
// the designer's, whatever its canvas, and the 16 house pages are created as one block at the start of the file.
// A separator is a page divider in Figma and an ordinary page to the Plugin API: it takes
// a background and keeps it (probed in Figma, DECISIONS deviation 45), so it is coloured and read back like the rest.
// 'dividers' counts the house separators that read the canvas when the chunk ends. No setCurrentPageAsync call.
const P = __P__;
const C = __C__;
const K = __K__;
const H = __H__;
//@include core.js
const got = b36(JSON.stringify([P, C, K]));
if (got !== H) throw new Error('TRANSCRIPTION_MISMATCH: the code sent differs from the chunk file cw_figma.py wrote (hash ' + got + ', file ' + H + '). Nothing was written. Read the chunk file again and send its full text unchanged.');
const out = {k: K, created: 0, renamed: 0, unchanged: 0, canvas: 0, dividers: 0, kept: 0, errors: []};
const err = m => { if (out.errors.length < 10) out.errors.push(String(m).slice(0, 200)); };
const root = figma.root;
const at = p => root.children.findIndex(q => q.id === p.id);
const rgb = {r: parseInt(C.slice(0, 2), 16) / 255, g: parseInt(C.slice(2, 4), 16) / 255, b: parseInt(C.slice(4, 6), 16) / 255};
const ok = p => { const b = p.backgrounds; return b.length === 1 && b[0].type === 'SOLID' && b[0].visible !== false && hex8({r: b[0].color.r, g: b[0].color.g, b: b[0].color.b, a: b[0].opacity === undefined ? 1 : b[0].opacity}) === C; };
const first = root.children;
let fresh = null;
if (first.length === 1 && /^Page \d+$/.test(first[0].name) && first[0].id === figma.currentPage.id && first[0].children.length === 0) {
  fresh = first[0];
  fresh.name = P[0];
  out.renamed++;
}
const live = root.children.slice();
const match = P.map(() => null);
const used = new Set();
P.forEach((n, i) => { if (n === '---') return; const p = live.find(q => q.name === n && !used.has(q.id)); if (p) { match[i] = p; used.add(p.id); } });
const anchored = match.some(p => p);
P.forEach((n, i) => {
  if (n !== '---') return;
  let lo = -1, hi = live.length;
  for (let j = i - 1; j >= 0; j--) if (match[j]) { lo = live.findIndex(q => q.id === match[j].id); break; }
  for (let j = i + 1; j < P.length; j++) if (match[j]) { hi = live.findIndex(q => q.id === match[j].id); break; }
  const c = live.filter((q, x) => x > lo && x < hi && q.name === '---' && !used.has(q.id));
  const p = anchored ? c.find(ok) || c[0] : undefined;
  if (p) { match[i] = p; used.add(p.id); }
});
match.forEach(p => { if (p && (!fresh || p.id !== fresh.id)) out.unchanged++; });
for (let i = 0; i < P.length; i++) {
  if (match[i]) continue;
  let prev = null;
  for (let j = i - 1; j >= 0; j--) if (match[j]) { prev = match[j]; break; }
  try {
    const p = figma.createPage();
    p.name = P[i];
    root.insertChild(prev ? at(prev) + 1 : 0, p);
    match[i] = p;
    out.created++;
  } catch (e) { err(P[i] + ': ' + String(e && e.message || e)); }
}
for (let i = 0; i < P.length; i++) {
  const p = match[i];
  if (!p) continue;
  try {
    if (!ok(p)) { p.backgrounds = [{type: 'SOLID', color: rgb, opacity: 1}]; out.canvas++; }
    if (!ok(p)) err(p.name + ': the canvas did not take (page ' + (at(p) + 1) + ')');
    else if (P[i] === '---') out.dividers++;
  } catch (e) { err(p.name + ': ' + String(e && e.message || e)); }
}
out.kept = root.children.length - match.filter(p => p).length;
return out;
