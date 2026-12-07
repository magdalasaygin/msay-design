#!/usr/bin/env python3
"""msay-design layout module: rem scaling, spacing, grid, radius, border widths, the Component core, the effect
styles and the grid style (BLUEPRINT 3.3, D4-D6, D10, D13, D14, D16, D27).

derive(answers, context=None) -> Part
  answers  msay-answers/1, raw or completed. apply_defaults() runs here. Pass the raw answers (or
           context["defaultsUsed"]) so that direction.tone can fill an unanswered corner, control or density.
  context  optional dict:
    "color"         grid tint source (D27): the colour Part of cw_color.derive() (or a model), a dict
                    {"hex", "primitive"}, or "#RRGGBB". Without it the module runs cw_color.derive(answers) and
                    cw_color.grid_tint(part); without a working colour module it takes the brand colour of the
                    answers (grid_tint() below; references/layout.md 7.2).
    "defaultsUsed"  dotted answer paths that took a default (cw_common.apply_defaults on the raw answers).
    "typeSizes"     the project's type sizes in design px; sharpens the large-text and small-text numbers.
  Part = {"variables": {"primitives", "theme": [], "responsive", "component"}, "textStyles": [],
          "effectStyles", "gridStyles", "report"}

What it builds:
  Primitives  spacing/* (the 15 values), radius/* (only the steps a Component token uses), border-width/* (1, 2 and
              the icon stroke when it is neither), breakpoint/tablet and breakpoint/desktop.
  Responsive  scale/*, grid/*, col-span/*, max-width/*, padding/*, gap/* (Desktop, Tablet, Mobile).
              Not layout/header-height: a header is the designer's decision (D13).
  Component   the generic core of D13; every size aliases one of the 15 spacing values.
  Styles      Shadow/SM and Shadow/LG (colour bound to color/black-alpha/10, D27) and Grid/Responsive (D6).
  Report      option sources, rem tables, bands and the root table, and the accessibility consequences of root
              scaling with numbers (layout.md 2.19).

Citations: L2.x = extraction spec layout.md section 2.x; F1.x = figma.md section 1.x; Dn = BLUEPRINT agency default.
Python 3 standard library only.

CLI:
  cw_layout.py derive ANSWERS [--color PART_OR_HEX] [--out PART.json] [--verbose]
  cw_layout.py options            print the option tables (corner, control, density, icon libraries, tone defaults)
  cw_layout.py selftest
"""
import argparse
import copy
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_common as C  # noqa: E402

P, RESP, COMP = "Primitives", "Responsive", "Component"
MODES = C.BAND_MODES                    # Desktop, Tablet, Mobile: Figma mode order, largest first (L2.4)
SCALE = C.SPACING_SCALE                 # D5: the 15 values, never 2 or 6
FULL = "full"                           # radius/full: 9999 in Figma, calc(infinity * 1px) in code (L2.10)
PILL_PX = 9999
DESIGN_UNIT = C.DESIGN_UNIT_PX          # 1rem = 16 design px at each reference width (L2.1)
EPS = 1e-6


def _m(desktop, tablet, mobile):
    return {"Desktop": desktop, "Tablet": tablet, "Mobile": mobile}


# ---------------------------------------------------------------------------------------------------------------
# Option tables. Anchor rule (BLUEPRINT 3.1): Client-01's answers (round, pill, balanced) reproduce its values exactly;
# every other option is whole steps away on the same scales (the 15 spacing values, the radius steps).
# ---------------------------------------------------------------------------------------------------------------

# direction.tone fills corner, control and density only when the answers leave them out (BLUEPRINT 3.1 map). The
# values are those of references/interview.md 5.4, so the interview and this module recommend the same thing.
TONE_DEFAULTS = {
    "minimal": {"corner": "round", "control": "pill", "density": "balanced"},      # Client-01
    "editorial": {"corner": "sharp", "control": "square", "density": "airy"},
    "technical": {"corner": "soft", "control": "rounded", "density": "compact"},
    "warm": {"corner": "soft", "control": "rounded", "density": "balanced"},
    "playful": {"corner": "round", "control": "pill", "density": "balanced"},
}

# shape.corner: cards, panels and media (L2.10). round = Client-01; soft = half of round; sharp = square.
# focus-ring/radius is the ring on text links; it follows the corner family (square only when everything is square).
CORNERS = {
    "sharp": {"card/radius": 0, "card/radius-sm": 0, "media/radius": 0, "focus-ring/radius": 0},
    "soft": {"card/radius": 12, "card/radius-sm": 8, "media/radius": 16, "focus-ring/radius": 4},
    "round": {"card/radius": 24, "card/radius-sm": 16, "media/radius": 32, "focus-ring/radius": 4},
}

# shape.control: buttons, inputs, tags and icon buttons. pill = Client-01 (UM #215 "buttons are black pills").
# rounded = 8px: at most a third of the smallest control height (24px when compact), so it never reads as a pill.
CONTROLS = {"square": 0, "rounded": 8, "pill": FULL}

# Grid gutters are house constants (D6: "gutters and margins as in Client-01"); density moves only the page margins.
GRID_GUTTERS = _m(24, 24, 16)

# density: page margins, section padding, control sizes and gaps move by whole steps of the 15-value scale (D5, D6).
#   compact  one step down. The Mobile margin keeps 16 and link/gap keeps 4 (floors: touch edges, an icon gap).
#   airy     one step up, section padding capped at 160.
#   Desktop margin: with the fixed 24px gutter, a 12-column grid on the 1440 artboard has rem-exact column widths
#   (multiples of 0.5px, L2.1 rule 5) only for margins of 24, 48 or 120 (2 x margin must be a multiple of 6), so
#   compact takes 24 and airy 120 (a 1200px content width), not the next step.
DENSITIES = {
    "compact": {
        "grid/margin": _m(24, 24, 16),
        "padding/section-y": _m(120, 80, 64), "padding/section-y-sm": _m(64, 56, 40),
        "control/height/sm": 24, "control/height/md": 32, "control/height/lg": 40,
        "control/padding-x/sm": 8, "control/padding-x/md": 12, "control/padding-x/lg": 20,
        "control/gap": 4, "field/gap": 4, "link/gap": 4,
    },
    "balanced": {   # Client-01 (L1, L2.8, L2.12)
        "grid/margin": _m(48, 32, 16),
        "padding/section-y": _m(160, 120, 80), "padding/section-y-sm": _m(80, 64, 48),
        "control/height/sm": 32, "control/height/md": 40, "control/height/lg": 48,
        "control/padding-x/sm": 12, "control/padding-x/md": 16, "control/padding-x/lg": 24,
        "control/gap": 8, "field/gap": 8, "link/gap": 4,
    },
    "airy": {
        "grid/margin": _m(120, 40, 20),
        "padding/section-y": _m(160, 160, 120), "padding/section-y-sm": _m(120, 80, 56),
        "control/height/sm": 40, "control/height/md": 48, "control/height/lg": 56,
        "control/padding-x/sm": 16, "control/padding-x/md": 20, "control/padding-x/lg": 32,
        "control/gap": 12, "field/gap": 12, "link/gap": 8,
    },
}

# House constants of the Component core (L2.11, L2.12): stroke widths stay px; the underline offset is typographic.
FIXED_SPACING = {"link/underline-offset": 4}
FIXED_WIDTHS = {"control/border-width": 1, "focus-ring/width": 2, "focus-ring/offset": 2,
                "link/underline-width": 1, "divider/width": 1}

# Icon libraries (D14). stroke = line weight at 24px per style (None = filled glyphs, no stroke token).
# adjustable: the library sets its stroke from code (prop or CSS), so an answered strokeWidth wins.
# cssStroke: CSS stroke-width reaches the drawn lines in code (stroke-based SVG).
ICON_LIBRARIES = {
    "lucide": {"name": "Lucide", "packages": ["lucide-react", "lucide"], "licence": "ISC licence",
               "url": "lucide.dev", "grid": "24px grid, stroke-based", "sizes": (16, 20, 24),
               "styles": {"outline": 2}, "defaultStyle": "outline", "adjustable": True, "cssStroke": True,
               "font": False},
    "tabler": {"name": "Tabler Icons", "packages": ["@tabler/icons-react", "@tabler/icons"], "licence": "MIT licence",
               "url": "tabler.io/icons", "grid": "24px grid, stroke-based", "sizes": (16, 20, 24),
               "styles": {"outline": 2, "filled": None}, "defaultStyle": "outline", "adjustable": True,
               "cssStroke": True, "font": False},
    "heroicons": {"name": "Heroicons", "packages": ["@heroicons/react", "heroicons"], "licence": "MIT licence",
                  "url": "heroicons.com", "grid": "24px outline and solid, 20px mini and 16px micro solid",
                  "sizes": (16, 20, 24), "styles": {"outline": 1.5, "solid": None}, "defaultStyle": "outline",
                  "adjustable": False, "cssStroke": True, "font": False},
    "phosphor": {"name": "Phosphor", "packages": ["@phosphor-icons/react", "@phosphor-icons/web"],
                 "licence": "MIT licence", "url": "phosphoricons.com", "grid": "256-unit grid, six weights",
                 "sizes": (16, 20, 24),
                 # weight strokes on the 256 grid are 8, 12, 16 and 24 units: x 24/256 at 24px
                 "styles": {"thin": 0.75, "light": 1.125, "regular": 1.5, "bold": 2.25, "fill": None,
                            "duotone": 1.5},
                 "defaultStyle": "regular", "adjustable": False, "cssStroke": False, "font": False},
    "material-symbols": {"name": "Material Symbols", "packages": ["material-symbols"],
                         "licence": "Apache-2.0 licence", "url": "fonts.google.com/icons",
                         "grid": "variable icon font: FILL, wght, GRAD and opsz 20 to 48", "sizes": (20, 24, 32),
                         "styles": {"outlined": None, "rounded": None, "sharp": None}, "defaultStyle": "outlined",
                         "adjustable": False, "cssStroke": False, "font": True},
    "remix": {"name": "Remix Icon", "packages": ["@remixicon/react", "remixicon"],
              "licence": "Remix Icon License", "url": "remixicon.com",
              "grid": "24px grid, filled outlines", "sizes": (16, 20, 24), "styles": {"line": None, "fill": None},
              "defaultStyle": "line", "adjustable": False, "cssStroke": False, "font": False,
              "note": "Remix Icon left Apache-2.0 for its own Remix Icon License; check its terms for the project"},
    "custom": {"name": "Custom icons", "packages": [], "licence": "owned by the project", "url": None,
               "grid": "24px grid", "sizes": (16, 20, 24), "styles": None, "defaultStyle": None, "adjustable": True,
               "cssStroke": True, "font": False},
}
# Material Symbols axes (D14): FILL 0 or 1, wght 100-700, GRAD -25 to 200, opsz 20-48 (the icon size).
MATERIAL_AXES = "FILL 0, wght 400, GRAD 0 and opsz equal to the icon size"
FILLED_STYLE_WORDS = ("solid", "fill", "filled", "glyph")

# Text measures (L2.7): every max-width token aliases a col-span token per mode; None = the full grid of the mode.
MEASURES = [
    ("display", "full-width display lines", None),
    ("title", "section titles and headings", _m(6, 6, 4)),
    ("description", "body copy and descriptions", _m(4, 5, 4)),
    ("caption", "captions, notes and short labels", _m(3, 4, 4)),
]

# Effect styles (F1.8): Tailwind v4 shadow-sm and shadow-lg geometry, colour bound to color/black-alpha/10 (D27).
SHADOW_ALPHA_REF = "Primitives:color/black-alpha/10"
SHADOWS = [
    ("Shadow/SM", "Resting elevation for raised surfaces", [(0, 1, 3, 0), (0, 1, 2, -1)], "shadow-sm"),
    ("Shadow/LG", "Higher elevation for layers that float above the page", [(0, 10, 15, -3), (0, 4, 6, -4)],
     "shadow-lg"),
]

# Not built for new projects (D6 option A, D13): kept here so reports and regressions can name them.
EXCLUDED = {
    "responsive": ["layout/header-height"],
    "component": ["tag/height", "tag/padding-x", "tag/gap", "indicator/size/sm", "indicator/size/md",
                  "hotspot/size", "hotspot/halo"],
    "gridStyles": ["Grid/Desktop 12", "Grid/Tablet 8", "Grid/Mobile 4"],
}

