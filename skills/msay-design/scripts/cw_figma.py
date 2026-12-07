#!/usr/bin/env python3
"""msay-design Figma bridge (BLUEPRINT 5 steps 0, 5 and 6; figma.md 1.1-1.9 and 1.14).

The skill never drives Figma from Python. This script writes small JavaScript chunks for the use_figma tool and reads
the returns the agent saved. Every chunk:
  - is idempotent: it finds items by name, writes only what differs and never deletes the designer's own items;
  - runs its pre-checks before its first write, so a failed pre-check leaves the file untouched;
  - stays under 45,000 characters (BLUEPRINT 7);
  - returns compact JSON under 3.5 KB, because the local context plugin cuts tool output at about 4 KB.
references/figma-build.md is the runbook (order, sending, recovery).

Commands (each has --help):
  probe ANSWERS [--model M] --out DIR   00-probe.js: file basics, pages, collections, style counts, font styles;
                                        with --model also the house-named variables that have another type
  probe-read PROBE_OUT ANSWERS --out F  answers with availableInFigma from the probe; stand-ins checked (D17);
                                        collisions with the designer's collections listed (exit 1)
  build MODEL --out DIR                 NN-<step>.js chunks and build-plan.json, in run order (step 5)
  status --out DIR                      which build chunks have a saved return, and the next one to run
  verify MODEL --out DIR [--from DIR]   verify-NN.js hash chunks and verify-plan.json (step 6)
  compare MODEL OUT... --out F          verify returns against the model; F (source "figma-verified") when all match
  dump (--names N,... | --all) --out DIR  dump-NN.js chunks with full records, targeted or complete
  ingest OUT... --model MODEL --out F   dump returns -> model (source "figma"); --partial merges a targeted dump
  refresh MODEL [--out F]               after ingest: value statements of the descriptions rewritten from the values
  selftest                              run the module selftest

Exit codes: 0 ok; 1 a check failed (mismatch, missing item, unfinished pages, invalid result); 2 input error.
Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import re
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # also under python3 -I (no script folder)
import cw_common as C  # noqa: E402

CwError = C.CwError

FIGMA_DIR = Path(__file__).resolve().parent / "figma"
CHUNK_LIMIT = 45000       # BLUEPRINT 7: every use_figma chunk is under 45,000 characters (the tool takes 50,000)
CHUNK_TARGET = 30000      # where the build splits a collection
RETURN_LIMIT = 3500       # BLUEPRINT 5 step 6: returns stay under 3.5 KB
RETURN_BUDGET = 3300      # what a paged chunk lets itself return: pretty JSON, non-ASCII counted as \u escapes
PLAN_BUDGET = 2900        # what the planner fills from estimates, leaving room for longer live names and extras
EXACT_BUDGET = 3150       # what the planner fills from exact inventory sizes
SKILL_NAMES = "figma-use,figma-generate-library"     # figma.md 1.14 (LEDGER: the build calls)
SHORT = {"Primitives": "P", "Theme": "T", "Responsive": "R", "Component": "C"}
TYPE_CODE = {"FLOAT": "F", "COLOR": "C", "STRING": "S", "BOOLEAN": "B"}
TEXT_FIELDS = ["fontFamily", "fontWeight", "fontSize", "lineHeight"]    # LESSON L11: the four role tokens
DEFAULT_GRID_COLOR = {"r": 1, "g": 0, "b": 0, "a": 0.1}                 # Figma's own default, sent explicitly
US, RS = "\x1f", "\x1e"   # canonical field and mode separators (canon.js)
INVENTORY_NONCE = hashlib.sha1(b"msay-dump-inventory").hexdigest()[:4]


# ---------------------------------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------------------------------

def jbytes(s):
    """Bytes of s as a transport may write it: a non-ASCII UTF-16 unit can become a 6-byte \\u escape (JS bl())."""
    n = 0
    for ch in s:
        o = ord(ch)
        n += 1 if o < 128 else (12 if o > 0xFFFF else 6)
    return n


def pretty_bytes(obj):
    """The size budget measure of a chunk return: 2-space pretty JSON, non-ASCII counted as escapes."""
    return jbytes(json.dumps(obj, ensure_ascii=False, indent=2))


def js_json(x):
    return json.dumps(C.normalise_numbers(x), ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _js_number(x):
    """A number as JavaScript's Number::toString writes it (ECMA-262 7.1.12.1): the shortest round-trip digits, fixed
    notation from 1e-7 up to 1e21, else d.ddde+N; integral values without a fraction."""
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        if abs(x) < 10 ** 21:
            return str(x)
        x = float(x)
    if not math.isfinite(x):
        raise CwError("not a finite number: %r" % x)
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    mant, _, exp = repr(abs(x)).partition("e")
    whole, _, frac = mant.partition(".")
    digits = (whole + frac).lstrip("0")
    point = len(whole) + (int(exp) if exp else 0) - (len(whole + frac) - len((whole + frac).lstrip("0")))
    digits = digits.rstrip("0") or "0"
    k, n = len(digits), point
    if k <= n <= 21:
        out = digits + "0" * (n - k)
    elif 0 < n <= 21:
        out = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        out = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        out = digits[0] + ("." + digits[1:] if k > 1 else "") + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return sign + out


_JS_INDEX = re.compile(r"0|[1-9][0-9]*")


def js_stringify(x):
    """JSON text exactly as JavaScript's JSON.stringify writes the parsed value: JS number forms, and object keys in
    JS property order (array-index keys first, ascending, then the rest as inserted). The build chunks hash it to
    catch a changed copy (TRANSCRIPTION_MISMATCH)."""
    if x is None:
        return "null"
    if isinstance(x, (bool, int, float)):
        return _js_number(x)
    if isinstance(x, str):
        return json.dumps(x, ensure_ascii=False)
    if isinstance(x, (list, tuple)):
        return "[" + ",".join(js_stringify(v) for v in x) + "]"
    if isinstance(x, dict):
        keys = [str(k) for k in x]
        idx = sorted((k for k in keys if _JS_INDEX.fullmatch(k) and int(k) < 2 ** 32 - 1), key=int)
        order = idx + [k for k in keys if k not in idx]
        vals = {str(k): v for k, v in x.items()}
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + js_stringify(vals[k]) for k in order) + "}"
    raise CwError("cannot write %r as JSON" % type(x).__name__)


def nonce_of(obj):
    return hashlib.sha1(js_json(obj).encode("utf-8")).hexdigest()[:4]


def run_nonce(pages, plan_path=None):
    """The nonce of a new verify or dump plan: the plan's content plus a per-run salt, and never the nonce of the
    plan it replaces, so compare and ingest reject returns saved in an earlier round (D18: a stale return must never
    confirm a file the designer has changed since)."""
    old = None
    if plan_path is not None and Path(plan_path).is_file():
        try:
            old = C.load_json(plan_path).get("nonce")
        except (CwError, OSError, ValueError, AttributeError):
            old = None
    while True:
        n = nonce_of({"pages": pages, "run": secrets.token_hex(8)})
        if n not in (old, INVENTORY_NONCE):
            return n


def _forget(folder, pattern, keep=()):
    """Remove the saved returns and reports of an earlier round (files matching pattern, except keep)."""
    keep = {Path(k).resolve() for k in keep}
    gone = 0
    if folder is None or not Path(folder).is_dir():
        return 0
    for p in Path(folder).iterdir():
        if p.is_file() and re.fullmatch(pattern, p.name) and p.resolve() not in keep:
            p.unlink()
            gone += 1
    return gone


def short_ref(ref):
    """'Primitives:color/white' -> 'P:color/white' (the chunk encoding)."""
    coll, _, name = str(ref).partition(":")
    if coll not in SHORT or not name:
        raise CwError("not a house reference (Collection:name): %r" % ref)
    return SHORT[coll] + ":" + name


def _clip(items, n=12):
    items = list(items)
    return ", ".join(items[:n]) + (" (+%d more)" % (len(items) - n) if len(items) > n else "")


def _ranges(idx):
    """[0, 1, 2, 5] -> '0-2, 5'."""
    out, start, prev = [], None, None
    for i in sorted(idx):
        if start is None:
            start = prev = i
        elif i == prev + 1:
            prev = i
        else:
            out.append("%d-%d" % (start, prev) if prev > start else str(start))
            start = prev = i
    if start is not None:
        out.append("%d-%d" % (start, prev) if prev > start else str(start))
    return ", ".join(out)


# ---------------------------------------------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------------------------------------------

_TEMPLATES = {}
_PLACEHOLDER = re.compile(r"\b__([A-Z])__\b")


def template(name):
    """A JS template with its //@include lines expanded and its comments and indentation removed."""
    if name not in _TEMPLATES:
        path = FIGMA_DIR / name
        if not path.is_file():
            raise CwError("missing template %s: reinstall the skill" % path)
        lines = []
        for raw in path.read_text(encoding="utf-8").splitlines():
            s = raw.strip()
            if s.startswith("//@include "):
                lines.append(template(s[len("//@include "):].strip()))
            elif s and not s.startswith("//"):
                lines.append(s)
        _TEMPLATES[name] = "\n".join(lines)
    return _TEMPLATES[name]


def render(name, header, **data):
    """The chunk text: a one-line header comment, then the template with each __X__ replaced by data X as JSON.
    A template with __H__ (the build chunks) gets the hash of its other data, in the order the placeholders first
    appear, as JSON.stringify writes them in Figma: the chunk checks it before any write (TRANSCRIPTION_MISMATCH)."""
    code = template(name)
    order = list(dict.fromkeys(_PLACEHOLDER.findall(code)))
    if "H" in order:
        rest = [x for x in order if x != "H"]
        data = dict(data, H=b36(js_stringify([C.normalise_numbers(data.get(x)) for x in rest])))
        check = "b36(JSON.stringify([%s]))" % ", ".join(rest)
        if check not in code:
            raise CwError("template %s must check %s against H" % (name, check))
    if set(order) != set(data):
        raise CwError("template %s needs %s, got %s" % (name, sorted(order), sorted(data)))
    return "// " + header + "\n" + _PLACEHOLDER.sub(lambda m: js_json(data[m.group(1)]), code) + "\n"


# ---------------------------------------------------------------------------------------------------------------
# Canonical strings and the hash (BLUEPRINT 5 step 6). canon.js and core.js build the same strings from the live
# file: change both sides together.
# ---------------------------------------------------------------------------------------------------------------

