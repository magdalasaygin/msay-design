#!/usr/bin/env python3
"""cw_tailwind.py: token model -> Tailwind CSS v4 theme file + meta, with a self-check.

Input: a msay-tokens/1 model whose source is "figma" (ingested from a full dump) or "figma-verified" (every item
hash matches the live file). A "spec" model is refused: the CSS comes only from what Figma has confirmed (D18).
Output: <root>/<codegen.outFile> (tokens/<slug>-theme.css) and <css>.meta.json, written only when the run is clean.

The generator is the Client-01 gen_theme.py made project-agnostic (tailwind.md 14.2, all 18 points; 14.4 algorithm):
the Client-01 model with the Client-01 codegen block reproduces client01-theme.css byte for byte (sha1 d94e24b3...) and
the self-check 693 / 0 / 0. Dark mode (D15) adds @custom-variant dark and a .dark block with the Theme variables
whose Dark value differs; the self-check then covers every band in both Theme modes.

Usage:
  cw_tailwind.py MODEL [--codegen FILE] [--root DIR | --out FILE] [--dry-run] [--force] [--verbose]
  cw_tailwind.py DUMP.tsv --from-v4-tsv --codegen FILE --name NAME [--slug SLUG] ...   (V4 TSV adapter, Client-01)
  cw_tailwind.py --selftest
Exit: 0 clean (files written); 1 issues or self-check mismatches (nothing written unless --force);
2 input or usage error, including the D18 refusal.
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_common as C  # noqa: E402

fmt = C.fmt
rem = C.css_rem
VAR = C.CSS_VAR_RE

# tailwind.md 14.2 #4: the @theme allowlist. Everything else goes to :root.
THEME_NAMESPACES = ("--color-", "--background-color-", "--text-color-", "--border-color-", "--font-", "--tracking-",
                    "--text-", "--container-", "--shadow-", "--breakpoint-")
NEVER_IN_THEME = ("--padding-", "--gap-", "--spacing-", "--radius-")
# 14.2 #9: the fixed clears. Namespaces with Tailwind defaults that the house redefines, plus radius (Component radii).
CLEARS = ["--breakpoint-*", "--color-*", "--font-*", "--font-weight-*", "--tracking-*", "--text-*", "--container-*",
          "--shadow-*", "--radius-*"]
TAILWIND_DEFAULT_NS = {"--color-": "--color-*", "--font-weight-": "--font-weight-*", "--font-": "--font-*",
                       "--tracking-": "--tracking-*", "--text-": "--text-*", "--container-": "--container-*",
                       "--shadow-": "--shadow-*", "--breakpoint-": "--breakpoint-*"}
NO_DEFAULTS_NS = ("--background-color-", "--text-color-", "--border-color-")   # Tailwind ships nothing here
DEFERRED_NS = {"motion": ("--ease-*", "--animate-*"), "z-index": ()}             # never cleared (D16)
# 14.2 #5: the fixed unit table (Figma names) and the groups allowed to hold raw FLOAT values outside Primitives.
UNITLESS = {"scale/unit", "scale/reference-width", "scale/reference-height", "scale/safe-height", "grid/columns"}
PX = {"scale/min-width", "scale/max-width"}
RAW_OK_GROUPS = ("scale", "grid", "col-span")
GENERIC_FAMILIES = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-serif", "ui-sans-serif",
                    "ui-monospace", "ui-rounded", "emoji", "math", "fangsong"}
CSS_WIDE = {"inherit", "initial", "unset", "revert", "revert-layer", "default"}
CASE_WORD = {"UPPER": "uppercase", "LOWER": "lowercase", "TITLE": "capitalize"}

THEME_HEAD = [
    "@theme static {",
    "  /* Our system only: drop every default scale that the project redefines, and the default radius scale, which "
    "the Component radius tokens replace. */",
] + ["  %s: initial;" % c for c in CLEARS] + [
    "  --spacing: 0.25rem; /* Tailwind default, stated: the spacing primitives are calc(var(--spacing) * n) */", ""]
CUSTOM_VARIANT = "@custom-variant dark (&:where(%s, %s *));"


# ---------------------------------------------------------------------------------------------------------------
# Font stacks (14.2 #7; D28: the real web family first, then the Figma stand-in, then the generic fallbacks)
# ---------------------------------------------------------------------------------------------------------------

def _single_ident(name):
    return bool(re.match(r"^-?[A-Za-z_][A-Za-z0-9_-]*$", name)) and name.lower() not in GENERIC_FAMILIES | CSS_WIDE


def css_family(name, first=False):
    """One family in a CSS font stack: quoted unless it is a single CSS identifier (generic keywords stay bare in
    the fallbacks; as the first family a generic keyword is quoted, because it names a real font then)."""
    if not first and (name in GENERIC_FAMILIES or _single_ident(name)):
        return name
    if first and _single_ident(name):
        return name
    return '"%s"' % name.replace('"', "")


def font_stack(family, fallback, web_family=None):
    """CSS stack: [web family,] Figma family, fallbacks. 'Google Sans Flex' + sans -> '"Google Sans Flex", ui-sans-serif,
    system-ui, sans-serif' (byte-equal to Client-01)."""
    names = ([web_family] if web_family and web_family != family else []) + [family]
    names += [f for f in fallback if f not in names]
    return ", ".join(css_family(n, i == 0) for i, n in enumerate(names))


def font_stack_plain(family, fallback, web_family=None):
    """The same stack without quotes, as the description's 'CSS: ' line writes it."""
    return ", ".join(x.strip('"') for x in font_stack(family, fallback, web_family).split(", "))


# ---------------------------------------------------------------------------------------------------------------
# The generator
# ---------------------------------------------------------------------------------------------------------------

def decl(name, val, comment, indent="  "):
    s = "%s%s: %s;" % (indent, name, val)
    return s + (" /* %s */" % comment if comment else "")