BAND_TR = {"Desktop": "Masaüstü", "Tablet": "Tablet", "Mobile": "Mobil"}

# Root table rows (L2.2, board 07): device widths; the reference widths and band edges are added per project.
ROOT_TABLE_WIDTHS = [320, 360, 390, 430, 768, 834, 1200, 1280, 1366, 1440, 1536, 1728, 1920, 2560, 3840, 5120]
WIDTH_LABELS = {1920: "Full HD", 2560: "QHD", 3840: "4K", 5120: "5K"}
MAX_WIDTH_COVERS = [(5120, "5K"), (3840, "4K"), (2560, "QHD"), (1920, "Full HD")]
ZOOM_CASES = [(1280, 2), (1440, 2), (1920, 2), (2560, 2), (3840, 2), (5120, 2), (6000, 2), (1280, 4)]
SCROLLBAR_WIDTHS = [320, 390, 480, 768, 960, 1200, 1440, 1920]
SCROLLBAR_PX = (15, 17)                  # classic scrollbars on Windows (AP3 R2-07)
MIN_VIEWPORT = (320, 480)                # the smallest supported viewport, width x height (D30)
LARGE_TEXT_PX = 24.0                     # WCAG large text: 24px regular as rendered
LARGE_BOLD_PX = 56.0 / 3.0               # 14pt bold = 18.67px as rendered
TARGET_AAA_PX = 44.0                     # WCAG 2.5.5 target size (enhanced)
TARGET_AA_PX = 24.0                      # WCAG 2.5.8 target size (minimum)


# ---------------------------------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------------------------------

def step(px, n):
    """px moved n whole steps along the 15-value scale, clamped to 0 and 160 (D5)."""
    if px not in SCALE:
        raise C.CwError("%spx is not on the spacing scale %s" % (C.fmt(px), SCALE))
    return SCALE[max(0, min(len(SCALE) - 1, SCALE.index(px) + n))]


def ladder(px):
    """The padding/gap ladder (D5; L2.8): 16 and below are the same in every mode; from 20 up Tablet = Desktop and
    Mobile is one step down the scale (20->16, 24->20, ..., 160->120)."""
    return _m(px, px, px if px <= 16 else step(px, -1))


def _num(x):
    """A stored number: int when integral, else rounded to 4 decimals (the dump precision)."""
    x = float(x)
    r = round(x)
    return int(r) if abs(x - r) < 1e-9 else round(x, 4)


def _half_exact(x):
    """True when x is a multiple of 0.5px, so x / 16 is exact at 5 decimals (L2.1 rule 5; check I)."""
    return abs(float(x) * 2 - round(float(x) * 2)) < 1e-9


def _ceil(x):
    return int(math.ceil(float(x) - EPS))


def _floor(x):
    return int(math.floor(float(x) + EPS))


def _r1(x):
    """1 decimal, half up, trailing zero stripped: 39.38 -> '39.4', 40.0 -> '40'."""
    return C.fmt(C.round_half_up(x, 1), 1)


def _r2(x):
    return float(C.round_half_up(x, 2))


def _join(items, last=" and "):
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + last + items[-1]


def _var(role, name, vtype, scopes, description, values):
    """One model variable (BLUEPRINT 3.2 shape); the WEB syntax always comes from cw_common (F1.5)."""
    return {"name": name, "type": vtype, "web": C.web_syntax(role, name), "scopes": list(scopes),
            "description": description, "values": values}


def _alias(coll, name):
    return C.alias(coll, name)


def _spacing(px):
    return _alias(P, "spacing/%s" % C.px_segment(px))


def _radius_name(v):
    return "radius/full" if v == FULL else "radius/%s" % C.px_segment(v)


def _bw_name(px):
    return "border-width/%s" % C.px_segment(px)


def _per_mode(values, render=None):
    return C.per_mode_text(values, render)


def _every_mode(values, render):
    """Desktop · Tablet · Mobile, never collapsed (scale and measure descriptions list each mode, F1.6 rule 4)."""
    return C.DOT.join("%s %s" % (m, render(m, values[m])) for m in MODES)


# ---------------------------------------------------------------------------------------------------------------
# Bands and root scaling (D4, D10; L2.2)
# ---------------------------------------------------------------------------------------------------------------

def bands(reference_widths=None):
    """The three bands with their house constants and the project's reference widths (Desktop first)."""
    refs = dict(C.REFERENCE_WIDTHS, **(reference_widths or {}))
    out = {}
    for mode in MODES:
        lo, hi = C.SCALING_RANGES[mode]
        bp = {"Desktop": "desktop", "Tablet": "tablet", "Mobile": None}[mode]
        out[mode] = {"mode": mode, "referenceWidth": refs[mode], "referenceHeight": C.REFERENCE_HEIGHTS[mode],
                     "minWidth": lo, "maxWidth": hi, "safeHeight": C.SAFE_HEIGHTS[mode], "breakpoint": bp,
                     "breakpointPx": C.BREAKPOINTS[bp] if bp else None, "heightGuard": mode == "Desktop"}
    for mode in MODES:
        b = out[mode]
        if not b["minWidth"] <= b["referenceWidth"] <= b["maxWidth"]:
            raise C.CwError("the %s reference width %d lies outside its scaling range %d-%d (D4)"
                            % (mode, b["referenceWidth"], b["minWidth"], b["maxWidth"]))
    return out


def band_of(width):
    if width >= C.BREAKPOINTS["desktop"]:
        return "Desktop"
    if width >= C.BREAKPOINTS["tablet"]:
        return "Tablet"
    return "Mobile"


def root_at(width, height=None, bnds=None):
    """Root font size in CSS px at a viewport: clamp(min, 100vw, max) / (reference / 16); the Desktop band adds the
    ultrawide guard min(..., 100vh / (safe height / 16)) with no floor (L2.2; D10). height None = tall window."""
    bnds = bnds or bands()
    b = bnds[band_of(width)]
    r = min(max(float(width), b["minWidth"]), b["maxWidth"]) * DESIGN_UNIT / b["referenceWidth"]
    if b["heightGuard"] and height is not None:
        r = min(r, float(height) * DESIGN_UNIT / b["safeHeight"])
    return r


def min_scale(bnds):
    """The smallest root scale over the bands: min-width / reference width (L3 derived thresholds)."""
    return min(b["minWidth"] / float(b["referenceWidth"]) for b in bnds.values())


def min_root_supported(bnds):
    """The smallest root at any supported viewport (from 320 wide and 480 tall, D30)."""
    w, h = MIN_VIEWPORT
    roots = [root_at(max(b["minWidth"], w), h, bnds) for b in bnds.values()]
    return min(roots)


# ---------------------------------------------------------------------------------------------------------------
# Options: corner, control, density, icons (with their sources) and the overrides that change them
# ---------------------------------------------------------------------------------------------------------------

def _answered(path, used):
    head = path.split(".")[0]
    return path not in used and head not in used


def resolve_icons(full):
    """The icon library settings (D14): sizes, style and the stroke at 24px (None for filled glyphs)."""
    ans = full["icons"]
    key = ans.get("library") or "lucide"
    lib = ICON_LIBRARIES[key]
    warnings = []
    style = (ans.get("style") or lib["defaultStyle"] or "").strip().lower() or None
    if lib["styles"] is not None and style not in lib["styles"]:
        warnings.append("icons: %s has no style %r; using %s (styles: %s)"
                        % (lib["name"], style, lib["defaultStyle"], ", ".join(lib["styles"])))
        style = lib["defaultStyle"]
    native = lib["styles"].get(style) if lib["styles"] else None
    given = ans.get("strokeWidth")
    if key == "custom":
        stroke = given
        if stroke is None and (style or "outline").lower() not in FILLED_STYLE_WORDS:
            warnings.append("icons: custom outline icons need a stroke width at 24px; ask the designer "
                            "(no icon/stroke-width token until then)")
    elif native is None:
        stroke = None
        if given:
            warnings.append("icons: the %s %s style is filled, so strokeWidth %s is ignored"
                            % (lib["name"], style, C.fmt(given)))
    elif lib["adjustable"] and given:
        stroke = given
    else:
        stroke = native
        if given and abs(float(given) - native) > 1e-9:
            warnings.append("icons: %s %s is drawn at %spx; the answered %spx is ignored"
                            % (lib["name"], style, C.fmt(native), C.fmt(given)))
    if stroke is not None:
        stroke = _num(round(float(stroke), 3))
    out = {"library": key, "name": lib["name"], "style": style, "stroke": stroke, "sizes": list(lib["sizes"]),
           "packages": list(lib["packages"]), "licence": lib["licence"], "url": lib["url"], "grid": lib["grid"],
           "cssStroke": lib["cssStroke"], "font": lib["font"], "notes": []}
    if lib.get("note"):
        out["notes"].append(lib["note"])
    if lib["font"]:
        out["axes"] = MATERIAL_AXES
        out["notes"].append("Material Symbols is an icon font: set font-size and the opsz axis to the icon size; "
                            "the default axes are " + MATERIAL_AXES)
    if stroke is not None and not lib["cssStroke"]:
        out["notes"].append("%s draws its weights as filled shapes in code, so icon/stroke-width is a reference "
                            "for custom icons drawn to match the set" % lib["name"])
    return out, warnings


def resolve_options(full, used=()):
    """{"corner", "control", "density": {"value", "source"}, "icons": {...}} and warnings.
    Sources: answer | tone:<tone> (direction.tone filled an unanswered field) | default (the anchor)."""
    used = set(used or ())
    tone = full["direction"]["tone"]
    out, warnings = {}, []
    for key, path, value in (("corner", "shape.corner", full["shape"]["corner"]),
                             ("control", "shape.control", full["shape"]["control"]),
                             ("density", "density", full["density"])):
        if _answered(path, used):
            out[key] = {"value": value, "source": "answer"}
        elif key in TONE_DEFAULTS.get(tone, {}):
            out[key] = {"value": TONE_DEFAULTS[tone][key], "source": "tone:" + tone}
        else:
            out[key] = {"value": value, "source": "default"}
    icons, w = resolve_icons(full)
    icons["source"] = "answer" if _answered("icons.library", used) else "default"
    out["icons"] = icons
    return out, warnings + w


_RESP_LAYOUT_GROUPS = ("scale", "grid", "col-span", "max-width", "padding", "gap", "layout")
_PRIM_LAYOUT_GROUPS = ("spacing", "radius", "border-width", "breakpoint")
_OVR_MODE_PARAMS = {"grid/margin": "grid/margin", "padding/page-x": "grid/margin", "grid/gutter": "grid/gutter",
                    "gap/gutter": "grid/gutter", "padding/section-y": "padding/section-y",
                    "padding/section-y-sm": "padding/section-y-sm"}
_OVR_SPACING = ("control/height/sm", "control/height/md", "control/height/lg", "control/padding-x/sm",
                "control/padding-x/md", "control/padding-x/lg", "control/gap", "field/gap", "link/gap",
                "link/underline-offset", "icon/size/sm", "icon/size/md", "icon/size/lg")
_OVR_RADIUS = ("control/radius", "card/radius", "card/radius-sm", "media/radius", "focus-ring/radius")


def is_layout_token(reference):
    coll, name = C.parse_ref(reference)
    g = name.split("/")[0]
    return (coll == RESP and g in _RESP_LAYOUT_GROUPS) or coll == COMP or (coll == P and g in _PRIM_LAYOUT_GROUPS)


def _ovr_number(value, group):
    """An override value as a number (design px) or FULL. Accepts a number, 'full', or an alias to the primitive
    group (spacing, radius or border-width)."""
    if C.is_alias(value):
        coll, name = C.parse_ref(value["alias"])
        parts = name.split("/")
        if coll != P or parts[0] != group or len(parts) != 2:
            raise C.CwError("alias %s is not a %s primitive" % (value["alias"], group))
        if parts[1] == "full" and group == "radius":
            return FULL
        n = C.segment_px(parts[1])
        if n is None:
            raise C.CwError("alias %s has no px value" % value["alias"])
        return n
    if group == "radius" and (value == FULL or value == PILL_PX):
        return FULL
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise C.CwError("value %r is not a number" % (value,))
    return value


