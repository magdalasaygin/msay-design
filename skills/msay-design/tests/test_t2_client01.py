#!/usr/bin/env python3
"""T2, the Client-01 derivation regression (BLUEPRINT 6).

tests/fixtures/client01/answers.json goes through cw_model (type, colour and layout derivation, assembly, checks) and
the result is compared with tests/fixtures/client01/model.json, the Client-01 live file: names, types, scopes, WEB
syntax, values and aliases must match, and every field of every style. A difference is allowed only when KNOWN lists
it with its decision and reason; docs/DECISIONS.md repeats the list under "T2 known differences" (T2-docs checks
that). The D6/D13 exclusions and the D14 additions are the only name differences.

Run directly to print the diff table:
  python3 tests/test_t2_client01.py             one row per difference (compact)
  python3 tests/test_t2_client01.py --verbose   with both values of each difference
Exit 0 when every difference is known and every KNOWN entry is still needed, 1 otherwise.

Each test returns (ok, detail). run_tests.py collects TESTS.
"""
import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
REPO_DIR = SKILL_DIR.parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))
import cw_common as C  # noqa: E402
import cw_model as M  # noqa: E402
import cw_tailwind as TW  # noqa: E402
import cw_type as TY  # noqa: E402

CLIENT01 = TESTS_DIR / "fixtures" / "client01"
DECISIONS = REPO_DIR / "docs" / "DECISIONS.md"
DECISIONS_HEADING = "## T2 known differences"