class _Gen:
    def __init__(self, model, codegen):
        self.model, self.cg = model, codegen
        self.colls = model["collections"]
        self.by_role = {c["role"]: c for c in self.colls}
        self.index = {(c["name"], v["name"]): (c, v) for c in self.colls for v in c["variables"]}
        self.issues = []
        self.bands = [b["mode"] for b in codegen["bands"]]
        theme = self.by_role.get("theme")
        self.theme_modes = list(theme["modes"]) if theme else ["Light"]
        self.dark = codegen.get("darkMode") or None
        self.dark_mode_name = self.theme_modes[1] if len(self.theme_modes) > 1 else None
        self.band_coll = self.by_role.get("responsive")
        self.default_ctx = (self.band_coll["modes"][0] if self.band_coll else self.bands[-1], self.theme_modes[0])
        self.declared, self.placement = {}, {}
        self.group = None
        self.fonts = {f["family"]: f for f in model.get("fonts") or []}
        self._theme_dep = {}

    # -- lookups ---------------------------------------------------------------------------------------------
    def find(self, reference):
        key = C.parse_ref(reference)
        if key not in self.index:
            raise C.CwError("unknown variable %s" % reference)
        return self.index[key]

    @staticmethod
    def val_for(c, v, ctx):
        for m in ctx:
            if m in c["modes"]:
                return v["values"][m]
        return v["values"][c["modes"][0]]

    def target(self, c, v, ctx):
        x = self.val_for(c, v, ctx)
        if not C.is_alias(x):
            return None
        t = self.find(x["alias"])
        if t[1] is v:
            raise C.CwError("self alias: %s:%s" % (c["name"], v["name"]))
        return t

    def terminal(self, c, v, ctx):
        seen = set()
        t = (c, v)
        while True:
            key = (t[0]["name"], t[1]["name"])
            if key in seen:
                raise C.CwError("alias cycle at %s:%s" % key)
            seen.add(key)
            nxt = self.target(t[0], t[1], ctx)
            if nxt is None:
                return t
            t = nxt

    @staticmethod
    def css_name(v):
        return C.css_name_from_web(v["web"])

    def depends_on_theme(self, c, v):
        """True when the value can differ between Theme modes (the variable is a Theme one or aliases one)."""
        key = (c["name"], v["name"])
        if key in self._theme_dep:
            return self._theme_dep[key]
        self._theme_dep[key] = False
        dep = c["role"] == "theme" and len(self.theme_modes) > 1
        if not dep:
            for x in v["values"].values():
                if C.is_alias(x):
                    tc, tv = self.find(x["alias"])
                    if self.depends_on_theme(tc, tv):
                        dep = True
                        break
        self._theme_dep[key] = dep
        return dep

    # -- values ----------------------------------------------------------------------------------------------
    def hexc(self, col, where):
        if col["a"] == 0:
            return "transparent"
        h = "#%02x%02x%02x" % tuple(round(col[k] * 255) for k in ("r", "g", "b"))
        if col["a"] < 1:
            self.issues.append("alpha colour without syntax: " + where)
        return h

    def unit_kind(self, v):
        """rem, px, unitless, em, ms or number for a FLOAT (14.2 #5, #6; the cssUnit override wins)."""
        if v.get("cssUnit"):
            return v["cssUnit"]
        n, nm = v["name"], self.css_name(v) or ""
        if nm.startswith("--font-weight-"):
            return "number"
        if nm.startswith("--tracking-"):
            return "em"
        if nm.startswith("--breakpoint-"):
            return "px"
        if n.startswith("duration/") or n.startswith("motion/duration/"):
            return "ms"
        if n.startswith("layer/") or n.startswith("z/"):
            return "number"
        if n in UNITLESS:
            return "unitless"
        if n in PX:
            return "px"
        return "rem"

    def fallback_for(self, v, family):
        nm = self.css_name(v)
        fb = (v.get("css") or {}).get("fallback")
        if fb:
            return fb
        fb = (self.cg.get("fontStacks") or {}).get(nm)
        if fb:
            return fb
        f = self.fonts.get(family)
        if f and f.get("class") in C.FONT_FALLBACKS:
            return C.FONT_FALLBACKS[f["class"]]
        self.issues.append("font stack without fallbacks: %s" % v["name"])
        return []

    def stack_for(self, v, family):
        return font_stack(family, self.fallback_for(v, family), (v.get("css") or {}).get("family"))

    def literal(self, c, v, ctx):
        """CSS value of a variable that holds a raw value in this context -> (value, px comment or None)."""
        x = self.val_for(c, v, ctx)
        where = "%s:%s" % (c["name"], v["name"])
        t = v["type"]
        if t == "COLOR":
            return self.hexc(x, where), None
        if t == "STRING":
            if v["name"].startswith("font-family/"):
                return self.stack_for(v, x), None
            return x, None                  # string tokens (easings, etc.) are emitted verbatim
        if t == "BOOLEAN":
            self.issues.append("BOOLEAN variable with a CSS name has no CSS form: " + where)
            return "1" if x else "0", None
        if c["role"] in ("responsive", "component") and v["name"].split("/")[0] not in RAW_OK_GROUPS:
            self.issues.append("raw value in %s: only scale/*, grid/* and col-span/* hold raw values; alias a "
                               "primitive (14.2 #5)" % where)
        k = self.unit_kind(v)
        if k in ("number", "unitless"):
            return fmt(x), None
        if k == "em":
            return fmt(float(x) / 100) + "em", None
        if k == "px":
            return fmt(x) + "px", None
        if k == "ms":
            return fmt(x) + "ms", None
        return rem(x), fmt(x) + "px"

    def value(self, c, v, ctx):
        """CSS value + comment for a variable in a context, following aliases mechanically (gen_theme.py value())."""
        t = self.target(c, v, ctx)
        if t is None:
            return self.literal(c, v, ctx)
        tn = self.css_name(t[1])
        if tn:
            return "var(%s)" % tn, None                       # the target has its own CSS variable
        termc, term = self.terminal(c, v, ctx)
        syn, x = term["web"], self.val_for(termc, term, ctx)
        if term["type"] == "COLOR":
            return syn, None                                  # transparent, color-mix(...)
        if re.match(r"^calc\(var\(--spacing\) \* [\d.]+\)$", syn) or re.match(r"^[\d.]+rem$", syn) or syn == "0":
            m = re.match(r"^calc\(var\(--spacing\) \* ([\d.]+)\)$", syn)
            if m and abs(float(m.group(1)) * 4 - float(x)) > 1e-6:
                self.issues.append("spacing syntax mismatch: %s %s" % (term["name"], syn))
            m = re.match(r"^([\d.]+)rem$", syn)
            if m and abs(float(m.group(1)) * 16 - float(x)) > 1e-6:
                self.issues.append("rem syntax mismatch: %s %s" % (term["name"], syn))
            return rem(x), fmt(x) + "px"
        if re.match(r"^[\d.]+px$", syn):
            if abs(float(syn[:-2]) - float(x)) > 1e-6:
                self.issues.append("px syntax mismatch: " + term["name"])
            return syn, None
        if syn.startswith("calc(infinity"):
            return syn, "pill"
        self.issues.append("unhandled alias target syntax: %s -> %s (%s)" % (v["name"], term["name"], syn))
        return syn, None

    def floor(self, pair):
        """14.2 #8 / D30: a rem font size the floor applies to -> max(rem, floor px)."""
        fl = self.cg.get("smallTextFloor")
        val, comment = pair
        if not fl or not comment or not val.endswith("rem") or not comment.endswith("px"):
            return pair
        px = float(comment[:-2])
        if not C.floor_applies(px, fl):
            return pair
        return "max(%s, %spx)" % (val, fmt(fl["floorPx"])), "%spx, never below %spx" % (fmt(px), fmt(fl["floorPx"]))

    def kind_of(self, c, v, ctx):
        """The unit kind of the value a variable finally holds (meta unitKind, checks D, G, H, I)."""
        tc, tv = self.terminal(c, v, ctx)
        if tv["type"] == "COLOR":
            return "color"
        if tv["type"] == "STRING":
            return "string"
        if tv["type"] == "BOOLEAN":
            return "boolean"
        if self.css_name(tv):
            return self.unit_kind(tv)
        syn = tv["web"]
        if syn.startswith("calc(infinity"):
            return "pill"
        return "px" if syn.endswith("px") else "rem"

    # -- emission --------------------------------------------------------------------------------------------
    def head(self, lines, c, v, indent="  "):
        g = c["name"] + " / " + v["name"].split("/")[0]
        if g != self.group:
            if lines and lines[-1] != "":
                lines.append("")
            lines.append("%s/* %s */" % (indent, g))
            self.group = g

    def declare(self, name, c, v):
        if name in self.declared:
            self.issues.append("duplicate CSS name %s (%s and %s)" % (name, self.declared[name],
                                                                      c["name"] + ":" + v["name"]))
            return False
        self.declared[name] = c["name"] + ":" + v["name"]
        return True

    def dest_for(self, c, nm):
        in_theme = nm.startswith(THEME_NAMESPACES)
        if nm.startswith(NEVER_IN_THEME) and in_theme:
            self.issues.append("%s may not be placed in @theme (14.2 #4)" % nm)
            in_theme = False
        if c["role"] in ("primitives", "theme") and not in_theme:
            self.issues.append("%s:%s has the CSS name %s, outside the @theme namespaces (14.2 #4)"
                               % (c["name"], nm, nm))
        return in_theme

    def emit(self):
        theme, root = list(THEME_HEAD), []
        media = [[] for _ in self.bands]          # media[0] unused: band 0 is the base block
        dark = []
        self.dark_overrides = []
        for c in self.colls:
            band_coll = c is self.band_coll
            if not band_coll and len(c["modes"]) > 1 and c["role"] != "theme":
                raise C.CwError("collection %s has modes %s; only Responsive (bands) and Theme (Light, Dark) may "
                                "have several" % (c["name"], c["modes"]))
            for v in C.grouped(c["variables"]):
                nm = self.css_name(v)
                if not nm:
                    continue    # raw primitives without a CSS variable (spacing, radius, border width, font size, ...)
                if not band_coll:
                    val, cm = self.value(c, v, (c["modes"][0],))
                    if not self.declare(nm, c, v):
                        continue
                    in_theme = self.dest_for(c, nm)
                    dest = theme if in_theme else root
                    self.placement[nm] = "theme" if in_theme else "root"
                    self.head(dest, c, v)
                    dest.append(decl(nm, val, cm))
                else:
                    vals = [self.value(c, v, (b, self.theme_modes[0])) for b in self.bands]
                    if v["name"].startswith("font-size/"):
                        vals = [self.floor(p) for p in vals]
                    if nm in self.declared:
                        # a role that resolves to the primitive of the same CSS name in every mode is one variable
                        if all(p == vals[0] for p in vals) and vals[0][0] == "var(%s)" % nm:
                            continue
                        self.issues.append("duplicate CSS name %s" % nm)
                        continue
                    self.declared[nm] = c["name"] + ":" + v["name"]
                    in_theme = self.dest_for(c, nm)
                    dest = theme if in_theme else root
                    self.placement[nm] = "theme" if in_theme else "root"
                    self.head(dest, c, v)
                    dest.append(decl(nm, vals[0][0], vals[0][1]))
                    for i in range(1, len(self.bands)):
                        if vals[i] != vals[i - 1]:
                            media[i].append(decl(nm, vals[i][0], vals[i][1], "    "))
        # Dark mode (D15): only the Theme variables whose Dark value differs, under the dark selector.
        if self.dark_mode_name:
            tc = self.by_role["theme"]
            group = None
            for v in C.grouped(tc["variables"]):
                nm = self.css_name(v)
                if not nm or self.declared.get(nm) != tc["name"] + ":" + v["name"]:
                    continue
                light = self.value(tc, v, (self.theme_modes[0],))
                dk = self.value(tc, v, (self.dark_mode_name,))
                if dk != light:
                    g = tc["name"] + " / " + v["name"].split("/")[0]
                    if g != group:
                        if dark:
                            dark.append("")
                        dark.append("  /* %s */" % g)
                        group = g
                    dark.append(decl(nm, dk[0], dk[1]))
                    self.dark_overrides.append(nm)
        self.text_companions(theme)
        self.effects(theme)
        theme.append("}")
        return theme, root, media, dark

    def text_companions(self, theme):
        styles = self.model.get("textStyles") or []
        self.type_rows = []
        if not styles:
            return
        tracking = {}
        prim = self.by_role.get("primitives")
        for v in (prim["variables"] if prim else []):
            nm = self.css_name(v)
            if nm and nm.startswith("--tracking-"):
                tc, tv = self.terminal(prim, v, (prim["modes"][0],))
                tracking[round(float(self.val_for(tc, tv, (prim["modes"][0],))), 4)] = nm
        theme += ["", "  /* Text styles: text-NAME also sets letter spacing and weight (line height is the "
                      "--line-height token above). */"]
        for s in styles:
            key = "--text-" + C.style_key(s["name"])
            role = s["name"].split("/")[0].lower()
            if key not in self.declared:
                self.issues.append("text style without a font-size token: " + s["name"])
            if key + "--line-height" not in self.declared:
                self.issues.append("text style without a line-height token: " + s["name"])
            unit, lsv = s["letterSpacing"]["unit"], float(s["letterSpacing"]["value"])
            if unit != "PERCENT" and lsv != 0:
                self.issues.append("letter spacing not in percent: " + s["name"])
            tr = tracking.get(round(lsv, 4))
            if not tr:
                self.issues.append("letter spacing %s has no primitive: %s" % (lsv, s["name"]))
                tr_val = fmt(lsv / 100) + "em"
            else:
                tr_val = "var(%s)" % tr
            theme.append(decl(key + "--letter-spacing", tr_val, None))
            wkey = "--font-weight-" + role
            bw = s["bound"].get("fontWeight")
            if bw:
                try:
                    wname = self.css_name(self.find(bw)[1])
                    if wname:
                        wkey = wname
                except C.CwError as e:
                    self.issues.append("%s: %s" % (s["name"], e))
            if wkey not in self.declared:
                self.issues.append("no role weight for " + s["name"])
            theme.append(decl(key + "--font-weight", "var(%s)" % wkey, None))
            famv = None
            if s["bound"].get("fontFamily"):
                try:
                    famv = self.find(s["bound"]["fontFamily"])
                except C.CwError as e:
                    self.issues.append("%s: %s" % (s["name"], e))
            if not famv:
                self.issues.append("text style without a bound family: " + s["name"])
            else:
                tc, tv = self.terminal(famv[0], famv[1], self.default_ctx)
                if self.val_for(tc, tv, self.default_ctx) != s["fontFamily"]:
                    self.issues.append("text style family differs from its variable: " + s["name"])
            word = CASE_WORD.get(s["textCase"])
            if word and s.get("description"):
                _, hint = C.split_hint(s["description"])
                if word not in (hint or "").split():
                    self.issues.append("text style %s is %s but its Tailwind hint lacks %s (14.2 #10)"
                                       % (s["name"], s["textCase"], word))
            self.type_rows.append([s["name"], key, self.css_name(famv[1]) if famv else None, s["textCase"]])

    def effects(self, theme):
        effects = self.model.get("effectStyles") or []
        if not effects:
            return
        theme += ["", "  /* Effect styles */"]
        px = lambda n: "0" if float(n) == 0 else fmt(n) + "px"   # noqa: E731
        for e in effects:
            if not e["name"].startswith("Shadow/"):
                self.issues.append("effect style %s: the name must start with Shadow/ (14.2 #11)" % e["name"])
            parts = []
            for layer in e["layers"]:
                if layer["type"] != "DROP_SHADOW" or not layer["visible"]:
                    self.issues.append("unhandled effect in " + e["name"])
                    continue
                col = layer["color"]
                if layer.get("boundColor"):
                    try:
                        bc, bv = self.find(layer["boundColor"])
                        tc, tv = self.terminal(bc, bv, self.default_ctx)
                        want = self.val_for(tc, tv, self.default_ctx)
                        if [round(want[k], 4) for k in "rgba"] != [round(col[k], 4) for k in "rgba"]:
                            self.issues.append("effect colour differs from its bound variable: " + e["name"])
                    except C.CwError as ex:
                        self.issues.append("%s: %s" % (e["name"], ex))
                parts.append("%s %s %s %s rgb(%d %d %d / %s)" % (
                    px(layer["x"]), px(layer["y"]), px(layer["blur"]), px(layer["spread"]), round(col["r"] * 255),
                    round(col["g"] * 255), round(col["b"] * 255), fmt(col["a"])))
            theme.append(decl("--" + e["name"].lower().replace("/", "-"), ", ".join(parts), None))

    # -- base layer and header -------------------------------------------------------------------------------
    def css_of(self, reference, what):
        try:
            nm = self.css_name(self.find(reference)[1])
        except C.CwError as e:
            self.issues.append("base rules: %s: %s" % (what, e))
            return "--missing"
        if not nm:
            self.issues.append("base rules need a CSS variable for %s (%s)" % (what, reference))
            return "--missing"
        if nm not in self.declared:
            self.issues.append("base rules need %s" % nm)
        return nm

    def band_number(self, reference, mode):
        c, v = self.find(reference)
        tc, tv = self.terminal(c, v, (mode, self.theme_modes[0]))
        return float(self.val_for(tc, tv, (mode, self.theme_modes[0])))

    def base_layer(self):
        b = self.cg["base"]
        rs = {k: self.css_of(r, "rootScaling." + k) for k, r in b["rootScaling"].items()}
        ring = {k: self.css_of(r, "focusRing." + k) for k, r in b["focusRing"].items()}
        sel = {k: self.css_of(r, "selection." + k) for k, r in b["selection"].items()}
        bg = self.css_of(b["body"]["background"], "body.background")
        fg = self.css_of(b["body"]["color"], "body.color")
        style = [s for s in self.model.get("textStyles") or [] if s["name"] == b["body"]["textStyle"]]
        if not style:
            self.issues.append("base rules: no text style %s for the body" % b["body"]["textStyle"])
            fam = wgt = size = "--missing"
            ls = 0
        else:
            s = style[0]
            fam = self.css_of(s["bound"]["fontFamily"], "body font family")
            wgt = self.css_of(s["bound"]["fontWeight"], "body font weight")
            size = "--text-" + C.style_key(s["name"])
            if size not in self.declared:
                self.issues.append("base rules need %s" % size)
            ls = float(s["letterSpacing"]["value"])
        for bd in self.cg["bands"][1:]:
            self.css_of(bd["breakpoint"], "band breakpoint")
        scale = "clamp(var(%s), 100vw, var(%s))" % (rs["minWidth"], rs["maxWidth"])
        ratio = "(var(%s) / var(%s))" % (rs["referenceWidth"], rs["unit"])
        docs = self.cg.get("docs")
        lines = ["@layer base {",
                 "  /* Root scaling%s: 1rem = %spx at the reference width of each band, then follows the viewport. */"
                 % (" (%s)" % docs["scalingBoard"] if docs else "", fmt(self.cg["designUnitPx"])),
                 "  html {",
                 "    font-size: calc(",
                 "      " + scale,
                 "      / " + ratio,
                 "    );",
                 "    scrollbar-gutter: %s;" % b["scrollbarGutter"],
                 "  }"]
        guard = [i for i, bd in enumerate(self.cg["bands"]) if bd.get("heightGuard")]
        if guard:
            i = guard[0]
            bp = self.band_number(self.cg["bands"][i]["breakpoint"], self.bands[i])
            inner = ["calc(",
                     "  " + scale,
                     "  / " + ratio,
                     "),",
                     "calc(100vh / (var(%s) / var(%s)))" % (rs["safeHeight"], rs["unit"])]
            floor_px = b.get("heightGuardMinRootPx")
            if floor_px:
                body = ["font-size: max(", "  %spx," % fmt(floor_px), "  min("] + ["    " + x for x in inner] + \
                       ["  )", ");"]
            else:
                body = ["font-size: min("] + ["  " + x for x in inner] + [");"]
            lines += ["",
                      "  /* %s: never let the root outgrow the viewport height (ultrawide guard). */" % self.bands[i],
                      "  @media (min-width: %spx) {" % fmt(bp),
                      "    html {"] + ["      " + x for x in body] + ["    }", "  }"]
        lines += ["",
                  "  body {",
                  "    background-color: var(%s);" % bg,
                  "    color: var(%s);" % fg,
                  "    font-family: var(%s);" % fam,
                  "    font-weight: var(%s);" % wgt,
                  "    font-size: var(%s);" % size,
                  "    line-height: var(%s--line-height);" % size]
        if ls != 0:
            lines.append("    letter-spacing: var(%s--letter-spacing);" % size)
        if b.get("fontOpticalSizing") == "none":
            lines.append("    font-optical-sizing: none;")
        lines += ["  }",
                  "",
                  "  :focus-visible {",
                  "    outline: var(%s) solid var(%s);" % (ring["width"], ring["color"]),
                  "    outline-offset: var(%s);" % ring["offset"],
                  "  }",
                  "",
                  "  ::selection {",
                  "    background-color: var(%s);" % sel["background"],
                  "    color: var(%s);" % sel["color"],
                  "  }",
                  "}"]
        return "\n".join(lines)

    def header(self):
        p = self.model["project"]
        docs = self.cg.get("docs")
        refw = self.cg["base"]["rootScaling"]["referenceWidth"]
        widths = " / ".join(fmt(self.band_number(refw, m)) for m in reversed(self.bands))
        floor = C.floor_sentence(self.cg.get("smallTextFloor"))
        lines = ["/* %s design tokens for Tailwind CSS v4." % p["name"],
                 "   Generated from the variables and styles of the %s Figma file%s: do not edit by hand."
                 % (p["name"], " (%s)" % docs["codeMappingBoard"] if docs else ""),
                 '   Use: @import "tailwindcss"; then @import this file.',
                 "   Figma works in px at the reference widths %s; code uses rem (px / %s) and scales the root per band."
                 % (widths, fmt(self.cg["designUnitPx"])),
                 "   Borders, hairlines, the focus ring and shadows stay px." + (" " + floor if floor else "")]
        if self.dark_mode_name:
            sel = self.dark["selector"]
            lines.append("   Dark mode: put the class %s on the html element; the %s block switches the Theme colours "
                         "and the dark: variant follows it." % (sel[1:], sel))
        if "motion" in self.cg.get("deferred", []):
            lines.append("   Motion keeps the Tailwind defaults until the motion design is decided.")
        if self.cg.get("uppercaseLangNote") and any(
                st.get("textCase") == "UPPER" for st in self.model.get("textStyles") or []):
            lines.append("   " + C.UPPERCASE_NOTE_CSS)       # Turkish i -> İ needs the page language (D7)
        lines[-1] += " */"
        return lines

    def assemble(self):
        theme, root, media, dark = self.emit()
        base = self.base_layer()
        resp = self.band_coll["name"] if self.band_coll else "Responsive"
        comp = (self.by_role.get("component") or {}).get("name", "Component")
        css = self.header() + [""]
        if self.dark_mode_name:
            sel = self.dark["selector"]
            css += [CUSTOM_VARIANT % (sel, sel), ""]
        css += theme
        if self.dark_mode_name:
            css += ["", "/* Dark mode: the %s class switches the Theme colours; only the variables whose %s value "
                        "differs are listed. */" % (self.dark["selector"], self.dark_mode_name),
                    "%s {" % self.dark["selector"]] + dark + ["}"]
        css += ["", "/* The other %s tokens and the %s tokens. %s first: the base values are the %s mode; the media "
                    "queries below also redefine the %s type and max-width tokens declared in @theme. */"
                % (resp, comp, self.bands[0], self.bands[0], resp), ":root {"] + root + ["}", ""]
        self.bp_px = [None]
        for i in range(1, len(self.bands)):
            bp = self.band_number(self.cg["bands"][i]["breakpoint"], self.bands[i])
            self.bp_px.append(bp)
            css += ["/* %s mode */" % self.bands[i], "@media (min-width: %spx) {" % fmt(bp), "  :root {"] + media[i] + \
                   ["  }", "}", ""]
        css += [base, ""]
        text = re.sub(r"\n{3,}", "\n\n", "\n".join(css))
        self.counts = {"theme": len(theme), "root": len(root), "bands": {self.bands[i]: len(media[i])
                                                                          for i in range(1, len(self.bands))},
                       "dark": len(self.dark_overrides) if self.dark_mode_name else None}
        return text

    # -- self-check (check A) ---------------------------------------------------------------------------------
    def self_check(self, text):
        th = _block(r"@theme(?: static)? \{(.*?)\n\}", text)
        rt = _block(r"\n:root \{(.*?)\n\}", text)
        med = {float(w): _parse(b) for w, b in
               re.findall(r"@media \(min-width: ([\d.]+)px\) \{\n  :root \{(.*?)\n  \}\n\}", text, re.S)}
        dk = _block(r"\n%s \{(.*?)\n\}" % re.escape(self.dark["selector"]), text) if self.dark_mode_name else {}

        def cascade(name, ctx):
            band, tmode = ctx
            v = th.get(name, rt.get(name))
            for k in range(1, self.bands.index(band) + 1):
                if name in med.get(self.bp_px[k], {}):
                    v = med[self.bp_px[k]][name]
            if tmode == self.dark_mode_name and name in dk:
                v = dk[name]
            return v

        def to_px(val, ctx, depth=0):
            if val is None or depth > 12:
                return None
            val = val.strip()
            m = VAR.match(val)
            if m:
                return to_px(cascade(m.group(1), ctx), ctx, depth + 1)
            if val.endswith("rem"):
                return float(val[:-3]) * 16
            if val.endswith("px"):
                return float(val[:-2])
            if val.endswith("em"):
                return float(val[:-2]) * 100
            if val.endswith("ms"):
                return float(val[:-2])
            if val == "0":
                return 0.0
            if val.startswith("calc(infinity"):
                return 9999.0                 # radius/full is 9999 in Figma
            if val.startswith("max(") and val.endswith(")"):
                parts = [to_px(x, ctx, depth + 1) for x in val[4:-1].split(",")]
                return None if None in parts else max(parts)
            try:
                return float(val)
            except ValueError:
                return None

        def to_rgba(val, ctx, depth=0):
            if val is None or depth > 12:
                return None
            val = val.strip()
            m = VAR.match(val)
            if m:
                return to_rgba(cascade(m.group(1), ctx), ctx, depth + 1)
            if val == "transparent":
                return 0, 0, 0, 0.0
            m = re.match(r"^#([0-9a-f]{6})$", val)
            if m:
                h = m.group(1)
                return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0
            m = re.match(r"^color-mix\(in (?:oklab|srgb), (var\(--[a-z0-9-]+\)|#[0-9a-f]{6}) ([\d.]+)%, transparent\)$",
                         val)
            if m:
                base = to_rgba(m.group(1), ctx, depth + 1)
                return None if base is None else (base[0], base[1], base[2], base[3] * float(m.group(2)) / 100)
            return None

        def resolve_str(val, ctx, depth=0):
            if val is None or depth > 12:
                return None
            m = VAR.match(val.strip())
            if m:
                return resolve_str(cascade(m.group(1), ctx), ctx, depth + 1)
            return val.strip()

        checked = mism = 0
        kinds = {"FLOAT": 0, "COLOR": 0, "STRING": 0}
        mismatches = []
        for c in self.colls:
            for v in c["variables"]:
                nm = self.css_name(v)
                if not nm or v["type"] not in kinds:
                    continue
                tmodes = self.theme_modes if self.depends_on_theme(c, v) else self.theme_modes[:1]
                for band, tmode in itertools.product(self.bands, tmodes):
                    ctx = (band, tmode)
                    css_v = cascade(nm, ctx)
                    tc, tv = self.terminal(c, v, ctx)
                    want_raw = self.val_for(tc, tv, ctx)
                    checked += 1
                    kinds[v["type"]] += 1
                    if v["type"] == "FLOAT":
                        want = float(want_raw)
                        got = to_px(css_v, ctx)
                        ok = got is not None and abs(got - want) <= 0.01
                    elif v["type"] == "COLOR":
                        want = (round(want_raw["r"] * 255), round(want_raw["g"] * 255), round(want_raw["b"] * 255),
                                want_raw["a"])
                        got = to_rgba(css_v, ctx)
                        ok = got is not None and ((want[3] == 0 and got[3] == 0) or
                                                  (got[:3] == want[:3] and abs(got[3] - want[3]) < 0.001))
                    else:
                        s = resolve_str(css_v, ctx)
                        if tv["name"].startswith("font-family/"):
                            want = (tv.get("css") or {}).get("family") or want_raw
                            got = None if s is None else s.split(",")[0].strip().strip("\"'")
                        else:
                            want, got = want_raw, s
                        ok = got == want
                    if not ok:
                        mism += 1
                        mismatches.append("VALUE MISMATCH %s:%s %s/%s: css %s, figma %s"
                                          % (c["name"], v["name"], band, tmode, css_v, want))
        self.issues += mismatches
        return {"checks": checked, "checksByType": kinds, "mismatches": mism, "theme": len(th), "root": len(rt)}

    # -- descriptions that the CSS repeats (14.2 #7) ----------------------------------------------------------
    def check_font_descriptions(self):
        prim = self.by_role.get("primitives")
        for v in (prim["variables"] if prim else []):
            if not (v["name"].startswith("font-family/") and v["type"] == "STRING" and v.get("description")):
                continue
            x = self.val_for(prim, v, (prim["modes"][0],))
            if C.is_alias(x):
                continue
            want = font_stack_plain(x, self.fallback_for(v, x), (v.get("css") or {}).get("family"))
            m = re.search(r"CSS: (.+?)\.(?:\s|$)", v["description"])
            if not m:
                self.issues.append("%s: the description has no CSS: line (14.2 #7)" % v["name"])
            elif m.group(1) != want:
                self.issues.append("%s: the description says CSS: %s, the stack is %s" % (v["name"], m.group(1), want))

    def meta(self):
        bands = []
        rs = self.cg["base"]["rootScaling"]
        for i, bd in enumerate(self.cg["bands"]):
            row = {"mode": bd["mode"], "breakpointPx": self.bp_px[i], "heightGuard": bool(bd.get("heightGuard"))}
            for k in ("unit", "referenceWidth", "minWidth", "maxWidth", "safeHeight"):
                try:
                    row[k] = self.band_number(rs[k], bd["mode"])
                except (C.CwError, TypeError, ValueError):
                    row[k] = None
            bands.append(row)
        unit_kind = {}
        for nm, owner in self.declared.items():
            c, v = self.find(owner)
            ctx = (self.bands[0], self.theme_modes[0])
            try:
                unit_kind[nm] = self.kind_of(c, v, ctx)
            except C.CwError:
                unit_kind[nm] = None
        return {"typeRows": self.type_rows, "declared": self.declared, "bands": bands, "placement": self.placement,
                "unitKind": unit_kind, "darkOverrides": self.dark_overrides if self.dark_mode_name else None,
                "generator": C.GENERATOR}