def collect_overrides(full):
    """(changes, records). changes = {param: value or {mode: value}} for the layout parameters the overrides set;
    records = one entry per layout override: {"token", "mode", "value", "status": applied | rejected, "reason"}.
    Overrides of other modules' tokens are left alone (not listed). The ladder, the scale constants, the grid maths,
    the measures and the fixed stroke widths are house rules and are rejected with the reason."""
    changes, records = {}, []
    for o in full.get("overrides") or []:
        try:
            if not is_layout_token(o["token"]):
                continue
        except C.CwError:
            continue
        coll, name = C.parse_ref(o["token"])
        mode = o.get("mode")
        rec = {"token": o["token"], "mode": mode, "value": o["value"], "status": "rejected", "reason": None}
        records.append(rec)
        try:
            if coll == RESP and name in _OVR_MODE_PARAMS:
                if mode and mode not in MODES:
                    raise C.CwError("Responsive has no mode %s" % mode)
                px = _ovr_number(o["value"], "spacing")
                if px not in SCALE:
                    raise C.CwError("%spx is not on the spacing scale (D5)" % C.fmt(px))
                param = _OVR_MODE_PARAMS[name]
                cur = changes.setdefault(param, {})
                for m in ([mode] if mode else MODES):
                    cur[m] = px
            elif coll == COMP and name in _OVR_SPACING:
                px = _ovr_number(o["value"], "spacing")
                if px not in SCALE or px == 0:
                    raise C.CwError("%spx is not a non-zero spacing value; Component sizes alias one of the 15 "
                                    "spacing values (L2.12)" % C.fmt(px))
                changes[name] = px
            elif coll == COMP and name in _OVR_RADIUS:
                v = _ovr_number(o["value"], "radius")
                if v != FULL and v not in SCALE:
                    raise C.CwError("radius %spx is not on the 4px scale; use a spacing value or 9999 (pill)"
                                    % C.fmt(v))
                changes[name] = v
            elif coll == COMP and name == "icon/stroke-width":
                v = float(_ovr_number(o["value"], "border-width"))
                if not 0 < v <= 4:
                    raise C.CwError("an icon stroke must be above 0 and at most 4px")
                changes[name] = round(v, 3)
            else:
                raise C.CwError("a house rule fixes %s (the ladder, the scale and grid maths, the measures and the "
                                "fixed stroke widths are not per-project values)" % o["token"])
            rec["status"], rec["reason"] = "applied", None
        except C.CwError as e:
            rec["reason"] = str(e)
    return changes, records


# ---------------------------------------------------------------------------------------------------------------
# Parameters and geometry
# ---------------------------------------------------------------------------------------------------------------

def parameters(full, opts, changes, used=()):
    """Every per-project layout number, after options, an answered layout.pageMargin and overrides.
    Page margins: the density sets them ("marginSource": "density"). An answered layout.pageMargin wins over the
    density ("answer"; a mode it leaves out keeps the density's margin), and an override on grid/margin or
    padding/page-x wins over both ("override"). 48 / 32 / 16 (C.PAGE_MARGINS) is the placeholder for "not answered":
    it is never a default in answers.json, validate_answers refuses it, and here it changes nothing."""
    dens = copy.deepcopy(DENSITIES[opts["density"]["value"]])
    dens["grid/gutter"] = dict(GRID_GUTTERS)
    corner = CORNERS[opts["corner"]["value"]]
    margin_source = "density"
    pm = (full.get("layout") or {}).get("pageMargin")
    if pm and dict(pm) != C.PAGE_MARGINS:
        dens["grid/margin"] = dict(dens["grid/margin"], **pm)   # the designer's own margins win over density (D6)
        margin_source = "answer"
    for name, v in changes.items():
        if isinstance(v, dict):
            dens[name] = dict(dens[name], **v)
            if name == "grid/margin":
                margin_source = "override"
    comp = {k: v for k, v in dens.items() if "/" in k and not k.startswith(("grid/", "padding/"))}
    comp.update(FIXED_SPACING)
    comp.update(corner)
    comp["control/radius"] = CONTROLS[opts["control"]["value"]]
    for i, size in zip(("sm", "md", "lg"), opts["icons"]["sizes"]):
        comp["icon/size/" + i] = size
    stroke = opts["icons"]["stroke"]
    for name, v in changes.items():
        if not isinstance(v, dict):
            if name == "icon/stroke-width":
                stroke = v
            else:
                comp[name] = v
    return {"refs": dict(full["layout"]["referenceWidths"]), "columns": dict(C.GRID_COLUMNS),
            "margin": dens["grid/margin"], "gutter": dens["grid/gutter"], "marginSource": margin_source,
            "section-y": dens["padding/section-y"], "section-y-sm": dens["padding/section-y-sm"],
            "component": comp, "stroke": stroke, "widths": dict(FIXED_WIDTHS)}


def grid_geometry(refs, margins, gutters, columns):
    """Per mode: container = reference − 2 × margin; column = (container − (columns − 1) × gutter) ÷ columns
    (L2.6). Spans are n × column + (n − 1) × gutter, capped at the container from the column count of the mode."""
    geo = {}
    for m in MODES:
        w, mg, gt, n = refs[m], margins[m], gutters[m], columns[m]
        cont = w - 2 * mg
        cw = (cont - (n - 1) * gt) / float(n)
        if cont <= 0 or cw <= 0:
            raise C.CwError("%s: a %dpx artboard with %dpx margins and %dpx gutters leaves no column width"
                            % (m, w, mg, gt))
        geo[m] = {"referenceWidth": w, "margin": mg, "gutter": gt, "columns": n, "container": cont,
                  "columnWidth": cw}
    return geo


def span_px(geo, mode, n):
    g = geo[mode]
    return g["container"] if n >= g["columns"] else n * g["columnWidth"] + (n - 1) * g["gutter"]


def span_hint(n, columns):
    """Breakpoint-aware col-span hint (L2.6): an unprefixed span wider than the Mobile or Tablet grid would add
    implicit tracks there."""
    if n <= columns["Mobile"]:
        return "col-span-%d" % n
    if n >= columns["Desktop"]:
        return "col-span-full"
    if n <= columns["Tablet"]:
        return "col-span-full tablet:col-span-%d" % n
    return "col-span-full desktop:col-span-%d" % n


def measure_spans(columns):
    out = []
    for key, use, spans in MEASURES:
        out.append((key, use, dict(columns) if spans is None else {m: min(spans[m], columns[m]) for m in MODES}))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Accessibility claims of root scaling (L2.19, L3 derived thresholds): every number is computed, never typed
# ---------------------------------------------------------------------------------------------------------------

def target_conditions(height_px, bnds, target=TARGET_AAA_PX):
    """Where a control of height_px design px renders at least `target` CSS px. Returns a dict with the root
    needed and one entry per band: {"state": always | from | never, "width", "height"}."""
    r = target * DESIGN_UNIT / float(height_px)
    out = {"rootPx": r, "bands": {}}
    for mode in MODES:
        b = bnds[mode]
        w = r * b["referenceWidth"] / DESIGN_UNIT
        if w <= b["minWidth"] + EPS:
            state, wpx = "always", None
        elif w <= b["maxWidth"] + EPS:
            state, wpx = "from", _ceil(w)
        else:
            state, wpx = "never", None
        hpx = _ceil(r * b["safeHeight"] / DESIGN_UNIT) if b["heightGuard"] and state != "never" else None
        out["bands"][mode] = {"state": state, "width": wpx, "height": hpx}
    return out


def target_sentence(height_px, bnds, target=TARGET_AAA_PX):
    """The WCAG 2.5.5 claim of a control height, Client-01 wording (L2.12; A2 L4-04), computed per project."""
    t = target_conditions(height_px, bnds, target)
    b = t["bands"]
    states = [b["Mobile"]["state"], b["Tablet"]["state"]]
    if states == ["always", "always"]:
        phrases = ["always on mobile and tablet"]
    elif states == ["never", "never"]:
        phrases = ["never on mobile or tablet"]
    else:
        phrases = [{"always": "always on %s" % m.lower(), "never": "never on %s" % m.lower(),
                    "from": "from %spx wide on %s" % (b[m]["width"], m.lower())}[b[m]["state"]]
                   for m in ("Mobile", "Tablet")]
    d = b["Desktop"]
    if d["state"] == "always":
        phrases.append("on desktop while the viewport is at least %dpx tall" % d["height"])
    elif d["state"] == "from":
        phrases.append("from %dpx wide and %dpx tall on desktop" % (d["width"], d["height"]))
    else:
        phrases.append("never on desktop")
    head = "Meets the %spx target of WCAG 2.5.5 wherever 1rem is at least %spx: %s." % (
        C.fmt(target), C.fmt2(t["rootPx"]), _join(phrases, ", and " if len(phrases) > 2 else ", and "))
    examples = []
    for mode in MODES[::-1]:                 # Mobile, Tablet, Desktop: narrow ends where the root is below
        bb = bnds[mode]
        root_lo = bb["minWidth"] * DESIGN_UNIT / float(bb["referenceWidth"])
        if root_lo < t["rootPx"] - EPS:
            examples.append((bb["minWidth"], height_px * root_lo / DESIGN_UNIT, "wide"))
    order = {"Mobile": 0, "Tablet": 1, "Desktop": 2}
    examples.sort(key=lambda e: order[band_of(e[0])])
    if examples:
        tail = "Below that it renders smaller, for example %s." % _join(
            ["%spx at %dpx wide" % (_r1(size), w) for w, size, _ in examples])
    else:
        h = MIN_VIEWPORT[1]
        size = height_px * root_at(bnds["Desktop"]["minWidth"], h, bnds) / DESIGN_UNIT
        tail = "Below that it renders smaller, for example %spx in a desktop window %dpx tall." % (_r1(size), h)
    return head + " " + tail


def large_text(bnds, type_sizes=None):
    """The large-text threshold in Figma px (L3): 24px regular as rendered at the smallest root scale."""
    ms = min_scale(bnds)
    regular = LARGE_TEXT_PX / ms
    bold = LARGE_BOLD_PX / ms
    sizes = sorted(set(float(s) for s in (type_sizes or [])))
    source = "typeSizes" if sizes else "spacing scale (no type sizes given)"

    def first_at_least(x):
        return next((s for s in (sizes or SCALE) if s >= x - EPS), None) or next(s for s in SCALE if s >= x - EPS)

    pick, pick_bold = first_at_least(regular), first_at_least(bold)
    safe = bnds["Desktop"]["safeHeight"]
    return {"minScale": round(ms, 4), "regularPx": round(regular, 2), "boldPx": round(bold, 2),
            "figmaPx": _num(pick), "figmaBoldPx": _num(pick_bold), "figmaPxSource": source,
            "desktopMinHeightPx": _ceil(LARGE_TEXT_PX * safe / pick),
            "desktopMinHeightBoldPx": _ceil(LARGE_BOLD_PX * safe / pick_bold)}


def floor_conditions(size_px, bnds, floor_px=C.HOUSE_SMALL_TEXT_FLOOR["floorPx"]):
    """Where the small-text floor max(rem, 11px) takes over for a size (D30; L2.19)."""
    r = floor_px * DESIGN_UNIT / float(size_px)
    out = {"sizePx": _num(size_px), "floorPx": floor_px, "rootBelowPx": round(r, 2), "bands": {}}
    for mode in MODES:
        b = bnds[mode]
        w = r * b["referenceWidth"] / DESIGN_UNIT
        entry = {"belowWidth": _ceil(w) if w > b["minWidth"] + EPS else None}
        if w > b["maxWidth"] + EPS:
            entry["belowWidth"] = "always"
        if b["heightGuard"]:
            entry["belowHeight"] = _ceil(r * b["safeHeight"] / DESIGN_UNIT)
        out["bands"][mode] = entry
    return out


