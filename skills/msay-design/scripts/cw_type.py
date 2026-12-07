#!/usr/bin/env python3
"""msay-design typography: type scale, text styles, stand-ins and font inspection.

Rules: BLUEPRINT D7 (roles, styles, case, tracking, floor), D8 (weights), D9 (optical sizing), D17 (stand-ins),
D28 (font files), D30 (small-text order); type.md parts 1, 2, 4 and 5 (rule ids F-*, P-*, T-C*); layout.md 2.2 and
3 (the scaling bands behind the floor and the large-text threshold).

derive(answers, context=None) -> Part
    variables.primitives   font-family, font-weight, font-size, line-height, letter-spacing: only the values the
                           roles use (F-13), scopes [] (F-14), WEB syntax = CSS name or CSS value (F-10, F-15)
    variables.responsive   font-family/<role>, font-weight/<role>, font-size/<role>/<size>, line-height/<role>/<size>,
                           each aliasing a primitive in every mode Desktop, Tablet, Mobile (F-2, F-4, F-17)
    textStyles             the 21 styles, each bound to the four tokens of its own role (F-6, F-20, F-21)
    fonts                  the model.fonts entries (BLUEPRINT 3.2), with the stand-in picked here (D17)
    report                 the scale per mode in px and rem, the small-text floor and its invariant (D30), the
                           large-text threshold (P-14), stand-ins, the optical-sizing policy (D9), overrides, notes for
                           the designer (Turkish, keys ending in Tr) and the type checks (T-C01..T-C10)

context (every key optional):
    smallTextFloor  codegen floor; default cw_common.HOUSE_SMALL_TEXT_FLOOR (D30). CLIENT01_CONTEXT keeps Client-01's.
    opticalSizing   "none" (D9; the default when a web family has an opsz axis), "auto", or "open" (Client-01: the
                    decision was open, nothing is written).
    purposes        {role: text}      project wording for the font-family role descriptions (P-12)
    leads           {style: text}     project wording for the text-style leads (P-12)
    characters      {family: character}   the stand-in character of a family (CHARACTERS)
    figmaStyles     {family: [style names]}, or the probe result list itself: what the Figma font probe found;
                    text styles then use Figma's own style names (Semi Bold or SemiBold) and only probed weights
    containers      {mode: px}        grid/container per mode from the layout module (Display/XL fit data)
    inspect         False: never read the font files named in the answers (default True)
    headline        the hero headline (P-13): its longest word, with punctuation, is the Display/XL test word

CLI (each command has --help):
    inspect FILE|DIR... [--json]                 read TTF, OTF, TTC or WOFF files: family, styles, weights, axes
    derive ANSWERS [--context F|--client01] [--probe F] [--out F]   the type part and a compact summary
    table ANSWERS [--lang tr|en]                 the type scale per mode as a Markdown table
    standins [--character C] [--json]            the stand-in table (D17)
    probe-js [FAMILY...] [--answers F]           use_figma code that lists the styles Figma has for each family
    apply-probe ANSWERS PROBE [--out F]          set availableInFigma (and static weights) from a probe result
    fit-js ANSWERS --headline TEXT               use_figma code that measures the Display/XL test word (T-C14)
    fit-check ANSWERS RESULT                     judge the measured widths: about 95% on Desktop, scrollbar spare
    selftest                                     run the module selftest
Exit codes: 0 ok; 1 checks failed or some font files could not be read; 2 input error.

Python 3 standard library only. fontTools is used for WOFF2 when it is installed; it is never required.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
import struct
import sys
import zlib
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # also under python3 -I (no script folder)
import cw_common as C  # noqa: E402
from cw_tailwind import font_stack_plain  # noqa: E402

CwError = C.CwError

# ---------------------------------------------------------------------------------------------------------------
# Fixed conventions: the "same hand" (type.md part 1)
# ---------------------------------------------------------------------------------------------------------------

ROLES = list(C.TYPE_ROLES)                       # F-7: display, heading, body, label, overline, mono
MODES = list(C.BAND_MODES)                       # Desktop, Tablet, Mobile (Figma order)
SIZES = {                                        # F-8: size codes per role, largest first
    "display": ["xl", "lg", "md"],
    "heading": ["2xl", "xl", "lg", "md", "sm", "xs"],
    "body": ["xl", "lg", "md", "sm", "xs"],
    "label": ["lg", "md", "sm"],
    "overline": ["md", "sm"],
    "mono": ["md", "sm"],
}


def style_name(role, size):
    """('heading', '2xl') -> 'Heading/2XL' (F-10)."""
    return "%s/%s" % (role.capitalize(), size.upper())


def style_parts(name):
    """'Heading/2XL' -> ('heading', '2xl')."""
    role, size = name.split("/")
    return role.lower(), size.lower()


STYLE_NAMES = [style_name(r, s) for r in ROLES for s in SIZES[r]]          # the 21 text styles (D7)


def project_roles(has_mono):
    """The type roles a project has: all six with a monospace family, five without one. The owner's decision of
    2026-12-07: a project that names no monospace family gets no mono role, so no Mono styles and no mono tokens."""
    return [r for r in ROLES if r != "mono" or has_mono]


def project_styles(has_mono):
    """The text styles of a project in house order: 21 with a monospace family, 19 without one."""
    return [style_name(r, s) for r in project_roles(has_mono) for s in SIZES[r]]
ROLE_GROUPS = ("font-family", "font-weight", "font-size", "line-height")  # Responsive type groups (F-2)
PRIMITIVE_GROUPS = ("font-family", "font-weight", "font-size", "line-height", "letter-spacing")   # F-1
GROUP_SCOPES = {"font-family": ["FONT_FAMILY"], "font-weight": ["FONT_WEIGHT"], "font-size": ["FONT_SIZE"],
                "line-height": ["LINE_HEIGHT"]}                           # F-18; primitives are [] (F-14)

# Desktop sizes of every style: the Client-01 values (P-8), the anchor of the scale options.
DESKTOP = {
    ("display", "xl"): 192, ("display", "lg"): 128, ("display", "md"): 96,
    ("heading", "2xl"): 64, ("heading", "xl"): 48, ("heading", "lg"): 40, ("heading", "md"): 32,
    ("heading", "sm"): 24, ("heading", "xs"): 20,
    ("body", "xl"): 24, ("body", "lg"): 20, ("body", "md"): 16, ("body", "sm"): 14, ("body", "xs"): 12,
    ("label", "lg"): 16, ("label", "md"): 14, ("label", "sm"): 12,
    ("overline", "md"): 14, ("overline", "sm"): 12,
    ("mono", "md"): 14, ("mono", "sm"): 12,
}
# The ladder the band steps count on: Client-01's font-size primitives (P-8). Steps are positions on this list.
LADDER = [12, 14, 16, 18, 20, 24, 28, 32, 36, 40, 44, 48, 56, 64, 80, 96, 128, 192]

# Display scale options (type.md 5.1 item 8, "typographic contrast"): Desktop display sizes move k ladder steps
# down from the anchor; Tablet is two steps below Desktop; no display size goes below Heading/2XL in its mode,
# which puts every display size at 48 on Mobile, as in Client-01 (P-8, open question 5).
DISPLAY_SCALES = {"high": 0, "medium": 1, "low": 2}

# direction.tone -> the type options it pre-selects (BLUEPRINT 3.1: tone drives the type-scale and tracking
# options). minimal is the anchor and reproduces Client-01 exactly.
TONE_TYPE = {
    "minimal":   {"displayScale": "high",   "trackingShift": 0, "sansCharacter": "neo-grotesk"},
    "technical": {"displayScale": "low",    "trackingShift": 0, "sansCharacter": "neo-grotesk"},
    "editorial": {"displayScale": "medium", "trackingShift": 1, "sansCharacter": "grotesk"},
    "warm":      {"displayScale": "medium", "trackingShift": 1, "sansCharacter": "humanist"},
    "playful":   {"displayScale": "high",   "trackingShift": 1, "sansCharacter": "geometric"},
}

# Letter spacing (F-28): six named steps with fixed values, so a name means the same in every project.
TRACKING_STEPS = [("tightest", -4), ("tighter", -3), ("tight", -2), ("snug", -1), ("normal", 0), ("wide", 8)]
TRACKING_ORDER = [n for n, _ in TRACKING_STEPS]
TIGHT_LADDER = ["tightest", "tighter", "tight", "snug", "normal"]
TRACKING_BASE = {   # P-10: Client-01's assignment; every other style is normal, the overlines wide
    "Display/XL": "tightest", "Display/LG": "tightest", "Display/MD": "tighter",
    "Heading/2XL": "tighter", "Heading/XL": "tighter", "Heading/LG": "tight", "Heading/MD": "tight",
    "Heading/SM": "snug", "Heading/XS": "snug", "Body/XL": "snug",
}
# Steps toward normal per face class of the role (P-10 and 5.3: values are starting points per face; serif faces
# need less negative tracking, monospaced faces none). Added to the tone shift, capped at normal.
CLASS_TRACKING_SHIFT = {"sans": 0, "serif": 1, "mono": 4}

# Weights (D8; P-7): the conventional baseline is "standard"; "lighter" (Client-01) is one notch lighter on every
# role, "bolder" one notch heavier.
WEIGHT_STANDARD = {"display": 600, "heading": 500, "body": 400, "label": 500, "overline": 500, "mono": 400}
WEIGHT_NOTCH = {"standard": 0, "lighter": -100, "bolder": 100}
WEIGHT_NAMES = {100: "thin", 200: "extralight", 300: "light", 400: "regular", 500: "medium", 600: "semibold",
                700: "bold", 800: "extrabold", 900: "black"}     # Figma names; CSS regular -> normal (F-10)
WEIGHT_BY_NAME = {v: k for k, v in WEIGHT_NAMES.items()}
WEIGHT_STYLES = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold",
                 700: "Bold", 800: "ExtraBold", 900: "Black"}    # named instances (F-20)
STYLE_WEIGHT = {"thin": 100, "hairline": 100, "extralight": 200, "ultralight": 200, "light": 300, "regular": 400,
                "normal": 400, "book": 400, "roman": 400, "medium": 500, "semibold": 600, "demibold": 600,
                "bold": 700, "extrabold": 800, "ultrabold": 800, "black": 900, "heavy": 900}

BODY_PAIRS = {12: 16, 14: 20, 16: 24, 18: 28, 20: 28, 24: 32}   # F-25: fixed size / line-height pairs

PURPOSES = {   # P-12: role family purposes; project words such as "the project mark" are dropped
    "display": "Hero and statement lines.",
    "heading": "Section and card headings.",
    "body": "Paragraphs and descriptions.",
    "label": "Buttons, links, navigation and form text.",
    "overline": "Eyebrows, tags and index numbers.",
    "mono": "Technical labels and data.",
}
LEADS = {   # P-12: style leads in the fixed slot of F-21; "tags" belongs to Overline only (T-C16, R3-02)
    "Display/XL": "Hero headline, the largest display size.",
    "Display/LG": "Section statement headline.",
    "Display/MD": "Secondary statement headline.",
    "Heading/2XL": "Largest heading.",
    "Heading/XL": "Section heading.",
    "Heading/LG": "Sub-section and card heading.",
    "Heading/MD": "Card and list heading.",
    "Heading/SM": "Small heading.",
    "Heading/XS": "Smallest heading.",
    "Body/XL": "Lead paragraph.",
    "Body/LG": "Large body copy and descriptions.",
    "Body/MD": "Default body copy.",
    "Body/SM": "Secondary copy, helper text and credits.",
    "Body/XS": "Fine print and legal notes.",
    "Label/LG": "Large buttons and inputs.",
    "Label/MD": "Default buttons, links and navigation.",
    "Label/SM": "Small buttons and field labels.",
    "Overline/MD": "Eyebrow above titles.",
    "Overline/SM": "Small eyebrow, tags and index numbers.",
    "Mono/MD": "Technical data and values.",
    "Mono/SM": "Small technical notes and annotations.",
}
ROLE_USES = {"display": "display", "heading": "headings", "body": "body", "label": "labels",
             "overline": "overlines", "mono": "technical data"}

# Client-01's own policy and wording: derive(client01 answers, CLIENT01_CONTEXT) rebuilds the Client-01 file exactly.
# The house defaults differ in 11 descriptions: D30 (the floor on 14px text), D9 (optical sizing) and P-12 (two
# texts named the Client-01 project mark).
CLIENT01_CONTEXT = {
    "smallTextFloor": dict(C.CLIENT01_SMALL_TEXT_FLOOR),
    "opticalSizing": "open",
    "purposes": {"overline": "Eyebrows, the project mark, tags and index numbers."},
    "leads": {"Overline/MD": "Eyebrow above titles and the project mark."},
}

# ---------------------------------------------------------------------------------------------------------------
# Stand-ins (D17): widely available Google Fonts families per class and character. Weights are the multiples of
# 100 each family offers; opsz is the optical-size range where the family has one. Figma lists every Google Fonts
# family, but the font probe confirms it before the build.
# ---------------------------------------------------------------------------------------------------------------


def _w(lo, hi):
    return list(range(lo, hi + 1, 100))


CHARACTERS = {
    "neo-grotesk": {"class": "sans", "tr": "neo-grotesk sans", "like": "Helvetica, Neue Haas Grotesk, TWK Lausanne"},
    "grotesk": {"class": "sans", "tr": "grotesk sans", "like": "Akzidenz-Grotesk, Franklin Gothic, Founders Grotesk"},
    "geometric": {"class": "sans", "tr": "geometrik sans", "like": "Futura, Avenir, Circular, Gilroy"},
    "humanist": {"class": "sans", "tr": "hümanist sans", "like": "Frutiger, Myriad, Gill Sans, FF Meta"},
    "text-serif": {"class": "serif", "tr": "metin serifi", "like": "Garamond, Caslon, Tiempos Text, Georgia"},
    "display-serif": {"class": "serif", "tr": "başlık serifi", "like": "Didot, Bodoni, Canela, GT Super"},
    "slab": {"class": "serif", "tr": "slab serif", "like": "Rockwell, Clarendon, Archer"},
    "mono": {"class": "mono", "tr": "monospace", "like": "SF Mono, Menlo, Courier"},
}
STAND_INS = {
    "neo-grotesk": [{"family": "Inter", "weights": _w(100, 900), "opsz": [14, 32]},
                    {"family": "Roboto", "weights": _w(100, 900), "opsz": None},
                    {"family": "Arimo", "weights": _w(400, 700), "opsz": None}],
    "grotesk": [{"family": "Hanken Grotesk", "weights": _w(100, 900), "opsz": None},
                {"family": "Archivo", "weights": _w(100, 900), "opsz": None},
                {"family": "Libre Franklin", "weights": _w(100, 900), "opsz": None}],
    "geometric": [{"family": "Jost", "weights": _w(100, 900), "opsz": None},
                  {"family": "DM Sans", "weights": _w(100, 900), "opsz": [9, 40]},
                  {"family": "Poppins", "weights": _w(100, 900), "opsz": None}],
    "humanist": [{"family": "Source Sans 3", "weights": _w(200, 900), "opsz": None},
                 {"family": "Fira Sans", "weights": _w(100, 900), "opsz": None},
                 {"family": "Open Sans", "weights": _w(300, 800), "opsz": None}],
    "text-serif": [{"family": "Source Serif 4", "weights": _w(200, 900), "opsz": [8, 60]},
                   {"family": "Newsreader", "weights": _w(200, 800), "opsz": [6, 72]},
                   {"family": "Lora", "weights": _w(400, 700), "opsz": None}],
    "display-serif": [{"family": "Playfair Display", "weights": _w(400, 900), "opsz": None},
                      {"family": "Fraunces", "weights": _w(100, 900), "opsz": [9, 144]},
                      {"family": "Bodoni Moda", "weights": _w(400, 900), "opsz": [6, 96]}],
    "slab": [{"family": "Roboto Slab", "weights": _w(100, 900), "opsz": None},
             {"family": "Zilla Slab", "weights": _w(300, 700), "opsz": None},
             {"family": "Arvo", "weights": [400, 700], "opsz": None}],
    "mono": [{"family": "IBM Plex Mono", "weights": _w(100, 700), "opsz": None},
             {"family": "JetBrains Mono", "weights": _w(100, 800), "opsz": None},
             {"family": "Roboto Mono", "weights": _w(100, 700), "opsz": None}],
}
STAND_IN_INDEX = {e["family"]: e for rows in STAND_INS.values() for e in rows}
HOME_ROLE = {"sans": "body", "serif": "body", "mono": "mono"}   # the family that keeps the class name

# The viewport grid of the D30 check: widths across the three bands and their edges, desktop heights from 480.
GRID_WIDTHS = [320, 340, 360, 375, 390, 414, 430, 480, 600, 767, 768, 834, 960, 1024, 1199, 1200, 1280, 1366, 1440,
               1536, 1728, 1920, 2560, 3840, 5120]
GRID_HEIGHTS = [480, 500, 540, 586, 600, 640, 720, 800, 900, 1080, 1440, 2160]
SCROLLBAR_PX = 17      # a classic scrollbar at its widest (layout.md 2.2; A3:R2-07)
FIT_TARGET_PCT = 95    # Display/XL test word on Desktop (F-55, T-C14)


# ---------------------------------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------------------------------

def _frac(x):
    return Fraction(C.fmt(x))


def ceil4(x):
    """Round up to the 4px grid, exactly (0.9 * 80 = 72, not 76)."""
    return int(math.ceil(_frac(x) / 4)) * 4


def _num(x):
    """An exact int when integral, else a float."""
    f = float(x)
    return int(f) if f == int(f) else f


def join_and(items):
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def step_down(px, n):
    """The size n steps below px on LADDER (a value off the ladder counts from the next ladder value below it)."""
    below = [i for i, v in enumerate(LADDER) if v <= px]
    i = below[-1] if below else 0
    return LADDER[max(0, i - n)]


def band_sizes(desktop_px):
    """Tablet and Mobile from a Desktop size (P-8, observed and codified): 16 and below the same in every mode;
    18 to 24: Tablet = Desktop, Mobile one step down; above 24: Tablet one step, Mobile two steps down."""
    d = desktop_px
    if d <= 16:
        return {"Desktop": d, "Tablet": d, "Mobile": d}
    if d <= 24:
        return {"Desktop": d, "Tablet": d, "Mobile": step_down(d, 1)}
    return {"Desktop": d, "Tablet": step_down(d, 1), "Mobile": step_down(d, 2)}


def line_height(role, px):
    """F-23 to F-25: display ceil4(0.9 x size); heading ceil4(size + 4); the others the fixed pairs, else
    ceil4(1.4 x size). Every result is on the 4px grid (F-26)."""
    if role == "display":
        return ceil4(_frac(px) * Fraction(9, 10))
    if role == "heading":
        return ceil4(_frac(px) + 4)
    if _num(px) in BODY_PAIRS:
        return BODY_PAIRS[_num(px)]
    return ceil4(_frac(px) * Fraction(7, 5))


def weight_of_style(name):
    """'SemiBold' -> (600, False); 'Bold Italic' -> (700, True); '600' -> (600, False); '400 Italic' -> (400, True);
    unknown names -> (None, italic). An optical-size or
    cut prefix is skipped (defect 5): '9pt Bold', 'Display SemiBold', 'Caption Regular', 'Text Medium' read as the
    weight; a prefix alone ('Display') stays unknown."""
    n = re.sub(r"^\s*(?:\d+(?:\.\d+)?\s*pt|display|caption|text|small|subhead|headline|micro|poster|banner|deck|"
               r"fine|title)\b[\s_-]*", "", (name or ""), flags=re.I)
    if not n.strip() and (name or "").strip():
        return None, False
    num = re.fullmatch(r"\s*(\d{1,4})\s*(italic|oblique)?\s*", n, flags=re.I)
    if num:   # a numeric style name is the weight itself (TWK Lausanne Pan: "400", "600 Italic"), never Regular
        w = int(num.group(1))
        return (w if 1 <= w <= 1000 else None), bool(num.group(2))
    s = re.sub(r"[^a-z]", "", n.lower())
    italic = "italic" in s or "oblique" in s
    s = s.replace("italic", "").replace("oblique", "")
    if not s:
        return 400, italic
    return STYLE_WEIGHT.get(s), italic


def weight_list(lo, hi):
    """Multiples of 100 between lo and hi (a variable wght range)."""
    return [w for w in range(100, 1000, 100) if lo - 1e-9 <= w <= hi + 1e-9]


def _tr_join(items):
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " ve " + items[-1]


_TR_DATIVE_UNITS = {0: "a", 1: "e", 2: "ye", 3: "e", 4: "e", 5: "e", 6: "ya", 7: "ye", 8: "e", 9: "a"}
_TR_DATIVE_TENS = {1: "a", 2: "ye", 3: "a", 4: "a", 5: "ye", 6: "a", 7: "e", 8: "e", 9: "a"}


def _tr_dative(n):
    """The Turkish dative suffix of a whole number as read aloud: 82 -> "'ye" (seksen iki), 80 -> "'e" (seksen),
    90 -> "'a" (doksan), 100 -> "'e" (yüz). Report text only."""
    n = abs(int(n))
    if n % 10:
        return "'" + _TR_DATIVE_UNITS[n % 10]
    if n % 100:
        return "'" + _TR_DATIVE_TENS[(n // 10) % 10]
    if n % 1000:
        return "'e"            # yüz, iki yüz ...
    return "'e" if n else "'a"   # bin; sıfır


# ---------------------------------------------------------------------------------------------------------------
# Font files: a tiny OpenType reader (name, OS/2, fvar, post) for TTF, OTF, TTC and WOFF (D28)
# ---------------------------------------------------------------------------------------------------------------

_SFNT = {b"\x00\x01\x00\x00": "TrueType", b"OTTO": "OpenType CFF", b"true": "TrueType", b"typ1": "Type 1 sfnt"}
FONT_SUFFIXES = (".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2")


def _u16(b, o):
    return struct.unpack_from(">H", b, o)[0]


def _i16(b, o):
    return struct.unpack_from(">h", b, o)[0]


def _u32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def _fixed(b, o):
    v = struct.unpack_from(">i", b, o)[0] / 65536.0
    return _num(round(v, 3))


def _sfnt_tables(data, base):
    if base + 12 > len(data):
        raise CwError("truncated or damaged font: the header is cut short")
    tables = {}
    for i in range(_u16(data, base + 4)):
        rec = base + 12 + 16 * i
        if rec + 16 > len(data):
            raise CwError("truncated or damaged font: the table directory is cut short")
        tag = data[rec:rec + 4].decode("latin-1")
        off, length = _u32(data, rec + 8), _u32(data, rec + 12)
        if off + length > len(data):
            raise CwError("truncated or damaged font: table %s runs past the end of the file" % tag.strip())
        tables[tag] = data[off:off + length]
    return tables


def _woff_tables(data):
    if len(data) < 44:
        raise CwError("truncated or damaged WOFF: the header is cut short")
    tables = {}
    for i in range(_u16(data, 12)):
        rec = 44 + 20 * i
        if rec + 20 > len(data):
            raise CwError("truncated or damaged WOFF: the table directory is cut short")
        tag = data[rec:rec + 4].decode("latin-1")
        off, comp, orig = _u32(data, rec + 4), _u32(data, rec + 8), _u32(data, rec + 12)
        blob = data[off:off + comp]
        if len(blob) != comp:
            raise CwError("truncated or damaged WOFF: table %s runs past the end of the file" % tag.strip())
        if comp < orig:
            try:
                blob = zlib.decompress(blob)
            except zlib.error as e:
                raise CwError("WOFF table %s does not decompress: %s" % (tag.strip(), e))
        tables[tag] = blob
    return data[4:8], tables


def _name_rank(pid, eid, lid):
    if pid == 3 and eid in (1, 10):
        return 0 if lid == 0x0409 else (1 if lid & 0xFF == 0x09 else 4)
    if pid == 1 and eid == 0:
        return 2 if lid == 0 else 5
    if pid == 0:
        return 3
    if pid == 3 and eid == 0:
        return 6
    return None


def _decode_name(pid, eid, raw):
    if pid in (0, 3):
        s = raw.decode("utf-16-be", errors="replace")
    elif pid == 1 and eid == 0:
        s = raw.decode("mac_roman", errors="replace")
    else:
        s = raw.decode("latin-1", errors="replace")
    return s.replace("\x00", "").strip()


def _name_table(t):
    """{nameID: text}, English Windows names first, then Mac Roman, then Unicode."""
    if not t or len(t) < 6:
        return {}
    count, soff = _u16(t, 2), _u16(t, 4)
    best = {}
    for i in range(count):
        o = 6 + 12 * i
        if o + 12 > len(t):
            break
        pid, eid, lid, nid, ln, off = struct.unpack_from(">6H", t, o)
        rank = _name_rank(pid, eid, lid)
        raw = t[soff + off: soff + off + ln]
        if rank is None or len(raw) != ln:
            continue
        if nid not in best or rank < best[nid][0]:
            best[nid] = (rank, pid, eid, raw)
    return {nid: _decode_name(pid, eid, raw) for nid, (rank, pid, eid, raw) in best.items()}


def _os2(t):
    if not t or len(t) < 64:
        return {}
    return {"weight": _u16(t, 4), "width": _u16(t, 6), "fsType": _u16(t, 8), "familyClass": _i16(t, 30),
            "panose": list(t[32:42]), "vendor": t[58:62].decode("latin-1", "replace").strip(),
            "fsSelection": _u16(t, 62)}


def _fvar(t, names):
    if not t or len(t) < 16:
        return None
    axes_off, axis_count, axis_size = _u16(t, 4), _u16(t, 8), _u16(t, 10)
    inst_count, inst_size = _u16(t, 12), _u16(t, 14)
    axes = []
    for i in range(axis_count):
        o = axes_off + i * axis_size
        if o + 20 > len(t):
            break
        axes.append({"tag": t[o:o + 4].decode("latin-1"), "min": _fixed(t, o + 4), "default": _fixed(t, o + 8),
                     "max": _fixed(t, o + 12), "hidden": bool(_u16(t, o + 16) & 1),
                     "name": names.get(_u16(t, o + 18))})
    instances = []
    base = axes_off + axis_count * axis_size
    for i in range(inst_count):
        o = base + i * inst_size
        if o + 4 + 4 * len(axes) > len(t):
            break
        instances.append({"name": names.get(_u16(t, o)) or "",
                          "coords": {a["tag"]: _fixed(t, o + 4 + 4 * k) for k, a in enumerate(axes)}})
    return {"axes": axes, "instances": instances}


def _face(tables, path, fmt_name, index=None):
    names = _name_table(tables.get("name"))
    os2 = _os2(tables.get("OS/2"))
    fv = _fvar(tables.get("fvar"), names)
    post = tables.get("post") or b""
    family = names.get(16) or names.get(1) or Path(path).stem
    sub = names.get(17) or names.get(2) or "Regular"
    weight = os2.get("weight") or 400
    if weight < 10:                       # some old fonts write 1..9
        weight *= 100
    fs_sel = os2.get("fsSelection", 0)
    italic = bool(fs_sel & 0x0001 or fs_sel & 0x0200) or bool(re.search(r"italic|oblique", sub, re.I))
    return {
        "file": str(path), "format": fmt_name, "index": index, "family": family, "subfamily": sub,
        "fullName": names.get(4), "postscriptName": names.get(6), "version": names.get(5),
        "weight": weight, "width": os2.get("width"), "italic": italic,
        "fixedPitch": len(post) >= 16 and _u32(post, 12) != 0,
        "familyClass": os2.get("familyClass", 0), "panose": os2.get("panose") or [0] * 10,
        "fsType": os2.get("fsType", 0), "vendor": os2.get("vendor"),
        "licence": names.get(13), "licenceUrl": names.get(14),
        "axes": (fv or {}).get("axes", []), "instances": (fv or {}).get("instances", []),
    }


def _woff2_faces(path):
    try:
        from fontTools.ttLib import TTFont   # optional (D28): never required
    except ImportError:
        raise CwError("%s is WOFF2, which needs fontTools and brotli (not installed): ask the designer for the TTF or "
                      "OTF files (WOFF works too)" % Path(path).name)
    try:
        f = TTFont(str(path), lazy=True)
        tables = {tag: f.reader[tag] for tag in ("name", "OS/2", "fvar", "post") if tag in f.reader}
    except Exception as e:  # noqa: BLE001 (any fontTools failure is reported the same way)
        raise CwError("%s: WOFF2 could not be read (%s): ask for the TTF or OTF files" % (Path(path).name, e))
    return [_face(tables, path, "WOFF2")]


def read_font(path):
    """[face] for one font file. A face is a dict: file, format, family (typographic), subfamily, weight
    (usWeightClass), width, italic, fixedPitch, familyClass, panose, fsType, licence, axes [{tag, min, default,
    max, hidden, name}] and named instances [{name, coords}]. Raises CwError for files it cannot read."""
    p = Path(path)
    try:
        data = p.read_bytes()
    except OSError as e:
        raise CwError("cannot read %s: %s" % (p, e.strerror or e))
    return read_font_bytes(data, p)


def read_font_bytes(data, name="memory.ttf"):
    """read_font() for bytes already in memory; name stands for the file in the faces and in messages."""
    try:
        return _faces_from_bytes(data, Path(name))
    except (struct.error, IndexError, ValueError, UnicodeError) as e:
        raise CwError("truncated or damaged font: %s (%s)" % (Path(name).name, e))


def _faces_from_bytes(data, p):
    head = data[:4]
    if head == b"wOF2":
        return _woff2_faces(p)
    if head == b"wOFF":
        flavor, tables = _woff_tables(data)
        return [_face(tables, p, "WOFF (%s)" % _SFNT.get(flavor, "sfnt"))]
    if head == b"ttcf":
        if len(data) < 12 or 12 + 4 * _u32(data, 8) > len(data):
            raise CwError("truncated or damaged font collection: the header is cut short")
        faces = []
        for i in range(_u32(data, 8)):
            off = _u32(data, 12 + 4 * i)
            fmt_name = "collection, " + _SFNT.get(data[off:off + 4], "sfnt")
            faces.append(_face(_sfnt_tables(data, off), p, fmt_name, i))
        return faces
    if head in _SFNT:
        return [_face(_sfnt_tables(data, 0), p, _SFNT[head])]
    raise CwError("%s is not a TTF, OTF, TTC or WOFF font file" % p.name)


_SANS_SUBCLASS = {1: "neo-grotesk", 2: "humanist", 3: "geometric", 4: "geometric", 5: "neo-grotesk",
                  6: "grotesk", 9: "mono"}


def _name_character(name, cls=None):
    """A character from the family name, or None: 'Roboto Slab' -> slab, 'Space Grotesk' -> grotesk."""
    s = (name or "").lower()
    found = None
    if re.search(r"\bmono\b|\bcode\b|monospace", s):
        found = "mono"
    elif "slab" in s:
        found = "slab"
    elif re.search(r"grotes(k|que)", s):
        found = "grotesk"
    elif "geometric" in s:
        found = "geometric"
    elif "humanist" in s:
        found = "humanist"
    elif re.search(r"\bserif\b", s) and not re.search(r"\bsans\b", s):
        found = "display-serif" if "display" in s else "text-serif"
    if found and cls and CHARACTERS[found]["class"] != cls:
        return None
    return found


def classify_face(face):
    """(class or None, character or None, basis): a hint from post.isFixedPitch, the OS/2 family class, PANOSE and
    the family name. Many fonts leave the OS/2 class at 0; the designer always confirms."""
    pan = face.get("panose") or [0] * 10
    if face.get("fixedPitch") or (pan[0] == 2 and pan[3] == 9):
        return "mono", "mono", "fixed pitch"
    fc = face.get("familyClass") or 0
    hi, lo = (fc >> 8) & 0xFF, fc & 0xFF
    if hi == 8:
        ch = _SANS_SUBCLASS.get(lo)
        return ("mono" if ch == "mono" else "sans"), ch, "OS/2 family class 8.%d" % lo
    if hi in (1, 2, 3, 7):
        return "serif", "text-serif", "OS/2 family class %d" % hi
    if hi in (4, 5):
        return "serif", "slab", "OS/2 family class %d" % hi
    if pan[0] == 2:
        s = pan[1]
        if s in (11, 12, 13, 15):
            return "sans", None, "PANOSE serif style %d" % s
        if s == 14:
            return "sans", "humanist", "PANOSE serif style 14 (flared)"
        if 2 <= s <= 10:
            return "serif", ("slab" if s == 6 else None), "PANOSE serif style %d" % s
    ch = _name_character(face.get("family"))
    if ch:
        return CHARACTERS[ch]["class"], ch, "family name"
    if re.search(r"\bsans\b", (face.get("family") or "").lower()):
        return "sans", None, "family name"
    return None, None, "no classification in the file"


def _licence_hint(text, url):
    s = "%s %s" % (text or "", url or "")
    if re.search(r"open font licen[cs]e|\bOFL\b|scripts\.sil\.org|openfontlicense", s, re.I):
        return "OFL"
    if re.search(r"apache licen[cs]e", s, re.I):
        return "Apache-2.0"
    if re.search(r"ubuntu font licen[cs]e", s, re.I):
        return "UFL"
    return None


def _embedding(fs_type):
    if fs_type & 0x0002:
        return "restricted"
    if fs_type & 0x0004:
        return "preview and print"
    if fs_type & 0x0008:
        return "editable"
    return "installable"


def _expand(paths):
    out = []
    for p in paths:
        q = Path(p)
        if q.is_dir():
            out += sorted(x for x in q.iterdir() if x.suffix.lower() in FONT_SUFFIXES)
        else:
            out.append(q)
    return out


def inspect_files(paths):
    """Read font files (and the font files inside folders). Returns {"families": [...], "files": n, "faces": n,
    "errors": [{"file", "error"}]}. Each family: family, files, formats, variable, axes {tag: {min, max, default}},
    styles [{name, weight, italic}], weights (static, upright), italic, classGuess, characterGuess, basis,
    licence, licenceHint, embedding, and answersFamily: a msay-answers/1 family entry to confirm."""
    errors, faces = [], []
    for p in _expand(paths):
        try:
            faces += read_font(p)
        except CwError as e:
            errors.append({"file": str(p), "error": str(e)})
    fams = {}
    for f in faces:
        d = fams.setdefault(f["family"], {"family": f["family"], "files": [], "formats": [], "faces": []})
        if f["file"] not in d["files"]:
            d["files"].append(f["file"])
        if f["format"] not in d["formats"]:
            d["formats"].append(f["format"])
        d["faces"].append(f)
    out = []
    for name, d in fams.items():
        fs = d.pop("faces")
        axes = {}
        for f in fs:
            for a in f["axes"]:
                if a["hidden"]:
                    continue
                cur = axes.setdefault(a["tag"], {"min": a["min"], "max": a["max"], "default": a["default"]})
                cur["min"], cur["max"] = min(cur["min"], a["min"]), max(cur["max"], a["max"])
        styles, seen = [], set()
        for f in fs:
            if f["instances"]:
                for inst in f["instances"]:
                    w = inst["coords"].get("wght")
                    it = bool(re.search(r"italic|oblique", inst["name"], re.I)) or inst["coords"].get("ital", 0) >= 1 \
                        or f["italic"]
                    key = (inst["name"], it)
                    if key not in seen:
                        seen.add(key)
                        styles.append({"name": inst["name"], "weight": _num(round(w)) if w is not None else f["weight"],
                                       "italic": it})
            else:
                key = (f["subfamily"], f["italic"])
                if key not in seen:
                    seen.add(key)
                    styles.append({"name": f["subfamily"], "weight": f["weight"], "italic": f["italic"]})
        upright = [f for f in fs if not f["italic"]] or fs
        static = not axes.get("wght")
        weights = sorted({int(s["weight"]) for s in styles if not s["italic"] and s["weight"]}) if static else []
        cls, ch, basis = classify_face(upright[0])
        lic = next((f["licence"] for f in fs if f["licence"]), None)
        url = next((f["licenceUrl"] for f in fs if f["licenceUrl"]), None)
        hint_lic = _licence_hint(lic, url)
        ans = {"family": name, "class": cls or "sans", "source": "file", "file": upright[0]["file"],
               "axes": {t: {"min": a["min"], "max": a["max"], "default": a["default"], "inFigma": None}
                        for t, a in axes.items()},
               "weights": weights, "availableInFigma": None, "standIn": None, "webLicense": "unknown"}
        d.update({"variable": bool(axes), "axes": axes, "styles": styles, "weights": weights,
                  "italic": any(s["italic"] for s in styles), "classGuess": cls, "characterGuess": ch,
                  "basis": basis, "licence": (lic[:120] + "…") if lic and len(lic) > 120 else lic,
                  "licenceUrl": url, "licenceHint": hint_lic,
                  "embedding": _embedding(upright[0]["fsType"]), "answersFamily": ans})
        out.append(d)
    return {"families": out, "files": len({f["file"] for f in faces}), "faces": len(faces), "errors": errors}


def _compact_inspect(res, limit=3900):
    """inspect_files() as compact JSON under the 4 KB output limit that stays valid JSON: per family the counts
    instead of the file and style lists; whole families are dropped (and "truncated" set) when still too long."""
    keep = ("family", "formats", "variable", "axes", "weights", "italic", "classGuess", "characterGuess", "basis",
            "licenceHint", "embedding", "answersFamily")
    fams = [dict({k: d[k] for k in keep}, files=len(d["files"]), styles=len(d["styles"])) for d in res["families"]]
    out = {"families": fams, "files": res["files"], "faces": res["faces"], "errors": res["errors"][:5],
           "errorCount": len(res["errors"])}

    def dump():
        return json.dumps(out, ensure_ascii=False, separators=(",", ":"))

    text = dump()
    while len(text.encode("utf-8")) > limit and (len(out["families"]) > 1 or len(out["errors"]) > 1):
        if len(out["errors"]) > 1:
            out["errors"].pop()
        else:
            out["families"].pop()
        out["truncated"] = "use --verbose for every family and the file and style lists"
        text = dump()
    return text


def _axis_text(tag, a):
    return "%s %s–%s (default %s)" % (tag, C.fmt(a["min"]), C.fmt(a["max"]), C.fmt(a["default"]))


def inspect_text(result, verbose=False):
    """The compact, human-readable form of inspect_files()."""
    lines = []
    for d in result["families"]:
        kind = "variable" if d["variable"] else "static"
        lines.append("%s · %d file(s) · %s · %s" % (d["family"], len(d["files"]), ", ".join(d["formats"]), kind))
        if d["axes"]:
            lines.append("  axes: " + " · ".join(_axis_text(t, a) for t, a in d["axes"].items()))
        up = [s for s in d["styles"] if not s["italic"]]
        shown = up if verbose else up[:12]
        if shown:
            lines.append("  styles: " + ", ".join("%s %s" % (s["name"], C.fmt(s["weight"])) for s in shown)
                         + (" … (%d)" % len(up) if len(up) > len(shown) else "")
                         + ("; italics too" if d["italic"] else ""))
        guess = d["classGuess"] or "unknown"
        if d["characterGuess"]:
            guess += ", " + d["characterGuess"]
        lic = d["licenceHint"] or ("see licence text" if d["licence"] else "not stated")
        lines.append("  guess: %s (%s) · licence: %s · embedding: %s" % (guess, d["basis"], lic, d["embedding"]))
        if "opsz" in d["axes"]:
            lines.append("  opsz axis: the theme CSS will set font-optical-sizing: none (D9)")
    for e in result["errors"]:
        lines.append("cannot read %s: %s" % (Path(e["file"]).name, e["error"]))
    if not result["families"] and not result["errors"]:
        lines.append("no font files found")
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------------------
# Context, families and stand-ins
# ---------------------------------------------------------------------------------------------------------------

def styles_from_probe(probe):
    """{family: [style names]} from a probe result ([{family, styles, near}], or {"result": [...]}), from a dict
    that already has that shape, or from probe-read's --fonts-out file ({"figmaStyles": {family: [styles]}}). A family whose list the probe cut (cut: true) is left out: an incomplete list would
    snap a role's weight to the wrong style, so it counts as unknown (defect 5)."""
    if not probe:
        return {}
    if isinstance(probe, dict) and isinstance(probe.get("result"), list):
        probe = probe["result"]
    if isinstance(probe, dict) and isinstance(probe.get("figmaStyles"), dict):
        probe = probe["figmaStyles"]      # the --fonts-out file of cw_figma.py probe-read
    if isinstance(probe, dict):
        return {str(k): [s for s in v if isinstance(s, str)] for k, v in probe.items() if isinstance(v, list)}
    if isinstance(probe, list):
        return {p["family"]: [s for s in (p.get("styles") or []) if isinstance(s, str)]
                for p in probe if isinstance(p, dict) and p.get("family") and not p.get("cut")}
    raise CwError("context.figmaStyles must be {family: [styles]} or the probe result list")