def _parse(block):
    return dict(re.findall(r"(--[a-z0-9-]+): ([^;]+);", block))


def _block(pattern, text):
    m = re.search(pattern, text, re.S)
    return _parse(m.group(1)) if m else {}


# ---------------------------------------------------------------------------------------------------------------
# Validation before generation (tailwind.md 14.4 step 1)
# ---------------------------------------------------------------------------------------------------------------

def check_inputs(model, codegen):
    """Raise CwError when the model and codegen cannot be generated; returns nothing."""
    errs = C.validate_model(model, strict=False)
    if codegen is not model["codegen"]:
        schema = C.load_schema("model")
        errs += C.schema_errors(codegen, {"$ref": "#/$defs/codegen", "$defs": schema["$defs"]})
    if errs:
        raise C.CwError("the model is not valid:\n  " + "\n  ".join(errs[:20]))
    roles = {c["role"]: c for c in model["collections"]}
    resp = roles.get("responsive")
    if not resp:
        raise C.CwError("the model has no Responsive collection: the bands need its modes")
    bands = codegen["bands"]
    if sorted(b["mode"] for b in bands) != sorted(resp["modes"]):
        raise C.CwError("codegen bands %s must equal the Responsive modes %s" % ([b["mode"] for b in bands],
                                                                                  resp["modes"]))
    theme = roles.get("theme")
    tmodes = theme["modes"] if theme else ["Light"]
    if set(tmodes) & set(resp["modes"]):
        raise C.CwError("Theme and Responsive mode names overlap: %s" % sorted(set(tmodes) & set(resp["modes"])))
    if len(tmodes) > 2:
        raise C.CwError("Theme has %d modes: only Light, or Light and Dark, are specified" % len(tmodes))
    if len(tmodes) == 2 and not codegen.get("darkMode"):
        raise C.CwError("Theme has 2 modes but codegen.darkMode is not set (D15)")
    if len(tmodes) == 1 and codegen.get("darkMode"):
        raise C.CwError("codegen.darkMode is set but Theme has no Dark mode (D15)")
    if codegen.get("darkMode") and codegen["darkMode"].get("strategy") != "class":
        raise C.CwError("dark mode strategy %r is not supported; use class" % codegen["darkMode"].get("strategy"))
    guards = [i for i, b in enumerate(bands) if b.get("heightGuard")]
    if len(guards) > 1:
        raise C.CwError("only one band may carry the height guard")
    if guards and guards[0] == 0:
        raise C.CwError("the height guard needs a band with a breakpoint (not the base band)")
    for ns in CLEARS:
        for d in codegen.get("deferred", []):
            if ns in DEFERRED_NS.get(d, ()):
                raise C.CwError("%s is deferred and must keep the Tailwind defaults: do not clear %s" % (d, ns))
    g = _Gen(model, codegen)
    rs = codegen["base"]["rootScaling"]
    prev_bp, rows = None, []
    for i, b in enumerate(bands):
        mode = b["mode"]
        try:
            bp = g.band_number(b["breakpoint"], mode) if b["breakpoint"] else None
            lo, hi = g.band_number(rs["minWidth"], mode), g.band_number(rs["maxWidth"], mode)
            ref = g.band_number(rs["referenceWidth"], mode)
        except (C.CwError, TypeError, ValueError) as e:
            raise C.CwError("band %s: cannot resolve its widths: %s" % (mode, e))
        if bp is not None and prev_bp is not None and bp <= prev_bp:
            raise C.CwError("band breakpoints must increase strictly (%s at %spx)" % (mode, fmt(bp)))
        if not lo <= ref <= hi:
            raise C.CwError("band %s: reference width %s is outside its range %s to %s" % (mode, fmt(ref), fmt(lo),
                                                                                             fmt(hi)))
        rows.append((mode, bp, hi))
        prev_bp = bp if bp is not None else prev_bp
    for (m1, _, hi), (m2, bp, _) in zip(rows, rows[1:]):
        if bp is not None and not hi < bp:
            raise C.CwError("band %s max width %s must be below the %s breakpoint %s" % (m1, fmt(hi), m2, fmt(bp)))