def zoom_rows(bnds):
    rows = []
    for width, z in ZOOM_CASES:
        css = width / float(z)
        factor = z * root_at(css, None, bnds) / root_at(width, None, bnds)
        rows.append({"viewport": width, "zoom": int(z * 100), "cssWidth": _num(css), "band": band_of(css),
                     "factor": round(factor, 3)})
    d = bnds["Desktop"]
    unchanged = (2 * d["breakpointPx"], d["maxWidth"]) if 2 * d["breakpointPx"] <= d["maxWidth"] else None
    fixed = [{"to": bnds["Mobile"]["minWidth"]},
             {"from": bnds["Mobile"]["maxWidth"], "to": bnds["Tablet"]["breakpointPx"] - 1},
             {"from": bnds["Tablet"]["maxWidth"], "to": bnds["Desktop"]["breakpointPx"] - 1},
             {"from": bnds["Desktop"]["maxWidth"]}]
    return {"rows": rows, "unchangedAt200": unchanged, "fixedRootRanges": fixed,
            "note": "width only: the ultrawide guard (tall enough window) is not binding in these rows"}


def scrollbar_rows(bnds, geo):
    rows = []
    for w in SCROLLBAR_WIDTHS:
        mode = band_of(w)
        root = root_at(w, None, bnds)
        container = w - 2 * geo[mode]["margin"] * root / DESIGN_UNIT
        rows.append({"viewport": w, "band": mode, "containerPx": round(container, 2),
                     "lossPercent": [round(100.0 * s / container, 2) for s in SCROLLBAR_PX]})
    return rows


def root_table(bnds):
    rows = []
    refs = {b["referenceWidth"]: m for m, b in bnds.items()}
    widths = set(ROOT_TABLE_WIDTHS) | set(refs)

    def row(frm, to, notes, label=None):
        root = root_at(frm, None, bnds)
        r = {"from": frm, "to": to, "band": band_of(frm), "rootPx": _r2(root),
             "scale": _r2(root / DESIGN_UNIT), "notes": notes}
        if label:
            r["label"] = label
        rows.append(r)

    for mode in MODES[::-1]:
        b = bnds[mode]
        lo, hi = b["minWidth"], b["maxWidth"]
        nxt = {"Mobile": bnds["Tablet"]["breakpointPx"], "Tablet": bnds["Desktop"]["breakpointPx"]}.get(mode)
        inside = sorted(w for w in widths if lo <= w < hi or (mode == "Desktop" and w == hi))
        for w in inside:
            notes = []
            if w == bnds["Mobile"]["minWidth"]:
                notes.append("smallest")
            if mode == "Desktop" and w == lo:
                notes.append("bandStart")
            if w == b["referenceWidth"]:
                notes.append("reference")
            if mode == "Desktop" and w == hi:
                notes.append("capped")
            row(w, w, notes, WIDTH_LABELS.get(w))
        if nxt:
            row(hi, nxt - 1, ["capped"])
    return rows


def band_edges(bnds):
    out = []
    for lower, upper in (("Mobile", "Tablet"), ("Tablet", "Desktop")):
        at = bnds[upper]["breakpointPx"]
        out.append({"at": at, "rootBelowPx": _r2(root_at(at - 1, None, bnds)), "rootAtPx": _r2(root_at(at, None,
                                                                                                     bnds))})
    return out


def accessibility(bnds, geo, comp, type_sizes=None, floor_px=None):
    """The accessibility consequences of root scaling, with numbers (L2.19). floor_px: the project's small-text
    floor (answers layout.smallTextFloor); None is the house floor."""
    floor_px = C.HOUSE_SMALL_TEXT_FLOOR["floorPx"] if floor_px is None else floor_px
    lt = large_text(bnds, type_sizes)
    below = C.HOUSE_SMALL_TEXT_FLOOR["belowPx"]          # D30: every text size below 16px is floored
    small_sizes = sorted(set(float(s) for s in (type_sizes or []) if float(s) < below)) or [12.0, 14.0]
    mr = min_root_supported(bnds)
    targets = []
    for size in ("sm", "md", "lg"):
        h = comp["control/height/" + size]
        t = target_conditions(h, bnds)
        targets.append({"token": "control/height/" + size, "px": h, "rootFor44Px": round(t["rootPx"], 2),
                        "bands44": t["bands"], "rootFor24Px": round(TARGET_AA_PX * DESIGN_UNIT / h, 2),
                        "smallestRenderedPx": _r2(h * mr / DESIGN_UNIT),
                        "meets24Everywhere": h * mr / DESIGN_UNIT >= TARGET_AA_PX - 1e-9})
    lowest, lowest_band = min((b["minWidth"] * DESIGN_UNIT / float(b["referenceWidth"]), m) for m, b in bnds.items())
    return {
        "zoom": zoom_rows(bnds),
        "browserFontSize": "ignored: the root follows the viewport, so the browser font-size setting does not change "
                           "sizes (a trade-off)",
        "largeText": lt,
        "smallTextFloor": [floor_conditions(s, bnds, floor_px) for s in small_sizes],
        "targets": targets,
        "smallestRootPx": _r2(mr),
        "lowHeight": {"rootUnderSmallestBandRootBelowHeightPx": _floor(lowest * bnds["Desktop"]["safeHeight"]
                                                                       / DESIGN_UNIT + 0.5),
                      "smallestBandRootPx": _r2(lowest), "smallestBand": lowest_band, "floor": None},
        "scrollbar": scrollbar_rows(bnds, geo),
    }


# ---------------------------------------------------------------------------------------------------------------
# Variables
# ---------------------------------------------------------------------------------------------------------------

def primitives(prm):
    """spacing/* (15), radius/* (used steps only), border-width/* (used widths), breakpoint/* (L2.3, L2.8, L2.10,
    L2.11). Scopes [] (F1.4): primitives stay out of the pickers; components bind the role tokens."""
    out = []
    for px in SCALE:
        name = "spacing/%d" % px
        if px == 0:
            desc = "0px · 0rem · spacing step 0. " + C.fragment("raw_spacing", n=0)
        else:
            k = C.fmt(px / 4.0)
            desc = "%s · spacing step %s: calc(var(--spacing) * %s). %s %s" % (
                C.px_dot_rem(px), k, k, C.fragment("spacing_base"), C.fragment("raw_spacing", n=px))
        out.append(_var("primitives", name, "FLOAT", [], desc, {"Value": px}))
    comp = prm["component"]
    radii = sorted({comp[k] for k in _OVR_RADIUS if comp[k] != FULL})
    for v in radii:
        out.append(_var("primitives", _radius_name(v), "FLOAT", [],
                        "%s. %s" % (C.px_dot_rem(v), C.fragment("raw_radius")), {"Value": v}))
    if any(comp[k] == FULL for k in _OVR_RADIUS):
        out.append(_var("primitives", "radius/full", "FLOAT", [],
                        "%s %s" % (C.fragment("pill_primitive"), C.fragment("raw_radius")), {"Value": PILL_PX}))
    users = {}
    for name, px in prm["widths"].items():
        users.setdefault(float(px), set()).add(name)
    if prm["stroke"] is not None:
        users.setdefault(float(prm["stroke"]), set()).add("icon/stroke-width")
    for px in sorted(users):
        out.append(_var("primitives", _bw_name(px), "FLOAT", [], _border_width_desc(px, users[px]),
                        {"Value": _num(px)}))
    for bp in ("tablet", "desktop"):
        px = C.BREAKPOINTS[bp]
        band = bp.capitalize()
        desc = ("%dpx. Start of the %s band and its lower scaling limit (scale/min-width). %s Tailwind: %s: variant"
                % (px, band, C.fragment("media_px"), bp))
        out.append(_var("primitives", "breakpoint/" + bp, "FLOAT", [], desc, {"Value": px}))
    return out


def _border_width_desc(px, users):
    """Client-01 wording for 1 and 2 (L2.11); a width only the icon stroke uses says so (D14)."""
    focus = "focus-ring/width" in users or "focus-ring/offset" in users
    hair = bool(users & {"control/border-width", "divider/width", "link/underline-width"})
    icon = "icon/stroke-width" in users
    v = C.fmt(px)
    if hair:
        first = "%spx hairline border" % v
        extra = []
        if focus:
            extra.append("the focus ring width and offset")
        if icon:
            extra.append("the icon stroke")
        first += (", also used for " + _join(extra)) if extra else ""
    elif focus:
        first = "%spx border, used for %s" % (v, _join(["the focus ring width and offset"]
                                                     + (["the icon stroke"] if icon else [])))
    else:
        first = "%spx stroke width of outline icons" % v
    return "%s. %s" % (first, C.fragment("raw_width"))