def _context(context):
    c = dict(context or {})
    out = {
        "smallTextFloor": c["smallTextFloor"] if "smallTextFloor" in c else dict(C.HOUSE_SMALL_TEXT_FLOOR),
        "opticalSizing": c.get("opticalSizing"),
        "purposes": dict(PURPOSES, **(c.get("purposes") or {})),
        "leads": dict(LEADS, **(c.get("leads") or {})),
        "characters": dict(c.get("characters") or {}),
        "figmaStyles": styles_from_probe(c.get("figmaStyles")),
        "containers": dict(c.get("containers") or {}),
        "inspect": c.get("inspect", True),
        "headline": c.get("headline"),
    }
    if out["opticalSizing"] not in (None, "none", "auto", "open"):
        raise CwError("context.opticalSizing must be none, auto or open, not %r" % out["opticalSizing"])
    unknown = sorted(set(c) - set(out))
    if unknown:
        raise CwError("unknown context key(s): %s" % ", ".join(unknown))
    for k in out["characters"].values():
        if k not in CHARACTERS:
            raise CwError("unknown character %r (one of %s)" % (k, ", ".join(CHARACTERS)))
    return out


def _inspected(entry, ctx, warnings):
    """The inspect_files() family of an answers family that names a readable file, else None."""
    f = entry.get("file")
    if not f or not ctx["inspect"]:
        return None
    if not Path(f).exists():
        warnings.append("font file %s of %s not found; nothing was inspected" % (f, entry["family"]))
        return None
    res = inspect_files([f])
    if res["errors"]:
        warnings.append("font file of %s: %s" % (entry["family"], res["errors"][0]["error"]))
    for d in res["families"]:
        if d["family"].lower() == entry["family"].lower():
            return d
    return res["families"][0] if res["families"] else None