# ---------------------------------------------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------------------------------------------

VERIFIED_SOURCES = ("figma", "figma-verified")


def generate(model, codegen=None, allow_unverified=False):
    """Generate the theme CSS. Returns {"css": str, "meta": dict, "report": dict}; report["clean"] is True when
    there are no issues and no self-check mismatches. Raises CwError on invalid input or on a model whose source is
    not figma or figma-verified (D18), unless allow_unverified=True (checks only: never write that CSS)."""
    if not isinstance(model, dict) or model.get("format") != C.MODEL_FORMAT:
        raise C.CwError("not a %s model" % C.MODEL_FORMAT)
    if model.get("source") not in VERIFIED_SOURCES and not allow_unverified:
        raise C.CwError("refusing to generate CSS from a model with source %r: the CSS comes only from a model Figma "
                        "has confirmed, figma or figma-verified (D18). Build in Figma, run cw_figma.py verify and "
                        "compare, then run this on figma-model.json." % model.get("source"))
    codegen = codegen or model["codegen"]
    check_inputs(model, codegen)
    g = _Gen(model, codegen)
    text = g.assemble()
    sc = g.self_check(text)
    g.check_font_descriptions()
    report = {"chars": len(text), "lines": text.count("\n") + 1, "declared": len(g.declared),
              "theme": sc["theme"], "root": sc["root"], "bands": g.counts["bands"],
              "dark": g.counts["dark"], "checks": sc["checks"], "checksByType": sc["checksByType"],
              "mismatches": sc["mismatches"], "issues": g.issues[:25], "issueCount": len(g.issues)}
    report["clean"] = not g.issues
    return {"css": text, "meta": g.meta(), "report": report, "issues": list(g.issues)}


