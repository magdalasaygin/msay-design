// msay-design · probe chunk (BLUEPRINT 5 step 0): what the target file already holds and which styles Figma
// has for the requested font families. Read-only: no writes, no setCurrentPageAsync, no page loading.
// Q = {k: chunk, b: byte budget, fam: [family, ...], v: {collection: {variable: type letter C F S B}} with --model}
// The file is known by its key (figma.fileKey). Its name is not returned: through the Figma connector the document
// root is named "Document" whatever the file is called, so the name comes from create_new_file or from the designer.
// Return: {k, file: {key, editor, page, empty}, np, pages, cols: [[name, modes, variables, hidden, house-named]],
//          st: {text, effect, grid, paint}, fonts: [[family, upright styles 'A|B', italic count, near matches 'A|B']], cut,
//          clash: [[collection, variable, type in the file]], clashMore} (clash and house-named only with Q.v)
// pages is the page names joined by a newline; near lists families that differ only in case, spaces or punctuation
// (a spelling hint). Style lists and page names are trimmed (cut: 1) when the return would pass the byte budget.
// clash lists the variables that already exist under a house name with another type, at most 12 (clashMore counts
// the rest): the variables chunk would stop on them with TYPE_CLASH, so the probe says it before anything is written.
// house-named, on a collection with a house name, counts its variables that carry a house name: none in a collection
// that has variables means it is the designer's own (the variables chunk would stop with FOREIGN_COLLECTION).
const Q = __Q__;
const bl = s => { let n = 0; for (let i = 0; i < s.length; i++) n += s.charCodeAt(i) < 128 ? 1 : 6; return n; };
const B = Q.b || 3300;
const out = {k: Q.k, file: {editor: figma.editorType, page: figma.currentPage.name, empty: figma.currentPage.children.length === 0 ? 1 : 0}};
try { if (figma.fileKey) out.file.key = figma.fileKey; } catch (e) { /* fileKey needs a manifest permission in some hosts */ }
out.np = figma.root.children.length;
out.pages = figma.root.children.map(p => p.name).join('\n');
const cs = await figma.variables.getLocalVariableCollectionsAsync();
out.cols = cs.map(c => [c.name, c.modes.map(m => m.name).join(','), c.variableIds.length, c.hiddenFromPublishing ? 1 : 0]);
if (Q.v) {
  const T = {C: 'COLOR', F: 'FLOAT', S: 'STRING', B: 'BOOLEAN'};
  const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  const cn = new Map(cs.map(c => [c.id, c.name]));
  const want = v => { const c = cn.get(v.variableCollectionId); return has(Q.v, c) && has(Q.v[c], v.name) ? T[Q.v[c][v.name]] : null; };
  const named = (await figma.variables.getLocalVariablesAsync()).filter(v => want(v));
  const bad = named.filter(v => want(v) !== v.resolvedType);
  out.clash = bad.slice(0, 12).map(v => [cn.get(v.variableCollectionId), v.name, v.resolvedType]);
  if (bad.length > 12) out.clashMore = bad.length - 12;
  out.cols.forEach((row, i) => { if (has(Q.v, row[0])) row.push(named.filter(v => v.variableCollectionId === cs[i].id).length); });
}
const st = await Promise.all([figma.getLocalTextStylesAsync(), figma.getLocalEffectStylesAsync(), figma.getLocalGridStylesAsync(), figma.getLocalPaintStylesAsync()]);
out.st = {text: st[0].length, effect: st[1].length, grid: st[2].length, paint: st[3].length};
const all = await figma.listAvailableFontsAsync();
const key = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');
const fonts = Q.fam.map(f => {
  const styles = all.filter(x => x.fontName.family === f).map(x => x.fontName.style);
  // plain weight names first, so a trimmed list keeps the weights and drops optical sizes and cuts (defect 5)
  const all_up = styles.filter(s => !/italic|oblique/i.test(s));
  const plain = /^(thin|hairline|(extra|ultra)\s*light|light|regular|normal|book|roman|medium|(semi|demi)\s*bold|bold|(extra|ultra)\s*bold|black|heavy)$/i;
  const up = all_up.filter(s => plain.test(s)).concat(all_up.filter(s => !plain.test(s)));
  const near = styles.length ? [] : [...new Set(all.filter(x => key(x.fontName.family) === key(f)).map(x => x.fontName.family))].slice(0, 3);
  return [f, up, styles.length - up.length, near];
});
const put = n => { out.fonts = fonts.map(r => { const a = [r[0], r[1].slice(0, n).join('|'), r[2]]; if (r[3].length) a.push(r[3].join('|')); return a; }); };
const size = () => bl(JSON.stringify(out, null, 2));
put(40);
for (const n of [24, 16, 12, 9]) { if (size() <= B) break; put(n); out.cut = 1; }
if (size() > B) { const names = out.pages.split('\n'); while (names.length > 1 && size() > B) { names.pop(); out.pages = names.join('\n'); } out.cut = 1; }
return out;