def stand_in_source_tr(choice, character=None):
    """Where a stand-in came from, in Turkish, by its real source (report.families[].standInChoice): 'designer' the
    designer named it; 'assumption' the skill wrote it without asking (it is in answers.assumptions); 'proposed'
    cw_type picked the closest family of the character's row and it is not in the answers yet."""
    if choice == "designer":
        return "sizin seçiminiz"
    if choice == "assumption":
        return "size sorulmadan seçildi; nedeni varsayımlar listesinde"
    return "%s karakterine en yakın Google Fonts ailesi" % CHARACTERS[character]["tr"]


def stand_in_note_tr(family, stand_in, source_tr, primitive):
    """The designer's note for a family that has a stand-in. The way back to the real font is the one SKILL.md
    prescribes ('Later: the real font is in Figma'): tell Claude, who probes the fonts again and rebuilds. The
    variable is never changed by hand, because the real family's weights may differ from the stand-in's."""
    return ("%s Figma'da bulunmuyor; tasarım dosyasında onun yerine %s kullanılıyor (%s). Font Figma'ya yüklenince "
            "Claude'a haber verin; fontları yeniden yoklayıp temeli günceller. font-family/%s değişkenini elle "
            "değiştirmeyin: gerçek fontun ağırlıkları yedeğinkinden farklı olabilir. Kod zaten önce %s ailesini "
            "çağırıyor." % (family, stand_in, source_tr, primitive, family))


def character_for(entry, roles, tone, ctx=None, inspected=None):
    """(character, basis) for a family that needs a stand-in: context > font file > family name > class and role
    use > the tone's sans default."""
    ctx = ctx or _context(None)
    fam, cls = entry["family"], entry.get("class") or "sans"
    if fam in ctx["characters"]:
        return ctx["characters"][fam], "designer"
    if inspected and inspected.get("characterGuess") and \
            CHARACTERS[inspected["characterGuess"]]["class"] == cls:
        return inspected["characterGuess"], "font file (%s)" % inspected["basis"]
    ch = _name_character(fam, cls)
    if ch:
        return ch, "family name"
    if cls == "mono":
        return "mono", "class mono"
    if cls == "serif":
        if set(roles) <= {"display", "heading"}:
            return "display-serif", "serif used for display and headings"
        return "text-serif", "serif used for text"
    return TONE_TYPE[tone]["sansCharacter"], "tone %s" % tone


def pick_stand_in(character, needed_weights=(), avoid=(), figma_styles=None):
    """The stand-in entry for a character (D17): the first family of its row that is not already in the project,
    is in Figma and offers every needed weight; else the first not in the project and in Figma; else the first
    not in the project; else the first. figma_styles = {family: [style names]} from the font probe: a family the
    probe found with no styles is not in Figma, and a probed family offers the weights of its upright styles."""
    rows = STAND_INS[character]
    avoid = {a.lower() for a in avoid}
    probed = figma_styles or {}

    def weights(e):
        if e["family"] in probed:
            return {w for w, it in (weight_of_style(s) for s in probed[e["family"]]) if w and not it}
        return set(e["weights"])

    free = [e for e in rows if e["family"].lower() not in avoid]
    present = [e for e in free if e["family"] not in probed or probed[e["family"]]]
    for e in present:
        if set(needed_weights) <= weights(e):
            return e
    return (present or free or rows)[0]


def _role_families(a):
    """{role: family entry}; the mono role (and an overline set to follow it) takes the body family when the
    project has no mono face."""
    out = {}
    for r in ROLES:
        f = C.family_for_role(a, r)
        if f is None and r in ("mono", "overline") and not a["fonts"]["roles"].get("mono"):
            f = C.family_for_role(a, "body")
        if f is None:
            raise CwError("fonts.roles.%s names no family in fonts.families" % r)
        out[r] = f
    return out


def _primitive_names(order, cls_of, roles_of):
    """Primitive name per family (F-10): the class name (sans, serif, mono); a second family of the same class is
    named after its first role and then shares that role's CSS name, like font-family/mono (F-12)."""
    names = {}
    taken = set()
    for cls in ("sans", "serif", "mono"):
        members = [f for f in order if cls_of[f] == cls]
        if not members:
            continue
        home = [f for f in members if HOME_ROLE[cls] in roles_of[f]]
        primary = home[0] if home else members[0]
        names[primary] = cls
        taken.add(cls)
    for f in order:
        if f in names:
            continue
        base = roles_of[f][0]
        n, k = base, 2
        while n in taken or n in ("sans", "serif", "mono"):
            n, k = "%s-%d" % (base, k), k + 1
        names[f] = n
        taken.add(n)
    return names


def _web_weights(entry, inspected):
    """Weights the real (web) family offers, or None when unknown."""
    ws = [int(w) for w in (entry.get("weights") or []) if int(w) % 100 == 0]
    if ws:
        return sorted(set(ws))
    ax = (entry.get("axes") or {}).get("wght") or {}
    if "min" in ax and "max" in ax:
        return weight_list(ax["min"], ax["max"])
    if inspected:
        if inspected["weights"]:
            return [w for w in inspected["weights"] if w % 100 == 0] or None
        ax = inspected["axes"].get("wght")
        if ax:
            return weight_list(ax["min"], ax["max"])
    return None


def _figma_weights(figma_family, standin_entry, ctx, web):
    """Weights the Figma face offers, or None when unknown: the probe result, else the stand-in table, else the
    web family's (the same font)."""
    styles = ctx["figmaStyles"].get(figma_family)
    if styles:
        ws = sorted({w for w, it in (weight_of_style(s) for s in styles) if w and not it})
        return ws or None
    if standin_entry:
        return list(standin_entry["weights"])
    return web


def _snap(target, available, option):
    if not available or target in available:
        return target
    best = min(available, key=lambda w: (abs(w - target), (w > target) if option == "lighter" else (w < target)))
    return best


def _font_style(figma_family, weight, ctx):
    """The Figma style name for a weight: the probe's own spelling when known (Semibold, Demi Bold …)."""
    for s in ctx["figmaStyles"].get(figma_family) or []:
        w, it = weight_of_style(s)
        if w == weight and not it:
            return s
    return WEIGHT_STYLES[weight]


# ---------------------------------------------------------------------------------------------------------------
# Overrides (answers.overrides): the type tokens are applied here, so the line heights, primitives, descriptions
# and style statics stay consistent. Every type token is owned by this module (applied or rejected).
# ---------------------------------------------------------------------------------------------------------------

def owns_override(token):
    """True when cw_type applies (or rejects) this override; the assembler must not apply it again."""
    try:
        coll, name = C.parse_ref(token)
    except CwError:
        return False
    g = name.split("/")[0]
    return (coll == "Responsive" and g in ROLE_GROUPS) or (coll == "Primitives" and g in PRIMITIVE_GROUPS)


def _ov_number(value, group):
    if C.is_alias(value):
        coll, n = C.parse_ref(value["alias"])
        if coll != "Primitives" or n.split("/")[0] != group:
            raise ValueError("an alias must point to a Primitives %s/* variable" % group)
        last = n.split("/")[-1]
        if group == "font-weight":
            if last not in WEIGHT_BY_NAME:
                raise ValueError("unknown weight name %s" % last)
            return WEIGHT_BY_NAME[last]
        v = C.segment_px(last)
        if v is None:
            raise ValueError("cannot read a value from %s" % n)
        return v
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("needs a number")
    return _num(value)