def model_from_v4_tsv(text, name, slug, codegen):
    """The V4 TSV adapter (tailwind.md 14.1): a #DUMP-V4 dump -> msay-tokens/1 model (source figma).
    The TSV carries no descriptions, ids or grid bindings; font-family primitives get the house fallbacks by their
    name (sans, serif, mono)."""
    if not text.startswith("#DUMP-V4"):
        raise C.CwError("not a V4 dump (it must start with #DUMP-V4)")
    typ = {"C": "COLOR", "F": "FLOAT", "S": "STRING", "B": "BOOLEAN"}
    colls, cur = [], None

    def val(raw, t):
        if raw.startswith("@"):
            C.parse_ref(raw[1:])
            return {"alias": raw[1:]}
        if t == "COLOR":
            r, g, b, a = [round(float(x), 4) for x in raw.split(",")]
            return {"r": r, "g": g, "b": b, "a": a}
        if t == "FLOAT":
            f = float(raw)
            return int(f) if f == int(f) else f
        if t == "BOOLEAN":
            return raw.lower() == "true"
        return raw

    styles, effects, grids = [], [], []
    for line in text.split("\n"):
        if not line or line.startswith("#DUMP") or line.startswith("#END"):
            continue
        f = line.split("\t")
        if f[0] == "#C":
            if f[1] not in C.ROLE_OF:
                raise C.CwError("unknown collection %s in the dump" % f[1])
            cur = {"name": f[1], "role": C.ROLE_OF[f[1]], "modes": f[2].split(","), "variables": []}
            colls.append(cur)
        elif f[0] == "V":
            t = typ[f[2]]
            raws = f[4].split("|")
            if len(raws) != len(cur["modes"]):
                raise C.CwError("%s: %d values for %d modes" % (f[1], len(raws), len(cur["modes"])))
            v = {"name": f[1], "type": t, "web": f[3], "scopes": [s for s in (f[5] if len(f) > 5 else "").split(",")
                                                                    if s],
                 "description": "", "values": {m: val(x, t) for m, x in zip(cur["modes"], raws)}}
            if cur["role"] == "primitives" and f[1].startswith("font-family/") and f[1].split("/")[1] in C.FONT_FALLBACKS:
                v["css"] = {"fallback": list(C.FONT_FALLBACKS[f[1].split("/")[1]])}
            cur["variables"].append(v)
        elif f[0] == "S":
            lu, _, lv = f[5].partition(":")
            su, _, sv = f[6].partition(":")
            lh = {"unit": lu}
            if lv:
                lh["value"] = float(lv) if "." in lv else int(lv)
            styles.append({"name": f[1], "fontFamily": f[2], "fontStyle": f[3], "fontSize": val(f[4], "FLOAT"),
                           "lineHeight": lh, "letterSpacing": {"unit": su, "value": val(sv, "FLOAT")},
                           "textCase": f[7], "textDecoration": f[8],
                           "bound": dict(y.split("=", 1) for y in f[9].split(";") if y), "description": ""})
        elif f[0] == "E":
            layers = []
            for x in f[2].split(";"):
                t, vis, lx, ly, blur, spread, col, bound = x.split(",")
                r, g, b, a = [round(float(n), 4) for n in col.split("/")]
                layer = {"type": t, "visible": vis == "true", "x": val(lx, "FLOAT"), "y": val(ly, "FLOAT"),
                         "blur": val(blur, "FLOAT"), "spread": val(spread, "FLOAT"),
                         "color": {"r": r, "g": g, "b": b, "a": a}}
                if bound:
                    layer["boundColor"] = bound
                layers.append(layer)
            effects.append({"name": f[1], "layers": layers, "description": ""})
        elif f[0] == "G":
            lgs = []
            for lg in json.loads(f[2]):
                lg = {k: lg[k] for k in ("pattern", "visible", "alignment", "gutterSize", "count", "offset",
                                         "sectionSize") if k in lg} | {"color": {k: round(lg["color"][k], 4)
                                                                                 for k in "rgba"}}
                lgs.append(lg)
            grids.append({"name": f[1], "layoutGrids": lgs, "description": ""})
    return {"format": C.MODEL_FORMAT, "source": "figma", "project": {"name": name, "slug": slug,
                                                                     "generator": C.GENERATOR},
            "collections": colls, "textStyles": styles, "effectStyles": effects, "gridStyles": grids,
            "codegen": codegen}


