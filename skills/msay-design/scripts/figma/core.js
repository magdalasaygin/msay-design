// msay-design · core helpers shared by the Figma chunks (included by cw_figma.py, comments stripped).
// n4, hex8 and cval are mirrored exactly by cw_figma.py: change both together, then run tests/run_tests.py.
// Plain ES2017 for the plugin sandbox: no optional chaining, no nullish coalescing.
// Descriptions read back HTML-escaped (Figma quirks memory), so they are unescaped before any comparison or hash.
const unesc = s => String(s == null ? '' : s).replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');
// A number rounded half up to 4 decimals, written without trailing zeros: 0.1, -0.04, 16.
const n4 = x => {
  if (typeof x !== 'number' || !isFinite(x)) return String(x);
  let k = Math.floor(x * 10000 + 0.5);
  const ng = k < 0;
  if (ng) k = -k;
  const f = k % 10000;
  return (ng ? '-' : '') + Math.floor(k / 10000) + (f ? '.' + String(f).padStart(4, '0').replace(/0+$/, '') : '');
};
// FNV-1a, 32 bit, over UTF-16 code units; written as 7 base-36 digits (cw_figma.py fnv1a and b36). The item hashes
// of verify use it, and so does the transcription check of every build chunk.
const fnv = s => { let h = 0x811c9dc5; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; } return h >>> 0; };
const b36 = s => fnv(s).toString(36).padStart(7, '0');
// A 0..1 channel as two hex digits, and an RGBA colour as 8 hex digits (BLUEPRINT 5 step 6).
const h2 = x => { const k = Math.max(0, Math.min(255, Math.floor(x * 255 + 0.5))); return (k < 16 ? '0' : '') + k.toString(16).toUpperCase(); };
const hex8 = c => h2(c.r) + h2(c.g) + h2(c.b) + h2(c.a === undefined ? 1 : c.a);
// The local variables, by id and by 'Collection:name'. Aliases are always resolved by qualified name (LESSON L10).
const CW = async () => {
  const cs = await figma.variables.getLocalVariableCollectionsAsync();
  const vs = await figma.variables.getLocalVariablesAsync();
  const cn = new Map(cs.map(c => [c.id, c.name]));
  const byId = new Map(vs.map(v => [v.id, v]));
  const byRef = new Map(vs.map(v => [cn.get(v.variableCollectionId) + ':' + v.name, v]));
  const refOf = id => { const t = byId.get(id); return t ? cn.get(t.variableCollectionId) + ':' + t.name : '?' + id; };
  return {cs, vs, cn, byId, byRef, refOf};
};
// One value in canonical form: alias:Collection:name, #RRGGBBAA, a 4-decimal number, true or false, or the string.
const cval = (x, t, refOf) => {
  if (x == null) return '';
  if (typeof x === 'object' && x.type === 'VARIABLE_ALIAS') return 'alias:' + refOf(x.id);
  if (t === 'COLOR') return '#' + hex8(x);
  if (t === 'FLOAT') return n4(x);
  if (t === 'BOOLEAN') return x ? 'true' : 'false';
  return String(x);
};