# Every difference the derivation keeps on purpose: (area, key, field, decision, reason). Nothing else may differ,
# and every entry must still be needed (T2-registry). area: variable, textStyle, effectStyle, gridStyle, collection,
# model. field: missing (in Client-01, not derived), extra (derived, not in Client-01), or the differing field.
_D13 = "an Client-01 project component; the generic Component core has no %s"
_FORMULA = "the scaling formula is quoted from the theme CSS, not from board 07: there are no boards"
_FLOOR = "the house small-text floor: every size below 16px is floored at 11px in code"
KNOWN = [
    # Names: in Client-01, not derived for a new project
    ("variable", "Responsive:layout/header-height", "missing", "D13",
     _D13 % "header height; the skill builds no header"),
    ("variable", "Component:tag/height", "missing", "D13", _D13 % "tag"),
    ("variable", "Component:tag/padding-x", "missing", "D13", _D13 % "tag"),
    ("variable", "Component:tag/gap", "missing", "D13", _D13 % "tag"),
    ("variable", "Component:indicator/size/sm", "missing", "D13", _D13 % "indicator"),
    ("variable", "Component:indicator/size/md", "missing", "D13", _D13 % "indicator"),
    ("variable", "Component:hotspot/size", "missing", "D13", _D13 % "hotspot"),
    ("variable", "Component:hotspot/halo", "missing", "D13", _D13 % "hotspot"),
    ("gridStyle", "Grid/Desktop 12", "missing", "D6", "only the bound Grid/Responsive; static copies drift (UD-7 A)"),
    ("gridStyle", "Grid/Tablet 8", "missing", "D6", "only the bound Grid/Responsive; static copies drift (UD-7 A)"),
    ("gridStyle", "Grid/Mobile 4", "missing", "D6", "only the bound Grid/Responsive; static copies drift (UD-7 A)"),
    ("gridStyle", "Grid/Responsive", "layoutGrids[0].boundColor", "D27",
     "records the primitive the grid tint copies (color/orange/500 at 10%); Figma cannot bind a grid colour, so it "
     "is never written to Figma"),
    # Order: Client-01's panel has split groups (references/checks.md: FIG-L1 and K-14 are Client-01 exceptions)
    ("order", "Responsive", "moved", "D31",
     "Client-01 added scale/reference-height, scale/safe-height and font-family/mono later, after other groups; the "
     "house order keeps each group together (FIG-L1, K-14)"),
    ("order", "Component", "moved", "D31",
     "Client-01 added focus-ring/radius and the link underline tokens later; the house order keeps each group "
     "together (FIG-L1, K-14)"),
    # Names: derived, not in Client-01
    ("variable", "Primitives:border-width/1-5", "extra", "D14",
     "the 1.5px icon stroke gets a primitive; Figma refuses the dot of border-width/1.5"),
    ("variable", "Component:icon/stroke-width", "extra", "D14",
     "the icon library's stroke width becomes a token; Client-01's raw 1.5px stroke had none"),
    # Descriptions: colour (cw_color)
    ("variable", "Theme:text/brand", "description", "D26",
     "a large-only rule names the surfaces it applies to and the surface where any size passes"),
    ("variable", "Theme:focus/ring", "description", "D25",
     "option A of UD-3: no focusable content on surface/brand, stated in the description"),
    ("variable", "Theme:selection/bg", "description", "D25",
     "option A of UD-4: brand sections use selection:bg-inverse selection:text-inverse"),
    ("variable", "Theme:action/ghost/bg-hover", "description", "D25",
     "option A of UD-5: ghost buttons sit on page, subtle or raised surfaces, not muted"),
    # Descriptions: layout (cw_layout)
    ("variable", "Responsive:scale/unit", "description", "D19", _FORMULA),
    ("variable", "Responsive:scale/reference-width", "description", "D19", _FORMULA),
    ("variable", "Responsive:scale/min-width", "description", "D19", _FORMULA),
    ("variable", "Responsive:scale/max-width", "description", "D19", _FORMULA),
    ("variable", "Component:focus-ring/offset", "description", "D19",
     "the board 06 sample and UI-kit sentence is dropped: there are no boards"),
    ("variable", "Component:control/height/sm", "description", "D13", "the hotspot label is an Client-01 component"),
    ("variable", "Component:media/radius", "description", "D13",
     "generic media frames (images, video, embeds) instead of Client-01's 3D stage frames"),
    ("variable", "Component:icon/size/md", "description", "D14", "names the icon library and its 24px grid"),
    # Descriptions: type (cw_type, house policy)
    ("variable", "Primitives:font-family/sans", "description", "D9",
     "Google Sans Flex has an opsz axis that Figma does not expose, so code sets font-optical-sizing: none"),
    ("variable", "Responsive:font-family/overline", "description", "P-12",
     "Client-01's project words (the project mark, index numbers) are dropped"),
    ("variable", "Responsive:font-size/body/sm", "description", "D30", _FLOOR),
    ("variable", "Responsive:font-size/label/md", "description", "D30", _FLOOR),
    ("variable", "Responsive:font-size/overline/md", "description", "D30", _FLOOR),
    ("variable", "Responsive:font-size/mono/md", "description", "D30", _FLOOR),
    ("textStyle", "Body/SM", "description", "D30", _FLOOR),
    ("textStyle", "Label/MD", "description", "D30", _FLOOR),
    ("textStyle", "Overline/MD", "description", "D30", _FLOOR + "; P-12 drops the project words"),
    ("textStyle", "Mono/MD", "description", "D30", _FLOOR),
    # Model level
    ("model", "source", "value", "D18",
     "a derived model is a spec until Figma confirms it; cw_figma compare writes figma-verified"),
    ("model", "meta", "value", "B-3.2",
     "provenance: the fixture records its conversion from the Client-01 dumps, the derived model its answers, defaults "
     "and contrast target"),
    ("model", "fonts[0].axes", "extra", "D9",
     "the type module records Google Sans Flex's variable axes (opsz is not in Figma); the fixture has no axes"),
    ("model", "codegen.smallTextFloor.belowPx", "extra", "D30",
     "new projects floor every size below 16px ({belowPx: 16, floorPx: 11})"),
    ("model", "codegen.smallTextFloor.sizePx", "missing", "D30",
     "Client-01 keeps its own floor ({sizePx: 12, floorPx: 11}); the fixture records it"),
    ("model", "codegen.base.fontOpticalSizing", "value", "D9", "font-optical-sizing: none for a family with opsz"),
    ("model", "codegen.docs", "missing", "D19", "no documentation boards, so no board names"),
    ("model", "codegen.darkMode", "extra", "D15", "dark mode is asked per project; null records the answer no"),
    ("model", "codegen.uppercaseLangNote", "extra", "D7",
     "new projects say in the CSS header that Turkish uppercase needs lang=tr; Client-01's own codegen block has no "
     "such key, so its CSS stays byte-identical"),
    ("model", "ids", "missing", "D18",
     "the fixture carries the Figma ids of the live file; a derived model has none until cw_figma compare"),
]
KNOWN_INDEX = {(a, k, f): (d, r) for a, k, f, d, r in KNOWN}
# The names the house order moves, per split Client-01 group (difflib alignment of the shared names)
ORDER_MOVED = {"Responsive": ["scale/reference-height", "scale/safe-height", "font-family/mono"],
               "Component": ["focus-ring/radius", "link/underline-offset", "link/underline-width"]}
