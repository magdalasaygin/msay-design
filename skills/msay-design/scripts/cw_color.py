#!/usr/bin/env python3
"""msay-design colour module: colour science, palette and Theme derivation, contrast.

derive(answers, context=None) returns a Part (BLUEPRINT 3.3) that holds:
  - variables.primitives: the colour primitives only (base, paper and ink, neutral, brand, accent, status, alphas);
  - variables.theme: every Theme colour token, in the Light mode and, with answers.theme.dark, the Dark mode (D15);
  - report: identity table with provenance, ramps, role choices and why, the contrast matrix and pairs per mode,
    placement rules, exemptions, warnings, and failures that need a designer decision.

Everything is pure Python (standard library): sRGB <-> linear <-> OKLab/OKLCH, gamut clipping by chroma at fixed
lightness and hue, WCAG 2.x relative luminance and contrast, naive CMYK -> sRGB (always flagged approximate), and
Tailwind v4's default palette as a data table (22 families x 11 steps, OKLCH, as published in theme.css).

Rules: BLUEPRINT D11, D12, D15, D20-D27 and the colour extraction spec (color.md). Rule IDs in comments point there.

CLI:
  cw_color.py extract-help                                    the identity-document extraction checklist
  cw_color.py convert (--hex H | --rgb R,G,B | --cmyk C,M,Y,K) [--json]
                                                              hex, OKLCH, contrast on white and black, nearest
                                                              Tailwind colour; CMYK is flagged approximate
  cw_color.py ramp --hex H [--snap] [--json]                  the 50-950 ramp and the step the exact colour sits on
  cw_color.py derive ANSWERS [--context F] [--out F] [--json] [--verbose]
                                                              run the colour derivation and print a summary
  cw_color.py selftest
Exit codes: 0 ok, 1 the derivation has failures that need a designer decision, 2 input error.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_common as C  # noqa: E402
from cw_common import CwError  # noqa: E402

# ---------------------------------------------------------------------------------------------------------------
# Colour science (pure Python)
# ---------------------------------------------------------------------------------------------------------------

_HEX_RE = re.compile(r"^#?([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})$")


def _clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def parse_hex(s):
    """'#C8552D', 'c8552d' or '#C52' -> (r, g, b) as 0..1 floats (sRGB, gamma encoded)."""
    m = _HEX_RE.match((s or "").strip())
    if not m:
        raise CwError("not a hex colour: %r (write #RRGGBB)" % (s,))
    t = m.group(1)
    if len(t) == 3:
        t = "".join(ch * 2 for ch in t)
    return tuple(int(t[i:i + 2], 16) / 255 for i in (0, 2, 4))


def to_hex(rgb):
    """(r, g, b) 0..1 -> '#RRGGBB' (upper case; channels clamped, rounded half up)."""
    return "#%02X%02X%02X" % tuple(int(_clamp01(c) * 255 + 0.5) for c in rgb)


def norm_hex(s):
    return to_hex(parse_hex(s))


def srgb_to_linear(c):
    """sRGB transfer function with the 0.04045 threshold (WCAG 2.2 and CSS Color 4; color.md 3.1)."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c):
    c = _clamp01(c)
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _cbrt(x):
    return math.copysign(abs(x) ** (1.0 / 3.0), x)


def linear_to_oklab(r, g, b):
    """Linear sRGB -> OKLab (Bjorn Ottosson's matrices, as used by CSS Color 4 implementations)."""
    l_ = _cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m_ = _cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s_ = _cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


def oklab_to_linear(L, a, b):
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def oklab_to_oklch(L, a, b):
    c = math.hypot(a, b)
    h = math.degrees(math.atan2(b, a)) % 360 if c > 1e-7 else 0.0
    return L, c, h


def oklch_to_oklab(L, c, h):
    return L, c * math.cos(math.radians(h)), c * math.sin(math.radians(h))


def rgb_to_oklab(rgb):
    return linear_to_oklab(*(srgb_to_linear(c) for c in rgb))


def hex_to_oklab(hx):
    return rgb_to_oklab(parse_hex(hx))


def hex_to_oklch(hx):
    return oklab_to_oklch(*hex_to_oklab(hx))


def in_gamut(lin, eps=1e-9):
    return all(-eps <= c <= 1 + eps for c in lin)


def oklch_to_rgb(L, c, h, method="chroma"):
    """OKLCH -> ((r, g, b) 0..1 encoded, chroma actually used).
    method 'clip': clip each linear channel to 0..1 (the conversion that reproduces Tailwind v4's published hex
    values, color.md 5 step 3). method 'chroma': keep L and h and lower the chroma until the colour fits sRGB
    (the gamut clipping of generated ramp steps, D21)."""
    L = _clamp01(L)
    lin = oklab_to_linear(*oklch_to_oklab(L, c, h))
    used = c
    if method == "chroma" and not in_gamut(lin):
        lo, hi = 0.0, c
        for _ in range(48):
            mid = (lo + hi) / 2
            if in_gamut(oklab_to_linear(*oklch_to_oklab(L, mid, h))):
                lo = mid
            else:
                hi = mid
        used = lo
        lin = oklab_to_linear(*oklch_to_oklab(L, lo, h))
    elif method not in ("chroma", "clip"):
        raise CwError("unknown gamut method %r" % method)
    return tuple(linear_to_srgb(x) for x in lin), used


def oklch_to_hex(L, c, h, method="chroma"):
    return to_hex(oklch_to_rgb(L, c, h, method)[0])