def _apply_overrides(a, sizes, lhs_fixed, weights, steps):
    """Apply the type overrides in answer order. Returns ({applied, rejected}, set of (key, mode) with a fixed line
    height, set of overridden roles)."""
    applied, rejected = [], []
    weight_roles = set()
    for i, o in enumerate(a.get("overrides") or []):
        tok = o.get("token", "")
        if not owns_override(tok):
            continue
        coll, name = C.parse_ref(tok)
        parts = name.split("/")
        g = parts[0]
        mode = o.get("mode")

        def reject(reason):
            rejected.append({"index": i, "token": tok, "mode": mode, "reason": reason})

        try:
            if coll == "Primitives" and g == "letter-spacing":
                if parts[1:] and parts[1] in dict(TRACKING_STEPS) and len(parts) == 2:
                    if mode not in (None, "Value"):
                        reject("Primitives has only the mode Value")
                        continue
                    v = _ov_number(o["value"], "letter-spacing")
                    if not -20 <= v <= 40:
                        reject("letter spacing is a percentage between -20 and 40")
                        continue
                    same = [n for n, x in steps.items() if n != parts[1] and x == v]
                    if same:
                        # the CSS finds a style's tracking step by its value (cw_tailwind.text_companions)
                        reject("letter-spacing/%s already has %s; every step needs its own value"
                               % (same[0], C.percent_text(v)))
                        continue
                    steps[parts[1]] = v
                    applied.append({"index": i, "token": tok, "mode": None, "value": v})
                else:
                    reject("letter-spacing steps are %s" % ", ".join(TRACKING_ORDER))
                continue
            if coll == "Primitives":
                reject("type primitives are derived from the role tokens: override the Responsive role token")
                continue
            if g == "font-family":
                reject("set fonts.roles or fonts.families[].standIn in the answers instead")
                continue
            if mode is not None and mode not in MODES:
                reject("mode must be Desktop, Tablet or Mobile (or null for every mode)")
                continue
            modes = [mode] if mode else MODES
            if g == "font-weight":
                if len(parts) != 2 or parts[1] not in project_roles(bool(a["fonts"]["roles"].get("mono"))):
                    reject("unknown role token")
                    continue
                if mode:
                    reject("a role weight is the same in every mode (F-4): leave mode empty")
                    continue
                v = _ov_number(o["value"], "font-weight")
                if v not in WEIGHT_NAMES:
                    reject("a weight is a multiple of 100 from 100 to 900")
                    continue
                weights[parts[1]] = v
                weight_roles.add(parts[1])
                applied.append({"index": i, "token": tok, "mode": None, "value": v})
                continue
            if len(parts) != 3 or parts[1] not in project_roles(bool(a["fonts"]["roles"].get("mono"))) or parts[2] not in SIZES[parts[1]]:
                reject("unknown role token")
                continue
            key = (parts[1], parts[2])
            v = _ov_number(o["value"], g)
            if g == "font-size":
                if not 4 <= v <= 512 or (v * 2) != int(v * 2):
                    reject("a font size is 4 to 512px, in steps of 0.5px (exact rem)")
                    continue
                for m in modes:
                    sizes[key][m] = v
            else:   # line-height
                if v <= 0 or v % 4:
                    reject("a line height is on the 4px grid (F-26)")
                    continue
                for m in modes:
                    lhs_fixed[(key, m)] = v
            applied.append({"index": i, "token": tok, "mode": mode, "value": v})
        except (ValueError, CwError) as e:
            reject(str(e))
    return {"applied": applied, "rejected": rejected}, weight_roles


# ---------------------------------------------------------------------------------------------------------------
# Description builders (F-16, F-19, F-21; figma.md 1.6)
# ---------------------------------------------------------------------------------------------------------------

def floor_text(values, floor):
    """The floor sentence for per-mode sizes ('' when the floor touches no mode), D30 and the FRAGMENTS wording:
    'In code it never renders below 11px: max(0.75rem, 11px).' It always comes first, as cw_check TW-N reads it.
    When the floor touches some modes only, or several floored values, a second sentence says where:
    'The floor applies on Mobile.' or 'Per breakpoint: max(0.875rem, 11px) on Desktop and Tablet,
    max(0.8125rem, 11px) on Mobile.' Standard scales never need it; per-mode overrides can."""
    if not floor:
        return ""
    fl = [m for m in MODES if C.floor_applies(values[m], floor)]
    if not fl:
        return ""
    fpx = C.fmt(floor["floorPx"])
    distinct = list(dict.fromkeys(values[m] for m in fl))
    first = C.fragment("floor", floor=fpx, rem=C.css_rem(distinct[0]))
    if len(distinct) > 1:
        parts = ["max(%s, %spx) on %s" % (C.css_rem(v), fpx, join_and([m for m in fl if values[m] == v]))
                 for v in distinct]
        return "%s Per breakpoint: %s." % (first, ", ".join(parts))
    if len(fl) < len(MODES):
        return "%s The floor applies on %s." % (first, join_and(fl))
    return first


def tracking_styles_text(styles):
    """The exact style list of a letter-spacing primitive (T-C06), Client-01's wording: 'Display/XL and Display/LG',
    'Body/LG to Body/XS, all Label and Mono styles'."""
    order = [s for s in STYLE_NAMES if s in set(styles)]
    by_role = {}
    for s in order:
        by_role.setdefault(style_parts(s)[0], []).append(s)
    multi = len(by_role) > 1
    atoms, complete = [], []
    for role, names in by_role.items():
        if multi and len(names) == len(SIZES[role]):
            complete.append(role.capitalize())
            continue
        idx = [STYLE_NAMES.index(n) for n in names]
        if len(names) >= 3 and idx == list(range(idx[0], idx[0] + len(idx))):
            atoms.append("%s to %s" % (names[0], names[-1]))
        else:
            atoms.extend(names)
    text = join_and(atoms)
    if complete:
        phrase = "all %s styles" % join_and(complete)
        text = "%s, %s" % (text, phrase) if text else phrase[0].upper() + phrase[1:]
    return text


def test_word(headline):
    """P-13: the longest word of the hero headline, with its punctuation ('AN ICON. REASSEMBLED.' ->
    'REASSEMBLED.'); None without a headline. The first of equally long words wins."""
    words = (headline or "").split()
    return max(words, key=len) if words else None


def _ratio_text(lh, size):
    return " / ".join(C.fixed(lh[m] / size[m], 3) for m in MODES)


# ---------------------------------------------------------------------------------------------------------------
# Scaling arithmetic: root, floor, large text (layout.md 2.2 and 3; type.md P-14, P-15; D30)
# ---------------------------------------------------------------------------------------------------------------

def _ref_widths(a):
    rw = ((a.get("layout") or {}).get("referenceWidths")) or {}
    return {m: float(rw.get(m) or C.REFERENCE_WIDTHS[m]) for m in MODES}


def root_for(width, height, ref_widths=None):
    """(band mode, root font size px) at a viewport: clamp(min, 100vw, max) / (reference / 16), and on Desktop
    also at most 100vh / (safe height / 16) (the ultrawide guard, no floor: D10)."""
    ref = ref_widths or {m: float(C.REFERENCE_WIDTHS[m]) for m in MODES}
    if width < C.BREAKPOINTS["tablet"]:
        mode = "Mobile"
    elif width < C.BREAKPOINTS["desktop"]:
        mode = "Tablet"
    else:
        mode = "Desktop"
    lo, hi = C.SCALING_RANGES[mode]
    r = min(max(float(width), lo), hi) / (ref[mode] / C.DESIGN_UNIT_PX)
    if mode == "Desktop":
        r = min(r, float(height) / (C.SAFE_HEIGHTS["Desktop"] / C.DESIGN_UNIT_PX))
    return mode, r


def rendered_px(size_px, root, floor):
    """What a design size renders at in code: size x root / 16, and never below the floor where it applies."""
    r = float(size_px) * root / C.DESIGN_UNIT_PX
    if floor and C.floor_applies(size_px, floor):
        return max(r, float(floor["floorPx"]))
    return r


def floor_thresholds(size_px, floor, ref_widths=None):
    """Where the floor bites for one size (P-15): the root below which it applies, and the viewport widths and
    desktop heights that give that root. None = never inside that band."""
    ref = ref_widths or {m: float(C.REFERENCE_WIDTHS[m]) for m in MODES}
    root_below = float(floor["floorPx"]) * C.DESIGN_UNIT_PX / float(size_px)
    out = {"px": _num(size_px), "css": "max(%s, %spx)" % (C.css_rem(size_px), C.fmt(floor["floorPx"])),
           "rootBelowPx": round(root_below, 2)}
    for m in MODES:
        lo, hi = C.SCALING_RANGES[m]
        w = root_below * ref[m] / C.DESIGN_UNIT_PX
        out[m.lower() + "BelowWidth"] = round(w, 1) if w > lo else None
    out["desktopBelowHeight"] = round(root_below * C.SAFE_HEIGHTS["Desktop"] / C.DESIGN_UNIT_PX, 1)
    return out


def small_text_invariant(rows, floor, ref_widths=None, min_px=None):
    """D30 over the viewport grid (widths 320 to 5120, desktop heights from 480): no style renders below the floor,
    and no smaller design size renders larger than a bigger one. rows: [{"style", "size": {mode: px}}]."""
    min_px = float(min_px if min_px is not None else (floor or C.HOUSE_SMALL_TEXT_FLOOR)["floorPx"])
    problems, checked = [], 0
    for row in rows:      # a design size under the floor never shows at its own size: say so before the grid does
        for mode in MODES:
            s = row["size"][mode]
            if float(s) < min_px - 1e-9:
                problems.append("%s is %spx on %s, below the %spx floor: code would render it at %spx, not at its "
                                "Figma size. Use %spx or more, or, when the designer asks for smaller text, lower "
                                "the floor with answers layout.smallTextFloor (10 at the least)"
                                % (row["style"], C.fmt(s), mode, C.fmt(min_px), C.fmt(min_px), C.fmt(min_px)))
    for w in GRID_WIDTHS:
        heights = GRID_HEIGHTS if w >= C.BREAKPOINTS["desktop"] else [GRID_HEIGHTS[-1]]
        for h in heights:
            mode, root = root_for(w, h, ref_widths)
            checked += 1
            rend = {}
            for row in rows:
                s = row["size"][mode]
                r = rendered_px(s, root, floor)
                rend.setdefault(s, (r, row["style"]))
                if r < min_px - 1e-9:
                    problems.append("%s (%spx) renders %spx at %dx%d, below %spx"
                                    % (row["style"], C.fmt(s), C.fmt2(r), w, h, C.fmt(min_px)))
            sizes = sorted(rend)
            for x, y in zip(sizes, sizes[1:]):
                if rend[x][0] > rend[y][0] + 1e-9:
                    problems.append("%s (%spx) renders %spx, larger than %s (%spx) at %spx, at %dx%d"
                                    % (rend[x][1], C.fmt(x), C.fmt2(rend[x][0]), rend[y][1], C.fmt(y),
                                       C.fmt2(rend[y][0]), w, h))
    uniq = list(dict.fromkeys(problems))
    return {"ok": not uniq, "checked": checked, "problemCount": len(uniq), "problems": uniq[:6]}


def large_text(sizes, ref_widths=None):
    """P-14 / T-C18: the smallest type size that renders at 24px or more at the narrow end of every band, and the
    desktop height that keeps it so under the ultrawide guard."""
    ref = ref_widths or {m: float(C.REFERENCE_WIDTHS[m]) for m in MODES}
    scales = {m: C.SCALING_RANGES[m][0] / ref[m] for m in MODES}
    band = min(scales, key=scales.get)
    ms = scales[band]
    cand = sorted(s for s in sizes if float(s) * ms >= 24 - 1e-9)
    px = _num(cand[0]) if cand else None
    out = {"px": px, "minScale": round(ms, 4), "minScaleBand": band, "desktopMinHeightPx": None,
           "sentence": None, "sentenceTr": None}
    if px:
        h = 24.0 * C.SAFE_HEIGHTS["Desktop"] / float(px)
        out["desktopMinHeightPx"] = _num(round(h, 1))
        pct = int(math.floor(ms * 100))
        out["sentence"] = ("%spx and up in Figma: the root scales down to %d%% at the narrow end of a band, so this "
                           "size still renders at 24px or more; on desktop this holds while the viewport is at least "
                           "%spx tall." % (C.fmt(px), pct, C.fmt(round(h, 1))))
        # defect 15: one plain sentence for the designer, no root or band jargon
        out["sentenceTr"] = ("Büyük metin eşiği Figma'da %spx: kontrast kuralları büyük metne daha düşük bir oran "
                             "tanır ve büyük metni ekranda 24px'ten başlatır; yazılar dar pencerelerde %%%d%s kadar "
                             "küçülebildiği için Figma'da %spx ve üstü büyük metin sayılır (masaüstünde pencere "
                             "yüksekliği en az %spx olduğu sürece)." % (C.fmt(px), pct, _tr_dative(pct), C.fmt(px),
                                                                      C.fmt(round(h, 1))))
    return out


# ---------------------------------------------------------------------------------------------------------------
# derive()
# ---------------------------------------------------------------------------------------------------------------

def _variable(name, vtype, role, scopes, description, values, css=None):
    v = {"name": name, "type": vtype, "web": C.web_syntax(role, name), "scopes": list(scopes),
         "description": description, "values": values}
    if css:
        v["css"] = css
    return v