def write_outputs(result, out_path):
    """Write the CSS and <css>.meta.json; returns (css path, meta path)."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(result["css"])
    meta = Path(str(out) + ".meta.json")
    with meta.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(C.normalise_numbers(result["meta"]), fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    return out, meta


# ---------------------------------------------------------------------------------------------------------------
# A small complete model, used by the selftest and the tests (light, or light and dark)
# ---------------------------------------------------------------------------------------------------------------

def example_model(dark=False):
    """A minimal valid house model (source figma) that exercises every emission path: @theme and :root placement,
    band overrides, the small-text floor, a pill radius, text companions, a shadow, the base layer and, with
    dark=True, a Theme Dark mode in which two of five colours differ."""
    P, R = "Primitives", "Responsive"
    m = C.empty_model("Example", "example", dark=dark, source="figma")
    prim, theme, resp, comp = m["collections"]

    def add(coll, role, name, typ, values, scopes, desc, **extra):
        v = {"name": name, "type": typ, "web": C.web_syntax(role, name), "scopes": scopes, "description": desc,
             "values": values}
        v.update(extra)
        coll["variables"].append(v)

    for name, hexv in [("white", "#FFFFFF"), ("black", "#000000"), ("neutral/100", "#F5F5F5"),
                       ("neutral/500", "#737373"), ("neutral/900", "#171717"), ("orange/500", "#FF6900")]:
        add(prim, "primitives", "color/" + name, "COLOR", {"Value": C.hex_to_rgba(hexv)}, [], hexv + ".")
    add(prim, "primitives", "color/black-alpha/10", "COLOR", {"Value": C.hex_to_rgba("#000000", 0.1)},
        ["EFFECT_COLOR"], "Black at 10%.")
    for n in (0, 16, 24):
        add(prim, "primitives", "spacing/%d" % n, "FLOAT", {"Value": n}, [], C.px_dot_rem(n) + ".")
    add(prim, "primitives", "radius/full", "FLOAT", {"Value": 9999}, [], C.fragment("pill_primitive"))
    add(prim, "primitives", "border-width/2", "FLOAT", {"Value": 2}, [], "2px.")
    add(prim, "primitives", "font-family/sans", "STRING", {"Value": "Inter"}, [],
        "Primary typeface. CSS: %s." % font_stack_plain("Inter", C.FONT_FALLBACKS["sans"]),
        css={"fallback": list(C.FONT_FALLBACKS["sans"])})
    add(prim, "primitives", "font-weight/regular", "FLOAT", {"Value": 400}, [], "400.")
    for n in (12, 16):
        add(prim, "primitives", "font-size/%d" % n, "FLOAT", {"Value": n}, [], C.px_dot_rem(n) + ".")
    for n in (16, 24):
        add(prim, "primitives", "line-height/%d" % n, "FLOAT", {"Value": n}, [], C.px_dot_rem(n) + ".")
    add(prim, "primitives", "letter-spacing/normal", "FLOAT", {"Value": 0}, [], "0% of the font size = 0em.")
    add(prim, "primitives", "breakpoint/tablet", "FLOAT", {"Value": 768}, [], "768px.")
    add(prim, "primitives", "breakpoint/desktop", "FLOAT", {"Value": 1200}, [], "1200px.")

    def th(light, dk):
        out = {"Light": C.alias(P, "color/" + light)}
        if dark:
            out["Dark"] = C.alias(P, "color/" + dk)
        return out

    add(theme, "theme", "surface/page", "COLOR", th("white", "neutral/900"), ["FRAME_FILL", "SHAPE_FILL"],
        "Page background. Tailwind: bg-page")
    add(theme, "theme", "text/primary", "COLOR", th("neutral/900", "white"), ["TEXT_FILL"],
        "Body text. Tailwind: text-primary")
    add(theme, "theme", "text/secondary", "COLOR", th("neutral/500", "neutral/500"), ["TEXT_FILL"],
        "Secondary text. Tailwind: text-secondary")
    add(theme, "theme", "focus/ring", "COLOR", th("orange/500", "orange/500"), ["STROKE_COLOR"],
        "Focus ring. Tailwind: outline-focus-ring")
    add(theme, "theme", "selection/bg", "COLOR", th("orange/500", "orange/500"), ["FRAME_FILL", "SHAPE_FILL"],
        "Selection background. Tailwind: selection:bg-selection")
    add(theme, "theme", "selection/fg", "COLOR", th("black", "black"), ["TEXT_FILL"],
        "Selection text. Tailwind: selection:text-selection-fg")

    def bands(d, t, mo):
        return {"Desktop": d, "Tablet": t, "Mobile": mo}

    add(resp, "responsive", "scale/unit", "FLOAT", bands(16, 16, 16), [], "Design unit.")
    add(resp, "responsive", "scale/reference-width", "FLOAT", bands(1440, 768, 390), ["WIDTH_HEIGHT"], "Widths.")
    add(resp, "responsive", "scale/min-width", "FLOAT",
        bands(C.alias(P, "breakpoint/desktop"), C.alias(P, "breakpoint/tablet"), 320), [], "Minimum widths.")
    add(resp, "responsive", "scale/max-width", "FLOAT", bands(5120, 960, 480), [], "Maximum widths.")
    add(resp, "responsive", "scale/safe-height", "FLOAT", bands(640, 544, 560), [], "Safe heights.")
    add(resp, "responsive", "padding/24", "FLOAT",
        bands(C.alias(P, "spacing/24"), C.alias(P, "spacing/24"), C.alias(P, "spacing/16")), ["GAP"],
        "Padding. Tailwind: p-(--padding-24)")
    add(resp, "responsive", "font-family/body", "STRING", bands(*[C.alias(P, "font-family/sans")] * 3),
        ["FONT_FAMILY"], "Body family. Tailwind: font-body")
    add(resp, "responsive", "font-weight/body", "FLOAT", bands(*[C.alias(P, "font-weight/regular")] * 3),
        ["FONT_WEIGHT"], "Body weight.")
    for size, fs, lh in (("md", 16, 24), ("xs", 12, 16)):
        add(resp, "responsive", "font-size/body/" + size, "FLOAT", bands(*[C.alias(P, "font-size/%d" % fs)] * 3),
            ["FONT_SIZE"], "Body size. Tailwind: text-body-" + size)
        add(resp, "responsive", "line-height/body/" + size, "FLOAT",
            bands(*[C.alias(P, "line-height/%d" % lh)] * 3), ["LINE_HEIGHT"], "Body line height.")
    add(comp, "component", "control/radius", "FLOAT", {"Value": C.alias(P, "radius/full")}, ["CORNER_RADIUS"],
        "Pill controls. Tailwind: rounded-(--control-radius)")
    add(comp, "component", "focus-ring/width", "FLOAT", {"Value": C.alias(P, "border-width/2")}, ["STROKE_FLOAT"],
        "Ring width.")
    add(comp, "component", "focus-ring/offset", "FLOAT", {"Value": C.alias(P, "border-width/2")}, ["GAP"],
        "Ring offset.")
    for size, fs, lh in (("MD", 16, 24), ("XS", 12, 16)):
        k = size.lower()
        m["textStyles"].append({
            "name": "Body/" + size, "fontFamily": "Inter", "fontStyle": "Regular", "fontSize": fs,
            "lineHeight": {"unit": "PIXELS", "value": lh}, "letterSpacing": {"unit": "PERCENT", "value": 0},
            "textCase": "ORIGINAL", "textDecoration": "NONE",
            "bound": {"fontSize": C.ref(R, "font-size/body/" + k), "fontFamily": C.ref(R, "font-family/body"),
                      "lineHeight": C.ref(R, "line-height/body/" + k), "fontWeight": C.ref(R, "font-weight/body")},
            "description": "Body text. Tailwind: font-body text-body-%s" % k})
    m["effectStyles"].append({"name": "Shadow/SM", "description": "Resting elevation. Tailwind: shadow-sm", "layers": [
        {"type": "DROP_SHADOW", "visible": True, "x": 0, "y": 1, "blur": 3, "spread": 0,
         "color": C.hex_to_rgba("#000000", 0.1), "boundColor": C.ref(P, "color/black-alpha/10")}]})
    return m


# ---------------------------------------------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------------------------------------------

def selftest():
    """Returns (ok, detail): the example model generates cleanly in light and dark mode, with the expected lines."""
    fails = []
    light = generate(example_model(False))
    dark = generate(example_model(True))
    for name, res in (("light", light), ("dark", dark)):
        r = res["report"]
        if not r["clean"] or r["mismatches"]:
            fails.append("%s: %d issues, %d mismatches: %s" % (name, r["issueCount"], r["mismatches"], r["issues"][:3]))
    want_lines = [
        "  --font-sans: Inter, ui-sans-serif, system-ui, sans-serif;",
        "  --text-body-xs: max(0.75rem, 11px); /* 12px, never below 11px */",
        "  --padding-24: 1rem; /* 16px */",
        "    --padding-24: 1.5rem; /* 24px */",
        "  --control-radius: calc(infinity * 1px); /* pill */",
        "  --shadow-sm: 0 1px 3px 0 rgb(0 0 0 / 0.1);",
        "   Borders, hairlines, the focus ring and shadows stay px. Text below 16px never renders below 11px.",
        "  /* Root scaling: 1rem = 16px at the reference width of each band, then follows the viewport. */",
    ]
    for ln in want_lines:
        if ln not in light["css"].split("\n"):
            fails.append("light CSS lacks: " + ln.strip())
    if "@custom-variant" in light["css"] or ".dark {" in light["css"]:
        fails.append("light CSS has dark-mode rules")
    dcss = dark["css"]
    if CUSTOM_VARIANT % (".dark", ".dark") not in dcss:
        fails.append("dark CSS lacks the custom variant")
    if dark["meta"]["darkOverrides"] != ["--background-color-page", "--text-color-primary"]:
        fails.append("dark overrides: %s" % dark["meta"]["darkOverrides"])
    if dark["report"]["checks"] != light["report"]["checks"] + 6 * 3:
        fails.append("dark checks %d, light %d" % (dark["report"]["checks"], light["report"]["checks"]))
    if font_stack("Google Sans Flex", C.FONT_FALLBACKS["sans"]) != \
            '"Google Sans Flex", ui-sans-serif, system-ui, sans-serif':
        fails.append("Client-01 sans stack")
    if font_stack("Kavruk Sans", C.FONT_FALLBACKS["serif"], None) != \
            '"Kavruk Sans", ui-serif, Georgia, Cambria, "Times New Roman", Times, serif':
        fails.append("serif stack")
    if font_stack_plain("Inter", ["sans-serif"], "Kavruk Sans") != "Kavruk Sans, Inter, sans-serif":
        fails.append("stand-in stack")
    try:
        generate(dict(example_model(False), source="spec"))
        fails.append("a spec model was not refused (D18)")
    except C.CwError:
        pass
    # the header's note on Turkish uppercase: only with the codegen flag and an uppercase text style
    upper = example_model(False)
    upper["textStyles"][0]["textCase"] = "UPPER"
    plain = dict(upper, codegen={k: v for k, v in upper["codegen"].items() if k != "uppercaseLangNote"})
    heads = [generate(m)["css"].split("*/", 1)[0] for m in (upper, plain, example_model(False))]
    if [C.UPPERCASE_NOTE_CSS in h for h in heads] != [True, False, False]:
        fails.append("the lang=tr note in the header")
    return (not fails, "light %d checks, dark %d checks, %d failed%s" % (
        light["report"]["checks"], dark["report"]["checks"], len(fails), (": " + "; ".join(fails[:4])) if fails else ""))


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(prog="cw_tailwind.py", description="Generate the Tailwind CSS v4 theme from a token "
                                 "model confirmed by Figma (source figma or figma-verified, D18), with a self-check.")
    ap.add_argument("model", nargs="?", help="model JSON (msay-tokens/1), or a V4 TSV with --from-v4-tsv")
    ap.add_argument("--codegen", help="codegen JSON to use instead of the model's own block")
    ap.add_argument("--root", help="folder the codegen outFile is relative to (default: the model's folder)")
    ap.add_argument("--out", help="exact CSS path (overrides --root and outFile)")
    ap.add_argument("--dry-run", action="store_true", help="check and report; write nothing")
    ap.add_argument("--force", action="store_true", help="write even when there are issues (the exit code stays 1)")
    ap.add_argument("--verbose", action="store_true", help="print every issue, not just the first 25")
    ap.add_argument("--from-v4-tsv", action="store_true", help="read a #DUMP-V4 TSV (Client-01 adapter)")
    ap.add_argument("--name", help="project name for --from-v4-tsv")
    ap.add_argument("--slug", help="project slug for --from-v4-tsv (default: from the codegen outFile)")
    ap.add_argument("--selftest", action="store_true", help="run the module selftest")
    a = ap.parse_args(argv)
    if a.selftest:
        ok, detail = selftest()
        print(("PASS " if ok else "FAIL ") + detail)
        return 0 if ok else 1
    if not a.model:
        ap.print_usage(sys.stderr)
        print("error: give a model file (or --selftest)", file=sys.stderr)
        return 2
    try:
        codegen = C.load_json(a.codegen) if a.codegen else None
        if a.from_v4_tsv:
            if not codegen or not a.name:
                raise C.CwError("--from-v4-tsv needs --codegen and --name")
            m = re.match(r"^tokens/([a-z0-9]+)-theme\.css$", codegen.get("outFile", ""))
            slug = a.slug or (m.group(1) if m else C.slugify(a.name))
            model = model_from_v4_tsv(Path(a.model).read_text(encoding="utf-8"), a.name, slug, codegen)
        else:
            model = C.load_model(a.model, validate=False)
        result = generate(model, codegen)
    except C.CwError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    report = result["report"]
    if a.verbose:
        report = dict(report, issues=result["issues"])
    cg = codegen or model["codegen"]
    out = Path(a.out) if a.out else Path(a.root or Path(a.model).resolve().parent) / cg["outFile"]
    written = None
    if not a.dry_run and (report["clean"] or a.force):
        css_path, meta_path = write_outputs(result, out)
        written = [str(css_path), str(meta_path)]
    report = dict(report, written=written)
    text = json.dumps(report, ensure_ascii=False)
    print(text if a.verbose or len(text) < 3800 else json.dumps(dict(report, issues=report["issues"][:5])))
    return 0 if report["clean"] else 1


if __name__ == "__main__":
    sys.exit(main())