def luminance(rgb):
    """WCAG 2.x relative luminance of an encoded sRGB colour (color.md 3.1)."""
    r, g, b = (srgb_to_linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_rgb(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return (hi + 0.05) / (lo + 0.05)


def contrast(hex_a, hex_b):
    """WCAG 2.x contrast ratio of two hex colours (unrounded; verdicts come from this value, color.md 3.5)."""
    return contrast_rgb(parse_hex(hex_a), parse_hex(hex_b))


def composite(fg_rgb, alpha, bg_rgb):
    """alpha x fg + (1 - alpha) x bg per encoded channel: a translucent colour over its background (color.md 3.1)."""
    return tuple(alpha * f + (1 - alpha) * b for f, b in zip(fg_rgb, bg_rgb))


def delta_e(hex_a, hex_b):
    """Euclidean distance in OKLab (deltaE OK)."""
    a, b = hex_to_oklab(hex_a), hex_to_oklab(hex_b)
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def cmyk_to_rgb(c, m, y, k):
    """Naive CMYK (percent) -> sRGB, with no print profile. ALWAYS approximate (D20): a CMYK value has no single
    screen equivalent; the official screen value must come from the brand owner."""
    for v in (c, m, y, k):
        if not 0 <= v <= 100:
            raise CwError("CMYK values are percentages from 0 to 100, got %s" % v)
    return tuple((1 - v / 100) * (1 - k / 100) for v in (c, m, y))


def cmyk_to_hex(c, m, y, k):
    return to_hex(cmyk_to_rgb(c, m, y, k))


def oklch_css(hx):
    """'oklch(70.5% 0.213 47.6)' for a hex colour (for reports)."""
    L, c, h = hex_to_oklch(hx)
    return "oklch(%s%% %s %s)" % (C.fmt(L * 100, 1), C.fmt(c, 3), C.fmt(h, 1) if c > 1e-4 else "0")


# ---------------------------------------------------------------------------------------------------------------
# Tailwind v4 default palette (theme.css): 22 families x 11 steps, OKLCH (L in %, C, h)
# Verified: the hex values of neutral 50-800, orange 500-700 and red 500-600 equal the Client-01 primitives, and 45
# published v4 hex values match (color.md 5, table 5a; test CO-palette).
# ---------------------------------------------------------------------------------------------------------------

TW_STEPS = (50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950)

_TW_RAW = """
red 97.1 .013 17.38|93.6 .032 17.717|88.5 .062 18.334|80.8 .114 19.571|70.4 .191 22.216|63.7 .237 25.331|57.7 .245 27.325|50.5 .213 27.518|44.4 .177 26.899|39.6 .141 25.723|25.8 .092 26.042
orange 98 .016 73.684|95.4 .038 75.164|90.1 .076 70.697|83.7 .128 66.29|75 .183 55.934|70.5 .213 47.604|64.6 .222 41.116|55.3 .195 38.402|47 .157 37.304|40.8 .123 38.172|26.6 .079 36.259
amber 98.7 .022 95.277|96.2 .059 95.617|92.4 .12 95.746|87.9 .169 91.605|82.8 .189 84.429|76.9 .188 70.08|66.6 .179 58.318|55.5 .163 48.998|47.3 .137 46.201|41.4 .112 45.904|27.9 .077 45.635
yellow 98.7 .026 102.212|97.3 .071 103.193|94.5 .129 101.54|90.5 .182 98.111|85.2 .199 91.936|79.5 .184 86.047|68.1 .162 75.834|55.4 .135 66.442|47.6 .114 61.907|42.1 .095 57.708|28.6 .066 53.813
lime 98.6 .031 120.757|96.7 .067 122.328|93.8 .127 124.321|89.7 .196 126.665|84.1 .238 128.85|76.8 .233 130.85|64.8 .2 131.684|53.2 .157 131.589|45.3 .124 130.933|40.5 .101 131.063|27.4 .072 132.109
green 98.2 .018 155.826|96.2 .044 156.743|92.5 .084 155.995|87.1 .15 154.449|79.2 .209 151.711|72.3 .219 149.579|62.7 .194 149.214|52.7 .154 150.069|44.8 .119 151.328|39.3 .095 152.535|26.6 .065 152.934
emerald 97.9 .021 166.113|95 .052 163.051|90.5 .093 164.15|84.5 .143 164.978|76.5 .177 163.223|69.6 .17 162.48|59.6 .145 163.225|50.8 .118 165.612|43.2 .095 166.913|37.8 .077 168.94|26.2 .051 172.552
teal 98.4 .014 180.72|95.3 .051 180.801|91 .096 180.426|85.5 .138 181.071|77.7 .152 181.912|70.4 .14 182.503|60 .118 184.704|51.1 .096 186.391|43.7 .078 188.216|38.6 .063 188.416|27.7 .046 192.524
cyan 98.4 .019 200.873|95.6 .045 203.388|91.7 .08 205.041|86.5 .127 207.078|78.9 .154 211.53|71.5 .143 215.221|60.9 .126 221.723|52 .105 223.128|45 .085 224.283|39.8 .07 227.392|30.2 .056 229.695
sky 97.7 .013 236.62|95.1 .026 236.824|90.1 .058 230.902|82.8 .111 230.318|74.6 .16 232.661|68.5 .169 237.323|58.8 .158 241.966|50 .134 242.749|44.3 .11 240.79|39.1 .09 240.876|29.3 .066 243.157
blue 97 .014 254.604|93.2 .032 255.585|88.2 .059 254.128|80.9 .105 251.813|70.7 .165 254.624|62.3 .214 259.815|54.6 .245 262.881|48.8 .243 264.376|42.4 .199 265.638|37.9 .146 265.522|28.2 .091 267.935
indigo 96.2 .018 272.314|93 .034 272.788|87 .065 274.039|78.5 .115 274.713|67.3 .182 276.935|58.5 .233 277.117|51.1 .262 276.966|45.7 .24 277.023|39.8 .195 277.366|35.9 .144 278.697|25.7 .09 281.288
violet 96.9 .016 293.756|94.3 .029 294.588|89.4 .057 293.283|81.1 .111 293.571|70.2 .183 293.541|60.6 .25 292.717|54.1 .281 293.009|49.1 .27 292.581|43.2 .232 292.759|38 .189 293.745|28.3 .141 291.089
purple 97.7 .014 308.299|94.6 .033 307.174|90.2 .063 306.703|82.7 .119 306.383|71.4 .203 305.504|62.7 .265 303.9|55.8 .288 302.321|49.6 .265 301.924|43.8 .218 303.724|38.1 .176 304.987|29.1 .149 302.717
fuchsia 97.7 .017 320.058|95.2 .037 318.852|90.3 .076 319.62|83.3 .145 321.434|74 .238 322.16|66.7 .295 322.15|59.1 .293 322.896|51.8 .253 323.949|45.2 .211 324.591|40.1 .17 325.612|29.3 .136 325.661
pink 97.1 .014 343.198|94.8 .028 342.258|89.9 .061 343.231|82.3 .12 346.018|71.8 .202 349.761|65.6 .241 354.308|59.2 .249 .584|52.5 .223 3.958|45.9 .187 3.815|40.8 .153 2.432|28.4 .109 3.907
rose 96.9 .015 12.422|94.1 .03 12.58|89.2 .058 10.001|81 .117 11.638|71.2 .194 13.428|64.5 .246 16.439|58.6 .253 17.585|51.4 .222 16.935|45.5 .188 13.697|41 .159 10.272|27.1 .105 12.094
slate 98.4 .003 247.858|96.8 .007 247.896|92.9 .013 255.508|86.9 .022 252.894|70.4 .04 256.788|55.4 .046 257.417|44.6 .043 257.281|37.2 .044 257.287|27.9 .041 260.031|20.8 .042 265.755|12.9 .042 264.695
gray 98.5 .002 247.839|96.7 .003 264.542|92.8 .006 264.531|87.2 .01 258.338|70.7 .022 261.325|55.1 .027 264.364|44.6 .03 256.802|37.3 .034 259.733|27.8 .033 256.848|21 .034 264.665|13 .028 261.692
zinc 98.5 0 0|96.7 .001 286.375|92 .004 286.32|87.1 .006 286.286|70.5 .015 286.067|55.2 .016 285.938|44.2 .017 285.786|37 .013 285.805|27.4 .006 286.033|21 .006 285.885|14.1 .005 285.823
neutral 98.5 0 0|97 0 0|92.2 0 0|87 0 0|70.8 0 0|55.6 0 0|43.9 0 0|37.1 0 0|26.9 0 0|20.5 0 0|14.5 0 0
stone 98.5 .001 106.423|97 .001 106.424|92.3 .003 48.717|86.9 .005 56.366|70.9 .01 56.259|55.3 .013 58.071|44.4 .011 73.639|37.4 .01 67.558|26.8 .007 34.298|21.6 .006 56.043|14.7 .004 49.25
"""


def _parse_tw(raw):
    out = {}
    for line in raw.strip().split("\n"):
        fam, rest = line.split(" ", 1)
        vals = [tuple(float(x) for x in cell.split()) for cell in rest.split("|")]
        if len(vals) != len(TW_STEPS):
            raise CwError("Tailwind table: %s has %d steps" % (fam, len(vals)))
        out[fam] = {s: (v[0] / 100, v[1], v[2]) for s, v in zip(TW_STEPS, vals)}
    return out


TAILWIND_V4 = _parse_tw(_TW_RAW)
CHROMATIC = ("red", "orange", "amber", "yellow", "lime", "green", "emerald", "teal", "cyan", "sky", "blue", "indigo",
             "violet", "purple", "fuchsia", "pink", "rose")
GREYS = ("slate", "gray", "zinc", "neutral", "stone")
_TW_HEX = {}


def tw_oklch(family, step):
    return TAILWIND_V4[family][step]


def tw_hex(family, step):
    """The published sRGB hex of a Tailwind v4 colour (OKLCH -> linear sRGB -> clip each channel -> 8-bit)."""
    key = (family, step)
    if key not in _TW_HEX:
        _TW_HEX[key] = oklch_to_hex(*TAILWIND_V4[family][step], method="clip")
    return _TW_HEX[key]


def nearest_tailwind(hx, families=None):
    """{'family', 'step', 'hex', 'deltaE'}: the Tailwind v4 colour nearest in OKLab."""
    hx = norm_hex(hx)
    best = None
    for f in families or TAILWIND_V4:
        for s in TW_STEPS:
            d = delta_e(hx, tw_hex(f, s))
            if best is None or d < best["deltaE"] - 1e-12:
                best = {"family": f, "step": s, "hex": tw_hex(f, s), "deltaE": d}
    return best


def tailwind_match(hx, exclude=("neutral",)):
    """(family, step) when hx is exactly (8-bit) a Tailwind v4 colour, else None. neutral is reserved (D22)."""
    hx = norm_hex(hx)
    for f in TAILWIND_V4:
        if f in exclude:
            continue
        for s in TW_STEPS:
            if tw_hex(f, s) == hx:
                return f, s
    return None


# ---------------------------------------------------------------------------------------------------------------
# Family names and ramps (D21, D22; color.md 7 steps 1-2)
# ---------------------------------------------------------------------------------------------------------------

ACHROMATIC_CHROMA = 0.03     # below this OKLCH chroma a colour is named among the grey families (its hue is noise)
STATUS_FAMILY = {"danger": "red", "success": "green", "warning": "amber", "info": "sky"}   # D24
STATUS_WORD = {"danger": "error", "success": "success", "warning": "warning", "info": "information"}
SHARE_PERCENT = {"rare": 10, "moderate": 30, "dominant": 60}   # accentShare -> "keep to roughly N% of a view" (PC-5)


def nearest_step_by_lightness(family, L):
    return min(TW_STEPS, key=lambda s: (abs(TAILWIND_V4[family][s][0] - L), s))


def hue_distance(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def family_ranking(hx):
    """Tailwind family names, nearest first (D21). A chromatic colour is ranked by OKLCH hue against each family's
    hue at the step nearest in lightness (Tailwind's hue drifts along a family, color.md 5). An achromatic colour
    (chroma below 0.03) is ranked among the grey families by OKLab distance. 'neutral' is never offered: the
    neutral family is always the neutral ramp (D22)."""
    L, c, h = hex_to_oklch(hx)
    if c < ACHROMATIC_CHROMA:
        lab = hex_to_oklab(hx)

        def dist(f):
            tl = oklch_to_oklab(*TAILWIND_V4[f][nearest_step_by_lightness(f, L)])
            return math.sqrt(sum((x - y) ** 2 for x, y in zip(lab, tl)))
        greys = [f for f in GREYS if f != "neutral"]
        return sorted(greys, key=lambda f: (dist(f), greys.index(f))) + list(CHROMATIC)
    return sorted(CHROMATIC, key=lambda f: (hue_distance(h, TAILWIND_V4[f][nearest_step_by_lightness(f, L)][2]),
                                           CHROMATIC.index(f))) + [f for f in GREYS if f != "neutral"]


def colour_word(hx):
    """The plain colour word used in descriptions: the family name for a chromatic colour (orange, blue), a grey
    word for an achromatic one."""
    L, c, h = hex_to_oklch(hx)
    if c >= ACHROMATIC_CHROMA:
        return family_ranking(hx)[0]
    if L < 0.3:
        return "near-black"
    if L < 0.5:
        return "dark grey"
    if L < 0.8:
        return "grey"
    return "light grey"


def _ramp(key, family, kind, hexes, anchor=None, exact=None, note="", tint=None, clipped=(), source=None):
    return {"key": key, "family": family, "kind": kind, "hex": dict(hexes), "anchor": anchor, "exactHex": exact,
            "note": note, "tint": tint, "clipped": list(clipped), "source": source}


def tailwind_ramp(key, family, anchor=None, note=""):
    return _ramp(key, family, "tailwind", {s: tw_hex(family, s) for s in TW_STEPS}, anchor=anchor,
                 exact=tw_hex(family, anchor) if anchor else None, note=note or "Tailwind v4 %s." % family)


def generated_ramp(key, hx, family):
    """A 50-950 ramp that holds hx exactly on the step of `family` with the nearest Tailwind lightness. Every other
    step takes Tailwind's lightness for its index, the colour's own hue and a chroma curve scaled to the colour, and
    is clipped into sRGB by lowering the chroma (D21)."""
    hx = norm_hex(hx)
    L0, c0, h0 = hex_to_oklch(hx)
    tw = TAILWIND_V4[family]
    anchor = nearest_step_by_lightness(family, L0)
    ca = tw[anchor][1]
    hexes, clipped = {}, []
    for s in TW_STEPS:
        if s == anchor:
            hexes[s] = hx
            continue
        want = c0 * tw[s][1] / ca if ca > 1e-4 else c0
        rgb, used = oklch_to_rgb(tw[s][0], want, h0, "chroma")
        if used < want - 1e-4:
            clipped.append(s)
        hexes[s] = to_hex(rgb)
    note = ("Generated around %s on step %d: Tailwind %s lightness per step, hue %s, chroma scaled from Tailwind %s "
            "and clipped into sRGB." % (hx, anchor, family, C.fmt(h0, 1), family))
    return _ramp(key, family, "generated", hexes, anchor=anchor, exact=hx, note=note, clipped=clipped)


def brand_ramp(key, colour, taken):
    """The ramp of an identity colour (brand or accent). taken = {family: ramp} already claimed.
    - exact Tailwind v4 colour: that Tailwind family;
    - from 'described' or 'picked' with exact false: snapped to the nearest Tailwind v4 colour (D20; Client-01 case);
    - otherwise the exact hex, in a generated ramp (D21). If the nearest family is taken, the next nearest free hue
      name is used (D21)."""
    hx = norm_hex(colour["hex"])
    snap = colour.get("exact") is False and colour.get("from") in ("described", "picked")
    info = {"given": hx, "snapped": None}
    match = tailwind_match(hx)
    if snap and not match:
        nt = nearest_tailwind(hx, [f for f in TAILWIND_V4 if f != "neutral"])
        info["snapped"] = {"family": nt["family"], "step": nt["step"], "hex": nt["hex"],
                           "deltaE": round(nt["deltaE"], 4)}
        match = (nt["family"], nt["step"])
    if match:
        fam, step = match
        other = taken.get(fam)
        if other is None or other["kind"] == "tailwind":
            r = tailwind_ramp(key, fam, anchor=step)
            r["source"] = info
            return r
        # the family name is taken by a generated ramp: keep the exact value in a generated ramp under a free name
    for fam in family_ranking(hx):
        if fam not in taken:
            r = generated_ramp(key, hx, fam)
            r["source"] = info
            return r
    raise CwError("no free colour family name for %s" % hx)


def status_ramp(status, taken):
    """Tailwind family of a status (D24). When the brand or accent took the name with a generated ramp, the status
    takes the next nearest free Tailwind family by hue (D21 collision rule)."""
    want = STATUS_FAMILY[status]
    other = taken.get(want)
    if other is None or other["kind"] == "tailwind":
        return tailwind_ramp(status, want, note="Tailwind v4 %s, status %s." % (want, status))
    for fam in family_ranking(tw_hex(want, 500)):
        if fam not in taken and fam in CHROMATIC:
            return tailwind_ramp(status, fam, note="Tailwind v4 %s for status %s (%s is taken)." % (fam, status, want))
    raise CwError("no free family for status %s" % status)


BRAND_TINT_MIN_CHROMA = 0.02   # below this the brand colour has no hue to give to the greys


def neutral_ramp(neutral, paper_hex, ink_hex, brand_hex):
    """The neutral ramp, always named neutral (D22).
    - Tailwind v4 neutral when the page and ink are white and black and neutral is pure or auto (Client-01).
    - brand (the agency default since 2026-12-07): the chroma of Tailwind gray per step, at the hue of the brand
      colour, so the greys belong to the brand. A brand colour without a hue (black, white, grey; chroma under
      0.02) cannot tint: the ramp is then built as auto.
    - warm / cool: Tailwind stone / slate chroma per step, at the hue of the ink, else the paper, else the brand
      when that hue has the asked temperature, else stone's / slate's own hue (D22).
    - pure / auto with an identity paper or ink: tinted from the paper at the light end to the ink at the dark end
      (OKLab blend by lightness), chroma capped low (pure 0.02, auto 0.04). (Deviation, see color.md: D22 names
      one hue source; with both a paper and an ink the blend keeps the light surfaces on the paper's tint and the
      dark greys on the ink's.)
    With a non-white paper, every step's lightness is Tailwind neutral's scaled by the paper's lightness, so the
    steps keep Client-01's contrast relationships to the page."""
    paper = norm_hex(paper_hex) if paper_hex else None
    ink = norm_hex(ink_hex) if ink_hex else None
    white_paper = paper in (None, "#FFFFFF")
    black_ink = ink in (None, "#000000")
    tw = TAILWIND_V4["neutral"]
    if neutral == "brand" and not (brand_hex and hex_to_oklch(brand_hex)[1] >= BRAND_TINT_MIN_CHROMA):
        neutral = "auto"
    if neutral in ("pure", "auto") and white_paper and black_ink:
        return tailwind_ramp("neutral", "neutral", note="Tailwind v4 neutral (chroma 0).")
    top = hex_to_oklab(paper)[0] if not white_paper else 1.0
    hexes, clipped = {}, []
    if neutral == "brand":
        hue = hex_to_oklch(brand_hex)[2]
        for s in TW_STEPS:
            rgb, used = oklch_to_rgb(tw[s][0] * top, TAILWIND_V4["gray"][s][1], hue, "chroma")
            hexes[s] = to_hex(rgb)
        tint = "Brand-tinted neutral: a low chroma per step (0.002 to 0.034) at the hue of the brand colour."
        note = tint + (" Lightness: Tailwind neutral scaled to color/paper." if top < 1 else
                       " Lightness: Tailwind neutral.")
        return _ramp("neutral", "neutral", "tinted", hexes, note=note, tint=tint)
    if neutral in ("warm", "cool"):
        curve = "stone" if neutral == "warm" else "slate"
        src_name, hue = None, None
        for name, hx in (("color/ink", None if black_ink else ink), ("color/paper", None if white_paper else paper),
                         ("the brand colour", brand_hex)):
            if not hx:
                continue
            L, c, h = hex_to_oklch(hx)
            fits = (h <= 110 or h >= 330) if neutral == "warm" else (180 <= h <= 300)
            if c >= 0.01 and fits:
                src_name, hue = name, h
                break
        for s in TW_STEPS:
            h = hue if hue is not None else TAILWIND_V4[curve][s][2]
            rgb, used = oklch_to_rgb(tw[s][0] * top, TAILWIND_V4[curve][s][1], h, "chroma")
            hexes[s] = to_hex(rgb)
        tint = ("%s neutral: the chroma of Tailwind %s, tinted toward %s." % (neutral.capitalize(), curve, src_name)
                if src_name else "%s neutral: the chroma and hue of Tailwind %s." % (neutral.capitalize(), curve))
        note = tint + (" Lightness: Tailwind neutral scaled to color/paper." if top < 1 else
                       " Lightness: Tailwind neutral.")
        return _ramp("neutral", "neutral", "tinted", hexes, note=note, tint=tint)
    cap = 0.02 if neutral == "pure" else 0.04
    p_lab = hex_to_oklab(paper) if not white_paper else (1.0, 0.0, 0.0)
    k_lab = hex_to_oklab(ink) if not black_ink else (0.0, 0.0, 0.0)
    for s in TW_STEPS:
        L = tw[s][0] * top
        if L >= p_lab[0]:
            a, b = p_lab[1], p_lab[2]
        elif L <= k_lab[0]:
            f = L / k_lab[0] if k_lab[0] > 0 else 0.0
            a, b = k_lab[1] * f, k_lab[2] * f
        else:
            t = (p_lab[0] - L) / (p_lab[0] - k_lab[0])
            a, b = p_lab[1] + t * (k_lab[1] - p_lab[1]), p_lab[2] + t * (k_lab[2] - p_lab[2])
        c = math.hypot(a, b)
        if c > cap:
            a, b = a * cap / c, b * cap / c
        L_, c_, h_ = oklab_to_oklch(L, a, b)
        rgb, used = oklch_to_rgb(L_, c_, h_, "chroma")
        if used < c_ - 1e-4:
            clipped.append(s)
        hexes[s] = to_hex(rgb)
    if not white_paper and not black_ink:
        tint = "Neutral tinted from color/paper at the light end to color/ink at the dark end."
    elif not black_ink:
        tint = "Neutral tinted toward color/ink."
    else:
        tint = "Neutral tinted toward color/paper."
    note = tint + " Chroma capped at %s. Lightness: Tailwind neutral%s." % (
        C.fmt(cap), " scaled to color/paper" if top < 1 else "")
    return _ramp("neutral", "neutral", "tinted", hexes, note=note, tint=tint, clipped=clipped)


# ---------------------------------------------------------------------------------------------------------------
# Thresholds and calibration (D11; color.md 3.2, 5 step 8)
# ---------------------------------------------------------------------------------------------------------------

def thresholds(target="AA"):
    """WCAG 2.2: AA text 4.5, large 3; AAA text 7, large 4.5. Non-text (icons, field edges, state borders, the
    focus ring) is 3 at either target (1.4.11 has no AAA level)."""
    if target == "AAA":
        return {"text": 7.0, "large": 4.5, "ui": 3.0, "target": "AAA"}
    return {"text": 4.5, "large": 3.0, "ui": 3.0, "target": "AA"}


# Neutral role steps are chosen by contrast against the page, in this order, each after the previous one. The
# minimums are calibrated so that Tailwind neutral on white reproduces the Client-01 role map exactly (color.md 5
# step 8): subtle 50 (1.04), muted 100 (1.09), line 200 (1.26), decorative 300 (1.48), disabled 400 (2.58).
NEUTRAL_STEP_MIN = (("subtle", 1.03), ("muted", 1.08), ("line", 1.2), ("deco", 1.4), ("disabled", 2.2))
# Hover and pressed fills step away from the rest fill by contrast: from a light rest 1.08 / 1.2 (Client-01 white ->
# neutral/100 -> 200), from a dark rest 1.3 / 1.8 (Client-01 black pill -> neutral/800 -> 700) (color.md 5 step 7).
STATE_MIN = {"light": (1.08, 1.2), "dark": (1.3, 1.8)}
SELECTION_MIN = 1.5      # a selection highlight must stand off every surface it can sit on (equal-colour check, L-6)
LINK_HOVER_MIN = 1.2     # brand links: the hover step must differ from the link colour by at least this
INK_HOVER_MIN = 1.5      # ink links: below this the strong brand step cannot mark the hover (a near-black brand)
EQUAL_MAX = 1.005        # below this two colours count as equal: "1.00:1" (color.md 10 #12)
MID_LUMINANCE = 0.18     # above: a light colour (its states step darker); below: a dark one
PAGE_SURFACES = ("surface/page", "surface/subtle", "surface/muted", "surface/raised")
CLIENT01_LADDER = (12, 14, 16, 18, 20, 24, 28, 32, 36, 40, 44, 48, 56, 64, 80, 96, 128, 192)   # type.md 509


def large_text(answers, context=None):
    """The large-text threshold in Figma px (color.md 3.3; layout.md derived thresholds):
    min_scale = min over bands of min-width / reference-width; S_L = the smallest type size with S_L x min_scale
    >= 24; desktop height condition = 24 x safe-height / S_L. Client-01: 0.8205, 32px, 480px."""
    ctx = context or {}
    refw = dict(C.REFERENCE_WIDTHS)
    refw.update(((answers.get("layout") or {}).get("referenceWidths")) or {})
    scales = {b: C.SCALING_RANGES[b][0] / float(refw[b]) for b in C.BAND_MODES}
    min_scale = min(scales.values())
    ladder, source = _type_sizes(answers, ctx)
    assumed = not ladder
    if assumed:
        ladder, source = [float(x) for x in CLIENT01_LADDER], "Client-01 ladder (assumed)"
    size = next((s for s in ladder if s * min_scale >= 24 - 1e-9), ladder[-1])
    bold = next((s for s in ladder if s * min_scale >= 18.6667 - 1e-9), ladder[-1])   # 14pt bold as rendered
    vh = 24 * C.SAFE_HEIGHTS["Desktop"] / size
    return {"sizePx": size, "minScale": round(min_scale, 4), "renderedAtFloorPx": round(size * min_scale, 2),
            "desktopMinHeightPx": int(math.ceil(vh - 1e-9)), "boldSizePx": bold, "ladder": ladder,
            "assumedLadder": assumed, "ladderSource": source}


def _type_sizes(answers, ctx):
    """(sorted type sizes in design px, source): context typeSizes or fontSizes, else the font-size primitives of a
    type Part in context['type'], else those of cw_type.derive(answers) (imported lazily; any failure falls back to
    the Client-01 ladder, flagged as assumed). The threshold must match cw_check COL-11, which reads the model."""
    for key in ("typeSizes", "fontSizes"):
        if ctx.get(key):
            return sorted(set(float(v) for v in ctx[key])), "context." + key
    part = ctx.get("type")
    if part is None:
        try:
            import cw_type  # noqa: WPS433  lazy: the colour module works without the type module
            part = cw_type.derive(answers, {"inspect": False})
        except Exception:   # noqa: BLE001  a failing type module must not stop the colour part
            return [], None
    try:
        sizes = sorted({float(v["values"]["Value"]) for v in part["variables"]["primitives"]
                        if v["name"].startswith("font-size/") and not C.is_alias(v["values"]["Value"])})
    except (KeyError, TypeError, ValueError):
        sizes = []
    return sizes, "cw_type" if sizes else None


# ---------------------------------------------------------------------------------------------------------------
# Palette: every candidate primitive with its colour
# ---------------------------------------------------------------------------------------------------------------

class Palette:
    """Primitive name -> (r, g, b, a) floats. Translucent entries are composited over their background."""

    def __init__(self):
        self.rgba = {}
        self.order = []

    def add(self, name, hx, alpha=1.0):
        if name not in self.rgba:
            self.order.append(name)
        self.rgba[name] = parse_hex(hx) + (float(alpha),)

    def hex(self, name):
        return to_hex(self.rgba[name][:3])

    def alpha(self, name):
        return self.rgba[name][3]

    def rgb_over(self, name, bg_name=None):
        r, g, b, a = self.rgba[name]
        if a >= 1 or bg_name is None:
            return (r, g, b)
        return composite((r, g, b), a, self.rgb_over(bg_name))

    def lum(self, name):
        return luminance(self.rgba[name][:3])

    def ratio(self, fg, bg, page=None):
        """Contrast of fg over bg; a translucent bg is first composited over page (the ghost button case)."""
        bg_rgb = self.rgb_over(bg, page) if self.rgba[bg][3] < 1 and page else self.rgba[bg][:3]
        r, g, b, a = self.rgba[fg]
        fg_rgb = composite((r, g, b), a, bg_rgb) if a < 1 else (r, g, b)
        return contrast_rgb(fg_rgb, bg_rgb)


def _prim(family, step):
    return "color/%s/%s" % (family, step)


# ---------------------------------------------------------------------------------------------------------------
# Theme token set and the fixed per-token data (D12, D23, D24; color.md F-THEME-1..3, F-SCOPE-3, 2.5)
# ---------------------------------------------------------------------------------------------------------------

def theme_names(has_accent=False, full_status=False):
    """Theme token names in house order (cw_common.HOUSE_ORDER['theme'])."""
    st = list(C.STATUS_ALL) if full_status else []
    out = ["surface/" + n for n in ["page", "subtle", "muted", "raised", "inverse", "brand"]
           + (["accent"] if has_accent else []) + [s + "-subtle" for s in st]]
    out += ["text/" + n for n in ["primary", "secondary", "tertiary", "placeholder", "disabled", "inverse", "brand",
                                  "brand-strong", "on-brand"]
            + (["accent", "accent-strong", "on-accent"] if has_accent else []) + ["link", "link-hover", "danger"]
            + [s for s in st if s != "danger"]]
    out += ["border/" + n for n in ["subtle", "default", "contrast", "brand"] + (["accent"] if has_accent else []) + st]
    out += ["icon/" + n for n in ["primary", "secondary", "brand", "on-brand"]
            + (["accent", "on-accent"] if has_accent else []) + st]
    out += ["action/primary/" + p for p in ("bg", "bg-hover", "bg-pressed", "fg")]
    out += ["action/secondary/" + p for p in ("bg", "bg-hover", "bg-pressed", "fg", "border", "border-hover")]
    out += ["action/ghost/" + p for p in ("bg", "bg-hover", "bg-pressed", "fg")]
    out += ["action/disabled/" + p for p in ("bg", "fg", "border")]
    out += ["field/" + p for p in ("bg", "bg-hover", "bg-disabled", "border", "border-hover", "border-focus",
                                   "border-error", "border-disabled")]
    out += ["focus/ring", "overlay/scrim", "overlay/hairline", "selection/bg", "selection/fg"]
    return out


FILL = ["FRAME_FILL", "SHAPE_FILL"]


def theme_scopes(name):
    """F-SCOPE-3, exactly the Client-01 set; new status and accent tokens follow their group's pattern."""
    g, rest = name.split("/", 1)
    if g == "surface":
        return list(FILL)
    if g == "text":
        return ["SHAPE_FILL", "TEXT_FILL", "STROKE_COLOR"] if rest in ("link", "link-hover") else ["TEXT_FILL"]
    if g == "border":
        return FILL + ["STROKE_COLOR"] if rest in ("subtle", "default", "contrast") else ["STROKE_COLOR"]
    if g == "icon":
        return ["SHAPE_FILL", "STROKE_COLOR"]
    if g == "action":
        last = rest.split("/")[-1]
        if last.startswith("bg"):
            return list(FILL)
        if last == "fg":
            return ["SHAPE_FILL", "TEXT_FILL", "STROKE_COLOR"]
        return ["STROKE_COLOR"]
    if g == "field":
        return list(FILL) if rest.startswith("bg") else ["STROKE_COLOR"]
    if name == "focus/ring":
        return ["STROKE_COLOR"]        # not EFFECT_COLOR: the ring is a stroke everywhere (AUD1-OPS V004, L-16)
    if name == "overlay/scrim":
        return list(FILL)
    if name == "overlay/hairline":
        return FILL + ["STROKE_COLOR"]
    if name == "selection/bg":
        return list(FILL)
    if name == "selection/fg":
        return ["TEXT_FILL"]
    raise CwError("no scope rule for Theme:%s" % name)


def theme_hint(name):
    """The Tailwind hint of a Theme token, state variant included (color.md 2.5 'Hint'; AUD1-CHK L2 #5)."""
    g, rest = name.split("/", 1)
    css = C.css_var_name("theme", name)
    if g == "surface":
        return "bg-" + rest
    if g == "text":
        return {"placeholder": "placeholder:text-placeholder", "link-hover": "hover:text-link-hover"}.get(
            rest, "text-" + rest)
    if g == "border":
        return "border-" + rest
    if g == "icon":
        return "text-icon-" + rest              # icons draw with the current colour
    key = css[len("--color-"):]
    if g == "action":
        variant, part = rest.split("/")
        if variant == "disabled":
            return {"bg": "disabled:bg-", "fg": "disabled:text-", "border": "disabled:border-"}[part] + key
        return {"bg": "bg-", "bg-hover": "hover:bg-", "bg-pressed": "active:bg-", "fg": "text-", "border": "border-",
                "border-hover": "hover:border-"}[part] + key
    if g == "field":
        return {"bg": "bg-", "bg-hover": "hover:bg-", "bg-disabled": "disabled:bg-", "border": "border-",
                "border-hover": "hover:border-", "border-focus": "focus:border-",
                "border-error": "aria-invalid:border-", "border-disabled": "disabled:border-"}[rest] + key
    if name == "focus/ring":
        return "focus-visible:outline-" + key
    if name == "overlay/scrim":
        return "bg-" + key
    if name == "overlay/hairline":
        return "border-" + key
    if name == "selection/bg":
        return "selection:bg-" + key
    if name == "selection/fg":
        return "selection:text-" + key
    raise CwError("no hint rule for Theme:%s" % name)


# ---------------------------------------------------------------------------------------------------------------
# Derivation context
# ---------------------------------------------------------------------------------------------------------------

class _Ctx:
    pass


def _bw(pal, bg):
    """black or white, whichever contrasts more with bg (the on-colour rule, PC-9, D23)."""
    rb, rw = pal.ratio("color/black", bg), pal.ratio("color/white", bg)
    return ("color/black", rb) if rb >= rw else ("color/white", rw)


def _first(cands, pred):
    for i, c in enumerate(cands):
        if pred(c):
            return i, c
    return None, None


def _build(answers, context):
    """Everything derive() needs: answers settings, ramps, palette and the large-text threshold."""
    x = _Ctx()
    x.a = answers
    x.T = thresholds(answers["contrast"]["target"])
    x.dark = bool(answers["theme"]["dark"])
    x.modes = list(C.THEME_MODES_DARK if x.dark else C.THEME_MODES_LIGHT)
    x.full = answers["status"]["set"] == "full"
    x.statuses = list(C.STATUS_ALL) if x.full else ["danger"]
    x.large = large_text(answers, context)
    ctx = context or {}
    ring = ctx.get("focusRing") or {}
    x.ring_w, x.ring_o = ring.get("widthPx", 2), ring.get("offsetPx", 2)
    x.shadow_styles = ctx.get("shadowStyles", 2)
    x.control = ctx.get("controlShape") or answers["shape"]["control"]
    x.warnings, x.failures, x.choices = [], [], []
    roles = C.colors_by_role(answers)
    x.roles = roles
    pal = Palette()
    x.pal = pal
    pal.add("color/white", "#FFFFFF")
    pal.add("color/black", "#000000")
    paper = roles["paper"]["hex"] if roles["paper"] else None
    ink = roles["ink"]["hex"] if roles["ink"] else None
    paper = norm_hex(paper) if paper else None
    ink = norm_hex(ink) if ink else None
    x.paper_hex = paper if paper not in (None, "#FFFFFF") else None
    x.ink_hex = ink if ink not in (None, "#000000") else None
    if x.paper_hex:
        pal.add("color/paper", x.paper_hex)
    if x.ink_hex:
        pal.add("color/ink", x.ink_hex)
    pal.add("color/transparent", "#FFFFFF", 0.0)
    x.page = "color/paper" if x.paper_hex else "color/white"
    x.ink = "color/ink" if x.ink_hex else "color/black"
    x.light_on_ink = x.page                    # text on the ink: the paper when there is one, else white
    brand_c = roles["brand"]
    x.brand_hex = norm_hex(brand_c["hex"]) if brand_c and brand_c.get("hex") else None
    # ramps, in the house emission order: neutral, brand, accent, statuses (HOUSE_ORDER primitives color/*)
    x.ramps = {}
    taken = {"neutral": None}
    x.ramps["neutral"] = neutral_ramp(answers["neutral"], x.paper_hex, x.ink_hex, x.brand_hex)
    taken["neutral"] = x.ramps["neutral"]
    if brand_c and brand_c.get("hex"):
        x.ramps["brand"] = brand_ramp("brand", brand_c, taken)
        taken[x.ramps["brand"]["family"]] = x.ramps["brand"]
    acc = roles["accent"]
    if acc and acc.get("hex"):
        r = brand_ramp("accent", acc, taken)
        x.ramps["accent"] = r
        taken[r["family"]] = taken.get(r["family"]) or r
    for s in x.statuses:
        r = status_ramp(s, taken)
        x.ramps[s] = r
        taken.setdefault(r["family"], r)
    for key, r in x.ramps.items():
        for s in TW_STEPS:
            pal.add(_prim(r["family"], s), r["hex"][s])
    pal.add("color/black-alpha/10", "#000000", 0.1)       # D27 house constants
    pal.add("color/black-alpha/40", "#000000", 0.4)
    x.ovr_prim, x.ovr_theme, x.ovr_records = _collect_overrides(answers)
    _apply_primitive_overrides(x)
    x.neutral = [_prim("neutral", s) for s in TW_STEPS]
    x.has_accent = "accent" in x.ramps
    if not x.brand_hex:
        x.warnings.append(_msg("no-brand", "No brand colour was given: the brand roles use the ink colour until "
                                           "the designer names one (D20).",
                               "Marka rengi verilmedi; siz bir renk seçene kadar marka rolleri mürekkep (ink) "
                               "rengini kullanıyor."))
    return x


def _msg(code, text, tr, **extra):
    m = {"code": code, "text": text, "tr": tr}
    m.update(extra)
    return m


# ---------------------------------------------------------------------------------------------------------------
# Role assignment per Theme mode (color.md 5 steps 5-8, 7 steps 3-6; D22-D25; D15 for Dark)
# ---------------------------------------------------------------------------------------------------------------

def _ramp_prims(x, key):
    r = x.ramps.get(key)
    return [_prim(r["family"], s) for s in TW_STEPS] if r else []


def _anchor_prim(x, key):
    r = x.ramps[key]
    return _prim(r["family"], r["anchor"])


def _assign_mode(x, mode):
    """{token: primitive} for one Theme mode, plus the choices with their reasons and the open problems."""
    pal, T = x.pal, x.T
    light = mode == "Light"
    A, why, probs, confirms = {}, {}, [], []

    def r(a, b):
        return pal.ratio(a, b)

    def note(role, prim, reason):
        why[role] = (prim, reason)

    N = list(x.neutral)
    if light:
        P, K, W = x.page, x.ink, x.light_on_ink
        order = N                                            # page side first: light -> dark
    else:
        P, K, W = N[-1], x.light_on_ink, x.ink               # D15: dark surfaces from the dark end of the neutral
        order = list(reversed(N))[1:]                        # ramp; search from the page side: dark -> light
    away = (lambda n: pal.lum(n) < pal.lum(P)) if light else (lambda n: pal.lum(n) > pal.lum(P))
    # --- neutral roles by contrast with the page, each after the previous (calibrated to Client-01) ---
    picks, start = {}, 0
    for role, need in NEUTRAL_STEP_MIN:
        i, c = _first(order[start:], lambda n: away(n) and r(n, P) >= need)
        if c is None:
            probs.append(_msg("neutral-step", "%s: no neutral step reaches %s:1 against surface/page" % (role, need),
                              "Nötr rampada %s rolü için yeterli adım yok." % role))
            i, c = len(order[start:]) - 1, order[-1]
        picks[role] = c
        note(role, c, "first neutral step from the page with %s:1 or more against surface/page (%s:1)"
             % (need, C.fmt(r(c, P), 2)))
        start += i + 1
    sub, mut = picks["subtle"], picks["muted"]
    i, ter = _first(order[start:], lambda n: r(n, P) >= T["text"] and r(n, sub) >= T["text"])
    if ter is None:
        probs.append(_msg("neutral-text", "no neutral step reaches %s:1 on surface/page and subtle" % T["text"],
                          "Nötr rampada sayfa ve subtle üzerinde %s:1 sağlayan adım yok." % C.fmt(T["text"])))
        i, ter = len(order[start:]) - 1, order[-1]
    note("tertiary", ter, "first step after disabled with %s:1 on surface/page and surface/subtle" % C.fmt(T["text"]))
    start += i + 1
    j, sec = _first(order[start:], lambda n: all(r(n, s) >= T["text"] for s in (P, sub, mut)))
    if sec is None:
        probs.append(_msg("neutral-text", "no neutral step reaches %s:1 on every page surface" % T["text"],
                          "Nötr rampada tüm sayfa yüzeylerinde %s:1 sağlayan adım yok." % C.fmt(T["text"])))
        sec = order[-1]
    note("secondary", sec, "first step after tertiary with %s:1 on surface/page, subtle and muted" % C.fmt(T["text"]))
    line, deco, dis = picks["line"], picks["deco"], picks["disabled"]
    for t, p in (("surface/page", P), ("surface/subtle", sub), ("surface/muted", mut), ("surface/raised", P),
                 ("surface/inverse", K), ("text/primary", K), ("text/secondary", sec), ("text/tertiary", ter),
                 ("text/placeholder", ter), ("text/disabled", dis), ("text/inverse", W), ("border/subtle", mut),
                 ("border/default", line), ("border/contrast", K), ("icon/primary", K), ("icon/secondary", ter)):
        A[t] = p
    # --- brand roles: base, the first step >= 3:1 and the first step >= the text minimum on the page surfaces ---
    surf = (P, sub, mut)
    if "brand" in x.ramps:
        B = _ramp_prims(x, "brand")
        base = _anchor_prim(x, "brand")
        bi = B.index(base)
        toward = B[bi:] if light else list(reversed(B[:bi + 1]))     # toward more contrast on this mode's page
    else:
        base, toward, B = K, [K], [K] + list(reversed(N))
    _, acc = _first(toward, lambda c: all(r(c, s) >= T["ui"] for s in surf))
    # brand text needs the large-text minimum (AA 3:1, the same step as the 3:1 accent; AAA 4.5:1)
    _, acc_t = _first(toward, lambda c: all(r(c, s) >= T["large"] for s in surf))
    _, strong = _first(toward, lambda c: all(r(c, s) >= T["text"] for s in surf))
    if acc is None:
        probs.append(_msg("brand-step", "no brand step reaches 3:1 on the page surfaces",
                          "Marka rampasında sayfa yüzeylerinde 3:1 sağlayan adım yok."))
        acc = toward[-1]
    if strong is None:
        probs.append(_msg("brand-step", "no brand step reaches %s:1 on the page surfaces" % C.fmt(T["text"]),
                          "Marka rampasında sayfa yüzeylerinde %s:1 sağlayan adım yok." % C.fmt(T["text"])))
        strong = toward[-1]
    acc_t = acc_t or strong
    on, on_r = _bw(pal, base)
    note("brand", base, "the identity colour")
    note("brand-accent", acc, "first step from the brand toward more contrast with 3:1 on surface/page, subtle and "
                              "muted (%s:1 on the page)" % C.fmt(r(acc, P), 2))
    if acc_t != acc:
        note("brand-text", acc_t, "first step from the brand with the large-text minimum, %s:1, on surface/page, "
                                  "subtle and muted" % C.fmt(T["large"]))
    note("brand-strong", strong, "first step from the brand with %s:1 on surface/page, subtle and muted"
         % C.fmt(T["text"]))
    note("on-brand", on, "black or white, whichever contrasts more on surface/brand (%s:1)" % C.fmt(on_r, 2))
    for t, p in (("surface/brand", base), ("text/brand", acc_t), ("text/brand-strong", strong), ("text/on-brand", on),
                 ("border/brand", acc), ("icon/brand", acc), ("icon/on-brand", on)):
        A[t] = p
    x_strong = {"brand": strong}
    # --- accent (D23): the same rules on the accent ramp ---
    if x.has_accent:
        Ac = _ramp_prims(x, "accent")
        abase = _anchor_prim(x, "accent")
        ai = Ac.index(abase)
        atow = Ac[ai:] if light else list(reversed(Ac[:ai + 1]))
        _, aacc = _first(atow, lambda c: all(r(c, s) >= T["ui"] for s in surf))
        _, aacc_t = _first(atow, lambda c: all(r(c, s) >= T["large"] for s in surf))
        _, astrong = _first(atow, lambda c: all(r(c, s) >= T["text"] for s in surf))
        aacc = aacc or atow[-1]
        astrong = astrong or atow[-1]
        aacc_t = aacc_t or astrong
        aon, aon_r = _bw(pal, abase)
        note("accent", abase, "the identity accent colour")
        note("accent-accent", aacc, "first accent step with 3:1 on the page surfaces")
        note("accent-strong", astrong, "first accent step with %s:1 on the page surfaces" % C.fmt(T["text"]))
        for t, p in (("surface/accent", abase), ("text/accent", aacc_t), ("text/accent-strong", astrong),
                     ("text/on-accent", aon), ("border/accent", aacc), ("icon/accent", aacc),
                     ("icon/on-accent", aon)):
            A[t] = p
    # --- links (PC-8) ---
    if x.a["links"] == "brand":
        A["text/link"] = strong
        si = toward.index(strong)
        _, nxt = _first(toward[si + 1:], lambda c: r(c, strong) >= LINK_HOVER_MIN
                        and all(r(c, s) >= T["text"] for s in surf))
        A["text/link-hover"] = nxt or K
        note("link", strong, "brand links take the brand step that passes at any size")
        note("link-hover", nxt or K, "the next brand step with %s:1 or more against the link colour"
             % LINK_HOVER_MIN if nxt else "no further brand step differs enough, so the hover takes the ink")
    else:
        A["text/link"] = K
        hover = strong
        if r(strong, K) < INK_HOVER_MIN:
            hover = sec
            note("link-hover", sec, "the strong brand step is too close to the ink (%s:1) to mark the hover, so the "
                                    "hover takes the secondary text step" % C.fmt(r(strong, K), 2))
        else:
            note("link-hover", strong, "the strong brand step (Client-01)")
        A["text/link-hover"] = hover
        note("link", K, "ink links, underlined")
    # --- actions (PC-6) ---

    def states(rest, fg, fwd, rev=()):
        """(hover, pressed) for a rest fill and its label: the first step of fwd with STATE_MIN[0] against the rest
        and the label at the text minimum, then the next with STATE_MIN[1] (else any later step that keeps the
        label). If fwd cannot give both, the reverse direction is tried, then hover one way and pressed the other
        (the monotonic check reports it)."""
        lo, hi = STATE_MIN["light" if pal.lum(rest) > MID_LUMINANCE else "dark"]

        def ok(n):
            return r(fg, n) >= T["text"]
        for cands in (list(fwd), list(rev)):
            i1, h1 = _first(cands, lambda n: r(n, rest) >= lo and ok(n))
            if h1 is None:
                continue
            _, h2 = _first(cands[i1 + 1:], lambda n: r(n, rest) >= hi and ok(n))
            if h2 is None:
                _, h2 = _first(cands[i1 + 1:], ok)
            if h2 is not None:
                return h1, h2
        _, h1 = _first(list(fwd), lambda n: r(n, rest) >= lo and ok(n))
        _, h2 = _first(list(rev), lambda n: r(n, rest) >= lo and ok(n))
        return (h1, h2) if h1 and h2 else (h1 or h2, None)

    if x.a["actions"]["primary"] == "brand" and "brand" in x.ramps:
        fill, fg, fr = base, on, on_r
        if fr < T["text"]:
            # the brand fill cannot carry a button label at the text minimum: take the nearest brand step that can,
            # and ask the designer to accept it (D11)
            near = sorted(B, key=lambda c: (abs(B.index(c) - B.index(base)), B.index(c)))
            _, alt = _first(near, lambda c: _bw(pal, c)[1] >= T["text"])
            if alt is not None:
                fill, (fg, fr) = alt, _bw(pal, alt)
                confirms.append(_msg(
                    "primary-fill", "action/primary/bg: the brand colour cannot carry a button label at %s:1 (best "
                    "%s:1 with %s), so the primary button uses %s with a %s label (%s:1). Accept it, or choose an "
                    "ink primary button." % (C.fmt(T["text"]), C.fmt(on_r, 2), on.split("/")[-1], alt,
                                             fg.split("/")[-1], C.fmt(fr, 2)),
                    "Marka rengi buton etiketi için %s:1 kontrast sağlamıyor (en iyisi %s:1). Birincil buton bu "
                    "yüzden %s kullanıyor (etiket %s:1). Onaylayın ya da birincil butonu mürekkep (ink) rengine "
                    "çevirin." % (C.fmt(T["text"]), C.fmt(on_r, 2), alt, C.fmt(fr, 2)),
                    token="action/primary/bg", surface="action/primary/fg",
                    # the same rule as a statement, for when it is already accepted (cw_model: contrast.accepted)
                    trAccepted="Marka rengi buton etiketi için %s:1 kontrast sağlamıyor (en iyisi %s:1); birincil "
                    "buton bu yüzden %s kullanıyor (etiket %s:1)." % (C.fmt(T["text"]), C.fmt(on_r, 2), alt,
                                                                       C.fmt(fr, 2))))
        fi = B.index(fill)
        # hover and pressed move away from the label colour, so the label contrast only rises (Tailwind's
        # 600 -> 700 -> 800 pattern for a white label)
        lighter_fg = pal.lum(fg) > MID_LUMINANCE
        # past the end of the ramp, black (white label) or white (black label) still raises the label contrast
        cands = B[fi + 1:] + ["color/black"] if lighter_fg else list(reversed(B[:fi])) + ["color/white"]
        h1 = cands[0] if len(cands) > 0 else None
        h2 = cands[1] if len(cands) > 1 else None
        if h1 is None or h2 is None or r(fg, h1) < T["text"] or r(fg, h2) < T["text"]:
            other = list(reversed(B[:fi])) if lighter_fg else B[fi + 1:]
            h1, h2 = states(fill, fg, cands, other)
        A.update({"action/primary/bg": fill, "action/primary/fg": fg})
        note("primary-action", fill, "brand primary action: the brand fill with the on-brand label" if fill == base
             else "brand primary action on the nearest brand step that carries a label at the text minimum")
    else:
        fg = W
        lk = pal.lum(K)
        lighter = [n for n in reversed(N) if pal.lum(n) > lk] + ([] if K == "color/white" else ["color/white"])
        darker = [n for n in N if pal.lum(n) < lk] + ([] if K == "color/black" else ["color/black"])
        lighter = [n for n in lighter if pal.lum(n) > lk]
        darker = [n for n in darker if pal.lum(n) < lk]
        # Light: the ink pill lightens on hover (Client-01 black -> neutral/800 -> 700); Dark: the light pill darkens
        h1, h2 = states(K, fg, lighter, darker) if light else states(K, fg, darker, lighter)
        A.update({"action/primary/bg": K, "action/primary/fg": fg})
        note("primary-action", K, "ink primary action: the ink pill (Client-01's black pill)")
    if h1 is None or h2 is None:
        probs.append(_msg("action-states", "no hover or pressed step keeps the primary label at %s:1"
                          % C.fmt(T["text"]), "Birincil butonun hover/pressed adımı etiket kontrastını korumuyor."))
        h1 = h1 or A["action/primary/bg"]
        h2 = h2 or h1
    A["action/primary/bg-hover"], A["action/primary/bg-pressed"] = h1, h2
    note("primary-hover", h1, "first step from the rest fill with %s:1 against it and the label at the text minimum"
         % C.fmt(STATE_MIN["light" if pal.lum(A["action/primary/bg"]) > MID_LUMINANCE else "dark"][0]))
    A.update({"action/secondary/bg": P, "action/secondary/bg-hover": mut, "action/secondary/bg-pressed": line,
              "action/secondary/fg": K, "action/secondary/border": deco, "action/secondary/border-hover": dis,
              "action/ghost/bg": "color/transparent", "action/ghost/bg-hover": mut,
              "action/ghost/bg-pressed": line, "action/ghost/fg": K,
              "action/disabled/bg": mut, "action/disabled/fg": dis, "action/disabled/border": line})
    # --- statuses (D24, PC-14) ---
    st = {}
    for s in x.statuses:
        R = _ramp_prims(x, s)
        mid = R.index(_prim(x.ramps[s]["family"], 500))
        cands = R[mid:] if light else list(reversed(R[:mid + 1]))
        if x.full:
            sub_order = R if light else list(reversed(R))
            _, ssub = _first(sub_order, lambda n: away(n) and r(n, P) >= NEUTRAL_STEP_MIN[0][1])
            ssub = ssub or sub_order[0]
        else:
            ssub = None
        text_surf = [P, sub] + ([ssub] if ssub else [])
        ui_surf = [P, sub, mut] + ([ssub] if ssub else [])
        _, stext = _first(cands, lambda n: all(r(n, q) >= T["text"] for q in text_surf))
        _, sui = _first(cands, lambda n: all(r(n, q) >= T["ui"] for q in ui_surf))
        if stext is None or sui is None:
            probs.append(_msg("status-step", "status %s: no step reaches the minimum on the page surfaces" % s,
                              "%s durumu için sayfa yüzeylerinde eşiği sağlayan adım yok." % s))
            stext, sui = stext or cands[-1], sui or cands[-1]
        st[s] = (stext, sui, ssub)
        A["text/" + s] = stext
        note("status-" + s, stext, "first %s step from 500 with %s:1 on surface/page and subtle%s" % (
            s, C.fmt(T["text"]), " and surface/%s-subtle" % s if ssub else ""))
        if x.full:
            A["surface/%s-subtle" % s] = ssub
            A["border/" + s] = sui
            A["icon/" + s] = sui
    A.update({"field/bg": P, "field/bg-hover": sub, "field/bg-disabled": mut, "field/border": ter,
              "field/border-hover": K, "field/border-focus": K, "field/border-error": st["danger"][1],
              "field/border-disabled": line})
    # --- focus ring (PC-12, D25): the accent step if it clears 3:1 on every surface focusable content sits on ---
    inv = K
    # every surface focusable content may sit on: the page surfaces, inverse and the status backgrounds (the brand
    # surfaces are covered by the D25 rule)
    req = [P, sub, mut, inv] + [st[k][2] for k in x.statuses if st[k][2]]
    pool = [acc] + sorted([c for c in B if c != acc], key=lambda c: (abs(B.index(c) - B.index(acc))
                                                                     if acc in B else 0, B.index(c)))
    if x.has_accent:
        pool += _ramp_prims(x, "accent")
    pool += [n for n in N if n not in pool]
    _, ring = _first(pool, lambda c: all(r(c, s) >= T["ui"] for s in req))
    ring_keep_off = []
    if ring is None:
        # no step clears every surface: keep one that clears the page surfaces and misses the fewest others (then
        # the smallest shortfall); the surfaces it misses get a keep-off rule the designer confirms (D11)
        page_ok = [c for c in pool if all(r(c, s) >= T["ui"] for s in (P, sub, mut))] or [acc]
        rest = [s for s in req if s not in (P, sub, mut)]
        ring = min(page_ok, key=lambda c: (sum(1 for s in rest if r(c, s) < T["ui"]),
                                           -min(r(c, s) for s in rest), pool.index(c)))
        ring_keep_off = [s for s in rest if r(ring, s) < T["ui"]]
    if ring != acc:
        note("focus-ring", ring, "the brand accent step misses 3:1 on a surface focusable content sits on; this "
                                 "is the nearest step that clears it" if not ring_keep_off else
             "no step clears 3:1 on every surface focusable content sits on; this one misses the fewest")
    else:
        note("focus-ring", ring, "the brand accent step, 3:1 or more on every surface focusable content sits on")
    A["focus/ring"] = ring
    # --- overlays (D27) ---
    A["overlay/scrim"], A["overlay/hairline"] = "color/black-alpha/40", "color/black-alpha/10"
    # --- selection (PC-13, D25 UD-4) ---
    sel, sel_fg = base, _bw(pal, base)[0]
    vis = [P, sub, mut, inv]

    def sel_ok(c):
        f, fr = _bw(pal, c)
        return all(r(c, s) >= SELECTION_MIN for s in vis) and fr >= T["text"]

    if not sel_ok(sel):
        bpool = sorted(B, key=lambda c: (abs(B.index(c) - B.index(base)) if base in B else 0, B.index(c)))
        _, alt = _first(bpool + [n for n in N if n not in bpool], sel_ok)
        if alt is not None:
            sel, sel_fg = alt, _bw(pal, alt)[0]
            note("selection", sel, "the brand fill is hard to see on a surface or under its label; this step "
                                   "stands off every surface")
        else:
            note("selection", sel, "no step stands off every surface; the brand fill is kept")
    else:
        note("selection", sel, "the brand fill with the on-brand text colour")
    A["selection/bg"], A["selection/fg"] = sel, sel_fg
    return A, why, probs, {"keepOff": ring_keep_off, "confirm": confirms}


# ---------------------------------------------------------------------------------------------------------------
# Contrast pairs, verdicts and placement rules (color.md 3.2-3.5, 3.7, 10; D11, D25, D26)
# ---------------------------------------------------------------------------------------------------------------

def intended_pairs(names):
    """[(fg, bg, kind)] the checks cover: the pair set of color.md 3.4, as cw_check.contrast_pairs computes it, plus
    focus/ring on surface/brand (D25 states it) and the decorative borders on every page surface (reported only).
    kind: text, ui (3:1 non-text), disabled (exempt), deco (exempt, decorative). Only existing tokens are paired."""
    have = set(names)
    S = [s for s in PAGE_SURFACES if s in have]
    out = []

    def add(fg, bgs, kind):
        for bg in bgs:
            if fg in have and bg in have and (fg, bg, kind) not in out:
                out.append((fg, bg, kind))

    for n in names:
        p = n.split("/")
        g, leaf = p[0], p[-1]
        if g == "text":
            if leaf == "disabled":
                add(n, S, "disabled")
            elif leaf == "placeholder":
                add(n, ["field/bg", "field/bg-hover"], "text")
            elif leaf == "inverse":
                add(n, ["surface/inverse"], "text")
            elif leaf.startswith("on-"):
                add(n, ["surface/" + leaf[3:]], "text")
            else:
                add(n, S, "text")
                if leaf in ("brand", "brand-strong", "accent", "accent-strong"):
                    add(n, ["surface/inverse"], "text")
                if leaf in C.STATUS_ALL:
                    add(n, ["surface/%s-subtle" % leaf], "text")
                if leaf == "primary":
                    add(n, ["field/bg", "field/bg-hover"], "text")
        elif g == "icon":
            if leaf.startswith("on-"):
                add(n, ["surface/" + leaf[3:]], "ui")
            else:
                add(n, S, "ui")
                if leaf in ("brand", "accent"):
                    add(n, ["surface/inverse"], "ui")
                if leaf in C.STATUS_ALL:
                    add(n, ["surface/%s-subtle" % leaf], "ui")
        elif g == "border":
            if leaf in ("subtle", "default"):
                add(n, S, "deco")                          # decorative borders are exempt (D26)
            else:
                add(n, S, "ui")
                if leaf in C.STATUS_ALL:
                    add(n, ["surface/%s-subtle" % leaf], "ui")
        elif g == "action":
            grp = p[1]
            if leaf == "fg":
                add(n, ["action/%s/%s" % (grp, b) for b in ("bg", "bg-hover", "bg-pressed")],
                    "disabled" if grp == "disabled" else "text")
            elif leaf.startswith("border"):
                add(n, S, "disabled" if grp == "disabled" else "deco")
        elif g == "field" and leaf.startswith("border"):
            if leaf == "border-disabled":
                add(n, S, "disabled")
            else:
                add(n, S + ["field/bg"], "ui")
        elif n == "focus/ring":
            # every surface (D25 states surface/brand), field/bg, and the primary button the ring surrounds
            add(n, [x for x in names if x.startswith("surface/")] + ["field/bg", "action/primary/bg"], "ui")
        elif n == "selection/fg":
            add(n, ["selection/bg"], "text")
        elif n == "overlay/hairline":
            add(n, S, "deco")
    return out


def _verdict(ratio, kind, T):
    if kind in ("disabled", "deco"):
        return "exempt"
    if kind == "info":
        return "info"
    if kind == "ui":
        return "pass" if ratio >= T["ui"] else "fail"
    if ratio >= T["text"]:
        return "pass"
    return "large text only" if ratio >= T["large"] else "fail"


def _needs(kind, T):
    return {"text": "%s:1 text" % C.fmt(T["text"]), "ui": "3:1 non-text", "disabled": "exempt, disabled",
            "deco": "exempt, decorative", "info": "reported only"}[kind]


def evaluate(assign, pal, T, modes):
    """{mode: [row]} for every intended pair. assign = {mode: {token: primitive}}."""
    names = list(assign[modes[0]])
    rows = {}
    for m in modes:
        A = assign[m]
        out = []
        for fg, bg, kind in intended_pairs(names):
            rt = pal.ratio(A[fg], A[bg], A["surface/page"])
            out.append({"fg": fg, "bg": bg, "kind": kind, "needs": _needs(kind, T), "ratio": round(rt, 4),
                        "verdict": _verdict(rt, kind, T), "fgHex": pal.hex(A[fg]), "bgHex": pal.hex(A[bg])})
        rows[m] = out
    return rows


def matrix(assign, pal, modes):
    """{mode: {'columns': [surfaces], 'rows': [{'token', 'hex', 'ratios'}]}}: every Theme foreground on every
    surface (color.md 3.6.3), translucent colours composited first."""
    out = {}
    for m in modes:
        A = assign[m]
        cols = [s for s in A if s.startswith("surface/")]
        rows = []
        for t in A:
            if t.startswith("surface/") or A[t] == "color/transparent" or t in ("overlay/scrim", "selection/bg") \
                    or "/bg" in t:
                continue
            rows.append({"token": t, "hex": pal.hex(A[t]),
                         "ratios": [round(pal.ratio(A[t], A[s], A["surface/page"]), 2) for s in cols]})
        out[m] = {"columns": cols, "rows": rows}
    return out


def _resolution(fg, bg, kind, verdicts, x, rowmap):
    """How a pair below its minimum is documented: (resolution, kind) where kind is 'house' (written into the
    description, as Client-01 did), 'confirm' (written, and the designer must accept it) or 'fail' (blocks)."""
    if fg == "focus/ring":
        if bg in ("surface/brand", "surface/accent"):
            return ("keep-off", "house")       # D25 option A (UD-3); the accent surface is the second brand surface
        if bg == "action/primary/bg":
            # the ring is drawn outside the button with a gap, so the fill never touches it (D11 'adjacent')
            return ("offset", "house") if x.ring_o > 0 else ("fail", "fail")
        return ("keep-off", "confirm")
    if fg in ("text/tertiary",) and bg in PAGE_SURFACES:
        ok = all(rowmap.get((m, "text/secondary", bg), {}).get("verdict") == "pass" for m in verdicts)
        return ("use-instead", "house") if ok else ("do-not-place", "house")
    if fg in ("text/brand", "text/accent"):
        if all(v == "large text only" for v in verdicts.values()):
            return ("large-only", "house")
        return ("do-not-place", "house")
    if fg in ("text/brand-strong", "text/accent-strong"):
        if all(v == "large text only" for v in verdicts.values()):
            return ("large-only-there", "house")
        return ("do-not-place", "house")
    if fg in ("text/on-brand", "text/on-accent", "icon/on-brand", "icon/on-accent"):
        if all(v == "large text only" for v in verdicts.values()):
            return ("large-only", "confirm")
        return ("fail", "fail")
    if fg.startswith("action/") or fg in ("text/inverse", "selection/fg", "text/placeholder") or \
            (fg == "text/primary" and bg.startswith("field/")) or bg.endswith("-subtle") and bg != "surface/subtle":
        return ("fail", "fail")
    page_ok = all(rowmap.get((m, fg, "surface/page"), {}).get("verdict") == "pass" for m in verdicts)
    return ("do-not-place", "house") if page_ok else ("fail", "fail")


def placements(rows, x):
    """{(fg, bg): {...}} for every intended pair below its minimum in some mode, with its resolution."""
    rowmap = {(m, r_["fg"], r_["bg"]): r_ for m, rs in rows.items() for r_ in rs}
    found = {}
    for m, rs in rows.items():
        for r_ in rs:
            if r_["verdict"] in ("pass", "exempt", "info"):
                continue
            e = found.setdefault((r_["fg"], r_["bg"]), {"fg": r_["fg"], "bg": r_["bg"], "kind": r_["kind"],
                                                         "ratios": {}, "verdicts": {}})
            e["ratios"][m] = r_["ratio"]
            e["verdicts"][m] = r_["verdict"]
    for e in found.values():
        e["resolution"], e["class"] = _resolution(e["fg"], e["bg"], e["kind"], e["verdicts"], x, rowmap)
    return found


# ---------------------------------------------------------------------------------------------------------------
# Descriptions (color.md 2.5 F-DESC-1..4, 3.5; D22, D25, D26; house-rules 7)
# ---------------------------------------------------------------------------------------------------------------

_TR_ASCII = str.maketrans({"ı": "i", "İ": "I", "ş": "s", "Ş": "S", "ğ": "g", "Ğ": "G", "ü": "u", "Ü": "U",
                           "ö": "o", "Ö": "O", "ç": "c", "Ç": "C"})


def _clean(text):
    """Free text such as an identity colour's original value, made safe for a description: no character Figma
    escapes, and no non-ASCII outside the house set (figma.md 1.6 rule 1). Turkish letters are spelt in ASCII,
    other accents are dropped from their letters."""
    s = unicodedata.normalize("NFKD", str(text).translate(_TR_ASCII))
    return " ".join("".join(ch for ch in s if ch not in C.FORBIDDEN_DESC_CHARS
                            and (ord(ch) < 128 or ch in C.HOUSE_NON_ASCII)).split())


def _cap(s):
    """First letter upper case (a clause that starts a sentence)."""
    return s[:1].upper() + s[1:]


class _Words:
    pass


def _theme_descriptions(x, assign, rows, plc):
    """{token: description} for every Theme token."""
    pal, T, modes = x.pal, x.T, x.modes
    single = len(modes) == 1
    A0 = assign[modes[0]]
    rowmap = {(m, r_["fg"], r_["bg"]): r_ for m, rs in rows.items() for r_ in rs}
    page_white = single and pal.hex(A0["surface/page"]) == "#FFFFFF"
    ink_black = single and pal.hex(A0["surface/inverse"]) == "#000000"
    tgt = T["target"]
    bword = colour_word(x.brand_hex) if x.brand_hex else "ink"
    aword = colour_word(x.ramps["accent"]["exactHex"]) if x.has_accent else ""
    neutral_pure = x.ramps["neutral"]["kind"] == "tailwind"
    grey = "grey" if neutral_pure else "neutral"
    pill = "pill " if x.control == "pill" else ""
    lt = x.large

    def ratio(fg, bg, m):
        return pal.ratio(assign[m][fg], assign[m][bg], assign[m]["surface/page"])

    def rt(v):
        return C.ratio_text(v)

    def label(bg):
        if bg == "surface/page" and page_white:
            return "white"
        if bg == "field/bg" and single and pal.hex(A0["field/bg"]) == "#FFFFFF":
            return "field/bg (white)"
        return bg

    def rv(fg, bg, ms=None):
        ms = ms or modes
        vals = [rt(ratio(fg, bg, m)) for m in ms]
        if len(set(vals)) == 1:
            return vals[0]
        return C.DOT.join("%s %s" % (m, v) for m, v in zip(ms, vals))

    def rp(fg, bg):
        """'7.8:1 on white' | '7.8:1 on surface/page in both modes' | 'Light 7.8:1 · Dark 9.1:1 on surface/page'."""
        vals = [rt(ratio(fg, bg, m)) for m in modes]
        if single:
            return "%s on %s" % (vals[0], label(bg))
        if len(set(vals)) == 1:
            return "%s on %s in both modes" % (vals[0], label(bg))
        return "%s on %s" % (C.DOT.join("%s %s" % (m, v) for m, v in zip(modes, vals)), label(bg))

    def pfx(ms, cap=False):
        if len(ms) == len(modes):
            return ""
        s = "in %s, " % " and ".join(ms)
        return s[0].upper() + s[1:] if cap else s

    def issue(fg, bg):
        return plc.get((fg, bg))

    def light_phrase():
        return "the light surfaces" if single else "surface/page, subtle and muted"

    def large_rule():
        return ("%spx and up, so it stays at least 24px when the root scales down (on desktop while the viewport is "
                "at least %spx tall)" % (C.fmt(lt["sizePx"]), lt["desktopMinHeightPx"]))

    def surface_clauses(fg, surfaces, skip=()):
        """Placement clauses for the failing surfaces of a token (Client-01 wording)."""
        out = []
        for bg in surfaces:
            e = issue(fg, bg)
            if not e or bg in skip:
                continue
            ms = [m for m in modes if m in e["verdicts"]]
            res = e["resolution"]
            if res == "use-instead":
                out.append("%son %s use text/secondary instead" % (pfx(ms), bg))
            elif res in ("large-only-there", "large-only"):
                out.append("%son %s it is %s, so large text only there" % (pfx(ms), bg, rv(fg, bg, ms)))
            elif res in ("do-not-place", "fail", "keep-off"):
                out.append("%sdo not place it on %s (%s)" % (pfx(ms), bg, rv(fg, bg, ms)))
        return out

    def join(main, clauses):
        return main + ("; " + "; ".join(clauses) if clauses else "")

    D = {}
    W = _Words()
    W.inv = "Black" if ink_black else ("Ink" if single else "")
    # surfaces
    D["surface/page"] = ["Default page background"]
    D["surface/subtle"] = ["Very light %s section background" % grey] if single else \
        ["Section background, one step from surface/page"]
    D["surface/muted"] = ["Light %s panels and media placeholders" % grey] if single else \
        ["Panels and media placeholders, two steps from surface/page"]
    D["surface/raised"] = ["Cards and floating panels placed on grey"] if neutral_pure else \
        ["Cards and floating panels placed on subtle or muted surfaces"]
    if single:
        D["surface/inverse"] = ["%s sections, tooltips" % W.inv]
    else:
        D["surface/inverse"] = ["Inverse sections and tooltips: %s in Light, %s in Dark" % (
            _tone_word(x, assign["Light"]["surface/inverse"]), _tone_word(x, assign["Dark"]["surface/inverse"]))]
    share = SHARE_PERCENT[x.a["brand"].get("accentShare") or "rare"]
    D["surface/brand"] = ["Brand %s accent" % bword, "Keep to roughly %d%% of a view" % share]
    if x.has_accent:
        D["surface/accent"] = ["Accent %s surface for highlights" % aword]
    for s in (x.statuses if x.full else []):
        D["surface/%s-subtle" % s] = ["Background of %s messages and banners" % STATUS_WORD[s]]
    # text
    D["text/primary"] = ["Headlines and body copy"]
    D["text/secondary"] = ["Supporting copy", join(rp("text/secondary", "surface/page"),
                                                   surface_clauses("text/secondary", PAGE_SURFACES[1:]))]
    D["text/tertiary"] = ["Captions, overlines and meta text", join(rp("text/tertiary", "surface/page"),
                                                                    surface_clauses("text/tertiary",
                                                                                    PAGE_SURFACES[1:]))]
    D["text/placeholder"] = ["Input placeholder", "%s, %s" % (rp("text/placeholder", "field/bg"),
                                                              rp("text/placeholder", "field/bg-hover"))]
    D["text/disabled"] = ["Disabled text"]
    D["text/inverse"] = ["Text on black"] if ink_black else ["Text on surface/inverse"]
    for key, word, tok, strong_tok in (("brand", bword, "text/brand", "text/brand-strong"),
                                       ("accent", aword, "text/accent", "text/accent-strong")):
        if tok not in A0:
            continue
        cap = word[0].upper() + word[1:]
        lm = [m for m in modes if rowmap[(m, tok, "surface/page")]["verdict"] == "large text only"]
        inv_e = issue(tok, "surface/inverse")
        if lm:
            # D26: a large-only rule names the surfaces it applies to
            if len(lm) == len(modes):
                role = ["%s accent text for large sizes only on surface/page, subtle, muted and raised: %s" % (
                    cap, large_rule())]
            else:
                role = ["%s accent text" % cap, "%s it is for large sizes only on surface/page, subtle, muted and "
                                                "raised: %s" % (_cap(pfx(lm)).rstrip(", ") + ",", large_rule())]
            clauses = surface_clauses(tok, ("surface/inverse",))
            if not inv_e:
                ok = [m for m in lm if rowmap[(m, tok, "surface/inverse")]["verdict"] == "pass"]
                if ok:
                    clauses.append("%sany size on surface/inverse (%s)" % (pfx(ok), rv(tok, "surface/inverse", ok)))
            D[tok] = role + [join(rp(tok, "surface/page"), clauses)]
        else:
            D[tok] = ["%s accent text" % cap, join(rp(tok, "surface/page"),
                                                   surface_clauses(tok, PAGE_SURFACES[1:] + ("surface/inverse",)))]
        # the strong step: passes the text minimum at any size on the page surfaces
        ok_light = all(rowmap[(m, strong_tok, s)]["verdict"] == "pass" for m in modes for s in PAGE_SURFACES)
        if ok_light:
            worst = min(("surface/subtle", "surface/muted"), key=lambda s: ratio(strong_tok, s, modes[0]))
            main = "%s text that passes %s at any size on %s: %s, %s" % (
                cap, tgt, light_phrase(), rp(strong_tok, "surface/page"), rp(strong_tok, worst))
            extra = []
            e = issue(strong_tok, "surface/inverse")
            if e:
                ms = [m for m in modes if m in e["verdicts"]]
                if e["resolution"] == "large-only-there":
                    extra.append(_cap("%son surface/inverse it is %s, so large text only there" % (
                        pfx(ms), rv(strong_tok, "surface/inverse", ms))))
                else:
                    extra.append(_cap("%sdo not place it on surface/inverse (%s)" % (
                        pfx(ms), rv(strong_tok, "surface/inverse", ms))))
            D[strong_tok] = [main] + extra
        else:
            D[strong_tok] = ["%s text for any size" % cap, join(rp(strong_tok, "surface/page"),
                                                                surface_clauses(strong_tok, PAGE_SURFACES[1:]
                                                                                + ("surface/inverse",)))]
    D["text/on-brand"] = _on_colour("Text on brand %s" % bword, "text/on-brand", "surface/brand", issue, rp)
    if x.has_accent:
        D["text/on-accent"] = _on_colour("Text on accent %s" % aword, "text/on-accent", "surface/accent", issue, rp)
    link_neutral = A0["text/link"] in (x.ink, "color/black") and x.a["links"] != "brand"
    D["text/link"] = ["Inline links, underlined", "Also colours the underline stroke and the link icon"]
    if not link_neutral:
        D["text/link"].append(join(rp("text/link", "surface/page"),
                                   surface_clauses("text/link", PAGE_SURFACES[1:])))
    D["text/link-hover"] = ["Link hover colour for the label, underline and icon",
                            join(rp("text/link-hover", "surface/page"),
                                 surface_clauses("text/link-hover", PAGE_SURFACES[1:]))]
    for s in x.statuses:
        tok = "text/" + s
        role = "Error message text" if s == "danger" else "%s message text" % STATUS_WORD[s].capitalize()
        cl = surface_clauses(tok, ("surface/muted", "surface/raised"))
        main = rp(tok, "surface/page")
        if cl or x.full:
            main += ", " + rp(tok, "surface/subtle")
        if x.full:
            main += ", " + rp(tok, "surface/%s-subtle" % s)
        D[tok] = [role, join(main, cl)]
    # borders and icons
    D["border/subtle"] = ["Hairlines on white"] if page_white else ["Hairlines on surface/page"]
    D["border/default"] = ["Default dividers and card borders"]
    D["border/contrast"] = ["%s technical rules and outlines" % ("Black" if ink_black else "Ink" if single
                                                                 else "High-contrast")]
    D["border/brand"] = ["%s border for selected or active elements" % bword.capitalize(),
                         join(rp("border/brand", "surface/page"), surface_clauses("border/brand", PAGE_SURFACES[1:]))]
    D["icon/primary"] = ["Default icon colour"]
    D["icon/secondary"] = ["Supporting icons", join(rp("icon/secondary", "surface/page"),
                                                    surface_clauses("icon/secondary", PAGE_SURFACES[1:]))]
    D["icon/brand"] = ["%s icons and status dots" % bword.capitalize(),
                       join(rp("icon/brand", "surface/page"),
                            surface_clauses("icon/brand", PAGE_SURFACES[1:] + ("surface/inverse",)))]
    D["icon/on-brand"] = _on_colour("Icons on brand %s" % bword, "icon/on-brand", "surface/brand", issue, rp)
    if x.has_accent:
        D["border/accent"] = ["%s accent border for selected or active elements" % aword.capitalize(),
                              join(rp("border/accent", "surface/page"),
                                   surface_clauses("border/accent", PAGE_SURFACES[1:]))]
        D["icon/accent"] = ["%s accent icons" % aword.capitalize(),
                            join(rp("icon/accent", "surface/page"),
                                 surface_clauses("icon/accent", PAGE_SURFACES[1:] + ("surface/inverse",)))]
        D["icon/on-accent"] = _on_colour("Icons on accent %s" % aword, "icon/on-accent", "surface/accent", issue, rp)
    if x.full:
        for s in x.statuses:
            w = STATUS_WORD[s]
            D["border/" + s] = ["Border of %s messages and fields" % w,
                                join(rp("border/" + s, "surface/page"),
                                     surface_clauses("border/" + s, PAGE_SURFACES[1:]))]
            D["icon/" + s] = ["Icons in %s messages" % w,
                              join(rp("icon/" + s, "surface/page"), surface_clauses("icon/" + s, PAGE_SURFACES[1:]))]
    # actions
    for a in ("primary", "secondary"):
        D["action/%s/bg" % a] = ["%s %sbutton background" % (a.capitalize(), pill)]
        D["action/%s/bg-hover" % a] = ["%s button background on hover" % a.capitalize()]
        D["action/%s/bg-pressed" % a] = ["%s button background when pressed (code only, :active)" % a.capitalize()]
        D["action/%s/fg" % a] = ["Label and icon on the %s button" % a]
    if assign[modes[0]]["action/primary/bg"] not in (x.ink, x.page, "color/black", "color/white") or \
            x.a["actions"]["primary"] == "brand":
        D["action/primary/fg"].append(rp("action/primary/fg", "action/primary/bg"))
    sb = "action/secondary/border"
    if any(ratio(sb, "surface/page", m) < T["ui"] for m in modes):
        D[sb] = ["Secondary button border", "%s: decorative, because the label identifies the button, so the 3:1 "
                                            "non-text rule does not apply" % rp(sb, "surface/page")]
    else:
        D[sb] = ["Secondary button border", rp(sb, "surface/page")]
    sbh = "action/secondary/border-hover"
    if any(ratio(sbh, "surface/page", m) < T["ui"] for m in modes):
        D[sbh] = ["Secondary button border on hover", "%s; decorative like the resting border, the background "
                                                      "change also marks the hover" % rp(sbh, "surface/page")]
    else:
        D[sbh] = ["Secondary button border on hover", rp(sbh, "surface/page")]
    D["action/ghost/bg"] = ["Ghost button background (none)"]
    D["action/ghost/bg-hover"] = ["Ghost button background on hover"]
    eq = [m for m in modes if assign[m]["action/ghost/bg-hover"] == assign[m]["surface/muted"]]
    if eq:   # D25, UD-5 option A
        D["action/ghost/bg-hover"].append(_cap("%sit equals surface/muted, so ghost buttons sit on page, subtle or "
                                               "raised surfaces, not muted" % pfx(eq)))
    D["action/ghost/bg-pressed"] = ["Ghost button background when pressed (code only, :active)"]
    D["action/ghost/fg"] = ["Label and icon on the ghost button"]
    D["action/disabled/bg"] = ["Disabled button background"]
    D["action/disabled/fg"] = ["Disabled button label and icon"]
    D["action/disabled/border"] = ["Disabled button border"]
    # field
    D["field/bg"] = ["Input background"]
    D["field/bg-hover"] = ["Input background on hover"]
    D["field/bg-disabled"] = ["Disabled input background"]
    D["field/border"] = ["Input border", "%s, so the field edge meets the 3:1 non-text contrast rule"
                         % join(rp("field/border", "surface/page"),
                                surface_clauses("field/border", PAGE_SURFACES[1:]))]
    D["field/border-hover"] = ["Input border on hover"]
    D["field/border-focus"] = ["Input border when focused"]
    D["field/border-error"] = ["Input border in the error state (aria-invalid)",
                               join(rp("field/border-error", "surface/page"),
                                    surface_clauses("field/border-error", PAGE_SURFACES[1:]))]
    D["field/border-disabled"] = ["Disabled input border"]
    # focus ring (D25 UD-3 option A on surface/brand; other surfaces need the designer's confirmation)
    ring = ["Keyboard focus outline: %spx wide, %spx offset" % (C.fmt(x.ring_w), C.fmt(x.ring_o)),
            rp("focus/ring", "surface/page")]
    off = [bg for bg in list(A0) + ["field/bg"] if (bg.startswith("surface/") or bg == "field/bg")
           and issue("focus/ring", bg)]
    off.sort(key=lambda bg: bg not in ("surface/brand", "surface/accent"))     # the D25 house rule first
    groups = {}
    for bg in off:
        ms = tuple(m for m in modes if m in issue("focus/ring", bg)["verdicts"])
        groups.setdefault(ms, []).append("%s (%s)" % (bg, rv("focus/ring", bg, list(ms))))
    for ms, items in sorted(groups.items(), key=lambda kv: -len(kv[0])):
        joined = ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else items[0]
        if len(ms) == len(modes):
            ring.append("Keep focusable elements off " + joined)
        else:
            ring.append("In %s, keep focusable elements off %s" % (" and ".join(ms), joined))
    e = issue("focus/ring", "action/primary/bg")
    if e and e["resolution"] == "offset":
        ms = [m for m in modes if m in e["verdicts"]]
        ring.append(_cap("%sthe %spx offset keeps the ring off action/primary/bg (%s)" % (
            pfx(ms), C.fmt(x.ring_o), rv("focus/ring", "action/primary/bg", ms))))
    D["focus/ring"] = ring
    # overlays (D27 house constants)
    D["overlay/scrim"] = ["Backdrop behind menus and modals: black at 40%"]
    D["overlay/hairline"] = ["Translucent border over imagery: black at 10%"]
    # selection (D25 UD-4 option A)
    D["selection/bg"] = ["Text selection highlight (::selection only)"]
    sel_groups = {}          # (lead, classes) -> modes; the mode is named when the rule holds in one mode only
    for m in modes:
        v = pal.ratio(assign[m]["selection/bg"], assign[m]["surface/brand"])
        if v < SELECTION_MIN:
            how = _selection_option_a(x, assign, m)
            if how:
                lead = "it equals surface/brand" if v < EQUAL_MAX else "it is hard to see on surface/brand (%s)" % rt(v)
                sel_groups.setdefault((lead, how), []).append(m)
    for (lead, how), ms in sel_groups.items():
        D["selection/bg"].append(_cap("%s%s, so brand sections use %s" % (pfx(ms), lead, how)))
    D["selection/fg"] = ["Text colour inside a selection (::selection only)", rp("selection/fg", "selection/bg")]
    out = {}
    for t in A0:
        out[t] = C.compose(*D[t], hint_classes=theme_hint(t))
    return out


def _tone_word(x, prim):
    return {"color/black": "black", "color/white": "white", "color/ink": "ink", "color/paper": "paper"}.get(
        prim, colour_word(x.pal.hex(prim)))


def _on_colour(role, tok, bg, issue, rp):
    e = issue(tok, bg)
    if e and e["resolution"] == "large-only":
        # D26: the large-only rule names its surface; 'on X (N:1)' keeps the ratio checkable (cw_check K-19)
        r_ = rp(tok, bg)
        return [role, "Large text only: %s" % r_]
    return [role, rp(tok, bg)]


def _selection_option_a(x, assign, m):
    """The UD-4 option A classes for brand sections in mode m, or None when neither works (D25)."""
    pal, T = x.pal, x.T
    A = assign[m]
    if pal.ratio(A["surface/inverse"], A["surface/brand"]) >= SELECTION_MIN and \
            pal.ratio(A["text/inverse"], A["surface/inverse"]) >= T["text"]:
        return "selection:bg-inverse selection:text-inverse"
    if pal.ratio(A["surface/page"], A["surface/brand"]) >= SELECTION_MIN and \
            pal.ratio(A["text/primary"], A["surface/page"]) >= T["text"]:
        return "selection:bg-page selection:text-primary"
    return None


def _primitive_descriptions(x, assign, keep):
    """{primitive: description} (F-DESC-1..3, plus the identity provenance and the neutral tint, D20, D22)."""
    pal, modes = x.pal, x.modes
    # F-DESC-1: one Used-by list, the Theme tokens that alias the primitive in any mode, in Theme order (the form
    # cw_check K-07 restates); the per-mode split is in the report
    users = {}
    for t in assign[modes[0]]:
        for m in modes:
            lst = users.setdefault(assign[m][t], [])
            if t not in lst:
                lst.append(t)
    out = {}
    anchors = {}
    for key in ("brand", "accent"):
        r, c = x.ramps.get(key), x.roles.get(key)
        # the provenance sentence only for a value from a document or typed by hand (D20), never for a colour
        # described in words or picked from a site (Client-01's orange)
        if r and c and r.get("anchor") and (c.get("exact") or c.get("from") in ("HEX", "RGB", "CMYK", "Pantone")):
            anchors[_prim(r["family"], r["anchor"])] = key
    for p in keep:
        hx = pal.hex(p)
        lists = [users.get(p, [])]
        if p == "color/transparent":
            out[p] = "#FFFFFF at 0%% opacity in Figma · transparent in code. %s" % C.used_by(lists[0])
            continue
        if p == "color/black-alpha/10":
            out[p] = ("#000000 at 10% opacity. Used by overlay/hairline and by the {n} shadow styles, which bind it "
                      "directly because effect styles sit at the foundation level; that is why it keeps the "
                      "EFFECT_COLOR scope. Outside the shadow styles, use overlay/hairline; never write this "
                      "primitive in a component.").format(n=_count_word(x.shadow_styles))
            continue
        if p == "color/black-alpha/40":
            out[p] = ("#000000 at 40% opacity. Used by overlay/scrim. Use overlay/scrim; never write this primitive "
                      "in a component.")
            continue
        parts = [hx]
        if p == "color/paper":
            parts.append(_identity_sentence(x.roles["paper"], "Identity paper colour"))
        elif p == "color/ink":
            parts.append(_identity_sentence(x.roles["ink"], "Identity ink colour"))
        elif p in anchors:
            parts.append(_identity_sentence(x.roles[anchors[p]], "Identity %s colour" % anchors[p]))
        elif p.startswith("color/neutral/") and x.ramps["neutral"]["tint"]:
            parts.append(x.ramps["neutral"]["tint"])
        if not lists[0]:
            parts.append("Base of the black alphas; no Theme token uses it directly" if p == "color/black" else "")
        else:
            parts.append(C.used_by(lists[0]))
        out[p] = C.compose(*[s for s in parts if s])
    return out


def _count_word(n):
    return {1: "one", 2: "two", 3: "three", 4: "four"}.get(n, str(n))


def _identity_sentence(c, lead):
    if not c:
        return ""
    src = c.get("from") or "HEX"
    orig = _clean(c.get("original") or "")
    if src in ("HEX", "RGB"):
        return "%s, kept exactly" % lead
    if src == "CMYK":
        return ("%s, converted from %s without a print profile, so approximate; ask the brand owner for the screen "
                "value" % (lead, orig or "CMYK"))
    if src == "Pantone":
        if c.get("confirmed"):
            return "%s, the confirmed screen value of %s" % (lead, orig or "the Pantone colour")
        return "%s, a proposed screen value for %s; the designer must confirm it" % (lead, orig or "the Pantone colour")
    return "%s, kept exactly" % lead if c.get("exact") else "%s" % lead


# ---------------------------------------------------------------------------------------------------------------
# Designer overrides (answers.overrides; BLUEPRINT 3.1, workflow step 4)
# ---------------------------------------------------------------------------------------------------------------

HOUSE_CONSTANTS = ("color/white", "color/black", "color/transparent", "color/black-alpha/10", "color/black-alpha/40")


def _collect_overrides(full):
    """(primitive overrides, Theme overrides, records) for the colour tokens; other modules' tokens are left alone
    (not listed), as in cw_layout. A record is {'token', 'mode', 'value', 'status': applied | rejected, 'reason'}."""
    prim, theme, records = [], [], []
    for o in full.get("overrides") or []:
        try:
            coll, name = C.parse_ref(o["token"])
        except (CwError, KeyError, TypeError):
            continue
        if not ((coll == "Primitives" and name.startswith("color/")) or coll == "Theme"):
            continue
        rec = {"token": o["token"], "mode": o.get("mode"), "value": o.get("value"), "status": "rejected",
               "reason": None}
        records.append(rec)
        (prim if coll == "Primitives" else theme).append((name, o.get("mode"), o.get("value"), rec))
    return prim, theme, records


def _apply_primitive_overrides(x):
    """A designer may set one ramp step by hand (#RRGGBB). Identity colours change in brand.colors, and the house
    constants (white, black, transparent, the alphas; D27) do not change."""
    anchors = {_prim(r["family"], r["anchor"]) for r in x.ramps.values() if r.get("anchor")}
    for name, mode, value, rec in x.ovr_prim:
        try:
            if name in HOUSE_CONSTANTS:
                raise CwError("%s is a house constant (D27)" % name)
            if name in ("color/paper", "color/ink") or name in anchors:
                raise CwError("%s holds an identity colour; change it in brand.colors instead (D20)" % name)
            if name not in x.pal.rgba:
                raise CwError("this palette has no %s" % name)
            if not isinstance(value, str) or not _HEX_RE.match(value):
                raise CwError("a colour primitive takes a #RRGGBB value")
            hx = norm_hex(value)
            x.pal.add(name, hx)
            for r in x.ramps.values():
                for s in TW_STEPS:
                    if _prim(r["family"], s) == name:
                        r["hex"][s] = hx
                        r["note"] += " Step %d set by hand to %s." % (s, hx)
            rec["status"] = "applied"
        except CwError as e:
            rec["reason"] = str(e)


def _apply_theme_overrides(x, assign, why, names):
    """A Theme override aliases another primitive of the palette ({'alias': 'Primitives:color/...'} or a #RRGGBB
    that a palette primitive has). The contrast checks then run on the result, so a failing override is reported
    like any other failing pair (D11)."""
    for name, mode, value, rec in x.ovr_theme:
        try:
            if name not in names:
                raise CwError("this project has no Theme colour token %s" % name)
            if mode and mode not in x.modes:
                raise CwError("Theme has no mode %s" % mode)
            if C.is_alias(value):
                coll, pn = C.parse_ref(value["alias"])
                if coll != "Primitives" or pn not in x.pal.rgba:
                    raise CwError("%s is not a colour primitive of this palette" % value["alias"])
                target = pn
            elif isinstance(value, str) and _HEX_RE.match(value):
                hx = norm_hex(value)
                found = [p for p in x.pal.order if x.pal.alpha(p) == 1 and x.pal.hex(p) == hx]
                if not found:
                    raise CwError("%s is not a palette colour; alias a primitive, or add it as an identity colour"
                                  % hx)
                target = found[0]
            else:
                raise CwError("a Theme colour takes {'alias': 'Primitives:color/...'} or #RRGGBB")
            for m in ([mode] if mode else x.modes):
                assign[m][name] = target
                why[m]["override " + name] = (target, "designer override (answers.overrides)")
            rec["status"] = "applied"
        except CwError as e:
            rec["reason"] = str(e)


# ---------------------------------------------------------------------------------------------------------------
# derive()
# ---------------------------------------------------------------------------------------------------------------

ANSWERS_READ = ["brand.colors[].name/hex/from/original/exact/role/confirmed", "brand.accentShare", "neutral",
                "actions.primary", "links", "theme.dark", "contrast.target", "status.set", "shape.control",
                "layout.referenceWidths"]


def derive(answers, context=None):
    """answers (msay-answers/1, raw or completed; defaults are filled in here) -> Part with the colour
    primitives, every Theme token and the colour report (BLUEPRINT 3.3). Raises CwError on invalid answers.
    context (optional, every key optional):
      'typeSizes' or 'fontSizes'  the project's type sizes in design px (the large-text threshold, color.md 3.3);
      'type'                      a type Part (its font-size primitives give the sizes);
                                  without either, cw_type.derive(answers) is asked, then the Client-01 ladder;
      'focusRing'                 {'widthPx': 2, 'offsetPx': 2} (the ring sentence and the offset rule);
      'shadowStyles'              how many shadow styles bind color/black-alpha/10 (default 2, layout's Shadow/SM
                                  and Shadow/LG);
      'controlShape'              overrides answers.shape.control for the word 'pill' in the action descriptions."""
    errs = C.validate_answers(answers or {})
    if errs:
        raise CwError("answers are not valid: " + "; ".join(errs[:5]))
    full, used = C.apply_defaults(answers or {})
    x = _build(full, context)
    assign, why, probs, extra = {}, {}, [], {}
    for m in x.modes:
        assign[m], why[m], p, extra[m] = _assign_mode(x, m)
        probs += [dict(q, mode=m) for q in p]
    names = theme_names(x.has_accent, x.full)
    for m in x.modes:
        missing = [n for n in names if n not in assign[m]]
        if missing:
            raise CwError("internal: no colour for %s in %s" % (", ".join(missing[:4]), m))
        assign[m] = {n: assign[m][n] for n in names}
    _apply_theme_overrides(x, assign, why, names)
    rows = evaluate(assign, x.pal, x.T, x.modes)
    plc = placements(rows, x)
    # prune: keep only what a Theme token aliases in any mode (F-ARCH-5); black stays for the alphas' CSS
    used_prims = {p for m in x.modes for p in assign[m].values()} | {"color/black", "color/black-alpha/10",
                                                                       "color/black-alpha/40"}
    keep = [p for p in x.pal.order if p in used_prims]
    pdesc = _primitive_descriptions(x, assign, keep)
    prims = []
    for p in keep:
        rgba = x.pal.rgba[p]
        v = {"name": p, "type": "COLOR", "web": C.web_syntax("primitives", p),
             "scopes": ["EFFECT_COLOR"] if p == "color/black-alpha/10" else [],          # F-SCOPE-1, F-SCOPE-2
             "description": pdesc[p],
             "values": {"Value": C.hex_to_rgba(to_hex(rgba[:3]), rgba[3])}}
        prims.append(v)
    prims = C.house_sort("primitives", prims)
    tdesc = _theme_descriptions(x, assign, rows, plc)
    theme = []
    for n in names:
        theme.append({"name": n, "type": "COLOR", "web": C.web_syntax("theme", n), "scopes": theme_scopes(n),
                      "description": tdesc[n],
                      "values": {m: C.alias("Primitives", assign[m][n]) for m in x.modes}})
    theme = C.house_sort("theme", theme)
    report = _report(x, assign, why, rows, plc, probs, keep, extra, used)
    return {"variables": {"primitives": prims, "theme": theme, "responsive": [], "component": []},
            "textStyles": [], "effectStyles": [], "gridStyles": [], "report": report}


def _report(x, assign, why, rows, plc, probs, keep, extra, used_defaults):
    pal, T, modes = x.pal, x.T, x.modes
    rep = {"target": T["target"], "thresholds": {k: T[k] for k in ("text", "large", "ui")}, "modes": modes,
           "largeText": x.large, "answersRead": ANSWERS_READ,
           "defaultsUsed": [u for u in used_defaults if u.split(".")[0] in (
               "brand", "neutral", "actions", "links", "theme", "contrast", "status")]}
    # identity table with provenance (D20)
    ident = []
    for c in x.a["brand"]["colors"]:
        row = {"name": c.get("name"), "role": c.get("role"), "from": c.get("from"), "original": c.get("original"),
               "hex": norm_hex(c["hex"]) if c.get("hex") else None, "exact": c.get("exact"),
               "confirmed": c.get("confirmed"), "approximate": c.get("from") in ("CMYK", "Pantone") and
               not (c.get("from") == "Pantone" and c.get("confirmed")), "primitive": None, "snapped": None}
        if c.get("role") in ("brand", "accent") and c.get("role") in x.ramps:
            r = x.ramps[c["role"]]
            row["primitive"] = _prim(r["family"], r["anchor"])
            row["snapped"] = (r.get("source") or {}).get("snapped")
            row["onWhite"] = round(contrast(r["exactHex"], "#FFFFFF"), 2)
            row["onBlack"] = round(contrast(r["exactHex"], "#000000"), 2)
        elif c.get("role") == "paper" and x.paper_hex:
            row["primitive"] = "color/paper"
        elif c.get("role") == "ink" and x.ink_hex:
            row["primitive"] = "color/ink"
        elif c.get("role") in ("paper", "ink"):
            row["primitive"] = "color/white" if c["role"] == "paper" else "color/black"
        ident.append(row)
        # Defect 21: the Turkish lines show the document's own name; English lines prefer nameEn when given.
        label_tr = c.get("name") or c.get("hex") or c.get("role")
        label = c.get("nameEn") or label_tr
        if c.get("from") == "CMYK" and c.get("role") != "print-only":
            x.warnings.append(_msg("cmyk", "%s comes from CMYK (%s): the screen value %s is a naive conversion and "
                                           "approximate; ask the brand owner for the official HEX or RGB (D20)."
                                   % (label, c.get("original"), row["hex"]),
                                   "%s CMYK değerinden (%s) yaklaşık olarak çevrildi (%s). Marka sahibinden resmi "
                                   "ekran değerini (HEX veya RGB) isteyin." % (label_tr, c.get("original"), row["hex"])))
        if c.get("from") == "Pantone" and not c.get("confirmed"):
            x.warnings.append(_msg("pantone", "%s comes from Pantone (%s): %s is a proposed screen value; the "
                                              "designer must confirm it (D20)." % (label, c.get("original"),
                                                                                   row["hex"]),
                                   "%s Pantone ile verildi (%s); önerilen ekran değeri %s onayınızı bekliyor."
                                   % (label_tr, c.get("original"), row["hex"])))
        if row["snapped"] and row["snapped"]["hex"] != row["hex"]:
            sn = row["snapped"]
            x.warnings.append(_msg("snapped", "%s (%s) was snapped to Tailwind %s-%s %s (deltaE %s) because it was "
                                              "given as a word or picked from a site (D20)."
                                   % (label, row["hex"], sn["family"], sn["step"], sn["hex"], sn["deltaE"]),
                                   "%s (%s) kelimeyle verildiği ya da bir siteden seçildiği için en yakın Tailwind "
                                   "rengine (%s-%s, %s) yuvarlandı." % (label_tr, row["hex"], sn["family"], sn["step"],
                                                                         sn["hex"])))
        if c.get("role") == "print-only":
            x.warnings.append(_msg("print-only", "%s (%s) is print-only: it is not used on screen." % (
                label, c.get("original") or c.get("hex")), "%s (%s) yalnızca baskı için; ekranda kullanılmıyor." % (
                label_tr, c.get("original") or c.get("hex"))))
    rep["identity"] = ident
    # ramps with kept steps
    used_by = {}
    for m in modes:
        for t, p in assign[m].items():
            used_by.setdefault(p, [])
            if t not in used_by[p]:
                used_by[p].append(t)
    ramps = []
    seen = set()
    for key, r in x.ramps.items():
        if r["family"] in seen:
            continue
        seen.add(r["family"])
        steps = []
        for s in TW_STEPS:
            p = _prim(r["family"], s)
            L, c_, h = hex_to_oklch(r["hex"][s])
            steps.append({"step": s, "hex": r["hex"][s], "oklch": [round(L, 4), round(c_, 4), round(h, 2)],
                          "onWhite": round(contrast(r["hex"][s], "#FFFFFF"), 2),
                          "onBlack": round(contrast(r["hex"][s], "#000000"), 2), "kept": p in keep,
                          "usedBy": used_by.get(p, [])})
        ramps.append({"key": key, "family": r["family"], "kind": r["kind"], "anchor": r["anchor"],
                      "exactHex": r["exactHex"], "note": r["note"], "tint": r["tint"], "clipped": r["clipped"],
                      "steps": steps})
    rep["ramps"] = ramps
    rep["roles"] = [{"mode": m, "role": k, "primitive": v[0], "hex": pal.hex(v[0]), "why": v[1]}
                    for m in modes for k, v in why[m].items()]
    rep["contrast"] = rows
    rep["matrix"] = matrix(assign, pal, modes)
    # placement rules and exemptions (D25, D26)
    pl = []
    for e in plc.values():
        if e["class"] == "fail":
            continue
        pl.append({"token": e["fg"], "surface": e["bg"], "modes": list(e["verdicts"]),
                   "ratios": {m: round(v, 2) for m, v in e["ratios"].items()}, "resolution": e["resolution"],
                   "class": e["class"]})
    for m in modes:
        A = assign[m]
        if A["action/ghost/bg-hover"] == A["surface/muted"]:
            pl.append({"token": "action/ghost/bg-hover", "surface": "surface/muted", "modes": [m],
                       "ratios": {m: 1.0}, "resolution": "ghost-off-muted", "class": "house"})
        if pal.ratio(A["selection/bg"], A["surface/brand"]) < SELECTION_MIN:
            how = _selection_option_a(x, assign, m)
            pl.append({"token": "selection/bg", "surface": "surface/brand", "modes": [m],
                       "ratios": {m: round(pal.ratio(A["selection/bg"], A["surface/brand"]), 2)},
                       "resolution": "brand-sections-use " + (how or "nothing"),
                       "class": "house" if how else "fail"})
    rep["placements"] = pl
    rep["exemptions"] = [{"token": t, "reason": rs} for t, rs in (
        ("text/disabled", "disabled content is exempt (WCAG 1.4.3)"),
        ("action/disabled/fg", "disabled content is exempt"), ("action/disabled/border", "disabled, decorative"),
        ("field/border-disabled", "disabled, decorative"), ("border/subtle", "decorative hairline"),
        ("border/default", "decorative divider"),
        ("action/secondary/border", "decorative: the label identifies the button (1.4.11)"),
        ("action/secondary/border-hover", "decorative: the background change also marks the hover"))]
    # checks beyond WCAG pairs
    checks = {"monotonic": [], "equal": [], "selection": []}
    for m in modes:
        A = assign[m]
        for a in ("primary", "secondary", "ghost"):
            vals = [pal.ratio(A["action/%s/fg" % a], A["action/%s/%s" % (a, b)], A["surface/page"])
                    for b in ("bg", "bg-hover", "bg-pressed")]
            mono = (vals[0] > vals[1] > vals[2]) or (vals[0] < vals[1] < vals[2])
            checks["monotonic"].append({"mode": m, "action": a, "ratios": [round(v, 2) for v in vals], "ok": mono})
            if not mono:
                x.warnings.append(_msg("monotonic", "%s: the %s button label contrast does not move one way from "
                                                    "rest to hover to pressed (%s)." % (
                                                        m, a, ", ".join(C.fmt(v, 2) for v in vals)),
                                       "%s: %s butonun etiket kontrastı hover ve pressed durumlarında tek yönde "
                                       "değişmiyor." % (m, a)))
        tp, ts = pal.ratio(A["text/primary"], A["surface/page"]), pal.ratio(A["text/secondary"], A["surface/page"])
        if tp < ts:
            x.warnings.append(_msg("hierarchy", "%s: text/primary (%s:1) is lighter than text/secondary (%s:1) on "
                                                "surface/page, so the text hierarchy collapses; a darker ink would "
                                                "restore it." % (m, C.fmt(tp, 2), C.fmt(ts, 2)),
                                   "%s: text/primary (%s:1), text/secondary rengine göre (%s:1) daha açık; metin "
                                   "hiyerarşisi bozuluyor. Daha koyu bir mürekkep (ink) rengi bunu düzeltir."
                                   % (m, C.fmt(tp, 2), C.fmt(ts, 2))))
        for s in ("surface/page", "surface/subtle", "surface/muted", "surface/raised", "surface/inverse"):
            v = pal.ratio(A["selection/bg"], A[s])
            checks["selection"].append({"mode": m, "surface": s, "ratio": round(v, 2), "ok": v >= SELECTION_MIN})
        for a, b in (("surface/brand", "surface/inverse"), ("text/link-hover", "text/link"),
                     ("surface/brand", "surface/page")):
            v = pal.ratio(A[a], A[b])
            checks["equal"].append({"mode": m, "a": a, "b": b, "ratio": round(v, 2)})
            if a == "surface/brand" and b == "surface/inverse" and v < 1.2:
                x.warnings.append(_msg("brand-inverse", "%s: surface/brand is nearly surface/inverse (%s:1); brand "
                                                        "and inverse sections look alike." % (m, C.fmt(v, 2)),
                                       "%s: surface/brand ile surface/inverse neredeyse aynı (%s:1); marka ve ters "
                                       "bölümler birbirine benziyor." % (m, C.fmt(v, 2))))
            if a == "surface/brand" and b == "surface/page" and v < 1.2:
                x.warnings.append(_msg("brand-page", "%s: surface/brand is nearly surface/page (%s:1); brand sections "
                                                     "do not stand out from the page." % (m, C.fmt(v, 2)),
                                       "%s: surface/brand sayfa zeminine çok yakın (%s:1); marka bölümleri sayfadan "
                                       "ayrışmıyor." % (m, C.fmt(v, 2))))
            if a == "text/link-hover" and v < LINK_HOVER_MIN:
                x.warnings.append(_msg("link-hover", "%s: text/link-hover is close to text/link (%s:1), so the "
                                                     "hover is hard to see." % (m, C.fmt(v, 2)),
                                       "%s: bağlantının hover rengi normal rengine çok yakın (%s:1); hover durumu "
                                       "zor fark edilir." % (m, C.fmt(v, 2))))
    if x.brand_hex and "danger" in x.ramps:
        hb, hd = hex_to_oklch(x.brand_hex)[2], hex_to_oklch(tw_hex(x.ramps["danger"]["family"], 500))[2]
        if hex_to_oklch(x.brand_hex)[1] >= ACHROMATIC_CHROMA and hue_distance(hb, hd) < 15:
            x.warnings.append(_msg("brand-danger", "The brand hue is close to the error red: error messages may read "
                                                   "as brand accents.",
                                   "Marka rengi hata kırmızısına çok yakın; hata mesajları marka vurgusu gibi "
                                   "okunabilir."))
    rep["checks"] = checks
    # failures that need a designer decision (D11: a failing pair blocks the build)
    fails = [dict(q) for q in probs]
    for e in plc.values():
        if e["class"] == "fail":
            fails.append(_msg("contrast", "%s on %s is %s (needs %s) in %s; no placement rule can cover it." % (
                e["fg"], e["bg"], ", ".join(C.fmt(v, 2) for v in e["ratios"].values()), _needs(e["kind"], T),
                " and ".join(e["verdicts"])), "%s, %s üzerinde %s:1 (gereken %s); kararınız gerekiyor." % (
                e["fg"], e["bg"], C.fmt(min(e["ratios"].values()), 2), _needs(e["kind"], T)),
                token=e["fg"], surface=e["bg"], modes=list(e["verdicts"])))
    for p in pl:
        if p["class"] == "fail":
            fails.append(_msg("selection-brand", "selection/bg is invisible on surface/brand and neither "
                                                 "selection:bg-inverse nor selection:bg-page works there (UD-4).",
                              "Seçim rengi marka yüzeyinde görünmüyor ve inverse/page alternatifi de çalışmıyor.",
                              token="selection/bg", surface="surface/brand", modes=p["modes"]))
    rep["failures"] = fails
    confirm = [p for p in pl if p["class"] == "confirm"]
    rep["confirm"] = [_msg("placement", "%s: %s %s (%s); accept this placement rule%s (D11)." % (
        p["token"], RESOLUTION_WORDS.get(p["resolution"], p["resolution"]), p["surface"],
        ", ".join("%s %s:1" % (m, C.fmt(v, 2)) for m, v in p["ratios"].items()),
        # no palette step clears every surface for the ring (defect 17): a two-tone ring is the component remedy
        "; no palette colour clears 3:1 on every surface, so a two-tone ring in the components is the other way"
        if p["token"] == "focus/ring" else " or change the colour"),
        _confirm_tr(p), token=p["token"], surface=p["surface"], modes=p["modes"], trAccepted=_accepted_tr(p))
        for p in confirm]
    merged = {}
    for m in modes:
        for c_ in extra[m].get("confirm", []):
            e = merged.setdefault((c_["code"], c_["text"]), dict(c_, modes=[]))
            e["modes"].append(m)
    rep["confirm"] += list(merged.values())
    rep["overrides"] = x.ovr_records
    # structured items for programs and the English CLI summary; Turkish strings for the designer's report
    # (cw_report lists a part's string warnings under the open items, like the type and layout modules' warnings)
    rep["warningItems"] = x.warnings
    rep["warnings"] = [w["tr"] for w in x.warnings] + \
        ["Onay gerekiyor: " + c_["tr"] for c_ in rep["confirm"]] + \
        ["Karar gerekiyor: " + f["tr"] for f in rep["failures"]]
    return rep


RESOLUTION_WORDS = {"keep-off": "keep focusable elements off", "large-only": "large text only on",
                    "large-only-there": "large text only on", "do-not-place": "do not place it on",
                    "use-instead": "use text/secondary instead on"}


def _confirm_tr(p):
    r = min(p["ratios"].values())
    if p["token"] == "focus/ring":
        # Defect 17: a keep-off rule exists only when no palette step clears 3:1 on every surface (the ring pick
        # above tries them all), so "choose another ring colour" would lead nowhere; offer what does work.
        return ("Odak halkası %s üzerinde %s:1, 3:1 eşiğinin altında ve paletteki hiçbir renk her yüzeyde 3:1'i "
                "geçmiyor. Önerilen: bu yüzeyde odaklanabilir öğe kullanmama kuralını onaylayın. Bu yüzeyde "
                "odaklanabilir öğe gerekirse bileşen aşamasında iki tonlu halka kullanılabilir (içte sayfa rengi, "
                "dışta halka rengi)." % (p["surface"], C.fmt(r, 2)))
    if p["resolution"] == "large-only":
        return "%s, %s üzerinde %s:1; yalnızca büyük metin için yeterli. Onaylayın ya da rengi değiştirin." % (
            p["token"], p["surface"], C.fmt(r, 2))
    return "%s, %s üzerinde %s:1; yerleşim kuralını onaylayın ya da rengi değiştirin." % (
        p["token"], p["surface"], C.fmt(r, 2))


def _accepted_tr(p):
    """The rule of _confirm_tr as a statement, with no request in it: what the preview and the report print once the
    rule is accepted (answers contrast.accepted). A sentence that still asks "onaylayın" under the heading of an
    accepted rule contradicts itself (self-review item 2)."""
    r = min(p["ratios"].values())
    if p["token"] == "focus/ring":
        return ("Odak halkası %s üzerinde %s:1 ile 3:1 eşiğinin altında kalıyor; bu yüzeyde odaklanabilir öğe "
                "kullanılmaz. Gerekirse bileşen aşamasında iki tonlu halka kullanılabilir (içte sayfa rengi, dışta "
                "halka rengi)." % (p["surface"], C.fmt(r, 2)))
    if p["resolution"] == "large-only":
        return "%s, %s üzerinde %s:1; yalnız büyük metinde kullanılır." % (p["token"], p["surface"], C.fmt(r, 2))
    return "%s, %s üzerinde %s:1; açıklamasına yazılan yerleşim kuralı geçerlidir." % (
        p["token"], p["surface"], C.fmt(r, 2))


# ---------------------------------------------------------------------------------------------------------------
# Helpers for other modules
# ---------------------------------------------------------------------------------------------------------------

def _theme_alias_target(part_or_model, token, mode="Light"):
    if "collections" in part_or_model:
        theme = C.collection_by_role(part_or_model, "theme")["variables"]
        prims = C.collection_by_role(part_or_model, "primitives")["variables"]
    else:
        theme = part_or_model["variables"]["theme"]
        prims = part_or_model["variables"]["primitives"]
    tv = next((v for v in theme if v["name"] == token), None)
    if tv is None:
        raise CwError("no Theme:%s" % token)
    val = tv["values"].get(mode) or tv["values"][sorted(tv["values"])[0]]
    if not C.is_alias(val):
        return val
    _, pname = C.parse_ref(val["alias"])
    pv = next((v for v in prims if v["name"] == pname), None)
    if pv is None:
        raise CwError("Theme:%s aliases the missing %s" % (token, pname))
    return pv["values"]["Value"]


def accent_hex(part_or_model):
    """The brand accent colour (what surface/brand aliases in Light) as #RRGGBB. Client-01: #FF6900."""
    return C.rgba_to_hex(_theme_alias_target(part_or_model, "surface/brand"))


def grid_tint(part_or_model, alpha=0.1, decimals=2):
    """The layout grid colour: the brand accent at 10% (D27), channels rounded to 2 decimals as Client-01's grid
    styles store it ({'r': 1, 'g': 0.41, 'b': 0, 'a': 0.1}). The layout module owns the grid style itself."""
    r, g, b = parse_hex(accent_hex(part_or_model))
    q = lambda v: float(C.fmt(round(v, decimals), decimals))  # noqa: E731
    out = {"r": q(r), "g": q(g), "b": q(b), "a": float(alpha)}
    return {k: (int(v) if v == int(v) else v) for k, v in out.items()}


def check_model(model, target="AA"):
    """Contrast of a model's Theme (any source, e.g. figma-model.json after the round trip): every intended pair in
    every Theme mode, plus the pairs below their minimum and whether the token's description names the surface
    (D26). Returns {'rows': {mode: [row]}, 'below': [...], 'undocumented': [...]}."""
    theme = C.collection_by_role(model, "theme")
    modes = theme["modes"]
    pal = Palette()
    index = C.var_index(model)
    coll_modes = {c["name"]: c["modes"] for c in model["collections"]}
    assign = {m: {} for m in modes}
    for v in theme["variables"]:
        if v["type"] != "COLOR":
            continue
        for m in modes:
            tv, val = C.resolve(model, C.ref("Theme", v["name"]), (m,), index, coll_modes)
            key = "%s:%s" % (tv["name"], C.fmt(val["a"], 4))
            pal.rgba[key] = (val["r"], val["g"], val["b"], val["a"])
            assign[m][v["name"]] = key
    T = thresholds(target)
    rows = evaluate(assign, pal, T, modes)
    below, undoc = [], []
    desc = {v["name"]: v["description"] for v in theme["variables"]}
    for m, rs in rows.items():
        for r_ in rs:
            if r_["verdict"] in ("pass", "exempt", "info"):
                continue
            below.append(dict(r_, mode=m))
            d = desc.get(r_["fg"], "")
            short = r_["bg"].split("/")[-1]
            if r_["bg"] not in d and not (r_["bg"] == "surface/page" and "large sizes only" in d) and \
                    not (r_["fg"] == "text/brand" and "large sizes only" in d) and short not in d:
                undoc.append({"mode": m, "fg": r_["fg"], "bg": r_["bg"], "ratio": r_["ratio"]})
    return {"rows": rows, "below": below, "undocumented": undoc}


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

EXTRACT_HELP = """Identity document -> colour table: extraction checklist (D20; references/color.md)

1. Find the colour pages (often "Colour", "Renk", "Kurumsal renkler", "Color palette") and the usage notes.
2. For every colour, copy exactly what the document states, value by value:
   name | Pantone | CMYK | RGB | HEX | RAL or other | usage notes (primary, secondary, backgrounds, text, print only)
3. Screen value, in this order of preference:
   a. the document's own HEX, else its RGB (convert RGB with: cw_color.py convert --rgb R,G,B);
   b. Pantone only: use the document's digital equivalent if it states one; otherwise propose an approximation
      and mark it from=Pantone, confirmed=false - the designer must confirm it;
   c. CMYK only: never convert silently. Run cw_color.py convert --cmyk C,M,Y,K, show the hex as APPROXIMATE,
      and tell the designer to ask the brand owner for the official HEX or RGB.
4. Propose a role per colour from the usage notes, then confirm every role with the designer:
   brand (exactly one) | accent (optional second colour) | paper (page colour) | ink (text and dark surfaces) |
   print-only (not on screen; listed in the report).
5. Record each colour in answers.json brand.colors:
   {"name", "hex" (#RRGGBB), "from" (HEX|RGB|CMYK|Pantone|picked|described), "original" (as written),
    "exact" (true for document or typed values), "role", "confirmed"}.
6. Note the brand share if the document gives one (for example 60/30/10): rare ~10%, moderate ~30%, dominant ~60%.
7. Also note type and tone guidance (typefaces, weights, "warm", "technical") as pre-filled interview answers.
8. Show the designer the table (name, source value, screen hex, approximate yes/no, proposed role) and confirm.
"""


def _parse_nums(text, n, what):
    parts = [p for p in re.split(r"[,/ ]+", (text or "").strip()) if p]
    if len(parts) != n:
        raise CwError("%s needs %d numbers, got %r" % (what, n, text))
    try:
        return [float(p) for p in parts]
    except ValueError:
        raise CwError("%s needs numbers, got %r" % (what, text))


def _describe_colour(hx, approx=None):
    L, c, h = hex_to_oklch(hx)
    nt = nearest_tailwind(hx)
    return {"hex": hx, "rgb": [int(round(v * 255)) for v in parse_hex(hx)], "oklch": oklch_css(hx),
            "onWhite": round(contrast(hx, "#FFFFFF"), 2), "onBlack": round(contrast(hx, "#000000"), 2),
            "family": family_ranking(hx)[0], "word": colour_word(hx),
            "nearestTailwind": "%s-%s %s (deltaE %s)" % (nt["family"], nt["step"], nt["hex"], C.fmt(nt["deltaE"], 4)),
            "approximate": approx}


def _cmd_convert(args):
    given = [a for a in (args.hex, args.rgb, args.cmyk) if a]
    if len(given) != 1:
        raise CwError("give exactly one of --hex, --rgb, --cmyk")
    approx = None
    if args.hex:
        hx = norm_hex(args.hex)
    elif args.rgb:
        vals = _parse_nums(args.rgb, 3, "--rgb")
        if any(not 0 <= v <= 255 for v in vals):
            raise CwError("--rgb values run from 0 to 255")
        hx = to_hex([v / 255 for v in vals])
    else:
        c, m, y, k = _parse_nums(args.cmyk, 4, "--cmyk")
        hx = cmyk_to_hex(c, m, y, k)
        approx = ("CMYK %s/%s/%s/%s converted without a print profile: APPROXIMATE. Ask the brand owner for the "
                  "official screen value (HEX or RGB) (D20)." % tuple(C.fmt(v) for v in (c, m, y, k)))
    d = _describe_colour(hx, approx)
    if args.json:
        print(json.dumps(d, ensure_ascii=False))
    else:
        print("%s  rgb(%s)  %s" % (d["hex"], ", ".join(map(str, d["rgb"])), d["oklch"]))
        print("contrast: %s:1 on white, %s:1 on black" % (C.fmt(d["onWhite"], 2), C.fmt(d["onBlack"], 2)))
        print("family: %s (word: %s); nearest Tailwind v4: %s" % (d["family"], d["word"], d["nearestTailwind"]))
        if approx:
            print("WARNING: " + approx)
    return 0


def _cmd_ramp(args):
    colour = {"hex": norm_hex(args.hex), "from": "described" if args.snap else "HEX", "exact": not args.snap}
    r = brand_ramp("brand", colour, {"neutral": None})
    rows = []
    for s in TW_STEPS:
        hx = r["hex"][s]
        L, c, h = hex_to_oklch(hx)
        rows.append({"step": s, "hex": hx, "oklch": [round(L, 4), round(c, 4), round(h, 2)],
                     "onWhite": round(contrast(hx, "#FFFFFF"), 2), "onBlack": round(contrast(hx, "#000000"), 2),
                     "exact": s == r["anchor"], "clipped": s in r["clipped"]})
    out = {"family": r["family"], "kind": r["kind"], "anchor": r["anchor"], "note": r["note"],
           "snapped": (r.get("source") or {}).get("snapped"), "steps": rows}
    if args.json:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    print("color/%s/*  (%s)  the colour sits on step %s" % (r["family"], r["kind"], r["anchor"]))
    if out["snapped"]:
        print("snapped: %s" % out["snapped"])
    for row in rows:
        print("  %-4s %s  L %.3f C %.3f h %6.1f   white %5.2f  black %5.2f%s%s" % (
            row["step"], row["hex"], row["oklch"][0], row["oklch"][1], row["oklch"][2], row["onWhite"],
            row["onBlack"], "  <- exact colour" if row["exact"] else "", "  (chroma clipped)" if row["clipped"]
            else ""))
    print(r["note"])
    return 0


def _summary(part, verbose=False):
    rep = part["report"]
    v = part["variables"]
    lines = ["colour: %d primitives, %d Theme tokens, modes %s, target %s, large text %spx (desktop >= %spx tall)" % (
        len(v["primitives"]), len(v["theme"]), "/".join(rep["modes"]), rep["target"],
        C.fmt(rep["largeText"]["sizePx"]), rep["largeText"]["desktopMinHeightPx"])]
    for r in rep["ramps"]:
        kept = [str(s["step"]) for s in r["steps"] if s["kept"]]
        lines.append("  %s (%s%s): %s" % (r["family"], r["kind"], ", exact on %s" % r["anchor"] if r["anchor"] else "",
                                          " ".join(kept) or "-"))
    below = sum(1 for m in rep["contrast"].values() for r in m if r["verdict"] in ("fail", "large text only"))
    total = sum(len(m) for m in rep["contrast"].values())
    lines.append("pairs: %d checked, %d below the minimum (each covered by a placement rule unless listed below)" % (
        total, below))
    for p in rep["placements"]:
        lines.append("  rule %s on %s: %s (%s)" % (p["token"], p["surface"], p["resolution"], p["class"]))
    for w in rep["warningItems"]:
        lines.append("warning: " + w["text"])
    for c_ in rep["confirm"]:
        lines.append("confirm: " + c_["text"])
    for f in rep["failures"]:
        lines.append("FAILURE: " + f["text"])
    if verbose:
        for t in v["theme"]:
            lines.append("  %s = %s  | %s" % (t["name"], " / ".join(a["alias"].split(":")[1] for a in
                                                                     t["values"].values()), t["description"]))
    text = "\n".join(lines)
    if not verbose and len(text) > 3900:
        text = text[:3800] + "\n... (cut; use --verbose)"
    return text


def _cmd_derive(args):
    answers = C.load_json(args.answers)
    context = C.load_json(args.context) if args.context else None
    part = derive(answers, context)
    if args.out:
        C.save_json(args.out, part)
    if args.json:
        print(C.dumps_json(part))
    else:
        print(_summary(part, args.verbose))
    return 1 if part["report"]["failures"] else 0


def _main(argv=None):
    ap = argparse.ArgumentParser(prog="cw_color.py", description="msay-design colour module (colour science, "
                                                                  "palette and Theme derivation, contrast).")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("extract-help", help="print the identity-document extraction checklist")
    p = sub.add_parser("convert", help="convert one colour: hex, OKLCH, contrast, nearest Tailwind colour")
    p.add_argument("--hex", help="#RRGGBB")
    p.add_argument("--rgb", help="R,G,B (0-255)")
    p.add_argument("--cmyk", help="C,M,Y,K in percent; the result is APPROXIMATE (no print profile)")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("ramp", help="the 50-950 ramp of a colour and the step it sits on")
    p.add_argument("--hex", required=True)
    p.add_argument("--snap", action="store_true", help="snap to the nearest Tailwind v4 colour (colours given as "
                                                       "words or picked from a site only, D20)")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("derive", help="run the colour derivation on an answers file")
    p.add_argument("answers")
    p.add_argument("--context", help="JSON with fontSizes, focusRing, shadowStyles, controlShape")
    p.add_argument("--out", help="write the Part as JSON")
    p.add_argument("--json", action="store_true", help="print the whole Part")
    p.add_argument("--verbose", action="store_true")
    sub.add_parser("selftest", help="run the module selftest")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "extract-help":
            print(EXTRACT_HELP.rstrip())
            return 0
        if args.cmd == "convert":
            return _cmd_convert(args)
        if args.cmd == "ramp":
            return _cmd_ramp(args)
        if args.cmd == "derive":
            return _cmd_derive(args)
        if args.cmd == "selftest":
            ok, detail = selftest()
            print(("ok: " if ok else "FAILED: ") + detail)
            return 0 if ok else 1
        ap.print_help()
        return 2
    except CwError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


# ---------------------------------------------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------------------------------------------

CLIENT01_PALETTE = {"neutral": {50: "#FAFAFA", 100: "#F5F5F5", 200: "#E5E5E5", 300: "#D4D4D4", 400: "#A1A1A1",
                          500: "#737373", 600: "#525252", 700: "#404040", 800: "#262626"},
              "orange": {500: "#FF6900", 600: "#F54900", 700: "#CA3500"}, "red": {500: "#FB2C36", 600: "#E7000B"}}


def selftest():
    """(ok, detail): the Tailwind table against Client-01's hex values, OKLab round trips, WCAG numbers of the Client-01
    board, CMYK, ramps, and a derivation of the Client-01 anchor answers."""
    fails, n = [], [0]

    def eq(got, want, what):
        n[0] += 1
        if got != want:
            fails.append("%s: got %r, want %r" % (what, got, want))

    for fam, steps in CLIENT01_PALETTE.items():
        for s, hx in steps.items():
            eq(tw_hex(fam, s), hx, "tailwind %s-%s" % (fam, s))
    for hx in ("#C8552D", "#2E5BFF", "#00C2A8", "#111111", "#FAF3E6", "#4F2D1F"):
        eq(oklch_to_hex(*hex_to_oklch(hx), method="clip"), hx, "round trip " + hx)
    eq(C.fmt(contrast("#737373", "#FFFFFF"), 2), "4.74", "tertiary on white")
    eq(C.fmt(contrast("#F54900", "#F5F5F5"), 2), "3.3", "orange-600 on muted")
    eq(C.fmt(contrast("#000000", "#FF6900"), 2), "7.27", "black on orange-500")
    eq(C.fmt(contrast_rgb(composite((0, 0, 0), 0.1, (1, 1, 1)), (1, 1, 1)), 2), "1.25", "hairline over white")
    eq(cmyk_to_hex(0, 0, 0, 0), "#FFFFFF", "cmyk white")
    eq(cmyk_to_hex(0, 72, 90, 12), "#E03F16", "cmyk naive")
    g = generated_ramp("brand", "#C8552D", "orange")
    eq(g["hex"][g["anchor"]], "#C8552D", "exact on its step")
    Ls = [hex_to_oklch(g["hex"][s])[0] for s in TW_STEPS]
    eq(all(Ls[i] > Ls[i + 1] for i in range(len(Ls) - 1)), True, "ramp lightness falls")
    eq(family_ranking("#2E5BFF")[0], "blue", "family of #2E5BFF")
    eq(family_ranking("#00C2A8")[0], "teal", "family of #00C2A8")
    try:
        answers = {"format": C.ANSWERS_FORMAT, "project": {"name": "Client-01"},
                   "brand": {"colors": [{"name": "Orange", "hex": "#FF6900", "from": "described", "exact": False,
                                         "role": "brand", "confirmed": True}]},
                   # Client-01's own answers; the agency defaults differ on these three since 2026-12-07
                   "neutral": "pure", "actions": {"primary": "ink"}, "links": "ink"}
        part = derive(answers)
        v = part["variables"]
        eq(len(v["primitives"]), 19, "Client-01 anchor primitives")
        eq(len(v["theme"]), 56, "Client-01 anchor Theme tokens")
        eq(part["report"]["failures"], [], "Client-01 anchor failures")
        eq(accent_hex(part), "#FF6900", "accent_hex")
        eq(grid_tint(part), {"r": 1, "g": 0.41, "b": 0, "a": 0.1}, "grid tint")
    except CwError as e:
        fails.append("derive raised: %s" % e)
    return (not fails), ("%d checks" % n[0] if not fails else "; ".join(fails[:6]))


if __name__ == "__main__":
    sys.exit(_main())