# Figma's defaults for text-style fields the Client-01 dumps omit; cw_figma.canon_text reads an absent field the same way
TEXT_DEFAULTS = {"textCase": "ORIGINAL", "textDecoration": "NONE", "paragraphSpacing": 0, "paragraphIndent": 0,
                 "leadingTrim": "NONE"}
# Type differences that vanish with Client-01's own type context (cw_type.CLIENT01_CONTEXT): proof that they are policy
_TYPE_POLICY = {("variable", "Primitives:font-family/sans", "description"),
                ("variable", "Responsive:font-family/overline", "description"),
                ("variable", "Responsive:font-size/body/sm", "description"),
                ("variable", "Responsive:font-size/label/md", "description"),
                ("variable", "Responsive:font-size/overline/md", "description"),
                ("variable", "Responsive:font-size/mono/md", "description"),
                ("textStyle", "Body/SM", "description"), ("textStyle", "Label/MD", "description"),
                ("textStyle", "Overline/MD", "description"), ("textStyle", "Mono/MD", "description"),
                ("model", "codegen.smallTextFloor.belowPx", "extra"),
                ("model", "codegen.smallTextFloor.sizePx", "missing"),
                ("model", "codegen.base.fontOpticalSizing", "value")}
# Removed from the Client-01 CSS with the D13 tokens; the only added line is the D14 stroke width.
_CSS_REMOVED = re.compile(r"^\s*$|--layout-header-height|--tag-|--indicator-|--hotspot-|"
                          r"/\* (Responsive / layout|Component / (tag|indicator|hotspot)) \*/")
_CSS_ADDED = ["  --icon-stroke-width: 1.5px;"]
STYLE_KINDS = (("textStyles", "textStyle"), ("effectStyles", "effectStyle"), ("gridStyles", "gridStyle"))
COUNTS = {"Primitives": 89, "Theme": 56, "Responsive": 115, "Component": 24, "textStyles": 21, "effectStyles": 2,
          "gridStyles": 1}

_cache = {}


def _norm(x):
    return json.loads(json.dumps(C.normalise_numbers(x), sort_keys=True))


def _fixture():
    if "fixture" not in _cache:
        _cache["fixture"] = C.load_model(CLIENT01 / "model.json", validate=False)
    return _cache["fixture"]


def _answers():
    return C.load_json(CLIENT01 / "answers.json")


def _build(client01_type=False):
    key = "client01" if client01_type else "house"
    if key not in _cache:
        ctx = {"type": dict(TY.CLIENT01_CONTEXT)} if client01_type else None
        _cache[key] = M.build(_answers(), base_dir=CLIENT01, context=ctx)
    return _cache[key]


def _short(v, n=46):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True)
    return s if len(s) <= n else s[:n - 1] + "…"


# ---------------------------------------------------------------------------------------------------------------
# The comparison
# ---------------------------------------------------------------------------------------------------------------

def _diff(path, a, b, out):
    """Paths where two values differ: (path, missing | extra | value, a, b). Dicts that share a key and lists of
    dicts of the same length are compared member by member; anything else compares whole."""
    if isinstance(a, dict) and isinstance(b, dict) and set(a) & set(b):
        for k in sorted(set(a) | set(b)):
            p = "%s.%s" % (path, k) if path else k
            if k not in b:
                out.append((p, "missing", a[k], None))
            elif k not in a:
                out.append((p, "extra", None, b[k]))
            else:
                _diff(p, a[k], b[k], out)
    elif (isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and a
          and all(isinstance(x, dict) for x in a + b)):
        for i, (x, y) in enumerate(zip(a, b)):
            _diff("%s[%d]" % (path, i), x, y, out)
    elif _norm(a) != _norm(b):
        out.append((path, "value", a, b))


