// msay-design · prune: removes named leftovers of an earlier build of this foundation (cw_figma.py prune).
// The list X comes from the extra items of the last compare (house-named items Figma has and the model lacks) and
// holds only the names the designer agreed to remove. The chunk never looks for anything else to remove.
// Order: the pre-check first (nothing that stays may use an item that goes), then the styles, then the variables.
// A layer on the canvas that used a removed style or variable keeps its look and loses the link.
//@include core.js
const X = __X__;
const H = __H__;
const got = b36(JSON.stringify([X]));
if (got !== H) throw new Error('TRANSCRIPTION_MISMATCH: the code sent differs from the chunk file cw_figma.py wrote (hash ' + got + ', file ' + H + '). Nothing was removed. Read the chunk file again and send its full text unchanged.');
const W = await CW();
const {vs, byRef, refOf} = W;
const out = {k: X.k, removed: 0, variables: 0, text: 0, effect: 0, grid: 0, gone: [], errors: []};
const err = m => { if (out.errors.length < 10) out.errors.push(String(m).slice(0, 200)); else out.moreErrors = (out.moreErrors || 0) + 1; };
const msg = e => String(e && e.message || e);
const live = {t: await figma.getLocalTextStylesAsync(), e: await figma.getLocalEffectStylesAsync(), g: await figma.getLocalGridStylesAsync()};
const label = {t: 'text', e: 'effect', g: 'grid'};
const goStyle = {t: new Set(X.t), e: new Set(X.e), g: new Set(X.g)};
const goVar = new Set(X.v.map(r => r[0] + ':' + r[1]));
const goId = new Set();
goVar.forEach(ref => { const v = byRef.get(ref); if (v) goId.add(v.id); });
const ids = bv => Object.keys(bv || {}).map(f => bv[f] && bv[f].id).filter(Boolean);
const users = [];
for (const v of vs) {
  const ref = refOf(v.id);
  if (goVar.has(ref)) continue;
  for (const m of Object.keys(v.valuesByMode)) {
    const x = v.valuesByMode[m];
    if (x && typeof x === 'object' && x.type === 'VARIABLE_ALIAS' && goId.has(x.id)) users.push(ref + ' aliases ' + refOf(x.id));
  }
}
for (const s of live.t) if (!goStyle.t.has(s.name)) for (const id of ids(s.boundVariables)) if (goId.has(id)) users.push('text style ' + s.name + ' binds ' + refOf(id));
for (const s of live.e) if (!goStyle.e.has(s.name)) for (const e of s.effects) for (const id of ids(e.boundVariables)) if (goId.has(id)) users.push('effect style ' + s.name + ' binds ' + refOf(id));
for (const s of live.g) if (!goStyle.g.has(s.name)) for (const g of s.layoutGrids) for (const id of ids(g.boundVariables)) if (goId.has(id)) users.push('grid style ' + s.name + ' binds ' + refOf(id));
if (users.length) throw new Error('IN_USE: ' + [...new Set(users)].slice(0, 8).join('; ') + '. Nothing was removed. An item that stays still uses an item on the list: run the build chunks first, or take that item off the list.');
for (const k of ['t', 'e', 'g']) {
  for (const name of X[k]) {
    const hits = live[k].filter(s => s.name === name);
    if (!hits.length) { out.gone.push(name); continue; }
    if (hits.length > 1) { err(name + ': ' + hits.length + ' ' + label[k] + ' styles carry this name; none was removed'); continue; }
    try { hits[0].remove(); out[label[k]]++; out.removed++; } catch (e) { err(name + ': ' + msg(e)); }
  }
}
for (const r of X.v) {
  const ref = r[0] + ':' + r[1];
  const v = byRef.get(ref);
  if (!v) { out.gone.push(ref); continue; }
  try { v.remove(); out.variables++; out.removed++; } catch (e) { err(ref + ': ' + msg(e)); }
}
if (out.gone.length > 12) { out.goneMore = out.gone.length - 12; out.gone = out.gone.slice(0, 12); }
return out;