def derive(answers, context=None):
    """The type part of the model (BLUEPRINT 3.3). See the module docstring for the context keys."""
    ctx = _context(context)
    errs = C.validate_answers(answers)
    if errs:
        raise CwError("the answers do not validate: " + "; ".join(errs[:5]))
    a, _ = C.apply_defaults(answers)
    tone = a["direction"]["tone"]
    topt = TONE_TYPE[tone]
    weight_option = a["weight"]
    # the context's floor wins (Client-01 keeps its own); otherwise the house rule with the designer's floor, if any
    floor = ctx["smallTextFloor"] if "smallTextFloor" in (context or {}) else C.project_small_text_floor(a)
    warnings, notes_tr = [], []
    ref_widths = _ref_widths(a)

    # 1. families, roles, stand-ins (D17, D28) -------------------------------------------------------------------
    role_fam = _role_families(a)
    no_mono = not a["fonts"]["roles"].get("mono")
    act_roles = project_roles(not no_mono)        # five roles without a monospace family, six with one
    act_styles = project_styles(not no_mono)
    order, roles_of, entry_of = [], {}, {}
    for r in act_roles:
        f = role_fam[r]["family"]
        if f not in roles_of:
            order.append(f)
            roles_of[f] = []
            entry_of[f] = role_fam[r]
        roles_of[f].append(r)
    cls_of = {f: (entry_of[f].get("class") or "sans") for f in order}
    pname = _primitive_names(order, cls_of, roles_of)
    unused = [f["family"] for f in a["fonts"]["families"] if f["family"] not in roles_of]
    if unused:
        warnings.append("listed but used by no role: %s" % ", ".join(unused))

    base_w = {r: WEIGHT_STANDARD[r] + WEIGHT_NOTCH[weight_option] for r in act_roles}
    sizes = {}
    k = DISPLAY_SCALES[topt["displayScale"]]
    h2 = band_sizes(DESKTOP[("heading", "2xl")])
    for (r, s), d in DESKTOP.items():
        if r == "display":   # P-8 display rule, see DISPLAY_SCALES
            dd = step_down(d, k)
            sizes[(r, s)] = {"Desktop": dd, "Tablet": max(step_down(dd, 2), h2["Tablet"]), "Mobile": h2["Mobile"]}
        else:
            sizes[(r, s)] = band_sizes(d)
    lh_fixed = {}
    steps = dict(TRACKING_STEPS)
    weights = dict(base_w)
    overrides, weight_roles = _apply_overrides(a, sizes, lh_fixed, weights, steps)

    fams = {}
    real_names = {f.lower() for f in order}
    chosen = set()
    for f in order:
        e = entry_of[f]
        avail = e.get("availableInFigma")
        src = e.get("source") or "figma"
        insp = _inspected(e, ctx, warnings)
        need = avail is False or (avail is None and src == "file")
        standin, sinfo = None, None
        if avail is True and e.get("standIn"):
            warnings.append("%s is available in Figma, so its stand-in %s is not used" % (f, e["standIn"]))
        if need:
            if e.get("standIn"):
                standin = e["standIn"]
                # Where the stand-in really came from: the designer named it, unless answers.assumptions lists it
                # (the skill wrote it without asking, e.g. in pre-approved mode or in probe-read).
                idx = next((i for i, x in enumerate(a["fonts"]["families"]) if x.get("family") == f), None)
                noted = C.assumptions_at(a, "fonts.families[%d].standIn" % idx, standin) if idx is not None else []
                sinfo = {"choice": "assumption" if noted else "designer", "character": None, "basis": None,
                         "alternatives": []}
                if noted:
                    sinfo["reason"] = noted[0].get("reason")
            else:
                ch, basis = character_for(e, roles_of[f], tone, ctx, insp)
                needed = sorted({weights[r] for r in roles_of[f]})
                pick = pick_stand_in(ch, needed, real_names | chosen, ctx["figmaStyles"])
                standin = pick["family"]
                sinfo = {"choice": "proposed", "character": ch, "basis": basis,
                         "alternatives": [x["family"] for x in STAND_INS[ch] if x["family"] != standin]}
            chosen.add(standin.lower())
        figma = standin or f
        web = _web_weights(e, insp)
        fig = _figma_weights(figma, STAND_IN_INDEX.get(standin) if standin else None, ctx,
                             None if standin else web)
        if web and fig:
            eff = sorted(set(web) & set(fig)) or web
        else:
            eff = web or fig
        axes = dict(e.get("axes") or {})
        if not axes and insp and insp["axes"]:
            axes = {t: dict(v, inFigma=None) for t, v in insp["axes"].items()}
        fams[f] = {"family": f, "entry": e, "class": cls_of[f], "roles": roles_of[f], "name": pname[f],
                   "figma": figma, "standIn": standin, "standInInfo": sinfo, "source": src,
                   "availability": "yes" if avail is True else ("no" if avail is False else "unchecked"),
                   "webWeights": web, "figmaWeights": fig, "weights": eff, "axes": axes, "inspected": insp}

    # 2. weights: snap to what the face offers (an explicit override is kept and flagged) -------------------------
    weight_notes = []
    for r in act_roles:
        fd = fams[role_fam[r]["family"]]
        w = weights[r]
        if r in weight_roles:
            if fd["weights"] and w not in fd["weights"]:
                warnings.append("%s has no %d; the %s weight override keeps it" % (fd["figma"], w, r))
            continue
        nw = _snap(w, fd["weights"], weight_option)
        if nw != w:
            weight_notes.append({"role": r, "family": fd["family"], "wanted": w, "used": nw})
            notes_tr.append("%s %d ağırlığını içermiyor; %s rolü için en yakın ağırlık %d kullanıldı."
                            % (fd["figma"], w, r, nw))
            weights[r] = nw
        if fd["webWeights"] and weights[r] not in fd["webWeights"]:
            warnings.append("the web family %s has no %d (%s role): the browser would synthesise it"
                            % (fd["family"], weights[r], r))

    for f in order:   # style names with two spellings in the wild (SemiBold or Semi Bold): only the probe knows
        fd = fams[f]
        odd = sorted({weights[r] for r in fd["roles"] if weights[r] in (200, 600, 800)})
        if odd and fd["figma"] not in ctx["figmaStyles"]:
            warnings.append("%s: the style name for %s is not confirmed (%s or %s); pass the font probe result as "
                            "context figmaStyles" % (fd["figma"], ", ".join(map(str, odd)), WEIGHT_STYLES[odd[0]],
                                                     re.sub(r"(?<=[a-z])(?=[A-Z])", " ", WEIGHT_STYLES[odd[0]])))

    # 3. line heights and tracking -------------------------------------------------------------------------------
    lhs = {key: {m: lh_fixed.get((key, m), line_height(key[0], sizes[key][m])) for m in MODES} for key in sizes}
    role_class = {r: fams[role_fam[r]["family"]]["class"] for r in act_roles}
    assign = {}
    shifts = {}
    for st in act_styles:
        role = style_parts(st)[0]
        base = TRACKING_BASE.get(st, "wide" if role == "overline" else "normal")
        if base in TIGHT_LADDER:
            shift = min(len(TIGHT_LADDER) - 1, topt["trackingShift"] + CLASS_TRACKING_SHIFT.get(role_class[role], 0))
            shifts[role] = shift
            base = TIGHT_LADDER[min(TIGHT_LADDER.index(base) + shift, len(TIGHT_LADDER) - 1)]
        assign[st] = base
    used_steps = [n for n in TRACKING_ORDER if n in set(assign.values())]
    vals = [steps[n] for n in used_steps]
    if len(set(vals)) != len(vals):
        raise CwError("two letter-spacing steps have the same value %s: the CSS maps a style to its step by value; "
                      "change the override" % vals)

    # 4. optical sizing (D9) ---------------------------------------------------------------------------------------
    opsz_fams = []
    for f in order:
        ax = fams[f]["axes"].get("opsz")
        if ax is not None:
            opsz_fams.append({"family": f, "min": ax.get("min"), "max": ax.get("max"),
                              "inFigma": ax.get("inFigma")})
    policy = ctx["opticalSizing"]
    if policy is None:
        policy = "none" if opsz_fams else None
    css_none = policy == "none" and bool(opsz_fams)

    # 5. primitives ----------------------------------------------------------------------------------------------
    prims = []
    for f in order:
        fd = fams[f]
        e = fd["entry"]
        roles = fd["roles"]
        fallback = list(C.FONT_FALLBACKS[fd["class"]])
        web_family = f if fd["standIn"] else None
        stack = font_stack_plain(fd["figma"], fallback, web_family)
        if "body" in roles:
            lead = "Primary typeface"
        elif fd["class"] == "mono":
            lead = "Monospace companion"
        elif {"display", "heading"} & set(roles):
            lead = "Display typeface"
        else:
            lead = "Secondary typeface"
        if lead == "Monospace companion" and "mono" in roles:
            uses = ["technical labels"] + [ROLE_USES[r] for r in roles if r != "mono"] + ["data"]
        else:
            uses = [ROLE_USES[r] for r in roles]
        parts = ["%s for %s." % (lead, join_and(uses))]
        if not fd["standIn"] and fd["axes"]:
            in_figma = [t for t, x in fd["axes"].items() if (x or {}).get("inFigma") is True]
            if in_figma:
                parts.append("Variable font; axes available in Figma: %s." % ", ".join(in_figma))
            else:
                parts.append("Variable font; axes: %s." % ", ".join(fd["axes"]))
        if fd["standIn"]:
            # Defect 9: the switch goes through a new probe (probe -> apply-probe -> cw_model -> build -> verify), so
            # the descriptions, fonts[] and the CSS change together; never by editing this value by hand.
            parts.append("%s stands in for %s, which is not available in Figma yet; when it is, ask Claude to probe "
                         "the fonts again and update the foundation." % (fd["standIn"], f))
        ox = next((x for x in opsz_fams if x["family"] == f), None)
        if ox and policy in ("none", "auto"):
            rng = ("opsz %s to %s" % (C.fmt(ox["min"]), C.fmt(ox["max"]))) if ox["min"] is not None and \
                ox["max"] is not None else "opsz"
            if policy == "none":
                parts.append("The web font has an optical-size axis (%s); the theme CSS sets font-optical-sizing: "
                             "none on body, so code matches Figma." % rng)
            else:
                parts.append("The web font has an optical-size axis (%s) that browsers apply automatically, so large "
                             "text renders narrower in code than in Figma." % rng)
        parts.append("CSS: %s." % stack)
        parts.append("Raw family; use the role tokens %s in the Responsive collection."
                     % join_and(["font-family/" + r for r in roles]))
        if fd["name"] in roles:
            parts.append("The %s role shares this CSS variable, --font-%s." % (fd["name"], fd["name"]))
        css = {"fallback": fallback}
        if web_family:
            css["family"] = web_family
        prims.append(_variable("font-family/" + fd["name"], "STRING", "primitives", [], " ".join(parts),
                               {"Value": fd["figma"]}, css))
    for w in sorted(set(weights.values())):
        prims.append(_variable("font-weight/" + WEIGHT_NAMES[w], "FLOAT", "primitives", [],
                               C.compose(C.fmt(w), C.fragment("raw_weight")), {"Value": w}))
    all_sizes = sorted({sizes[k_][m] for k_ in sizes for m in MODES}, key=float)
    for s in all_sizes:
        prims.append(_variable("font-size/" + C.px_segment(s), "FLOAT", "primitives", [],
                               C.compose(C.px_dot_rem(s), C.fragment("raw_type_size")), {"Value": s}))
    all_lh = sorted({lhs[k_][m] for k_ in lhs for m in MODES}, key=float)
    for h in all_lh:
        name = "line-height/" + C.px_segment(h)
        grid = "On the 4px grid" if float(h) % 4 == 0 else ""
        prims.append(_variable(name, "FLOAT", "primitives", [],
                               C.compose("%s: %s" % (C.px_dot_rem(h), C.web_syntax("primitives", name)), grid,
                                         C.fragment("raw_line_height")), {"Value": h}))
    for n in used_steps:
        p = steps[n]
        users = [s for s in act_styles if assign[s] == n]
        prims.append(_variable("letter-spacing/" + n, "FLOAT", "primitives", [],
                               C.compose("%s of the font size = %s" % (C.percent_text(p), C.em_from_percent(p)),
                                         tracking_styles_text(users), C.fragment("letter_spacing_ref")),
                               {"Value": p}))

    # 6. Responsive role tokens ----------------------------------------------------------------------------------
    resp = []
    for r in act_roles:
        fd = fams[role_fam[r]["family"]]
        al = C.alias("Primitives", "font-family/" + fd["name"])
        extra = []
        if fd["standIn"]:
            head = "%s on every breakpoint, standing in for %s" % (fd["figma"], fd["family"])
        else:
            head = "%s on every breakpoint" % fd["figma"]
        if fd["name"] == r:
            extra.append("The role and the primitive share one CSS variable, --font-%s." % r)
        resp.append(_variable("font-family/" + r, "STRING", "responsive", GROUP_SCOPES["font-family"],
                              C.compose(ctx["purposes"][r], head, *extra, hint_classes="font-" + r),
                              {m: dict(al) for m in MODES}))
    for r in act_roles:
        w = weights[r]
        al = C.alias("Primitives", "font-weight/" + WEIGHT_NAMES[w])
        resp.append(_variable("font-weight/" + r, "FLOAT", "responsive", GROUP_SCOPES["font-weight"],
                              C.compose("Weight of the %s styles: %s" % (r, C.fmt(w)),
                                        C.fragment("weight_companion", role=r)),
                              {m: dict(al) for m in MODES}))
    for r in act_roles:
        for s in SIZES[r]:
            v = sizes[(r, s)]
            key = "%s-%s" % (r, s)
            resp.append(_variable("font-size/%s/%s" % (r, s), "FLOAT", "responsive", GROUP_SCOPES["font-size"],
                                  C.compose("Font size", C.per_mode_text(v), floor_text(v, floor),
                                            hint_classes="text-" + key),
                                  {m: C.alias("Primitives", "font-size/" + C.px_segment(v[m])) for m in MODES}))
    for r in act_roles:
        for s in SIZES[r]:
            v, sz = lhs[(r, s)], sizes[(r, s)]
            key = "%s-%s" % (r, s)
            resp.append(_variable("line-height/%s/%s" % (r, s), "FLOAT", "responsive", GROUP_SCOPES["line-height"],
                                  C.compose("Line height", C.per_mode_text(v),
                                            "Ratio to font size: " + _ratio_text(v, sz),
                                            C.fragment("line_height_companion", key=key)),
                                  {m: C.alias("Primitives", "line-height/" + C.px_segment(v[m])) for m in MODES}))

    # 7. text styles (F-20, F-21) --------------------------------------------------------------------------------
    styles, rows = [], []
    for st in act_styles:
        r, s = style_parts(st)
        fd = fams[role_fam[r]["family"]]
        sz, lh, w = sizes[(r, s)], lhs[(r, s)], weights[r]
        key = "%s-%s" % (r, s)
        upper = r in C.UPPERCASE_ROLES
        classes = "font-%s text-%s%s" % (r, key, " uppercase" if upper else "")
        p = steps[assign[st]]
        pairs = " · ".join("%s %s/%s" % (m, C.fmt(sz[m]), C.fmt(lh[m])) for m in MODES)
        desc = " ".join(x for x in [
            C.sentence(ctx["leads"][st]), "Uppercase." if upper else "", "Tailwind: %s." % classes,
            C.fragment("style_sets", key=key), "Size/line-height px: %s." % pairs, "Weight %s." % C.fmt(w),
            "Letter-spacing %s." % C.em_from_percent(p), floor_text(sz, floor)] if x)
        style = {"name": st, "fontFamily": fd["figma"], "fontStyle": _font_style(fd["figma"], w, ctx),
                 "fontSize": sz["Desktop"], "lineHeight": {"unit": "PIXELS", "value": lh["Desktop"]},
                 "letterSpacing": {"unit": "PERCENT", "value": p}, "textCase": "UPPER" if upper else "ORIGINAL",
                 "textDecoration": "NONE", "paragraphSpacing": 0, "leadingTrim": "NONE",
                 "bound": {"fontSize": "Responsive:font-size/%s/%s" % (r, s),
                           "fontFamily": "Responsive:font-family/" + r,
                           "lineHeight": "Responsive:line-height/%s/%s" % (r, s),
                           "fontWeight": "Responsive:font-weight/" + r},
                 "description": desc}
        styles.append(style)
        rows.append({"style": st, "role": r, "family": fd["family"], "figmaFamily": fd["figma"],
                     "size": dict(sz), "lineHeight": dict(lh),
                     "sizeRem": {m: C.fmt(C.rem_value(sz[m])) for m in MODES},
                     "lineHeightRem": {m: C.fmt(C.rem_value(lh[m])) for m in MODES},
                     "ratio": {m: C.fixed(lh[m] / sz[m], 3) for m in MODES},
                     "weight": w, "fontStyle": style["fontStyle"],
                     "tracking": {"step": assign[st], "percent": p, "text": C.percent_text(p),
                                  "em": C.em_from_percent(p)},
                     "case": style["textCase"], "classes": classes,
                     "floor": {m: "max(%s, %spx)" % (C.css_rem(sz[m]), C.fmt(floor["floorPx"]))
                               for m in MODES if floor and C.floor_applies(sz[m], floor)}})

    prims = C.house_sort("primitives", prims)
    resp = C.house_sort("responsive", resp)
    styles = C.house_sort_styles("text", styles)

    # 8. model.fonts and the report ------------------------------------------------------------------------------
    fonts, fam_report = [], []
    for f in order:
        fd, e = fams[f], fams[f]["entry"]
        mf = {"family": f, "class": fd["class"], "source": fd["source"]}
        if e.get("file"):
            mf["file"] = e["file"]
        if fd["axes"]:
            mf["axes"] = fd["axes"]
        if e.get("weights"):
            mf["weights"] = list(e["weights"])
        mf.update({"availableInFigma": e.get("availableInFigma"), "standIn": fd["standIn"],
                   "webLicense": e.get("webLicense") or "unknown", "roles": list(fd["roles"])})
        fonts.append(mf)
        fr = {"family": f, "class": fd["class"], "roles": fd["roles"], "primitive": "font-family/" + fd["name"],
              "figmaFamily": fd["figma"], "availability": fd["availability"], "source": fd["source"],
              "webLicense": mf["webLicense"], "stack": font_stack_plain(fd["figma"], C.FONT_FALLBACKS[fd["class"]],
                                                                         f if fd["standIn"] else None),
              "weights": {r: weights[r] for r in fd["roles"]}, "standIn": fd["standIn"]}
        if fd["standIn"]:
            fr.update(fd["standInInfo"])
            fr["standInChoice"] = fr.pop("choice")
            ch = fr.get("character")
            fr["standInSourceTr"] = stand_in_source_tr(fr["standInChoice"], ch)
            fr["noteTr"] = stand_in_note_tr(f, fd["standIn"], fr["standInSourceTr"], fd["name"])
            notes_tr.append(fr["noteTr"])
        elif fd["availability"] == "unchecked":
            notes_tr.append("%s ailesinin Figma'da olup olmadığı henüz denetlenmedi; kurulumdan önce fontlar "
                            "Figma'da yoklanır." % f)
            warnings.append("%s: Figma availability not checked yet (run the font probe)" % f)
        if mf["webLicense"] != "yes":
            notes_tr.append("%s için web lisansı doğrulanmadı; @font-face şablonu lisans kontrolünden sonra "
                            "doldurulmalı." % f)
        fam_report.append(fr)
    if no_mono:
        notes_tr.append("Projede monospace font yok; mono rolü, Mono stilleri ve mono token'ları kurulmaz.")

    opsz_note = opsz_tr = None
    if css_none:
        names = join_and(["%s (opsz %s–%s)" % (x["family"], C.fmt(x["min"]), C.fmt(x["max"]))
                          if x["min"] is not None else x["family"] for x in opsz_fams])
        opsz_note = ("%s has an optical-size axis; the theme CSS sets font-optical-sizing: none on body so code "
                     "matches Figma (D9): codegen base.fontOpticalSizing = none." % names)
        opsz_tr = ("%s optik boyut (opsz) ekseni olan değişken bir font. Figma bu ekseni boyuta göre otomatik "
                   "uygulamadığı için tema CSS'i body'de font-optical-sizing: none kullanıyor; böylece kod Figma ile "
                   "aynı görünür." % _tr_join([x["family"] for x in opsz_fams]))
        notes_tr.append(opsz_tr)
    elif opsz_fams and policy == "auto":
        opsz_note = ("Optical sizing stays automatic in code (designer's choice): large text renders narrower than in "
                     "Figma.")
    elif opsz_fams and policy == "open":
        opsz_note = "Optical sizing is undecided (Client-01 state): nothing is written."

    floor_rep = {"policy": floor, "sentence": C.floor_sentence(floor), "tokens": [], "styles": [], "sizes": [],
                 "invariant": None, "noteTr": None}
    if floor:
        floored = sorted({sizes[k_][m] for k_ in sizes for m in MODES if C.floor_applies(sizes[k_][m], floor)},
                         key=float)
        floor_rep["tokens"] = ["font-size/%s/%s" % k_ for k_ in sizes
                               if any(C.floor_applies(sizes[k_][m], floor) for m in MODES)]
        floor_rep["styles"] = [row["style"] for row in rows if row["floor"]]
        floor_rep["sizes"] = [floor_thresholds(s, floor, ref_widths) for s in floored]
        if "belowPx" in floor:
            floor_rep["noteTr"] = ("Kodda %spx altındaki yazılar hiçbir ekranda %spx'in altına inmez: max(…, %spx)."
                                   % (C.fmt(floor["belowPx"]), C.fmt(floor["floorPx"]), C.fmt(floor["floorPx"])))
        else:
            floor_rep["noteTr"] = ("Kodda %spx yazılar hiçbir ekranda %spx'in altına inmez: max(%s, %spx)."
                                   % (C.fmt(floor["sizePx"]), C.fmt(floor["floorPx"]), C.css_rem(floor["sizePx"]),
                                      C.fmt(floor["floorPx"])))
    floor_rep["invariant"] = small_text_invariant(rows, floor, ref_widths)

    lt = large_text(all_sizes, ref_widths)
    margins = ((a.get("layout") or {}).get("pageMargin")) or {}
    containers = {m: _num(ctx["containers"].get(m) or (ref_widths[m] - 2 * float(margins.get(m) or
                                                                                 C.PAGE_MARGINS[m])))
                  for m in MODES}
    fit = {"style": "Display/XL", "size": dict(sizes[("display", "xl")]), "containers": containers,
           "targetPct": FIT_TARGET_PCT,
           "scrollbarLossPct": {m: round(100.0 * SCROLLBAR_PX / (containers[m] * C.SCALING_RANGES[m][0]
                                                                  / ref_widths[m]), 2) for m in MODES},
           "testWord": test_word(ctx["headline"]),
           "note": "Measure the longest word of the hero headline, with its punctuation, in Display/XL in Figma per "
                   "mode: about 95% of the container at most on Desktop, and a spare above the scrollbar loss in "
                   "every band (F-55, T-C14)."}

    anchor = (tone == "minimal" and weight_option == "lighter" and not overrides["applied"])
    report = {
        "module": "type",
        "options": {"tone": tone, "displayScale": topt["displayScale"], "weight": weight_option,
                    "trackingShift": shifts, "anchor": anchor},
        "families": fam_report,
        "roles": {r: {"family": role_fam[r]["family"], "figmaFamily": fams[role_fam[r]["family"]]["figma"],
                      "primitive": "font-family/" + fams[role_fam[r]["family"]]["name"], "weight": weights[r],
                      "fontStyle": _font_style(fams[role_fam[r]["family"]]["figma"], weights[r], ctx)}
                  for r in act_roles},
        "noMonoFace": no_mono,
        "weights": {"option": weight_option, "roles": dict(weights), "snapped": weight_notes},
        "tracking": {"steps": {n: steps[n] for n in used_steps}, "assignment": assign},
        "scale": rows,
        "primitives": {g: [v["name"] for v in prims if v["name"].startswith(g + "/")] for g in PRIMITIVE_GROUPS},
        "floor": floor_rep,
        "largeText": lt,
        "opticalSizing": {"policy": policy, "families": opsz_fams, "cssNone": css_none, "note": opsz_note,
                          "noteTr": opsz_tr},
        "standIns": [x for x in fam_report if x["standIn"]],
        "fit": fit,
        "overrides": overrides,
        "warnings": warnings,
        "notesTr": list(dict.fromkeys(notes_tr)),
        "counts": {"primitives": len(prims), "responsive": len(resp), "textStyles": len(styles)},
        "modelFonts": fonts,     # model.fonts (BLUEPRINT 3.2): the assembler copies this list as it is
    }
    part = {"variables": {"primitives": prims, "theme": [], "responsive": resp, "component": []},
            "textStyles": styles, "effectStyles": [], "gridStyles": [], "report": report}
    problems = check_part(part, exempt={("line-height/%s/%s" % key, m) for key, m in lh_fixed}, mono=not no_mono)
    if floor and "belowPx" in floor and not floor_rep["invariant"]["ok"]:
        # D30: the house floor promises no text below the floor and no smaller size rendering larger
        problems += ["D30 " + p for p in floor_rep["invariant"]["problems"]]
    report["checks"] = {"ok": not problems, "count": len(problems), "problems": problems[:30]}
    return part