def responsive(prm, geo, bnds):
    """scale/*, grid/*, col-span/*, max-width/*, padding/*, gap/* in house order (L2.4-L2.9; F1.4 scopes)."""
    out = []
    root_formula = C.fragment("root_formula")             # D19: no boards, so 'of the theme CSS' (house-rules 7.2)
    refs = {m: bnds[m]["referenceWidth"] for m in MODES}
    page_rem = C.fmt(refs["Desktop"] / float(DESIGN_UNIT)) + "rem"
    # scale/* (L2.5). The radius/full clause only when the project has that primitive (a pill radius): a description
    # never cites a token that does not exist (cw_check K-11).
    has_full = any(prm["component"][k] == FULL for k in _OVR_RADIUS)
    out.append(_var("responsive", "scale/unit", "FLOAT", [], (
        "Design unit: 1rem = 16px at the reference width. Sizes, spacing, radii and line heights convert as "
        "px ÷ 16 = rem; stroke widths, the focus-ring offset, shadows and breakpoints stay px%s. " % (
            ", and radius/full becomes calc(infinity * 1px)" if has_full else "") + root_formula),
        _m(DESIGN_UNIT, DESIGN_UNIT, DESIGN_UNIT)))
    out.append(_var("responsive", "scale/reference-width", "FLOAT", ["WIDTH_HEIGHT"], (
        "Artboard width of this breakpoint, where 1rem = 16px. %s. Bind a screen frame width to it, then switch the "
        "frame to the Desktop, Tablet or Mobile mode. %s" % (_per_mode(refs), root_formula)), dict(refs)))
    mins, maxs = {}, {}
    for m in MODES:
        b = bnds[m]
        mins[m] = (_alias(P, "breakpoint/" + b["breakpoint"]) if b["breakpointPx"] == b["minWidth"]
                   else b["minWidth"])
        maxs[m] = b["maxWidth"]

    def root_note(m, w):
        return "(1rem = %spx)" % C.fmt2(w * DESIGN_UNIT / float(refs[m]))

    def max_note(m, w):
        cover = next((lbl for px, lbl in MAX_WIDTH_COVERS if m == "Desktop" and w >= px), None)
        return "(1rem = %spx%s)" % (C.fmt2(w * DESIGN_UNIT / float(refs[m])), ", covers " + cover if cover else "")

    lo_m = bnds["Mobile"]["minWidth"]
    out.append(_var("responsive", "scale/min-width", "FLOAT", [], (
        "Lower end of the scaling range, where the root font size is smallest. %s. On Desktop and Tablet it is the "
        "band breakpoint, so below it the next band takes over and sizes jump; below %dpx the Mobile root stops "
        "shrinking. %s" % (_every_mode({m: bnds[m]["minWidth"] for m in MODES},
                                       lambda m, w: "%dpx %s" % (w, root_note(m, w))), lo_m, root_formula)), mins))
    out.append(_var("responsive", "scale/max-width", "FLOAT", [], (
        "Viewport width above which the root font size stops growing. %s. Past it the root size stays fixed: on "
        "Tablet and Mobile the layout flows wider, on Desktop the %s page container stays centred. %s"
        % (_every_mode(maxs, lambda m, w: "%dpx %s" % (w, max_note(m, w))), page_rem, root_formula)), maxs))
    heights = {m: bnds[m]["referenceHeight"] for m in MODES}
    out.append(_var("responsive", "scale/reference-height", "FLOAT", ["WIDTH_HEIGHT"], (
        "Nominal viewport height of the artboard. Bind the height of full-screen sections to it in Figma; in code "
        "they are min-height: 100svh, never a fixed height. %s. No CSS rule reads it; it has no utility."
        % _per_mode(heights)), heights))
    safes = {m: bnds[m]["safeHeight"] for m in MODES}
    guard = C.fmt(refs["Desktop"] / float(safes["Desktop"]), 2)
    out.append(_var("responsive", "scale/safe-height", "FLOAT", [], (     # scopes [] (D10; A3 R2-04)
        "Smallest viewport height, in design px, that a full-screen or pinned scene must still fit. On Desktop the "
        "root font size follows the viewport height once the viewport is wider than %s:1, so this height is always "
        "available; on Tablet and Mobile a pinned scene falls back to normal flow when the viewport is shorter. %s. "
        "In code the ultrawide guard of the theme CSS reads the Desktop value, and on Tablet and Mobile the "
        "pinned-scene fallback compares the viewport height with this value; it has no utility."
        % (guard, _per_mode(safes))), safes))
    # grid/* (L2.6): margin and gutter alias spacing; column width and container are computed raw values
    cols = prm["columns"]
    out.append(_var("responsive", "grid/columns", "FLOAT", [], (
        "Column count. Bound by the Grid/Responsive style. %s. Tailwind: grid-cols-%d tablet:grid-cols-%d "
        "desktop:grid-cols-%d" % (_every_mode(cols, lambda m, n: str(n)), cols["Mobile"], cols["Tablet"],
                                  cols["Desktop"])), dict(cols)))
    margins = {m: geo[m]["margin"] for m in MODES}
    gutters = {m: geo[m]["gutter"] for m in MODES}
    out.append(_var("responsive", "grid/margin", "FLOAT", [], (
        "Page side margin. Bound by the Grid/Responsive style; in designs and in code use padding/page-x. %s. "
        "Tailwind: px-(--padding-page-x)" % _per_mode(margins)), {m: _spacing(margins[m]) for m in MODES}))
    out.append(_var("responsive", "grid/gutter", "FLOAT", [], (
        "Gutter between columns. Bound by the Grid/Responsive style; in designs and in code use gap/gutter. %s. "
        "Tailwind: gap-(--gap-gutter)" % _per_mode(gutters)), {m: _spacing(gutters[m]) for m in MODES}))
    cws = {m: _num(geo[m]["columnWidth"]) for m in MODES}
    out.append(_var("responsive", "grid/column-width", "FLOAT", [], (
        "Width of one column = (container − gutters) ÷ columns. %s. %s"
        % (_per_mode(cws), C.fragment("grid_reference_only"))), cws))
    conts = {m: _num(geo[m]["container"]) for m in MODES}
    out.append(_var("responsive", "grid/container", "FLOAT", ["WIDTH_HEIGHT"], (
        "Content width = artboard − 2 × margin. %s. In code the content width comes from the %s page container "
        "minus padding/page-x on each side; read this token only for a fixed width or a max-width cap. "
        "Tailwind: max-w-(--grid-container)" % (_per_mode(conts), page_rem)), conts))
    # col-span/* (L2.6): 1 aliases the column width; a span as wide as the grid of a mode aliases the container
    for n in range(1, cols["Desktop"] + 1):
        vals, shown = {}, {}
        for m in MODES:
            shown[m] = _num(span_px(geo, m, n))
            if n == 1:
                vals[m] = _alias(RESP, "grid/column-width")
            elif n >= cols[m]:
                vals[m] = _alias(RESP, "grid/container")
            else:
                vals[m] = shown[m]
        what = "one column" if n == 1 else "%d columns and %d gutter%s" % (n, n - 1, "" if n == 2 else "s")
        capped = " A span wider than the grid is capped at grid/container." if n > cols["Mobile"] else ""
        desc = "Width of %s. %s.%s %s Tailwind: %s" % (what, _per_mode(shown), capped,
                                                        C.fragment("place_with_grid", n=n), span_hint(n, cols))
        out.append(_var("responsive", "col-span/%d" % n, "FLOAT", ["WIDTH_HEIGHT"], desc, vals))
    # max-width/* (L2.7): Tailwind --container-* namespace; the wrapper recipe for text layers
    for key, use, spans in measure_spans(cols):
        vals = {m: _alias(RESP, "col-span/%d" % spans[m]) for m in MODES}
        shown = _every_mode(spans, lambda m, n: "%s (%d col)" % (C.px_eq_rem(_num(span_px(geo, m, n))), n))
        out.append(_var("responsive", "max-width/" + key, "FLOAT", ["WIDTH_HEIGHT"], "Measure for %s. %s. %s "
                        "Tailwind: max-w-%s" % (use, shown, C.fragment("text_wrapper"), key), vals))
    # padding/* and gap/* (L2.8): named tokens first, then the 15 ladder steps; every value aliases spacing/*
    out.append(_var("responsive", "padding/page-x", "FLOAT", ["GAP"], (
        "Left and right page padding (= grid/margin). %s. Tailwind: px-(--padding-page-x)" % _per_mode(margins)),
        {m: _alias(RESP, "grid/margin") for m in MODES}))
    for key, use in (("section-y", "a standard section"), ("section-y-sm", "a compact section")):
        v = prm[key]
        out.append(_var("responsive", "padding/" + key, "FLOAT", ["GAP"], (
            "Top and bottom padding of %s. %s. Tailwind: py-(--padding-%s)" % (use, _per_mode(v), key)),
            {m: _spacing(v[m]) for m in MODES}))
    for px in SCALE:
        v = ladder(px)
        out.append(_var("responsive", "padding/%d" % px, "FLOAT", ["GAP"], "Padding. %s. Tailwind: p-(--padding-%d)"
                        % (_per_mode(v), px), {m: _spacing(v[m]) for m in MODES}))
    out.append(_var("responsive", "gap/gutter", "FLOAT", ["GAP"], (
        "Gap between grid columns and cards (= grid/gutter). %s. Tailwind: gap-(--gap-gutter)" % _per_mode(gutters)),
        {m: _alias(RESP, "grid/gutter") for m in MODES}))
    for px in SCALE:
        v = ladder(px)
        out.append(_var("responsive", "gap/%d" % px, "FLOAT", ["GAP"], "Gap. %s. Tailwind: gap-(--gap-%d)"
                        % (_per_mode(v), px), {m: _spacing(v[m]) for m in MODES}))
    return out


def _icon_line(opts):
    """The library sentence for icon/size/md (D14): name, package, licence and style."""
    ic = opts["icons"]
    if ic["library"] == "custom":
        style = (ic["style"] + " ") if ic["style"] else ""
        return "Icons: custom %sicons drawn for this project on a %s" % (style, ic["grid"])
    lib = ICON_LIBRARIES[ic["library"]]
    name = ic["name"]
    if lib["styles"] and len(lib["styles"]) > 1:
        unit = "weight" if ic["library"] == "phosphor" else "style"
        name += " %s %s" % (ic["style"], unit) if ic["library"] != "material-symbols" else " " + ic["style"].title()
    line = "Icon library: %s (%s), %s" % (name, ic["packages"][0], ic["licence"])
    if ic["font"]:
        line += "; set the font size and the opsz axis to the icon size"
    return line


def component(prm, opts, bnds):
    """The generic core of D13 in house order (L2.12; F1.4 scopes). Every size aliases a spacing primitive, every
    radius a radius primitive and every stroke a border-width primitive."""
    c = prm["component"]
    ic = opts["icons"]
    out = []

    def size(name, px, use, hint, scopes=("WIDTH_HEIGHT",), extra=None):
        parts = [C.px_eq_rem(px), use] + ([extra] if extra else [])
        out.append(_var("component", name, "FLOAT", scopes, C.compose(*parts, hint_classes=hint),
                        {"Value": _spacing(px)}))

    def fixed(name, px, use, hint, scopes):
        out.append(_var("component", name, "FLOAT", scopes, C.compose(C.fragment("fixed_px", px=C.fmt(px) + "px"), use,
                                                                     hint_classes=hint),
                        {"Value": _alias(P, _bw_name(px))}))

    def radius(name, v, use, hint):
        if v == FULL:
            desc = C.compose(C.fragment("pill"), use, hint_classes=hint)
        else:
            desc = C.compose(C.px_eq_rem(v), use, hint_classes=hint)
        out.append(_var("component", name, "FLOAT", ["CORNER_RADIUS"], desc, {"Value": _alias(P, _radius_name(v))}))

    size("control/height/sm", c["control/height/sm"], "Compact controls: small buttons and small icon buttons",
         "h-(--control-height-sm)")
    size("control/height/md", c["control/height/md"], "Default buttons and icon buttons", "h-(--control-height-md)")
    size("control/height/lg", c["control/height/lg"], "Inputs and primary calls to action", "h-(--control-height-lg)",
         extra=target_sentence(c["control/height/lg"], bnds))
    for s, word in (("sm", "small"), ("md", "medium"), ("lg", "large")):
        size("control/padding-x/" + s, c["control/padding-x/" + s], "Horizontal padding of %s controls" % word,
             "px-(--control-padding-x-%s)" % s, scopes=("GAP",))
    size("control/gap", c["control/gap"], "Gap between an icon and its label inside a control", "gap-(--control-gap)",
         scopes=("GAP",))
    shape = {FULL: "Pill shape", 0: "Square corners"}.get(c["control/radius"], "Rounded corners")
    radius("control/radius", c["control/radius"], "%s for buttons, inputs, tags and icon buttons" % shape,
           "rounded-(--control-radius)")
    fixed("control/border-width", prm["widths"]["control/border-width"],
          "Border of outlined controls, inputs, tags and cards; dividers use divider/width",
          "border-(length:--control-border-width)", ["STROKE_FLOAT"])
    font = ic["font"]
    # An icon font (Material Symbols) draws each glyph as a text node in Figma, so its size binds the font size as
    # well as the frame: scopes WIDTH_HEIGHT + FONT_SIZE, and the hint adds text-(length:...) (D14; tailwind E3).
    icon_scopes = ("WIDTH_HEIGHT", "FONT_SIZE") if font else ("WIDTH_HEIGHT",)
    for s, use in (("sm", "Small icons"), ("md", "Default icons inside controls"),
                   ("lg", "Large icons and standalone icon buttons")):
        hint = "size-(--icon-size-%s)" % s + (" text-(length:--icon-size-%s)" % s if font else "")
        size("icon/size/" + s, c["icon/size/" + s], use, hint, scopes=icon_scopes,
             extra=_icon_line(opts) if s == "md" else None)
    if prm["stroke"] is not None:
        out.append(_stroke_var(prm["stroke"], ic))
    radius("card/radius", c["card/radius"], "Corner radius of cards and panels", "rounded-(--card-radius)")
    radius("card/radius-sm", c["card/radius-sm"], "Corner radius of small cards, menus and popovers",
           "rounded-(--card-radius-sm)")
    radius("media/radius", c["media/radius"], "Corner radius of media frames: images, video and embeds",
           "rounded-(--media-radius)")
    fixed("focus-ring/width", prm["widths"]["focus-ring/width"], "Thickness of the keyboard focus ring",
          "outline-(length:--focus-ring-width)", ["STROKE_FLOAT"])
    fixed("focus-ring/offset", prm["widths"]["focus-ring/offset"],
          "Gap between an element and its focus ring. In Figma, bind it to the padding of the ring frame",
          "outline-offset-(--focus-ring-offset)", ["GAP"])               # an offset is drawn as padding (A2 L4-03)
    ctl = "Pill controls" if c["control/radius"] == FULL else "Controls"
    radius("focus-ring/radius", c["focus-ring/radius"], "Focus ring radius on text links. %s use control/radius" % ctl,
           "rounded-(--focus-ring-radius)")
    size("link/gap", c["link/gap"], "Gap between a link label and its icon", "gap-(--link-gap)", scopes=("GAP",))
    size("link/underline-offset", c["link/underline-offset"], "Space between link text and its underline",
         "underline-offset-(--link-underline-offset)", scopes=("GAP",))
    fixed("link/underline-width", prm["widths"]["link/underline-width"], "Thickness of link underlines",
          "decoration-(length:--link-underline-width)", ["STROKE_FLOAT"])
    size("field/gap", c["field/gap"], "Gap between a field label, the field and its helper text", "gap-(--field-gap)",
         scopes=("GAP",))
    fixed("divider/width", prm["widths"]["divider/width"], "Thickness of dividers and row borders",
          "border-b-(length:--divider-width)", ["WIDTH_HEIGHT", "STROKE_FLOAT"])  # stroke or 1px rectangle (A3 R1-04)
    return out