def _members(area, key, a, b, rows, skip=("id",)):
    """Rows for two named items (variable or style), field by field."""
    flat = []
    _diff("", {k: v for k, v in a.items() if k not in skip}, {k: v for k, v in b.items() if k not in skip}, flat)
    rows.extend((area, key, p, x, y) for p, _, x, y in flat)


def _text_defaults(s):
    return dict(TEXT_DEFAULTS, **s)


def compare(want, got):
    """[(area, key, field, want, got)]: every difference between the Client-01 fixture and a derived model.
    area: collection, variable, textStyle, effectStyle, gridStyle, order or model; field: missing, extra, moved or
    the path of the differing field."""
    rows = []
    wc = {c["name"]: c for c in want["collections"]}
    gc = {c["name"]: c for c in got["collections"]}
    ids = 0
    for cname in [c["name"] for c in want["collections"]] + [n for n in gc if n not in wc]:
        a, b = wc.get(cname), gc.get(cname)
        if a is None or b is None:
            rows.append(("collection", cname, "missing" if b is None else "extra", a and a["name"], b and b["name"]))
            continue
        for f in ("role", "modes", "hiddenFromPublishing"):
            if _norm(a.get(f)) != _norm(b.get(f)):
                rows.append(("collection", cname, f, a.get(f), b.get(f)))
        ids += ("id" in a) - ("id" in b)
        av = {v["name"]: v for v in a["variables"]}
        bv = {v["name"]: v for v in b["variables"]}
        for name in list(av) + [n for n in bv if n not in av]:
            key = "%s:%s" % (cname, name)
            if name not in bv:
                rows.append(("variable", key, "missing", av[name].get("type"), None))
            elif name not in av:
                rows.append(("variable", key, "extra", None, bv[name].get("type")))
            else:
                ids += ("id" in av[name]) - ("id" in bv[name])
                for f in sorted((set(av[name]) | set(bv[name])) - {"id"}):   # values and aliases compare whole
                    if _norm(av[name].get(f)) != _norm(bv[name].get(f)):
                        rows.append(("variable", key, f, av[name].get(f), bv[name].get(f)))
    for kind, area in STYLE_KINDS:
        sa = {s["name"]: s for s in want[kind]}
        sb = {s["name"]: s for s in got[kind]}
        for name in list(sa) + [n for n in sb if n not in sa]:
            if name not in sb:
                rows.append((area, name, "missing", name, None))
            elif name not in sa:
                rows.append((area, name, "extra", None, name))
            else:
                ids += ("id" in sa[name]) - ("id" in sb[name])
                x, y = sa[name], sb[name]
                if kind == "textStyles":
                    x, y = _text_defaults(x), _text_defaults(y)
                _members(area, name, x, y, rows)
    for name, moved in order_differences(want, got):
        rows.append(("order", name, "moved", None, moved))
    flat = []
    rest = ("collections", "textStyles", "effectStyles", "gridStyles", "meta")
    _diff("", {k: v for k, v in want.items() if k not in rest}, {k: v for k, v in got.items() if k not in rest}, flat)
    if _norm(want.get("meta")) != _norm(got.get("meta")):      # provenance: compared whole
        flat.append(("meta", "value", want.get("meta"), got.get("meta")))
    rows.extend(("model", p, kind, x, y) for p, kind, x, y in flat)
    if ids:
        rows.append(("model", "ids", "missing" if ids > 0 else "extra", "%d ids" % abs(ids), None))
    return rows


def classify(rows):
    """(known rows with (decision, reason), unexpected rows, stale KNOWN keys)."""
    known, unexpected = [], []
    for r in rows:
        k = (r[0], r[1], r[2])
        (known if k in KNOWN_INDEX else unexpected).append((r, KNOWN_INDEX.get(k)))
    seen = {(r[0], r[1], r[2]) for r in rows}
    stale = [k for k in KNOWN_INDEX if k not in seen]
    return known, unexpected, stale