def n4(x):
    """A number rounded half up to 4 decimals, without trailing zeros (core.js n4, the same float operations)."""
    if isinstance(x, bool):
        return "true" if x else "false"
    if x is None:
        return "undefined"
    if not isinstance(x, (int, float)):
        return str(x)
    x = float(x)
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    k = math.floor(x * 10000 + 0.5)
    neg = k < 0
    if neg:
        k = -k
    f = k % 10000
    return ("-" if neg else "") + str(k // 10000) + ("." + ("%04d" % f).rstrip("0") if f else "")


def _h2(x):
    return "%02X" % max(0, min(255, math.floor(float(x) * 255 + 0.5)))


def hex8(c):
    """An RGBA colour (0..1) as RRGGBBAA, each channel rounded half up (core.js hex8)."""
    a = c.get("a")
    return _h2(c["r"]) + _h2(c["g"]) + _h2(c["b"]) + _h2(1 if a is None else a)


def fnv1a(s):
    """FNV-1a, 32 bit, over the UTF-16 code units of s (canon.js fnv)."""
    h = 0x811C9DC5
    data = s.encode("utf-16-le", "surrogatepass")
    for i in range(0, len(data), 2):
        h ^= data[i] | (data[i + 1] << 8)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def b36(s):
    """The item hash as 7 base-36 digits (canon.js b36)."""
    h, digits, out = fnv1a(s), "0123456789abcdefghijklmnopqrstuvwxyz", ""
    while h:
        h, r = divmod(h, 36)
        out = digits[r] + out
    return (out or "0").rjust(7, "0")


def cval(x, t):
    """One model value in canonical form (core.js cval)."""
    if x is None:
        return ""
    if C.is_alias(x):
        return "alias:" + x["alias"]
    if t == "COLOR":
        return "#" + hex8(x)
    if t == "FLOAT":
        return n4(x)
    if t == "BOOLEAN":
        return "true" if x else "false"
    return str(x)


def _bnd(bound):
    return ",".join("%s=%s" % (f, bound[f]) for f in sorted(bound or {}) if bound[f])


def canon_var(v, coll):
    return US.join([v["name"], v["type"], ",".join(sorted(v.get("scopes") or [])), v.get("web") or "",
                    "1" if v.get("hidden") else "0", v.get("description") or "",
                    RS.join("%s=%s" % (m, cval(v["values"].get(m), v["type"])) for m in coll["modes"])])


def canon_text(s):
    lh, ls = s["lineHeight"], s["letterSpacing"]
    return US.join([s["name"], s["fontFamily"], s["fontStyle"], n4(s["fontSize"]),
                    "AUTO" if lh["unit"] == "AUTO" else "%s:%s" % (lh["unit"], n4(lh.get("value"))),
                    "%s:%s" % (ls["unit"], n4(ls["value"])), s.get("textCase") or "ORIGINAL",
                    s.get("textDecoration") or "NONE", n4(s.get("paragraphSpacing") or 0),
                    n4(s.get("paragraphIndent") or 0), s.get("leadingTrim") or "NONE", _bnd(s.get("bound")),
                    s.get("description") or ""])


def _ceff1(e):
    vis = "0" if e.get("visible") is False else "1"
    if e["type"] in ("DROP_SHADOW", "INNER_SHADOW"):
        return ",".join([e["type"], vis, n4(e.get("x", 0)), n4(e.get("y", 0)), n4(e.get("blur", 0)),
                         n4(e.get("spread") or 0), hex8(e["color"]), e.get("boundColor") or "",
                         e.get("blendMode") or "NORMAL"])
    return ",".join([e["type"], vis, n4(e.get("blur", 0))])


def canon_effect(s):
    return US.join([s["name"], s.get("description") or "", ";".join(_ceff1(e) for e in s["layers"])])


def _cgrid1(g):
    vis = "0" if g.get("visible") is False else "1"
    col = hex8(g.get("color") or DEFAULT_GRID_COLOR)
    if g["pattern"] == "GRID":
        return ",".join(["GRID", vis, col, n4(g.get("sectionSize") or 0), _bnd(g.get("boundVariables"))])
    al = g.get("alignment") or ""
    # STRETCH ignores sectionSize and CENTER ignores offset (typings), so those fields are left out.
    return ",".join([g["pattern"], vis, col, al, n4(g.get("gutterSize") or 0), n4(g.get("count") or 0),
                     "" if al == "CENTER" else n4(g.get("offset") or 0),
                     "" if al == "STRETCH" else n4(g.get("sectionSize") or 0), _bnd(g.get("boundVariables"))])


def canon_grid(s):
    return US.join([s["name"], s.get("description") or "", ";".join(_cgrid1(g) for g in s["layoutGrids"])])


STYLE_KINDS = [("textStyles", "t", canon_text, "text"), ("effectStyles", "e", canon_effect, "effect"),
               ("gridStyles", "g", canon_grid, "grid")]


# ---------------------------------------------------------------------------------------------------------------
# Chunk encoders (the formats the templates document in their headers)
# ---------------------------------------------------------------------------------------------------------------

_VAR_WEB = re.compile(r"var\((--[A-Za-z0-9_-]+)\)")


def _num_text(x):
    x = C.normalise_numbers(float(x))
    return repr(x) if isinstance(x, float) else str(x)


def _hexable(x):
    k = math.floor(x * 255 + 0.5)
    return 0 <= k <= 255 and round(k / 255, 4) == x


def enc_color(c):
    """'#RRGGBB[AA]' when every channel is the 4-decimal form of k/255 (cw_common.hex_to_rgba), else '~r,g,b,a'
    with the exact model numbers, so a colour like alpha 0.1 or the grid tint g 0.41 is written as given."""
    ch = [float(c["r"]), float(c["g"]), float(c["b"]), float(1 if c.get("a") is None else c["a"])]
    if all(_hexable(x) for x in ch):
        ks = [math.floor(x * 255 + 0.5) for x in ch]
        return "#" + "".join("%02X" % k for k in (ks[:3] if ks[3] == 255 else ks))
    return "~" + ",".join(_num_text(x) for x in ch)


def enc_value(x, t):
    if C.is_alias(x):
        return "@" + short_ref(x["alias"])
    if t == "COLOR":
        return enc_color(x)
    if t == "STRING":
        s = str(x)
        return "@" + s if s.startswith("@") else s
    if t == "BOOLEAN":
        return bool(x)
    return C.normalise_numbers(x)


def enc_web(web):
    m = _VAR_WEB.fullmatch(web or "")
    return m.group(1) if m else "=" + (web or "")


def var_row(v, modes, scope_sets):
    key = tuple(v.get("scopes") or [])
    if key not in scope_sets:
        scope_sets[key] = len(scope_sets)
    vals = [enc_value(v["values"].get(m), v["type"]) for m in modes]
    first = js_json(vals[0])
    row = [v["name"], TYPE_CODE[v["type"]], scope_sets[key], enc_web(v.get("web")), v.get("description") or "",
           vals[0] if all(js_json(x) == first for x in vals) else vals]
    if v.get("hidden"):
        row.append(1)
    return row


def house_bound(name):
    """The four role tokens a text style binds, from its name (LESSON L11; text-styles.js bref)."""
    role, _, size = name.lower().partition("/")
    return {"fontFamily": "Responsive:font-family/" + role, "fontWeight": "Responsive:font-weight/" + role,
            "fontSize": "Responsive:font-size/%s/%s" % (role, size),
            "lineHeight": "Responsive:line-height/%s/%s" % (role, size)}


def text_row(s):
    lh, ls = s["lineHeight"], s["letterSpacing"]
    lhv = lh["value"] if lh["unit"] == "PIXELS" else "AUTO" if lh["unit"] == "AUTO" else [lh["unit"], lh["value"]]
    lsv = ls["value"] if ls["unit"] == "PERCENT" else [ls["unit"], ls["value"]]
    tc = {"ORIGINAL": "", "UPPER": "U"}.get(s.get("textCase") or "ORIGINAL", s.get("textCase"))
    b, hb = s["bound"], house_bound(s["name"])
    bound = 0 if "/" in s["name"] and all(b.get(f) == hb[f] for f in TEXT_FIELDS) else [short_ref(b[f]) for f in TEXT_FIELDS]
    row = [s["name"], s["fontFamily"], s["fontStyle"], s["fontSize"], lhv, lsv, tc, bound, s.get("description") or ""]
    extra = {}
    if (s.get("textDecoration") or "NONE") != "NONE":
        extra["td"] = s["textDecoration"]
    if s.get("paragraphSpacing"):
        extra["ps"] = s["paragraphSpacing"]
    if s.get("paragraphIndent"):
        extra["pi"] = s["paragraphIndent"]
    if (s.get("leadingTrim") or "NONE") != "NONE":
        extra["lt"] = s["leadingTrim"]
    if extra:
        row.append(extra)
    return row


def effect_row(s):
    layers = []
    for e in s["layers"]:
        a = [e["type"], 0 if e.get("visible") is False else 1, e.get("x", 0), e.get("y", 0), e.get("blur", 0),
             e.get("spread", 0), enc_color(e["color"]), short_ref(e["boundColor"]) if e.get("boundColor") else "",
             e.get("blendMode") or ""]
        while a[-1] == "":
            a.pop()
        layers.append(a)
    return [s["name"], s.get("description") or "", layers]


def grid_row(s):
    grids = []
    for g in s["layoutGrids"]:
        pat, al = g["pattern"], g.get("alignment")
        if (pat == "GRID" or al != "STRETCH") and g.get("sectionSize") is None:
            raise CwError("grid style %s: a %s grid needs sectionSize" % (s["name"], pat if pat == "GRID" else al))
        if pat != "GRID" and al is None:
            raise CwError("grid style %s: a %s grid needs alignment" % (s["name"], pat))
        b = {f: short_ref(r) for f, r in (g.get("boundVariables") or {}).items()}
        grids.append([pat, 0 if g.get("visible") is False else 1, enc_color(g.get("color") or DEFAULT_GRID_COLOR),
                      al, g.get("gutterSize", 0), g.get("count", 0), g.get("offset", 0), g.get("sectionSize"),
                      b or 0])
    return [s["name"], s.get("description") or "", grids]


# ---------------------------------------------------------------------------------------------------------------
# build (BLUEPRINT 5 step 5)
# ---------------------------------------------------------------------------------------------------------------

def _alias_problems(model):
    """Aliases must point to the same or an earlier collection: chunks run in collection order."""
    pos = {c["name"]: i for i, c in enumerate(model["collections"])}
    out = []
    for i, c in enumerate(model["collections"]):
        for v in c["variables"]:
            for x in v["values"].values():
                if C.is_alias(x):
                    tc = x["alias"].partition(":")[0]
                    if pos.get(tc, -1) > i:
                        out.append("%s:%s aliases %s in a later collection" % (c["name"], v["name"], x["alias"]))
    return out


def split_collection(coll, overhead):
    """[(start, end)] parts of a collection's variables, each under the chunk target. A part never aliases a
    variable of its own collection that a later part creates (the pre-check would stop it)."""
    vs = coll["variables"]
    index = {v["name"]: i for i, v in enumerate(vs)}
    reach, far = [], -1
    for v in vs:
        reach.append(far)
        for x in v["values"].values():
            if C.is_alias(x):
                tc, _, tn = x["alias"].partition(":")
                if tc == coll["name"] and tn in index:
                    far = max(far, index[tn])
    sizes = [len(js_json(var_row(v, coll["modes"], {}))) + 1 for v in vs]
    parts, start, acc = [], 0, 0
    for i, s in enumerate(sizes):
        if i > start and acc + s > CHUNK_TARGET - overhead and reach[i] < i:
            parts.append((start, i))
            start, acc = i, 0
        acc += s
    parts.append((start, len(vs)))
    return parts


def _split_rows(rows, overhead):
    parts, start, acc = [], 0, 0
    for i, r in enumerate(rows):
        s = len(js_json(r)) + 1
        if i > start and acc + s > CHUNK_TARGET - overhead:
            parts.append((start, i))
            start, acc = i, 0
        acc += s
    parts.append((start, len(rows)))
    return parts


def build_chunks(model):
    """The build chunks in run order: [{step, key, code, items, description}]. Variable parts of different collections,
    and the effect and grid styles, share a chunk while it stays under CHUNK_TARGET, so fewer copies of the chunk
    code pass through the conversation (each chunk is read, then sent)."""
    pages_doc = C.load_json(C.PAGES_FILE)
    chunks = []

    def header(key, what):
        return "msay-design %s · %s · cw_figma.py build; run the chunks in order, one use_figma call each" % (key, what)

    def keyed(labels):
        return "%02d-%s" % (len(chunks) + 1, "-".join(labels))

    def add(step, key, tpl, items, what, **data):
        for d in data.values():
            if isinstance(d, dict) and "k" in d:
                d["k"] = key
        if "K" in data:
            data["K"] = key
        code = render(tpl, header(key, what), **data)
        chunks.append({"step": step, "key": key, "code": code, "items": items,
                       "description": "msay-design build %s: %s" % (key, what)})

    def packed(tpl, parts):
        """Greedy packing of consecutive parts [{group, label, step, items, what, data}]: a part joins the chunk
        before it when it belongs to another group (parts of one group were split for size) and the rendered chunk
        stays under CHUNK_TARGET."""
        groups = []
        for prt in parts:
            if groups and groups[-1][-1]["group"] != prt["group"]:
                trial = groups[-1] + [prt]
                key = keyed([x["label"] for x in trial])
                code = render(tpl, header(key, "; ".join(x["what"] for x in trial)), K=key,
                              D=[x["data"] for x in trial])
                if len(code) <= CHUNK_TARGET:
                    groups[-1] = trial
                    continue
            groups.append([prt])
        return groups

    names = [p["name"] for p in pages_doc["pages"]]
    canvas = pages_doc.get("canvas", "#111111").lstrip("#").upper()
    add("pages", keyed(["pages"]), "pages.js", len(names),
        "the %d house pages and the canvas %s on each of them, the %d --- dividers included"
        % (len(names), "#" + canvas, sum(1 for q in pages_doc["pages"] if q.get("separator"))),
        P=names, C=canvas + "FF", K="")
    overhead = len(template("vars.js")) + 600
    vparts = []
    for coll in model["collections"]:
        step = coll.get("role") or re.sub(r"[^a-z0-9]+", "-", coll["name"].lower()).strip("-")
        parts = split_collection(coll, overhead)
        for pi, (a, b) in enumerate(parts):
            sets = {}
            rows = [var_row(v, coll["modes"], sets) for v in coll["variables"][a:b]]
            vparts.append({"group": coll["name"], "step": step, "items": b - a,
                           "label": step + ("-%d" % (pi + 1) if len(parts) > 1 else ""),
                           "what": "%s variables %d-%d of %d, modes %s" % (coll["name"], a + 1, b, len(coll["variables"]),
                                                                           "/".join(coll["modes"])),
                           "data": {"c": coll["name"], "m": coll["modes"],
                                    "hp": bool(coll.get("hiddenFromPublishing", False)),
                                    "after": coll["variables"][a - 1]["name"] if a > 0 else None,
                                    "s": [list(x) for x in sets], "v": rows}})
    for grp in packed("vars.js", vparts):
        key = keyed([x["label"] for x in grp])
        add("+".join(dict.fromkeys(x["step"] for x in grp)), key, "vars.js", sum(x["items"] for x in grp),
            "; ".join(x["what"] for x in grp), K="", D=[x["data"] for x in grp])
    styles = model.get("textStyles") or []
    if styles:
        rows = [text_row(x) for x in styles]
        parts = _split_rows(rows, len(template("text-styles.js")) + 400)
        for pi, (a, b) in enumerate(parts):
            add("text-styles", keyed(["text-styles" + ("-%d" % (pi + 1) if len(parts) > 1 else "")]), "text-styles.js",
                b - a, "text styles %d-%d of %d" % (a + 1, b, len(rows)),
                D={"k": "", "after": styles[a - 1]["name"] if a > 0 else None, "s": rows[a:b]})
    fparts = []
    for kind, j, step, enc, what in (("effectStyles", "e", "effect-styles", effect_row, "effect styles"),
                                     ("gridStyles", "g", "grid-styles", grid_row, "grid styles")):
        styles = model.get(kind) or []
        if not styles:
            continue
        rows = [enc(x) for x in styles]
        parts = _split_rows(rows, len(template("fx-styles.js")) + 400)
        for pi, (a, b) in enumerate(parts):
            fparts.append({"group": kind, "step": step, "items": b - a,
                           "label": step + ("-%d" % (pi + 1) if len(parts) > 1 else ""),
                           "what": "%s %d-%d of %d" % (what, a + 1, b, len(rows)),
                           "data": {"j": j, "after": styles[a - 1]["name"] if a > 0 else None, "s": rows[a:b]}})
    for grp in packed("fx-styles.js", fparts):
        key = keyed([x["label"] for x in grp])
        add("+".join(dict.fromkeys(x["step"] for x in grp)), key, "fx-styles.js", sum(x["items"] for x in grp),
            "; ".join(x["what"] for x in grp), K="", D=[x["data"] for x in grp])
    for ch in chunks:
        if len(ch["code"]) > CHUNK_LIMIT:
            raise CwError("chunk %s has %d characters, over the %d limit" % (ch["key"], len(ch["code"]), CHUNK_LIMIT))
    return chunks


def build_warnings(model):
    out = []
    for c in model["collections"]:
        if c.get("role") in C.ROLES:
            probs = C.house_order_problems(c["role"], c["variables"])
            if probs:
                out.append("%s is not in house order (LESSON L1: Figma keeps the creation order): %s" % (c["name"], probs[0]))
    known = {}
    for f in model.get("fonts") or []:
        known[f.get("family")] = f.get("availableInFigma")
        if f.get("standIn"):
            known[f["standIn"]] = True if f.get("availableInFigma") is False else known.get(f["standIn"])
    for fam in sorted({s["fontFamily"] for s in model.get("textStyles") or []}):
        if known.get(fam) is False:
            out.append("%s is marked not available in Figma: the text-styles chunk will stop with MISSING_FONTS" % fam)
    modes = max((len(c["modes"]) for c in model["collections"]), default=1)
    if modes > 1:
        out.append("needs a paid Figma plan: up to %d modes per collection (a Starter team allows 1, D29)" % modes)
    return out


def _clean(out_dir, pattern, keep=()):
    gone = 0
    for p in out_dir.iterdir():
        if p.is_file() and re.fullmatch(pattern, p.name) and p.name not in keep:
            p.unlink()
            gone += 1
    return gone


def cmd_build(args):
    model = C.load_model(args.model, validate=True, strict=False)
    probs = _alias_problems(model)
    if probs:
        raise CwError("the collection order cannot be built: " + _clip(probs, 5))
    chunks = build_chunks(model)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    gone = _clean(out, r"\d\d-[a-z0-9-]+\.js", keep=("00-probe.js",))
    _forget(out, r"(0[1-9]|[1-9][0-9])-[a-z0-9-]+\.out\.json")    # the progress of an earlier build (status)
    plan = {"format": "msay-build/1", "generator": C.GENERATOR, "model": str(args.model),
            "project": model["project"].get("slug"), "skillNames": SKILL_NAMES, "chunks": []}
    for ch in chunks:
        (out / (ch["key"] + ".js")).write_text(ch["code"], encoding="utf-8")
        plan["chunks"].append({"n": len(plan["chunks"]) + 1, "file": ch["key"] + ".js", "key": ch["key"],
                               "step": ch["step"], "items": ch["items"], "chars": len(ch["code"]),
                               "description": ch["description"]})
    C.save_json(out / "build-plan.json", plan)
    lines = ["build: %d chunks in %s (largest %d chars, limit %d)%s" % (
        len(chunks), out, max(len(c["code"]) for c in chunks), CHUNK_LIMIT, "; removed %d old chunks" % gone if gone else "")]
    lines += ["  %s.js  %d items  %d chars" % (c["key"], c["items"], len(c["code"])) for c in chunks]
    lines += ["warning: " + w for w in build_warnings(model)]
    lines.append("next: send each chunk in order with use_figma (skillNames %s), save each return as "
                 "%s/<chunk>.out.json (cw_figma.py status shows the progress), then run verify" % (SKILL_NAMES, out))
    print("\n".join(lines))
    return 0


def build_status(out):
    """[(chunk, state, note)] for the chunks of build-plan.json: done (a saved return of this chunk without errors),
    errors, or todo. A session that lost its context resumes at the first chunk that is not done."""
    plan = C.load_json(out / "build-plan.json")
    rows = []
    for ch in plan["chunks"]:
        ret = out / (ch["key"] + ".out.json")
        if not ret.is_file():
            rows.append((ch, "todo", ""))
            continue
        try:
            obj = unwrap(tolerant_json(ret.read_text(encoding="utf-8"), str(ret)), str(ret))
        except (OSError, CwError) as e:
            rows.append((ch, "todo", "unreadable return: %s" % e))
            continue
        if not isinstance(obj, dict) or obj.get("k") != ch["key"]:
            rows.append((ch, "todo", "the saved return is not this chunk's"))
        elif obj.get("errors"):
            rows.append((ch, "errors", "; ".join(str(e) for e in obj["errors"][:2])))
        else:
            rows.append((ch, "done", "created %s, updated %s, unchanged %s" % (
                obj.get("created", 0), obj.get("updated", 0), obj.get("unchanged", 0))))
    return rows


def cmd_status(args):
    out = Path(args.out)
    if not (out / "build-plan.json").is_file():
        raise CwError("no build-plan.json in %s: run cw_figma.py build first" % out)
    rows = build_status(out)
    lines = ["status: %d of %d chunk(s) done" % (sum(1 for r in rows if r[1] == "done"), len(rows))]
    lines += ["  %-6s %s.js%s" % (st, ch["key"], ("  " + note) if note else "") for ch, st, note in rows]
    nxt = next((ch for ch, st, _ in rows if st != "done"), None)
    lines.append("next: send %s/%s.js with use_figma, save its return as %s/%s.out.json" % (out, nxt["key"], out, nxt["key"])
                 if nxt else "next: every chunk is done; run cw_figma.py verify")
    print("\n".join(lines)[:3900])
    return 0 if nxt is None else 1


# ---------------------------------------------------------------------------------------------------------------
# Returns: tolerant reading, plans, paging
# ---------------------------------------------------------------------------------------------------------------

def tolerant_json(text, where="input"):
    t = text.strip()
    if t.startswith("﻿"):
        t = t[1:]
    try:
        return json.loads(t)
    except ValueError:
        pass
    for open_, close in (("{", "}"), ("[", "]")):
        i, j = t.find(open_), t.rfind(close)
        if 0 <= i < j:
            try:
                return json.loads(t[i:j + 1])
            except ValueError:
                pass
    raise CwError("%s: no JSON found; save the use_figma return text as it came back" % where)


def unwrap(obj, where="input"):
    """The chunk return inside the shapes a tool result can take: a JSON string, {"result": ...},
    [{"type": "text", "text": ...}] or {"content": [...]}."""
    for _ in range(6):
        if isinstance(obj, str):
            obj = tolerant_json(obj, where)
        elif isinstance(obj, list) and obj and all(isinstance(x, dict) and "text" in x for x in obj):
            obj = tolerant_json("".join(str(x["text"]) for x in obj), where)
        elif isinstance(obj, dict) and "k" not in obj:
            for key in ("result", "content", "data", "output", "return", "value"):
                if key in obj:
                    obj = obj[key]
                    break
            else:
                return obj
        else:
            return obj
    return obj


def read_returns(paths):
    """(returns, problems): every readable chunk return, each with '_file'."""
    rets, probs = [], []
    for p in paths:
        try:
            obj = unwrap(tolerant_json(Path(p).read_text(encoding="utf-8"), str(p)), str(p))
        except (OSError, CwError) as e:
            probs.append("%s: %s" % (p, e))
            continue
        if not isinstance(obj, dict) or "k" not in obj:
            probs.append("%s: not a chunk return (no k field); if the call failed, fix the cause and run it again" % p)
            continue
        obj["_file"] = str(p)
        rets.append(obj)
    return rets, probs


def find_plan(paths, name, explicit=None):
    if explicit:
        return C.load_json(explicit), Path(explicit)
    for p in paths:
        cand = Path(p).parent / name
        if cand.is_file():
            return C.load_json(cand), cand
    return None, None


def filter_nonce(rets, plan, extra=()):
    """Returns of this plan only (the key ends in .<nonce>); older ones are reported and ignored."""
    if not plan:
        return rets, []
    ok = {plan.get("nonce")} | set(extra)
    keep, stale = [], []
    for r in rets:
        (keep if str(r["k"]).rpartition(".")[2] in ok else stale).append(r)
    return keep, ["%s (%s)" % (Path(r["_file"]).name, r["k"]) for r in stale]


def collect(rets, field):
    """Per job ('p', 'v:Collection', 't', 'e', 'g'): n, items by index, modes, flags."""
    jobs = {}
    for ret in rets:
        for rec in ret.get("r") or []:
            j = rec.get("j")
            key = "v:%s" % rec.get("c") if j == "v" else j
            st = jobs.setdefault(key, {"j": j, "c": rec.get("c"), "n": 0, "items": {}, "m": None, "hp": None,
                                       "dup": 0, "none": False, "miss": []})
            st["n"] = max(st["n"], int(rec.get("n") or 0))
            if rec.get("m") is not None:
                st["m"] = rec["m"]
            if rec.get("hp") is not None:
                st["hp"] = rec["hp"]
            st["dup"] = max(st["dup"], int(rec.get("dup") or 0))
            st["none"] = st["none"] or bool(rec.get("none"))
            st["miss"] += [x for x in rec.get("miss") or [] if x not in st["miss"]]
            f = int(rec.get("f") or 0)
            if field == "x":
                items = rec["x"].split("\n") if rec.get("x") else []
            elif field == "z":
                z = rec.get("z") or ""
                items = [int(z[i:i + 2], 36) * 16 for i in range(0, len(z) - 1, 2)]
            else:
                items = list(rec.get("r") or [])
            for i, it in enumerate(items):
                st["items"][f + i] = it
    return jobs


def gaps_of(st):
    return [i for i in range(st["n"]) if i not in st["items"]]


WRAP = pretty_bytes({"k": "verify-01.abcd", "r": [], "next": [99, 9999]})


def header_cost(job, modes=None, extra=None):
    rec = {"j": job["j"], "n": 9999, "f": 9999, "e": 9999, "x": ""}
    if job.get("c") is not None:
        rec.update(c=job["c"], m=modes or ["Value"], hp=0)
    rec.update(extra or {})
    return pretty_bytes({"r": [rec]}) - pretty_bytes({"r": []}) + 4


def plan_pages(jobs, budget):
    """Pack [(job, header cost, [item costs])] into pages of [{**job, f, t}] under budget; a job is split by item
    index where needed. t None means 'to the end', so the last page of a job also picks up live extras."""
    pages, cur, size = [], [], WRAP
    for job, head, costs in jobs:
        if cur and size + head + (costs[0] if costs else 0) > budget:
            pages.append(cur)
            cur, size = [], WRAP
        size += head
        f = 0
        for i, c in enumerate(costs):
            if i > f and size + c > budget:
                cur.append(dict(job, f=f, t=i))
                pages.append(cur)
                cur, size, f = [], WRAP + head, i
            size += c
        cur.append(dict(job, f=f, t=None))
    if cur:
        pages.append(cur)
    return pages


def owed_jobs(chunk_jobs, ret):
    """The jobs a cut chunk still owes: the cut job from the item where it stopped, then every later job."""
    jobs = []
    for q in chunk_jobs:
        if q.get("j") == "V" and ret.get("cols") is not None:
            jobs += [{"j": "v", "c": c, "f": 0, "t": None} for c in ret["cols"]]
        else:
            jobs.append(dict(q))
    ji, i = ret["next"]
    if ji >= len(jobs):
        return []
    q = dict(jobs[ji])
    if q.get("names"):
        rec = next((r for r in ret.get("r") or [] if r.get("j") == q["j"] and r.get("c") == q.get("c")), None)
        miss = set((rec or {}).get("miss") or [])
        q["names"] = [n for n in q["names"] if n not in miss][i:]
        q["f"] = 0
    else:
        q["f"] = i
    return [q] + [dict(x) for x in jobs[ji + 1:]]


def continue_plan(out_dir, plan_name, prefix, tpl, data_key, extra_data):
    """Chunks for whatever a plan still owes: cut pages continue where they stopped (next)."""
    plan = C.load_json(out_dir / plan_name)
    paths = sorted(out_dir.glob(prefix + "-*.out.json"))
    rets, probs = read_returns(paths)
    rets, stale = filter_nonce(rets, plan, extra=(INVENTORY_NONCE,) if prefix == "dump" else ())
    by_key = {r["k"]: r for r in rets}
    not_run = [c["file"] for c in plan["chunks"] if c["key"] not in by_key]
    new = []
    for c in plan["chunks"]:
        r = by_key.get(c["key"])
        if r and r.get("next"):
            jobs = owed_jobs(c["jobs"], r)
            if jobs:
                new.append((jobs, bool(c.get("inv"))))
    n0 = max([int(re.match(r"%s-(\d+)" % prefix, c["file"]).group(1)) for c in plan["chunks"]] or [0])
    written = []
    for i, (jobs, inv) in enumerate(new):
        num = n0 + 1 + i
        key = "%s-%02d.%s" % (prefix, num, INVENTORY_NONCE if inv else plan["nonce"])
        data = dict(extra_data, k=key, b=RETURN_BUDGET, jobs=jobs)
        if prefix == "dump":
            data["inv"] = 1 if inv else 0
        code = render(tpl, "msay-design %s · continues a cut page · cw_figma.py %s --from" % (key, prefix), **{data_key: data})
        fname = "%s-%02d.js" % (prefix, num)
        (out_dir / fname).write_text(code, encoding="utf-8")
        plan["chunks"].append({"file": fname, "key": key, "jobs": jobs, "chars": len(code), "inv": 1 if inv else 0})
        written.append(fname)
    C.save_json(out_dir / plan_name, plan)
    return written, not_run, probs, stale


# ---------------------------------------------------------------------------------------------------------------
# verify and compare (BLUEPRINT 5 step 6)
# ---------------------------------------------------------------------------------------------------------------

def _line_cost(flag_len, name):
    return jbytes(json.dumps("x" * flag_len + " " + str(name).replace("\n", " "), ensure_ascii=False)) - 2 + 2


def verify_jobs(model):
    pages_doc = C.load_json(C.PAGES_FILE)
    jobs = [({"j": "p"}, header_cost({"j": "p"}), [_line_cost(8, p["name"]) for p in pages_doc["pages"]])]
    for c in model["collections"]:
        job = {"j": "v", "c": c["name"]}
        jobs.append((job, header_cost(job, c["modes"], {"hp": 0, "dup": 2}),
                     [_line_cost(7, v["name"]) for v in c["variables"]]))
    for kind, j, _, _ in STYLE_KINDS:
        jobs.append(({"j": j}, header_cost({"j": j}), [_line_cost(7, s["name"]) for s in model.get(kind) or []]))
    return jobs


def cmd_verify(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.from_dir:
        written, not_run, probs, stale = continue_plan(Path(args.from_dir), "verify-plan.json", "verify", "verify.js", "V", {})
        lines = ["verify --from: %d new chunk(s): %s" % (len(written), _clip(written) or "none")]
        if not_run:
            lines.append("not run yet (run these first): " + _clip(not_run))
        lines += ["unreadable: " + p for p in probs[:5]]
        if stale:
            lines.append("ignored %d return(s) of an older plan" % len(stale))
        print("\n".join(lines))
        return 0 if not probs else 1
    model = C.load_model(args.model, validate=True, strict=False)
    pages = plan_pages(verify_jobs(model), PLAN_BUDGET)
    nonce = run_nonce(pages, out / "verify-plan.json")
    gone = _clean(out, r"verify-\d\d\.js")
    # A new round: the returns and reports of the last one no longer describe the file (D18).
    forgot = _forget(out, r"verify-\d\d\.out\.json|verify-report\.json|dump-names\.txt")
    if Path(args.model).resolve().parent != out.resolve():
        forgot += _forget(Path(args.model).resolve().parent, r"verify-report\.json|dump-names\.txt")
    plan = {"format": "msay-verify/1", "nonce": nonce, "model": str(args.model), "skillNames": SKILL_NAMES,
            "chunks": []}
    for i, jobs in enumerate(pages):
        key = "verify-%02d.%s" % (i + 1, nonce)
        what = "; ".join("%s%s %s" % (q["j"], ":" + q["c"] if q.get("c") else "", "%d-%s" % (q["f"], "end" if q["t"] is None else q["t"])) for q in jobs)
        code = render("verify.js", "msay-design %s · read-only hash read-back (%s) · cw_figma.py verify" % (key, what),
                      V={"k": key, "b": RETURN_BUDGET, "jobs": jobs})
        if len(code) > CHUNK_LIMIT:
            raise CwError("verify chunk %s is too large (%d)" % (key, len(code)))
        fname = "verify-%02d.js" % (i + 1)
        (out / fname).write_text(code, encoding="utf-8")
        plan["chunks"].append({"file": fname, "key": key, "jobs": jobs, "chars": len(code),
                               "description": "msay-design verify %d/%d: read-only hashes (%s)" % (i + 1, len(pages), what)})
    C.save_json(out / "verify-plan.json", plan)
    print("verify: %d read-only chunk(s) in %s (plan %s, %d chars each at most)%s%s\n"
          "next: run each with use_figma, save each return as %s/verify-NN.out.json, then:\n"
          "  cw_figma.py compare %s %s/verify-*.out.json --out <dir>/figma-model.json" % (
              len(pages), out, nonce, max(c["chars"] for c in plan["chunks"]),
              "; removed %d old chunks" % gone if gone else "",
              "; removed %d return(s) and report(s) of the last round" % forgot if forgot else "", out, args.model, out))
    return 0


def _diff(rep, label, prefix, expected, order, live, house=None):
    """Hash comparison of one job: matches, mismatches, missing and extra items, duplicates and order.
    house(name): whether an item the model lacks has a house name. Extras with a house name go to 'extra' (they can
    be taken in with dump --names and ingest --partial); the rest are the designer's own items, listed under
    'designer' and never taken into the model or the CSS (SKILL.md ground rule 3)."""
    seen = {}
    for _, h, name in live:
        if name in seen:
            if name in expected or house is None or house(name):
                rep["errors"].append("%s%s appears twice in Figma" % (prefix, name))
            continue
        seen[name] = h
    ok = 0
    for name in order:
        if name not in seen:
            rep["missing"].append(prefix + name)
        elif seen[name] != expected[name]:
            rep["mismatch"].append(prefix + name)
        else:
            ok += 1
    for n in seen:
        if n not in expected:
            rep["extra" if house is None or house(n) else "designer"].append(prefix + n)
    live_order = [n for _, _, n in live if n in expected]
    want = [n for n in order if n in seen]
    if live_order != want:
        k = next(i for i, (a, b) in enumerate(zip(live_order, want)) if a != b)
        rep["warnings"].append("%s: the Figma order differs from the model at %s (LESSON L1: variables cannot be "
                               "reordered by the API; styles can be moved in the panel)" % (label, live_order[k]))
    rep["jobs"][label] = [ok, len(order)]


def _check_pages(rep, st, pages_doc):
    house = pages_doc["pages"]
    if st is None:
        rep["gaps"].append("pages: not verified")
        return
    g = gaps_of(st)
    if g:
        rep["gaps"].append("pages: items %s not read" % _ranges(g))
    live = []
    for i in sorted(st["items"]):
        flag, _, name = st["items"][i].partition(" ")
        live.append((flag, name))
    names = [n for _, n in live]
    matched, used = [None] * len(house), set()
    for hi, p in enumerate(house):
        if p.get("separator"):
            continue
        idx = next((i for i, n in enumerate(names) if n == p["name"] and i not in used), None)
        if idx is None:
            rep["missing"].append("page:" + p["name"])
        else:
            matched[hi] = idx
            used.add(idx)
    seq = [m for m in matched if m is not None]
    if seq != sorted(seq):
        rep["errors"].append("the house pages are out of order in Figma (D1)")
    canvas = pages_doc.get("canvas", "#111111").lstrip("#").upper() + "FF"
    anchored = bool(seq)   # a house page by name: without one every --- in the file is the designer's (as in pages.js)
    for hi, p in enumerate(house):
        if not p.get("separator"):
            continue
        lo = max([matched[j] for j in range(hi) if matched[j] is not None], default=-1)
        up = min([matched[j] for j in range(hi + 1, len(house)) if matched[j] is not None], default=len(names))
        # Of several --- between the same neighbours the one with the canvas is the house divider (as in pages.js).
        cands = [i for i in range(lo + 1, up) if names[i] == p["name"] and i not in used]
        idx = next((i for i in cands if live[i][0] == canvas), cands[0] if cands else None) if anchored else None
        if idx is None:
            before = next((house[j]["name"] for j in range(hi - 1, -1, -1) if not house[j].get("separator")), "the start")
            rep["missing"].append("page:%s after %s" % (p["name"], before))
        else:
            matched[hi] = idx
            used.add(idx)
    # Every house page carries the canvas, the --- dividers included (D1; a divider keeps a background, DECISIONS
    # deviation 45). The designer's own pages keep theirs (pages.js, ground rule 3).
    if any(f == "d" for f, _ in live):
        rep["errors"].append("the page lines come from a verify chunk of an older version of the skill (a divider "
                             "reads 'd' instead of its canvas): write the verify chunks again with cw_figma.py verify "
                             "and run them")
    else:
        bad = ["%s (%s)" % (n, "#" + f[:6] if len(f) == 8 and f.endswith("FF") else f)
               for i, (f, n) in enumerate(live) if i in used and f != canvas]
        if bad:
            rep["errors"].append("canvas is not #%s on %d house page(s): %s. Run 01-pages.js again: it recolours "
                                 "only the house pages, the --- dividers included (a file built before the dividers "
                                 "were coloured shows its dividers here)" % (canvas[:6], len(bad), _clip(bad, 6)))
    rep["jobs"]["pages"] = [sum(1 for m in matched if m is not None), len(house)]
    extra = len(live) - len(used)
    if extra:
        rep["notes"].append("%d page(s) of the designer kept as they are" % extra)


def compare(model, rets):
    """The comparison report of verify returns against the model."""
    rep = {"ok": False, "mismatch": [], "missing": [], "extra": [], "designer": [], "gaps": [], "errors": [],
           "warnings": [], "notes": [], "jobs": {}}
    jobs = collect(rets, "x")
    _check_pages(rep, jobs.get("p"), C.load_json(C.PAGES_FILE))
    for coll in model["collections"]:
        name = coll["name"]
        st = jobs.get("v:" + name)
        if st is None:
            rep["gaps"].append("%s: not verified (no return)" % name)
            continue
        if st["none"]:
            rep["errors"].append("collection %s does not exist in Figma" % name)
            rep["missing"] += ["%s:%s" % (name, v["name"]) for v in coll["variables"]]
            rep["jobs"][name] = [0, len(coll["variables"])]
            continue
        if st["dup"]:
            rep["errors"].append("the file has %d collections named %s" % (st["dup"], name))
        if st["m"] != coll["modes"]:
            rep["errors"].append("%s modes in Figma: %s; the model: %s" % (name, "/".join(st["m"] or []), "/".join(coll["modes"])))
        if bool(st["hp"]) != bool(coll.get("hiddenFromPublishing", False)):
            rep["mismatch"].append("%s:(hiddenFromPublishing)" % name)
        g = gaps_of(st)
        if g:
            rep["gaps"].append("%s: items %s not read" % (name, _ranges(g)))
        live = [(i,) + tuple(st["items"][i].partition(" ")[::2]) for i in sorted(st["items"])]
        expected = {v["name"]: b36(canon_var(v, coll)) for v in coll["variables"]}
        _diff(rep, name, name + ":", expected, [v["name"] for v in coll["variables"]], live,
              house=lambda n, role=coll["role"]: C.is_house_name(role, n))
    for kind, j, canon, label in STYLE_KINDS:
        styles = model.get(kind) or []
        st = jobs.get(j)
        if st is None:
            if styles:
                rep["gaps"].append("%s styles: not verified (no return)" % label)
            continue
        g = gaps_of(st)
        if g:
            rep["gaps"].append("%s styles: items %s not read" % (label, _ranges(g)))
        live = [(i,) + tuple(st["items"][i].partition(" ")[::2]) for i in sorted(st["items"])]
        _diff(rep, label, "", {s["name"]: b36(canon(s)) for s in styles}, [s["name"] for s in styles], live,
              house=lambda n, kind=label: C.is_house_style(kind, n))
    cut = [r["k"] for r in rets if r.get("next")]
    if rep["gaps"] and cut:
        rep["gaps"].append("cut by the size budget: %s; run cw_figma.py verify --from <dir> and the new chunks" % ", ".join(cut))
    rep["ok"] = not (rep["mismatch"] or rep["missing"] or rep["gaps"] or rep["errors"])
    return rep


def cmd_compare(args):
    model = C.load_model(args.model, validate=True, strict=False)
    plan, _ = find_plan(args.returns, "verify-plan.json", args.plan)
    rets, probs = read_returns(args.returns)
    rets, stale = filter_nonce(rets, plan)
    if not rets:
        if Path(args.out).is_file():
            Path(args.out).unlink()       # D18: an earlier figma-model.json no longer stands once a new round began
        raise CwError("no readable verify return of this plan among %d file(s)%s" % (
            len(args.returns), (": " + probs[0]) if probs else (": %d belong to an older plan; run the chunks of "
                                                                 "the current verify-plan.json" % len(stale)
                                                                 if stale else "")))
    rep = compare(model, rets)
    if plan:
        got = {r["k"] for r in rets}
        not_run = [c["file"] for c in plan["chunks"] if c["key"] not in got]
        if not_run:
            rep["gaps"].append("no return saved for: " + _clip(not_run))
            rep["ok"] = False
    rep["unreadable"] = probs
    if probs:
        rep["ok"] = False
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    C.save_json(out.with_name("verify-report.json"), rep)
    names_file = out.with_name("dump-names.txt")
    dumpable = [n for n in rep["mismatch"] + rep["extra"] if not n.startswith("page") and "(" not in n]
    if dumpable:
        names_file.write_text("\n".join(dumpable) + "\n", encoding="utf-8")
    elif names_file.exists():
        names_file.unlink()
    summary = " · ".join("%s %d/%d" % (k, v[0], v[1]) for k, v in rep["jobs"].items())
    lines = ["compare: %d return(s)%s; %s" % (len(rets), " (plan %s)" % plan["nonce"] if plan else "", summary)]
    lim = 40 if args.verbose else 12
    for key in ("mismatch", "missing", "extra", "gaps", "errors", "warnings", "notes", "unreadable"):
        if rep.get(key):
            lines.append("%s (%d): %s" % (key, len(rep[key]), _clip(rep[key], lim)))
    if rep.get("designer"):
        lines.append("designer items (%d), kept in Figma and never taken into the model or the CSS: %s"
                     % (len(rep["designer"]), _clip(rep["designer"], lim)))
    if stale:
        lines.append("ignored %d return(s) of an older plan: %s" % (len(stale), _clip(stale, 4)))
    if rep["ok"]:
        m = copy.deepcopy(model)
        m["source"] = "figma-verified"     # D18: the CSS may now be generated from this model
        if args.file_key:
            m["project"]["figmaFileKey"] = args.file_key
        C.save_model(out, m, validate=True, strict=False)
        lines.append("OK: every item matches Figma; wrote %s (source figma-verified)" % out)
        if rep["extra"]:
            lines.append("note: the extra items live only in Figma and are not in the CSS; to take them in: dump "
                         "--names @%s, ingest --partial, verify again" % names_file)
    else:
        if out.exists():
            out.unlink()
            lines.append("removed the outdated %s: it no longer matches Figma (D18)" % out.name)
        if dumpable:
            lines.append("next: cw_figma.py dump --names @%s --model %s --out <build dir>; then either fix Figma (run "
                         "the build chunk again) or take Figma's version: ingest --partial --drop-missing %s; then "
                         "verify again" % (names_file, args.model, out.with_name("verify-report.json")))
        lines.append("FAILED: details in %s" % out.with_name("verify-report.json"))
    print("\n".join(lines)[:3900 if not args.verbose else 100000])
    return 0 if rep["ok"] else 1


# ---------------------------------------------------------------------------------------------------------------
# dump and ingest
# ---------------------------------------------------------------------------------------------------------------

def _read_names(values):
    names = []
    for v in values or []:
        if v.startswith("@"):
            names += [x.strip() for x in Path(v[1:]).read_text(encoding="utf-8").splitlines() if x.strip()]
        else:
            names += [x.strip() for x in v.split(",") if x.strip()]
    return list(dict.fromkeys(names))


def classify_names(names, model):
    """[(job, [names])]: 'Collection:name' is a variable, anything else a style (kind from the model, else from
    the name: Shadow/ effect, Grid/ grid, otherwise text)."""
    kinds, colls = {}, set(SHORT)
    if model:
        colls |= {c["name"] for c in model["collections"]}
        for kind, j, _, _ in STYLE_KINDS:
            for s in model.get(kind) or []:
                kinds[s["name"]] = j
    groups = {}
    for n in names:
        coll, sep, rest = n.partition(":")
        if sep and coll in colls and rest:
            key, job, item = "v:" + coll, {"j": "v", "c": coll}, rest
        else:
            j = kinds.get(n) or ("e" if n.startswith("Shadow/") else "g" if n.startswith("Grid/") else "t")
            key, job, item = j, {"j": j}, n
        groups.setdefault(key, (job, []))[1].append(item)
    return list(groups.values())


def _model_item(model, job, name):
    if not model:
        return None
    if job["j"] == "v":
        c = next((c for c in model["collections"] if c["name"] == job["c"]), None)
        return next((v for v in (c or {}).get("variables", []) if v["name"] == name), None)
    kind = {"t": "textStyles", "e": "effectStyles", "g": "gridStyles"}[job["j"]]
    return next((s for s in model.get(kind) or [] if s["name"] == name), None)


def _est_cost(item):
    """A conservative size of one dump record in a return: the model item written as a JSON string."""
    if item is None:
        return 900
    return jbytes(json.dumps(json.dumps(item, ensure_ascii=False, separators=(",", ":")), ensure_ascii=False)) + 10


def _write_dump(out, pages, nonce, inv=0, first=1, what="records"):
    plan_chunks = []
    for i, jobs in enumerate(pages):
        num = first + i
        key = "dump-%02d.%s" % (num, INVENTORY_NONCE if inv else nonce)
        code = render("dump.js", "msay-design %s · read-only %s · cw_figma.py dump" % (key, what),
                      D={"k": key, "b": RETURN_BUDGET, "inv": inv, "jobs": jobs})
        if len(code) > CHUNK_LIMIT:
            raise CwError("dump chunk %s is too large (%d)" % (key, len(code)))
        fname = "dump-%02d.js" % num
        (out / fname).write_text(code, encoding="utf-8")
        plan_chunks.append({"file": fname, "key": key, "jobs": jobs, "chars": len(code), "inv": inv})
    return plan_chunks


def cmd_dump(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.from_dir:
        written, not_run, probs, stale = continue_plan(Path(args.from_dir), "dump-plan.json", "dump", "dump.js", "D", {})
        lines = ["dump --from: %d new chunk(s): %s" % (len(written), _clip(written) or "none")]
        if not_run:
            lines.append("not run yet (run these first): " + _clip(not_run))
        lines += ["unreadable: " + p for p in probs[:5]]
        print("\n".join(lines))
        return 0 if not probs else 1
    model = C.load_model(args.model, validate=False) if args.model else None
    if args.names:
        names = _read_names(args.names)
        if not names:
            raise CwError("--names lists no names")
        groups = classify_names(names, model)
        jobs = []
        for job, items in groups:
            head = header_cost(job, ["Desktop", "Tablet", "Mobile"], {"r": []})
            jobs.append((job, head, items, [_est_cost(_model_item(model, job, n)) for n in items]))
        pages, cur, size = [], [], WRAP
        for job, head, items, costs in jobs:
            if cur and size + head + costs[0] > PLAN_BUDGET:
                pages.append(cur)
                cur, size = [], WRAP
            size += head
            part = []
            for n, c in zip(items, costs):
                if part and size + c > PLAN_BUDGET:
                    cur.append(dict(job, names=part))
                    pages.append(cur)
                    cur, size, part = [], WRAP + head, []
                part.append(n)
                size += c
            cur.append(dict(job, names=part))
        if cur:
            pages.append(cur)
        nonce = run_nonce(pages, out / "dump-plan.json")
        _clean(out, r"dump-\d\d\.js")
        _forget(out, r"dump-\d\d\.out\.json")      # returns of an earlier dump never mix into this one
        chunks = _write_dump(out, pages, nonce, what="records of %d named item(s)" % len(names))
        C.save_json(out / "dump-plan.json", {"format": "msay-dump/1", "mode": "names", "nonce": nonce,
                                             "chunks": chunks})
        print("dump: %d read-only chunk(s) for %d name(s) in %s (plan %s)\n"
              "next: run each, save each return as %s/dump-NN.out.json; read the records, or merge them with\n"
              "  cw_figma.py ingest %s/dump-*.out.json --model <model.json> --out <model.json> --partial"
              % (len(chunks), len(names), out, nonce, out, out))
        return 0
    if not args.all:
        raise CwError("give --names, --all or --from")
    if not args.inventory:
        _clean(out, r"dump-\d\d\.js")
        _forget(out, r"dump-\d\d\.out\.json")
        jobs = [{"j": "V"}, {"j": "t", "f": 0, "t": None}, {"j": "e", "f": 0, "t": None}, {"j": "g", "f": 0, "t": None}]
        chunks = _write_dump(out, [jobs], INVENTORY_NONCE, inv=1, first=0, what="inventory (sizes only)")
        C.save_json(out / "dump-plan.json", {"format": "msay-dump/1", "mode": "all", "stage": "inventory",
                                             "nonce": INVENTORY_NONCE, "chunks": chunks})
        print("dump --all, step 1: %s/dump-00.js is the inventory (read-only). Run it, save the return as "
              "%s/dump-00.out.json, then:\n  cw_figma.py dump --all --inventory %s/dump-00.out.json --out %s"
              % (out, out, out, out))
        return 0
    rets, probs = read_returns(args.inventory)
    if probs:
        raise CwError("; ".join(probs[:3]))
    cut = [r for r in rets if r.get("next")]
    if cut:
        raise CwError("the inventory was cut by the size budget: run cw_figma.py dump --from %s, run the new chunk, "
                      "then pass every inventory return to --inventory" % out)
    cols = next((r["cols"] for r in rets if r.get("cols") is not None), None)
    inv = collect(rets, "z")
    if cols is None:
        cols = [st["c"] for st in inv.values() if st["j"] == "v"]
    order = ["v:" + c for c in cols] + ["t", "e", "g"]
    jobs, expected = [], {}
    for key in order:
        st = inv.get(key)
        if st is None:
            continue
        g = gaps_of(st)
        if g:
            raise CwError("the inventory misses %s items %s: run dump --from %s first" % (key, _ranges(g), out))
        job = {"j": st["j"], "c": st["c"]} if st["j"] == "v" else {"j": st["j"]}
        costs = [st["items"][i] for i in range(st["n"])]
        jobs.append((job, header_cost(job, st["m"], {"r": [], "dup": 2}), costs))
        expected[key] = {"n": st["n"], "m": st["m"], "hp": st["hp"], "dup": st["dup"]}
    pages = plan_pages(jobs, EXACT_BUDGET)
    nonce = run_nonce(pages, out / "dump-plan.json")
    _clean(out, r"dump-(?!00)\d\d\.js")
    _forget(out, r"dump-\d\d\.out\.json", keep=args.inventory)     # keep only the inventory return(s)
    chunks = _write_dump(out, pages, nonce, first=1, what="full records")
    C.save_json(out / "dump-plan.json", {"format": "msay-dump/1", "mode": "all", "stage": "pages",
                                         "nonce": nonce, "inventory": {"cols": cols, "jobs": expected},
                                         "chunks": chunks})
    total = sum(e["n"] for e in expected.values())
    print("dump --all, step 2: %d read-only chunk(s) for %d item(s) in %s (plan %s)\n"
          "next: run each, save each return as %s/dump-NN.out.json, then:\n"
          "  cw_figma.py ingest %s/dump-*.out.json --model <model.json> --out <figma-model.json>"
          % (len(chunks), total, out, nonce, out, out))
    return 0


def dec_value(x, t):
    if isinstance(x, str) and x.startswith("@"):
        return x[1:] if x.startswith("@@") else {"alias": x[1:]}
    if t == "COLOR" and isinstance(x, list):
        return C.normalise_numbers({"r": x[0], "g": x[1], "b": x[2], "a": x[3]})
    return C.normalise_numbers(x)


def decode_record(rec, modes=None):
    """A dump record (a JSON string) -> (kind, model item)."""
    r = json.loads(rec) if isinstance(rec, str) else rec
    k = r[0]
    if k == "big":
        raise CwError("%s is too big to dump in one page (%d bytes)" % (r[1], r[2]))
    if k == "v":
        if modes is None or len(modes) != len(r[7]):
            raise CwError("variable %s: the record has %d values for modes %s" % (r[1], len(r[7]), modes))
        v = {"name": r[1], "type": r[2], "web": r[3], "scopes": [s for s in r[4].split(",") if s],
             "description": r[6], "values": {m: dec_value(x, r[2]) for m, x in zip(modes, r[7])}}
        if r[5]:
            v["hidden"] = True
        return "v", v
    if k == "t":
        s = {"name": r[1], "fontFamily": r[2], "fontStyle": r[3], "fontSize": r[4],
             "lineHeight": {"unit": "AUTO"} if r[5] == "AUTO" else {"unit": r[5][0], "value": r[5][1]},
             "letterSpacing": {"unit": r[6][0], "value": r[6][1]}, "textCase": r[7], "textDecoration": r[8]}
        if r[9]:
            s["paragraphSpacing"] = r[9]
        if r[10]:
            s["paragraphIndent"] = r[10]
        if r[11] and r[11] != "NONE":
            s["leadingTrim"] = r[11]
        s["bound"] = dict(r[12])
        s["description"] = r[13]
        return "t", C.normalise_numbers(s)
    if k == "e":
        layers = []
        for a in r[3]:
            if a[0] in ("DROP_SHADOW", "INNER_SHADOW"):
                e = {"type": a[0], "visible": bool(a[1]), "x": a[2], "y": a[3], "blur": a[4], "spread": a[5],
                     "color": dec_value(a[6], "COLOR")}
                if a[7]:
                    e["boundColor"] = a[7]
                if a[8] and a[8] != "NORMAL":
                    e["blendMode"] = a[8]
            else:
                e = {"type": a[0], "visible": bool(a[1]), "x": 0, "y": 0, "blur": a[2], "spread": 0,
                     "color": {"r": 0, "g": 0, "b": 0, "a": 0}}
            layers.append(e)
        return "e", C.normalise_numbers({"name": r[1], "layers": layers, "description": r[2]})
    if k == "g":
        grids = []
        for a in r[3]:
            g = {"pattern": a[0], "visible": bool(a[1])}
            if a[2] is not None:
                g["color"] = dec_value(a[2], "COLOR")
            for key, val in (("alignment", a[3]), ("gutterSize", a[4]), ("count", a[5]), ("offset", a[6]),
                             ("sectionSize", a[7])):
                if val is None or (key == "count" and val == -1):
                    continue
                if (key == "sectionSize" and a[3] == "STRETCH") or (key == "offset" and a[3] == "CENTER"):
                    continue
                if a[0] == "GRID" and key in ("alignment", "gutterSize", "count", "offset"):
                    continue
                g[key] = val
            if a[8]:
                g["boundVariables"] = dict(a[8])
            grids.append(g)
        return "g", C.normalise_numbers({"name": r[1], "layoutGrids": grids, "description": r[2]})
    raise CwError("unknown dump record kind %r" % k)


_CARRY = ("cssUnit", "css")    # code-only fields Figma does not hold: kept from the base model


def _carry(v, base_var):
    for f in _CARRY:
        if base_var and f in base_var:
            v[f] = copy.deepcopy(base_var[f])
    return v


def drop_items(m, names):
    """Remove 'Collection:name' variables and named styles from a model; returns how many went."""
    gone = 0
    for n in names:
        coll, sep, rest = n.partition(":")
        c = next((c for c in m["collections"] if c["name"] == coll), None) if sep else None
        lists = [c["variables"]] if c is not None else [m.get(k) or [] for k, _, _, _ in STYLE_KINDS]
        key = rest if c is not None else n
        for lst in lists:
            pos = next((i for i, x in enumerate(lst) if x["name"] == key), None)
            if pos is not None:
                del lst[pos]
                gone += 1
                break
    return gone


_KIND_LABEL = {"t": "text", "e": "effect", "g": "grid"}


def _is_house_item(kind, item, coll=None):
    """Whether a dumped item has a house name (cw_common.is_house_name / is_house_style); the designer's own items
    stay in Figma and out of the model and the CSS (SKILL.md ground rule 3)."""
    if kind == "v":
        return C.is_house_name(C.ROLE_OF.get(coll), item["name"])
    return C.is_house_style(_KIND_LABEL[kind], item["name"])


def ingest(rets, plan, base, partial=False, drop=()):
    """(model, problems, notes) from dump returns. partial: merge the records into base (replace by name, append new
    ones) and remove the names in drop (items Figma no longer has). Items without a house name are the designer's:
    they are skipped with a note, in both modes."""
    jobs = collect(rets, "r")
    probs, notes, skipped = [], [], []
    base_vars = {(c["name"], v["name"]): v for c in base["collections"] for v in c["variables"]}
    if partial:
        m = copy.deepcopy(base)
        m["source"] = "spec"
        if drop:
            notes.append("removed %d item(s) Figma no longer has" % drop_items(m, drop))
        count = 0
        for key, st in jobs.items():
            if st["miss"]:
                notes.append("not in Figma: " + _clip(("%s:%s" % (st["c"], n) if st["c"] else n) for n in st["miss"]))
            for i in sorted(st["items"]):
                try:
                    kind, item = decode_record(st["items"][i], st["m"])
                except (CwError, ValueError, IndexError, TypeError) as e:
                    probs.append(str(e))
                    continue
                if not _is_house_item(kind, item, st["c"]):
                    skipped.append("%s:%s" % (st["c"], item["name"]) if kind == "v" else item["name"])
                    continue
                count += 1
                if kind == "v":
                    coll = next((c for c in m["collections"] if c["name"] == st["c"]), None)
                    if coll is None:
                        probs.append("collection %s is not in the base model" % st["c"])
                        continue
                    if coll["modes"] != st["m"]:
                        probs.append("%s modes differ: Figma %s, model %s" % (st["c"], st["m"], coll["modes"]))
                        continue
                    _carry(item, base_vars.get((st["c"], item["name"])))
                    lst = coll["variables"]
                else:
                    lst = m.setdefault({"t": "textStyles", "e": "effectStyles", "g": "gridStyles"}[kind], [])
                pos = next((j for j, x in enumerate(lst) if x["name"] == item["name"]), None)
                if pos is None:
                    lst.append(item)
                else:
                    lst[pos] = item
        if skipped:
            notes.append("designer items kept in Figma, not taken in: " + _clip(skipped))
        notes.append("merged %d record(s); source is spec until verify confirms the file" % count)
        return m, probs, notes
    if not plan or plan.get("mode") != "all" or "inventory" not in plan:
        raise CwError("a full ingest needs the dump-plan.json of dump --all step 2 (or use --partial)")
    inv = plan["inventory"]
    collections = []
    for cname in inv["cols"]:
        key = "v:" + cname
        st = jobs.get(key) or {"n": 0, "items": {}, "m": inv["jobs"].get(key, {}).get("m"), "hp": None, "dup": 0}
        st["n"] = max(st["n"], inv["jobs"].get(key, {}).get("n", 0))
        if cname not in C.ROLE_OF:
            notes.append("collection %s is not a house collection: left out of the model (%d variables)" % (cname, st["n"]))
            continue
        if st.get("dup"):
            probs.append("the file has %d collections named %s; only the first was read" % (st["dup"], cname))
        g = gaps_of(st)
        if g:
            probs.append("%s: items %s not dumped" % (cname, _ranges(g)))
        vs = []
        for i in sorted(st["items"]):
            try:
                _, v = decode_record(st["items"][i], st["m"])
            except (CwError, ValueError, IndexError, TypeError) as e:
                probs.append("%s: %s" % (cname, e))
                continue
            if not _is_house_item("v", v, cname):
                skipped.append("%s:%s" % (cname, v["name"]))
                continue
            vs.append(_carry(v, base_vars.get((cname, v["name"]))))
        hp = st["hp"] if st["hp"] is not None else inv["jobs"].get(key, {}).get("hp")
        collections.append({"name": cname, "role": C.ROLE_OF[cname], "modes": st["m"],
                            "hiddenFromPublishing": bool(hp), "variables": vs})
    styles = {}
    for kind, j, _, label in STYLE_KINDS:
        st = jobs.get(j) or {"n": 0, "items": {}}
        st["n"] = max(st["n"], inv["jobs"].get(j, {}).get("n", 0))
        g = gaps_of(st)
        if g:
            probs.append("%s styles: items %s not dumped" % (label, _ranges(g)))
        styles[kind] = []
        for i in sorted(st["items"]):
            try:
                item = decode_record(st["items"][i])[1]
            except (CwError, ValueError, IndexError, TypeError) as e:
                probs.append("%s styles: %s" % (label, e))
                continue
            if not _is_house_item(j, item):
                skipped.append(item["name"])
                continue
            styles[kind].append(item)
    meta = copy.deepcopy(base.get("meta") or {})
    meta["ingest"] = {"from": "figma dump", "plan": plan.get("nonce"), "returns": len(rets)}
    m = {"format": C.MODEL_FORMAT, "source": "figma", "project": copy.deepcopy(base["project"]),
         "fonts": copy.deepcopy(base.get("fonts") or []), "collections": collections,
         "textStyles": styles["textStyles"], "effectStyles": styles["effectStyles"],
         "gridStyles": styles["gridStyles"], "codegen": copy.deepcopy(base["codegen"]), "meta": meta}
    if skipped:
        notes.append("designer items kept in Figma, not taken in: " + _clip(skipped))
    fams = {f.get("family") for f in m["fonts"]} | {f.get("standIn") for f in m["fonts"]}
    odd = sorted({s["fontFamily"] for s in m["textStyles"]} - fams)
    if odd:
        notes.append("text styles use families the model's fonts do not list: %s" % ", ".join(odd))
    cut = [r["k"] for r in rets if r.get("next")]
    if cut and any("not dumped" in p for p in probs):
        probs.append("cut by the size budget: %s; run cw_figma.py dump --from <dir> and the new chunks" % ", ".join(cut))
    return m, probs, notes


def cmd_ingest(args):
    base = C.load_model(args.model, validate=False)
    plan, _ = find_plan(args.returns, "dump-plan.json", args.plan)
    rets, probs = read_returns(args.returns)
    inv = [r for r in rets if str(r["k"]).endswith("." + INVENTORY_NONCE)]
    rets = [r for r in rets if r not in inv]     # the inventory holds sizes only, no records
    rets, stale = filter_nonce(rets, plan)
    if not rets and inv:
        raise CwError("only the inventory return was given: run cw_figma.py dump --all --inventory %s --out <build "
                      "dir>, run the chunks it writes, save their returns, then ingest them" % inv[0]["_file"])
    if not rets:
        raise CwError("no readable dump return among %d file(s)%s" % (len(args.returns), (": " + probs[0]) if probs else ""))
    drop = []
    if args.drop_missing:
        if not args.partial:
            raise CwError("--drop-missing goes with --partial")
        rep = C.load_json(args.drop_missing)
        drop = [n for n in rep.get("missing") or [] if not n.startswith("page:")]
    m, problems, notes = ingest(rets, plan, base, partial=args.partial, drop=drop)
    problems = probs + problems
    # A model that does not validate is never written, merged or not and even with --force: it would overwrite
    # model.json with a file that build, verify and the CSS refuse.
    invalid = ["model: " + e for e in C.validate_model(m, strict=False)]
    lines = ["ingest: %d return(s) -> %s (source %s): %d collections, %d variables, %d text, %d effect, %d grid styles" % (
        len(rets), args.out, m["source"], len(m["collections"]), sum(len(c["variables"]) for c in m["collections"]),
        len(m.get("textStyles") or []), len(m.get("effectStyles") or []), len(m.get("gridStyles") or []))]
    if stale:
        lines.append("ignored %d return(s) of an older plan" % len(stale))
    lines += ["note: " + n for n in notes[:8]]
    if invalid or (problems and not args.force):
        bad = invalid + problems
        lines.append("FAILED (%d problem(s)), nothing written: %s" % (len(bad), _clip(bad, 8)))
        print("\n".join(lines)[:3900])
        return 1
    if problems:
        m["source"] = "spec"      # D18: an incomplete or invalid read-back is never a CSS source
        lines.append("%d problem(s), written anyway (--force) with source spec: %s" % (len(problems), _clip(problems, 6)))
    C.save_model(args.out, m, validate=False)
    lines.append("wrote %s" % args.out)
    if args.partial:
        # Defect 9: Figma's values came in with Figma's old descriptions; refresh rewrites their value statements.
        lines.append("next: cw_figma.py refresh %s (rewrites the value statements of the descriptions from the new "
                     "values), then build and send the chunks it names, then verify and compare" % args.out)
    print("\n".join(lines)[:3900])
    return 1 if problems else 0


# ---------------------------------------------------------------------------------------------------------------
# refresh (defect 9; SKILL.md 'Later: sync'; figma-build.md 8)
# ---------------------------------------------------------------------------------------------------------------

# The build step labels that own each collection or style kind (build_chunks, figma-build.md 4).
OWNING_STEPS = {"Primitives": "primitives", "Theme": "theme", "Responsive": "responsive", "Component": "component",
                "text styles": "text-styles"}


def cmd_refresh(args):
    import cw_check
    m = C.load_model(args.model, validate=False)
    invalid = C.validate_model(m, strict=False)
    if invalid:
        raise CwError("%s does not validate: %s" % (args.model, _clip(invalid, 3)))
    m2, changes, notes = cw_check.refresh_model(m)
    out = args.out or args.model
    if changes or str(out) != str(args.model):
        C.save_model(out, m2, validate=False)
    by = {}
    for coll, name in changes:
        by.setdefault(coll, []).append(name)
    lines = ["refresh: %d description(s) rewritten from the values%s" % (
        len(changes), (", wrote %s" % out) if (changes or str(out) != str(args.model)) else ", nothing to change")]
    lines += ["  %s (%d): %s" % (k, len(v), _clip(v, 6)) for k, v in by.items()]
    lines += ["note: " + n for n in notes[:6]]
    res = cw_check.run_checks(m2, only=["K-06", "K-07"])
    left = ["%s %s: %s" % (f["check"], f["item"], f["message"]) for r in res["checks"] for f in r["findings"]
            if f["severity"] == "error"]
    if by:
        steps = [OWNING_STEPS[k] for k in OWNING_STEPS if k in by]
        lines.append("next: cw_figma.py build %s --out build/, then send only the build chunks whose names hold %s "
                     "(build-plan.json), then verify and compare" % (out, " or ".join(steps)))
    if left:
        lines.append("%d statement(s) refresh cannot rewrite (K-06/K-07); show them to the designer: %s" % (
            len(left), _clip(left, 4)))
    print("\n".join(lines)[:3900])
    return 1 if left else 0


# ---------------------------------------------------------------------------------------------------------------
# probe and probe-read (BLUEPRINT 5 step 0; D17, D29)
# ---------------------------------------------------------------------------------------------------------------

def prune_chunk(model, names, extra):
    """(code, data) of prune.js: the chunk that removes the named leftovers. names must all be among extra, the
    extra items of the last compare: house-named variables and styles that Figma has and the model lacks (what an
    earlier build of this foundation left behind when the model lost them). Anything else is refused: the model's
    own items are never removed, and neither are the designer's (SKILL.md ground rule 3)."""
    names = list(dict.fromkeys(names))
    if not names:
        raise CwError("prune needs --names: the leftovers the designer agreed to remove (compare lists them as extra)")
    unknown = [n for n in names if n not in set(extra)]
    if unknown:
        raise CwError("not among the extra items of the last compare, so not removed: %s. Prune removes only "
                      "house-named items that Figma has and the model lacks; run verify and compare first"
                      % _clip(unknown))
    data = {"k": "prune." + nonce_of(sorted(names)), "v": [], "t": [], "e": [], "g": []}
    for job, items in classify_names(names, model):
        if job["j"] == "v":
            data["v"] += [[job["c"], i] for i in items]
        else:
            data[job["j"]] += items
    code = render("prune.js", "msay-design prune · removes %d leftover item(s) the designer agreed to remove · "
                  "cw_figma.py prune" % len(names), X=data)
    if len(code) > CHUNK_LIMIT:
        raise CwError("the prune chunk has %d characters (limit %d): remove the leftovers in two runs"
                      % (len(code), CHUNK_LIMIT))
    return code, data


def cmd_prune(args):
    model = C.load_model(args.model, validate=False)
    report = Path(args.report) if args.report else Path(args.model).resolve().parent / "verify-report.json"
    if not report.is_file():
        raise CwError("prune reads the extra items of the last compare, but %s does not exist: run verify and "
                      "compare first" % report)
    rep = C.load_json(report)
    if not rep.get("ok"):
        raise CwError("the last compare failed (%s): fix the mismatches and verify again before removing anything"
                      % report.name)
    code, data = prune_chunk(model, _read_names(args.names), rep.get("extra") or [])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("prune.out.json")):
        old.unlink()
    (out / "prune.js").write_text(code, encoding="utf-8")
    n = len(data["v"]) + len(data["t"]) + len(data["e"]) + len(data["g"])
    print("prune: %s/prune.js (%d chars) removes %d item(s): %d variable(s), %d text, %d effect and %d grid style(s)\n"
          "the designer must have agreed to every name; layers that used a removed item keep their look and lose "
          "the link\n"
          "next: run it with use_figma, save the return as %s/prune.out.json, then verify and compare again"
          % (out, len(code), n, len(data["v"]), len(data["t"]), len(data["e"]), len(data["g"]), out))
    return 0


def probe_families(answers):
    """The families to look up: every role family and stand-in cw_type would use (cw_type.probe_families)."""
    fams = []
    try:
        import cw_type
        fams = cw_type.probe_families(answers)
    except Exception:     # cw_type is optional here: fall back to the families the answers list
        fonts = answers.get("fonts") or {}
        for f in fonts.get("families") or []:
            fams += [f.get("family"), f.get("standIn")]
        fams += [v for v in (fonts.get("roles") or {}).values() if v not in ("mono", "body")]
    return [f for f in dict.fromkeys(fams) if f][:16]


def cmd_probe(args):
    fams = probe_families(C.load_answers(args.answers, validate=False)) if args.answers else []
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    q = {"k": "00-probe", "b": RETURN_BUDGET, "fam": fams}
    n_vars = 0
    if getattr(args, "model", None):
        # With the model the probe also names the variables that exist under a house name with another type, so a
        # TYPE_CLASH is known before the first write (the variables chunk checks the same thing again).
        model = C.load_model(args.model, validate=False)
        q["v"] = {c["name"]: {v["name"]: v["type"][0] for v in c["variables"]} for c in model["collections"]}
        n_vars = sum(len(x) for x in q["v"].values())
    code = render("probe.js", "msay-design 00-probe · read-only: file basics, pages, collections, styles and "
                  "font styles · cw_figma.py probe", Q=q)
    (out / "00-probe.js").write_text(code, encoding="utf-8")
    nxt = ("  cw_figma.py probe-read %s/00-probe.out.json %s --out %s" % (out, args.answers, args.answers)
           if args.answers else "  read the return: page names, collections with modes and counts, style counts")
    print("probe: %s/00-probe.js (%d chars, read-only) looks up %d famil%s%s%s\n"
          "next: run it with use_figma, save the return as %s/00-probe.out.json, then:\n%s"
          % (out, len(code), len(fams), "y" if len(fams) == 1 else "ies", (": " + _clip(fams, 8)) if fams else "",
             " and the types of %d house variables" % n_vars if n_vars else
             " (no --model: a variable with a house name and another type is not looked up yet)", out, nxt))
    return 0


NEVER_OVER = ("Never build over it: name the collection to the designer, who renames or removes it or names another "
              "file; then run the probe again")


def _house_modes(answers):
    dark = bool(((answers.get("theme") or {}).get("dark")))
    return {"Primitives": ["Value"], "Theme": C.THEME_MODES_DARK if dark else C.THEME_MODES_LIGHT,
            "Responsive": list(C.BAND_MODES), "Component": ["Value"]}


def probe_report(ret, answers):
    """(notes, problems) about the target file: pages, collections and styles against the house."""
    notes, probs = [], []
    f = ret.get("file") or {}
    pages = [p for p in (ret.get("pages") or "").split("\n") if p]
    house = [p["name"] for p in C.load_json(C.PAGES_FILE)["pages"] if not p.get("separator")]
    have = [p for p in house if p in pages]
    # The file is known by its key. Figma does not give its name to the build (through the connector the document
    # root is named "Document"), so nothing here reads or compares a name.
    key = f.get("key")
    chosen = ((answers.get("project") or {}).get("figma") or {}).get("fileKey")
    notes.append("file %s: %d page(s), %d of %d house pages present%s" % (
        key or "(Figma returned no key)", ret.get("np", len(pages)), len(have), len(house),
        "; a new file (one empty default page, renamed by the pages chunk)" if ret.get("np") == 1 and f.get("empty") else ""))
    if key and chosen and key != chosen:
        probs.append("the probe ran in the file %s, but answers.json names %s (project.figma.fileKey): the session "
                     "is open on another file. Write nothing: open a session on the file the designer chose and run "
                     "the probe again" % (key, chosen))
    elif chosen and not key:
        notes.append("the file is not checked against project.figma.fileKey (%s): Figma returned no key" % chosen)
    want = _house_modes(answers)
    seen = {}
    for c in ret.get("cols") or []:
        name, modes, count = c[0], [m for m in str(c[1]).split(",") if m], c[2]
        named = c[4] if len(c) > 4 else None      # variables under a house name: counted only with probe --model
        seen[name] = seen.get(name, 0) + 1
        if name in want:
            hm = want[name]
            bad = [m for i, m in enumerate(modes) if i < len(hm) and m != hm[i] and not re.fullmatch(r"Mode \d+", m)]
            if bad:
                probs.append("%s has the modes %s; the house needs %s: the variables chunk will stop with MODES. "
                             "%s" % (name, "/".join(modes), "/".join(hm), NEVER_OVER))
            elif count and named == 0:
                probs.append("%s holds %d variable(s) and none under a house name, so it is the designer's own and "
                             "not from an earlier build: the variables chunk will stop with FOREIGN_COLLECTION. %s"
                             % (name, count, NEVER_OVER))
            elif count:
                notes.append("%s exists with %d variable(s)%s and modes that fit: it is read as an earlier build of "
                             "this foundation; the build adds and updates the variables with house names and keeps "
                             "the rest. Tell the designer before building" % (
                                 name, count, "" if named is None else ", %d under a house name" % named))
        else:
            notes.append("collection %s (%d variables) is the designer's: left as it is" % (name, count))
    for name, n in seen.items():
        if n > 1:
            probs.append("the file has %d collections named %s: the chunk will stop with DUPLICATE_COLLECTION. %s"
                         % (n, name, NEVER_OVER))
    clash = ret.get("clash")
    if clash:
        probs.append("%d variable(s) exist under a house name with another type: %s%s: the variables chunk will stop "
                     "with TYPE_CLASH. The designer renames or removes them (or their collection), or names another "
                     "file; then run the probe again" % (
                         len(clash) + int(ret.get("clashMore") or 0),
                         _clip(["%s:%s (%s in the file)" % tuple(r[:3]) for r in clash], 6),
                         " …" if ret.get("clashMore") else ""))
    elif clash is not None:
        notes.append("no variable with a house name has another type")
    elif any(c[0] in want and c[2] for c in ret.get("cols") or []):
        notes.append("variable types not checked, nor whether a house-named collection is an earlier build: run "
                     "probe with --model model.json before the first build chunk (the chunks stop on both, with "
                     "TYPE_CLASH and FOREIGN_COLLECTION)")
    st = ret.get("st") or {}
    if any(st.get(k) for k in ("text", "effect", "grid")):
        notes.append("existing styles: %d text, %d effect, %d grid (same names are updated, others kept)" % (
            st.get("text", 0), st.get("effect", 0), st.get("grid", 0)))
    if ret.get("cut"):
        notes.append("the probe return was trimmed to fit the size budget (style lists or page names)")
    return notes, probs


def cmd_probe_read(args):
    try:
        import cw_type
    except Exception as e:      # the type module is needed for the stand-in rules (D17)
        raise CwError("cw_type.py does not load: %s" % e)
    rets, probs = read_returns([args.probe])
    if probs:
        raise CwError(probs[0])
    ret = rets[0]
    answers = C.load_answers(args.answers, validate=False)
    fonts = []
    for row in ret.get("fonts") or []:
        fonts.append({"family": row[0], "styles": [s for s in str(row[1]).split("|") if s],
                      "italics": row[2] if len(row) > 2 else 0,
                      "near": [s for s in str(row[3]).split("|") if s] if len(row) > 3 else []})
    a2, changes = cw_type.apply_probe(answers, fonts)
    smap = {f["family"]: f["styles"] for f in fonts}
    notes, problems = probe_report(ret, answers)
    # D17: the stand-in the model step will pick without the probe must exist in Figma, or the text-styles chunk
    # stops with MISSING_FONTS. When it does not, the first candidate Figma has is written into the answers.
    try:
        plain = {s["family"]: s for s in (cw_type.derive(a2).get("report") or {}).get("standIns") or []}
        aware = {s["family"]: s for s in (cw_type.derive(a2, {"figmaStyles": smap}).get("report") or {}).get("standIns") or []}
    except CwError as e:
        plain, aware = {}, {}
        notes.append("stand-ins not checked: %s" % e)
    entries = {f["family"]: f for f in (a2.get("fonts") or {}).get("families", [])}
    for fam, s in plain.items():
        pick = s["standIn"]
        if pick not in smap:
            notes.append("%s: stand-in %s was not probed; run probe again after changing the answers" % (fam, pick))
        elif smap[pick]:
            notes.append("%s is not in Figma; its stand-in %s is (D17)" % (fam, pick))
        else:
            cands = [(aware.get(fam) or {}).get("standIn")] + list(s.get("alternatives") or [])
            alt = next((x for x in cands if x and smap.get(x)), None)
            if alt and fam in entries:
                entries[fam]["standIn"] = alt
                # Nobody chose this family: it is recorded as an assumption, so the preview and the report say so.
                idx = next(i for i, f in enumerate(a2["fonts"]["families"]) if f.get("family") == fam)
                path = "fonts.families[%d].standIn" % idx
                a2["assumptions"] = [e for e in a2.get("assumptions") or [] if e.get("path") != path] + [{
                    "path": path, "value": alt,
                    "reason": "%s bu Figma dosyasında bulunmadığı için, aynı karakterdeki adaylardan Figma'da "
                              "bulunan ilki seçildi." % pick}]
                changes.append("%s: stand-in %s is not in Figma either, so standIn is set to %s (D17) and listed "
                               "under assumptions; tell the designer" % (fam, pick, alt))
            else:
                problems.append("%s is not in Figma and no stand-in candidate is either: ask the designer for "
                                "another family or for the font to be made available in Figma (D28)" % fam)
    C.save_json(args.out, a2)
    if args.fonts_out:
        C.save_json(args.fonts_out, {"figmaStyles": smap})
    lines = ["probe-read: wrote %s" % args.out]
    lines += ["  " + c for c in changes[:12]]
    lines += ["note: " + n for n in notes[:10]]
    lines += ["problem: " + p for p in problems[:8]]
    print("\n".join(lines)[:3900])
    return 1 if problems else 0


# ---------------------------------------------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------------------------------------------

def _fake_verify(model, plan_jobs):
    """What verify.js would return for a file that equals the model (the Python side of the hash contract)."""
    pages_doc = C.load_json(C.PAGES_FILE)
    canvas = pages_doc["canvas"].lstrip("#").upper() + "FF"
    lists = {"p": [(canvas, p["name"]) for p in pages_doc["pages"]]}
    for c in model["collections"]:
        lists["v:" + c["name"]] = [(b36(canon_var(v, c)), v["name"]) for v in c["variables"]]
    for kind, j, canon, _ in STYLE_KINDS:
        lists[j] = [(b36(canon(s)), s["name"]) for s in model.get(kind) or []]
    rets = []
    for n, jobs in enumerate(plan_jobs):
        out = {"k": "verify-%02d.test" % (n + 1), "r": [], "next": None}
        for q in jobs:
            key = "v:" + q["c"] if q["j"] == "v" else q["j"]
            lst = lists[key]
            end = len(lst) if q["t"] is None else min(q["t"], len(lst))
            rec = {"j": q["j"], "n": len(lst), "f": q["f"], "e": end,
                   "x": "\n".join("%s %s" % x for x in lst[q["f"]:end])}
            if q["j"] == "v":
                coll = next(c for c in model["collections"] if c["name"] == q["c"])
                rec.update(c=q["c"], m=coll["modes"], hp=0)
            out["r"].append(rec)
        rets.append(out)
    return rets


def selftest():
    """(ok, detail): hash vectors, number forms, encoders, templates, build sizes, verify planning and compare."""
    fails = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)

    check(fnv1a("") == 0x811C9DC5, "fnv1a('')")
    check(fnv1a("a") == 0xE40C292C, "fnv1a('a')")
    check(fnv1a("foobar") == 0xBF9CF968, "fnv1a('foobar')")
    check(len(b36("")) == 7 and len(b36("x")) == 7 and b36("a") == "1r9wi7g", "b36 form")
    check(fnv1a("·—≥×") == fnv1a("·—≥×") and fnv1a("\U0001F5BC") != fnv1a("�"), "fnv1a UTF-16")
    for x, want in ((0.1, "0.1"), (-0.04, "-0.04"), (16, "16"), (0.03125, "0.0313"), (192.0, "192"),
                    (0.10000000149011612, "0.1"), (-4, "-4"), (1.0625, "1.0625"), (True, "true")):
        check(n4(x) == want, "n4(%r) = %s, want %s" % (x, n4(x), want))
    check(hex8({"r": 1, "g": 0.41, "b": 0, "a": 0.1}) == "FF69001A", "hex8 grid tint")
    check(hex8({"r": 0, "g": 0, "b": 0}) == "000000FF", "hex8 default alpha")
    check(enc_color(C.hex_to_rgba("#FF6900")) == "#FF6900", "enc_color hex")
    check(enc_color({"r": 0, "g": 0, "b": 0, "a": 0.1}) == "~0,0,0,0.1", "enc_color alpha 0.1")
    check(enc_color({"r": 1, "g": 0.41, "b": 0, "a": 0.1}) == "~1,0.41,0,0.1", "enc_color exact")
    check(enc_value({"alias": "Primitives:color/white"}, "COLOR") == "@P:color/white", "enc alias")
    check(enc_value("@x", "STRING") == "@@x" and dec_value("@@x", "STRING") == "@x", "string @ escape")
    check(dec_value("@Theme:text/primary", "COLOR") == {"alias": "Theme:text/primary"}, "dec alias")
    check(enc_web("var(--color-white)") == "--color-white" and enc_web("0.25rem") == "=0.25rem", "enc_web")
    for name in ("core.js", "canon.js", "pages.js", "vars.js", "text-styles.js", "fx-styles.js", "verify.js",
                 "dump.js", "probe.js"):
        try:
            t = template(name)
            check("//@include" not in t, "%s: include left" % name)
        except CwError as e:
            fails.append(str(e))
    fixture = C.SKILL_DIR / "tests" / "fixtures" / "client01" / "model.json"
    detail = []
    if fixture.is_file():
        model = C.load_model(fixture, validate=False)
        try:
            chunks = build_chunks(model)
            big = max(len(c["code"]) for c in chunks)
            check(big < CHUNK_LIMIT, "largest build chunk %d" % big)
            check(chunks[0]["step"] == "pages" and chunks[-1]["step"].endswith("grid-styles"), "chunk order")
            check(all("__" + x + "__" not in c["code"] for c in chunks for x in "DPCKVQ"), "placeholder left")
            detail.append("build %d chunks, largest %d chars" % (len(chunks), big))
        except CwError as e:
            fails.append("build: %s" % e)
        pages = plan_pages(verify_jobs(model), PLAN_BUDGET)
        rets = _fake_verify(model, pages)
        check(max(pretty_bytes(r) for r in rets) <= RETURN_BUDGET, "fake verify return over budget")
        rep = compare(model, rets)
        check(rep["ok"], "compare of an equal file: %s" % (rep["mismatch"] or rep["missing"] or rep["gaps"] or rep["errors"])[:3])
        m2 = copy.deepcopy(model)
        m2["collections"][1]["variables"][0]["description"] += " Changed."
        rep2 = compare(m2, rets)
        check(rep2["mismatch"] == ["%s:%s" % (m2["collections"][1]["name"], m2["collections"][1]["variables"][0]["name"])],
              "one changed description must give one mismatch: %s" % rep2["mismatch"][:3])
        detail.append("verify %d pages" % len(pages))
    else:
        detail.append("no Client-01 fixture, build not tested")
    if fails:
        return False, "; ".join(fails[:8])
    return True, "; ".join(detail)


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(prog="cw_figma.py", description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="Exit codes: 0 ok; 1 a check failed; 2 input error. Runbook: references/figma-build.md")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe", help="write 00-probe.js (read-only look at the target file and the font styles)")
    p.add_argument("answers", nargs="?", help="answers.json (msay-answers/1); without it only the file is read")
    p.add_argument("--model", help="model.json: the probe then also returns the variables that exist under a house "
                                   "name with another type (TYPE_CLASH), before anything is written")
    p.add_argument("--out", required=True, help="build folder")
    p = sub.add_parser("probe-read", help="read 00-probe.out.json: availableInFigma and stand-ins into the answers")
    p.add_argument("probe", help="the saved probe return")
    p.add_argument("answers", help="answers.json to update")
    p.add_argument("--out", required=True, help="where to write the updated answers (may be the same file)")
    p.add_argument("--fonts-out", help="also write {figmaStyles: {family: [styles]}} for cw_type's context")
    p = sub.add_parser("build", help="write the build chunks NN-<step>.js and build-plan.json")
    p.add_argument("model", help="model.json (msay-tokens/1)")
    p.add_argument("--out", required=True, help="build folder")
    p = sub.add_parser("status", help="which build chunks have a saved return (done) and which one comes next; "
                       "exit 0 when every chunk is done")
    p.add_argument("--out", required=True, help="build folder")
    p = sub.add_parser("verify", help="write the read-only verify chunks and verify-plan.json")
    p.add_argument("model", nargs="?", help="model.json (not needed with --from)")
    p.add_argument("--out", required=True, help="build folder")
    p.add_argument("--from", dest="from_dir", help="add chunks for pages a size budget cut (reads the saved returns)")
    p = sub.add_parser("compare", help="compare saved verify returns with the model; write figma-model.json on a match")
    p.add_argument("model", help="model.json")
    p.add_argument("returns", nargs="+", help="saved verify returns (verify-NN.out.json)")
    p.add_argument("--out", required=True, help="figma-model.json to write when every item matches")
    p.add_argument("--plan", help="verify-plan.json (default: next to the returns)")
    p.add_argument("--file-key", help="record the Figma file key in the verified model")
    p.add_argument("--verbose", action="store_true", help="longer lists")
    p = sub.add_parser("dump", help="write read-only dump chunks: --names for chosen items, --all for everything")
    p.add_argument("--names", action="extend", nargs="+", help="'Collection:name' or style names, separated by "
                   "spaces or commas, or @file (one name per line, as compare writes dump-names.txt)")
    p.add_argument("--all", action="store_true", help="everything: step 1 writes the inventory chunk")
    p.add_argument("--inventory", nargs="+", help="dump --all step 2: the saved inventory return(s)")
    p.add_argument("--model", help="model.json, to sort names into kinds and size the pages")
    p.add_argument("--from", dest="from_dir", help="add chunks for pages a size budget cut")
    p.add_argument("--out", required=True, help="build folder")
    p = sub.add_parser("ingest", help="turn saved dump returns into a model (source figma)")
    p.add_argument("returns", nargs="+", help="saved dump returns (dump-NN.out.json)")
    p.add_argument("--model", default="model.json", help="the spec model: project, fonts, codegen and code-only "
                   "fields (default: model.json in the current folder)")
    p.add_argument("--out", required=True, help="model file to write")
    p.add_argument("--plan", help="dump-plan.json (default: next to the returns)")
    p.add_argument("--partial", action="store_true", help="merge a --names dump into --model (source spec)")
    p.add_argument("--drop-missing", metavar="REPORT", help="with --partial: also remove the items verify-report.json "
                   "lists as missing (the designer deleted them in Figma)")
    p.add_argument("--force", action="store_true", help="write even with problems (source spec)")
    p = sub.add_parser("prune", help="write prune.js: remove named leftovers of an earlier build (extra items of "
                       "the last compare) that the designer agreed to remove")
    p.add_argument("model", help="model.json")
    p.add_argument("--names", action="extend", nargs="+", required=True, help="'Collection:name' or style names "
                   "from the extra list of the last compare, separated by spaces or commas, or @file")
    p.add_argument("--report", help="verify-report.json of the last compare (default: next to the model)")
    p.add_argument("--out", required=True, help="build folder")
    p = sub.add_parser("refresh", help="after ingest: rewrite the value statements of the descriptions (px/rem, "
                       "Used-by lists, contrast ratios, fonts) from the model's values")
    p.add_argument("model", help="the ingested model (model.json)")
    p.add_argument("--out", help="model file to write (default: the model itself)")
    sub.add_parser("selftest", help="run the module selftest")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "selftest":
            ok, detail = selftest()
            print(("selftest ok: " if ok else "selftest FAILED: ") + detail)
            return 0 if ok else 1
        if args.cmd == "verify" and not args.from_dir and not args.model:
            raise CwError("verify needs the model (or --from DIR)")
        fn = {"probe": cmd_probe, "probe-read": cmd_probe_read, "build": cmd_build, "status": cmd_status, "verify": cmd_verify,
              "compare": cmd_compare, "dump": cmd_dump, "ingest": cmd_ingest, "refresh": cmd_refresh,
              "prune": cmd_prune}[args.cmd]
        return fn(args)
    except CwError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