def model_fonts(answers, context=None):
    """The model.fonts list (BLUEPRINT 3.2) for these answers, with the stand-ins cw_type picks."""
    return derive(answers, context)["report"]["modelFonts"]


# ---------------------------------------------------------------------------------------------------------------
# Checks (type.md T-C01 to T-C10 and F-27) on a Part or an assembled model
# ---------------------------------------------------------------------------------------------------------------

def _type_view(obj):
    if "collections" in obj:
        prim = [v for v in C.collection_by_role(obj, "primitives")["variables"]
                if v["name"].split("/")[0] in PRIMITIVE_GROUPS]
        resp = [v for v in C.collection_by_role(obj, "responsive")["variables"]
                if v["name"].split("/")[0] in ROLE_GROUPS]
        floor = (obj.get("codegen") or {}).get("smallTextFloor")
        return prim, resp, obj.get("textStyles") or [], floor, True
    rep = (obj.get("report") or {}).get("floor") or {}
    return (obj["variables"]["primitives"], obj["variables"]["responsive"], obj.get("textStyles") or [],
            rep.get("policy"), False)


# T-C16: each usage word is claimed by exactly one role (purposes and style leads)
USAGE_WORDS = {"eyebrows": r"\beyebrows?\b", "tags": r"\btags?\b", "index numbers": r"\bindex numbers?\b",
               "buttons": r"\bbuttons?\b", "links": r"\blinks?\b", "navigation": r"\bnavigation\b",
               "inputs": r"\binputs?\b", "credits": r"\bcredits?\b", "legal notes": r"\blegal\b",
               "annotations": r"\bannotations?\b"}


def check_part(obj, exempt=(), mono=None):
    """[problem] for the type part of a Part or a model: role completeness (T-C01), bindings (T-C02), style statics
    (T-C03), alias discipline and use (T-C04), the line-height rules, the 4px grid and the no-increase rule (T-C05,
    F-27), tracking lists (T-C06), description lint and the floor sentence (T-C07, T-C08), WEB syntax and shared CSS
    names (T-C09), scopes (T-C10), usage words (T-C16), stale hints (T-C17) and the house order (D31).
    exempt: (line-height token, mode) pairs a designer override set, which the line-height rule does not judge.
    mono: True or False when the caller knows whether the project has a monospace family; None reads it from the
    part (any mono token or Mono style). The mono role is all or nothing: six roles and 21 styles, or five and 19."""
    exempt = set(exempt)
    prim, resp, styles, floor, is_model = _type_view(obj)
    P = {v["name"]: v for v in prim}
    R = {v["name"]: v for v in resp}
    out = []
    if mono is None:
        mono = any(n.split("/")[1:2] == ["mono"] and n.split("/")[0] in ROLE_GROUPS for n in R) or \
            any(st["name"].startswith("Mono/") for st in styles)
    roles, style_names = project_roles(mono), project_styles(mono)

    def val(name, mode):
        v = R.get(name)
        if v is None:
            return None
        x = v["values"].get(mode)
        if C.is_alias(x):
            coll, n = C.parse_ref(x["alias"])
            if coll != "Primitives" or n not in P:
                return None
            return P[n]["values"].get("Value")
        return x

    # T-C01 role completeness, no orphans
    for r in roles:
        for g in ("font-family", "font-weight"):
            if "%s/%s" % (g, r) not in R:
                out.append("T-C01 missing Responsive %s/%s" % (g, r))
    want = {"%s/%s" % (r, s) for r in roles for s in SIZES[r]}
    for g in ("font-size", "line-height"):
        have = {n[len(g) + 1:] for n in R if n.startswith(g + "/")}
        out += ["T-C01 missing Responsive %s/%s" % (g, x) for x in sorted(want - have)]
        out += ["T-C01 orphan Responsive %s/%s" % (g, x) for x in sorted(have - want)]
    names = [s["name"] for s in styles]
    if sorted(names) != sorted(style_names):
        out.append("T-C01 text styles %s, want the %d house styles" % (sorted(set(names) ^ set(style_names)),
                                                                             len(style_names)))
    # T-C02 bindings, T-C03 statics
    tracking_vals = {}
    for v in prim:
        if v["name"].startswith("letter-spacing/"):
            tracking_vals.setdefault(v["values"].get("Value"), []).append(v["name"])
    used_tracking = set()
    for s in styles:
        if s["name"] not in style_names:
            continue
        r, z = style_parts(s["name"])
        b = {"fontSize": "Responsive:font-size/%s/%s" % (r, z), "fontFamily": "Responsive:font-family/" + r,
             "lineHeight": "Responsive:line-height/%s/%s" % (r, z), "fontWeight": "Responsive:font-weight/" + r}
        if s.get("bound") != b:
            out.append("T-C02 %s must bind exactly its own four role tokens" % s["name"])
            continue
        size = val("font-size/%s/%s" % (r, z), "Desktop")
        lh = val("line-height/%s/%s" % (r, z), "Desktop")
        fam = val("font-family/" + r, "Desktop")
        wgt = val("font-weight/" + r, "Desktop")
        if size is not None and s["fontSize"] != size:
            out.append("T-C03 %s fontSize %s, Desktop token %s" % (s["name"], s["fontSize"], size))
        if lh is not None and s["lineHeight"] != {"unit": "PIXELS", "value": lh}:
            out.append("T-C03 %s lineHeight must be PIXELS %s" % (s["name"], lh))
        if fam is not None and s["fontFamily"] != fam:
            out.append("T-C03 %s fontFamily %s, token %s" % (s["name"], s["fontFamily"], fam))
        sw, sit = weight_of_style(s["fontStyle"])
        if wgt is not None and (sw != wgt or sit):
            out.append("T-C03 %s fontStyle %s does not match weight %s" % (s["name"], s["fontStyle"], wgt))
        case = "UPPER" if r in C.UPPERCASE_ROLES else "ORIGINAL"
        if s["textCase"] != case:
            out.append("T-C03 %s textCase %s, want %s" % (s["name"], s["textCase"], case))
        if s["textDecoration"] != "NONE" or s.get("paragraphSpacing", 0) != 0 or s.get("leadingTrim", "NONE") != "NONE":
            out.append("T-C03 %s decoration, paragraph spacing or leading trim is not the house default" % s["name"])
        ls = s["letterSpacing"]
        hits = tracking_vals.get(ls.get("value"), [])
        if ls.get("unit") != "PERCENT" or len(hits) != 1:
            out.append("T-C03 %s letter spacing %s must equal exactly one letter-spacing primitive" % (s["name"], ls))
        else:
            used_tracking.add(hits[0])
    # T-C04 alias discipline and use; T-C05 grid and order
    used = set()
    for name, v in R.items():
        for m in MODES:
            x = v["values"].get(m)
            if not C.is_alias(x) or C.parse_ref(x["alias"])[0] != "Primitives" or C.parse_ref(x["alias"])[1] not in P:
                out.append("T-C04 %s (%s) must alias a type primitive" % (name, m))
            else:
                used.add(C.parse_ref(x["alias"])[1])
    for n in P:
        if n.split("/")[0] in ("font-family", "font-weight", "font-size", "line-height") and n not in used:
            out.append("T-C04 primitive %s is not used by any role token" % n)
        if n.startswith("letter-spacing/") and n not in used_tracking:
            out.append("T-C04 letter-spacing primitive %s matches no text style" % n)
    for r in roles:
        for m in MODES:
            prev = None
            for z in SIZES[r]:
                lname = "line-height/%s/%s" % (r, z)
                cur = (val("font-size/%s/%s" % (r, z), m), val(lname, m))
                if cur[1] is not None and float(cur[1]) % 4:
                    out.append("T-C05 %s (%s) %s is off the 4px grid" % (lname, m, cur[1]))
                if None not in cur and (lname, m) not in exempt:
                    if cur[1] != line_height(r, cur[0]):
                        out.append("T-C05 %s (%s) is %s; the rule gives %s for %spx (F-23 to F-25)"
                                   % (lname, m, C.fmt(cur[1]), line_height(r, cur[0]), C.fmt(cur[0])))
                    elif r == "display" and not 0.9 - 1e-9 <= float(cur[1]) / float(cur[0]) <= 0.94 + 1e-9:
                        out.append("T-C05 %s (%s) ratio %s is outside 0.90 to 0.94"
                                   % (lname, m, C.fixed(float(cur[1]) / float(cur[0]), 3)))
                if prev and None not in prev and None not in cur and (cur[0] > prev[0] or cur[1] > prev[1]):
                    out.append("T-C05 %s grows down the %s role in %s (F-27)" % (style_name(r, z), r, m))
                prev = cur
    # T-C06 tracking descriptions list exactly their styles
    for v in prim:
        if not v["name"].startswith("letter-spacing/"):
            continue
        users = [s["name"] for s in styles if s["letterSpacing"].get("value") == v["values"].get("Value")]
        if users and (" %s." % tracking_styles_text(users)) not in v["description"]:
            out.append("T-C06 %s must list %s" % (v["name"], tracking_styles_text(users)))
    # T-C07 / T-C08 description lint and the floor sentence; T-C09 WEB syntax; T-C10 scopes
    for coll, vs in (("primitives", prim), ("responsive", resp)):
        for v in vs:
            for lvl, msg in C.lint_description(v["description"], "variable"):
                out.append("T-C07 %s: %s" % (v["name"], msg))
            if v["web"] != C.web_syntax(coll, v["name"]):
                out.append("T-C09 %s WEB syntax %s, want %s" % (v["name"], v["web"], C.web_syntax(coll, v["name"])))
            want_scopes = [] if coll == "primitives" else GROUP_SCOPES[v["name"].split("/")[0]]
            if v["scopes"] != want_scopes:
                out.append("T-C10 %s scopes %s, want %s" % (v["name"], v["scopes"], want_scopes))
    for s in styles:
        for lvl, msg in C.lint_description(s["description"], "text-style"):
            out.append("T-C07 %s: %s" % (s["name"], msg))
    if floor is not None or not is_model:
        for name, v in R.items():
            if not name.startswith("font-size/"):
                continue
            vals = {m: val(name, m) for m in MODES}
            if None in vals.values():
                continue
            has = "never renders below" in v["description"]
            if has != bool(floor_text(vals, floor)):
                out.append("T-C07 %s: the floor sentence %s" % (name, "is missing" if not has else "does not apply"))
    # T-C09 shared CSS names: a role and a primitive of the same name share --font-NAME, and both say so (F-12)
    for r in roles:
        pn = "font-family/" + r
        if pn not in P or pn not in R:
            continue
        tgt = R[pn]["values"].get("Desktop")
        if not (C.is_alias(tgt) and C.parse_ref(tgt["alias"]) == ("Primitives", pn)):
            out.append("T-C09 --font-%s would name two families: the role does not alias the primitive" % r)
            continue
        if "The %s role shares this CSS variable, --font-%s." % (r, r) not in P[pn]["description"] or \
                "The role and the primitive share one CSS variable, --font-%s." % r not in R[pn]["description"]:
            out.append("T-C09 font-family/%s: both descriptions must state the shared CSS variable" % r)
    # T-C16 usage words; T-C17 stale hints
    texts = {r: [] for r in roles}
    for name, v in R.items():
        if name.startswith("font-family/") and name.split("/")[1] in texts:
            texts[name.split("/")[1]].append(v["description"].split("Tailwind:")[0])
    for st in styles:
        if st["name"] in style_names:
            texts[style_parts(st["name"])[0]].append(st["description"].split("Tailwind:")[0])
    for word, pat in USAGE_WORDS.items():
        claims = [r for r in roles if any(re.search(pat, t, re.I) for t in texts[r])]
        if len(claims) > 1:
            out.append("T-C16 %s is claimed by %s; one role only" % (word, " and ".join(claims)))
    for v in prim:
        if "Tailwind:" in v["description"]:
            out.append("T-C17 %s: a primitive has no utility hint" % v["name"])
    for st in styles:
        if st["name"].startswith("Overline/") and "font-mono" in st["description"]:
            out.append("T-C17 %s: overline styles use font-overline, never font-mono" % st["name"])
    if not is_model:
        out += ["order: primitives: " + p for p in C.house_order_problems("primitives", prim)]
        out += ["order: responsive: " + p for p in C.house_order_problems("responsive", resp)]
        if [s["name"] for s in styles] != style_names:
            out.append("order: text styles must run %s to %s" % (style_names[0], style_names[-1]))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Preview table (Turkish for the designer; English on request)