def order_differences(want, got):
    """[(collection or style kind, moved names)] where the shared names stand in another order. The house order
    keeps each group together; the live Client-01 file has split groups (references/checks.md, FIG-L1 and K-14)."""
    out = []
    pairs = [(c["name"], [v["name"] for v in c["variables"]]) for c in want["collections"]]
    gmap = {c["name"]: [v["name"] for v in c["variables"]] for c in got["collections"]}
    pairs += [(kind, [s["name"] for s in want[kind]]) for kind, _ in STYLE_KINDS]
    gmap.update({kind: [s["name"] for s in got[kind]] for kind, _ in STYLE_KINDS})
    for name, wnames in pairs:
        gnames = gmap.get(name) or []
        common = set(wnames) & set(gnames)
        a = [n for n in wnames if n in common]
        b = [n for n in gnames if n in common]
        if a != b:
            sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
            moved = [b[j] for tag, _, _, j1, j2 in sm.get_opcodes() if tag != "equal" for j in range(j1, j2)]
            out.append((name, moved))
    return out


def table(rows, verbose=False):
    """(text, ok). Compact: one row per (status, area, field, decision) with the keys; --verbose: one row per
    difference with both values."""
    known, unexpected, stale = classify(rows)
    lines = []
    if verbose:
        lines.append("%-10s %-11s %-40s %-26s %-8s %s" % ("STATUS", "AREA", "KEY", "FIELD", "DECISION",
                                                          "Client-01 -> DERIVED"))
        for r, why in unexpected + known:
            lines.append("%-10s %-11s %-40s %-26s %-8s %s -> %s" % (
                "known" if why else "UNEXPECTED", r[0], r[1], r[2], why[0] if why else "-", _short(r[3], 160),
                _short(r[4], 160)))
    else:
        groups = {}
        for r, why in unexpected + known:
            g = ("known" if why else "UNEXPECTED", r[0], r[2] if r[0] != "variable" or r[2] in (
                "missing", "extra") else r[2], why[0] if why else "-")
            groups.setdefault(g, []).append(r[1])
        lines.append("%-10s %-11s %-26s %-8s %3s  %s" % ("STATUS", "AREA", "FIELD", "DECISION", "N", "KEYS"))
        for g, keys in groups.items():
            text = ", ".join(keys)
            lines.append("%-10s %-11s %-26s %-8s %3d  %s" % (g[0], g[1], g[2], g[3], len(keys),
                                                             text if len(text) <= 90 else text[:89] + "…"))
    for k in stale:
        lines.append("%-10s %-11s %-26s listed in KNOWN, not found: %s" % ("STALE", k[0], k[2], k[1]))
    lines.append("%d difference(s): %d known, %d unexpected; %d stale KNOWN entr%s"
                 % (len(rows), len(known), len(unexpected), len(stale), "y" if len(stale) == 1 else "ies"))
    return "\n".join(lines), not unexpected and not stale


# ---------------------------------------------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------------------------------------------

def t_build():
    res = _build()
    m = res["model"]
    errs = C.validate_model(m, strict=True)
    if errs:
        return False, "derived model invalid: %s" % errs[:3]
    counts = {c["name"]: len(c["variables"]) for c in m["collections"]}
    counts.update({k: len(m[k]) for k, _ in STYLE_KINDS})
    if counts != COUNTS:
        return False, "counts %s, want %s" % (counts, COUNTS)
    if res["decisions"]:
        return False, "decisions: %s" % [d["text"] for d in res["decisions"]][:3]
    nerr = sum(1 for r in res["checks"]["checks"] for f in r["findings"] if f["severity"] == "error")
    if nerr:
        return False, "%d cw_check error(s)" % nerr
    unc = {mode: s["uncovered"] for mode, s in res["contrast"].items() if s["uncovered"]}
    if unc:
        return False, "uncovered contrast pairs: %s" % unc
    if m["source"] != "spec":
        return False, "source %r, want spec (D18)" % m["source"]
    return True, "%s; 0 decisions, 0 check errors, every contrast pair passes or has a placement rule" % (
        ", ".join("%s %d" % kv for kv in counts.items()))