def _stroke_var(px, ic):
    """icon/stroke-width (D14): STROKE_FLOAT, aliases a border-width primitive."""
    v = C.fmt(px) + "px"
    who = ("the custom %s icons" % (ic["style"] or "outline") if ic["library"] == "custom"
           else "%s %s icons" % (ic["name"], ic["style"]))
    if ic["cssStroke"]:
        # A stroke width stays px like every border (L2.11). In SVG a CSS px stroke is in viewBox units and would
        # scale with the icon, so non-scaling-stroke keeps the Figma weight on 16px and 20px icons too.
        desc = C.compose(
            C.fragment("fixed_px", px=v),
            "Line weight of %s at 24px. In Figma, bind the stroke weight of icon vectors to it; in code also set "
            "vector-effect: non-scaling-stroke, so smaller icons keep this weight as they do in Figma" % who,
            hint_classes="stroke-(length:--icon-stroke-width)")
    else:   # Phosphor: filled outlines in code; the weight prop sets the line, in proportion to the icon size (D14)
        desc = C.compose(
            "%s in Figma; reference only in code" % v,
            "Line weight of %s at 24px. Bind the stroke weight of custom icon vectors to it so they match the set"
            % who,
            "In code the %s weight prop sets the line weight, in proportion to the icon size" % ic["name"])
    return _var("component", "icon/stroke-width", "FLOAT", ["STROKE_FLOAT"], desc, {"Value": _alias(P, _bw_name(px))})


# ---------------------------------------------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------------------------------------------

def _rgba(hexv, alpha):
    """C.hex_to_rgba with whole numbers as int, as Figma dumps them ({"r": 1, "g": 0.4118, "b": 0, "a": 0.1})."""
    return {k: _num(v) for k, v in C.hex_to_rgba(hexv, alpha).items()}


def _shadow_px(n):
    return "0" if float(n) == 0 else C.fmt(n) + "px"


def effect_styles():
    """Shadow/SM and Shadow/LG (F1.8): Tailwind v4 geometry in px, colour bound to color/black-alpha/10 (D27)."""
    out = []
    for name, purpose, layers, cls in SHADOWS:
        geo = [" ".join(_shadow_px(v) for v in layer) for layer in layers]
        desc = "%s. Two drop shadows, %s, in color/black-alpha/10; %s. Tailwind: %s" % (
            purpose, _join(geo), C.fragment("shadow_px"), cls)
        out.append({"name": name, "layers": [
            {"type": "DROP_SHADOW", "visible": True, "x": x, "y": y, "blur": blur, "spread": spread,
             "color": _rgba("#000000", 0.1), "boundColor": SHADOW_ALPHA_REF}
            for x, y, blur, spread in layers], "description": desc})
    return out


TINT_ALPHA = 0.1          # D27: the brand accent step at 10%
TINT_DECIMALS = 2         # Client-01's grid styles store r 1, g 0.41, b 0; cw_color.grid_tint uses the same form
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _tint_rgba(hexv, alpha=TINT_ALPHA):
    """#RRGGBB at alpha with 2-decimal channels, the form of Client-01's grid styles and of cw_color.grid_tint.
    Figma cannot bind a grid colour (F1.9), so this is a copy, never a token."""
    h = hexv.lstrip("#")
    out = {k: _num(float(C.fmt(round(int(h[i:i + 2], 16) / 255.0, TINT_DECIMALS), TINT_DECIMALS)))
           for k, i in (("r", 0), ("g", 2), ("b", 4))}
    out["a"] = _num(alpha)
    return out


def _brand_step(part):
    """(#RRGGBB, "Primitives:color/<family>/<step>") of the primitive that Theme surface/brand aliases in its first
    mode: the brand accent step (D27; Client-01 color/orange/500, #FF6900). Takes a colour Part or a model."""
    if "collections" in part:
        by_role = {c.get("role"): c.get("variables") or [] for c in part["collections"]}
        theme, prims = by_role.get("theme", []), by_role.get("primitives", [])
    else:
        variables = part.get("variables") or {}
        theme, prims = variables.get("theme") or [], variables.get("primitives") or []
    brand = next((v for v in theme if v.get("name") == "surface/brand"), None)
    if brand is None or not brand.get("values"):
        return None, None
    val = next(iter(brand["values"].values()))
    if not C.is_alias(val):
        return (C.rgba_to_hex(val), None) if isinstance(val, dict) else (None, None)
    coll, name = C.parse_ref(val["alias"])
    pv = next((v for v in prims if v.get("name") == name), None) if coll == P else None
    pval = (pv or {}).get("values", {}).get("Value")
    if not isinstance(pval, dict) or C.is_alias(pval):
        return None, None
    return C.rgba_to_hex(pval), val["alias"]


def _colour_module():
    """cw_color, imported lazily: it may be missing in a partial install, and it may one day import this module."""
    try:
        import cw_color  # noqa: WPS433
        return cw_color
    except Exception:   # noqa: BLE001
        return None


def grid_tint(answers, context=None):
    """The Grid/Responsive tint (D27): the brand accent step at 10%. Sources, in order:
      1. context["color"]:
         - the colour Part of cw_color.derive() (or a model): the step Theme surface/brand aliases, with the colour
           from cw_color.grid_tint(part);
         - {"hex": "#RRGGBB", "primitive": "Primitives:color/<family>/<step>" or None}, or "#RRGGBB";
      2. no colour in the context: cw_color.derive(answers), then as 1 (pass the raw answers);
      3. no colour module, or it fails: the brand colour of the answers, then accent, ink, #000000; no primitive.
    The colour has 2-decimal channels at alpha 0.1. Returns {"hex", "alpha", "color", "primitive", "source"} and a
    warning or None."""
    context = context or {}
    col = context.get("color")
    cwc = _colour_module()
    hexv = prim = rgba = source = warning = None
    if col is None and cwc is not None and callable(getattr(cwc, "derive", None)):
        try:
            col, source = cwc.derive(answers), "cw_color.derive"
        except Exception as e:   # noqa: BLE001  a failing colour module must not stop the layout part
            col, warning = None, "grid tint: cw_color.derive failed (%s); the brand colour of the answers is used" % e
    if isinstance(col, str):
        if not _HEX_RE.match(col):
            raise C.CwError("the context colour %r is not #RRGGBB" % col)
        hexv, source = col, "context.color"
    elif isinstance(col, dict) and col.get("hex"):
        hexv, prim, source = col["hex"], col.get("primitive"), "context.color"
    elif isinstance(col, dict):
        hexv, prim = _brand_step(col)
        if hexv:
            source = source or "context.color"
            if cwc is not None and callable(getattr(cwc, "grid_tint", None)):
                try:
                    rgba = cwc.grid_tint(col, TINT_ALPHA)
                except Exception:   # noqa: BLE001
                    rgba = None
        else:
            warning = "grid tint: the colour part has no Theme surface/brand primitive; the answers are used"
    if not hexv:
        roles = C.colors_by_role(C.apply_defaults(answers)[0])
        hexv, source = "#000000", "fallback: no screen colour in the answers"
        for role in ("brand", "accent", "ink"):
            if roles.get(role) and roles[role].get("hex"):
                hexv, source = roles[role]["hex"], "answers.brand.colors (%s)" % role
                break
    if not _HEX_RE.match(hexv):
        raise C.CwError("grid tint %r is not #RRGGBB" % hexv)
    rgba = rgba or _tint_rgba(hexv)
    return {"hex": hexv.upper(), "alpha": TINT_ALPHA, "color": rgba, "primitive": prim, "source": source}, warning


def grid_style(geo, tint):
    """Grid/Responsive (D6; F1.9): one COLUMNS STRETCH grid bound to grid/columns, grid/margin and grid/gutter, so it
    follows the frame mode. Figma cannot bind a layout-grid colour, so the tint is a raw copy; boundColor records
    the primitive it copies (a record only, never written to Figma)."""
    d = geo["Desktop"]
    lg = {"pattern": "COLUMNS", "visible": True, "color": dict(tint["color"]),
          "alignment": "STRETCH", "gutterSize": d["gutter"], "count": d["columns"], "offset": d["margin"],
          "boundVariables": {"offset": "Responsive:grid/margin", "count": "Responsive:grid/columns",
                             "gutterSize": "Responsive:grid/gutter"}}
    if tint.get("primitive"):
        lg["boundColor"] = tint["primitive"]
    desc = ("Bound to grid/columns, grid/margin and grid/gutter. Follows the frame mode: %s." % C.DOT.join(
        "%s %d columns, margin %dpx, gutter %dpx" % (m, geo[m]["columns"], geo[m]["margin"], geo[m]["gutter"])
        for m in MODES))
    return {"name": "Grid/Responsive", "layoutGrids": [lg], "description": desc}


# ---------------------------------------------------------------------------------------------------------------
# Report data (preview and FOUNDATION-REPORT.md render it in Turkish)
# ---------------------------------------------------------------------------------------------------------------

def _rem_row(name, px):
    return {"token": name, "px": _num(px), "rem": C.css_rem(px) if px else "0"}