# ---------------------------------------------------------------------------------------------------------------

def scale_markdown(rows, lang="tr"):
    """The type scale per mode as a Markdown table: size/line height in px, then in rem, per mode; weight, letter
    spacing, case and the utility classes. Floored cells carry an asterisk and a footnote. About 3.3 KB."""
    tr = lang == "tr"
    unit = " (px · rem)"
    head = (["Stil", "Masaüstü" + unit, "Tablet" + unit, "Mobil" + unit, "Ağırlık", "Harf aralığı", "Harf",
             "Tailwind"] if tr else
            ["Style", "Desktop" + unit, "Tablet" + unit, "Mobile" + unit, "Weight", "Letter spacing", "Case",
             "Tailwind"])
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    any_floor = False
    for row in rows:
        cells = [row["style"]]
        for m in MODES:
            c = "%s/%s · %s/%s" % (C.fmt(row["size"][m]), C.fmt(row["lineHeight"][m]), row["sizeRem"][m],
                                   row["lineHeightRem"][m])
            if m in row["floor"]:
                c += " *"
                any_floor = True
            cells.append(c)
        cells.append("%s %s" % (row["weight"], row["fontStyle"]))
        cells.append("%s · %s" % (row["tracking"]["text"], row["tracking"]["em"]))
        cells.append(("BÜYÜK HARF" if tr else "Uppercase") if row["case"] == "UPPER" else
                     ("olduğu gibi" if tr else "As typed"))
        cells.append("`%s`" % row["classes"])
        out.append("| " + " | ".join(cells) + " |")
    if any_floor:
        out.append("")
        out.append("\\* " + ("Kodda bu boyut 11px'in altına inmez: max(…, 11px)." if tr else
                             "In code this size never renders below 11px: max(…, 11px)."))
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------------------------
# The Figma font probe (runtime step: fonts -> probe -> stand-ins) and its result
# ---------------------------------------------------------------------------------------------------------------

def probe_js(families):
    """use_figma code (read-only) that returns [{family, count, styles, near}] for each family: how many styles
    Figma lists, the upright normal-width ones by name (at most 40, so a family with twenty weights is not cut), and near
    matches that differ only in case or spaces. The return stays under about 3 KB for 12 ordinary families."""
    fams = sorted({f for f in families if f})
    if not fams:
        raise CwError("probe-js needs at least one family")
    if len(fams) > 12:
        raise CwError("probe at most 12 families per call")
    return ("// msay-design font probe (cw_type.py probe-js): read-only, lists the styles Figma has.\n"
            "const want = %s;\n"
            "const all = await figma.listAvailableFontsAsync();\n"
            "const key = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');\n"
            "const skip = /italic|oblique|condensed|compressed|narrow|extended|expanded/i;\n"
            # defect 5: the plain weight names first, so a cut drops optical sizes and other cuts, never a weight;
            # cut: true says the list is not complete
            "const plain = /^(thin|hairline|(extra|ultra)\\s*light|light|regular|normal|book|roman|medium|"
            "(semi|demi)\\s*bold|bold|(extra|ultra)\\s*bold|black|heavy)$/i;\n"
            "return want.map(f => {\n"
            "  const all_styles = all.filter(x => x.fontName.family === f).map(x => x.fontName.style);\n"
            "  const up = all_styles.filter(s => !skip.test(s));\n"
            "  const styles = up.filter(s => plain.test(s)).concat(up.filter(s => !plain.test(s))).slice(0, 40);\n"
            "  const near = all_styles.length ? [] : [...new Set(all.filter(x => key(x.fontName.family) === key(f))\n"
            "    .map(x => x.fontName.family))].slice(0, 3);\n"
            "  const r = { family: f, count: all_styles.length, styles, near };\n"
            "  if (up.length > styles.length) r.cut = true;\n"
            "  return r;\n"
            "});\n" % json.dumps(fams, ensure_ascii=False))


def probe_families(answers, context=None):
    """The families one probe should check (at most 12): every family in the answers, the designer's stand-ins, and
    for each family not yet confirmed in Figma the whole stand-in row of its character, so a single probe round
    covers whichever stand-in derive() then picks (D17)."""
    a, _ = C.apply_defaults(answers)
    ctx = _context(context)
    role_fam = _role_families(a)
    roles_of = {}
    for r in ROLES:
        roles_of.setdefault(role_fam[r]["family"], []).append(r)
    fams = a["fonts"]["families"]
    out = [f["family"] for f in fams]
    out += [f["standIn"] for f in fams if f.get("standIn")]
    for f in fams:
        if f.get("availableInFigma") is True or f.get("standIn") or f["family"] not in roles_of:
            continue
        ch, _ = character_for(f, roles_of[f["family"]], a["direction"]["tone"], ctx)
        out += [e["family"] for e in STAND_INS[ch]]
    return list(dict.fromkeys(out))[:12]


def apply_probe(answers, probe):
    """(answers, changes): availableInFigma from the probe for every family it covers, and the static weights from
    the probe's upright styles when the answers list none and give no wght range. A stand-in that answers.assumptions
    lists (the skill's own pick) is removed with its entry once the real family is in Figma, so no text keeps
    reporting an assumption that is no longer in use; a stand-in the designer named stays. The input is not changed."""
    a = copy.deepcopy(answers)
    if isinstance(probe, dict) and "result" in probe:
        probe = probe["result"]
    if not isinstance(probe, list):
        raise CwError("the probe result must be the list the probe returned")
    by = {}
    for p in probe:
        if isinstance(p, dict) and p.get("family"):
            by[p["family"]] = p
    changes = []
    for i, f in enumerate((a.get("fonts") or {}).get("families", [])):
        p = by.get(f["family"])
        if p is None:
            continue
        styles = [s for s in p.get("styles") or [] if isinstance(s, str)]
        av = bool(styles) or bool(p.get("count"))
        if f.get("availableInFigma") != av:
            f["availableInFigma"] = av
            changes.append("%s: availableInFigma %s" % (f["family"], str(av).lower()))
        path = "fonts.families[%d].standIn" % i
        if av and f.get("standIn") and any(e.get("path") == path for e in a.get("assumptions") or []):
            changes.append("%s is in Figma now: its assumed stand-in %s and the assumptions entry were removed"
                           % (f["family"], f["standIn"]))
            f["standIn"] = None
            a["assumptions"] = [e for e in a["assumptions"] if e.get("path") != path]
            if not a["assumptions"]:
                del a["assumptions"]
        ax = (f.get("axes") or {}).get("wght") or {}
        if p.get("cut"):
            changes.append("%s: Figma lists more styles than the probe returned; the weights are not read from it, "
                           "ask the designer which weights to use" % f["family"])
        if av and not p.get("cut") and not f.get("weights") and not ("min" in ax and "max" in ax):
            ws = sorted({w for w, it in (weight_of_style(s) for s in styles) if w and not it})
            if ws:
                f["weights"] = ws
                changes.append("%s: weights %s" % (f["family"], ws))
        if not av and p.get("near"):
            changes.append("%s: not found; Figma has %s (check the spelling)" % (f["family"], ", ".join(p["near"])))
        st = f.get("standIn")
        if st and st in by and not by[st].get("styles"):
            changes.append("%s: the stand-in %s is not in Figma either" % (f["family"], st))
    changes += _probe_proposals(a, by)
    return a, changes


def _probe_proposals(a, by):
    """One line per family the probe found missing that has no stand-in yet: the closest stand-in the probe saw in
    Figma, for the designer to confirm (interview.md: the Yedek font question) before standIn is written."""
    out = []
    try:
        full, _ = C.apply_defaults(a)
        role_fam = _role_families(full)
    except CwError:
        return out
    roles_of = {}
    for r in ROLES:
        roles_of.setdefault(role_fam[r]["family"], []).append(r)
    styles = {k: [s for s in (v.get("styles") or []) if isinstance(s, str)] for k, v in by.items()}
    taken = {f["family"].lower() for f in full["fonts"]["families"]}
    for f in full["fonts"]["families"]:
        if f.get("availableInFigma") is not False or f.get("standIn") or f["family"] not in roles_of:
            continue
        ch, _ = character_for(f, roles_of[f["family"]], full["direction"]["tone"])
        seen = [e["family"] for e in STAND_INS[ch] if styles.get(e["family"])]
        if not seen:
            out.append("%s: needs a stand-in (%s); the probe saw none of %s: probe them first"
                       % (f["family"], ch, ", ".join(e["family"] for e in STAND_INS[ch])))
            continue
        needed = sorted({WEIGHT_STANDARD[r] + WEIGHT_NOTCH[full["weight"]] for r in roles_of[f["family"]]})
        pick = pick_stand_in(ch, needed, taken, {e["family"]: styles.get(e["family"], []) for e in STAND_INS[ch]})
        rest = [x for x in seen if x != pick["family"]]
        out.append("%s: needs a stand-in; closest in Figma: %s (%s)%s. Confirm it, then set standIn."
                   % (f["family"], pick["family"], ch, "; also %s" % ", ".join(rest) if rest else ""))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Display/XL fit (type.md 5.2 item 5, F-55, T-C14): measure the test word in Figma, then judge it here
# ---------------------------------------------------------------------------------------------------------------

FIT_TOLERANCE_PCT = 0.5     # "about 95%": Client-01's REASSEMBLED. measured 94.87% of 1344px


def fit_js(part, headline):
    """use_figma code that measures the Display/XL test word at the size of every mode, with the style's family,
    weight, tracking and case. It makes one temporary text node per mode and removes it in the same call (nothing
    stays in the file), and returns {word, family, style, widths: {mode: px}}."""
    word = test_word(headline)
    if not word:
        raise CwError("fit-js needs the hero headline (P-13)")
    st = next(s for s in part["textStyles"] if s["name"] == "Display/XL")
    row = next(r for r in part["report"]["scale"] if r["style"] == "Display/XL")
    spec = {"word": word, "family": st["fontFamily"], "style": st["fontStyle"],
            "tracking": st["letterSpacing"]["value"], "upper": st["textCase"] == "UPPER", "sizes": row["size"]}
    return ("// msay-design Display/XL fit (cw_type.py fit-js, T-C14): temporary text nodes, removed again.\n"
            "const spec = %s;\n"
            "await figma.loadFontAsync({ family: spec.family, style: spec.style });\n"
            "const widths = {};\n"
            "for (const [mode, size] of Object.entries(spec.sizes)) {\n"
            "  const t = figma.createText();\n"
            "  try {\n"
            "    t.fontName = { family: spec.family, style: spec.style };\n"
            "    t.fontSize = size;\n"
            "    t.letterSpacing = { unit: 'PERCENT', value: spec.tracking };\n"
            "    t.textCase = spec.upper ? 'UPPER' : 'ORIGINAL';\n"
            "    t.textAutoResize = 'WIDTH_AND_HEIGHT';\n"
            "    t.characters = spec.word;\n"
            "    widths[mode] = Math.round(t.width * 100) / 100;\n"
            "  } finally {\n"
            "    t.remove();\n"
            "  }\n"
            "}\n"
            "return { word: spec.word, family: spec.family, style: spec.style, widths };\n"
            % json.dumps(spec, ensure_ascii=False))


def fit_check(part, measured):
    """T-C14 on measured widths ({widths: {mode: px}} or {mode: px}): the test word is at most about 95% of the
    Desktop container, and in every band the spare exceeds the worst scrollbar loss. Returns {ok, rows, advice}:
    advice names the override that moves Display/XL one ladder step (down when it is too wide; up on Desktop when
    the next step still fits)."""
    if isinstance(measured, dict) and "result" in measured:
        measured = measured["result"]
    widths = measured.get("widths", measured) if isinstance(measured, dict) else None
    if not isinstance(widths, dict) or not all(isinstance(widths.get(m), (int, float)) for m in MODES):
        raise CwError("the fit result needs a width for Desktop, Tablet and Mobile")
    fit = part["report"]["fit"]
    rows, advice = {}, []
    for m in MODES:
        size = fit["size"][m]
        pct = 100.0 * widths[m] / fit["containers"][m]
        limit = 100.0 - fit["scrollbarLossPct"][m]
        if m == "Desktop":
            limit = min(limit, fit["targetPct"] + FIT_TOLERANCE_PCT)
        ok = pct <= limit + 1e-9
        rows[m] = {"size": size, "width": widths[m], "container": fit["containers"][m], "pct": round(pct, 2),
                   "limitPct": round(limit, 2), "ok": ok}
        if not ok:
            advice.append({"token": "Responsive:font-size/display/xl", "mode": m, "value": step_down(size, 1),
                           "why": "%s is %.1f%% of the container, over %.1f%%" % (m, pct, limit)})
    d = rows["Desktop"]
    up = [v for v in LADDER if v > d["size"]]
    high = part["report"]["options"]["displayScale"] == "high"    # medium and low are deliberate tone choices
    if high and d["ok"] and up and d["pct"] * up[0] / float(d["size"]) <= fit["targetPct"] + FIT_TOLERANCE_PCT:
        advice.append({"token": "Responsive:font-size/display/xl", "mode": "Desktop", "value": up[0],
                       "why": "Desktop would still fit at %spx (%.1f%%): the largest size that fits is the rule"
                              % (up[0], d["pct"] * up[0] / float(d["size"]))})
    return {"ok": all(r["ok"] for r in rows.values()), "rows": rows, "advice": advice}


# ---------------------------------------------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------------------------------------------

def _synthetic_font(family="Test Sans", sub="Regular", weight=400, axes=(), fixed_pitch=False, family_class=0x0805,
                    licence="Licensed under the SIL Open Font License, Version 1.1", sfnt=b"\x00\x01\x00\x00"):
    """Bytes of a minimal sfnt (name, OS/2, post and an optional fvar): enough for read_font(); not a usable font.
    axes: [(tag, min, default, max)]; each axis also gets one named instance per (min, max)."""
    def name_table(recs):
        strings, out_recs, off = b"", [], 0
        for nid, text in recs:
            raw = text.encode("utf-16-be")
            out_recs.append(struct.pack(">6H", 3, 1, 0x0409, nid, len(raw), off))
            strings += raw
            off += len(raw)
        return struct.pack(">3H", 0, len(recs), 6 + 12 * len(recs)) + b"".join(out_recs) + strings

    recs = [(1, family), (2, sub), (4, "%s %s" % (family, sub)), (6, family.replace(" ", "") + "-" + sub),
            (13, licence), (16, family), (17, sub)]
    inst_names = []
    if axes:
        inst_names = [(256 + i, n) for i, n in enumerate(["Light", "Black"])]
        recs += [(300 + i, a[0]) for i, a in enumerate(axes)] + inst_names
    os2 = bytearray(78)
    struct.pack_into(">H", os2, 4, weight)
    struct.pack_into(">H", os2, 6, 5)
    struct.pack_into(">h", os2, 30, family_class)
    os2[32:42] = bytes([2, 11, 5, 3 if not fixed_pitch else 9, 0, 0, 0, 0, 0, 0])
    struct.pack_into(">H", os2, 62, 0x0040)
    post = struct.pack(">iihhI", 0x00030000, 0, 0, 0, 1 if fixed_pitch else 0) + b"\x00" * 16
    tables = {"name": name_table(recs), "OS/2": bytes(os2), "post": post}
    if axes:
        n = len(axes)
        body = struct.pack(">HHHHHHHH", 1, 0, 16, 2, n, 20, 2, 4 + 4 * n)
        for i, (tag, mn, df, mx) in enumerate(axes):
            body += tag.encode("latin-1") + struct.pack(">iiiHH", int(mn * 65536), int(df * 65536), int(mx * 65536),
                                                        0, 300 + i)
        for j, (nid, _) in enumerate(inst_names):
            body += struct.pack(">HH", nid, 0) + b"".join(
                struct.pack(">i", int((a[1] if j == 0 else a[3]) * 65536)) for a in axes)
        tables["fvar"] = body
    tags = sorted(tables)
    head = sfnt + struct.pack(">HHHH", len(tags), 0, 0, 0)
    off = 12 + 16 * len(tags)
    dirs, data = b"", b""
    for t in tags:
        blob = tables[t] + b"\x00" * ((4 - len(tables[t]) % 4) % 4)
        dirs += t.encode("latin-1").ljust(4) + struct.pack(">III", 0, off + len(data), len(tables[t]))
        data += blob
    return head + dirs + data