def t_vars():
    rows = [r for r in compare(_fixture(), _build()["model"]) if r[0] in ("variable", "collection")]
    known, unexpected, stale = classify(rows)
    stale = [k for k in stale if k[0] in ("variable", "collection")]
    if unexpected or stale:
        return False, "unexpected %s; stale %s" % (["%s %s" % (r[0][1], r[0][2]) for r in unexpected][:4], stale[:3])
    fields = sorted({r[0][2] for r in known})
    bad = [f for f in fields if f not in ("missing", "extra", "description")]
    if bad:
        return False, "differences outside names and descriptions: %s" % bad
    return True, "%d known differences (%s); names, types, scopes, WEB, values and aliases equal" % (
        len(known), ", ".join("%s %d" % (f, sum(1 for r in known if r[0][2] == f)) for f in fields))


def t_styles():
    areas = [a for _, a in STYLE_KINDS]
    rows = [r for r in compare(_fixture(), _build()["model"]) if r[0] in areas]
    known, unexpected, stale = classify(rows)
    stale = [k for k in stale if k[0] in areas]
    if unexpected or stale:
        return False, "unexpected %s; stale %s" % (["%s %s" % (r[0][1], r[0][2]) for r in unexpected][:4], stale[:3])
    return True, "21 text, 2 effect, 1 grid style; %d known differences (%s)" % (
        len(known), ", ".join(sorted({"%s %s" % (r[0][0], r[0][2]) for r in known})))


def t_model():
    rows = [r for r in compare(_fixture(), _build()["model"]) if r[0] == "model"]
    known, unexpected, stale = classify(rows)
    stale = [k for k in stale if k[0] == "model"]
    if unexpected or stale:
        return False, "unexpected %s; stale %s" % (["%s %s" % (r[0][1], r[0][2]) for r in unexpected][:4], stale[:3])
    return True, "%d known model-level differences: %s" % (len(known), ", ".join(r[0][1] for r in known))


def t_order():
    m = _build()["model"]
    for c in m["collections"]:
        names = [v["name"] for v in c["variables"]]
        if names != [v["name"] for v in C.house_sort(c["role"], c["variables"])]:
            return False, "%s not in house order" % c["name"]
    for kind, _ in STYLE_KINDS:
        if [s["name"] for s in m[kind]] != [s["name"] for s in C.house_sort_styles(kind[:-6], m[kind])]:
            return False, "%s not in house order" % kind
    diffs = dict(order_differences(_fixture(), m))
    if diffs != ORDER_MOVED:
        return False, "order differences %s, want only the split Client-01 groups %s" % (diffs, ORDER_MOVED)
    return True, "house order; the shared names keep the Client-01 order except the split groups (%s)" % "; ".join(
        "%s: %s" % (k, ", ".join(v)) for k, v in diffs.items())


def t_css():
    """The derived model with Client-01's codegen gives Client-01's CSS minus the D13 tokens plus the D14 stroke width."""
    m = _build()["model"]
    r = TW.generate(m, codegen=C.load_json(CLIENT01 / "codegen.json"), allow_unverified=True)
    if r["report"]["mismatches"] or r["issues"]:
        return False, "self-check: %d mismatches, issues %s" % (r["report"]["mismatches"], r["issues"][:2])
    want = (CLIENT01 / "expected.css").read_text(encoding="utf-8").split("\n")
    diff = [x for x in difflib.unified_diff(want, r["css"].split("\n"), lineterm="", n=0)
            if not x.startswith(("@@", "---", "+++"))]
    added = [x[1:] for x in diff if x.startswith("+")]
    removed = [x[1:] for x in diff if x.startswith("-")]
    bad = [x for x in removed if not _CSS_REMOVED.search(x)]
    if added != _CSS_ADDED or bad:
        return False, "added %s; unexpected removed %s" % ([a[:60] for a in added][:3], [b[:60] for b in bad][:3])
    return True, "expected.css minus %d D13 lines, plus %s; self-check %d declarations, 0 mismatches" % (
        len(removed), _CSS_ADDED[0].strip().rstrip(";"), r["report"]["checks"])


def t_client01_context():
    """With cw_type.CLIENT01_CONTEXT the type policy differences vanish: they are house policy, not derivation errors."""
    house = {(r[0], r[1], r[2]) for r in compare(_fixture(), _build()["model"])}
    client01 = {(r[0], r[1], r[2]) for r in compare(_fixture(), _build(client01_type=True)["model"])}
    gone = house - client01
    if gone != _TYPE_POLICY or not client01 <= house:
        return False, "vanished %s; new %s" % (sorted(gone ^ _TYPE_POLICY)[:3], sorted(client01 - house)[:3])
    return True, "%d policy differences vanish with Client-01's own type context; %d remain" % (len(gone), len(client01))