def _tr_lines(bnds, geo, a11y, comp):
    """Turkish summary lines for the designer (preview and report). Values keep CSS notation (13.13px)."""
    d, t, mo = bnds["Desktop"], bnds["Tablet"], bnds["Mobile"]

    def rng(b):
        lo = b["minWidth"] * DESIGN_UNIT / float(b["referenceWidth"])
        hi = b["maxWidth"] * DESIGN_UNIT / float(b["referenceWidth"])
        return "%d–%dpx (1rem = %s–%spx)" % (b["minWidth"], b["maxWidth"], C.fmt2(lo), C.fmt2(hi))

    edges = band_edges(bnds)
    z = {(r["viewport"], r["zoom"]): r for r in a11y["zoom"]["rows"]}
    lt = a11y["largeText"]
    lines = [
        "Kök ölçekleme: 1rem her bandın referans genişliğinde (%d / %d / %d) 16px'tir ve görüntü alanıyla ölçeklenir: "
        "Mobil %s, Tablet %s, Masaüstü %s." % (d["referenceWidth"], t["referenceWidth"], mo["referenceWidth"],
                                              rng(mo), rng(t), rng(d)),
        "Bant geçişlerinde boyutlar sıçrar: %dpx'te 1rem %spx'ten %spx'e, %dpx'te %spx'ten %spx'e geçer." % (
            edges[0]["at"], C.fmt2(edges[0]["rootBelowPx"]), C.fmt2(edges[0]["rootAtPx"]), edges[1]["at"],
            C.fmt2(edges[1]["rootBelowPx"]), C.fmt2(edges[1]["rootAtPx"])),
        "Masaüstünde ultra geniş koruma: görüntü alanı %s:1'den genişse kök yüksekliği izler (1rem ≤ yükseklik ÷ %s). "
        "Alt sınır yoktur; %dpx'ten alçak bir pencerede kök, %s bandın en küçük kökünün (%spx) de altına iner." % (
            C.fmt(d["referenceWidth"] / float(d["safeHeight"]), 2), C.fmt(d["safeHeight"] / float(DESIGN_UNIT)),
            a11y["lowHeight"]["rootUnderSmallestBandRootBelowHeightPx"],
            BAND_TR[a11y["lowHeight"]["smallestBand"]], C.fmt2(a11y["lowHeight"]["smallestBandRootPx"])),
        "Tarayıcı yakınlaştırması, CSS genişliği aynı ölçekleme aralığında kaldıkça ekrandaki boyutları değiştirmez; "
        "CSS genişliği kökün sabit kaldığı aralıklara (%dpx altı, %d–%dpx, %d–%dpx, %dpx üstü) ya da daha küçük bir "
        "banda düştüğünde metni büyütür." % (
            mo["minWidth"], mo["maxWidth"], t["breakpointPx"] - 1, t["maxWidth"], d["breakpointPx"] - 1,
            d["maxWidth"]),
        "%%200 yakınlaştırma 1440px genişlikte metni %s×, 1920px'te %s× büyütür%s." % (
            C.fmt(z[(1440, 200)]["factor"], 2), C.fmt(z[(1920, 200)]["factor"], 2),
            "; %d–%dpx arasında %%200 masaüstü bandında kalır ve boyutları değiştirmez" % a11y["zoom"]["unchangedAt200"]
            if a11y["zoom"]["unchangedAt200"] else ""),
        "Tarayıcının yazı boyutu ayarı boyutları değiştirmez: kök görüntü alanından hesaplanır (bilinçli bir "
        "ödünleşim).",
        "Büyük metin ekranda 24px normal ya da 18.67px kalındır; kök %%%s'ye küçülebildiği için Figma'da %spx ve "
        "üstü normal, %spx ve üstü kalın metin büyük sayılır. Masaüstünde bu, görüntü alanı en az %dpx (kalında %dpx) "
        "yüksekken geçerlidir." % (C.fmt(lt["minScale"] * 100, 0), C.fmt(lt["figmaPx"]), C.fmt(lt["figmaBoldPx"]),
                                    lt["desktopMinHeightPx"], lt["desktopMinHeightBoldPx"]),
    ]
    for f in a11y["smallTextFloor"]:
        b = f["bands"]
        where = []
        if b["Mobile"]["belowWidth"] == "always":
            where.append("mobilde her zaman")
        elif b["Mobile"]["belowWidth"]:
            where.append("mobilde %dpx genişliğin altında" % b["Mobile"]["belowWidth"])
        if b["Tablet"]["belowWidth"] == "always":
            where.append("tablette her zaman")
        elif b["Tablet"]["belowWidth"]:
            where.append("tablette %dpx genişliğin altında" % b["Tablet"]["belowWidth"])
        dw = b["Desktop"]["belowWidth"]
        dh = b["Desktop"]["belowHeight"]
        if dw == "always":
            where.append("masaüstünde her zaman")
        elif dw:
            where.append("masaüstünde %dpx genişliğin ya da %dpx yüksekliğin altında" % (dw, dh))
        else:
            where.append("masaüstünde %dpx yüksekliğin altında" % dh)
        lines.append("%spx metin, 1rem %spx'in altındayken %dpx tabanına oturur: %s." % (
            C.fmt(f["sizePx"]), C.fmt2(f["rootBelowPx"]), f["floorPx"], ", ".join(where)))
    lg = next(x for x in a11y["targets"] if x["token"] == "control/height/lg")
    b = lg["bands44"]
    parts = []
    for mode, word in (("Mobile", "mobilde"), ("Tablet", "tablette")):
        s = b[mode]
        parts.append({"always": word + " her zaman", "from": "%s %dpx genişlikten itibaren" % (word, s["width"] or 0),
                      "never": word + " hiçbir zaman"}[s["state"]])
    s = b["Desktop"]
    parts.append({"always": "masaüstünde en az %dpx yükseklikte" % (s["height"] or 0),
                  "from": "masaüstünde %dpx genişlik ve %dpx yükseklikten itibaren" % (s["width"] or 0,
                                                                                         s["height"] or 0),
                  "never": "masaüstünde hiçbir zaman"}[s["state"]])
    lines.append("control/height/lg (%dpx), 1rem en az %spx olduğunda WCAG 2.5.5'in 44px hedefini karşılar: %s." % (
        lg["px"], C.fmt2(lg["rootFor44Px"]), ", ".join(parts)))
    small = [x for x in a11y["targets"] if not x["meets24Everywhere"]]
    if small:
        # the token's own value first, then the smallest size it renders at: "(18px)" alone read as the token's value
        lines.append("Dikkat: en dar görüntü alanında %s; bu, WCAG 2.5.8'in 24px'lik en küçük hedef boyutunun "
                     "altındadır. Bu hedeflerin çevresinde 24px boşluk bırakın." % ", ".join(
                         "%s (%spx) %spx'e iner" % (x["token"], C.fmt(x["px"]), C.fmt(x["smallestRenderedPx"]))
                         for x in small))
    sb = {r["viewport"]: r for r in a11y["scrollbar"]}
    lines.append("100vw klasik kaydırma çubuğunu (Windows'ta 15–17px) içerir; içerik alanı 1440px'te %%%s–%s, 768px'te "
                 "%%%s–%s, 320px'te %%%s–%s daralır; ızgara akışkan olduğu için düzen bozulmaz." % (
                     C.fmt(sb[1440]["lossPercent"][0], 1), C.fmt(sb[1440]["lossPercent"][1], 1),
                     C.fmt(sb[768]["lossPercent"][0], 1), C.fmt(sb[768]["lossPercent"][1], 1),
                     C.fmt(sb[320]["lossPercent"][0], 1), C.fmt(sb[320]["lossPercent"][1], 1)))
    return lines


def build_report(full, used, opts, prm, geo, bnds, tint, warnings, override_records, part_vars, type_sizes):
    comp = prm["component"]
    a11y = accessibility(bnds, geo, comp, type_sizes, C.project_small_text_floor(full)["floorPx"])
    cols = prm["columns"]
    report = {
        "module": "layout",
        "options": {
            "corner": dict(opts["corner"], values={k: CORNERS[opts["corner"]["value"]][k] for k in CORNERS["round"]}),
            "control": dict(opts["control"], radius=CONTROLS[opts["control"]["value"]]),
            "density": opts["density"],
            "pageMargin": {"source": prm["marginSource"], "values": dict(prm["margin"])},
            "icons": opts["icons"],
        },
        "defaultsUsed": [u for u in used if u.split(".")[0] in ("shape", "density", "icons", "layout", "direction")],
        "bands": [dict(bnds[m], rootAtMinPx=_r2(bnds[m]["minWidth"] * DESIGN_UNIT / bnds[m]["referenceWidth"]),
                       rootAtMaxPx=_r2(bnds[m]["maxWidth"] * DESIGN_UNIT / bnds[m]["referenceWidth"]),
                       safeHeightRem=C.css_rem(bnds[m]["safeHeight"]),
                       referenceWidthRem=C.css_rem(bnds[m]["referenceWidth"]))
                  for m in MODES],
        "pageContainer": {"maxWidthRem": C.css_rem(bnds["Desktop"]["referenceWidth"]),
                          "css": ".page-container { max-width: %s; margin-inline: auto; padding-inline: "
                                 "var(--padding-page-x); }" % C.css_rem(bnds["Desktop"]["referenceWidth"]),
                          "grid": ".page-grid { display: grid; grid-template-columns: repeat(var(--grid-columns), "
                                  "minmax(0, 1fr)); column-gap: var(--gap-gutter); }"},
        "rootTable": root_table(bnds),
        "bandEdges": band_edges(bnds),
        "breakpoints": [{"name": "breakpoint/" + k, "px": v, "variant": k + ":"} for k, v in C.BREAKPOINTS.items()],
        "rem": {
            "spacing": [dict(_rem_row("spacing/%d" % px, px), step=C.fmt(px / 4.0)) for px in SCALE],
            "ladder": [{"token": "padding/%d | gap/%d" % (px, px), "px": ladder(px),
                        "rem": {m: C.css_rem(ladder(px)[m]) for m in MODES}} for px in SCALE],
            "named": [{"token": n, "px": v, "rem": {m: C.css_rem(v[m]) for m in MODES}} for n, v in (
                ("padding/page-x", prm["margin"]), ("padding/section-y", prm["section-y"]),
                ("padding/section-y-sm", prm["section-y-sm"]), ("gap/gutter", prm["gutter"]))],
            "grid": [{"mode": m, "columns": geo[m]["columns"], "margin": geo[m]["margin"], "gutter": geo[m]["gutter"],
                      "columnWidth": _num(geo[m]["columnWidth"]), "columnWidthRem": C.css_rem(geo[m]["columnWidth"]),
                      "container": _num(geo[m]["container"]), "containerRem": C.css_rem(geo[m]["container"])}
                     for m in MODES],
            "colSpans": [{"token": "col-span/%d" % n, "px": {m: _num(span_px(geo, m, n)) for m in MODES},
                          "hint": span_hint(n, cols)} for n in range(1, cols["Desktop"] + 1)],
            "measures": [{"token": "max-width/" + k, "columns": spans,
                          "px": {m: _num(span_px(geo, m, spans[m])) for m in MODES}} for k, _, spans in
                         measure_spans(cols)],
            "component": [_component_row(v, part_vars) for v in part_vars["component"]],
        },
        "gridTint": tint,
        "a11y": a11y,
        "excluded": EXCLUDED,
        "overrides": override_records,
        "warnings": warnings,
    }
    report["a11y"]["linesTr"] = _tr_lines(bnds, geo, a11y, comp)
    return report


def _component_row(v, part_vars):
    prims = {x["name"]: x for x in part_vars["primitives"]}
    target = C.parse_ref(v["values"]["Value"]["alias"])[1]
    px = prims[target]["values"]["Value"]
    group = target.split("/")[0]
    if group == "border-width":
        unit = "px (fixed)"
        css = C.fmt(px) + "px"
    elif target == "radius/full":
        unit, css = "pill", "calc(infinity * 1px)"
    else:
        unit, css = "rem", C.css_rem(px)
    return {"token": v["name"], "alias": target, "px": px, "css": css, "unit": unit}


# ---------------------------------------------------------------------------------------------------------------
# derive()
# ---------------------------------------------------------------------------------------------------------------

def derive(answers, context=None):
    """The layout Part for a project (module docstring). Raises CwError on invalid answers or impossible grids."""
    ctx = dict(context or {})
    errs = C.validate_answers(answers)
    if errs:
        raise C.CwError("answers: %d problem(s):\n  " % len(errs) + "\n  ".join(errs[:10]))
    full, used = C.apply_defaults(answers)
    used = list(dict.fromkeys(list(ctx.get("defaultsUsed") or []) + used))
    opts, warnings = resolve_options(full, used)
    changes, records = collect_overrides(full)
    prm = parameters(full, opts, changes, used)
    bnds = bands(prm["refs"])
    geo = grid_geometry(prm["refs"], prm["margin"], prm["gutter"], prm["columns"])
    inexact = []
    for m in MODES:
        for n in range(1, prm["columns"]["Desktop"] + 1):
            x = span_px(geo, m, n)
            if not _half_exact(x):
                inexact.append("%s col-span/%d %spx" % (m, n, C.fmt(x, 4)))
    if inexact:
        warnings.append("grid: %d width(s) are not multiples of 0.5px, so their rem values are rounded at 5 decimals "
                        "(%s%s); choose reference widths, margins and gutters that divide evenly"
                        % (len(inexact), ", ".join(inexact[:4]), ", …" if len(inexact) > 4 else ""))
    for name in ("padding/section-y", "padding/section-y-sm"):
        v = prm[name.split("/")[1]]
        if not v["Desktop"] >= v["Tablet"] >= v["Mobile"]:
            warnings.append("%s should not grow from Desktop to Mobile: %s" % (name, v))
    for r in records:
        if r["status"] == "rejected":
            warnings.append("override %s%s rejected: %s" % (r["token"], " (%s)" % r["mode"] if r["mode"] else "",
                                                            r["reason"]))
    tint, tint_warning = grid_tint(answers, ctx)
    if tint_warning:
        warnings.append(tint_warning)
    variables = {"primitives": C.house_sort("primitives", primitives(prm)), "theme": [],
                 "responsive": C.house_sort("responsive", responsive(prm, geo, bnds)),
                 "component": C.house_sort("component", component(prm, opts, bnds))}
    part = {"variables": variables, "textStyles": [], "effectStyles": effect_styles(),
            "gridStyles": [grid_style(geo, tint)]}
    part["report"] = build_report(full, used, opts, prm, geo, bnds, tint, warnings, records, variables,
                                  ctx.get("typeSizes"))
    return part


# ---------------------------------------------------------------------------------------------------------------
# Option tables for the interview and the docs
# ---------------------------------------------------------------------------------------------------------------

def option_tables():
    """The option tables as plain data (references/layout.md prints the same numbers)."""
    return {"toneDefaults": TONE_DEFAULTS, "corners": CORNERS, "controls": CONTROLS, "densities": DENSITIES,
            "gutters": GRID_GUTTERS,
            "iconLibraries": {k: {kk: (list(vv) if isinstance(vv, tuple) else vv) for kk, vv in v.items()}
                              for k, v in ICON_LIBRARIES.items()},
            "fixed": {"spacing": FIXED_SPACING, "widths": FIXED_WIDTHS}, "measures": MEASURES,
            "excluded": EXCLUDED}


