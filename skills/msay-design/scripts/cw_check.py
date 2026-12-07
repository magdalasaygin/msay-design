#!/usr/bin/env python3
"""msay-design checks: model checks, the spec-vs-Figma round trip and the contrast matrix.

Every check has an ID taken from the spec catalogues (references/checks.md lists them all with the reason and the
fix), a severity per finding and a fix hint:
  error  blocks the build (exit 1)
  warn   needs a designer decision (exit 0, or 1 with --fail-on warn)
  info   for the record

CLI:
  cw_check.py MODEL                      model checks on one model
  cw_check.py MODEL FIGMA_MODEL          round trip first (diff table, K-01), then the model checks on FIGMA_MODEL
Options:
  --answers FILE      answers.json (contrast target, font axes for K-30, D9)
  --target AA|AAA     contrast target (default: answers, then model.meta.contrastTarget, then AA)
  --meta FILE         <css>.meta.json written by cw_tailwind.py: the generator self-check is passed through and the
                      CSS and meta on disk are compared with a fresh generation (TW-A, TW-C)
  --css FILE          the theme CSS on disk (default: the --meta path without .meta.json)
  --accept ID[:TEXT]  accept a documented exception: findings of check ID (whose item or message contains TEXT)
                      become info (repeatable; model.meta.acceptedExceptions works the same way)
  --sync              round trip after the designer edited Figma: differences become warn, not error
  --only IDS          run only these checks (comma list; a prefix such as COL- selects a family)
  --json              JSON instead of the table (compact unless --verbose)
  --out FILE          also write the full JSON result to FILE (cw_report.py --checks reads it)
  --verbose           every finding, with its fix hint
  --fail-on LEVEL     error (default) or warn
  --list              print the check catalogue and exit
  --selftest          run the module selftest
Exit: 0 when nothing fails, 1 when a check fails, 2 on an input error.

Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_common as C  # noqa: E402

SEVERITIES = ("error", "warn", "info")
SEV_RANK = {"error": 0, "warn": 1, "info": 2, "pass": 3, "skipped": 4}
VERIFIED_SOURCES = ("figma", "figma-verified")
OUTPUT_LIMIT = 3900                      # bytes of compact output (BLUEPRINT 7: under 4 KB unless --verbose)

# Contrast thresholds (D11; WCAG 2.2). Non-text is 3:1 at either target (1.4.11 has no AAA level).
TARGETS = {"AA": {"text": 4.5, "large": 3.0, "nontext": 3.0}, "AAA": {"text": 7.0, "large": 4.5, "nontext": 3.0}}
LARGE_TEXT_PX = 24.0                     # 24px regular as rendered (color.md 3.3)
BASE_SURFACES = ["surface/page", "surface/subtle", "surface/muted", "surface/raised"]   # the light surfaces (3.4)
BRAND_SURFACES = ("surface/brand", "surface/accent")
WHITE = {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0}

HOUSE_STYLES = {"display": ["XL", "LG", "MD"], "heading": ["2XL", "XL", "LG", "MD", "SM", "XS"],
                "body": ["XL", "LG", "MD", "SM", "XS"], "label": ["LG", "MD", "SM"], "overline": ["MD", "SM"],
                "mono": ["MD", "SM"]}                                    # D7; type.md F-7..F-9
ROLE_TITLE = dict(zip(C.TYPE_ROLES, C.STYLE_ROLES))
WEIGHT_NAMES = {"thin": 100, "extralight": 200, "light": 300, "regular": 400, "medium": 500, "semibold": 600,
                "bold": 700, "extrabold": 800, "black": 900}
WEIGHT_STYLES = {100: "thin", 200: "extralight", 300: "light", 400: "regular", 500: "medium", 600: "semibold",
                 700: "bold", 800: "extrabold", 900: "black"}
TRACKING_VALUES = {"tightest": -4, "tighter": -3, "tight": -2, "snug": -1, "normal": 0, "wide": 8}   # D7; critique 4
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}

# Viewports for the D30 invariant (T-C13): from 320 wide and 480 tall upwards, band edges included.
D30_WIDTHS = [320, 360, 375, 390, 414, 430, 480, 600, 767, 768, 800, 834, 960, 1024, 1199, 1200, 1280, 1366, 1440,
              1536, 1680, 1920, 2560, 3440, 3840, 5120, 6016]
D30_HEIGHTS = [480, 540, 568, 600, 640, 720, 800, 900, 1080, 1440, 2160]

NUM_RE = r"-?\d+(?:\.\d+)?"
PLACEMENT_RE = re.compile(r"\b(do not|don't|never|avoid|instead|not on|not for|off)\b", re.I)
LARGE_RE = re.compile(r"\blarge\b", re.I)


# ---------------------------------------------------------------------------------------------------------------
# Colour maths (color.md 3.1: WCAG 2.x from the resolved hex values; translucent colours composited first)
# ---------------------------------------------------------------------------------------------------------------

def _q(c):
    """Quantise to the 8-bit hex the descriptions show."""
    return {"r": round(c["r"] * 255) / 255.0, "g": round(c["g"] * 255) / 255.0, "b": round(c["b"] * 255) / 255.0,
            "a": float(c.get("a", 1))}


def _lin(x):
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def _lum(c):
    return 0.2126 * _lin(c["r"]) + 0.7152 * _lin(c["g"]) + 0.0722 * _lin(c["b"])


def over(fg, bg):
    """fg composited over an opaque bg (alpha × fg + (1 − alpha) × bg)."""
    a = fg["a"]
    return dict({k: a * fg[k] + (1 - a) * bg[k] for k in "rgb"}, a=1.0)


def solid(c, backdrop=None):
    """An opaque colour: c quantised, composited over the backdrop (white by default) when translucent."""
    q = _q(c)
    if q["a"] < 1:
        b = _q(backdrop or WHITE)
        if b["a"] < 1:
            b = over(b, WHITE)
        q = over(q, b)
    return q


def luminance(c, backdrop=None):
    """Relative luminance of a colour (composited over the backdrop when translucent)."""
    return _lum(solid(c, backdrop))


def contrast(fg, bg, backdrop=None):
    """WCAG contrast ratio of fg on bg. A translucent bg is composited over the backdrop (the page), a translucent fg
    over the bg."""
    b = solid(bg, backdrop)
    f = _q(fg)
    if f["a"] < 1:
        f = over(f, b)
    l1, l2 = _lum(f), _lum(b)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def same_colour(a, b, backdrop=None):
    return contrast(a, b, backdrop) < 1.005


def hexa(c):
    """'#RRGGBB' or '#RRGGBB@NN%' for a translucent colour."""
    h = C.rgba_to_hex(c)
    return h if c.get("a", 1) >= 1 else "%s@%s%%" % (h, C.fmt(c["a"] * 100, 1))


# ---------------------------------------------------------------------------------------------------------------
# Registry and results
# ---------------------------------------------------------------------------------------------------------------

CHECKS = []          # [{id, group, title, refs, fix, fn}] in run order


def check(cid, group, title, refs, fix):
    def deco(fn):
        CHECKS.append({"id": cid, "group": group, "title": title, "refs": refs, "fix": fix, "fn": fn})
        return fn
    return deco


class Out:
    def __init__(self, cid):
        self.cid, self.items = cid, []

    def add(self, sev, item, msg, fix=None, **data):
        f = {"check": self.cid, "severity": sev, "item": item, "message": msg}
        if fix:
            f["fix"] = fix
        if data:
            f["data"] = data
        self.items.append(f)

    def error(self, item, msg, fix=None, **data):
        self.add("error", item, msg, fix, **data)

    def warn(self, item, msg, fix=None, **data):
        self.add("warn", item, msg, fix, **data)

    def info(self, item, msg, fix=None, **data):
        self.add("info", item, msg, fix, **data)


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _is_rgba(x):
    return isinstance(x, dict) and set(x) == {"r", "g", "b", "a"}


def _eq(a, b, tol=1e-6):
    return _num(a) and _num(b) and abs(float(a) - float(b)) <= tol


def clauses(text):
    """The clauses of a description without its trailing Tailwind hint, split at '. ' and '; '."""
    body = text or ""
    i = body.rfind("Tailwind: ")
    if i >= 0:
        body = body[:i]
    return [c.strip() for c in re.split(r"(?<=[.;])\s+", body) if c.strip()]


def hint_of(desc):
    """The classes of the closing Tailwind hint of a variable or effect style, or None."""
    i = (desc or "").rfind("Tailwind: ")
    if i < 0:
        return None
    return desc[i + len("Tailwind: "):].strip().rstrip(".")


def body_of(desc):
    i = (desc or "").rfind("Tailwind: ")
    return desc[:i].rstrip() if i >= 0 else (desc or "")


# ---------------------------------------------------------------------------------------------------------------
# Context: one model with its lookups
# ---------------------------------------------------------------------------------------------------------------

class Ctx:
    def __init__(self, model, answers=None, target=None, spec=None, meta_path=None, css_path=None, sync=False):
        self.m = model
        self.spec = spec
        self.sync = sync
        self.meta_path, self.css_path = meta_path, css_path
        self.raw_answers = answers
        self.answers = C.apply_defaults(answers)[0] if answers else None
        self.schema = C.schema_errors(model, C.load_schema("model"))
        self.ok = not self.schema
        self.validation = self.schema if self.schema else C.validate_model(model, strict=True)
        if not self.ok:
            return
        self.colls = model["collections"]
        self.by_role = {c["role"]: c for c in self.colls}
        self.by_name = {c["name"]: c for c in self.colls}
        self.index = C.var_index(model)
        self.coll_modes = {c["name"]: c["modes"] for c in self.colls}
        theme = self.by_role.get("theme")
        self.theme_modes = list(theme["modes"]) if theme else ["Light"]
        resp = self.by_role.get("responsive")
        self.bands = list(resp["modes"]) if resp else list(C.BAND_MODES)
        self.source = model.get("source")
        self.is_figma = self.source in VERIFIED_SOURCES
        meta = model.get("meta") or {}
        t = target or ((self.answers or {}).get("contrast") or {}).get("target") or meta.get("contrastTarget") or "AA"
        self.target = t if t in TARGETS else "AA"
        self.th = TARGETS[self.target]
        self.cg = model.get("codegen") or {}
        self.floor = self.cg.get("smallTextFloor")
        self.theme_names = [v["name"] for v in self.vars("theme")]
        self.theme_set = set(self.theme_names)
        self.all_names = {v["name"] for c in self.colls for v in c["variables"]}
        self.css_names = {}
        for c in self.colls:
            for v in c["variables"]:
                nm = C.css_name_from_web(v.get("web"))
                if nm:
                    self.css_names.setdefault(nm, (c["name"], v["name"]))
        self._band_rows = None

    # -- lookups -----------------------------------------------------------------------------------------------
    def vars(self, role):
        c = self.by_role.get(role)
        return list(c["variables"]) if c else []

    def coll(self, role):
        return self.by_role.get(role)

    def var(self, coll_name, name):
        return self.index.get((coll_name, name))

    def resolve(self, reference, modes):
        try:
            return C.resolve(self.m, reference, tuple(modes), self.index, self.coll_modes)
        except C.CwError:
            return None, None

    def number(self, reference, mode):
        """A FLOAT token resolved in a band (or Value) mode, or None."""
        ctx = (mode,) + tuple(self.theme_modes[:1])
        _, raw = self.resolve(reference, ctx)
        return float(raw) if _num(raw) else None

    def text(self, reference, mode):
        _, raw = self.resolve(reference, (mode,) + tuple(self.theme_modes[:1]))
        return raw if isinstance(raw, str) else None

    def per_band(self, reference):
        """{band: number} for a Responsive token (None values when unresolved)."""
        return {m: self.number(reference, m) for m in self.bands}

    def color(self, name, mode):
        """A Theme token resolved in a Theme mode -> rgba, or None."""
        _, raw = self.resolve("Theme:" + name, (mode,))
        return raw if _is_rgba(raw) else None

    def prim_value(self, name):
        v = self.var("Primitives", name)
        if not v:
            return None
        return v["values"].get("Value", next(iter(v["values"].values())))

    def desc(self, coll_name, name):
        v = self.var(coll_name, name)
        return (v or {}).get("description") or ""

    def surfaces(self):
        return [n for n in self.theme_names if n.startswith("surface/")]

    def base(self):
        return [s for s in BASE_SURFACES if s in self.theme_set]

    def page(self, mode):
        return self.color("surface/page", mode) or WHITE

    # -- bands and root scaling (D4, D10; layout.md 2.2) -------------------------------------------------------
    def band_rows(self):
        """[{mode, bp, ref, lo, hi, safe, unit, guard, variant}] in codegen (mobile-first) order."""
        if self._band_rows is not None:
            return self._band_rows
        rs = ((self.cg.get("base") or {}).get("rootScaling")) or {}
        rows = []
        for b in self.cg.get("bands") or [{"mode": m, "breakpoint": None} for m in C.BANDS_MOBILE_FIRST]:
            mode = b["mode"]

            def num(key, fallback, mode=mode):
                r = rs.get(key) or ("Responsive:scale/" + fallback)
                return self.number(r, mode)
            bp, variant = None, None
            if b.get("breakpoint"):
                bp = self.number(b["breakpoint"], "Value")
                variant = b["breakpoint"].split("/")[-1]
            rows.append({"mode": mode, "bp": bp, "variant": variant, "guard": bool(b.get("heightGuard")),
                         "unit": num("unit", "unit"), "ref": num("referenceWidth", "reference-width"),
                         "lo": num("minWidth", "min-width"), "hi": num("maxWidth", "max-width"),
                         "safe": num("safeHeight", "safe-height")})
        self._band_rows = rows
        return rows

    def band_for_width(self, w):
        rows = self.band_rows()
        cur = rows[0]
        for r in rows[1:]:
            if r["bp"] is not None and w >= r["bp"]:
                cur = r
        return cur

    def root_at(self, w, h):
        """(band row, root font size px) at a viewport (the theme CSS formula, the guard has no floor, D10)."""
        r = self.band_for_width(w)
        unit = r["unit"] or C.DESIGN_UNIT_PX
        root = min(max(w, r["lo"]), r["hi"]) / (r["ref"] / unit)
        if r["guard"] and r["safe"]:
            root = min(root, h / (r["safe"] / unit))
        return r, root

    def columns(self):
        return {m: self.number("Responsive:grid/columns", m) for m in self.bands}


# ---------------------------------------------------------------------------------------------------------------
# Shared derivations used by the checks and by cw_report.py
# ---------------------------------------------------------------------------------------------------------------

def large_text_threshold(ctx):
    """The large-text threshold in Figma px (color.md 3.3): the smallest type size that renders at 24px or more at
    the narrow end of every band, and the Desktop viewport height above which it holds under the ultrawide guard."""
    rows = [r for r in ctx.band_rows() if r["ref"] and r["lo"]]
    if not rows:
        return None
    factor = min(r["lo"] / r["ref"] for r in rows)
    need = LARGE_TEXT_PX / factor
    sizes = sorted({float(v["values"]["Value"]) for v in ctx.vars("primitives")
                    if v["name"].startswith("font-size/") and _num(v["values"].get("Value"))})
    if not sizes:
        sizes = sorted({x for v in ctx.vars("responsive") if v["name"].startswith("font-size/")
                        for x in ctx.per_band("Responsive:" + v["name"]).values() if x})
    size = next((s for s in sizes if s >= need - 1e-9), None)
    guard = next((r for r in rows if r["guard"] and r["safe"]), None)
    min_h = math.ceil(LARGE_TEXT_PX * guard["safe"] / size - 1e-9) if (guard and size) else None
    return {"factor": factor, "exactPx": need, "sizePx": size, "minHeightPx": min_h,
            "narrowest": min(rows, key=lambda r: r["lo"] / r["ref"])["mode"]}


def span_hint(n, rows):
    """The col-span hint for span n (layout.md lesson 4; tailwind.md E2): a numeric class only where the band has
    at least n columns. rows = [(variant or None, columns)] mobile first, e.g. [(None, 4), ('tablet', 8),
    ('desktop', 12)]."""
    base_cols = rows[0][1]
    if n <= base_cols:
        return "col-span-%d" % n
    out = ["col-span-full"]
    for variant, cols in rows[1:]:
        if n <= cols:
            if n < max(c for _, c in rows) or variant != rows[-1][0]:
                out.append("%s:col-span-%d" % (variant, n))
            break
    return " ".join(out)


def contrast_pairs(ctx):
    """[(fg, bg, kind)] for every pair the policy checks (color.md 3.4; D11, D25, D26). kind: text, nontext,
    exempt-disabled or exempt-decorative. focus/ring on surface/brand is left to COL-12 (D25 option A)."""
    has = ctx.theme_set
    base = ctx.base()
    out = []

    def add(fg, bgs, kind):
        for bg in bgs:
            if fg in has and bg in has and (fg, bg, kind) not in out:
                out.append((fg, bg, kind))
    for n in ctx.theme_names:
        p = n.split("/")
        g, leaf = p[0], p[-1]
        if g == "text" and len(p) == 2:
            if leaf == "disabled":
                add(n, base, "exempt-disabled")
            elif leaf == "placeholder":
                add(n, ["field/bg", "field/bg-hover"], "text")
            elif leaf == "inverse":
                add(n, ["surface/inverse"], "text")
            elif leaf.startswith("on-"):
                add(n, ["surface/" + leaf[3:]], "text")
            else:
                add(n, base, "text")
                if leaf in ("brand", "brand-strong", "accent", "accent-strong"):
                    add(n, ["surface/inverse"], "text")          # brand text on inverse (3.4 #4)
                if leaf in C.STATUS_ALL:
                    add(n, ["surface/%s-subtle" % leaf], "text")
                if leaf == "primary":
                    add(n, ["field/bg", "field/bg-hover"], "text")
        elif g == "icon" and len(p) == 2:
            if leaf.startswith("on-"):
                add(n, ["surface/" + leaf[3:]], "nontext")
            else:
                add(n, base, "nontext")
                if leaf in ("brand", "accent"):
                    add(n, ["surface/inverse"], "nontext")
                if leaf in C.STATUS_ALL:
                    add(n, ["surface/%s-subtle" % leaf], "nontext")
        elif g == "border" and len(p) == 2:
            if leaf in ("subtle", "default"):
                add(n, base, "exempt-decorative")              # decorative borders are exempt (D26)
            else:
                add(n, base, "nontext")
                if leaf in C.STATUS_ALL:
                    add(n, ["surface/%s-subtle" % leaf], "nontext")
        elif g == "action" and len(p) == 3:
            grp = p[1]
            if leaf == "fg":
                bgs = ["action/%s/%s" % (grp, s) for s in ("bg", "bg-hover", "bg-pressed")]
                add(n, bgs, "exempt-disabled" if grp == "disabled" else "text")
            elif leaf.startswith("border"):
                add(n, ["surface/page"], "exempt-disabled" if grp == "disabled" else "exempt-decorative")
        elif g == "field" and leaf.startswith("border"):
            if leaf == "border-disabled":
                add(n, ["surface/page"], "exempt-disabled")
            else:
                add(n, base + ["field/bg"], "nontext")
        elif n == "focus/ring":
            add(n, [s for s in ctx.surfaces() if s != "surface/brand"] + ["field/bg", "action/primary/bg"], "nontext")
        elif n == "selection/fg":
            add(n, ["selection/bg"], "text")
        elif n == "overlay/hairline":
            add(n, base, "exempt-decorative")
    return out


def named_surfaces(clause, ctx, mode):
    """Theme background names a clause names: 'surface/page, subtle and muted', 'the light surfaces', 'on white'."""
    out = set()
    for m in re.finditer(r"(?<![\w-])((?:surface|field|selection|action)/[a-z0-9]+(?:[-/][a-z0-9]+)*)", clause):
        out.add(m.group(1))
    for m in re.finditer(r"surface/[a-z0-9-]+((?:,\s*[a-z0-9-]+)*(?:,?\s+(?:and|or)\s+[a-z0-9-]+)?)", clause):
        for w in re.findall(r"[a-z0-9-]+", m.group(1)):
            if w not in ("and", "or") and "surface/" + w in ctx.theme_set:
                out.add("surface/" + w)
    if re.search(r"\blight surfaces\b", clause):
        out |= set(ctx.base())
    if re.search(r"\bon white\b", clause):
        out |= {s for s in ctx.base() if (ctx.color(s, mode) and C.rgba_to_hex(ctx.color(s, mode)) == "#FFFFFF")}
    return out


def rule_for(desc, bg, ctx, mode):
    """'large' when the description has a large-only rule naming bg, 'placement' for a placement rule naming bg,
    'large-unnamed' for a large-only rule naming no surface, else None (D26)."""
    unnamed = False
    for cl in clauses(desc):
        named = named_surfaces(cl, ctx, mode)
        if LARGE_RE.search(cl):
            if bg in named:
                return "large"
            if not named:
                unnamed = True
        if bg in named and PLACEMENT_RE.search(cl):
            return "placement"
    return "large-unnamed" if unnamed else None


def contrast_matrix(ctx):
    """Every checked pair in every Theme mode with its ratio and verdict (D11, D25, D26; color.md 3.4-3.7):
    [{mode, fg, bg, kind, ratio, need, verdict, rule}] where verdict is pass, large, placement, exempt, warn or fail
    and rule says which description rule settles a non-pass."""
    rows = []
    th = ctx.th
    for mode in ctx.theme_modes:
        page = ctx.page(mode)
        for fg, bg, kind in contrast_pairs(ctx):
            fc, bc = ctx.color(fg, mode), ctx.color(bg, mode)
            if not fc or not bc:
                continue
            r = contrast(fc, bc, page)
            need = th["text"] if kind == "text" else (th["nontext"] if kind == "nontext" else None)
            row = {"mode": mode, "fg": fg, "bg": bg, "kind": kind, "ratio": r, "need": need, "verdict": "pass",
                   "rule": None, "fgHex": hexa(fc), "bgHex": hexa(bc)}
            if kind.startswith("exempt"):
                row["verdict"] = "exempt"
            elif r < need:
                rule = rule_for(ctx.desc("Theme", fg), bg, ctx, mode)
                large_ok = kind == "text" and r >= th["large"]
                if large_ok and rule == "large":
                    row["verdict"], row["rule"] = "large", "large-only rule names this surface"
                elif rule == "placement":
                    row["verdict"], row["rule"] = "placement", "placement rule in the description"
                elif large_ok and rule in ("large-unnamed",):
                    row["verdict"], row["rule"] = "warn", "large-only rule names no surface (D26)"
                elif large_ok:
                    row["verdict"], row["rule"] = "fail", "large text only, but no rule says so"
                else:
                    row["verdict"] = "fail"
            rows.append(row)
    return rows


def type_rows(ctx):
    """Per text style: role, size key, per-band font size / line height, weight, tracking and whether the
    small-text floor applies (used by T-C13 and the report)."""
    rows = []
    for s in ctx.m.get("textStyles", []):
        b = s.get("bound") or {}
        fs = {m: ctx.number(b["fontSize"], m) for m in ctx.bands} if b.get("fontSize") else {}
        lh = {m: ctx.number(b["lineHeight"], m) for m in ctx.bands} if b.get("lineHeight") else {}
        w = ctx.number(b["fontWeight"], ctx.bands[0]) if b.get("fontWeight") else None
        fam = ctx.text(b["fontFamily"], ctx.bands[0]) if b.get("fontFamily") else None
        rows.append({"style": s["name"], "role": s["name"].split("/")[0].lower(), "fontSize": fs, "lineHeight": lh,
                     "weight": w, "family": fam, "tracking": (s.get("letterSpacing") or {}).get("value"),
                     "upper": s.get("textCase") == "UPPER",
                     "floor": {m: C.floor_applies(fs[m], ctx.floor) for m in fs if fs[m] is not None}})
    return rows


def rendered_size(ctx, row, w, h):
    band, root = ctx.root_at(w, h)
    size = row["fontSize"].get(band["mode"])
    if size is None:
        return None
    px = size * root / (band["unit"] or C.DESIGN_UNIT_PX)
    if ctx.floor and C.floor_applies(size, ctx.floor):
        px = max(px, float(ctx.floor["floorPx"]))
    return px


# ---------------------------------------------------------------------------------------------------------------
# Expected scopes (house-rules 3; figma.md 1.4; layout.md lesson 6)
# ---------------------------------------------------------------------------------------------------------------

FILL = {"FRAME_FILL", "SHAPE_FILL"}


def expected_scopes(role, name, effect_bound=False, icon_font=False):
    """The house scopes of a token (figma.md 1.4). icon_font: the project's icon library is an icon font (D14,
    Material Symbols), whose glyphs are text nodes in Figma, so icon/size/* also binds the font size."""
    p = name.split("/")
    g, leaf = p[0], p[-1]
    if role == "primitives":
        return {"EFFECT_COLOR"} if effect_bound else set()   # only the alpha both shadow styles bind (figma.md 1.4)
    if role == "theme":
        if g == "surface":
            return set(FILL)
        if g == "text":
            return {"SHAPE_FILL", "TEXT_FILL", "STROKE_COLOR"} if leaf in ("link", "link-hover") else {"TEXT_FILL"}
        if g == "border":
            return FILL | {"STROKE_COLOR"} if leaf in ("subtle", "default", "contrast") else {"STROKE_COLOR"}
        if g == "icon":
            return {"SHAPE_FILL", "STROKE_COLOR"}
        if g == "action":
            if leaf.startswith("bg"):
                return set(FILL)
            if leaf == "fg":
                return {"SHAPE_FILL", "TEXT_FILL", "STROKE_COLOR"}
            if leaf.startswith("border"):
                return {"STROKE_COLOR"}
        if g == "field":
            return set(FILL) if leaf.startswith("bg") else ({"STROKE_COLOR"} if leaf.startswith("border") else None)
        if name == "focus/ring":
            return {"STROKE_COLOR"}
        if name == "overlay/scrim":
            return set(FILL)
        if name == "overlay/hairline":
            return FILL | {"STROKE_COLOR"}
        if name == "selection/bg":
            return set(FILL)
        if name == "selection/fg":
            return {"TEXT_FILL"}
        return None
    if role == "responsive":
        if g == "scale":
            return {"WIDTH_HEIGHT"} if leaf in ("reference-width", "reference-height") else set()   # D10
        if g == "grid":
            return {"WIDTH_HEIGHT"} if leaf == "container" else set()
        if g in ("col-span", "max-width", "layout"):
            return {"WIDTH_HEIGHT"}
        if g in ("padding", "gap"):
            return {"GAP"}
        return {"font-family": {"FONT_FAMILY"}, "font-weight": {"FONT_WEIGHT"}, "font-size": {"FONT_SIZE"},
                "line-height": {"LINE_HEIGHT"}}.get(g)
    if role == "component":
        if name == "hotspot/halo":
            return set()                                           # reference only (figma.md 1.4)
        if name == "divider/width":
            return {"WIDTH_HEIGHT", "STROKE_FLOAT"}
        if g == "icon" and len(p) == 3 and p[1] == "size" and icon_font:
            return {"WIDTH_HEIGHT", "FONT_SIZE"}                   # glyphs are text nodes (D14)
        segs = p[1:] or p
        if any(s in ("height", "size") for s in segs):
            return {"WIDTH_HEIGHT"}
        if any(s.startswith("padding") or s == "gap" or s.endswith("offset") for s in segs):
            return {"GAP"}
        if any(s.startswith("radius") for s in segs):
            return {"CORNER_RADIUS"}
        if any(s == "width" or s.endswith("-width") for s in segs):
            return {"STROKE_FLOAT"}
        return None
    return None


# Utility families allowed by each scope (tailwind.md E3).
_SCOPE_FAMILIES = {
    "WIDTH_HEIGHT": {"w", "h", "size", "min-w", "max-w", "min-h", "max-h", "basis", "inset", "top", "bottom", "left",
                     "right", "col-span"},
    "GAP": {"p", "px", "py", "pt", "pb", "pl", "pr", "ps", "pe", "gap", "gap-x", "gap-y", "space-x", "space-y", "m",
            "mx", "my", "mt", "mb", "ml", "mr", "outline-offset", "underline-offset", "ring-offset", "scroll-p",
            "scroll-m", "indent"},
    "CORNER_RADIUS": {"rounded", "rounded-t", "rounded-b", "rounded-l", "rounded-r", "rounded-tl", "rounded-tr",
                      "rounded-bl", "rounded-br", "rounded-s", "rounded-e"},
    "STROKE_FLOAT": {"border", "border-x", "border-y", "border-t", "border-b", "border-l", "border-r", "border-s",
                     "border-e", "outline", "ring", "decoration", "stroke", "divide-x", "divide-y"},
    "FONT_SIZE": {"text"}, "LINE_HEIGHT": {"leading"}, "FONT_FAMILY": {"font"}, "FONT_WEIGHT": {"font"},
    "LETTER_SPACING": {"tracking"},
    "FRAME_FILL": {"bg"}, "SHAPE_FILL": {"bg", "fill", "text"}, "TEXT_FILL": {"text", "decoration", "placeholder"},
    "STROKE_COLOR": {"border", "border-x", "border-y", "border-t", "border-b", "border-l", "border-r", "border-s",
                     "border-e", "outline", "ring", "stroke", "divide", "decoration", "text"},
    "EFFECT_COLOR": {"shadow"}, "EFFECT_FLOAT": {"shadow", "blur"},
}
_FAMILIES = sorted({f for fs in _SCOPE_FAMILIES.values() for f in fs} | {
    "accent", "caret", "from", "via", "to", "tracking", "leading", "shadow", "grid-cols", "col-span"},
    key=len, reverse=True)
_LENGTH_FAMILIES = ("border", "outline", "ring", "decoration")     # need length: for a width (layout.md lesson 15)
_NAMESPACES = {   # namespace utility family -> CSS name prefixes it looks up, in Tailwind's order
    "bg": ("--background-color-", "--color-"), "text": ("--text-color-", "--color-", "--text-"),
    "border": ("--border-color-", "--color-"), "outline": ("--color-",), "ring": ("--color-",),
    "fill": ("--color-",), "stroke": ("--color-",), "decoration": ("--color-",), "divide": ("--color-",),
    "accent": ("--color-",), "caret": ("--color-",), "placeholder": ("--color-",),
    "font": ("--font-", "--font-weight-"), "max-w": ("--container-",), "shadow": ("--shadow-",),
    "tracking": ("--tracking-",), "leading": ("--leading-",), "rounded": ("--radius-",),
}
_STRUCTURAL = re.compile(r"^(col-span-(\d+|full)|grid-cols-\d+|uppercase|lowercase|capitalize|normal-case|underline|"
                         r"no-underline|italic|not-italic|truncate|sr-only)$")


def split_variants(cls):
    """'hover:bg-x' -> (['hover'], 'bg-x'); colons inside (...) are kept."""
    parts, depth, cur = [], 0, ""
    for ch in cls:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == ":" and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    return parts, cur


def parse_utility(util):
    """(family, key, css var or None, has length:) for one utility without variants."""
    m = re.match(r"^([a-z][a-z-]*?)-\((?:(length|color|number|percentage):)?(--[a-z0-9-]+)\)$", util)
    if m:
        return m.group(1), None, m.group(3), m.group(2) == "length"
    for fam in _FAMILIES:
        if util.startswith(fam + "-"):
            return fam, util[len(fam) + 1:], None, False
    return None, util, None, False


# ---------------------------------------------------------------------------------------------------------------
# Structure
# ---------------------------------------------------------------------------------------------------------------

@check("K-02", "structure", "Model integrity", "principles K-02, K-11; figma L10; tailwind 14.4",
       "Fix the named item in the model, or re-run cw_model.py; nothing else is trusted until the model validates.")
def _k02(ctx, out):
    for e in ctx.validation:
        if ": description: " in e:
            continue                                            # descriptions are K-10
        m = re.match(r"^(\$[^:]*|[A-Za-z]+:[^ ]+|text style [^:]+|effect style [^:]+|grid style [^:]+)", e)
        out.error(m.group(1) if m else "model", e)


@check("CW-D18", "structure", "Model source (D18)", "D18; tailwind 14.1",
       "Build in Figma, run cw_figma.py verify and compare, then check figma-model.json.")
def _d18(ctx, out):
    src = ctx.source
    if ctx.spec is not None:
        if src not in VERIFIED_SOURCES:
            out.error("source", "the second model has source %r; the round trip needs the model Figma confirmed "
                                "(figma or figma-verified)" % src)
        else:
            out.info("source", "model confirmed by Figma (%s): the theme CSS may be generated from it" % src)
    elif src == "spec":
        out.info("source", "spec model: these are pre-build checks; the theme CSS needs a model Figma has confirmed "
                           "(figma or figma-verified)")
    elif src not in VERIFIED_SOURCES:
        out.error("source", "unknown model source %r" % src)


# ---------------------------------------------------------------------------------------------------------------
# Round trip (K-01)
# ---------------------------------------------------------------------------------------------------------------

def _val_eq(a, b):
    if C.is_alias(a) or C.is_alias(b):
        return C.is_alias(a) and C.is_alias(b) and a["alias"] == b["alias"]
    if _is_rgba(a) and _is_rgba(b):
        return all(abs(float(a[k]) - float(b[k])) <= 0.002 for k in "rgba")
    if _num(a) and _num(b):
        return abs(float(a) - float(b)) <= 1e-4 * max(1.0, abs(float(a)))
    return a == b


def _show(x, n=48):
    if C.is_alias(x):
        s = "@" + x["alias"]
    elif _is_rgba(x):
        s = hexa(x)
    elif isinstance(x, (dict, list)):
        s = json.dumps(x, ensure_ascii=False, sort_keys=True)
    else:
        s = str(x)
    return s if len(s) <= n else s[:n - 1] + "…"


def diff_models(spec, fig):
    """Spec vs Figma: [{severity, kind, item, field, spec, figma}]. Missing in Figma and value differences are
    errors; items that exist only in Figma are warnings (the designer's own, or left over)."""
    rows = []

    def row(sev, kind, item, field, a, b):
        rows.append({"severity": sev, "kind": kind, "item": item, "field": field, "spec": _show(a), "figma": _show(b)})
    sc = {c.get("name"): c for c in spec.get("collections") or []}
    fc = {c.get("name"): c for c in fig.get("collections") or []}
    for name in list(sc) + [n for n in fc if n not in sc]:
        a, b = sc.get(name), fc.get(name)
        if a is None:
            row("warn", "collection", name, "exists", "-", "only in Figma")
            continue
        if b is None:
            row("error", "collection", name, "exists", "spec", "missing in Figma")
            continue
        if a.get("modes") != b.get("modes"):
            row("error", "collection", name, "modes", a.get("modes"), b.get("modes"))
        av = {v["name"]: v for v in a.get("variables") or []}
        bv = {v["name"]: v for v in b.get("variables") or []}
        for vn, v in av.items():
            item = "%s:%s" % (name, vn)
            w = bv.get(vn)
            if w is None:
                row("error", "variable", item, "exists", "spec", "missing in Figma")
                continue
            for f in ("type", "web", "description"):
                if v.get(f) != w.get(f):
                    row("error", "variable", item, f, v.get(f), w.get(f))
            if sorted(v.get("scopes") or []) != sorted(w.get("scopes") or []):
                row("error", "variable", item, "scopes", sorted(v.get("scopes") or []), sorted(w.get("scopes") or []))
            if bool(v.get("hidden")) != bool(w.get("hidden")):
                row("error", "variable", item, "hidden", bool(v.get("hidden")), bool(w.get("hidden")))
            for mode in a.get("modes") or []:
                x, y = (v.get("values") or {}).get(mode), (w.get("values") or {}).get(mode)
                if not _val_eq(x, y):
                    row("error", "variable", item, "value " + mode, x, y)
        for vn in bv:
            if vn not in av:
                row("warn", "variable", "%s:%s" % (name, vn), "exists", "-", "only in Figma")
    for key, kind, fields in (("textStyles", "text style", ("fontFamily", "fontStyle", "fontSize", "lineHeight",
                                                             "letterSpacing", "textCase", "textDecoration", "bound",
                                                             "description")),
                              ("effectStyles", "effect style", ("layers", "description")),
                              ("gridStyles", "grid style", ("layoutGrids", "description"))):
        a = {s["name"]: s for s in spec.get(key) or []}
        b = {s["name"]: s for s in fig.get(key) or []}
        for n, s in a.items():
            t = b.get(n)
            if t is None:
                row("error", kind, n, "exists", "spec", "missing in Figma")
                continue
            for f in fields:
                x, y = s.get(f), t.get(f)
                if f in ("layers", "layoutGrids"):
                    if not _deep_eq(x, y):
                        row("error", kind, n, f, x, y)
                elif _num(x) and _num(y):
                    if not _val_eq(x, y):
                        row("error", kind, n, f, x, y)
                elif isinstance(x, dict) and isinstance(y, dict) and f != "bound":
                    if not _deep_eq(x, y):
                        row("error", kind, n, f, x, y)
                elif x != y:
                    row("error", kind, n, f, x, y)
        for n in b:
            if n not in a:
                row("warn", kind, n, "exists", "-", "only in Figma")
    return rows


def _deep_eq(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        if _is_rgba(a) and _is_rgba(b):
            return _val_eq(a, b)
        keys = set(a) | set(b)
        return all(_deep_eq(a.get(k), b.get(k)) for k in keys if k != "id")
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_deep_eq(x, y) for x, y in zip(a, b))
    if _num(a) and _num(b):
        return _val_eq(a, b)
    return a == b


@check("K-01", "structure", "Round trip: spec vs Figma", "principles K-01; D18; BLUEPRINT 5 step 6",
       "Re-run the failed build chunk (or cw_figma.py dump --names for the items) and verify again; with --sync, "
       "copy the designer's Figma edits back into the spec.")
def _k01(ctx, out):
    if ctx.spec is None:
        return
    for r in diff_models(ctx.spec, ctx.m):
        sev = "warn" if ctx.sync and r["severity"] == "error" else r["severity"]
        out.add(sev, r["item"], "%s: spec %s, Figma %s" % (r["field"], r["spec"], r["figma"]), **{"row": r})


# ---------------------------------------------------------------------------------------------------------------
# Naming, syntax and order
# ---------------------------------------------------------------------------------------------------------------

@check("K-03", "naming", "Name = value", "principles K-03; D4, D7",
       "Rename the primitive after its value (px_segment) or fix the value; named steps keep the house values.")
def _k03(ctx, out):
    prim_by = {v["name"]: v for v in ctx.vars("primitives")}
    for v in ctx.vars("primitives"):
        n, p = v["name"], v["name"].split("/")
        g, leaf = p[0], p[-1]
        val = v["values"].get("Value")
        item = "Primitives:" + n
        if g in ("spacing", "radius", "border-width", "font-size", "line-height") and leaf != "full":
            num = C.segment_px(leaf)
            if num is None:
                out.error(item, "a raw %s primitive is named by its px value" % g)
            elif not _eq(val, num):
                out.error(item, "named %s but its value is %s" % (C.fmt(num), _show(val)))
        elif g == "radius" and leaf == "full" and not _eq(val, 9999):
            out.error(item, "radius/full is 9999 in Figma, has %s" % _show(val))
        elif g == "color" and len(p) == 3 and p[1].endswith("-alpha"):
            base = prim_by.get("color/" + p[1][:-len("-alpha")])
            num = C.segment_px(leaf)
            if not _is_rgba(val) or num is None or abs(val["a"] - num / 100.0) > 0.005:
                out.error(item, "alpha %s does not match the name (%s%%)" % (_show(val), leaf))
            elif base and _is_rgba(base["values"].get("Value")) and \
                    C.rgba_to_hex(base["values"]["Value"]) != C.rgba_to_hex(val):
                out.error(item, "colour %s differs from %s" % (C.rgba_to_hex(val), base["name"]))
        elif n == "color/transparent" and (not _is_rgba(val) or val["a"] != 0):
            out.error(item, "transparent must have alpha 0")
        elif n in ("color/white", "color/black") and _is_rgba(val):
            want = "#FFFFFF" if leaf == "white" else "#000000"
            if C.rgba_to_hex(val) != want or val["a"] != 1:
                out.error(item, "is %s, the name says %s" % (hexa(val), want))
        elif g == "font-weight":
            if leaf not in WEIGHT_NAMES:
                out.warn(item, "no standard weight is named %s" % leaf)
            elif not _eq(val, WEIGHT_NAMES[leaf]):
                out.error(item, "%s is %d, has %s" % (leaf, WEIGHT_NAMES[leaf], _show(val)))
        elif g == "letter-spacing":
            if leaf not in TRACKING_VALUES:
                out.warn(item, "no house tracking step is named %s" % leaf)
            elif not _eq(val, TRACKING_VALUES[leaf]):
                out.error(item, "the house value of %s is %s%%, has %s" % (leaf, TRACKING_VALUES[leaf], _show(val)))
        elif g == "breakpoint" and leaf in C.BREAKPOINTS and not _eq(val, C.BREAKPOINTS[leaf]):
            out.error(item, "breakpoint %s is %dpx (D4), has %s" % (leaf, C.BREAKPOINTS[leaf], _show(val)))
    for v in ctx.vars("responsive"):
        p = v["name"].split("/")
        if p[0] in ("padding", "gap") and len(p) == 2 and C.segment_px(p[1]) is not None:
            d = ctx.number("Responsive:" + v["name"], "Desktop") if "Desktop" in ctx.bands else None
            if d is not None and not _eq(d, C.segment_px(p[1])):
                out.error("Responsive:" + v["name"], "named %s but its Desktop value is %s" % (p[1], C.fmt(d)))


@check("K-15", "naming", "WEB code syntax and CSS names", "principles K-15; figma L4; tailwind G2; color F-CODE-1; "
       "layout lesson 7", "Set the WEB code syntax to cw_common.web_syntax(role, name); raw primitives carry their CSS "
       "value, every other token var(--name).")
def _k15(ctx, out):
    for c in ctx.colls:
        for v in c["variables"]:
            try:
                want = C.web_syntax(c["role"], v["name"])
            except C.CwError as e:
                out.error("%s:%s" % (c["name"], v["name"]), "no house WEB syntax: %s" % e)
                continue
            if v.get("web") != want:
                out.error("%s:%s" % (c["name"], v["name"]), "WEB is %s; the house syntax is %s" % (v.get("web"), want))


@check("TW-F", "naming", "Utility collisions", "tailwind 12.6 F; A2 L3-03",
       "Rename one of the two tokens so each utility key is unique across the namespaces it looks up.")
def _twf(ctx, out):
    names = set(ctx.css_names)

    def keys(prefix):
        return {n[len(prefix):] for n in names if n.startswith(prefix) and "--" not in n[len(prefix):]}
    tcolor, color = keys("--text-color-"), keys("--color-")
    tsize = {k for k in keys("--text-") if not k.startswith("color-")}
    for k in sorted(tcolor & tsize):
        out.error("text-" + k, "text-%s is both a text colour and a font size" % k)
    for a, b, util in ((keys("--background-color-"), color, "bg"), (keys("--border-color-"), color, "border"),
                       (tcolor, color, "text")):
        for k in sorted(a & b):
            out.error("%s-%s" % (util, k), "%s-%s resolves in two colour namespaces" % (util, k))
    fam = {k for k in keys("--font-") if not k.startswith("weight-")}
    for k in sorted(keys("--font-weight-") - fam):
        owner = ctx.css_names.get("--font-weight-" + k)
        d = ctx.desc(*owner) if owner else ""
        if re.search(r"no utility", d):
            out.error("font-" + k, "font-%s compiles to the weight --font-weight-%s, but the description says it has "
                                   "no utility" % (k, k))


@check("FIG-L1", "naming", "Group contiguity", "figma L1; layout lesson 3; tailwind J",
       "Create variables in the planned order (the Plugin API cannot reorder); in Figma, drag the split group "
       "together in the variables panel.")
def _figl1(ctx, out):
    sev = "warn" if ctx.is_figma else "error"
    for c in ctx.colls:
        for p in C.contiguity_problems(c["variables"]):
            out.add(sev, c["name"], p)
    for key, kind in (("textStyles", "text styles"), ("effectStyles", "effect styles"), ("gridStyles", "grid styles")):
        for p in C.contiguity_problems(ctx.m.get(key) or []):
            out.add(sev, kind, p)


@check("K-14", "naming", "House order", "principles K-14; figma 1.3; D31",
       "Plan the full ordered list before creating (cw_common.house_sort); in Figma, reorder by dragging.")
def _k14(ctx, out):
    sev = "warn" if ctx.is_figma else "error"
    for c in ctx.colls:
        have = [v["name"] for v in c["variables"]]
        want = [v["name"] for v in C.house_sort(c["role"], c["variables"])]
        for i, (a, b) in enumerate(zip(have, want)):
            if a != b:
                out.add(sev, c["name"], "position %d holds %s; the house order puts %s there" % (i, a, b))
                break
    for key, kind in (("textStyles", "text"), ("effectStyles", "effect"), ("gridStyles", "grid")):
        styles = ctx.m.get(key) or []
        have = [s["name"] for s in styles]
        want = [s["name"] for s in C.house_sort_styles(kind, styles)]
        for i, (a, b) in enumerate(zip(have, want)):
            if a != b:
                out.add(sev, kind + " styles", "position %d holds %s; the house order puts %s there" % (i, a, b))
                break


# ---------------------------------------------------------------------------------------------------------------
# Scopes and publishing
# ---------------------------------------------------------------------------------------------------------------

def _icon_font(ctx):
    """True when the icon library is an icon font (D14: Material Symbols). cw_layout then writes the size hints with
    text-(length:--icon-size-*), because the glyphs are text; that hint is the model's own record of the library."""
    for c in ctx.colls:
        if c["role"] != "component":
            continue
        for v in c["variables"]:
            if v["name"].startswith("icon/size/") and \
                    "text-(length:--icon-size-" in (v.get("description") or ""):
                return True
    return False


@check("FIG-L2", "scopes", "Scopes by token kind", "figma L2, L3; layout lesson 6; principles K-12; house-rules 3",
       "Set exactly the house scopes: the narrowest set that covers the real bindings; reference-only tokens get [].")
def _figl2(ctx, out):
    bound = set()
    for e in ctx.m.get("effectStyles", []):
        for layer in e.get("layers", []):
            if layer.get("boundColor"):
                try:
                    bound.add(C.parse_ref(layer["boundColor"]))
                except C.CwError:
                    pass
    icon_font = _icon_font(ctx)
    for c in ctx.colls:
        for v in c["variables"]:
            want = expected_scopes(c["role"], v["name"], (c["name"], v["name"]) in bound, icon_font)
            have = set(v.get("scopes") or [])
            item = "%s:%s" % (c["name"], v["name"])
            if want is None:
                out.warn(item, "no house scope rule for this token; check its scopes by hand (%s)"
                         % (", ".join(sorted(have)) or "[]"))
            elif have != want:
                out.error(item, "scopes [%s]; the house scopes are [%s]" % (", ".join(sorted(have)),
                                                                          ", ".join(sorted(want))))


@check("CW-D31", "scopes", "Published variables (D31)", "D31; type T-C10",
       "Set hiddenFromPublishing to false; keep primitives out of the pickers with scopes [] instead.")
def _d31(ctx, out):
    for c in ctx.colls:
        if c.get("hiddenFromPublishing"):
            out.error(c["name"], "the collection is hidden from publishing")
        for v in c["variables"]:
            if v.get("hidden"):
                out.error("%s:%s" % (c["name"], v["name"]), "hiddenFromPublishing is true")


# ---------------------------------------------------------------------------------------------------------------
# Aliases and usage
# ---------------------------------------------------------------------------------------------------------------

@check("COL-1", "aliases", "Theme aliases one Primitives colour", "color 10 #1; figma 1.2; F-ARCH",
       "Point the Theme token at a Primitives colour in every mode; colours live only in Primitives and Theme.")
def _col1(ctx, out):
    for v in ctx.vars("theme"):
        item = "Theme:" + v["name"]
        if v["type"] != "COLOR":
            out.error(item, "Theme holds colours only, this is a %s" % v["type"])
            continue
        for mode, x in v["values"].items():
            if not C.is_alias(x):
                out.error(item, "raw value %s in %s; alias a Primitives colour" % (_show(x), mode))
                continue
            try:
                tc, tn = C.parse_ref(x["alias"])
            except C.CwError as e:
                out.error(item, str(e))
                continue
            t = ctx.var(tc, tn)
            if tc != "Primitives":
                out.error(item, "%s aliases %s; Theme aliases only Primitives (no Theme-to-Theme)" % (mode, x["alias"]))
            elif not t or t["type"] != "COLOR":
                out.error(item, "%s aliases %s, which is not a colour primitive" % (mode, x["alias"]))
            elif C.is_alias(t["values"].get("Value")):
                out.error(item, "%s aliases a primitive that is itself an alias" % mode)
    for role in ("responsive", "component"):
        for v in ctx.vars(role):
            if v["type"] == "COLOR":
                out.error("%s:%s" % (C.COLLECTION_NAME[role], v["name"]), "colours live only in Primitives and Theme")
    for v in ctx.vars("primitives"):
        if any(C.is_alias(x) for x in v["values"].values()):
            out.error("Primitives:" + v["name"], "a primitive holds a raw value, never an alias")


@check("T-C04", "aliases", "Alias discipline", "type T-C04; layout 2.8, 2.12; D5, D13",
       "Alias the role token to a primitive of its own group (font-size/*, line-height/*, spacing/* …); a Component "
       "token carries no raw number.")
def _tc04(ctx, out):
    groups = {"font-size": ("font-size",), "line-height": ("line-height",), "font-weight": ("font-weight",),
              "font-family": ("font-family",), "padding": ("spacing", "grid"), "gap": ("spacing", "grid")}
    for v in ctx.vars("responsive"):
        g = v["name"].split("/")[0]
        if g not in groups:
            continue
        for mode, x in v["values"].items():
            item = "Responsive:" + v["name"]
            if not C.is_alias(x):
                out.error(item, "raw value %s in %s; alias a %s primitive" % (_show(x), mode, groups[g][0]))
                continue
            tc, tn = C.parse_ref(x["alias"])
            tg = tn.split("/")[0]
            ok = (tc == "Primitives" and tg == groups[g][0]) or (tc == "Responsive" and tg == "grid" and g in
                                                                ("padding", "gap"))
            if not ok:
                out.error(item, "%s aliases %s; expected Primitives:%s/*" % (mode, x["alias"], groups[g][0]))
    for v in ctx.vars("component"):
        for mode, x in v["values"].items():
            if not C.is_alias(x):
                out.error("Component:" + v["name"], "raw value %s; a Component token aliases a primitive" % _show(x))
            elif not x["alias"].startswith("Primitives:"):
                out.error("Component:" + v["name"], "aliases %s; Component aliases only Primitives" % x["alias"])


def _references(ctx):
    """{(collection, name)} referenced by aliases, style bindings and codegen."""
    used = set()
    for c in ctx.colls:
        for v in c["variables"]:
            for x in v["values"].values():
                if C.is_alias(x):
                    try:
                        used.add(C.parse_ref(x["alias"]))
                    except C.CwError:
                        pass

    def add(r):
        if isinstance(r, str) and C.REF_RE.match(r):
            used.add(C.parse_ref(r))
    for s in ctx.m.get("textStyles", []):
        for r in (s.get("bound") or {}).values():
            add(r)
    for e in ctx.m.get("effectStyles", []):
        for layer in e.get("layers", []):
            add(layer.get("boundColor"))
    for g in ctx.m.get("gridStyles", []):
        for lg in g.get("layoutGrids", []):
            for r in (lg.get("boundVariables") or {}).values():
                add(r)

    def walk(x):
        if isinstance(x, dict):
            for y in x.values():
                walk(y)
        elif isinstance(x, list):
            for y in x:
                walk(y)
        else:
            add(x)
    walk(ctx.cg)
    return used


@check("COL-2", "aliases", "Every primitive is used (F-ARCH-5)", "color 10 #2; D21; type T-C04",
       "Delete the unused primitive, or alias it from the role token that needs it.")
def _col2(ctx, out):
    used = _references(ctx)
    spacings = {float((s.get("letterSpacing") or {}).get("value")) for s in ctx.m.get("textStyles", [])
                if _num((s.get("letterSpacing") or {}).get("value"))}
    for v in ctx.vars("primitives"):
        if ("Primitives", v["name"]) in used:
            continue
        val = v["values"].get("Value")
        if v["name"].startswith("letter-spacing/") and _num(val) and float(val) in spacings:
            continue                     # text styles apply tracking as a percentage equal to it (type T-C04)
        out.error("Primitives:" + v["name"], "no token, style or codegen entry uses it")


# ---------------------------------------------------------------------------------------------------------------
# Descriptions
# ---------------------------------------------------------------------------------------------------------------

def _descriptions(ctx):
    """[(item, kind, text, collection role or style kind)] for every description in the model."""
    out = []
    for c in ctx.colls:
        for v in c["variables"]:
            out.append(("%s:%s" % (c["name"], v["name"]), "variable", v.get("description") or "", c["role"]))
    for key, kind, label in (("textStyles", "text-style", "style"), ("effectStyles", "effect-style", "effect"),
                             ("gridStyles", "grid-style", "grid")):
        for s in ctx.m.get(key) or []:
            out.append(("%s %s" % (label, s["name"]), kind, s.get("description") or "", key))
    return out


@check("K-10", "descriptions", "Description hygiene", "principles K-10; figma L5, L6; color 10 #15; house-rules 7.1",
       "Rewrite the whole description (never patch it): no < > & \" ', British spelling, the hint last with no full "
       "stop, one decimal in contrast ratios.")
def _k10(ctx, out):
    for item, kind, text, role in _descriptions(ctx):
        for lvl, msg in C.lint_description(text, kind):
            sev = "error" if (lvl == "error" or msg.startswith("American spelling")) else "warn"
            out.add(sev, item, msg)
        if re.search(r"\((?:AA|AAA)\)", text):
            out.error(item, "write the ratio and the surface, not (AA)")
        if role == "theme":
            for m in re.finditer(r"\b\d+\.\d{2,}:1", text):
                out.error(item, "contrast ratio %s: descriptions use 1 decimal (D26)" % m.group(0))


def _used_by_names(text):
    """(names, more, effect styles) parsed from 'Used by a, b and N more.' or 'Used by x and by the two shadow
    styles'; None when there is no Used-by sentence."""
    m = re.search(r"Used by (.+?)(?:\.(?:\s|$)|$)", text)
    if not m:
        return None
    s = m.group(1)
    effects = 0
    e = re.search(r"\s+and by the (\w+) shadow styles?.*$", s)
    if e:
        effects = NUMBER_WORDS.get(e.group(1), int(e.group(1)) if e.group(1).isdigit() else 1)
        s = s[:e.start()]
    more = 0
    mm = re.search(r"\s+and (\d+) more$", s)
    if mm:
        more = int(mm.group(1))
        s = s[:mm.start()]
    names = [x.strip() for x in re.split(r",\s*|\s+and\s+", s) if x.strip()]
    return names, more, effects


def _theme_users(ctx):
    users = {}
    for v in ctx.vars("theme"):
        for x in v["values"].values():
            if C.is_alias(x) and x["alias"].startswith("Primitives:"):
                lst = users.setdefault(x["alias"][len("Primitives:"):], [])
                if v["name"] not in lst:
                    lst.append(v["name"])
    return users


def _per_mode_values(ctx, ref):
    vals = ctx.per_band(ref)
    return vals if all(x is not None for x in vals.values()) and set(vals) == set(C.BAND_MODES) else None


@check("K-07", "descriptions", "Description templates", "principles K-07; figma L5; house-rules 7.2; color F-DESC-1; "
       "layout lesson 8", "Regenerate the description from its house template (cw_common.FRAGMENTS, per_mode_text, "
       "used_by); never write a value by hand.")
def _k07(ctx, out):
    users = _theme_users(ctx)
    effect_users = {}
    for e in ctx.m.get("effectStyles", []):
        for layer in e.get("layers", []):
            if layer.get("boundColor", "").startswith("Primitives:"):
                effect_users.setdefault(layer["boundColor"][len("Primitives:"):], set()).add(e["name"])
    fam_users = {}
    for v in ctx.vars("responsive"):
        if v["name"].startswith("font-family/"):
            for x in v["values"].values():
                if C.is_alias(x) and x["alias"].startswith("Primitives:"):
                    fam_users.setdefault(x["alias"][len("Primitives:"):], set()).add(v["name"])
    for v in ctx.vars("primitives"):
        _k07_primitive(ctx, out, v, users, effect_users, fam_users)
    for v in ctx.vars("responsive"):
        _k07_responsive(ctx, out, v)
    for v in ctx.vars("component"):
        _k07_component(ctx, out, v)
    for s in ctx.m.get("textStyles", []):
        _k07_text_style(ctx, out, s)


def _need(out, item, text, piece, what=None):
    if piece not in text:
        out.error(item, "missing %s: %r" % (what or "house wording", piece if len(piece) < 90 else piece[:88] + "…"))
        return False
    return True


def _k07_primitive(ctx, out, v, users, effect_users, fam_users):
    n, d = v["name"], v.get("description") or ""
    p = n.split("/")
    g, leaf = p[0], p[-1]
    val = v["values"].get("Value")
    item = "Primitives:" + n
    if g == "color" and _is_rgba(val):
        if leaf == "transparent":
            _need(out, item, d, "transparent in code", "the code value")
        elif len(p) == 3 and p[1].endswith("-alpha"):
            lead = "%s at %s%% opacity" % (C.rgba_to_hex(val), C.fmt(val["a"] * 100))
            if not d.startswith(lead):
                out.error(item, "should start %r" % lead)
        elif not d.startswith(C.rgba_to_hex(val) + "."):
            out.error(item, "should start %r" % (C.rgba_to_hex(val) + "."))
        want = users.get(n, [])
        got = _used_by_names(d)
        if want and got is None:
            out.error(item, "no Used-by sentence; expected %r" % C.used_by(want))
        elif got is not None:
            names, more, effects = got
            if names != want[:6] or more != max(0, len(want) - 6):
                out.error(item, "Used-by list is %s%s; the Theme tokens are %s" % (
                    ", ".join(names), " and %d more" % more if more else "", C.used_by(want)[8:-1] or "none"))
            if effects and effects != len(effect_users.get(n, ())):
                out.error(item, "says %d shadow styles bind it; %d do" % (effects, len(effect_users.get(n, ()))))
    elif g == "spacing" and _num(val):
        lead = "%s · spacing step %s" % (C.px_dot_rem(val), C.fmt(val / 4.0))
        if not d.startswith(lead):
            out.error(item, "should start %r" % lead)
        if val and "calc(var(--spacing) * %s)" % C.fmt(val / 4.0) not in d:
            out.error(item, "missing calc(var(--spacing) * %s)" % C.fmt(val / 4.0))
        _need(out, item, d, C.fragment("raw_spacing", n=leaf))
    elif g == "radius" and _num(val):
        if leaf == "full":
            _need(out, item, d, C.fragment("pill_primitive"))
        elif not d.startswith(C.px_dot_rem(val) + "."):
            out.error(item, "should start %r" % (C.px_dot_rem(val) + "."))
        _need(out, item, d, C.fragment("raw_radius"))
    elif g == "border-width" and _num(val):
        if not re.match(r"^%spx\b" % re.escape(C.fmt(val)), d):
            out.error(item, "should start %r" % (C.fmt(val) + "px"))
        _need(out, item, d, C.fragment("raw_width"))
    elif g == "font-size" and _num(val):
        if not d.startswith(C.px_dot_rem(val) + "."):
            out.error(item, "should start %r" % (C.px_dot_rem(val) + "."))
        _need(out, item, d, C.fragment("raw_type_size"))
    elif g == "line-height" and _num(val):
        lead = "%s: calc(var(--spacing) * %s)." % (C.px_dot_rem(val), C.fmt(val / 4.0))
        if not d.startswith(lead):
            out.error(item, "should start %r" % lead)
        _need(out, item, d, C.fragment("raw_line_height"))
    elif g == "font-weight" and _num(val):
        if not d.startswith(C.fmt(val) + "."):
            out.error(item, "should start %r" % (C.fmt(val) + "."))
        _need(out, item, d, C.fragment("raw_weight"))
    elif g == "letter-spacing" and _num(val):
        lead = "%s of the font size = %s." % (C.percent_text(val), C.em_from_percent(val))
        if not d.startswith(lead):
            out.error(item, "should start %r" % lead)
        _need(out, item, d, C.fragment("letter_spacing_ref"))
    elif g == "breakpoint" and _num(val):
        if not d.startswith("%spx." % C.fmt(val)):
            out.error(item, "should start %r" % ("%spx." % C.fmt(val)))
        _need(out, item, d, C.fragment("media_px"))
    elif g == "font-family":
        if _need(out, item, d, "Raw family; use the role tokens"):
            seg = d[d.find("Raw family; use the role tokens"):]
            seg = seg[:seg.find(" in the Responsive collection")] if " in the Responsive collection" in seg else seg
            cited = set(re.findall(r"font-family/[a-z]+", seg))
            if cited != fam_users.get(n, set()):
                out.error(item, "lists the role tokens %s; the roles that alias it are %s"
                          % (", ".join(sorted(cited)) or "none", ", ".join(sorted(fam_users.get(n, ()))) or "none"))


def _k07_responsive(ctx, out, v):
    n, d = v["name"], v.get("description") or ""
    p = n.split("/")
    g, leaf = p[0], p[-1]
    item = "Responsive:" + n
    ref = "Responsive:" + n
    if v["type"] == "STRING":
        if g == "font-family":
            fams = {m: ctx.text(ref, m) for m in ctx.bands}
            if len(set(fams.values())) == 1:
                _need(out, item, d, "%s on every breakpoint" % next(iter(fams.values())), "the family statement")
        return
    vals = _per_mode_values(ctx, ref)
    if vals is None:
        return
    pmt = C.per_mode_text(vals)
    if g == "scale":
        _need(out, item, d, "it has no utility", "the no-utility statement")
        if leaf in ("unit", "reference-width", "min-width", "max-width") and not re.search(
                r"In code it feeds the root font-size formula of (board \d+|the theme CSS); it has no utility\.", d):
            out.error(item, "missing %r" % C.fragment("root_formula"))
        if leaf in ("reference-width", "reference-height", "safe-height"):
            _need(out, item, d, pmt, "the per-mode values")
    elif g == "grid":
        if leaf == "columns":
            _need(out, item, d, C.DOT.join("%s %s" % (m, C.fmt(vals[m])) for m in C.BAND_MODES), "the column counts")
        else:
            _need(out, item, d, pmt, "the per-mode values")
        if leaf == "column-width":
            _need(out, item, d, C.fragment("grid_reference_only"))
    elif g == "col-span" and C.segment_px(leaf) is not None:
        k = int(C.segment_px(leaf))
        _need(out, item, d, pmt, "the per-mode values")
        what = "one column" if k == 1 else "%d columns and %d gutter%s" % (k, k - 1, "" if k == 2 else "s")
        _need(out, item, d, "Width of %s." % what)
        _need(out, item, d, C.fragment("place_with_grid", n=k))
        cols = ctx.columns()
        capped = "A span wider than the grid is capped at grid/container."
        if cols and all(cols.values()):
            if (k > min(cols.values())) != (capped in d):
                out.error(item, "the capped-span sentence must appear exactly when the span is wider than a grid")
    elif g == "max-width":
        spans = {}
        for m in C.BAND_MODES:
            x = v["values"].get(m)
            if C.is_alias(x) and x["alias"].startswith("Responsive:col-span/"):
                spans[m] = int(C.segment_px(x["alias"].split("/")[-1]) or 0)
        if len(spans) == 3:
            want = C.DOT.join("%s %s (%d col)" % (m, C.px_eq_rem(vals[m]), spans[m]) for m in C.BAND_MODES)
            _need(out, item, d, want, "the per-mode measure")
        _need(out, item, d, C.fragment("text_wrapper"))
    elif g in ("padding", "gap"):
        _need(out, item, d, pmt, "the per-mode values")
        if C.segment_px(leaf) is not None and not d.startswith(("Padding. " if g == "padding" else "Gap. ")):
            out.error(item, "should start %r" % ("Padding. " if g == "padding" else "Gap. "))
    elif g == "layout":
        _need(out, item, d, pmt, "the per-mode values")
    elif g == "font-size":
        if not d.startswith("Font size. %s." % pmt):
            out.error(item, "should start %r" % ("Font size. %s." % pmt))
    elif g == "line-height" and len(p) == 3:
        fs = _per_mode_values(ctx, "Responsive:font-size/%s/%s" % (p[1], p[2]))
        lead = "Line height. %s." % pmt
        if not d.startswith(lead):
            out.error(item, "should start %r" % lead)
        if fs:
            ratios = " / ".join(C.fixed(vals[m] / fs[m], 3) for m in C.BAND_MODES)
            _need(out, item, d, "Ratio to font size: %s." % ratios, "the ratios")
        _need(out, item, d, C.fragment("line_height_companion", key="%s-%s" % (p[1], p[2])))
    elif g == "font-weight" and len(p) == 2:
        w = vals[C.BAND_MODES[0]]
        lead = "Weight of the %s styles: %s." % (leaf, C.fmt(w))
        if not d.startswith(lead):
            out.error(item, "should start %r" % lead)
        _need(out, item, d, C.fragment("weight_companion", role=leaf))


def _k07_component(ctx, out, v):
    n, d = v["name"], v.get("description") or ""
    item = "Component:" + n
    term, raw = ctx.resolve("Component:" + n, ("Value",))
    if not _num(raw):
        return
    if term and term["name"].startswith("border-width/"):
        # px kinds stay px (house-rules 5.1): the fixed_px opener, or '<px> in Figma; reference only in code.' for a
        # token code never reads (icon/stroke-width, D14)
        lead = C.fragment("fixed_px", px=C.px_text(raw))
        if not (d.startswith(lead) or d.startswith(C.px_text(raw) + " in Figma; reference only in code.")):
            out.error(item, "should start %r" % lead)
        return
    if _eq(raw, 9999) or (term and term["name"] == "radius/full"):
        lead = C.fragment("pill")
    else:
        lead = C.px_eq_rem(raw) + "."
    if not d.startswith(lead):
        out.error(item, "should start %r" % lead)


def _k07_text_style(ctx, out, s):
    name, d = s["name"], s.get("description") or ""
    item = "style " + name
    role = name.split("/")[0].lower()
    key = C.style_key(name)
    upper = role in C.UPPERCASE_ROLES
    hint = "font-%s text-%s%s" % (role, key, " uppercase" if upper else "")
    _need(out, item, d, "Tailwind: %s. %s" % (hint, C.fragment("style_sets", key=key)), "the hint and its sentence")
    if upper != ("Uppercase." in d):
        out.error(item, "the 'Uppercase.' sentence belongs exactly to the uppercase roles (Display, Overline)")
    _need(out, item, d, "Size/line-height px: ", "the size statement")


@check("K-06", "descriptions", "Value statements", "principles K-06; layout lessons 1, 5, 9; figma 1.6 rules 3-4",
       "Rewrite the statement from the token values: px first, then rem = px ÷ 16 exactly, modes Desktop · Tablet · "
       "Mobile.")
def _k06(ctx, out):
    for item, kind, text, role in _descriptions(ctx):
        for m in re.finditer(r"(?<![\w.])(%s)px (?:=|·) (%s)rem\b" % (NUM_RE, NUM_RE), text):
            want = C.fmt(float(m.group(1)) / 16)
            if m.group(2) != want:
                out.error(item, "%spx is %srem, not %srem" % (m.group(1), want, m.group(2)))
    for v in ctx.vars("primitives"):
        _k06_primitive(ctx, out, v)
    for v in ctx.vars("theme"):
        _k06_theme(ctx, out, v)
    for v in ctx.vars("responsive"):
        _k06_responsive(ctx, out, v)
    for v in ctx.vars("component"):
        d = v.get("description") or ""
        _, raw = ctx.resolve("Component:" + v["name"], ("Value",))
        m = re.match(r"^(%s)px\b" % NUM_RE, d)
        if m and _num(raw) and not _eq(float(m.group(1)), raw):
            out.error("Component:" + v["name"], "says %spx, the value is %s" % (m.group(1), C.fmt(raw)))
    for s in ctx.m.get("textStyles", []):
        _k06_text_style(ctx, out, s)


def _k06_primitive(ctx, out, v):
    d, val = v.get("description") or "", v["values"].get("Value")
    item = "Primitives:" + v["name"]
    if _is_rgba(val):
        m = re.match(r"^#([0-9A-Fa-f]{6})", d)
        if m and ("#" + m.group(1).upper()) != C.rgba_to_hex(val):
            out.error(item, "says #%s, the value is %s" % (m.group(1), C.rgba_to_hex(val)))
        m = re.search(r"at (%s)%% opacity" % NUM_RE, d)
        if m and abs(float(m.group(1)) / 100 - val["a"]) > 0.005:
            out.error(item, "says %s%% opacity, the alpha is %s" % (m.group(1), C.fmt(val["a"])))
        return
    if not _num(val):
        return
    m = re.match(r"^(%s)px\b" % NUM_RE, d)
    if m and not _eq(float(m.group(1)), val):
        out.error(item, "says %spx, the value is %s" % (m.group(1), C.fmt(val)))
    m = re.match(r"^([+-]?%s)%% of the font size = (%s)em" % (NUM_RE, NUM_RE), d)
    if m:
        if not _eq(float(m.group(1)), val):
            out.error(item, "says %s%%, the value is %s" % (m.group(1), C.fmt(val)))
        if m.group(2) + "em" != C.em_from_percent(val):
            out.error(item, "says %sem, the value gives %s" % (m.group(2), C.em_from_percent(val)))
    if v["name"].startswith("font-weight/"):
        m = re.match(r"^(\d+)\.", d)
        if m and not _eq(float(m.group(1)), val):
            out.error(item, "says %s, the value is %s" % (m.group(1), C.fmt(val)))


def _k06_responsive(ctx, out, v):
    d = v.get("description") or ""
    item = "Responsive:" + v["name"]
    ref = "Responsive:" + v["name"]
    if v["type"] == "STRING":
        m = re.search(r"^(?:[^.]*\.\s+)?(.+?) on every breakpoint", d)
        fams = {ctx.text(ref, mm) for mm in ctx.bands}
        if m and len(fams) == 1 and m.group(1).split(". ")[-1] != next(iter(fams)):
            out.error(item, "says %s, the family is %s" % (m.group(1).split(". ")[-1], next(iter(fams))))
        return
    vals = ctx.per_band(ref)
    if any(x is None for x in vals.values()):
        return
    body = body_of(d)
    for m in re.finditer(r"\b(Desktop|Tablet|Mobile) (%s)(?=px\b|\s*·|\s*\.|\s*$|\s+\()" % NUM_RE, body):
        if m.group(1) in vals and not _eq(float(m.group(2)), vals[m.group(1)]):
            out.error(item, "says %s %s, the value is %s" % (m.group(1), m.group(2), C.fmt(vals[m.group(1)])))
    m = re.search(r"(%s)px = %srem on every breakpoint" % (NUM_RE, NUM_RE), body)
    if m and any(not _eq(float(m.group(1)), x) for x in vals.values()):
        out.error(item, "says %spx on every breakpoint, the values are %s" % (
            m.group(1), " / ".join(C.fmt(vals[k]) for k in ctx.bands)))
    m = re.search(r"Ratio to font size: (\d+\.\d+) / (\d+\.\d+) / (\d+\.\d+)", body)
    p = v["name"].split("/")
    if m and p[0] == "line-height" and len(p) == 3:
        fs = ctx.per_band("Responsive:font-size/%s/%s" % (p[1], p[2]))
        for i, mode in enumerate(C.BAND_MODES):
            if fs.get(mode) and m.group(i + 1) != C.fixed(vals[mode] / fs[mode], 3):
                out.error(item, "ratio %s on %s; %s ÷ %s = %s" % (m.group(i + 1), mode, C.fmt(vals[mode]),
                                                                  C.fmt(fs[mode]), C.fixed(vals[mode] / fs[mode], 3)))
    m = re.search(r"styles: (%s)\." % NUM_RE, body)
    if m and p[0] == "font-weight" and not _eq(float(m.group(1)), vals[ctx.bands[0]]):
        out.error(item, "says weight %s, the value is %s" % (m.group(1), C.fmt(vals[ctx.bands[0]])))
    for m in re.finditer(r"\b(Desktop|Tablet|Mobile) [^·]*?\((\d+) col\)", body):
        x = v["values"].get(m.group(1))
        if C.is_alias(x) and x["alias"].startswith("Responsive:col-span/") and \
                x["alias"].split("/")[-1] != m.group(2):
            out.error(item, "says %s col on %s; it aliases %s" % (m.group(2), m.group(1), x["alias"]))


def _k06_text_style(ctx, out, s):
    d = s.get("description") or ""
    item = "style " + s["name"]
    b = s.get("bound") or {}
    if not (b.get("fontSize") and b.get("lineHeight")):
        return
    fs = {m: ctx.number(b["fontSize"], m) for m in ctx.bands}
    lh = {m: ctx.number(b["lineHeight"], m) for m in ctx.bands}
    m = re.search(r"Size/line-height px: (.+?)\.(?:\s|$)", d)
    if m:
        stated = m.group(1)
        pairs = dict(re.findall(r"(Desktop|Tablet|Mobile) (%s/%s)" % (NUM_RE, NUM_RE), stated))
        every = re.match(r"^(%s/%s) on every breakpoint$" % (NUM_RE, NUM_RE), stated)
        for mode in C.BAND_MODES:
            if fs.get(mode) is None or lh.get(mode) is None:
                continue
            want = "%s/%s" % (C.fmt(fs[mode]), C.fmt(lh[mode]))
            got = every.group(1) if every else pairs.get(mode)
            if got != want:
                out.error(item, "states %s on %s; the bound tokens give %s" % (got or "nothing", mode, want))
    m = re.search(r"Weight (%s)\." % NUM_RE, d)
    w = ctx.number(b["fontWeight"], ctx.bands[0]) if b.get("fontWeight") else None
    if m and w is not None and not _eq(float(m.group(1)), w):
        out.error(item, "states weight %s; the role weight is %s" % (m.group(1), C.fmt(w)))
    m = re.search(r"Letter-spacing (%s)em\." % NUM_RE, d)
    ls = (s.get("letterSpacing") or {}).get("value")
    if m and _num(ls) and m.group(1) + "em" != C.em_from_percent(ls):
        out.error(item, "states letter-spacing %sem; the style applies %s" % (m.group(1), C.em_from_percent(ls)))


# ---- stated contrast ratios (K-06; D26) ----------------------------------------------------------------------
# A Theme description states ratios as '4.7:1 on surface/page', 'Light 4.7:1 · Dark 7.6:1 on field/bg',
# '5.2:1 on surface/brand in both modes', 'on surface/inverse (2.8:1)', 'on surface/muted it is 4.0:1' or, in a
# one-mode theme, '4.8:1 on white'. A bare ratio in a two-mode theme takes its mode from an 'in Dark,' clause.

RATIO_TOL = 0.06        # 1 decimal (D26), plus the rounding of a ratio at a .x5 boundary
_THEME_TOKEN = r"(?:surface|field|selection|action|text|icon|border|focus|overlay)/[a-z0-9]+(?:[-/][a-z0-9]+)*"
# A stated ratio has exactly one decimal (D26, K-10); a threshold ('the 3:1 non-text rule', 'at least 4.5:1') is not
# a statement about this token.
_RATIO_RE = re.compile(r"(?<![\w.])(?:Light (?P<l>\d+\.\d):1 · Dark (?P<d>\d+\.\d):1"
                       r"|(?P<one>Light|Dark) (?P<o>\d+\.\d):1|(?P<b>\d+\.\d):1)(?![\w.])")
_RATIO_THRESHOLD_BEFORE = re.compile(r"(?:\bthe|at least|below|under|above|needs?|meets?|reach(?:es)?|of) $")
_RATIO_THRESHOLD_AFTER = re.compile(r" (?:non-text|text rule|rule|contrast|minimum|threshold)\b")
_RATIO_AFTER_RE = re.compile(r" on (white|%s)( \(white\))?( in both modes)?" % _THEME_TOKEN)
_RATIO_TOKEN_RE = re.compile(r"(?<![\w/-])(%s)" % _THEME_TOKEN)
_RATIO_MODE_RE = re.compile(r"^\s*[Ii]n (Light|Dark),")


def ratio_statements(ctx, name, text):
    """The contrast ratios the description of Theme token `name` states: [{match, after, target, values {mode:
    stated text}, both}]. The target is the token after 'on' (or white), else the last Theme token before the ratio
    in the same clause. Ratios with no target, or with no mode a reader can tell, are left out."""
    out = []
    modes = list(ctx.theme_modes)
    for m in _RATIO_RE.finditer(text):
        if _RATIO_THRESHOLD_BEFORE.search(text[max(0, m.start() - 12):m.start()]) or \
                _RATIO_THRESHOLD_AFTER.match(text, m.end()):
            continue
        start = max(text.rfind(";", 0, m.start()), text.rfind(". ", 0, m.start()))
        clause = text[start + 1:m.start()]
        after = _RATIO_AFTER_RE.match(text, m.end())
        if after:
            target = after.group(1)
        else:
            toks = _RATIO_TOKEN_RE.findall(clause)
            target = toks[-1] if toks else None
        if not target or target == name:
            continue
        both = bool(after and after.group(3))
        if m.group("l") is not None:
            vals = {"Light": m.group("l"), "Dark": m.group("d")}
        elif m.group("one"):
            vals = {m.group("one"): m.group("o")}
        elif len(modes) == 1:
            vals = {modes[0]: m.group("b")}
        elif both:
            vals = {mode: m.group("b") for mode in modes}
        else:
            cm = _RATIO_MODE_RE.match(clause)
            if not cm:
                continue
            vals = {cm.group(1): m.group("b")}
        vals = {k: x for k, x in vals.items() if k in modes}
        if vals:
            out.append({"match": m, "after": after, "target": target, "values": vals, "both": both})
    return out


def ratio_actual(ctx, name, target, mode):
    """The ratio of Theme token `name` on `target` (a Theme token or 'white') in a Theme mode, as contrast_matrix
    measures it, or None when a colour does not resolve."""
    fc = ctx.color(name, mode)
    bc = dict(WHITE) if target == "white" else ctx.color(target, mode)
    if not fc or not bc:
        return None
    return contrast(fc, bc, ctx.page(mode))


def _k06_theme(ctx, out, v):
    d = v.get("description") or ""
    if v.get("type") != "COLOR" or ":1" not in d:
        return
    for st in ratio_statements(ctx, v["name"], d):
        for mode, stated in st["values"].items():
            r = ratio_actual(ctx, v["name"], st["target"], mode)
            if r is not None and abs(float(stated) - r) > RATIO_TOL:
                out.error("Theme:" + v["name"], "says %s:1 on %s%s; the colours give %s" % (
                    stated, st["target"], " in " + mode if len(ctx.theme_modes) > 1 else "", C.ratio_text(r)),
                    "cw_figma.py refresh rewrites the stated ratios from the values (figma-build.md 8)")


# ---- refresh: rewrite the value statements from the values (defect 9; SKILL.md 'Later: sync') ---------------------
# After ingest takes Figma's values, the descriptions still state the old ones. refresh_model rewrites exactly the
# statements K-06 and K-07 check against the values; every other word of a description is kept.

def _join_and(items):
    items = [i for i in items if i]
    return "".join(items) if len(items) <= 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _count_word(n):
    return {1: "one", 2: "two", 3: "three", 4: "four"}.get(n, str(n))


def _refresh_fonts(ctx, notes):
    """A stand-in variable that now holds the real family: fonts[] says it is in Figma, the stand-in sentence goes.
    Returns {primitive name: new description}."""
    out = {}
    for f in ctx.m.get("fonts") or []:
        fam, stand = f.get("family"), f.get("standIn")
        if not fam or not stand:
            continue
        for v in ctx.vars("primitives"):
            if not v["name"].startswith("font-family/"):
                continue
            d = v.get("description") or ""
            says = "%s stands in for %s" % (stand, fam) in d
            if v["values"].get("Value") != fam or not (says or (v.get("css") or {}).get("family") == fam):
                continue
            f["availableInFigma"], f["standIn"] = True, None
            out[v["name"]] = re.sub(r"\s*%s stands in for %s, which is not available in Figma yet;[^.]*\." % (
                re.escape(stand), re.escape(fam)), "", d).strip()
            notes.append("%s now holds %s in Figma: fonts[] marks it available and the stand-in %s is dropped; run the "
                         "font probe to check its weights (figma-build.md 6)" % (v["name"], fam, stand))
    return out


def _refresh_primitive(ctx, v, users, effect_users, fam_users):
    n, d = v["name"], v.get("description") or ""
    p = n.split("/")
    val = v["values"].get("Value")
    if p[0] == "color" and _is_rgba(val) and p[-1] != "transparent":
        hx = C.rgba_to_hex(val)
        if len(p) == 3 and p[1].endswith("-alpha"):
            d = re.sub(r"^#[0-9A-Fa-f]{6} at %s%% opacity" % NUM_RE, "%s at %s%% opacity" % (
                hx, C.fmt(val["a"] * 100)), d, count=1)
        else:
            d = re.sub(r"^#[0-9A-Fa-f]{6}(?=\.)", hx, d, count=1)
        want = users.get(n, [])
        um = re.search(r"Used by (.+?)\.(?=\s|$)", d)
        if um and " shadow style" in um.group(1):
            k = len(effect_users.get(n, ()))
            d = re.sub(r"(?<=and by the )\w+ shadow styles?", "%s shadow style%s" % (_count_word(k), "" if k == 1 else "s"),
                       d, count=1)
        elif um and want:
            d = d[:um.start()] + C.used_by(want) + d[um.end():]
        elif um:
            d = re.sub(r"\s+", " ", d[:um.start()] + d[um.end():]).strip()
        elif want:
            body, cls = C.split_hint(d)
            d = C.compose(body, C.used_by(want), hint_classes=cls) if cls else C.compose(d, C.used_by(want))
    elif p[0] == "font-family":
        sm = re.search(r"Raw family; use the role tokens (.+?) in the Responsive collection\.", d)
        roles = [x["name"] for x in ctx.vars("responsive") if x["name"] in fam_users.get(n, set())]
        if sm and roles and set(re.findall(r"font-family/[a-z]+", sm.group(1))) != set(roles):
            d = d[:sm.start(1)] + _join_and(roles) + d[sm.end(1):]
    return d


def _refresh_theme(ctx, v):
    d = v.get("description") or ""
    if v.get("type") != "COLOR" or ":1" not in d:
        return d
    edits = []
    for st in ratio_statements(ctx, v["name"], d):
        m = st["match"]
        acts = {k: ratio_actual(ctx, v["name"], st["target"], k) for k in st["values"]}
        if any(r is None for r in acts.values()) or \
                all(abs(float(st["values"][k]) - acts[k]) <= RATIO_TOL for k in acts):
            continue
        new = {k: C.fixed(r, 1) for k, r in acts.items()}
        if m.group("l") is not None:
            edits.append((m.start(), m.end(), "Light %s:1 · Dark %s:1" % (new["Light"], new["Dark"])))
        elif m.group("one"):
            edits.append((m.start(), m.end(), "%s %s:1" % (m.group("one"), new[m.group("one")])))
        elif st["both"] and len(set(new.values())) > 1:
            a = st["after"]
            on = d[a.start():a.end()].replace(" in both modes", "")
            edits.append((m.start(), a.end(), C.DOT.join("%s %s:1" % (k, new[k]) for k in ctx.theme_modes) + on))
        else:
            edits.append((m.start(), m.end(), "%s:1" % next(iter(new.values()))))
    for s0, e0, t in sorted(edits, reverse=True):
        d = d[:s0] + t + d[e0:]
    return d


def _refresh_responsive(ctx, v):
    d = v.get("description") or ""
    ref = "Responsive:" + v["name"]
    if v["type"] == "STRING":
        fams = {ctx.text(ref, mm) for mm in ctx.bands}
        if len(fams) != 1 or None in fams:
            return d
        fam = next(iter(fams))
        m = re.search(r"^(?:[^.]*\.\s+)?(.+?) on every breakpoint", d)
        if m:
            g = m.group(1)
            s0 = m.start(1) + (g.rfind(". ") + 2 if ". " in g else 0)
            if d[s0:m.end(1)] != fam:
                d = d[:s0] + fam + d[m.end(1):]
        sm = re.search(r", standing in for ([^.,;]+)", d)
        if sm and sm.group(1) == fam:
            d = d[:sm.start()] + d[sm.end():]
        return d
    vals = ctx.per_band(ref)
    if any(x is None for x in vals.values()):
        return d

    def mode_value(mm):
        mode = mm.group(1)
        if mode not in vals or _eq(float(mm.group(2)), vals[mode]):
            return mm.group(0)
        return "%s %s%s" % (mode, C.fmt(vals[mode]), ("px = " + C.desc_rem(vals[mode])) if mm.group(3) else "")
    d = re.sub(r"\b(Desktop|Tablet|Mobile) (%s)(px = %srem\b)?(?=px\b|\s*·|\s*\.|\s*,|\s*;|\s*$|\s+\()"
               % (NUM_RE, NUM_RE), mode_value, d)
    m = re.search(r"(%s)px = %srem on every breakpoint" % (NUM_RE, NUM_RE), d)
    if m and any(not _eq(float(m.group(1)), x) for x in vals.values()):
        first = vals[ctx.bands[0]]
        new = (C.px_eq_rem(first) + " on every breakpoint") if all(_eq(x, first) for x in vals.values()) \
            else C.per_mode_text(vals, modes=ctx.bands)
        d = d[:m.start()] + new + d[m.end():]
    p = v["name"].split("/")
    m = re.search(r"Ratio to font size: (\d+\.\d+) / (\d+\.\d+) / (\d+\.\d+)", d)
    if m and p[0] == "line-height" and len(p) == 3:
        fs = ctx.per_band("Responsive:font-size/%s/%s" % (p[1], p[2]))
        if all(fs.get(mode) for mode in C.BAND_MODES) and set(vals) >= set(C.BAND_MODES):
            new = " / ".join(C.fixed(vals[mode] / fs[mode], 3) for mode in C.BAND_MODES)
            d = d[:m.start()] + "Ratio to font size: " + new + d[m.end():]
    m = re.search(r"styles: (%s)\." % NUM_RE, d)
    if m and p[0] == "font-weight" and not _eq(float(m.group(1)), vals[ctx.bands[0]]):
        d = d[:m.start(1)] + C.fmt(vals[ctx.bands[0]]) + d[m.end(1):]
    return d


def _refresh_component(ctx, v):
    d = v.get("description") or ""
    _, raw = ctx.resolve("Component:" + v["name"], ("Value",))
    m = re.match(r"^(%s)px( = %srem\b)?" % (NUM_RE, NUM_RE), d)
    if m and _num(raw) and not _eq(float(m.group(1)), raw):
        d = (C.px_eq_rem(raw) if m.group(2) else C.px_text(raw)) + d[m.end():]
    return d


def _refresh_text_style(ctx, s):
    d = s.get("description") or ""
    b = s.get("bound") or {}
    if b.get("fontSize") and b.get("lineHeight"):
        fs = {mo: ctx.number(b["fontSize"], mo) for mo in ctx.bands}
        lh = {mo: ctx.number(b["lineHeight"], mo) for mo in ctx.bands}
        m = re.search(r"Size/line-height px: (.+?)\.(?=\s|$)", d)
        if m and None not in fs.values() and None not in lh.values():
            pairs = {mo: "%s/%s" % (C.fmt(fs[mo]), C.fmt(lh[mo])) for mo in ctx.bands}
            stated = dict(re.findall(r"(Desktop|Tablet|Mobile) (%s/%s)" % (NUM_RE, NUM_RE), m.group(1)))
            every = re.match(r"^(%s/%s) on every breakpoint$" % (NUM_RE, NUM_RE), m.group(1))
            if any((every.group(1) if every else stated.get(mo)) != pairs[mo] for mo in ctx.bands):
                new = ("%s on every breakpoint" % pairs[ctx.bands[0]]) if len(set(pairs.values())) == 1 else \
                    C.DOT.join("%s %s" % (mo, pairs[mo]) for mo in ctx.bands)
                d = d[:m.start(1)] + new + d[m.end(1):]
    m = re.search(r"Weight (%s)\." % NUM_RE, d)
    w = ctx.number(b["fontWeight"], ctx.bands[0]) if b.get("fontWeight") else None
    if m and w is not None and not _eq(float(m.group(1)), w):
        d = d[:m.start(1)] + C.fmt(w) + d[m.end(1):]
    m = re.search(r"Letter-spacing (%s)em\." % NUM_RE, d)
    ls = (s.get("letterSpacing") or {}).get("value")
    if m and _num(ls) and m.group(1) + "em" != C.em_from_percent(ls):
        d = d[:m.start(1)] + C.em_from_percent(ls)[:-2] + d[m.end(1):]
    return d


def refresh_model(model):
    """(refreshed copy, changes, notes) for a model whose values came from Figma (cw_figma.py ingest): every value
    statement K-06 and K-07 check is rewritten from the values, and fonts[] follows a stand-in variable that now
    holds the real family. changes = [(collection or 'text styles', name)]; the rest of each description stays."""
    m = copy.deepcopy(model)
    ctx = Ctx(m)
    if not ctx.ok:
        raise C.CwError("the model does not match the schema: %s" % "; ".join(ctx.schema[:3]))
    changes, notes = [], []

    def put(coll, obj, new):
        if new != (obj.get("description") or ""):
            obj["description"] = new
            changes.append((coll, obj["name"]))
    fonts = _refresh_fonts(ctx, notes)
    for v in ctx.vars("primitives"):
        if v["name"] in fonts:
            put("Primitives", v, fonts[v["name"]])
    users = _theme_users(ctx)
    effect_users, fam_users = {}, {}
    for e in m.get("effectStyles") or []:
        for layer in e.get("layers", []):
            if layer.get("boundColor", "").startswith("Primitives:"):
                effect_users.setdefault(layer["boundColor"][len("Primitives:"):], set()).add(e["name"])
    for v in ctx.vars("responsive"):
        if v["name"].startswith("font-family/"):
            for x in v["values"].values():
                if C.is_alias(x) and x["alias"].startswith("Primitives:"):
                    fam_users.setdefault(x["alias"][len("Primitives:"):], set()).add(v["name"])
    for v in ctx.vars("primitives"):
        put("Primitives", v, _refresh_primitive(ctx, v, users, effect_users, fam_users))
    for v in ctx.vars("theme"):
        put("Theme", v, _refresh_theme(ctx, v))
    for v in ctx.vars("responsive"):
        put("Responsive", v, _refresh_responsive(ctx, v))
    for v in ctx.vars("component"):
        put("Component", v, _refresh_component(ctx, v))
    for s in m.get("textStyles") or []:
        put("text styles", s, _refresh_text_style(ctx, s))
    return m, list(dict.fromkeys(changes)), notes


@check("K-09", "descriptions", "Primitive hint rule", "principles K-09; layout lesson 14; color L-24; D10",
       "Primitive descriptions point to the role or Component tokens; only breakpoint/* keeps a hint, '<name>: "
       "variant'.")
def _k09(ctx, out):
    for v in ctx.vars("primitives"):
        h = hint_of(v.get("description") or "")
        if h is None:
            if v["name"].startswith("breakpoint/"):
                out.error("Primitives:" + v["name"], "a breakpoint ends 'Tailwind: %s: variant'"
                          % v["name"].split("/")[-1])
            continue
        if v["name"].startswith("breakpoint/"):
            if h != "%s: variant" % v["name"].split("/")[-1]:
                out.error("Primitives:" + v["name"], "hint %r; a breakpoint hint is %r" % (
                    h, "%s: variant" % v["name"].split("/")[-1]))
        else:
            out.error("Primitives:" + v["name"], "primitives carry no Tailwind hint (UD-1 option A)")


@check("K-11", "descriptions", "Cited names exist", "principles K-05, K-11; figma L7",
       "Replace the stale name with the token that exists now, or create the missing token.")
def _k11(ctx, out):
    groups = sorted({n.split("/")[0] for n in ctx.all_names}, key=len, reverse=True)
    if not groups:
        return
    rx = re.compile(r"(?<![\w/-])((?:%s)/[a-z0-9]+(?:[-/][a-z0-9]+)*)" % "|".join(re.escape(g) for g in groups))
    for item, kind, text, role in _descriptions(ctx):
        for m in rx.finditer(text):
            name = m.group(1)
            if name not in ctx.all_names:
                out.error(item, "cites %s, which does not exist" % name)


def _hint_refs(ctx, hint):
    """[(class, variants, family, css name or None, has length:, structural)] for a hint."""
    rows = []
    for cls in hint.split():
        variants, util = split_variants(cls)
        if not util or util == "variant":
            continue
        if _STRUCTURAL.match(util):
            rows.append((cls, variants, None, None, False, True))
            continue
        fam, key, var, length = parse_utility(util)
        if var is None and fam in _NAMESPACES:
            for prefix in _NAMESPACES[fam]:
                if prefix + key in ctx.css_names:
                    var = prefix + key
                    break
            if var is None and fam == "shadow":
                var = "--shadow-" + key if any(C.style_key(e["name"]).split("-", 1)[-1] == key and
                                               e["name"].lower().startswith("shadow/")
                                               for e in ctx.m.get("effectStyles", [])) else None
        rows.append((cls, variants, fam, var, length, False))
    return rows


@check("TW-E", "descriptions", "Tailwind hints", "tailwind 12.6 E, E3; layout lesson 15; house-rules 7.1 rule 6",
       "Write the hint with the token's own variable (or the token the description says to use), a utility family "
       "its scopes allow, and length: for widths on border-, outline-, ring- and decoration-.")
def _twe(ctx, out):
    variants_ok = {r["variant"] for r in ctx.band_rows() if r["variant"]} | {
        "hover", "focus", "focus-visible", "focus-within", "active", "disabled", "aria-invalid", "selection",
        "placeholder", "dark", "group-hover", "peer-focus", "visited", "first", "last", "open"}
    for c in ctx.colls:
        if c["role"] == "primitives":
            continue
        for v in c["variables"]:
            h = hint_of(v.get("description") or "")
            if h is None:
                continue
            item = "%s:%s" % (c["name"], v["name"])
            own = C.css_name_from_web(v.get("web"))
            scopes = set(v.get("scopes") or [])
            allowed = set().union(*[_SCOPE_FAMILIES.get(s, set()) for s in scopes]) if scopes else None
            redirects = {C.css_name_from_web(ctx.index[(cn, nm)].get("web"))
                         for (cn, nm) in ctx.index if nm in re.findall(r"\buse ([a-z0-9/-]+)", v["description"])}
            refs = _hint_refs(ctx, h)
            hit = False
            for cls, variants, fam, var, length, structural in refs:
                for vt in variants:
                    if vt not in variants_ok:
                        out.error(item, "unknown variant %s: in %s" % (vt, cls))
                if structural:
                    hit = True
                    continue
                if fam is None:
                    out.error(item, "%s is not a utility the house hints use" % cls)
                    continue
                if var is None:
                    out.error(item, "%s resolves to no variable of the theme" % cls)
                    continue
                if var not in ctx.css_names and not var.startswith("--shadow-"):
                    out.error(item, "%s uses %s, which no token declares" % (cls, var))
                if var == own or var in redirects:
                    hit = True
                    if var == own and allowed is not None and fam not in allowed:
                        out.error(item, "%s: the %s- family does not match the scopes %s (E3)"
                                  % (cls, fam, ", ".join(sorted(scopes))))
                if v["type"] == "FLOAT" and fam.split("-")[0] in _LENGTH_FAMILIES and \
                        fam not in ("outline-offset", "ring-offset") and "(" in cls and not length:
                    out.error(item, "%s needs length: (a width on %s- compiles to a colour)" % (cls, fam))
            if not hit and own:
                out.error(item, "the hint %r does not use the token's own variable %s" % (h, own))


@check("TW-E2", "descriptions", "Span, grid and style hint logic", "tailwind 12.6 E2; layout lesson 4; type T-C09",
       "Use span_hint(n): a numeric col-span class only where the band has at least n columns; text styles "
       "'font-<role> text-<role>-<size>' plus uppercase for Display and Overline.")
def _twe2(ctx, out):
    rows = [(r["variant"], ctx.number("Responsive:grid/columns", r["mode"])) for r in ctx.band_rows()]
    if all(c for _, c in rows):
        rows = [(vt, int(c)) for vt, c in rows]
        for v in ctx.vars("responsive"):
            p = v["name"].split("/")
            h = hint_of(v.get("description") or "")
            if p[0] == "col-span" and C.segment_px(p[1]) is not None:
                want = span_hint(int(C.segment_px(p[1])), rows)
                if h != want:
                    out.error("Responsive:" + v["name"], "hint %r; the span logic gives %r" % (h, want))
            if v["name"] == "grid/columns":
                want = " ".join(("%s:" % vt if vt else "") + "grid-cols-%d" % c for vt, c in rows)
                if h != want:
                    out.error("Responsive:grid/columns", "hint %r; expected %r" % (h, want))
    for s in ctx.m.get("textStyles", []):
        role = s["name"].split("/")[0].lower()
        want = "font-%s text-%s%s" % (role, C.style_key(s["name"]), " uppercase" if role in C.UPPERCASE_ROLES else "")
        if "Tailwind: %s." % want not in (s.get("description") or ""):
            out.error("style " + s["name"], "the hint must be 'Tailwind: %s.'" % want)
    for e in ctx.m.get("effectStyles", []):
        want = "shadow-" + C.style_key(e["name"]).split("-", 1)[-1]
        if hint_of(e.get("description") or "") != want:
            out.error("effect " + e["name"], "the hint must be 'Tailwind: %s'" % want)


# ---------------------------------------------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------------------------------------------

@check("K-04", "layout", "Spacing scale and ladder (D5)", "principles K-04; D5; layout lesson 1",
       "Use only the 15 spacing values; padding/N and gap/N keep N on Desktop and Tablet and step one value down on "
       "Mobile from 20 up.")
def _k04(ctx, out):
    scale = C.SPACING_SCALE
    for v in ctx.vars("primitives"):
        if v["name"].startswith("spacing/") and _num(v["values"].get("Value")) and \
                v["values"]["Value"] not in scale:
            out.error("Primitives:" + v["name"], "%s is not on the spacing scale (never 2 or 6)" % C.fmt(
                v["values"]["Value"]))
    for v in ctx.vars("responsive"):
        p = v["name"].split("/")
        if p[0] not in ("padding", "gap", "layout"):
            continue
        vals = ctx.per_band("Responsive:" + v["name"])
        item = "Responsive:" + v["name"]
        for mode, x in vals.items():
            if x is not None and x not in scale:
                out.error(item, "%s %s is not on the spacing scale" % (mode, C.fmt(x)))
        n = C.segment_px(p[-1]) if p[0] != "layout" else None
        if n is not None and len(p) == 2 and n in scale and set(vals) >= set(C.BAND_MODES):
            i = scale.index(n)
            want = {"Desktop": n, "Tablet": n, "Mobile": scale[i - 1] if n >= 20 else n}
            for mode in C.BAND_MODES:
                if vals[mode] is not None and not _eq(vals[mode], want[mode]):
                    out.error(item, "%s is %s; the ladder gives %s" % (mode, C.fmt(vals[mode]), C.fmt(want[mode])))
        elif n is not None and n not in scale:
            out.error(item, "%s is not a spacing step" % p[-1])
    for name, target in (("padding/page-x", "grid/margin"), ("gap/gutter", "grid/gutter")):
        v = ctx.var("Responsive", name)
        if v and any(not (C.is_alias(x) and x["alias"] == "Responsive:" + target) for x in v["values"].values()):
            out.error("Responsive:" + name, "must alias %s in every mode" % target)


@check("K-24", "layout", "Grid maths (D6)", "principles K-24; D6, D27; layout 2.6",
       "Recompute the grid: container = reference − 2 × margin; column = (container − (columns − 1) × gutter) ÷ "
       "columns; spans n × column + (n − 1) × gutter, capped at the container.")
def _k24(ctx, out):
    R = "Responsive:"
    cols = ctx.columns()
    if not all(cols.values()):
        out.error("Responsive:grid/columns", "the grid tokens are missing")
        return
    geo = {}
    for m in ctx.bands:
        ref, mar = ctx.number(R + "scale/reference-width", m), ctx.number(R + "grid/margin", m)
        gut, cw = ctx.number(R + "grid/gutter", m), ctx.number(R + "grid/column-width", m)
        cont = ctx.number(R + "grid/container", m)
        if None in (ref, mar, gut, cw, cont):
            out.error("Responsive:grid/*", "%s: a grid token is missing" % m)
            return
        geo[m] = (ref, mar, gut, cw, cont)
        if m in C.GRID_COLUMNS and cols[m] != C.GRID_COLUMNS[m]:
            out.error("Responsive:grid/columns", "%s has %s columns; the house grid is 12 / 8 / 4" % (m, C.fmt(cols[m])))
        if not _eq(cont, ref - 2 * mar, 1e-3):
            out.error("Responsive:grid/container", "%s %s ≠ %s − 2 × %s" % (m, C.fmt(cont), C.fmt(ref), C.fmt(mar)))
        want_cw = (cont - (cols[m] - 1) * gut) / cols[m]
        if not _eq(cw, want_cw, 1e-3):
            out.error("Responsive:grid/column-width", "%s %s; the maths gives %s" % (m, C.fmt(cw), C.fmt(want_cw)))
    for v in ctx.vars("responsive"):
        p = v["name"].split("/")
        if p[0] == "col-span" and C.segment_px(p[1]) is not None:
            n = int(C.segment_px(p[1]))
            for m in ctx.bands:
                ref, mar, gut, cw, cont = geo[m]
                want = cont if n >= cols[m] else n * cw + (n - 1) * gut
                got = ctx.number(R + v["name"], m)
                if got is None or not _eq(got, want, 1e-3):
                    out.error(R + v["name"], "%s %s; the maths gives %s" % (m, _show(got), C.fmt(want)))
                x = v["values"].get(m)
                if n == 1 and not (C.is_alias(x) and x["alias"] == R + "grid/column-width"):
                    out.warn(R + v["name"], "%s should alias grid/column-width" % m)
                elif n > 1 and n >= cols[m] and not (C.is_alias(x) and x["alias"] == R + "grid/container"):
                    out.warn(R + v["name"], "%s spans the whole grid: alias grid/container" % m)
        if p[0] == "max-width":
            for m, x in v["values"].items():
                if not (C.is_alias(x) and x["alias"].startswith(R + "col-span/")):
                    out.error(R + v["name"], "%s must alias a col-span token" % m)
    g = next((s for s in ctx.m.get("gridStyles", []) if s["name"] == "Grid/Responsive"), None)
    if not g:
        out.error("grid Grid/Responsive", "the Grid/Responsive style is missing (D6)")
        return
    lg = (g.get("layoutGrids") or [{}])[0]
    want_b = {"count": R + "grid/columns", "offset": R + "grid/margin", "gutterSize": R + "grid/gutter"}
    for k, r in want_b.items():
        if (lg.get("boundVariables") or {}).get(k) != r:
            out.error("grid Grid/Responsive", "%s must be bound to %s" % (k, r.split(":")[1]))
    d0 = ctx.bands[0]
    for k, idx in (("count", None), ("offset", 1), ("gutterSize", 2)):
        want = cols[d0] if idx is None else geo[d0][idx]
        if not _eq(lg.get(k), want):
            out.error("grid Grid/Responsive", "%s is %s; the %s value is %s" % (k, _show(lg.get(k)), d0, C.fmt(want)))
    desc = "Bound to grid/columns, grid/margin and grid/gutter. Follows the frame mode: %s." % C.DOT.join(
        "%s %d columns, margin %spx, gutter %spx" % (m, cols[m], C.fmt(geo[m][1]), C.fmt(geo[m][2]))
        for m in C.BAND_MODES if m in geo)
    if g.get("description") != desc:
        out.error("grid Grid/Responsive", "description should be %r" % desc)
    tint = lg.get("color")
    brand = ctx.color("surface/brand", ctx.theme_modes[0])
    if _is_rgba(tint):
        if abs(tint["a"] - 0.1) > 0.005:
            out.warn("grid Grid/Responsive", "tint alpha %s; the house tint is 10%% (D27)" % C.fmt(tint["a"]))
        elif brand and any(abs(tint[k] - brand[k]) > 0.01 for k in "rgb"):
            out.warn("grid Grid/Responsive", "tint %s is not the brand colour %s (D27)" % (
                C.rgba_to_hex(tint), C.rgba_to_hex(brand)))


@check("LAY-13", "layout", "Static grid copies (D6, UD-7)", "layout lesson 13; D6; UD-7 option A",
       "Delete the static copies (only Grid/Responsive is built), or keep them equal to grid/* per mode.")
def _lay13(ctx, out):
    sev = "warn" if ctx.is_figma else "error"
    R = "Responsive:"
    for g in ctx.m.get("gridStyles", []):
        if g["name"] == "Grid/Responsive":
            continue
        out.add(sev, "grid " + g["name"], "static grid copy: the house builds only Grid/Responsive (D6, UD-7 option A)")
        m = re.match(r"^Grid/(Desktop|Tablet|Mobile) (\d+)$", g["name"])
        if not m or m.group(1) not in ctx.bands:
            continue
        mode = m.group(1)
        lg = (g.get("layoutGrids") or [{}])[0]
        want = {"count": ctx.number(R + "grid/columns", mode), "offset": ctx.number(R + "grid/margin", mode),
                "gutterSize": ctx.number(R + "grid/gutter", mode)}
        for k, x in want.items():
            if x is not None and not _eq(lg.get(k), x):
                out.error("grid " + g["name"], "%s is %s; grid/* gives %s on %s" % (k, _show(lg.get(k)), C.fmt(x),
                                                                                    mode))
        if want["count"] and m.group(2) != C.fmt(want["count"]):
            out.error("grid " + g["name"], "the name says %s columns, %s has %s" % (m.group(2), mode,
                                                                                    C.fmt(want["count"])))
        stated = "Static copy of the %s grid: %s columns, margin %spx, gutter %spx." % (
            mode, C.fmt(want["count"] or 0), C.fmt(want["offset"] or 0), C.fmt(want["gutterSize"] or 0))
        if stated not in (g.get("description") or ""):
            out.error("grid " + g["name"], "description should state %r" % stated)


@check("TW-M", "layout", "Bands and root claims", "tailwind 12.6 M; D4, D10; layout lesson 5; principles K-20",
       "Keep the house bands (reference widths, ranges, breakpoints, safe heights) and restate every root claim from "
       "the formula clamp(min, 100vw, max) ÷ (reference ÷ 16).")
def _twm(ctx, out):
    rows = ctx.band_rows()
    for i, r in enumerate(rows):
        m, item = r["mode"], "Responsive:scale/*"
        if None in (r["ref"], r["lo"], r["hi"], r["unit"]):
            out.error(item, "%s: the scale tokens do not resolve" % m)
            continue
        if not _eq(r["unit"], C.DESIGN_UNIT_PX):
            out.error("Responsive:scale/unit", "%s is %s; 1rem = 16 design px" % (m, C.fmt(r["unit"])))
        if m in C.REFERENCE_WIDTHS and not _eq(r["ref"], C.REFERENCE_WIDTHS[m]):
            out.warn("Responsive:scale/reference-width", "%s %s; the house reference is %s (D4)" % (
                m, C.fmt(r["ref"]), C.REFERENCE_WIDTHS[m]))
        if m in C.SCALING_RANGES and (not _eq(r["lo"], C.SCALING_RANGES[m][0]) or
                                      not _eq(r["hi"], C.SCALING_RANGES[m][1])):
            out.error(item, "%s range %s–%s; the house range is %s–%s (D4)" % (
                m, C.fmt(r["lo"]), C.fmt(r["hi"]), *C.SCALING_RANGES[m]))
        if m in C.SAFE_HEIGHTS and r["safe"] is not None and not _eq(r["safe"], C.SAFE_HEIGHTS[m]):
            out.error("Responsive:scale/safe-height", "%s %s; the house safe height is %s (D4)" % (
                m, C.fmt(r["safe"]), C.SAFE_HEIGHTS[m]))
        rh = ctx.number("Responsive:scale/reference-height", m)
        if rh is not None and m in C.REFERENCE_HEIGHTS and not _eq(rh, C.REFERENCE_HEIGHTS[m]):
            out.error("Responsive:scale/reference-height", "%s %s; the house height is %s (D4)" % (
                m, C.fmt(rh), C.REFERENCE_HEIGHTS[m]))
        if not r["lo"] <= r["ref"] <= r["hi"]:
            out.error(item, "%s reference %s lies outside %s–%s" % (m, C.fmt(r["ref"]), C.fmt(r["lo"]), C.fmt(r["hi"])))
        if i + 1 < len(rows) and rows[i + 1]["bp"] is not None and not r["hi"] < rows[i + 1]["bp"]:
            out.error(item, "%s max width %s must stay below the %s breakpoint %s" % (
                m, C.fmt(r["hi"]), rows[i + 1]["mode"], C.fmt(rows[i + 1]["bp"])))
        if r["variant"] in C.BREAKPOINTS and not _eq(r["bp"], C.BREAKPOINTS[r["variant"]]):
            out.error("Primitives:breakpoint/" + r["variant"], "%s; the house breakpoint is %s (D4)" % (
                _show(r["bp"]), C.BREAKPOINTS[r["variant"]]))
    if rows and not any(r["guard"] for r in rows):
        out.error("codegen", "no band carries the ultrawide height guard (D10)")
    by_mode = {r["mode"]: r for r in rows}
    for coll, v in [("Responsive", x) for x in ctx.vars("responsive")] + \
            [("Component", x) for x in ctx.vars("component")]:
        d = body_of(v.get("description") or "")
        item = "%s:%s" % (coll, v["name"])
        for m in re.finditer(r"\b(Desktop|Tablet|Mobile) (%s)px \(1rem = (%s)px" % (NUM_RE, NUM_RE), d):
            r = by_mode.get(m.group(1))
            if r and r["ref"]:
                want = C.fmt2(float(m.group(2)) * C.DESIGN_UNIT_PX / r["ref"])
                if m.group(3) != want:
                    out.error(item, "1rem at %s %spx is %spx, not %spx" % (m.group(1), m.group(2), want, m.group(3)))
        m = re.search(r"wider than (%s):1" % NUM_RE, d)
        guard = next((r for r in rows if r["guard"] and r["safe"]), None)
        if m and guard and abs(float(m.group(1)) - guard["ref"] / guard["safe"]) > 0.005:
            out.error(item, "the guard ratio is %s:1, not %s:1" % (C.fmt(guard["ref"] / guard["safe"], 2), m.group(1)))
        m = re.search(r"the (%s)rem page container" % NUM_RE, d)
        if m and "Desktop" in by_mode and by_mode["Desktop"]["ref"] and \
                m.group(1) != C.fmt(by_mode["Desktop"]["ref"] / C.DESIGN_UNIT_PX):
            out.error(item, "the page container is %srem, not %srem" % (
                C.fmt(by_mode["Desktop"]["ref"] / C.DESIGN_UNIT_PX), m.group(1)))
        for m in re.finditer(r"(%s)px at (\d+)px wide" % NUM_RE, d):
            w = float(m.group(2))
            band = ctx.band_for_width(w)
            ref = "%s:%s" % (item.split(":")[0], v["name"])
            val = ctx.number(ref, band["mode"] if item.startswith("Responsive") else "Value")
            if val is None or not band["ref"]:
                continue
            rendered = val * min(max(w, band["lo"]), band["hi"]) / band["ref"]
            dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
            if C.fixed(rendered, dec) != m.group(1):
                out.error(item, "renders %spx at %dpx wide, not %spx" % (C.fixed(rendered, max(dec, 1)), w,
                                                                         m.group(1)))


# ---------------------------------------------------------------------------------------------------------------
# Type
# ---------------------------------------------------------------------------------------------------------------

def _roles_present(ctx):
    resp = {v["name"] for v in ctx.vars("responsive")}
    styles = {s["name"].split("/")[0].lower() for s in ctx.m.get("textStyles", [])}
    return {r for r in C.TYPE_ROLES if r in styles or "font-family/" + r in resp or any(
        n.startswith("font-size/%s/" % r) for n in resp)}


@check("T-C01", "type", "Type roles and styles complete (D7)", "type T-C01; D7",
       "Every role has its family and weight tokens, and every house style (21 with a monospace family, 19 without) "
       "its size and line-height tokens and its text style.")
def _tc01(ctx, out):
    resp = {v["name"] for v in ctx.vars("responsive")}
    styles = {s["name"] for s in ctx.m.get("textStyles", [])}
    present = _roles_present(ctx)
    # A project without a monospace family has no mono role (five roles, 19 styles): the answers say so, or the
    # model's own fonts list, where no family carries the mono role.
    fonts = ctx.m.get("fonts") or []
    no_mono = (ctx.answers is not None and not ctx.answers["fonts"]["roles"].get("mono")) or \
        (bool(fonts) and not any("mono" in (f.get("roles") or []) for f in fonts))
    for r in C.TYPE_ROLES:
        if r not in present:
            if r == "mono" and no_mono:
                continue
            out.add("warn", "role " + r, "the %s role is absent (no tokens, no styles)" % r)
            continue
        for g in ("font-family", "font-weight"):
            if "%s/%s" % (g, r) not in resp:
                out.error("role " + r, "missing Responsive:%s/%s" % (g, r))
        for size in HOUSE_STYLES[r]:
            sname = "%s/%s" % (ROLE_TITLE[r], size)
            for g in ("font-size", "line-height"):
                if "%s/%s/%s" % (g, r, size.lower()) not in resp:
                    out.error("role " + r, "missing Responsive:%s/%s/%s" % (g, r, size.lower()))
            if sname not in styles:
                out.error("role " + r, "missing text style %s" % sname)
    house = {"%s/%s" % (ROLE_TITLE[r], s) for r in C.TYPE_ROLES for s in HOUSE_STYLES[r]}
    for s in sorted(styles - house):
        out.warn("style " + s, "not a house style")
    for n in sorted(resp):
        p = n.split("/")
        if p[0] in ("font-size", "line-height") and len(p) == 3:
            sname = "%s/%s" % (ROLE_TITLE.get(p[1], p[1].title()), p[2].upper())
            if sname not in styles:
                out.error("Responsive:" + n, "no text style %s binds it (orphan)" % sname)


@check("T-C02", "type", "Text-style bindings", "type T-C02; LESSON L11; house-rules 6",
       "Bind exactly font-family/<role>, font-weight/<role>, font-size/<role>/<size> and line-height/<role>/<size>.")
def _tc02(ctx, out):
    for s in ctx.m.get("textStyles", []):
        b = s.get("bound") or {}
        role = s["name"].split("/")[0].lower()
        size = C.style_key(s["name"])[len(role) + 1:]
        want = {"fontFamily": "Responsive:font-family/" + role, "fontWeight": "Responsive:font-weight/" + role,
                "fontSize": "Responsive:font-size/%s/%s" % (role, size),
                "lineHeight": "Responsive:line-height/%s/%s" % (role, size)}
        if set(b) != set(want):
            out.error("style " + s["name"], "binds %s; a style binds exactly %s" % (
                ", ".join(sorted(b)) or "nothing", ", ".join(sorted(want))))
        for k, r in want.items():
            if k in b and b[k] != r:
                out.error("style " + s["name"], "%s is bound to %s, not %s" % (k, b[k], r))


@check("T-C03", "type", "Text-style values", "type T-C03; F-20, F-21",
       "Set the style statics to the Desktop values of its tokens, letter spacing as a PERCENT equal to a tracking "
       "primitive, and UPPER case for Display and Overline only.")
def _tc03(ctx, out):
    d0 = ctx.bands[0]
    for row, s in zip(type_rows(ctx), ctx.m.get("textStyles", [])):
        item = "style " + s["name"]
        fs, lh = row["fontSize"].get(d0), row["lineHeight"].get(d0)
        if fs is not None and not _eq(s.get("fontSize"), fs):
            out.error(item, "fontSize %s; the %s token is %s" % (_show(s.get("fontSize")), d0, C.fmt(fs)))
        lhs = s.get("lineHeight") or {}
        if lh is not None and (lhs.get("unit") != "PIXELS" or not _eq(lhs.get("value"), lh)):
            out.error(item, "lineHeight %s; the %s token is %spx" % (_show(lhs), d0, C.fmt(lh)))
        if row["family"] and s.get("fontFamily") != row["family"]:
            out.error(item, "fontFamily %s; the role token is %s" % (s.get("fontFamily"), row["family"]))
        ls = s.get("letterSpacing") or {}
        if ls.get("unit") != "PERCENT":
            out.error(item, "letter spacing must be a PERCENT (Figma binds tracking in px only)")
        want_case = "UPPER" if row["role"] in C.UPPERCASE_ROLES else "ORIGINAL"
        if s.get("textCase") != want_case:
            out.error(item, "textCase %s; the house case is %s (D7)" % (s.get("textCase"), want_case))
        w = row["weight"]
        if w is not None and int(w) in WEIGHT_STYLES:
            fst = re.sub(r"[\s_-]", "", (s.get("fontStyle") or "").lower())
            num = re.fullmatch(r"(\d{1,4})(?:italic|oblique)?", fst)    # a family that names its styles by number
            if (int(num.group(1)) != int(w)) if num else (WEIGHT_STYLES[int(w)] not in fst):
                out.warn(item, "fontStyle %s does not name weight %d (%s)" % (s.get("fontStyle"), w,
                                                                             WEIGHT_STYLES[int(w)]))


@check("T-C05", "type", "Line heights and size order", "type T-C05, F-26, F-27",
       "Keep line heights on the 4px grid, and keep sizes and line heights from growing down a role (XL to XS).")
def _tc05(ctx, out):
    for v in ctx.vars("primitives"):
        if v["name"].startswith("line-height/") and _num(v["values"].get("Value")) and v["values"]["Value"] % 4:
            out.error("Primitives:" + v["name"], "%s is not on the 4px grid" % C.fmt(v["values"]["Value"]))
    order = ["3xl", "2xl", "xl", "lg", "md", "sm", "xs"]
    for g in ("font-size", "line-height"):
        for r in C.TYPE_ROLES:
            sizes = sorted({v["name"].split("/")[2] for v in ctx.vars("responsive")
                            if v["name"].startswith("%s/%s/" % (g, r))}, key=lambda s: order.index(s)
                           if s in order else 99)
            for m in ctx.bands:
                vals = [(s, ctx.number("Responsive:%s/%s/%s" % (g, r, s), m)) for s in sizes]
                for (s1, a), (s2, b) in zip(vals, vals[1:]):
                    if a is not None and b is not None and b > a + 1e-9:
                        out.error("Responsive:%s/%s" % (g, r), "%s %s/%s %s is larger than %s %s" % (
                            m, r, s2, C.fmt(b), s1, C.fmt(a)))
                if g == "line-height":
                    for s, a in vals:
                        if a is not None and a % 4:
                            out.error("Responsive:line-height/%s/%s" % (r, s), "%s %s is off the 4px grid" % (
                                m, C.fmt(a)))


def _style_list(text, styles):
    """Style names a tracking description lists: 'Display/XL and Display/LG', 'Body/LG to Body/XS, all Label and
    Mono styles'. Returns a set, or None when nothing can be read."""
    order = [s["name"] for s in styles]
    out = set()
    rest = text
    for mm in re.finditer(r"(?:^|,\s*|\s+and\s+)all ((?:[A-Z][a-z]+)(?:(?:,\s*|\s+and\s+)[A-Z][a-z]+)*) styles\b", text):
        for role in re.split(r",\s*|\s+and\s+", mm.group(1)):
            out |= {n for n in order if n.split("/")[0] == role}
        rest = rest.replace(mm.group(0), "")
    parts = [x.strip() for x in re.split(r",\s*", rest) if x.strip()]
    for part in parts:
        mm = re.match(r"^([A-Z][a-z]+/[0-9A-Z]+) to ([A-Z][a-z]+/[0-9A-Z]+)$", part)
        if mm and mm.group(1) in order and mm.group(2) in order:
            i, j = order.index(mm.group(1)), order.index(mm.group(2))
            out |= set(order[min(i, j):max(i, j) + 1])
            continue
        for nm in re.split(r"\s+and\s+", part):
            nm = nm.strip()
            if re.match(r"^[A-Z][a-z]+/[0-9A-Z]+$", nm):
                out.add(nm)
            else:
                return None
    return out or None


@check("T-C06", "type", "Tracking", "type T-C06, F-28; D7",
       "Give each style a letter spacing equal to a tracking primitive, and list exactly the styles that use each "
       "step in its description.")
def _tc06(ctx, out):
    styles = ctx.m.get("textStyles", [])
    steps = {v["name"]: v for v in ctx.vars("primitives") if v["name"].startswith("letter-spacing/")}
    values = {float(v["values"]["Value"]): n for n, v in steps.items() if _num(v["values"].get("Value"))}
    for s in styles:
        ls = (s.get("letterSpacing") or {}).get("value")
        if _num(ls) and float(ls) not in values:
            out.error("style " + s["name"], "letter spacing %s%% matches no letter-spacing primitive" % C.fmt(ls))
    for n, v in steps.items():
        d = v.get("description") or ""
        val = v["values"].get("Value")
        m = re.match(r"^[^.]*?em\.\s+(.+?)\.\s", d + " ")
        users = {s["name"] for s in styles if _num((s.get("letterSpacing") or {}).get("value")) and
                 _eq(s["letterSpacing"]["value"], val)}
        if not m:
            continue
        listed = _style_list(m.group(1), styles)
        if listed is None:
            if re.search(r"[A-Z][a-z]+/[0-9A-Z]+", m.group(1)):
                out.warn("Primitives:" + n, "cannot read the style list %r" % m.group(1))
            continue
        if listed != users:
            out.error("Primitives:" + n, "lists %s; the styles at %s%% are %s" % (
                ", ".join(sorted(listed)), C.fmt(val), ", ".join(sorted(users)) or "none"))


@check("TW-N", "type", "Small-text floor stated (D30)", "tailwind 12.6 N; D30; house-rules 5.3",
       "Set codegen.smallTextFloor and state the floor sentence exactly where it applies: 'In code it never renders "
       "below 11px: max(<rem>, 11px).'")
def _twn(ctx, out):
    fl = ctx.floor
    if not fl:
        out.error("codegen", "no small-text floor (D30): set smallTextFloor {belowPx: 16, floorPx: 11}")
        return
    if not _eq(fl.get("floorPx"), 11):
        chosen = ((ctx.answers or {}).get("layout") or {}).get("smallTextFloor")
        if chosen is not None and _eq(chosen, fl.get("floorPx")):    # the designer's own floor: stated, not a finding
            out.info("codegen", "the floor is %spx: the designer lowered the house floor of 11px (answers "
                                "layout.smallTextFloor)" % _show(fl.get("floorPx")))
        else:
            out.warn("codegen", "the floor is %spx; the house floor is 11px" % _show(fl.get("floorPx")))
    rx = re.compile(r"In code it never renders below (%s)px: max\((%s)rem, (%s)px\)\." % (NUM_RE, NUM_RE, NUM_RE))

    def judge(item, sizes, text):
        applies = [x for x in sizes if x is not None and C.floor_applies(x, fl)]
        m = rx.search(text)
        if applies and not m:
            out.error(item, "the floor applies (%spx) but the floor sentence is missing: %r" % (
                C.fmt(applies[0]), C.fragment("floor", floor=C.fmt(fl["floorPx"]), rem=C.css_rem(applies[0]))))
        elif m and not applies:
            out.error(item, "states the floor, but no size of it is floored")
        elif m:
            if not _eq(float(m.group(1)), fl["floorPx"]) or not _eq(float(m.group(3)), fl["floorPx"]):
                out.error(item, "states a %spx floor; the codegen floor is %spx" % (m.group(1), C.fmt(fl["floorPx"])))
            if m.group(2) + "rem" not in {C.css_rem(x) for x in applies}:
                out.error(item, "states max(%srem, …); the floored size is %s" % (m.group(2), C.css_rem(applies[0])))
    for v in ctx.vars("responsive"):
        if v["name"].startswith("font-size/"):
            judge("Responsive:" + v["name"], ctx.per_band("Responsive:" + v["name"]).values(), v.get("description"))
    for row, s in zip(type_rows(ctx), ctx.m.get("textStyles", [])):
        judge("style " + s["name"], row["fontSize"].values(), s.get("description") or "")


def d30_violations(ctx):
    """[(w, h, kind, detail)] over the viewport grid: kind 'below' (a style under the floor size) or 'order'
    (a smaller style renders larger than a bigger one). D30; critique 3."""
    rows = [r for r in type_rows(ctx) if r["fontSize"]]
    floor_px = float((ctx.floor or {}).get("floorPx", 11))
    found = []
    for w in D30_WIDTHS:
        band, _ = ctx.root_at(w, 800)
        heights = D30_HEIGHTS if band["guard"] else [800]
        for h in heights:
            sizes = [(r, r["fontSize"].get(band["mode"]), rendered_size(ctx, r, w, h)) for r in rows]
            sizes = [x for x in sizes if x[1] is not None and x[2] is not None]
            for r, nominal, px in sizes:
                if px < floor_px - 1e-6:
                    found.append((w, h, "below", "%s renders %spx, below %spx" % (r["style"], C.fmt2(px),
                                                                                C.fmt(floor_px))))
            for r1, n1, p1 in sizes:
                for r2, n2, p2 in sizes:
                    if n1 < n2 - 1e-9 and p1 > p2 + 1e-6:
                        found.append((w, h, "order", "%s (%spx) renders %spx, larger than %s (%spx) at %spx" % (
                            r1["style"], C.fmt(n1), C.fmt2(p1), r2["style"], C.fmt(n2), C.fmt2(p2))))
    return found


@check("T-C13", "type", "Rendered size order (D30)", "type T-C13, F-27; D30; critique 3",
       "Apply the small-text floor to every size below 16px (codegen smallTextFloor {belowPx: 16, floorPx: 11}).")
def _tc13(ctx, out):
    v = d30_violations(ctx)
    if not v:
        return
    seen = set()
    for w, h, kind, detail in v:
        key = (kind, detail.split(" renders")[0])
        if key in seen:
            continue
        seen.add(key)
        n = len({(x[0], x[1]) for x in v if x[2] == kind and x[3].split(" renders")[0] == key[1]})
        out.error("%dx%d" % (w, h), "%s (%d viewport%s)" % (detail, n, "" if n == 1 else "s"))


@check("K-30", "type", "Optical sizing (D9)", "principles K-30; D9; figma L15; R3-V-01",
       "Set codegen.base.fontOpticalSizing to none so code renders the Figma optical size.")
def _k30(ctx, out):
    fams = [f["family"] for f in ctx.m.get("fonts") or [] if "opsz" in (f.get("axes") or {})]
    if ctx.answers:
        fams += [f["family"] for f in ctx.answers["fonts"]["families"] if "opsz" in (f.get("axes") or {})
                 and f["family"] not in fams]
    if fams and ((ctx.cg.get("base") or {}).get("fontOpticalSizing")) != "none":
        out.error("codegen", "%s has an opsz axis, but the CSS keeps font-optical-sizing auto (D9)" % ", ".join(fams))


@check("K-29", "type", "Font records, stand-ins and licences (D17, D28)", "principles K-29; D17, D28",
       "Record a stand-in for every family that is not in Figma; the Figma value is the stand-in and css.family the "
       "real family; check the web licence before launch.")
def _k29(ctx, out):
    fams = {}
    for v in ctx.vars("primitives"):
        if v["name"].startswith("font-family/"):
            fams[v["name"]] = (v["values"].get("Value"), (v.get("css") or {}).get("family"))
    known = set()
    for f in ctx.m.get("fonts") or []:
        fam = f["family"]
        known |= {fam, f.get("standIn")}
        item = "font " + fam
        if f.get("availableInFigma") is False:
            if not f.get("standIn"):
                out.error(item, "not available in Figma and no stand-in recorded (D17)")
            else:
                hit = [n for n, (val, real) in fams.items() if real == fam]
                if not hit:
                    out.error(item, "no font-family primitive carries css.family %s (D28)" % fam)
                for n in hit:
                    if fams[n][0] != f["standIn"]:
                        out.error(item, "%s holds %s; the Figma value is the stand-in %s" % (n, fams[n][0],
                                                                                         f["standIn"]))
        lic = f.get("webLicense") or "unknown"
        if lic == "no":
            out.warn(item, "no web licence: the site cannot use this family")
        elif lic == "unknown":
            out.info(item, "web licence unknown: check it before launch (D28)")
        for r in f.get("roles") or []:
            got = ctx.text("Responsive:font-family/" + r, ctx.bands[0])
            if got is not None and got not in (fam, f.get("standIn")):
                out.error(item, "role %s resolves to %s" % (r, got))
    for n, (val, real) in fams.items():
        if ctx.m.get("fonts") and val not in known and real not in known:
            out.warn("Primitives:" + n, "%s has no font record (fonts[])" % val)


# ---------------------------------------------------------------------------------------------------------------
# Contrast
# ---------------------------------------------------------------------------------------------------------------

@check("COL-10", "contrast", "Contrast matrix (D11, D26)", "color 10 #10; D11, D25, D26; principles K-19",
       "Pick a darker or lighter primitive step, or state the rule in the description: a large-only rule names its "
       "surfaces, a placement rule names the surface to avoid.")
def _col10(ctx, out):
    groups = {}
    for r in contrast_matrix(ctx):
        if r["verdict"] in ("warn", "fail"):
            groups.setdefault((r["mode"], r["fg"], r["verdict"], r["rule"]), []).append(r)
    for (mode, fg, verdict, rule), rows in groups.items():
        lo, hi = min(r["ratio"] for r in rows), max(r["ratio"] for r in rows)
        rng = C.ratio_text(lo, 2) if abs(hi - lo) < 0.005 else "%s–%s" % (C.ratio_text(lo, 2)[:-2],
                                                                          C.ratio_text(hi, 2))
        bgs = ", ".join(r["bg"] for r in rows)
        need = C.ratio_text(rows[0]["need"], 1)
        item = "Theme:%s (%s)" % (fg, mode) if len(ctx.theme_modes) > 1 else "Theme:" + fg
        if verdict == "warn":
            out.warn(item, "large text only on %s (%s): the rule names no surface (D26)" % (bgs, rng),
                     bgs=[r["bg"] for r in rows])
        else:
            out.error(item, "%s on %s, needs %s%s" % (rng, bgs, need, "; " + rule if rule else ""),
                      bgs=[r["bg"] for r in rows])


@check("K-19", "contrast", "Ratio claims", "principles K-19; color 10 #17; D22, D26",
       "Restate the ratio from the colours (1 decimal, verdicts from the unrounded value); write 'on surface/page' "
       "when the page is not white.")
def _k19(ctx, out):
    light = ctx.theme_modes[0]
    dark = ctx.theme_modes[1] if len(ctx.theme_modes) > 1 else None
    for v in ctx.vars("theme"):
        item = "Theme:" + v["name"]
        for cl in clauses(v.get("description") or ""):
            mode = dark if (dark and re.search(r"\bdark\b", cl, re.I)) else light
            claims = [(m.group(2), m.group(1)) for m in re.finditer(
                r"(\d+(?:\.\d+)?):1 on (white|[a-z]+/[a-z0-9]+(?:[-/][a-z0-9]+)*)", cl)]
            claims += [(m.group(1), m.group(2)) for m in re.finditer(
                r"[Oo]n ([a-z]+/[a-z0-9]+(?:[-/][a-z0-9]+)*) it is (\d+(?:\.\d+)?):1", cl)]
            claims += [(m.group(1), m.group(2)) for m in re.finditer(
                r"on ([a-z]+/[a-z0-9]+(?:[-/][a-z0-9]+)*) \((\d+(?:\.\d+)?):1\)", cl)]
            fg = ctx.color(v["name"], mode)
            if not fg:
                continue
            page = ctx.page(mode)
            for bg, claimed in claims:
                if bg == "white":
                    bc = WHITE
                    if C.rgba_to_hex(page) != "#FFFFFF":
                        out.error(item, "says 'on white' but surface/page is %s: write 'on surface/page' (D22)"
                                  % C.rgba_to_hex(page))
                elif bg in ctx.theme_set:
                    bc = ctx.color(bg, mode)
                else:
                    out.error(item, "claims a ratio on %s, which is not a Theme colour" % bg)
                    continue
                if not bc:
                    continue
                r = contrast(fg, bc, page)
                if C.ratio_text(r)[:-2] != claimed:
                    out.error(item, "says %s:1 on %s; the colours give %s (%s)" % (claimed, bg, C.ratio_text(r),
                                                                                C.ratio_text(r, 2)))
            for m in re.finditer(r"on ([a-z]+/[a-z0-9]+(?:[-/][a-z0-9]+)*) \(white\)", cl):
                bc = ctx.color(m.group(1), mode)
                if bc and C.rgba_to_hex(bc) != "#FFFFFF":
                    out.error(item, "says %s is white; it is %s" % (m.group(1), C.rgba_to_hex(bc)))


@check("COL-11", "contrast", "Large-text threshold", "color 10 #11, 3.3; D26",
       "Restate the threshold from the type scale and the narrowest band: the smallest size that stays at 24px "
       "rendered, and the Desktop height that keeps it there.")
def _col11(ctx, out):
    lt = large_text_threshold(ctx)
    if not lt or not lt["sizePx"]:
        return
    for v in ctx.vars("theme"):
        d = v.get("description") or ""
        for m in re.finditer(r"\b(\d+)px and up\b", d):
            if not _eq(float(m.group(1)), lt["sizePx"]):
                out.error("Theme:" + v["name"], "says %spx and up; the threshold is %spx (24 ÷ %s = %s, next size)" % (
                    m.group(1), C.fmt(lt["sizePx"]), C.fmt(lt["factor"], 4), C.fmt(lt["exactPx"], 2)))
        for m in re.finditer(r"at least (\d+)px tall", d):
            if lt["minHeightPx"] and not _eq(float(m.group(1)), lt["minHeightPx"]):
                out.error("Theme:" + v["name"], "says at least %spx tall; the guard gives %dpx" % (
                    m.group(1), lt["minHeightPx"]))


@check("COL-12", "contrast", "Brand-surface and equal-colour cases (D25)", "color 10 #12; D25; UD-3, UD-4, UD-5",
       "Option A: state 'no focusable content on surface/brand', 'brand sections use selection:bg-inverse "
       "selection:text-inverse' and 'ghost buttons sit on page, subtle or raised surfaces, not muted' in the "
       "descriptions, or change the colours.")
def _col12(ctx, out):
    def docs(*names):
        return [cl for n in names for cl in clauses(ctx.desc("Theme", n))] + \
               [cl for n in names for cl in [ctx.desc("Theme", n)]]
    for mode in ctx.theme_modes:
        page = ctx.page(mode)
        suffix = " (%s)" % mode if len(ctx.theme_modes) > 1 else ""
        ring, brand = ctx.color("focus/ring", mode), ctx.color("surface/brand", mode)
        if ring and brand:
            r = contrast(ring, brand, page)
            if r < 3:
                stated = any(("surface/brand" in cl and PLACEMENT_RE.search(cl)) for cl in docs("focus/ring")) or \
                    any(("focus" in cl.lower() and PLACEMENT_RE.search(cl)) for cl in docs("surface/brand"))
                (out.info if stated else out.warn)("Theme:focus/ring" + suffix, "%s on surface/brand (UD-3): %s" % (
                    C.ratio_text(r, 2), "option A is stated" if stated else "state option A, no focusable content on "
                                                                          "surface/brand"))
        sel = ctx.color("selection/bg", mode)
        if sel:
            for s in ctx.surfaces():
                sc = ctx.color(s, mode)
                if not sc or not same_colour(sel, sc, page):
                    continue
                if s in BRAND_SURFACES:
                    stated = any("bg-inverse" in cl for cl in docs("selection/bg", "selection/fg", s))
                    (out.info if stated else out.warn)("Theme:selection/bg" + suffix, "equals %s (UD-4): %s" % (
                        s, "option A is stated" if stated else "a selection is invisible there; state option A, "
                                                               "selection:bg-inverse selection:text-inverse"))
                else:
                    out.error("Theme:selection/bg" + suffix, "equals %s: a selection is invisible on it" % s)
        for st in ("bg-hover", "bg-pressed"):
            gc = ctx.color("action/ghost/" + st, mode)
            if not gc:
                continue
            for s in ctx.base():
                sc = ctx.color(s, mode)
                if not sc or not same_colour(gc, sc, page):
                    continue
                if s == "surface/muted":
                    stated = any(("muted" in cl and (PLACEMENT_RE.search(cl) or re.search(r"\bnot\b", cl)))
                                 for cl in docs("action/ghost/bg", "action/ghost/bg-hover", "action/ghost/bg-pressed",
                                                "action/ghost/fg"))
                    (out.info if stated else out.warn)("Theme:action/ghost/" + st + suffix, "equals surface/muted "
                                                       "(UD-5): %s" % ("option A is stated" if stated else
                                                                       "a ghost %s is invisible on muted panels; state "
                                                                       "option A" % st[3:]))
                else:
                    out.error("Theme:action/ghost/" + st + suffix, "equals %s, where ghost buttons sit" % s)


@check("COL-13", "contrast", "Absolute claims", "color 10 #13; principles K-27",
       "Narrow the claim to the surfaces where it holds, or change the colour.")
def _col13(ctx, out):
    for v in ctx.vars("theme"):
        for cl in clauses(v.get("description") or ""):
            m = re.search(r"passes (AAA|AA)\b|\bat any size\b|\bany size\b", cl)
            if not m:
                continue
            need = TARGETS.get(m.group(1) or ctx.target, ctx.th)["text"]
            for mode in ctx.theme_modes[:1] if not re.search(r"\bdark\b", cl, re.I) else ctx.theme_modes:
                fg = ctx.color(v["name"], mode)
                surfaces = named_surfaces(cl, ctx, mode) or set(ctx.base())
                for s in sorted(surfaces):
                    bc = ctx.color(s, mode)
                    if fg and bc and contrast(fg, bc, ctx.page(mode)) < need:
                        out.error("Theme:" + v["name"], "claims %r but is %s on %s" % (
                            m.group(0), C.ratio_text(contrast(fg, bc, ctx.page(mode)), 2), s))


@check("COL-14", "contrast", "Monotonic states", "color 10 #14; 3.4 #6",
       "Order the state steps one way: rest, hover, pressed each further from the rest colour; a hover border more "
       "visible than the resting one.")
def _col14(ctx, out):
    groups = sorted({n.split("/")[1] for n in ctx.theme_names if n.startswith("action/") and n.count("/") == 2})
    for mode in ctx.theme_modes:
        page = ctx.page(mode)
        suffix = " (%s)" % mode if len(ctx.theme_modes) > 1 else ""
        for grp in groups:
            if grp == "disabled":
                continue
            cols = [ctx.color("action/%s/%s" % (grp, s), mode) for s in ("bg", "bg-hover", "bg-pressed")]
            if all(cols):
                ls = [luminance(c, page) for c in cols]
                if not (ls[0] < ls[1] < ls[2] or ls[0] > ls[1] > ls[2]):
                    out.warn("Theme:action/%s%s" % (grp, suffix), "bg states are not monotonic (luminance %s)" %
                             " → ".join(C.fmt(x, 3) for x in ls))
        for a, b in [("action/%s/border" % g, "action/%s/border-hover" % g) for g in groups] + \
                [("field/border", "field/border-hover")]:
            ca, cb = ctx.color(a, mode), ctx.color(b, mode)
            if ca and cb and contrast(cb, page, page) + 1e-9 < contrast(ca, page, page):
                out.warn("Theme:" + b + suffix, "the hover border is less visible than %s (%s vs %s)" % (
                    a, C.ratio_text(contrast(cb, page, page), 2), C.ratio_text(contrast(ca, page, page), 2)))


@check("COL-20", "contrast", "Effect styles", "color 10 #20; house-rules 10; D27",
       "Drop shadows only, named Shadow/<KEY>, each layer colour bound to color/black-alpha/10, the geometry stated "
       "in the description.")
def _col20(ctx, out):
    for e in ctx.m.get("effectStyles", []):
        item = "effect " + e["name"]
        if not re.match(r"^Shadow/[A-Z0-9]+$", e["name"]):
            out.error(item, "effect styles are named Shadow/<KEY>")
        d = e.get("description") or ""
        for i, layer in enumerate(e.get("layers") or []):
            if layer.get("type") != "DROP_SHADOW":
                out.error(item, "layer %d is %s; the house uses drop shadows only" % (i + 1, layer.get("type")))
            b = layer.get("boundColor")
            if not b:
                out.error(item, "layer %d colour is not bound to a colour primitive" % (i + 1))
                continue
            try:
                bc, bn = C.parse_ref(b)
            except C.CwError:
                continue
            bv = ctx.var(bc, bn)
            if bv and _is_rgba(bv["values"].get("Value")) and _is_rgba(layer.get("color")) and \
                    not _val_eq(bv["values"]["Value"], layer["color"]):
                out.error(item, "layer %d colour %s differs from %s %s" % (i + 1, hexa(layer["color"]), bn,
                                                                          hexa(bv["values"]["Value"])))
            if bn not in d:
                out.error(item, "the description does not name the bound colour %s" % bn)
            geo = " ".join("0" if _eq(layer.get(k, 0), 0) else "%spx" % C.fmt(layer.get(k, 0))
                           for k in ("x", "y", "blur", "spread"))
            if geo not in d:
                out.error(item, "the description does not state layer %d geometry %r" % (i + 1, geo))


# ---------------------------------------------------------------------------------------------------------------
# Generator pass-through (tailwind.md 12.6 A-C)
# ---------------------------------------------------------------------------------------------------------------

def _generate(ctx):
    if getattr(ctx, "_gen", None) is not None:
        return ctx._gen
    try:
        import cw_tailwind as T
        ctx._gen = T.generate(copy.deepcopy(ctx.m), allow_unverified=True)
    except C.CwError as e:
        ctx._gen = {"error": str(e)}
    except Exception as e:                          # the generator crashed: report it, do not stop the checks
        ctx._gen = {"error": "%s: %s" % (type(e).__name__, e)}
    return ctx._gen


def _meta_file(ctx):
    if not ctx.meta_path:
        return None
    try:
        return C.load_json(ctx.meta_path)
    except (C.CwError, OSError, ValueError) as e:
        return {"__error__": str(e)}


@check("TW-A", "generator", "Generator self-check", "tailwind 12.6 A; principles K-16; house-rules 11",
       "Fix the token the mismatch names (the CSS cascade must equal the Figma value in every band and mode).")
def _twa(ctx, out):
    meta = _meta_file(ctx)
    sc = None
    if meta and "__error__" not in meta:
        sc = meta.get("selfCheck") or meta.get("report")         # passed through when the generator records it
    if sc is None:
        g = _generate(ctx)
        if "error" in g:
            out.error("generator", "the generator refused the model: %s" % g["error"][:300])
            return
        sc = g["report"]
    mism = sc.get("mismatches") or 0
    issues = sc.get("issues") or []
    if mism:
        for m in [x for x in issues if "mismatch" in x or " != " in x][:mism] or ["%d mismatches" % mism]:
            out.error("generator", m)
    else:
        out.info("generator", "%s self-checks, 0 mismatches" % sc.get("checks", "?"))


@check("TW-B", "generator", "Generator issues", "tailwind 12.6 B; 14.4",
       "Fix each issue the generator lists; the CSS is written only when the list is empty.")
def _twb(ctx, out):
    g = _generate(ctx)
    if "error" in g:
        return                                              # TW-A reports the refusal
    for i in g.get("issues") or []:
        if "mismatch" in i:
            continue
        out.error("generator", i)


@check("TW-C", "generator", "CSS on disk matches a fresh generation", "tailwind 12.6 C; D18",
       "Regenerate with cw_tailwind.py from figma-model.json; never edit the theme CSS by hand.")
def _twc(ctx, out):
    css_path = ctx.css_path or (str(ctx.meta_path)[:-len(".meta.json")] if ctx.meta_path and
                                str(ctx.meta_path).endswith(".meta.json") else None)
    if not css_path and not ctx.meta_path:
        return
    g = _generate(ctx)
    if "error" in g:
        return
    meta = _meta_file(ctx)
    if meta is not None:
        if "__error__" in meta:
            out.error(str(ctx.meta_path), "cannot read the meta file: %s" % meta["__error__"])
        elif json.loads(json.dumps(C.normalise_numbers(g["meta"]))) != meta:
            out.error(str(ctx.meta_path), "the meta on disk differs from a fresh generation")
    if css_path:
        p = Path(css_path)
        if not p.exists():
            out.error(css_path, "the theme CSS is missing")
        elif p.read_text(encoding="utf-8") != g["css"]:
            out.error(css_path, "the theme CSS differs from a fresh generation (edited by hand, or stale)")
        else:
            out.info(css_path, "byte-identical to a fresh generation")


# ---------------------------------------------------------------------------------------------------------------
# Running
# ---------------------------------------------------------------------------------------------------------------

def _accept_list(model, accept):
    out = []
    for a in accept or []:
        cid, _, text = a.partition(":")
        out.append({"check": cid.strip(), "item": text.strip(), "reason": "--accept"})
    for a in ((model or {}).get("meta") or {}).get("acceptedExceptions") or []:
        if isinstance(a, dict) and a.get("check"):
            out.append({"check": a["check"], "item": a.get("item") or "", "reason": a.get("reason") or "model.meta"})
    return out


def _selected(cid, only):
    if not only:
        return True
    return any(cid == o or (o.endswith("-") and cid.startswith(o)) or cid.startswith(o + "-") for o in only)


def run_checks(model, answers=None, target=None, spec=None, meta_path=None, css_path=None, accept=None, sync=False,
               only=None):
    """Run every check. Returns {model, source, target, themeModes, summary, checks: [{id, group, title, refs, fix,
    status, findings}], roundTrip: [rows] or None}. status is error, warn, info, pass or skipped."""
    ctx = Ctx(model, answers=answers, target=target, spec=spec, meta_path=meta_path, css_path=css_path, sync=sync)
    acc = _accept_list(model, accept)
    results = []
    for chk in CHECKS:
        if not _selected(chk["id"], only):
            continue
        out = Out(chk["id"])
        if not ctx.ok and chk["id"] != "K-02":
            results.append(dict({k: chk[k] for k in ("id", "group", "title", "refs", "fix")}, status="skipped",
                                findings=[]))
            continue
        if chk["id"] == "K-02" and not ctx.ok:
            for e in ctx.schema:
                out.error("schema", e)
        else:
            try:
                chk["fn"](ctx, out)
            except Exception as e:                       # a crashing check is a failure, never the end of the run
                out.error("cw_check", "check crashed: %s: %s" % (type(e).__name__, e),
                          "report this as a bug in cw_check.py")
        for f in out.items:
            for a in acc:
                if a["check"] == f["check"] and f["severity"] in ("error", "warn") and \
                        (not a["item"] or a["item"] in f["item"] or a["item"] in f["message"]):
                    f["accepted"] = {"was": f["severity"], "reason": a["reason"]}
                    f["severity"] = "info"
                    break
        sevs = [f["severity"] for f in out.items]
        status = "error" if "error" in sevs else "warn" if "warn" in sevs else "info" if sevs else "pass"
        results.append(dict({k: chk[k] for k in ("id", "group", "title", "refs", "fix")}, status=status,
                            findings=out.items))
    count = {s: sum(1 for r in results if r["status"] == s) for s in ("error", "warn", "info", "pass", "skipped")}
    nfind = {s: sum(1 for r in results for f in r["findings"] if f["severity"] == s) for s in SEVERITIES}
    rt = diff_models(spec, model) if (spec is not None and ctx.ok) else None
    proj = (model.get("project") or {}) if isinstance(model, dict) else {}
    return {"format": "msay-checks/1", "model": proj.get("name"), "slug": proj.get("slug"),
            "source": model.get("source") if isinstance(model, dict) else None,
            "target": getattr(ctx, "target", "AA"), "themeModes": getattr(ctx, "theme_modes", []),
            "summary": {"checks": len(results), "byStatus": count, "findings": nfind,
                        "ok": count["error"] == 0},
            "checks": results, "roundTrip": rt}


def client01_exceptions():
    """The documented Client-01 exceptions (references/checks.md): {check id: worst severity}. With answers.json the
    open optical-sizing decision (K-30) is added."""
    return {"FIG-L1": "warn", "K-14": "warn", "LAY-13": "warn", "T-C13": "error", "COL-10": "warn", "COL-12": "warn"}


# ---------------------------------------------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------------------------------------------

def _clip(s, n):
    s = str(s)
    return s if len(s) <= n else s[:n - 1] + "…"


def format_table(res, verbose=False, limit=OUTPUT_LIMIT):
    s = res["summary"]
    head = "cw_check: %s (%s) · Theme %s · target %s · %d checks: %d pass, %d error, %d warn, %d info%s" % (
        res.get("model") or "?", res.get("source"), "/".join(res.get("themeModes") or []), res.get("target"),
        s["checks"], s["byStatus"]["pass"], s["byStatus"]["error"], s["byStatus"]["warn"], s["byStatus"]["info"],
        (", %d skipped" % s["byStatus"]["skipped"]) if s["byStatus"]["skipped"] else "")
    lines = [head]
    rt = res.get("roundTrip")
    if rt is not None:
        lines.append("Round trip (spec vs Figma): %d difference%s" % (len(rt), "" if len(rt) == 1 else "s"))
        if rt:
            lines.append("  %-5s %-34s %-16s %-24s %s" % ("SEV", "ITEM", "FIELD", "SPEC", "FIGMA"))
            for r in (rt if verbose else rt[:12]):
                lines.append("  %-5s %-34s %-16s %-24s %s" % (r["severity"], _clip(r["item"], 34),
                                                             _clip(r["field"], 16), _clip(r["spec"], 24),
                                                             _clip(r["figma"], 40)))
            if not verbose and len(rt) > 12:
                lines.append("  … and %d more (--verbose)" % (len(rt) - 12))
    lines.append("%-7s %-6s %4s  %s" % ("ID", "STATUS", "N", "FINDING (first) / FIX"))
    passed, infos = [], []
    order = sorted(res["checks"], key=lambda r: (SEV_RANK.get(r["status"], 9), CHECKS_ORDER.get(r["id"], 99)))
    for r in order:
        if r["status"] in ("pass", "skipped"):
            passed.append(r["id"] + ("(skipped)" if r["status"] == "skipped" else ""))
            continue
        if r["status"] == "info" and not verbose:
            infos.append(r["id"])
            continue
        fs = [f for f in r["findings"] if f["severity"] == r["status"]] or r["findings"]
        width = 300 if verbose else 150
        f0 = fs[0]
        lines.append("%-7s %-6s %4d  %s" % (r["id"], r["status"], len(fs), _clip("%s: %s" % (f0["item"],
                                                                                           f0["message"]), width)))
        if verbose:
            for f in r["findings"][1:]:
                lines.append("%-7s %-6s %4s  %s" % ("", f["severity"], "", _clip("%s: %s" % (f["item"], f["message"]),
                                                                                 width)))
        lines.append("%-7s %-6s %4s  fix: %s" % ("", "", "", _clip(r["fix"], 140 if not verbose else 400)))
    if infos:
        lines.append("INFO: " + ", ".join(infos))
    if passed:
        lines.append("PASS: " + ", ".join(passed))
    text = "\n".join(lines)
    if not verbose and len(text.encode("utf-8")) > limit:
        keep, size = [], 0
        for ln in lines:
            b = len(ln.encode("utf-8")) + 1
            if size + b > limit - 60:
                keep.append("… output cut at 4 KB: run with --verbose or --json --out FILE")
                break
            keep.append(ln)
            size += b
        text = "\n".join(keep)
    return text


def compact_json(res, verbose=False):
    if verbose:
        return res
    out = dict(res)
    out["checks"] = [dict({k: r[k] for k in ("id", "status")}, n=len(r["findings"]),
                          findings=[{k: f[k] for k in ("severity", "item", "message")} for f in r["findings"]
                                    if f["severity"] != "info"][:2])
                     for r in res["checks"]]
    if res.get("roundTrip"):
        out["roundTrip"] = res["roundTrip"][:8]
        out["roundTripCount"] = len(res["roundTrip"])
    return out


CHECKS_ORDER = {}


def _list_catalogue():
    lines = ["%-7s %-12s %s  [%s]" % (c["id"], c["group"], c["title"], c["refs"]) for c in CHECKS]
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------------------------------------------

def selftest():
    """Returns (ok, detail): colour maths, span logic, the large-text threshold, no crash on the generator's
    example models, mutations caught, and the Client-01 exception set when the fixture is present."""
    fails, n = [], [0]

    def eq(got, want, what):
        n[0] += 1
        if got != want:
            fails.append("%s: got %r, want %r" % (what, got, want))
    eq(C.ratio_text(contrast(C.hex_to_rgba("#000000"), WHITE), 2), "21.00:1", "black on white")
    eq(C.ratio_text(contrast(C.hex_to_rgba("#737373"), WHITE), 2), "4.74:1", "neutral-500 on white")
    eq(C.ratio_text(contrast(C.hex_to_rgba("#F54900"), C.hex_to_rgba("#FF6900")), 2), "1.25:1", "ring on brand")
    eq(C.ratio_text(contrast(C.hex_to_rgba("#000000", 0.1), WHITE), 2), "1.25:1", "hairline composited")
    rows = [(None, 4), ("tablet", 8), ("desktop", 12)]
    eq([span_hint(k, rows) for k in (1, 4, 5, 8, 9, 12)],
       ["col-span-1", "col-span-4", "col-span-full tablet:col-span-5", "col-span-full tablet:col-span-8",
        "col-span-full desktop:col-span-9", "col-span-full"], "span hints")
    eq(split_variants("aria-invalid:border-(length:--x)"), (["aria-invalid"], "border-(length:--x)"), "variants")
    eq(parse_utility("border-b-(length:--divider-width)"), ("border-b", None, "--divider-width", True), "utility")
    eq(_style_list("Body/LG to Body/XS, all Label and Mono styles",
                   [{"name": x} for x in ("Body/LG", "Body/MD", "Body/XS", "Label/SM", "Mono/MD", "Heading/XS")]),
       {"Body/LG", "Body/MD", "Body/XS", "Label/SM", "Mono/MD"}, "style list")
    try:
        import cw_tailwind as T
        for dark in (False, True):
            res = run_checks(T.example_model(dark))
            crashed = [f["message"] for r in res["checks"] for f in r["findings"] if "crashed" in f["message"]]
            eq(crashed, [], "no crash on the example model (dark=%s)" % dark)
            eq(len(format_table(res).encode("utf-8")) <= 4000, True, "compact output under 4 KB")
        m = T.example_model()
        m["collections"][1]["variables"][1]["scopes"] = ["ALL_FILLS"]
        res = run_checks(m, only=["FIG-L2"])
        eq(res["checks"][0]["status"], "error", "a wrong scope fires FIG-L2")
    except ImportError as e:
        fails.append("cw_tailwind import: %s" % e)
    fx = C.SKILL_DIR / "tests" / "fixtures" / "client01" / "model.json"
    if fx.exists():
        res = run_checks(C.load_json(fx))
        got = {r["id"]: r["status"] for r in res["checks"] if r["status"] in ("error", "warn")}
        eq(got, client01_exceptions(), "Client-01 exceptions")
        lt = large_text_threshold(Ctx(C.load_json(fx)))
        eq((lt["sizePx"], lt["minHeightPx"]), (32.0, 480), "Client-01 large-text threshold")
    return not fails, "%d checks, %d failed%s" % (n[0], len(fails), (": " + "; ".join(fails[:4])) if fails else "")


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

def _load(path, what):
    try:
        x = C.load_json(path)
    except C.CwError as e:
        raise C.CwError("%s: %s" % (what, e))
    except OSError as e:
        raise C.CwError("cannot read the %s %s: %s" % (what, path, e))
    if not isinstance(x, dict) or x.get("format") != C.MODEL_FORMAT:
        raise C.CwError("%s is not a %s model" % (path, C.MODEL_FORMAT))
    return x


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cw_check.py", description="Model checks, the spec-vs-Figma round trip and the "
                                 "contrast matrix for a msay-tokens/1 model. Exit 0 when nothing fails, 1 when a "
                                 "check fails, 2 on an input error.")
    ap.add_argument("model", nargs="?", help="model.json (the spec), or the only model to check")
    ap.add_argument("figma_model", nargs="?", help="figma-model.json: round trip against MODEL, then check this one")
    ap.add_argument("--answers", help="answers.json (contrast target, font axes)")
    ap.add_argument("--target", choices=sorted(TARGETS), help="contrast target (default from the answers, else AA)")
    ap.add_argument("--meta", help="<css>.meta.json from cw_tailwind.py: pass its self-check through, compare files")
    ap.add_argument("--css", help="theme CSS on disk (default: the --meta path without .meta.json)")
    ap.add_argument("--accept", action="append", default=[], metavar="ID[:TEXT]",
                    help="accept a documented exception (its findings become info); repeatable")
    ap.add_argument("--sync", action="store_true", help="round trip after designer edits: differences are warn")
    ap.add_argument("--only", help="comma list of check ids or prefixes (e.g. COL-,K-19)")
    ap.add_argument("--json", action="store_true", help="print JSON (compact unless --verbose)")
    ap.add_argument("--out", help="write the full JSON result to this file")
    ap.add_argument("--verbose", action="store_true", help="every finding and the full fix hints")
    ap.add_argument("--fail-on", choices=("error", "warn"), default="error", help="severity that fails the run")
    ap.add_argument("--list", action="store_true", help="print the check catalogue and exit")
    ap.add_argument("--selftest", action="store_true", help="run the module selftest")
    a = ap.parse_args(argv)
    if a.selftest:
        ok, detail = selftest()
        print(("PASS " if ok else "FAIL ") + detail)
        return 0 if ok else 1
    if a.list:
        print(_list_catalogue())
        return 0
    if not a.model:
        ap.print_usage(sys.stderr)
        print("error: give a model file (or --list, --selftest)", file=sys.stderr)
        return 2
    try:
        first = _load(a.model, "model")
        spec, model = (first, _load(a.figma_model, "Figma model")) if a.figma_model else (None, first)
        answers = C.load_json(a.answers) if a.answers else None
    except C.CwError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    only = [x.strip() for x in a.only.split(",") if x.strip()] if a.only else None
    res = run_checks(model, answers=answers, target=a.target, spec=spec, meta_path=a.meta, css_path=a.css,
                     accept=a.accept, sync=a.sync, only=only)
    if a.out:
        C.save_json(a.out, res)
    if a.json:
        print(json.dumps(compact_json(res, a.verbose), ensure_ascii=False, indent=None if not a.verbose else 1))
    else:
        print(format_table(res, a.verbose))
    s = res["summary"]["byStatus"]
    return 1 if s["error"] or (a.fail_on == "warn" and s["warn"]) else 0


CHECKS_ORDER.update({c["id"]: i for i, c in enumerate(CHECKS)})

if __name__ == "__main__":
    sys.exit(main())