def t_registry():
    rows = compare(_fixture(), _build()["model"])
    text, ok = table(rows)
    if not ok:
        return False, text.split("\n")[-1]
    no_reason = [k for k, (d, r) in KNOWN_INDEX.items() if not d or len(r) < 12]
    if no_reason or len(KNOWN_INDEX) != len(KNOWN):
        return False, "entries without a decision or reason, or duplicates: %s" % no_reason[:3]
    return True, text.split("\n")[-1]


def t_docs():
    """docs/DECISIONS.md lists every known difference under "T2 known differences" (BLUEPRINT 6, T2)."""
    if not DECISIONS.exists():
        return False, "missing %s" % DECISIONS
    text = DECISIONS.read_text(encoding="utf-8")
    if DECISIONS_HEADING not in text:
        return False, "no %r section" % DECISIONS_HEADING
    sec = text.split(DECISIONS_HEADING, 1)[1].split("\n## ", 1)[0]
    missing = [k for a, k, f, d, r in KNOWN if "`%s`" % k not in sec]
    if missing:
        return False, "not listed: %s" % missing[:4]
    return True, "all %d known differences listed with their decision" % len(KNOWN)


def t_cli():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "model.json"
        p = subprocess.run([sys.executable, str(SCRIPTS_DIR / "cw_model.py"), str(CLIENT01 / "answers.json"),
                            "--out", str(out), "--preview", str(Path(tmp) / "preview.md"),
                            "--report", str(Path(tmp) / "report-data.json")],
                           capture_output=True, text=True, timeout=300)
        if p.returncode != 0:
            return False, "exit %d: %s" % (p.returncode, (p.stdout + p.stderr)[-300:])
        if len(p.stdout.encode("utf-8")) > 4096:
            return False, "stdout %d bytes" % len(p.stdout.encode("utf-8"))
        got = C.load_model(out)
        rows = [r for r in compare(_fixture(), got) if (r[0], r[1], r[2]) not in KNOWN_INDEX]
        if rows:
            return False, "CLI model differs from the fixture: %s" % [(r[1], r[2]) for r in rows][:3]
        side = C.load_json(Path(tmp) / "report-data.json")
        prev = (Path(tmp) / "preview.md").read_text(encoding="utf-8")
        if side.get("format") != M.SIDECAR_FORMAT or "Kontrast" not in prev:
            return False, "sidecar %r; preview without the contrast section" % side.get("format")
    return True, "exit 0, %d bytes of output, model equals build() up to the known differences" % len(p.stdout)


TESTS = [
    ("T2-build", "T2 Client-01 answers -> cw_model: valid, counts, no decisions", t_build),
    ("T2-vars", "T2 variables equal the Client-01 file up to known differences", t_vars),
    ("T2-styles", "T2 text, effect and grid styles equal up to known differences", t_styles),
    ("T2-model", "T2 model level (source, fonts, codegen, meta, ids)", t_model),
    ("T2-order", "T2 house order; only Client-01's split groups move (D31)", t_order),
    ("T2-css", "T2 derived model + Client-01 codegen = expected.css minus D13, plus D14", t_css),
    ("T2-client01-context", "T2 type policy differences vanish with Client-01's context", t_client01_context),
    ("T2-registry", "T2 every difference known, no stale KNOWN entry", t_registry),
    ("T2-docs", "T2 known differences listed in docs/DECISIONS.md", t_docs),
    ("T2-cli", "T2 cw_model CLI on the Client-01 answers", t_cli),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description="T2: derive Client-01 from its answers and print the diff table against "
                                             "the Client-01 model fixture.")
    ap.add_argument("--verbose", action="store_true", help="show both values of every difference")
    a = ap.parse_args(argv)
    try:
        rows = compare(_fixture(), _build()["model"])
    except C.CwError as e:
        print("error: %s" % e)
        return 2
    text, ok = table(rows, a.verbose)
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