def _options_text():
    lines = ["corner (card, card-sm, media, focus-ring on text links):"]
    for k, v in CORNERS.items():
        lines.append("  %-6s %s" % (k, " ".join("%s=%s" % (n, x) for n, x in v.items())))
    lines.append("control radius: " + ", ".join("%s=%s" % (k, v) for k, v in CONTROLS.items()))
    keys = list(DENSITIES["balanced"])
    lines.append("density (D/T/M where per mode):")
    for k in keys:
        cells = []
        for d in ("compact", "balanced", "airy"):
            v = DENSITIES[d][k]
            cells.append("/".join(str(v[m]) for m in MODES) if isinstance(v, dict) else str(v))
        lines.append("  %-22s compact %-11s balanced %-11s airy %s" % (k, cells[0], cells[1], cells[2]))
    lines.append("icon libraries (sizes sm/md/lg; stroke at 24px per style):")
    for k, v in ICON_LIBRARIES.items():
        st = ", ".join("%s %s" % (s, C.fmt(x) + "px" if x else "no stroke")
                       for s, x in (v["styles"] or {}).items()) or "ask the designer"
        lines.append("  %-17s %s; %s; %s" % (k, "/".join(map(str, v["sizes"])), st, v["licence"]))
    lines.append("grid gutters (D6, every density): " + "/".join(str(GRID_GUTTERS[m]) for m in MODES))
    lines.append("tone defaults (only for unanswered fields): " + "; ".join(
        "%s %s/%s/%s" % (k, v["corner"], v["control"], v["density"]) for k, v in TONE_DEFAULTS.items()))
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------------------------------------------

def _client01_answers():
    return {"format": C.ANSWERS_FORMAT, "project": {"name": "Client-01", "slug": "client01"},
            "brand": {"colors": [{"name": "Orange", "hex": "#FF6900", "from": "described", "role": "brand",
                                  "confirmed": True}]},
            "shape": {"corner": "round", "control": "pill"}, "density": "balanced",
            "icons": {"library": "custom", "style": "outline", "strokeWidth": 1.5}}


def selftest():
    """Returns (ok, detail): the Client-01 numbers, option scales, every icon library, descriptions and the model."""
    fails, n = [], [0]

    def eq(got, want, what):
        n[0] += 1
        if got != want:
            fails.append("%s: got %r, want %r" % (what, got, want))

    try:
        part = derive(_client01_answers())
    except Exception as e:   # noqa: BLE001
        return False, "derive(Client-01) raised %s: %s" % (type(e).__name__, e)
    byname = {(coll, v["name"]): v for coll in ("primitives", "responsive", "component")
              for v in part["variables"][coll]}

    def val(coll, name, mode="Value"):
        x = byname[(coll, name)]["values"][mode]
        return x["alias"] if C.is_alias(x) else x

    eq([val("responsive", "grid/column-width", m) for m in MODES], [90, 67, 77.5], "Client-01 column widths")
    eq([val("responsive", "grid/container", m) for m in MODES], [1344, 704, 358], "Client-01 containers")
    eq([val("responsive", "col-span/3", m) for m in MODES], [318, 249, 264.5], "col-span/3")
    eq(val("responsive", "col-span/5", "Mobile"), "Responsive:grid/container", "capped span")
    eq(val("responsive", "padding/24", "Mobile"), "Primitives:spacing/20", "ladder 24")
    eq(val("responsive", "scale/min-width", "Tablet"), "Primitives:breakpoint/tablet", "min-width alias")
    eq(val("component", "control/radius"), "Primitives:radius/full", "pill")
    eq(val("component", "icon/stroke-width"), "Primitives:border-width/1-5", "custom 1.5 stroke (D14)")
    eq(sorted(v["name"] for v in part["variables"]["primitives"] if v["name"].startswith("radius/")),
       ["radius/16", "radius/24", "radius/32", "radius/4", "radius/full"], "Client-01 radius steps")
    eq(len(part["variables"]["responsive"]), 61, "Responsive layout count")
    eq(len(part["variables"]["component"]), 24, "Component count (23 + icon/stroke-width)")
    lg = byname[("component", "control/height/lg")]["description"]
    eq("from 358px wide on mobile, always on tablet, and from 1320px wide and 587px tall on desktop" in lg, True,
       "target sentence")
    eq("for example 39.4px at 320px wide and 40px at 1200px wide" in lg, True, "target examples")
    eq(part["gridStyles"][0]["description"], "Bound to grid/columns, grid/margin and grid/gutter. Follows the frame "
       "mode: Desktop 12 columns, margin 48px, gutter 24px · Tablet 8 columns, margin 32px, gutter 24px · Mobile 4 "
       "columns, margin 16px, gutter 16px.", "grid description")
    eq(C.rgba_to_hex(part["gridStyles"][0]["layoutGrids"][0]["color"]), "#FF6900", "tint")
    eq([r["factor"] for r in part["report"]["a11y"]["zoom"]["rows"] if r["zoom"] == 200][:3], [2.769, 2.462, 1.875],
       "zoom")
    rt = {r["from"]: r for r in part["report"]["rootTable"]}
    eq((rt[320]["rootPx"], rt[1200]["rootPx"], rt[5120]["rootPx"], rt[480]["to"]), (13.13, 13.33, 56.89, 767),
       "root table")
    eq(part["report"]["a11y"]["largeText"]["figmaPx"], 32, "large text 32px")
    eq(part["report"]["a11y"]["largeText"]["desktopMinHeightPx"], 480, "large text height")
    eq(part["report"]["a11y"]["lowHeight"]["rootUnderSmallestBandRootBelowHeightPx"], 525, "525px")
    sb = {r["viewport"]: r["lossPercent"] for r in part["report"]["a11y"]["scrollbar"]}
    eq(sb[320], [5.11, 5.79], "scrollbar 320")
    # every density x corner x control x library gives valid, on-scale, lint-clean output
    combos = 0
    for dens in DENSITIES:
        for corner in CORNERS:
            for ctl in CONTROLS:
                for lib in ICON_LIBRARIES:
                    a = _client01_answers()
                    a.update(density=dens, shape={"corner": corner, "control": ctl},
                             icons={"library": lib, "style": None, "strokeWidth": 1.5 if lib == "custom" else None})
                    p = derive(a)
                    combos += 1
                    for coll in ("responsive", "component"):
                        for v in p["variables"][coll]:
                            for x in v["values"].values():
                                if C.is_alias(x) and x["alias"].startswith("Primitives:spacing/"):
                                    if C.segment_px(x["alias"].rsplit("/", 1)[1]) not in SCALE:
                                        fails.append("off-scale alias %s" % x["alias"])
                            errs = C.lint_description(v["description"])
                            if errs:
                                fails.append("%s %s: %s" % (dens, v["name"], errs[0]))
                    for kind, st in [("effect-style", x) for x in p["effectStyles"]] + \
                            [("grid-style", x) for x in p["gridStyles"]]:
                        errs = C.lint_description(st["description"], kind)
                        if errs:
                            fails.append("%s: %s" % (st["name"], errs[0]))
                    if p["report"]["warnings"]:
                        fails.append("%s/%s/%s/%s warnings: %s" % (dens, corner, ctl, lib, p["report"]["warnings"][0]))
    eq(combos, 3 * 3 * 3 * len(ICON_LIBRARIES), "combos")
    # the part validates as a model (with the colour primitive the effect styles bind)
    m = C.empty_model("Client-01", "client01")
    for coll in ("primitives", "responsive", "component"):
        m["collections"][C.ROLES.index(coll)]["variables"] = copy.deepcopy(part["variables"][coll])
    m["collections"][0]["variables"].insert(0, _var("primitives", "color/black-alpha/10", "COLOR", ["EFFECT_COLOR"],
                                                    "Stub.", {"Value": C.hex_to_rgba("#000000", 0.1)}))
    m["effectStyles"], m["gridStyles"] = part["effectStyles"], part["gridStyles"]
    eq(C.validate_model(m, strict=True), [], "model validates")
    for coll in ("primitives", "responsive", "component"):
        eq(C.house_order_problems(coll, part["variables"][coll]), [], "house order " + coll)

    # page margins: the density sets them, the placeholder 48 / 32 / 16 counts as "not answered", an answer wins
    def margins(**layout):
        full, used = C.apply_defaults(dict({"format": C.ANSWERS_FORMAT, "density": "airy"},
                                           **({"layout": layout} if layout else {})))
        got = parameters(full, resolve_options(full, used)[0], collect_overrides(full)[0], used)
        return got["marginSource"], got["margin"]["Desktop"]
    eq(margins(), ("density", 120), "the density's margin")
    eq(margins(pageMargin=dict(C.PAGE_MARGINS)), ("density", 120), "the placeholder margin is no answer")
    eq(margins(pageMargin={"Desktop": 64, "Tablet": 32, "Mobile": 16}), ("answer", 64), "an answered margin")
    small = derive({"format": C.ANSWERS_FORMAT, "density": "compact"})["report"]["a11y"]["linesTr"]
    eq(any("control/height/sm (24px) 18px'e iner" in ln for ln in small), True, "the target-size line")
    return (not fails, "%d checks, %d combinations, %d failed%s" % (
        n[0], combos, len(fails), (": " + "; ".join(fails[:4])) if fails else ""))


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

def _summary(part):
    r = part["report"]
    o = r["options"]
    v = part["variables"]
    lines = ["layout part: %d primitives, %d responsive, %d component, %d effect styles, %d grid style" % (
        len(v["primitives"]), len(v["responsive"]), len(v["component"]), len(part["effectStyles"]),
        len(part["gridStyles"]))]
    lines.append("options: corner %s (%s), control %s (%s), density %s (%s), page margin %s (%s)" % (
        o["corner"]["value"], o["corner"]["source"], o["control"]["value"], o["control"]["source"],
        o["density"]["value"], o["density"]["source"], "/".join(str(o["pageMargin"]["values"][m]) for m in MODES),
        o["pageMargin"]["source"]))
    ic = o["icons"]
    lines.append("icons: %s %s, sizes %s, stroke %s" % (ic["name"], ic["style"], "/".join(map(str, ic["sizes"])),
                                                        (C.fmt(ic["stroke"]) + "px") if ic["stroke"] else "none"))
    t = r["gridTint"]
    lines.append("grid tint: %s at 10%% (%s)" % (t["hex"], t["source"]))
    g = {x["mode"]: x for x in r["rem"]["grid"]}
    lines.append("grid: " + " · ".join("%s %d col, margin %d, gutter %d, column %s, container %s" % (
        m, g[m]["columns"], g[m]["margin"], g[m]["gutter"], C.fmt(g[m]["columnWidth"]), C.fmt(g[m]["container"]))
        for m in MODES))
    applied = sum(1 for x in r["overrides"] if x["status"] == "applied")
    lines.append("overrides: %d applied, %d rejected; warnings: %d" % (applied, len(r["overrides"]) - applied,
                                                                      len(r["warnings"])))
    for w in r["warnings"][:8]:
        lines.append("warning: " + w)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cw_layout.py", description="msay-design layout module: derive the layout "
                                 "part (spacing, grid, radius, borders, Component core, effect and grid styles) from "
                                 "an answers file, print the option tables, or run the selftest.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("derive", help="derive the layout part from a msay-answers/1 file")
    d.add_argument("answers")
    d.add_argument("--color", metavar="PART_OR_HEX", help="grid tint source: a colour part JSON file or #RRGGBB")
    d.add_argument("--out", metavar="FILE", help="write the part as JSON")
    d.add_argument("--verbose", action="store_true", help="print the whole part as JSON")
    sub.add_parser("options", help="print the option tables")
    sub.add_parser("selftest", help="run the module selftest")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "selftest":
            ok, detail = selftest()
            print(("PASS " if ok else "FAIL ") + detail)
            return 0 if ok else 1
        if a.cmd == "options":
            print(_options_text())
            return 0
        ctx = {}
        if a.color:
            ctx["color"] = a.color if _HEX_RE.match(a.color) else C.load_json(a.color)
        part = derive(C.load_answers(a.answers), ctx)
        if a.out:
            C.save_json(a.out, part)
        if a.verbose:
            sys.stdout.write(C.dumps_json(part))
        else:
            print(_summary(part))
            if a.out:
                print("wrote %s" % a.out)
        return 0
    except C.CwError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