def _woff_wrap(sfnt_bytes):
    """A WOFF 1.0 file holding the tables of an sfnt (zlib-compressed), for tests."""
    n = _u16(sfnt_bytes, 4)
    recs, blobs = [], []
    for i in range(n):
        rec = 12 + 16 * i
        tag = sfnt_bytes[rec:rec + 4]
        off, length = _u32(sfnt_bytes, rec + 8), _u32(sfnt_bytes, rec + 12)
        raw = sfnt_bytes[off:off + length]
        comp = zlib.compress(raw)
        if len(comp) >= len(raw):
            comp = raw
        recs.append((tag, comp, len(raw)))
    off = 44 + 20 * n
    dirs, data = b"", b""
    for tag, comp, orig in recs:
        dirs += tag + struct.pack(">IIII", off + len(data), len(comp), orig, 0)
        data += comp + b"\x00" * ((4 - len(comp) % 4) % 4)
    total = off + len(data)
    header = b"wOFF" + sfnt_bytes[:4] + struct.pack(">IHHIHHIIIII", total, n, 0, len(sfnt_bytes), 1, 0, 0, 0, 0, 0, 0)
    return header + dirs + data


def selftest():
    """(ok, detail): scale rules, line heights, weights, tracking text, the floor sentence, a default derive, the
    font reader on synthetic bytes."""
    fails = []

    def eq(got, want, what):
        if got != want:
            fails.append("%s: got %r, want %r" % (what, got, want))

    eq([line_height("display", s) for s in (192, 128, 96, 80, 64, 48)], [176, 116, 88, 72, 60, 44], "display lh")
    eq([line_height("heading", s) for s in (64, 56, 48, 44, 40, 36, 32, 28, 24, 20, 18)],
       [68, 60, 52, 48, 44, 40, 36, 32, 28, 24, 24], "heading lh")
    eq([line_height("body", s) for s in (24, 20, 18, 16, 14, 12)], [32, 28, 28, 24, 20, 16], "body lh")
    eq([band_sizes(d) for d in (64, 24, 16)],
       [{"Desktop": 64, "Tablet": 56, "Mobile": 48}, {"Desktop": 24, "Tablet": 24, "Mobile": 20},
        {"Desktop": 16, "Tablet": 16, "Mobile": 16}], "band sizes")
    eq({r: WEIGHT_STANDARD[r] + WEIGHT_NOTCH["lighter"] for r in ROLES},
       {"display": 500, "heading": 400, "body": 300, "label": 400, "overline": 400, "mono": 300}, "lighter = Client-01")
    eq(tracking_styles_text(["Body/LG", "Body/MD", "Body/SM", "Body/XS", "Label/LG", "Label/MD", "Label/SM", "Mono/MD",
                             "Mono/SM"]), "Body/LG to Body/XS, all Label and Mono styles", "tracking list")
    eq(tracking_styles_text(["Overline/MD", "Overline/SM"]), "Overline/MD and Overline/SM", "tracking list 2")
    eq(floor_text({"Desktop": 12, "Tablet": 12, "Mobile": 12}, C.CLIENT01_SMALL_TEXT_FLOOR),
       "In code it never renders below 11px: max(0.75rem, 11px).", "floor sentence")
    eq(floor_text({"Desktop": 16, "Tablet": 16, "Mobile": 14}, C.HOUSE_SMALL_TEXT_FLOOR),
       "In code it never renders below 11px: max(0.875rem, 11px). The floor applies on Mobile.",
       "floor sentence per mode")
    eq(weight_of_style("Semi Bold Italic"), (600, True), "style weight")
    eq(weight_of_style("600"), (600, False), "numeric style name")
    eq(styles_from_probe({"figmaStyles": {"Numeric Sans": ["400", "600"]}}), {"Numeric Sans": ["400", "600"]},
       "the fonts-out file of probe-read is a probe result")
    eq(weight_of_style("400 Italic"), (400, True), "numeric italic style name")
    eq(weight_of_style("9pt Bold"), (700, False), "optical-size prefix is not a numeric name")
    th = floor_thresholds(12, C.CLIENT01_SMALL_TEXT_FLOOR)
    eq((th["mobileBelowWidth"], th["tabletBelowWidth"], th["desktopBelowWidth"], th["desktopBelowHeight"]),
       (357.5, None, 1320.0, 586.7), "floor thresholds (P-15)")
    eq(large_text(LADDER)["px"], 32, "large text (P-14)")
    eq(test_word("AN ICON. REASSEMBLED."), "REASSEMBLED.", "test word (P-13)")
    try:
        part = derive({"format": C.ANSWERS_FORMAT, "project": {"name": "Selftest"}})
        eq(part["report"]["counts"], {"primitives": 44, "responsive": 48, "textStyles": 19},
           "default counts (one family: five roles, 19 styles, no mono tokens)")
        eq([v["name"] for v in part["variables"]["responsive"] if "/mono" in v["name"]] +
           [st["name"] for st in part["textStyles"] if st["name"].startswith("Mono/")], [], "no mono role by default")
        pair = derive({"format": C.ANSWERS_FORMAT, "project": {"name": "Selftest"},
                       "fonts": json.loads(json.dumps(C.CLIENT01_FONTS))})
        eq(pair["report"]["counts"], {"primitives": 45, "responsive": 54, "textStyles": 21}, "Client-01 pair counts")
        if not pair["report"]["checks"]["ok"]:
            fails.append("Client-01 pair derive checks: %s" % pair["report"]["checks"]["problems"][:3])
        if not part["report"]["checks"]["ok"]:
            fails.append("default derive checks: %s" % part["report"]["checks"]["problems"][:3])
    except CwError as e:
        fails.append("default derive: %s" % e)
    try:
        faces = read_font_bytes(_synthetic_font(axes=[("wght", 100, 400, 900), ("opsz", 6, 18, 144)]))
        f = faces[0]
        eq((f["family"], f["weight"], [a["tag"] for a in f["axes"]], len(f["instances"])),
           ("Test Sans", 400, ["wght", "opsz"], 2), "font reader")
        eq(classify_face(f)[:2], ("sans", "neo-grotesk"), "classification")
        eq(read_font_bytes(_woff_wrap(_synthetic_font()))[0]["family"], "Test Sans", "WOFF reader")
    except CwError as e:
        fails.append("font reader: %s" % e)
    if fails:
        return False, "; ".join(fails[:4])
    return True, "scale, line heights, weights, tracking text, floor, large text, default derive, font reader"


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

def _load_context(args):
    c = None
    if getattr(args, "client01", False):
        c = copy.deepcopy(CLIENT01_CONTEXT)
    elif getattr(args, "context", None):
        c = C.load_json(args.context)
        if not isinstance(c, dict):
            raise CwError("the context file must hold a JSON object")
    if getattr(args, "probe", None):     # the saved font probe result: Figma's own style names
        c = dict(c or {})
        c["figmaStyles"] = C.load_json(args.probe)
    return c


def _summary(part, verbose=False):
    rep = part["report"]
    o, c = rep["options"], rep["counts"]
    lines = ["type part: %d text styles · %d primitives · %d Responsive tokens · checks %s"
             % (c["textStyles"], c["primitives"], c["responsive"],
                "ok" if rep["checks"]["ok"] else "FAILED (%d)" % rep["checks"]["count"])]
    lines.append("fonts: " + " · ".join("%s (%s; %s)%s" % (f["family"], f["class"], ", ".join(f["roles"]),
                                                          "" if f["availability"] == "yes" else
                                                          " [Figma: %s]" % f["availability"])
                                        for f in rep["families"]))
    for s in rep["standIns"]:
        lines.append("stand-in: %s -> %s (%s%s)" % (s["family"], s["standIn"], s["standInChoice"],
                                                     ", %s, %s" % (s["character"], s["basis"]) if s.get("character")
                                                     else ""))
    w = rep["weights"]
    lines.append("weights (%s): %s" % (w["option"], " · ".join("%s %d" % (r, w["roles"][r]) for r in ROLES if r in w["roles"])))
    for sn in w["snapped"]:
        lines.append("  snapped %s: %d -> %d (%s)" % (sn["role"], sn["wanted"], sn["used"], sn["family"]))
    dx = rep["scale"][0]["size"]
    lines.append("tone %s: display scale %s (Display/XL %s/%s/%s px) · tracking %s"
                 % (o["tone"], o["displayScale"], dx["Desktop"], dx["Tablet"], dx["Mobile"],
                    ", ".join("%s %s" % (n, C.percent_text(p)) for n, p in rep["tracking"]["steps"].items())))
    fl = rep["floor"]
    inv = fl["invariant"]
    lines.append("small text: %s · invariant %s over %d viewports%s"
                 % (fl["sentence"] or "no floor", "ok" if inv["ok"] else "FAILS", inv["checked"],
                    "" if inv["ok"] else ": " + inv["problems"][0]))
    lt = rep["largeText"]
    lines.append("large text: %spx and up (min scale %s, %s; desktop at least %spx tall)"
                 % (lt["px"], lt["minScale"], lt["minScaleBand"], lt["desktopMinHeightPx"]))
    osz = rep["opticalSizing"]
    lines.append("optical sizing: %s%s" % (osz["policy"] or "no opsz axis",
                                           " -> codegen base.fontOpticalSizing none" if osz["cssNone"] else ""))
    ov = rep["overrides"]
    lines.append("overrides: %d applied, %d rejected" % (len(ov["applied"]), len(ov["rejected"])))
    for r in ov["rejected"][:5]:
        lines.append("  rejected %s: %s" % (r["token"], r["reason"]))
    for wmsg in rep["warnings"][: (50 if verbose else 6)]:
        lines.append("warning: " + wmsg)
    if not rep["checks"]["ok"]:
        lines += ["problem: " + p for p in rep["checks"]["problems"][: (30 if verbose else 6)]]
    return "\n".join(lines)


def _clip(text, verbose):
    if verbose or len(text.encode("utf-8")) <= 3900:
        return text
    cut = text.encode("utf-8")[:3800].decode("utf-8", "ignore")
    return cut[:cut.rfind("\n")] + "\n… (cut at 4 KB; use --verbose or --json)"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cw_type.py", description="msay-design typography: font inspection, type "
                                 "scale, text styles and stand-ins (type.md; D7-D9, D17, D28, D30).")
    sub = ap.add_subparsers(dest="cmd", metavar="COMMAND")

    p = sub.add_parser("inspect", help="read font files: family, styles, weight classes, variable axes",
                       description="Read TTF, OTF, TTC or WOFF files (or the font files in a folder) and print the "
                       "family, styles, weight classes, variable axes (opsz, wght ranges), a class guess and the "
                       "licence hint. WOFF2 needs fontTools and brotli; otherwise ask for TTF or OTF.")
    p.add_argument("files", nargs="+", metavar="FILE|DIR")
    p.add_argument("--json", action="store_true", help="print JSON, including an answers.json family entry")
    p.add_argument("--verbose", action="store_true", help="every style, no 4 KB cut")

    p = sub.add_parser("derive", help="derive the type part from answers.json",
                       description="Derive the type part (primitives, Responsive role tokens, 21 text styles, report) "
                       "and print a compact summary.")
    p.add_argument("answers")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--context", metavar="F", help="JSON file with context keys (see the module docstring)")
    g.add_argument("--client01", action="store_true", help="use Client-01's own floor, optical-sizing state and wording")
    p.add_argument("--out", metavar="F", help="write the Part as JSON")
    p.add_argument("--probe", metavar="F", help="the saved font probe result (context figmaStyles)")
    p.add_argument("--verbose", action="store_true")

    p = sub.add_parser("table", help="the type scale per mode as a Markdown table",
                       description="Print the type scale (px and rem per mode, weight, letter spacing, case, classes).")
    p.add_argument("answers")
    p.add_argument("--lang", choices=["tr", "en"], default="tr")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--context", metavar="F")
    g.add_argument("--client01", action="store_true")
    p.add_argument("--probe", metavar="F", help="the saved font probe result (context figmaStyles)")
    p.add_argument("--verbose", action="store_true")

    p = sub.add_parser("standins", help="the stand-in table (D17)",
                       description="Print the stand-in families per character (Google Fonts, available in Figma).")
    p.add_argument("--character", choices=sorted(CHARACTERS))
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("probe-js", help="use_figma code that lists the styles Figma has for each family",
                       description="Print read-only use_figma code; save its return as JSON for apply-probe.")
    p.add_argument("families", nargs="*", metavar="FAMILY")
    p.add_argument("--answers", metavar="F", help="probe every family of these answers and the proposed stand-ins")

    p = sub.add_parser("apply-probe", help="write the probe result into answers.json",
                       description="Set availableInFigma for every probed family, and the static weights from the "
                       "probed styles when the answers list none.")
    p.add_argument("answers")
    p.add_argument("probe", help="the JSON the probe returned")
    p.add_argument("--out", metavar="F", help="output file (default: overwrite ANSWERS)")

    p = sub.add_parser("fit-js", help="use_figma code that measures the Display/XL test word per mode (T-C14)",
                       description="Print use_figma code that measures the longest word of the hero headline at "
                       "the Display/XL size of every mode with temporary text nodes (removed in the same call). "
                       "Save its return as JSON for fit-check.")
    p.add_argument("answers")
    p.add_argument("--headline", required=True, help="the hero headline (P-13)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--context", metavar="F")
    g.add_argument("--client01", action="store_true")
    p.add_argument("--probe", metavar="F", help="the saved font probe result (context figmaStyles)")

    p = sub.add_parser("fit-check", help="judge the measured Display/XL widths (T-C14)",
                       description="Compare the widths fit-js returned with the containers: at most about 95%% on "
                       "Desktop, and a spare above the scrollbar loss in every band. Exit 1 when it does not fit.")
    p.add_argument("answers")
    p.add_argument("result", help="the JSON fit-js returned")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--context", metavar="F")
    g.add_argument("--client01", action="store_true")
    p.add_argument("--probe", metavar="F", help="the saved font probe result (context figmaStyles)")

    sub.add_parser("selftest", help="run the module selftest", description="Run the module selftest.")
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 2
    try:
        if a.cmd == "inspect":
            res = inspect_files(a.files)
            if a.json:
                print(json.dumps(res, ensure_ascii=False, indent=1) if a.verbose else _compact_inspect(res))
            else:
                print(_clip(inspect_text(res, a.verbose), a.verbose))
            if not res["families"]:
                return 2
            return 1 if res["errors"] else 0
        if a.cmd == "derive":
            part = derive(C.load_json(a.answers), _load_context(a))
            if a.out:
                C.save_json(a.out, part)
            print(_clip(_summary(part, a.verbose) + ("\nwrote %s" % a.out if a.out else ""), a.verbose))
            return 0 if part["report"]["checks"]["ok"] else 1
        if a.cmd == "table":
            part = derive(C.load_json(a.answers), _load_context(a))
            print(_clip(scale_markdown(part["report"]["scale"], a.lang), a.verbose))
            return 0
        if a.cmd == "standins":
            rows = {k: v for k, v in STAND_INS.items() if not a.character or k == a.character}
            if a.json:
                print(json.dumps({k: {"class": CHARACTERS[k]["class"], "like": CHARACTERS[k]["like"],
                                      "families": [{"family": e["family"], "weights": [e["weights"][0],
                                                                                       e["weights"][-1]],
                                                    "opsz": e["opsz"]} for e in v]}
                                  for k, v in rows.items()}, ensure_ascii=False, separators=(",", ":")))
            else:
                for k, v in rows.items():
                    print("%-13s %-5s %s   (like %s)" % (k, CHARACTERS[k]["class"],
                                                         ", ".join(e["family"] for e in v), CHARACTERS[k]["like"]))
            return 0
        if a.cmd == "probe-js":
            fams = list(a.families)
            if a.answers:
                fams += probe_families(C.load_json(a.answers))
            print(probe_js(fams))
            return 0
        if a.cmd == "apply-probe":
            ans = C.load_json(a.answers)
            new, changes = apply_probe(ans, C.load_json(a.probe))
            errs = C.validate_answers(new)
            if errs:
                raise CwError("the updated answers do not validate: " + "; ".join(errs[:3]))
            out = a.out or a.answers
            C.save_json(out, new)
            print("\n".join(changes) if changes else "no changes")
            print("wrote %s" % out)
            return 0
        if a.cmd == "fit-js":
            print(fit_js(derive(C.load_json(a.answers), _load_context(a)), a.headline))
            return 0
        if a.cmd == "fit-check":
            res = fit_check(derive(C.load_json(a.answers), _load_context(a)), C.load_json(a.result))
            for m, r in res["rows"].items():
                print("%-7s %spx: %s of %spx = %s%% (limit %s%%) %s" % (m, C.fmt(r["size"]), C.fmt(r["width"]),
                                                                     C.fmt(r["container"]), C.fmt(r["pct"]),
                                                                     C.fmt(r["limitPct"]), "ok" if r["ok"] else
                                                                     "TOO WIDE"))
            for adv in res["advice"]:
                print("advice: override %s (%s) = %s: %s" % (adv["token"], adv["mode"], adv["value"], adv["why"]))
            return 0 if res["ok"] else 1
        if a.cmd == "selftest":
            ok, detail = selftest()
            print(("ok: " if ok else "FAILED: ") + detail)
            return 0 if ok else 1
    except CwError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
