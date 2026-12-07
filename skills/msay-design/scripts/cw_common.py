#!/usr/bin/env python3
"""msay-design shared library.

Every other script imports this module. It holds:
  - model and answers I/O (JSON with stable formatting);
  - a small JSON Schema validator and the validation of answers.json and model.json;
  - the default for every answers field (BLUEPRINT 3.1 and its anchor rule: Client-01 is the reference point);
  - naming and WEB-syntax helpers (the CSS name of a Figma variable, figma.md 1.5, tailwind.md 4.2);
  - rem formatting (1rem = 16 design px, exact to 5 decimals, layout.md 2.1);
  - description helpers (house characters, sentences, hints, shared template fragments, figma.md 1.6);
  - HOUSE_ORDER, the variable order inside each collection (figma.md 1.2-1.3, LESSON L1);
  - the house codegen block for the Tailwind theme generator (tailwind.md 14.3).

Python 3 standard library only.

CLI:
  cw_common.py validate FILE [--strict|--loose]   validate an answers or model file (format picked from the file)
  cw_common.py defaults [--fill FILE]             print the default answers, or FILE with every default filled in
  cw_common.py selftest                           run the module selftest
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
import sys
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

VERSION = "0.2.1"
GENERATOR = "msay-design/" + VERSION
ANSWERS_FORMAT = "msay-answers/1"
MODEL_FORMAT = "msay-tokens/1"

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
ASSETS_DIR = SKILL_DIR / "assets"
SCHEMA_FILES = {"answers": ASSETS_DIR / "answers.schema.json", "model": ASSETS_DIR / "model.schema.json"}
PAGES_FILE = ASSETS_DIR / "pages.json"


class CwError(Exception):
    """A user-facing error. The message says what is wrong and, where possible, how to fix it."""


# ---------------------------------------------------------------------------------------------------------------
# House constants
# ---------------------------------------------------------------------------------------------------------------

DESIGN_UNIT_PX = 16                                   # 1rem = 16 design px at each reference width (layout.md 2.1)

# The four collections: fixed names, roles, order and modes (D3; figma.md 1.2).
COLLECTIONS = [
    {"name": "Primitives", "role": "primitives", "modes": ["Value"]},
    {"name": "Theme", "role": "theme", "modes": ["Light"]},                     # ["Light", "Dark"] with dark mode (D15)
    {"name": "Responsive", "role": "responsive", "modes": ["Desktop", "Tablet", "Mobile"]},
    {"name": "Component", "role": "component", "modes": ["Value"]},
]
ROLES = [c["role"] for c in COLLECTIONS]
COLLECTION_NAME = {c["role"]: c["name"] for c in COLLECTIONS}
ROLE_OF = {c["name"]: c["role"] for c in COLLECTIONS}
BAND_MODES = ["Desktop", "Tablet", "Mobile"]          # Figma mode order, largest first; Desktop is the default mode
BANDS_MOBILE_FIRST = ["Mobile", "Tablet", "Desktop"]  # code order, smallest first (tailwind.md 4.6)
THEME_MODES_LIGHT = ["Light"]
THEME_MODES_DARK = ["Light", "Dark"]

# D4: three bands; reference widths and heights, breakpoints, scaling ranges and safe heights are house constants.
REFERENCE_WIDTHS = {"Desktop": 1440, "Tablet": 768, "Mobile": 390}
REFERENCE_HEIGHTS = {"Desktop": 800, "Tablet": 1024, "Mobile": 844}
BREAKPOINTS = {"tablet": 768, "desktop": 1200}
SCALING_RANGES = {"Desktop": (1200, 5120), "Tablet": (768, 960), "Mobile": (320, 480)}
SAFE_HEIGHTS = {"Desktop": 640, "Tablet": 544, "Mobile": 560}
PAGE_MARGINS = {"Desktop": 48, "Tablet": 32, "Mobile": 16}   # the balanced margins; in answers.json this triple
#                                                              means "not answered" and is refused (validate_answers)
GRID_COLUMNS = {"Desktop": 12, "Tablet": 8, "Mobile": 4}

SPACING_SCALE = [0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56, 64, 80, 120, 160]   # D5: the 15 values, never 2 or 6

TYPE_ROLES = ["display", "heading", "body", "label", "overline", "mono"]        # type.md F-7
STYLE_ROLES = ["Display", "Heading", "Body", "Label", "Overline", "Mono"]
UPPERCASE_ROLES = ["display", "overline"]                                       # D7; type.md F-20
STATUS_ALL = ["danger", "success", "warning", "info"]                          # D24
FONT_CLASSES = ["sans", "serif", "mono"]

# Generic fallbacks per font class. sans and mono are the Client-01 stacks (tailwind.md 8, type.md P-5);
# serif is Tailwind v4's own serif stack (tailwind.md 15 q7, VERIFIED there): a new house decision.
FONT_FALLBACKS = {
    "sans": ["ui-sans-serif", "system-ui", "sans-serif"],
    "serif": ["ui-serif", "Georgia", "Cambria", "Times New Roman", "Times", "serif"],
    "mono": ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
}

FIGMA_SCOPES = [
    "ALL_SCOPES", "TEXT_CONTENT", "CORNER_RADIUS", "WIDTH_HEIGHT", "GAP", "ALL_FILLS", "FRAME_FILL", "SHAPE_FILL",
    "TEXT_FILL", "STROKE_COLOR", "STROKE_FLOAT", "EFFECT_FLOAT", "EFFECT_COLOR", "OPACITY", "FONT_FAMILY", "FONT_STYLE",
    "FONT_WEIGHT", "FONT_SIZE", "LINE_HEIGHT", "LETTER_SPACING", "PARAGRAPH_SPACING", "PARAGRAPH_INDENT",
    "FONT_VARIATIONS",
]

# Descriptions (figma.md 1.6 rule 1; principles.md H-02 a, K-10).
FORBIDDEN_DESC_CHARS = "<>&\"'"
HOUSE_NON_ASCII = "\u00b7\u00f7\u2212\u00d7"   # the only non-ASCII in descriptions: middle dot, ÷, minus, × (figma.md 1.6 rule 1)
DOT = " · "                                           # the separator between modes and between primitive values
AMERICAN_TO_BRITISH = {
    "gray": "grey", "grays": "greys", "color": "colour", "colors": "colours", "colored": "coloured",
    "coloring": "colouring", "center": "centre", "centers": "centres", "centered": "centred", "behavior": "behaviour",
    "behaviors": "behaviours", "organize": "organise", "organized": "organised", "organizes": "organises",
    "labeled": "labelled", "labeling": "labelling", "customize": "customise", "customized": "customised",
    "optimize": "optimise", "optimized": "optimised", "minimize": "minimise", "maximize": "maximise",
    "recognize": "recognise", "analyze": "analyse", "favorite": "favourite", "canceled": "cancelled",
}


# ---------------------------------------------------------------------------------------------------------------
# JSON I/O with stable formatting
# ---------------------------------------------------------------------------------------------------------------

def load_json(path):
    """Read a UTF-8 JSON file. Raises CwError with the file, line and column on a parse error."""
    p = Path(path)
    try:
        with p.open(encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise CwError("file not found: %s" % p)
    except json.JSONDecodeError as e:
        raise CwError("%s is not valid JSON (line %d, column %d): %s" % (p, e.lineno, e.colno, e.msg))


def normalise_numbers(x):
    """Integral floats become ints and -0 becomes 0, so the same data always prints the same bytes."""
    if isinstance(x, float):
        if not math.isfinite(x):
            raise CwError("not a finite number: %r" % x)
        return int(x) if x == int(x) and abs(x) < 1e15 else x
    if isinstance(x, dict):
        return {k: normalise_numbers(v) for k, v in x.items()}
    if isinstance(x, list):
        return [normalise_numbers(v) for v in x]
    return x


def dumps_json(obj, width=110):
    """Stable, readable JSON: 2-space indent, UTF-8 (no escapes), key order kept, short objects and arrays on one
    line (when they fit in `width` columns), integral floats written as integers, final newline."""
    obj = normalise_numbers(obj)

    def flat(x):
        return json.dumps(x, ensure_ascii=False, allow_nan=False, separators=(", ", ": "))

    def enc(x, indent, used):
        f = flat(x)
        if not isinstance(x, (dict, list)) or not x or used + len(f) <= width:
            return f
        pad = " " * (indent + 2)
        if isinstance(x, dict):
            parts = []
            for k, v in x.items():
                key = json.dumps(k, ensure_ascii=False) + ": "
                parts.append(pad + key + enc(v, indent + 2, indent + 2 + len(key)))
            return "{\n" + ",\n".join(parts) + "\n" + " " * indent + "}"
        return "[\n" + ",\n".join(pad + enc(v, indent + 2, indent + 2) for v in x) + "\n" + " " * indent + "]"

    return enc(obj, 0, 0) + "\n"


def save_json(path, obj):
    """Write obj with dumps_json(); creates the parent folder. Returns the Path."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(dumps_json(obj))
    return p


def load_model(path, validate=True, strict=False):
    """Load a msay-tokens/1 model. With validate=True a failing model raises CwError listing the problems."""
    m = load_json(path)
    if not isinstance(m, dict) or m.get("format") != MODEL_FORMAT:
        raise CwError("%s is not a %s model (format is %r)" % (path, MODEL_FORMAT, (m or {}).get("format")
                                                                if isinstance(m, dict) else None))
    if validate:
        errs = validate_model(m, strict=strict)
        if errs:
            raise CwError("%s: %d problem(s):\n  " % (path, len(errs)) + "\n  ".join(errs[:20]))
    return m


def save_model(path, model, validate=True, strict=False):
    """Validate (optional) and write a model with stable formatting."""
    if validate:
        errs = validate_model(model, strict=strict)
        if errs:
            raise CwError("refusing to write an invalid model: %d problem(s):\n  " % len(errs) + "\n  ".join(errs[:20]))
    return save_json(path, model)


def load_answers(path, validate=True):
    """Load a msay-answers/1 file (as written; call apply_defaults() to fill the gaps)."""
    a = load_json(path)
    if validate:
        errs = validate_answers(a)
        if errs:
            raise CwError("%s: %d problem(s):\n  " % (path, len(errs)) + "\n  ".join(errs[:20]))
    return a


# ---------------------------------------------------------------------------------------------------------------
# A small JSON Schema validator (the subset the two schemas use)
# Supported: $ref (local), type, enum, const, properties, required, additionalProperties, patternProperties,
# propertyNames, minProperties, maxProperties, items, minItems, maxItems, uniqueItems, minLength, maxLength,
# pattern, minimum, maximum, exclusiveMinimum, exclusiveMaximum, multipleOf, allOf, anyOf, oneOf, not.
# Annotations ($schema, $id, $comment, title, description, default, examples) are ignored.
# ---------------------------------------------------------------------------------------------------------------

_SCHEMA_CACHE = {}

_TYPES = {
    "object": lambda x: isinstance(x, dict),
    "array": lambda x: isinstance(x, list),
    "string": lambda x: isinstance(x, str),
    "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
    "integer": lambda x: (isinstance(x, int) and not isinstance(x, bool)) or (isinstance(x, float) and x.is_integer()),
    "boolean": lambda x: isinstance(x, bool),
    "null": lambda x: x is None,
}


def load_schema(kind):
    """kind = "answers" or "model"; the parsed schema from assets/, cached."""
    if kind not in SCHEMA_FILES:
        raise CwError("unknown schema %r (answers or model)" % kind)
    if kind not in _SCHEMA_CACHE:
        _SCHEMA_CACHE[kind] = load_json(SCHEMA_FILES[kind])
    return _SCHEMA_CACHE[kind]


def _typename(x):
    for t in ("null", "boolean", "integer", "number", "string", "array", "object"):
        if t == "integer" and isinstance(x, float):
            continue
        if _TYPES[t](x):
            return t
    return type(x).__name__


def _json_eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_json_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_json_eq(a[k], b[k]) for k in a)
    return a == b


def _short(x, n=60):
    s = json.dumps(x, ensure_ascii=False)
    return s if len(s) <= n else s[:n - 1] + "…"


def _child(path, key):
    if isinstance(key, int):
        return "%s[%d]" % (path, key)
    return "%s.%s" % (path, key) if re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", key) else "%s[%s]" % (path, json.dumps(key))


def _resolve_ref(root, ref):
    if not ref.startswith("#/"):
        raise CwError("only local $ref values are supported: %s" % ref)
    node = root
    for part in ref[2:].split("/"):
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def _check(x, s, root, path, errs):
    if s is True or s == {}:
        return
    if s is False:
        errs.append("%s: no value is allowed here" % path)
        return
    if "$ref" in s:
        _check(x, _resolve_ref(root, s["$ref"]), root, path, errs)
    t = s.get("type")
    if t is not None:
        ts = t if isinstance(t, list) else [t]
        if not any(_TYPES[tt](x) for tt in ts):
            errs.append("%s: expected %s, got %s %s" % (path, " or ".join(ts), _typename(x), _short(x)))
            return
    if "const" in s and not _json_eq(x, s["const"]):
        errs.append("%s: must be %s, got %s" % (path, _short(s["const"]), _short(x)))
    if "enum" in s and not any(_json_eq(x, e) for e in s["enum"]):
        errs.append("%s: %s is not one of %s" % (path, _short(x), ", ".join(_short(e, 30) for e in s["enum"])))
    if isinstance(x, str):
        if "minLength" in s and len(x) < s["minLength"]:
            errs.append("%s: shorter than %d characters" % (path, s["minLength"]))
        if "maxLength" in s and len(x) > s["maxLength"]:
            errs.append("%s: longer than %d characters" % (path, s["maxLength"]))
        if "pattern" in s and not re.search(s["pattern"], x):
            errs.append("%s: %s does not match %s" % (path, _short(x), s["pattern"]))
    if _TYPES["number"](x):
        if "minimum" in s and x < s["minimum"]:
            errs.append("%s: %s is below the minimum %s" % (path, x, s["minimum"]))
        if "maximum" in s and x > s["maximum"]:
            errs.append("%s: %s is above the maximum %s" % (path, x, s["maximum"]))
        if "exclusiveMinimum" in s and x <= s["exclusiveMinimum"]:
            errs.append("%s: %s must be greater than %s" % (path, x, s["exclusiveMinimum"]))
        if "exclusiveMaximum" in s and x >= s["exclusiveMaximum"]:
            errs.append("%s: %s must be less than %s" % (path, x, s["exclusiveMaximum"]))
        if "multipleOf" in s and abs(x / s["multipleOf"] - round(x / s["multipleOf"])) > 1e-9:
            errs.append("%s: %s is not a multiple of %s" % (path, x, s["multipleOf"]))
    if isinstance(x, list):
        if "minItems" in s and len(x) < s["minItems"]:
            errs.append("%s: needs at least %d item(s), has %d" % (path, s["minItems"], len(x)))
        if "maxItems" in s and len(x) > s["maxItems"]:
            errs.append("%s: allows at most %d item(s), has %d" % (path, s["maxItems"], len(x)))
        if s.get("uniqueItems"):
            for i in range(len(x)):
                if any(_json_eq(x[i], x[j]) for j in range(i)):
                    errs.append("%s: item %s appears twice" % (path, _short(x[i])))
                    break
        if "items" in s:
            for i, item in enumerate(x):
                _check(item, s["items"], root, _child(path, i), errs)
    if isinstance(x, dict):
        for k in s.get("required", []):
            if k not in x:
                errs.append("%s: missing required field %s" % (path, k))
        if "minProperties" in s and len(x) < s["minProperties"]:
            errs.append("%s: needs at least %d field(s)" % (path, s["minProperties"]))
        if "maxProperties" in s and len(x) > s["maxProperties"]:
            errs.append("%s: allows at most %d field(s)" % (path, s["maxProperties"]))
        props = s.get("properties", {})
        pprops = s.get("patternProperties", {})
        for k, v in x.items():
            if "propertyNames" in s:
                sub = []
                _check(k, s["propertyNames"], root, _child(path, k) + " (name)", sub)
                errs.extend(sub)
            matched = False
            if k in props:
                matched = True
                _check(v, props[k], root, _child(path, k), errs)
            for pat, sub in pprops.items():
                if re.search(pat, k):
                    matched = True
                    _check(v, sub, root, _child(path, k), errs)
            if not matched and "additionalProperties" in s:
                ap = s["additionalProperties"]
                if ap is False:
                    errs.append("%s: unknown field %s" % (path, k))
                elif isinstance(ap, dict):
                    _check(v, ap, root, _child(path, k), errs)
    for sub in s.get("allOf", []):
        _check(x, sub, root, path, errs)
    for key in ("anyOf", "oneOf"):
        if key in s:
            results = []
            for sub in s[key]:
                e = []
                _check(x, sub, root, path, e)
                results.append(e)
            ok = sum(1 for e in results if not e)
            if key == "anyOf" and ok == 0 or key == "oneOf" and ok == 0:
                best = min(results, key=len)
                errs.append("%s: matches none of the allowed forms (closest: %s)" % (path, best[0] if best else "?"))
            elif key == "oneOf" and ok > 1:
                errs.append("%s: matches %d forms, exactly one is allowed" % (path, ok))
    if "not" in s:
        e = []
        _check(x, s["not"], root, path, e)
        if not e:
            errs.append("%s: matches a form that is not allowed" % path)


def schema_errors(instance, schema, limit=60):
    """Validate instance against a JSON Schema (the subset above). Returns a list of messages, [] when valid.
    Paths read like $.brand.colors[0].hex."""
    errs = []
    _check(instance, schema, schema, "$", errs)
    return errs[:limit]


# ---------------------------------------------------------------------------------------------------------------
# References ("Collection:name") and model lookups
# ---------------------------------------------------------------------------------------------------------------

REF_RE = re.compile(r"^(Primitives|Theme|Responsive|Component):([a-z0-9][a-z0-9-]*(?:/[a-z0-9][a-z0-9-]*)*)$")
VAR_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*$")
CSS_VAR_RE = re.compile(r"^var\((--[a-z0-9-]+)\)$")


def ref(collection, name):
    """'Primitives', 'color/white' -> 'Primitives:color/white' (aliases are always qualified, BLUEPRINT 3.3)."""
    if collection in ROLE_OF:
        return "%s:%s" % (collection, name)
    if collection in COLLECTION_NAME:
        return "%s:%s" % (COLLECTION_NAME[collection], name)
    raise CwError("unknown collection %r" % collection)


def alias(collection, name):
    """The model value of an alias: {"alias": "Collection:name"}."""
    return {"alias": ref(collection, name)}


def parse_ref(s):
    """'Collection:name' -> (collection, name). Raises CwError on an unqualified or malformed reference."""
    m = REF_RE.match(s or "")
    if not m:
        raise CwError("not a qualified reference (Collection:name): %r" % s)
    return m.group(1), m.group(2)


def is_alias(value):
    return isinstance(value, dict) and set(value) == {"alias"}


def collection_by_role(model, role):
    for c in model.get("collections", []):
        if c.get("role") == role:
            return c
    raise CwError("the model has no %s collection" % role)


def var_index(model):
    """{(collection name, variable name): variable} over the whole model."""
    return {(c["name"], v["name"]): v for c in model["collections"] for v in c["variables"]}


def find_var(model, reference, index=None):
    """The variable dict a 'Collection:name' reference points to (CwError when missing)."""
    index = index or var_index(model)
    key = parse_ref(reference)
    if key not in index:
        raise CwError("unknown variable %s" % reference)
    return index[key]


def mode_value(variable, collection_modes, modes):
    """The value for a mode context: the first of `modes` the collection has, else the collection's first mode
    (the generator semantics, tailwind.md 4.5)."""
    for m in modes:
        if m in collection_modes:
            return variable["values"][m]
    return variable["values"][collection_modes[0]]


def resolve(model, reference, modes=("Desktop", "Light"), index=None, coll_modes=None):
    """Follow an alias chain for a mode context and return (terminal variable, terminal raw value).
    modes = the mode names to use where a collection has them, e.g. ("Mobile", "Dark")."""
    index = index or var_index(model)
    coll_modes = coll_modes or {c["name"]: c["modes"] for c in model["collections"]}
    key = parse_ref(reference)
    seen = set()
    while True:
        if key in seen:
            raise CwError("alias cycle at %s:%s" % key)
        seen.add(key)
        if key not in index:
            raise CwError("unknown variable %s:%s" % key)
        v = index[key]
        val = mode_value(v, coll_modes[key[0]], modes)
        if not is_alias(val):
            return v, val
        key = parse_ref(val["alias"])


# ---------------------------------------------------------------------------------------------------------------
# Naming and WEB code syntax (figma.md 1.3, 1.5; tailwind.md 4.1-4.2, 9.4-9.5; color.md F-CODE-1..3)
# ---------------------------------------------------------------------------------------------------------------

_THEME_OWN_NAMESPACE = {"surface": "--background-color-", "text": "--text-color-", "border": "--border-color-"}
_RAW_PRIMITIVE_GROUPS = ("spacing", "radius", "border-width", "font-size", "line-height")


_NUM_SEG_RE = re.compile(r"^(\d+)(?:-(\d+))?$")


def segment_px(seg):
    """The number a name segment stands for, or None: '12' -> 12, '1-5' -> 1.5 (a decimal point is written as a
    hyphen because Figma variable names cannot contain a dot; figma quirks memory)."""
    m = _NUM_SEG_RE.match(seg or "")
    if not m:
        return None
    return float(m.group(1) + "." + m.group(2)) if m.group(2) else int(m.group(1))


def px_segment(px):
    """The name segment for a px value: 12 -> '12', 1.5 -> '1-5' (raw primitives are named by their value, K-03)."""
    s = fmt(px)
    if s.startswith("-"):
        raise CwError("a negative value cannot be a name segment: %s" % s)
    return s.replace(".", "-")


def _isnum(s):
    return segment_px(s) is not None


def css_var_name(role, name):
    """The CSS custom property a Figma variable is emitted as, or None for the raw primitives that carry their CSS
    value instead (spacing, radius, border width, font size, line height, transparent and the alphas).
    The documented exceptions are built in (B08 60:10): Theme drops the bg step, Responsive line-height/* become the
    --line-height companions, font-weight/regular is --font-weight-normal, and the Responsive font-family/mono role
    shares --font-mono with the primitive."""
    parts = name.split("/")
    g, rest = parts[0], parts[1:]
    if role == "primitives":
        if g == "color":
            if rest == ["transparent"] or (len(rest) == 2 and rest[0].endswith("-alpha")):
                return None
            return "--color-" + "-".join(rest)
        if g in _RAW_PRIMITIVE_GROUPS:
            return None
        if g == "font-family":
            return "--font-" + "-".join(rest)
        if g == "font-weight":
            return "--font-weight-" + "-".join("normal" if p == "regular" else p for p in rest)
        if g == "letter-spacing":
            return "--tracking-" + "-".join(rest)
        return "--" + "-".join(parts)          # breakpoint/x -> --breakpoint-x, and any future group
    if role == "theme":
        if g in _THEME_OWN_NAMESPACE:
            return _THEME_OWN_NAMESPACE[g] + "-".join(rest)
        segs = [g] + [p[3:] if p.startswith("bg-") else p for p in rest if p != "bg"]   # drop the bg step (F-CODE-3)
        return "--color-" + "-".join(segs)
    if role == "responsive":
        if g == "scale":
            return "--size-" + "-".join(rest)
        if g == "max-width":
            return "--container-" + "-".join(rest)
        if g == "font-family":
            return "--font-" + "-".join(rest)
        if g == "font-size":
            return "--text-" + "-".join(rest)
        if g == "line-height":
            return "--text-" + "-".join(rest) + "--line-height"
        return "--" + "-".join(parts)
    if role == "component":
        return "--" + "-".join(parts)
    raise CwError("unknown collection role %r" % role)


def web_syntax(role, name):
    """The WEB code syntax the house sets on a variable: var(--x), or the CSS value of a raw primitive.
    Raw primitives are named by their px value (name = value, principles.md K-03)."""
    nm = css_var_name(role, name)
    if nm:
        return "var(%s)" % nm
    parts = name.split("/")
    g, last = parts[0], parts[-1]
    if g == "color":
        if last == "transparent":
            return "transparent"
        base = parts[1][:-len("-alpha")]
        if not _isnum(last):
            raise CwError("alpha primitive %s must end with its percentage" % name)
        return "color-mix(in oklab, var(--color-%s) %s%%, transparent)" % (base, last)
    if g == "radius" and last == "full":
        return "calc(infinity * 1px)"
    n = segment_px(last)
    if n is None:
        raise CwError("raw primitive %s must be named by its px value" % name)
    if g in ("spacing", "line-height"):
        return "0" if n == 0 else "calc(var(--spacing) * %s)" % fmt(n / 4)
    if g in ("radius", "font-size"):
        return css_rem(n)
    if g == "border-width":
        return fmt(n) + "px"
    raise CwError("no house WEB syntax for %s" % name)


def css_name_from_web(web):
    """'var(--x)' -> '--x'; any other syntax -> None."""
    m = CSS_VAR_RE.match(web or "")
    return m.group(1) if m else None


def tailwind_key(css_name, prefix):
    """'--background-color-page', '--background-color-' -> 'page' (the utility key)."""
    return css_name[len(prefix):] if css_name.startswith(prefix) else None


_TRANSLIT = {"ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g", "ç": "c", "Ç": "c", "ö": "o", "Ö": "o",
             "ü": "u", "Ü": "u", "ß": "ss", "æ": "ae", "ø": "o", "œ": "oe"}


def slugify(name):
    """Project slug: lowercase ASCII letters and digits only ('Client-01' -> 'client01', 'Kavruk Kahve' -> 'kavrukkahve';
    tailwind.md 10). Turkish letters are transliterated."""
    s = "".join(_TRANSLIT.get(ch, ch) for ch in (name or ""))
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    s = re.sub(r"[^a-z0-9]", "", s)
    return s or "project"


def style_key(style_name):
    """Text style name -> Tailwind key: 'Display/XL' -> 'display-xl' (CSS --text-display-xl; type.md F-11)."""
    return style_name.lower().replace("/", "-")


# ---------------------------------------------------------------------------------------------------------------
# Numbers and rem (layout.md 2.1; tailwind.md 4.4; figma.md 1.6 rule 3)
# ---------------------------------------------------------------------------------------------------------------

def fmt(n, decimals=5):
    """'%.5f' with trailing zeros and the dot stripped; -0 -> '0' (the generator's number format)."""
    s = ("%.*f" % (decimals, float(n))).rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def round_half_up(x, decimals):
    """Decimal rounding half up (68/64 = 1.0625 -> 1.063, type.md F-19). Returns a Decimal."""
    return Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)


def fixed(x, decimals):
    """Exactly `decimals` decimals, rounded half up: fixed(1.0625, 3) -> '1.063'."""
    return format(round_half_up(x, decimals), "f")


def fmt2(x):
    """Up to 2 decimals, half up, trailing zeros stripped: root sizes such as 13.33px or 16px."""
    return fmt(round_half_up(x, 2), 2)


def rem_value(px):
    return float(px) / DESIGN_UNIT_PX


def css_rem(px):
    """CSS rem value: '0' for 0 (no unit), else px/16 with up to 5 decimals: 77.5 -> '4.84375rem'."""
    return "0" if float(px) == 0 else fmt(rem_value(px)) + "rem"


def desc_rem(px):
    """rem in descriptions: 0 -> '0rem', 24 -> '1.5rem'."""
    return fmt(rem_value(px)) + "rem"


def rem_is_exact(px):
    """True when px/16 is exact at 5 decimals (every multiple of 0.5px is; tailwind.md 4.4, check I)."""
    return abs(float(fmt(rem_value(px))) * DESIGN_UNIT_PX - float(px)) < 1e-9


def px_text(px):
    return fmt(px) + "px"


def px_eq_rem(px):
    """Responsive and Component form: '16px = 1rem'."""
    return "%s = %s" % (px_text(px), desc_rem(px))


def px_dot_rem(px):
    """Primitive form: '16px · 1rem'."""
    return "%s%s%s" % (px_text(px), DOT, desc_rem(px))


def em_from_percent(percent):
    """Letter spacing: Figma percent -> CSS em, -4 -> '-0.04em', 0 -> '0em' (no plus sign; type.md F-21)."""
    return fmt(float(percent) / 100) + "em"


def percent_text(percent):
    """Letter spacing in descriptions: -4 -> '-4%', 8 -> '+8%', 0 -> '0%' (type.md F-16)."""
    p = fmt(percent)
    return ("+" + p if float(percent) > 0 else p) + "%"


def root_px(width, reference_width, unit=DESIGN_UNIT_PX):
    """Root font size in px at a viewport width: width / (reference width / 16) (layout.md 2.2)."""
    return float(width) / (float(reference_width) / unit)


def ratio_text(ratio, decimals=1):
    """Contrast ratio: 1 decimal in descriptions ('4.7:1'), 2 in the report ('4.74:1') (D26)."""
    return fixed(ratio, decimals) + ":1"


def per_mode_text(values, render=None, modes=None, every="on every breakpoint"):
    """Per-mode value text in house order Desktop · Tablet · Mobile (figma.md 1.6 rule 4):
    {'Desktop': 48, 'Tablet': 32, 'Mobile': 16} -> 'Desktop 48px = 3rem · Tablet 32px = 2rem · Mobile 16px = 1rem';
    equal values -> '16px = 1rem on every breakpoint'. render(value) formats one value (default px_eq_rem)."""
    render = render or px_eq_rem
    modes = modes or BAND_MODES
    vals = [values[m] for m in modes]
    if all(v == vals[0] for v in vals):
        return "%s %s" % (render(vals[0]), every)
    return DOT.join("%s %s" % (m, render(values[m])) for m in modes)


# ---------------------------------------------------------------------------------------------------------------
# Descriptions (figma.md 1.6; principles.md H-02; color.md 2.5; layout.md 2.15)
# ---------------------------------------------------------------------------------------------------------------

FRAGMENTS = {
    # Shared wording, verbatim from the Client-01 descriptions. fragment(name, **values) fills the {fields}.
    "no_utility": "it has no utility",
    "no_own_utility": "it has no utility of its own",
    "fixed_px": "{px} in Figma and in code: it does not scale with the root font size.",
    "pill": "9999px in Figma, calc(infinity * 1px) in code: fully rounded.",
    "pill_primitive": "9999px in Figma · calc(infinity * 1px) in code. Fully rounded (pill / circle).",
    "floor": "In code it never renders below {floor}px: max({rem}, {floor}px).",
    "raw_spacing": "Raw spacing value; use padding/{n} and gap/{n} in the Responsive collection or a Component token.",
    "raw_radius": "Raw radius; use the Component tokens.",
    "raw_width": "Raw width; use the Component tokens.",
    "raw_type_size": "Raw type size; use the role tokens in the Responsive collection.",
    "raw_line_height": "Raw line height; use the role tokens in the Responsive collection.",
    "raw_weight": "Raw weight; use the role tokens in the Responsive collection.",
    "spacing_base": "Base unit: --spacing = 0.25rem (4px).",
    "letter_spacing_ref": "Reference token: Figma binds letter-spacing variables in px only, so text styles apply this "
                          "value as a percentage.",
    "media_px": "Media queries stay in px: rem in a media query follows the browser default, not the scaled root.",
    "text_wrapper": "Put the text in an auto-layout wrapper set to Fill, bind the wrapper Max width to this token and "
                    "set the text to Fill (Figma cannot bind a variable to Max width on a text layer itself).",
    "never_primitive": "never write this primitive in a component",
    "line_height_companion": "Applied by text-{key} through its --line-height companion.",
    "weight_companion": "Applied by the text-{role}-* utilities through their --font-weight companion; it has no "
                        "utility of its own.",
    "style_sets": "text-{key} sets size, line height, letter spacing and weight.",
    "shadow_px": "px in code, they do not scale with the root font size",
    "root_formula": "In code it feeds the root font-size formula of the theme CSS; it has no utility.",
    "grid_reference_only": "Reference only: columns are 1fr in CSS.",
    "place_with_grid": "In code, place blocks with the grid utility; read this token only for a fixed width or a "
                       "max-width cap, as w-(--col-span-{n}) or max-w-(--col-span-{n}).",
}


def fragment(name, **values):
    """FRAGMENTS[name] with its {fields} filled in."""
    return FRAGMENTS[name].format(**values)


def hint(classes):
    """The closing Tailwind hint: 'Tailwind: bg-page' (no final full stop; figma.md 1.6 rule 5)."""
    return "Tailwind: " + classes


def sentence(text):
    """text with a closing full stop (kept when it already ends with . ! or ?)."""
    t = text.strip()
    return t if not t or t[-1] in ".!?" else t + "."


def compose(*sentences, hint_classes=None):
    """Join sentences into one description. With hint_classes the description ends 'Tailwind: <classes>' with no
    full stop; without, it ends with a full stop. Empty parts are skipped."""
    body = " ".join(sentence(s) for s in sentences if s and s.strip())
    if hint_classes:
        return (body + " " if body else "") + hint(hint_classes)
    return body


def used_by(names, cap=6):
    """'Used by a, b and 7 more.' (color.md F-DESC-1: up to six names in Theme order, then 'and N more')."""
    names = list(names)
    if not names:
        return ""
    head = ", ".join(names[:cap])
    more = len(names) - cap
    return "Used by %s%s." % (head, " and %d more" % more if more > 0 else "")


def split_hint(desc):
    """(text before the hint, hint classes or None) for a description that ends with 'Tailwind: ...'.
    A text-style description carries its hint mid-text; this returns the first hint sentence then."""
    i = desc.find("Tailwind: ")
    if i < 0:
        return desc, None
    rest = desc[i + len("Tailwind: "):]
    j = rest.find(". ")
    return desc[:i].rstrip(), (rest[:j] if j >= 0 else rest).rstrip(".")


_AMERICAN_RE = re.compile(r"(?<![-/\w])(%s)(?![-/\w])" % "|".join(sorted(AMERICAN_TO_BRITISH, key=len, reverse=True)),
                          re.I)


def lint_description(text, kind="variable"):
    """House rules for one description. kind = variable | text-style | effect-style | grid-style.
    Returns [(level, message)], level 'error' (breaks a house rule) or 'warn' (worth a look)."""
    out = []
    if not text or not text.strip():
        return [("error", "empty description")]
    bad = sorted(set(ch for ch in text if ch in FORBIDDEN_DESC_CHARS))
    if bad:
        out.append(("error", "forbidden character(s) %s: Figma reads descriptions back HTML-escaped" % " ".join(bad)))
    if text != text.strip():
        out.append(("error", "leading or trailing whitespace"))
    if "  " in text:
        out.append(("error", "double space"))
    if "Tailwind: " in text:
        if kind in ("variable", "effect-style"):
            last = text.rfind("Tailwind: ")
            if ". " in text[last:]:
                out.append(("error", "the Tailwind hint must be the last sentence"))
            if text.endswith("."):
                out.append(("error", "no full stop after the Tailwind hint"))
    elif not text.endswith("."):
        out.append(("error", "a description without a hint ends with a full stop"))
    odd = sorted(set(ch for ch in text if ord(ch) > 127 and ch not in HOUSE_NON_ASCII))
    if odd:
        out.append(("warn", "non-ASCII outside the house set: %s" % " ".join(odd)))
    for m in _AMERICAN_RE.finditer(text):
        out.append(("warn", "American spelling %r: write %r" % (m.group(0), AMERICAN_TO_BRITISH[m.group(0).lower()])))
    return out


def description_errors(text, kind="variable"):
    """Only the 'error' messages of lint_description()."""
    return [m for lvl, m in lint_description(text, kind) if lvl == "error"]


# ---------------------------------------------------------------------------------------------------------------
# House order (figma.md 1.2-1.3 group counts and order direction; type.md F-7..F-9; color.md F-PRIM-2, F-THEME-1..2)
# The Plugin API cannot reorder variables, so the full ordered list is planned before creation (LESSON L1).
# Spec format: a list of members in order. A member is "name", ("name", child spec), NUM or ANY.
#   NUM = numeric members, ascending; ANY = any other member, in first-appearance order.
# A member that matches nothing sorts after the listed ones, in first-appearance order.
# The default child spec is [NUM, ANY].
# ---------------------------------------------------------------------------------------------------------------

NUM = "#"
ANY = "*"
_SIZES_DOWN = ["3xl", "2xl", "xl", "lg", "md", "sm", "xs"]    # type sizes and text styles: largest first (type.md F-8)
_SIZES_UP = ["xs", "sm", "md", "lg", "xl", "2xl"]             # component sizes and effect styles: smallest first
_ACTION_PARTS = ["bg", "bg-hover", "bg-pressed", "fg", "border", "border-hover"]   # bg states, fg, borders (F-THEME-2)

HOUSE_ORDER = {
    "primitives": [
        # base (white, black, then the identity paper and ink, D22), transparent, neutral, the brand, accent and
        # status families in the order the colour module emits them (brand, accent, danger, success, warning, info),
        # then the alphas (color.md F-PRIM-2)
        ("color", ["white", "black", "paper", "ink", "transparent", "neutral", ANY, "black-alpha", "white-alpha"]),
        ("spacing", [NUM]),
        ("radius", [NUM, "full"]),
        ("border-width", [NUM]),
        ("font-family", ["sans", "serif", "mono", ANY]),
        ("font-weight", ["thin", "extralight", "light", "regular", "medium", "semibold", "bold", "extrabold", "black"]),
        ("font-size", [NUM]),
        ("line-height", [NUM]),
        ("letter-spacing", ["tightest", "tighter", "tight", "snug", "normal", "wide", "wider", "widest"]),
        ("breakpoint", ["tablet", "desktop"]),
    ],
    "theme": [
        ("surface", ["page", "subtle", "muted", "raised", "inverse", "brand", "accent"]
         + [s + "-subtle" for s in STATUS_ALL]),
        ("text", ["primary", "secondary", "tertiary", "placeholder", "disabled", "inverse", "brand", "brand-strong",
                  "on-brand", "accent", "accent-strong", "on-accent", "link", "link-hover"] + STATUS_ALL),
        ("border", ["subtle", "default", "contrast", "brand", "accent"] + STATUS_ALL),
        ("icon", ["primary", "secondary", "brand", "on-brand", "accent", "on-accent"] + STATUS_ALL),
        ("action", [("primary", _ACTION_PARTS), ("secondary", _ACTION_PARTS), ("ghost", _ACTION_PARTS),
                    ("disabled", _ACTION_PARTS), ANY]),
        ("field", ["bg", "bg-hover", "bg-disabled", "border", "border-hover", "border-focus", "border-error",
                   "border-disabled"]),
        ("focus", ["ring"]),
        ("overlay", ["scrim", "hairline"]),
        ("selection", ["bg", "fg"]),
    ],
    "responsive": [
        ("scale", ["unit", "reference-width", "min-width", "max-width", "reference-height", "safe-height"]),
        ("grid", ["columns", "margin", "gutter", "column-width", "container"]),
        ("col-span", [NUM]),
        ("max-width", ["display", "title", "description", "caption", ANY]),
        ("padding", ["page-x", "section-y", "section-y-sm", NUM, ANY]),
        ("gap", ["gutter", NUM, ANY]),
        ("font-family", TYPE_ROLES),
        ("font-weight", TYPE_ROLES),
        ("font-size", [(r, _SIZES_DOWN) for r in TYPE_ROLES]),
        ("line-height", [(r, _SIZES_DOWN) for r in TYPE_ROLES]),
        ("layout", [ANY]),
    ],
    "component": [
        ("control", [("height", _SIZES_UP), ("padding-x", _SIZES_UP), "gap", "radius", "border-width"]),
        ("icon", [("size", _SIZES_UP), "stroke-width"]),
        ("card", ["radius", "radius-sm"]),
        ("media", ["radius"]),
        ("focus-ring", ["width", "offset", "radius"]),
        ("link", ["gap", "underline-offset", "underline-width"]),
        ("field", ["gap"]),
        ("tag", ["height", "padding-x", "gap"]),
        ("indicator", [("size", _SIZES_UP)]),
        ("divider", ["width"]),
        ("hotspot", ["size", "halo"]),
    ],
}

STYLE_ORDER = {   # names compared in lower case: 'Display/XL' -> 'display/xl'
    "text": [(r, _SIZES_DOWN) for r in TYPE_ROLES],
    "effect": [("shadow", _SIZES_UP)],
    "grid": [("grid", ["responsive", "desktop 12", "tablet 8", "mobile 4", ANY])],
}


def _rank(spec, seg):
    """(index in spec, child spec or None, kind) for one name segment."""
    for i, item in enumerate(spec):
        key = item[0] if isinstance(item, tuple) else item
        if key == seg and key not in (NUM, ANY):
            return i, (item[1] if isinstance(item, tuple) else None), "exact"
    if _isnum(seg) and NUM in spec:
        return spec.index(NUM), None, "num"
    if ANY in spec:
        return spec.index(ANY), None, "any"
    return len(spec), None, "any"


def _first_seen(names):
    first = {}
    for i, n in enumerate(names):
        parts = n.split("/")
        for d in range(1, len(parts) + 1):
            first.setdefault("/".join(parts[:d]), i)
    return first


def _house_key(spec, name, first):
    parts = name.split("/")
    key, cur = [], spec
    for d, seg in enumerate(parts):
        i, child, kind = _rank(cur, seg)
        if kind == "num":
            tie = (0, float(segment_px(seg)))
        elif kind == "exact":
            tie = (0, 0.0)
        else:
            tie = (1, float(first.get("/".join(parts[:d + 1]), 0)))
        key.append((i,) + tie)
        cur = child if child is not None else [NUM, ANY]
    return tuple(key)


def house_sort(role, items, name_of=None):
    """items (variables, or anything with a name) in the house order of a collection role. Stable."""
    name_of = name_of or (lambda v: v["name"])
    names = [name_of(v) for v in items]
    first = _first_seen(names)
    spec = HOUSE_ORDER[role]
    order = sorted(range(len(items)), key=lambda i: (_house_key(spec, names[i], first), i))
    return [items[i] for i in order]


def house_sort_styles(kind, styles):
    """Text, effect or grid styles in house order (text largest first; effects smallest first)."""
    names = [s["name"].lower() for s in styles]
    first = _first_seen(names)
    spec = STYLE_ORDER[kind]
    order = sorted(range(len(styles)), key=lambda i: (_house_key(spec, names[i], first), i))
    return [styles[i] for i in order]


def grouped(items, name_of=None):
    """The generator's order: every group, at every level, sits where it first appears and members keep their order
    (gen_theme.py grouped(); tailwind.md 4.7). Equal to house_sort() for a model built in house order."""
    name_of = name_of or (lambda v: v["name"])
    names = [name_of(v) for v in items]
    first = {}
    for i, n in enumerate(names):
        parts = n.split("/")
        for d in range(1, len(parts)):
            first.setdefault("/".join(parts[:d]), i)

    def key(i):
        parts = names[i].split("/")
        return tuple(first["/".join(parts[:d])] for d in range(1, len(parts))) + (i,)

    return [items[i] for i in sorted(range(len(items)), key=key)]


def contiguity_problems(items, name_of=None):
    """Groups split into more than one run (LESSON L1: the Figma panel would show a group twice)."""
    name_of = name_of or (lambda v: v["name"])
    names = [name_of(v) for v in items]
    out = []
    for depth in (1, 2):
        runs, last = {}, None
        for n in names:
            parts = n.split("/")
            if len(parts) <= depth:
                last = None
                continue
            g = "/".join(parts[:depth])
            if g != last:
                runs[g] = runs.get(g, 0) + 1
                last = g
        out += ["group %s is split into %d runs" % (g, r) for g, r in runs.items() if r > 1]
    return out


def house_order_problems(role, items, name_of=None):
    """[] when items are in house order; else the first displacement and any split groups."""
    name_of = name_of or (lambda v: v["name"])
    names = [name_of(v) for v in items]
    want = [name_of(v) for v in house_sort(role, items, name_of)]
    out = contiguity_problems(items, name_of)
    for i, (a, b) in enumerate(zip(names, want)):
        if a != b:
            out.append("position %d holds %s; the house order puts %s there" % (i, a, b))
            break
    return out


def is_house_name(role, name):
    """True when a variable name fits the house naming of its collection: kebab-case segments (VAR_NAME_RE) under a
    house group, with every segment a house key, a number where the house allows one, or free where the house allows
    any name (HOUSE_ORDER). Anything else is the designer's own item: it stays in Figma, out of the model and the CSS
    (cw_figma compare and ingest; SKILL.md ground rule 3)."""
    if role not in HOUSE_ORDER or not VAR_NAME_RE.match(str(name)):
        return False
    cur = HOUSE_ORDER[role]
    for seg in str(name).split("/"):
        i, child, kind = _rank(cur, seg)
        if i >= len(cur):
            return False
        cur = child if child is not None else [NUM, ANY]
    return True


def is_house_style(kind, name):
    """True when a style name is a house style name of its kind ('text', 'effect', 'grid'): Role/SIZE text styles
    (type.md F-7, F-8), Shadow/SIZE effects and Grid/... grids, in the house casing (model schema)."""
    pattern = {"text": r"^[A-Z][A-Za-z]*/[0-9A-Z]+$", "effect": r"^Shadow/[0-9A-Z]+$",
               "grid": r"^Grid/[A-Za-z0-9 ]+$"}.get(kind)
    if not pattern or not re.match(pattern, str(name)):
        return False
    parts = str(name).lower().split("/")
    if len(parts) != 2:
        return False
    spec = STYLE_ORDER[kind]
    i, child, k = _rank(spec, parts[0])
    if k != "exact" or child is None:
        return False
    j, _, _ = _rank(child, parts[1])
    return j < len(child)


# ---------------------------------------------------------------------------------------------------------------
# Default answers (BLUEPRINT 3.1). Anchor rule: Client-01 is the reference point of every option scale.
# ---------------------------------------------------------------------------------------------------------------

DEFAULT_FAMILY = {"family": None, "class": "sans", "source": "figma", "file": None, "axes": {}, "weights": [],
                  "availableInFigma": None, "standIn": None, "webLicense": "unknown"}
DEFAULT_COLOR = {"name": None, "hex": None, "from": "HEX", "original": None, "exact": None, "role": None,
                 "confirmed": False}

DEFAULT_ANSWERS = {
    "format": ANSWERS_FORMAT,
    "project": {"name": "Untitled", "slug": None, "figma": {"mode": "new", "fileKey": None, "planKey": None,
                                                             "fileName": None}},
    "fonts": {   # The agency default family. The interview always asks for fonts; this fills a skipped answer only.
        # The owner's decision of 2026-12-07: one family, Google Sans Flex, for every role. A monospace family is
        # never added by default: it joins only when the designer names one (Client-01's own pair, with Google Sans
        # Code, is CLIENT01_FONTS below).
        "families": [
            dict(DEFAULT_FAMILY, family="Google Sans Flex", **{"class": "sans", "availableInFigma": True}),
        ],
        "roles": {"display": None, "heading": None, "body": None, "label": None, "overline": None, "mono": None},
    },
    "brand": {"document": None, "colors": [], "accentShare": "rare"},
    # The owner's decision of 2026-12-07: the greys, the primary button and the links follow the brand colour.
    # These three differ from ANCHOR (Client-01's own answers) on purpose.
    "neutral": "brand",
    "actions": {"primary": "brand"},
    "links": "brand",
    "direction": {"tone": "minimal", "references": [], "keywords": []},
    "shape": {"corner": "round", "control": "pill"},
    "density": "balanced",
    "weight": "lighter",
    "icons": {"library": "lucide", "style": None, "strokeWidth": None},
    "theme": {"dark": False},
    "contrast": {"target": "AA"},
    "status": {"set": "danger"},
    # No pageMargin here: the density sets the page margins (cw_layout.DENSITIES). PAGE_MARGINS (48 / 32 / 16, the
    # balanced margins) is the placeholder for "not answered" and is never written into answers.json.
    "layout": {"referenceWidths": dict(REFERENCE_WIDTHS)},
    "deferred": ["motion", "z-index"],
    "overrides": [],
}

CLIENT01_FONTS = {   # Client-01's own pair: the anchor project names its monospace family, the agency default has none
    "families": [
        dict(DEFAULT_FAMILY, family="Google Sans Flex", **{"class": "sans", "availableInFigma": True}),
        dict(DEFAULT_FAMILY, family="Google Sans Code", **{"class": "mono", "availableInFigma": True}),
    ],
}

ANCHOR = {   # Client-01's answer on each option scale (BLUEPRINT 3.1 anchor rule)
    "shape.corner": "round", "shape.control": "pill", "density": "balanced", "weight": "lighter",
    "direction.tone": "minimal", "neutral": "pure", "actions.primary": "ink", "links": "ink", "status.set": "danger",
    "contrast.target": "AA", "theme.dark": False,
}


def _fill(target, defaults, path, used):
    for k, dv in defaults.items():
        p = path + "." + k if path else k
        if k not in target or (target[k] is None and dv is not None):
            target[k] = copy.deepcopy(dv)
            used.append(p)
        elif isinstance(dv, dict) and dv and isinstance(target[k], dict):
            _fill(target[k], dv, p, used)


_FAMILY_KEYS_REPORTED = ("class", "source", "availableInFigma", "webLicense")   # defaults worth showing in the preview


def apply_defaults(answers):
    """(complete answers, used) where used lists the dotted paths that took a default. The input is not changed.
    Derived defaults: project.slug from the name, project.figma.fileName '<name> — Foundations' (a new file only),
    font roles from the families (first non-mono family for display, heading, body and label; the first mono for mono,
    unless roles.mono is given as null; overline 'mono' when a mono family is set, else 'body'), colour
    exact = true for HEX and RGB, hex in upper case. An empty or missing family list takes the agency default family
    (Google Sans Flex alone, no monospace family).
    layout.pageMargin is never filled: without an answer the density sets the page margins (cw_layout.parameters)."""
    a = copy.deepcopy(answers or {})
    given_roles = dict(((a.get("fonts") or {}).get("roles")) or {})
    fam_given = bool(((a.get("fonts") or {}).get("families")))
    if a.get("fonts") and not fam_given:
        a["fonts"].pop("families", None)                  # [] means "not answered": take the default family
    used = []
    _fill(a, DEFAULT_ANSWERS, "", used)
    used = [u for u in used if not u.startswith("fonts.roles")]   # the derived roles are listed one by one below
    used = ["layout.referenceWidths" if u == "layout" else u for u in used]   # the only layout default (no margins)
    p = a["project"]
    if not p.get("slug"):
        p["slug"] = slugify(p["name"])
        used.append("project.slug")
    if not p["figma"].get("fileName") and p["figma"].get("mode") != "existing":
        # Only a new file gets the house name: it is the name create_new_file is called with. An existing file keeps
        # its own name, which Figma does not give to the build, so it is written only when the designer or the link
        # gave it and is never derived.
        p["figma"]["fileName"] = "%s — Foundations" % p["name"]
        used.append("project.figma.fileName")
    if not p["figma"].get("fileName"):
        used = [u for u in used if u != "project.figma.fileName"]     # no name: nothing was filled in
    fams = a["fonts"]["families"]
    for i, f in enumerate(fams):
        for k, dv in DEFAULT_FAMILY.items():
            if k not in f:
                f[k] = copy.deepcopy(dv)
                if fam_given and k in _FAMILY_KEYS_REPORTED:
                    used.append("fonts.families[%d].%s" % (i, k))
    roles = a["fonts"]["roles"]
    text_fams = [f["family"] for f in fams if f.get("class") != "mono"] or [f["family"] for f in fams]
    mono_fams = [f["family"] for f in fams if f.get("class") == "mono"]
    for r in ("display", "heading", "body", "label"):
        if not roles.get(r) and text_fams:
            roles[r] = text_fams[0]
            used.append("fonts.roles." + r)
    if "mono" not in given_roles:                         # an explicit null means: no mono family
        roles["mono"] = mono_fams[0] if mono_fams else None
        used.append("fonts.roles.mono")
    if not roles.get("overline"):
        roles["overline"] = "mono" if roles.get("mono") else "body"
        used.append("fonts.roles.overline")
    for i, c in enumerate(a["brand"]["colors"]):
        for k, dv in DEFAULT_COLOR.items():
            if k not in c:
                c[k] = copy.deepcopy(dv)
        if c.get("hex"):
            c["hex"] = c["hex"].upper()
        if c.get("exact") is None:
            c["exact"] = c.get("from") in ("HEX", "RGB")
    for r in a["direction"]["references"]:
        r.setdefault("signals", {})
    return a, list(dict.fromkeys(used))


def colors_by_role(answers):
    """{'brand': colour or None, 'accent': ..., 'paper': ..., 'ink': ..., 'print-only': [colours]}."""
    out = {"brand": None, "accent": None, "paper": None, "ink": None, "print-only": []}
    for c in (answers.get("brand") or {}).get("colors", []):
        if c.get("role") == "print-only":
            out["print-only"].append(c)
        elif c.get("role") in out and out[c["role"]] is None:
            out[c["role"]] = c
    return out


def family_for_role(answers, role):
    """The family entry (dict) a type role uses after defaults; overline follows roles.overline (mono or body)."""
    roles = answers["fonts"]["roles"]
    name = roles.get(role)
    if role == "overline":
        name = roles.get("mono") if roles.get("overline") == "mono" else roles.get("body")
    for f in answers["fonts"]["families"]:
        if f["family"] == name:
            return f
    return None


# ---------------------------------------------------------------------------------------------------------------
# Assumptions: the values in answers.json that the skill wrote without the designer deciding them
# ---------------------------------------------------------------------------------------------------------------
# answers.assumptions = [{path, value, reason}] (assets/answers.schema.json). The preview, the report and the stand-in
# notes read this list through the helpers below, so no text presents an assumed value as the designer's choice.

_NOT_THERE = object()
_PATH_PART = re.compile(r"^([A-Za-z][A-Za-z0-9]*)((?:\[\d+\])*)$")

# Internal codes: the agency decisions (D1 to D31, UD-n), the audit findings (F-ARCH-5) and the check ids (K-01,
# T-C13, COL-10, TW-A, LAY-13, CW-D18, FIG-L1). They stay in the English Figma descriptions, in the English tool
# output and in the report's appendix; Turkish text the designer reads names the rule in words.
_CODE = (r"(?:UD-\d{1,2}|CW-D\d{1,2}|D\d{1,2}|F-[A-Z]{2,}-\d{1,2}|K-\d{2}|T-C\d{2}|COL-\d{1,2}|TW-[A-Z]\d?|"
         r"LAY-\d{1,2}|FIG-L\d)")
_INTERNAL_CODE = re.compile(r"(?<![A-Za-z0-9#/_.\-])%s(?![A-Za-z0-9\-])" % _CODE)
_CODE_GROUP = re.compile(r"\s*\((?:%s)(?:\s*(?:,|;|and|ve)\s*(?:%s))*(?: option [A-C])?\)" % (_CODE, _CODE))


def internal_codes(text):
    """The internal codes in a text, in order of first appearance: 'kural (D7), K-01' -> ['D7', 'K-01']. A hex colour
    (#D25A1E) and a token name (color/D1) are not codes."""
    return list(dict.fromkeys(m.group(0) for m in _INTERNAL_CODE.finditer(str(text or ""))))


def strip_internal_codes(text):
    """A text without its internal codes, for English tool output quoted in a Turkish document: a bracket that holds
    only codes goes ('… the spacing scale (D5)' -> '… the spacing scale'), a bare code goes with one of its spaces."""
    t = _CODE_GROUP.sub("", str(text or ""))
    t = re.sub(r"(?<![A-Za-z0-9#/_.\-])%s(?![A-Za-z0-9\-])[ ]?" % _CODE, "", t)
    return re.sub(r"[ ]{2,}", " ", t).replace(" .", ".").replace(" ,", ",").replace("( ", "(").strip()


# Turkish uppercase. Display and Overline are uppercase in every project (D7). CSS text-transform follows the language:
# with lang="tr" i becomes İ, without it "istanbul" becomes "ISTANBUL". One sentence for the preview, the report and
# the hand-off, and one English comment for the CSS header (ASCII, like the rest of the header).
UPPERCASE_NOTE_TR = ('Türkçe metinde büyük harf için sayfada `lang="tr"` gerekir; yoksa "istanbul" yazısı "ISTANBUL" '
                     "olur. Figma'nın Upper dönüşümü de i'yi I yapar; Figma'da Türkçe metni doğrudan büyük harfle "
                     "yazın.")
UPPERCASE_NOTE_CSS = ('Turkish text: put lang="tr" on the page (or on the element) so that uppercase gives the dotted '
                      'capital I; without it "istanbul" renders as "ISTANBUL".')


def path_tokens(path):
    """'brand.colors[0].role' -> ('brand', 'colors', 0, 'role'); None when the path is not a dotted answers path."""
    out = []
    for part in str(path).split("."):
        m = _PATH_PART.match(part)
        if not m:
            return None
        out.append(m.group(1))
        out += [int(i) for i in re.findall(r"\[(\d+)\]", m.group(2))]
    return tuple(out)


def path_get(obj, path, default=None):
    """The value at a dotted answers path (shape.corner, brand.colors[0].role); `default` when nothing is there."""
    toks = path_tokens(path)
    if toks is None:
        return default
    cur = obj
    for t in toks:
        if isinstance(t, int):
            if not isinstance(cur, list) or t >= len(cur):
                return default
            cur = cur[t]
        else:
            if not isinstance(cur, dict) or t not in cur:
                return default
            cur = cur[t]
    return cur


def _same_json(a, b):
    """JSON equality: true is not 1, and 1 equals 1.0; two hex colours are equal in any letter case (apply_defaults
    writes them in upper case)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, str) and isinstance(b, str) and re.match(r"^#[0-9A-Fa-f]{6}$", a):
        return a.upper() == b.upper()
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_same_json(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same_json(x, y) for x, y in zip(a, b))
    if isinstance(a, (dict, list)) or isinstance(b, (dict, list)):
        return False
    return a == b


def assumption_list(answers):
    """The well-formed assumption entries of an answers dict: [{path, value, reason}], in file order."""
    return [e for e in (answers or {}).get("assumptions") or []
            if isinstance(e, dict) and isinstance(e.get("path"), str) and path_tokens(e["path"])]


def assumptions_at(answers, path, item=_NOT_THERE):
    """The assumption entries that cover the value at `path`: an entry on the path itself or on a parent of it (an
    assumed object makes everything in it assumed). With `item`, an entry on the path itself counts only when its
    value is that item or a list that holds it: that is how one string of contrast.accepted is told from another."""
    want = path_tokens(path)
    out = []
    for e in assumption_list(answers):
        toks = path_tokens(e["path"])
        if want is None or len(toks) > len(want) or want[:len(toks)] != toks:
            continue
        if len(toks) == len(want) and item is not _NOT_THERE:
            v = e.get("value")
            if not (_same_json(v, item) or (isinstance(v, list) and any(_same_json(x, item) for x in v))):
                continue
        out.append(e)
    return out


def is_assumed(answers, path, item=_NOT_THERE):
    """True when the value at `path` (or the one item of the list there) is recorded as an assumption."""
    return bool(assumptions_at(answers, path, item))


def assumptions_within(answers, path):
    """The entries on `path` itself or on anything below it (icons -> icons.style)."""
    want = path_tokens(path)
    return [e for e in assumption_list(answers)
            if want is not None and path_tokens(e["path"])[:len(want)] == want]


def assumption_errors(answers):
    """Hard errors of answers.assumptions (after the schema passed). An entry must point at a value that is written
    in the file and repeat it, so the list cannot drift from the answers; a colour whose role or screen value is an
    assumption cannot be marked as confirmed by the designer."""
    errs, seen = [], set()
    entries = (answers or {}).get("assumptions") or []
    for i, e in enumerate(entries):
        where = "$.assumptions[%d]" % i
        path, v = e["path"], e.get("value")
        cur = path_get(answers, path, _NOT_THERE)
        if path_tokens(path)[0] in ("assumptions", "format"):
            errs.append("%s: %s cannot be an assumption" % (where, path))
            continue
        if cur is _NOT_THERE:
            errs.append("%s: %s is not written in answers.json. An assumption is a value the skill wrote without "
                        "asking the designer: write the value at that path too, or drop the entry (a field that is "
                        "left out is listed as an agency default by itself)" % (where, path))
            continue
        if isinstance(cur, list):
            if not (_same_json(v, cur) or any(_same_json(v, x) for x in cur)):
                errs.append("%s: the value is neither the list at %s nor one of its items; repeat what is stored "
                            "there" % (where, path))
        elif not _same_json(v, cur):
            errs.append("%s: answers.json has %s = %s, but the assumption says %s. If the designer decided the new "
                        "value, remove the entry; else make the two agree" % (
                            where, path, json.dumps(cur, ensure_ascii=False)[:60],
                            json.dumps(v, ensure_ascii=False)[:60]))
        key = (path, json.dumps(v, ensure_ascii=False, sort_keys=True))
        if key in seen:
            errs.append("%s: %s is listed twice with the same value" % (where, path))
        seen.add(key)
        codes = internal_codes(e.get("reason"))   # D7, and UD-3, K-01, T-C13 and the other check ids as well
        if codes:
            errs.append("%s: the reason carries the internal code %s; the designer reads it as written, so say it "
                        "in plain Turkish" % (where, codes[0]))
    for i, c in enumerate(((answers or {}).get("brand") or {}).get("colors") or []):
        if c.get("confirmed") is not True:
            continue
        base = ("brand", "colors", i)
        hit = next((e for e in assumption_list(answers) if path_tokens(e["path"]) in (
            base, base + ("role",), base + ("hex",), base[:2], base[:1])), None)
        if hit:
            errs.append("$.brand.colors[%d].confirmed: true, but %s is listed as an assumption. confirmed stays false "
                        "until the designer has confirmed the role and the screen value; then remove the entry"
                        % (i, hit["path"]))
    return errs


def validate_answers(answers):
    """Schema errors on the answers as written, then hard semantic errors on the answers with every default filled
    in. [] when the answers can drive a derivation."""
    errs = schema_errors(answers, load_schema("answers"))
    if errs:
        return errs
    errs += assumption_errors(answers)
    full, _ = apply_defaults(answers)
    roles_count = {}
    for i, c in enumerate(full["brand"]["colors"]):
        roles_count[c["role"]] = roles_count.get(c["role"], 0) + 1
        if c["role"] != "print-only" and not c.get("hex"):
            errs.append("$.brand.colors[%d]: a %s colour needs a screen hex (D20)" % (i, c["role"]))
        if c["role"] == "print-only" and c.get("from") in ("CMYK", "Pantone") and c.get("hex"):
            errs.append("$.brand.colors[%d]: a print-only colour from %s keeps hex null: a converted value is not a "
                        "screen value. The report shows the naive conversion in its open items, marked approximate "
                        "(D20)" % (i, c["from"]))
    for r in ("brand", "accent", "paper", "ink"):
        if roles_count.get(r, 0) > 1:
            errs.append("$.brand.colors: %d colours have the role %s; one is allowed (D20)" % (roles_count[r], r))
    screen = sum(n for r, n in roles_count.items() if r != "print-only")
    if screen and not roles_count.get("brand"):
        errs.append("$.brand.colors: no colour has the role brand; exactly one is needed (D20)")
    fams = [f["family"] for f in full["fonts"]["families"]]
    if len(set(fams)) != len(fams):
        errs.append("$.fonts.families: a family is listed twice")
    roles = full["fonts"]["roles"]
    for r in ("display", "heading", "body", "label", "mono"):
        v = roles.get(r)
        if v and v not in fams:
            errs.append("$.fonts.roles.%s: %r is not in fonts.families" % (r, v))
    if roles.get("overline") == "mono" and not roles.get("mono"):
        errs.append("$.fonts.roles.overline: 'mono' needs a mono family, but roles.mono is null")
    fig = full["project"]["figma"]
    if fig.get("mode") == "existing" and not fig.get("fileKey"):
        errs.append("$.project.figma.fileKey: an existing file needs its key")
    for o in full["overrides"]:
        if o.get("mode") and parse_ref(o["token"])[0] in ("Primitives", "Component") and o["mode"] != "Value":
            errs.append("$.overrides: %s has only the mode Value, not %s" % (o["token"], o["mode"]))
    pm = (full.get("layout") or {}).get("pageMargin")
    if pm is not None and dict(pm) == PAGE_MARGINS:
        errs.append("$.layout.pageMargin: %s is the placeholder for \"not answered\" and is never written: leave "
                    "pageMargin out and the density sets the margins. If the designer asked for exactly these margins "
                    "with another density, record an override on Responsive:grid/margin for each mode (it sets "
                    "padding/page-x too)" % " / ".join(fmt(PAGE_MARGINS[m]) for m in BAND_MODES))
    return errs


def answers_warnings(answers):
    """Soft findings the preview shows (the skill asks about them, it does not stop)."""
    out = []
    cols = (answers.get("brand") or {}).get("colors", [])
    if not cols:
        out.append("no identity colour given: ask for the brand colour (an empty list builds no brand ramp)")
    for c in cols:
        label = c.get("name") or c.get("hex") or c.get("role")
        if not c.get("confirmed"):
            out.append("colour %s: its role %s is not confirmed yet" % (label, c.get("role")))
        if c.get("from") == "CMYK" and c.get("role") != "print-only":
            out.append("colour %s comes from CMYK only: show it as approximate and ask the brand owner for the "
                       "official screen value (D20)" % label)
        if c.get("from") == "Pantone" and not c.get("confirmed"):
            out.append("colour %s comes from Pantone: the designer must confirm the proposed hex (D20)" % label)
    for f in (answers.get("fonts") or {}).get("families", []):
        if f.get("availableInFigma") is False and not f.get("standIn"):
            out.append("font %s is not in Figma: a stand-in is needed (D17)" % f["family"])
        if f.get("webLicense") == "no":
            out.append("font %s has no web licence: the site cannot use it" % f["family"])
    roles = (answers.get("fonts") or {}).get("roles") or {}
    fam_class = {f["family"]: f.get("class") for f in (answers.get("fonts") or {}).get("families", [])}
    if roles.get("mono") and fam_class.get(roles["mono"]) not in (None, "mono"):
        out.append("the mono role uses %s, which is not marked as a mono family" % roles["mono"])
    return out


# ---------------------------------------------------------------------------------------------------------------
# Model validation: schema plus integrity (tailwind.md 14.4 step 1; figma.md 1.2; principles.md K-02)
# ---------------------------------------------------------------------------------------------------------------

_ALIAS_TARGETS = {   # strict: which collection may alias which (figma.md 1.2; B01 34:15)
    "Primitives": set(),
    "Theme": {"Primitives"},
    "Responsive": {"Primitives", "Responsive"},
    "Component": {"Primitives"},
}


def _value_type_ok(vtype, val):
    if is_alias(val):
        return True
    if vtype == "FLOAT":
        return _TYPES["number"](val)
    if vtype == "STRING":
        return isinstance(val, str)
    if vtype == "BOOLEAN":
        return isinstance(val, bool)
    if vtype == "COLOR":
        return isinstance(val, dict) and set(val) == {"r", "g", "b", "a"}
    return False


def _desc_errs(text, kind, strict):
    """strict: every house description rule; loose: only the characters Figma cannot store (an empty text is fine)."""
    if strict:
        return description_errors(text, kind)
    bad = sorted(set(ch for ch in text if ch in FORBIDDEN_DESC_CHARS))
    return ["forbidden character(s) %s" % " ".join(bad)] if bad else []


def validate_model(model, strict=True):
    """Schema errors, then integrity errors. [] when valid.
    Always: unique names, one value per mode, value types, qualified and existing alias targets of the same type,
    no self alias, no cycle, style references, codegen bands against the Responsive modes, unique CSS names (a
    role that aliases a primitive of the same CSS name in every mode is the documented shared name).
    strict=True adds the house structure: the four fixed collections in order with their fixed modes, Theme
    [Light] or [Light, Dark] with codegen.darkMode set exactly when Dark exists, alias direction, no ALL_SCOPES,
    and text styles bound to Responsive role tokens."""
    errs = schema_errors(model, load_schema("model"))
    if errs:
        dotted = [v["name"] for c in (model.get("collections") or []) if isinstance(c, dict)
                  for v in (c.get("variables") or []) if isinstance(v, dict) and "." in str(v.get("name", ""))]
        if dotted:
            errs.append("hint: Figma variable names cannot contain a dot (%s); write a decimal px value with a "
                        "hyphen, e.g. border-width/1-5 (cw_common.px_segment)" % ", ".join(dotted[:3]))
        return errs
    colls = model["collections"]
    coll_modes = {c["name"]: c["modes"] for c in colls}
    if len({c["name"] for c in colls}) != len(colls) or len({c["role"] for c in colls}) != len(colls):
        errs.append("$.collections: collection names and roles must be unique")
    if strict:
        if [c["role"] for c in colls] != ROLES or [c["name"] for c in colls] != [c["name"] for c in COLLECTIONS]:
            errs.append("$.collections: must be Primitives, Theme, Responsive, Component in that order (D3)")
        for c in colls:
            want = {"primitives": [["Value"]], "theme": [THEME_MODES_LIGHT, THEME_MODES_DARK],
                    "responsive": [BAND_MODES], "component": [["Value"]]}.get(c["role"], [])
            if c["modes"] not in want:
                errs.append("$.collections[%s].modes: %s is not a house mode set" % (c["name"], c["modes"]))
        theme = [c for c in colls if c["role"] == "theme"]
        dark = bool(theme) and "Dark" in theme[0]["modes"]
        if dark != bool(model["codegen"].get("darkMode")):
            errs.append("$.codegen.darkMode: must be set exactly when Theme has a Dark mode (D15)")
    index = {}
    for ci, c in enumerate(colls):
        for vi, v in enumerate(c["variables"]):
            p = "$.collections[%d].variables[%d] (%s:%s)" % (ci, vi, c["name"], v["name"])
            if (c["name"], v["name"]) in index:
                errs.append(p + ": duplicate variable")
            index[(c["name"], v["name"])] = v
            if set(v["values"]) != set(c["modes"]):
                errs.append(p + ": values must have exactly the modes %s, has %s" % (c["modes"], sorted(v["values"])))
            for m, val in v["values"].items():
                if not _value_type_ok(v["type"], val):
                    errs.append(p + ": value for %s is not a %s: %s" % (m, v["type"], _short(val)))
            if strict and "ALL_SCOPES" in v["scopes"]:
                errs.append(p + ": ALL_SCOPES is not allowed; set the scopes explicitly")
            for msg in _desc_errs(v["description"], "variable", strict):
                errs.append(p + ": description: " + msg)
    # aliases: targets, types, direction, cycles
    for c in colls:
        for v in c["variables"]:
            for m, val in v["values"].items():
                if not is_alias(val):
                    continue
                p = "%s:%s (%s)" % (c["name"], v["name"], m)
                try:
                    tc, tn = parse_ref(val["alias"])
                except CwError as e:
                    errs.append(p + ": " + str(e))
                    continue
                if (tc, tn) not in index:
                    errs.append(p + ": alias target %s does not exist" % val["alias"])
                    continue
                if (tc, tn) == (c["name"], v["name"]):
                    errs.append(p + ": self alias")
                    continue
                if index[(tc, tn)]["type"] != v["type"]:
                    errs.append(p + ": alias to a %s from a %s" % (index[(tc, tn)]["type"], v["type"]))
                if strict and tc not in _ALIAS_TARGETS.get(c["name"], {tc}):
                    errs.append(p + ": %s may not alias %s (figma.md 1.2)" % (c["name"], tc))
                if strict and c["name"] == tc == "Responsive" and tn.split("/")[0] not in ("grid", "col-span"):
                    errs.append(p + ": Responsive aliases inside Responsive only grid/* and col-span/*")
    if not errs:
        for c in colls:
            for v in c["variables"]:
                for m in c["modes"]:
                    try:
                        resolve(model, ref(c["name"], v["name"]), (m,) + tuple(
                            x for x in BAND_MODES + THEME_MODES_DARK if x != m), index, coll_modes)
                    except CwError as e:
                        errs.append("%s:%s (%s): %s" % (c["name"], v["name"], m, e))
    # CSS names: unique, except the documented shared role name (F-12)
    owner = {}
    for c in colls:
        for v in c["variables"]:
            nm = css_name_from_web(v["web"])
            if not nm:
                continue
            if nm in owner:
                oc, ov = owner[nm]
                shared = all(is_alias(x) and x["alias"] == ref(oc, ov["name"]) for x in v["values"].values())
                if not shared:
                    errs.append("%s:%s: CSS name %s is already used by %s:%s" % (c["name"], v["name"], nm, oc,
                                                                                 ov["name"]))
            else:
                owner[nm] = (c["name"], v)
    # styles
    for s in model["textStyles"]:
        for field, r in s["bound"].items():
            try:
                key = parse_ref(r)
            except CwError as e:
                errs.append("text style %s: %s: %s" % (s["name"], field, e))
                continue
            if key not in index:
                errs.append("text style %s: %s is bound to the missing %s" % (s["name"], field, r))
            elif strict:
                role = s["name"].split("/")[0].lower()
                size = style_key(s["name"])[len(role) + 1:]
                want = {"fontFamily": "font-family/" + role, "fontWeight": "font-weight/" + role,
                        "fontSize": "font-size/%s/%s" % (role, size), "lineHeight": "line-height/%s/%s" % (role, size)}
                if field in want and r != "Responsive:" + want[field]:
                    errs.append("text style %s: %s must bind Responsive:%s (LESSON L11)" % (s["name"], field,
                                                                                           want[field]))
        for msg in _desc_errs(s["description"], "text-style", strict):
            errs.append("text style %s: description: %s" % (s["name"], msg))
    for e in model["effectStyles"]:
        for layer in e["layers"]:
            b = layer.get("boundColor")
            if b:
                try:
                    if parse_ref(b) not in index:
                        errs.append("effect style %s: bound colour %s does not exist" % (e["name"], b))
                except CwError as ex:
                    errs.append("effect style %s: %s" % (e["name"], ex))
        for msg in _desc_errs(e["description"], "effect-style", strict):
            errs.append("effect style %s: description: %s" % (e["name"], msg))
    for g in model["gridStyles"]:
        for msg in _desc_errs(g["description"], "grid-style", strict):
            errs.append("grid style %s: description: %s" % (g["name"], msg))
    # codegen
    cg = model["codegen"]
    resp = [c for c in colls if c["role"] == "responsive"]
    if resp and sorted(b["mode"] for b in cg["bands"]) != sorted(resp[0]["modes"]):
        errs.append("$.codegen.bands: band modes %s must equal the Responsive modes %s" % (
            [b["mode"] for b in cg["bands"]], resp[0]["modes"]))
    for i, b in enumerate(cg["bands"]):
        if (b["breakpoint"] is None) != (i == 0):
            errs.append("$.codegen.bands[%d]: only the first (base) band has no breakpoint" % i)
        if b["breakpoint"]:
            try:
                if parse_ref(b["breakpoint"]) not in index:
                    errs.append("$.codegen.bands[%d]: breakpoint %s does not exist" % (i, b["breakpoint"]))
            except CwError as e:
                errs.append("$.codegen.bands[%d]: %s" % (i, e))
    return errs


# ---------------------------------------------------------------------------------------------------------------
# The house codegen block (tailwind.md 14.3; D9, D15, D16, D19)
# ---------------------------------------------------------------------------------------------------------------

HOUSE_SMALL_TEXT_FLOOR = {"belowPx": 16, "floorPx": 11}    # D30: every text size below 16px, never below 11px
CLIENT01_SMALL_TEXT_FLOOR = {"sizePx": 12, "floorPx": 11}    # Client-01's own rule (12px text only), kept for T1
SMALL_TEXT_FLOORS = (10, 10.5, 11)    # answers layout.smallTextFloor: the designer may lower the floor to 10px, never further


def project_small_text_floor(answers):
    """The project's small-text floor policy: the house rule (D30), with the floor the designer chose (answers
    layout.smallTextFloor: 10, 10.5 or 11) in place of 11px. Without that answer it is the house rule itself."""
    px = ((answers or {}).get("layout") or {}).get("smallTextFloor")
    if px is None:
        return dict(HOUSE_SMALL_TEXT_FLOOR)
    return dict(HOUSE_SMALL_TEXT_FLOOR, floorPx=int(px) if float(px).is_integer() else float(px))


def floor_applies(size_px, floor):
    """True when the small-text floor rewrites a font size of size_px design px (tailwind.md 14.2 #8; D30).
    floor = codegen.smallTextFloor: {sizePx, floorPx[, atOrBelow]} or {belowPx, floorPx} or None."""
    if not floor:
        return False
    s = float(size_px)
    if "belowPx" in floor:
        return s < float(floor["belowPx"])
    if floor.get("atOrBelow"):
        return s <= float(floor["sizePx"])
    return abs(s - float(floor["sizePx"])) < 1e-9


def floor_sentence(floor):
    """The CSS header sentence for a floor: '12px text never renders below 11px.' (Client-01 wording)."""
    if not floor:
        return ""
    f = fmt(floor["floorPx"])
    if "belowPx" in floor:
        return "Text below %spx never renders below %spx." % (fmt(floor["belowPx"]), f)
    if floor.get("atOrBelow"):
        return "Text of %spx and below never renders below %spx." % (fmt(floor["sizePx"]), f)
    return "%spx text never renders below %spx." % (fmt(floor["sizePx"]), f)


def house_codegen(slug, dark=False, optical_sizing_none=False, deferred=("motion", "z-index"), docs=None,
                  small_text_floor=None):
    """The codegen block for a new project. docs=None: v1 builds no documentation boards (D19), so the CSS
    comments name no board. dark adds the class strategy (D15); optical_sizing_none adds
    font-optical-sizing: none on body when a web family has an opsz axis (D9). The floor defaults to the house
    rule D30 (every size below 16px floors at 11px); Client-01 keeps CLIENT01_SMALL_TEXT_FLOOR. uppercaseLangNote: the CSS
    header says that Turkish uppercase needs lang="tr" (when a text style is uppercase); Client-01's own codegen block
    does not set it, so its CSS stays byte-identical."""
    return {
        "outFile": "tokens/%s-theme.css" % slug,
        "designUnitPx": DESIGN_UNIT_PX,
        "bands": [
            {"mode": "Mobile", "breakpoint": None},
            {"mode": "Tablet", "breakpoint": "Primitives:breakpoint/tablet"},
            {"mode": "Desktop", "breakpoint": "Primitives:breakpoint/desktop", "heightGuard": True},
        ],
        "smallTextFloor": dict(small_text_floor or HOUSE_SMALL_TEXT_FLOOR),
        "base": {
            "body": {"textStyle": "Body/MD", "background": "Theme:surface/page", "color": "Theme:text/primary"},
            "focusRing": {"color": "Theme:focus/ring", "width": "Component:focus-ring/width",
                          "offset": "Component:focus-ring/offset"},
            "selection": {"background": "Theme:selection/bg", "color": "Theme:selection/fg"},
            "rootScaling": {"unit": "Responsive:scale/unit", "referenceWidth": "Responsive:scale/reference-width",
                            "minWidth": "Responsive:scale/min-width", "maxWidth": "Responsive:scale/max-width",
                            "safeHeight": "Responsive:scale/safe-height"},
            "scrollbarGutter": "stable",
            "fontOpticalSizing": "none" if optical_sizing_none else None,
            "heightGuardMinRootPx": None,
        },
        "deferred": list(deferred),
        "darkMode": {"strategy": "class", "selector": ".dark"} if dark else None,
        "uppercaseLangNote": True,
        **({"docs": dict(docs)} if docs else {}),
    }


def empty_model(name, slug, dark=False, source="spec"):
    """A model skeleton with the four house collections and no variables (BLUEPRINT 3.2)."""
    colls = []
    for c in COLLECTIONS:
        modes = THEME_MODES_DARK if c["role"] == "theme" and dark else c["modes"]
        colls.append({"name": c["name"], "role": c["role"], "modes": list(modes), "hiddenFromPublishing": False,
                      "variables": []})
    return {"format": MODEL_FORMAT, "source": source,
            "project": {"name": name, "slug": slug, "generator": GENERATOR},
            "collections": colls, "textStyles": [], "effectStyles": [], "gridStyles": [],
            "codegen": house_codegen(slug, dark=dark)}


# ---------------------------------------------------------------------------------------------------------------
# Colour value helpers
# ---------------------------------------------------------------------------------------------------------------

def hex_to_rgba(hexstr, alpha=1.0):
    """'#FF6900' -> {'r': 1, 'g': 0.4118, 'b': 0, 'a': 1} (0..1, 4 decimals, the dump precision)."""
    h = hexstr.lstrip("#")
    if not re.match(r"^[0-9A-Fa-f]{6}$", h):
        raise CwError("not a #RRGGBB colour: %r" % hexstr)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return {"r": round(r, 4), "g": round(g, 4), "b": round(b, 4), "a": round(float(alpha), 4)}


def rgba_to_hex(c):
    """{'r','g','b','a'} (0..1) -> '#RRGGBB' (alpha ignored; upper case as in descriptions)."""
    return "#%02X%02X%02X" % tuple(round(c[k] * 255) for k in ("r", "g", "b"))


# ---------------------------------------------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------------------------------------------

def selftest():
    """Returns (ok, detail). Covers number formats, naming, house order, defaults, schemas and the validator."""
    fails = []
    n = [0]

    def eq(got, want, what):
        n[0] += 1
        if got != want:
            fails.append("%s: got %r, want %r" % (what, got, want))

    # numbers and rem (layout.md 2.1; tailwind.md 4.4)
    eq(css_rem(77.5), "4.84375rem", "css_rem 77.5")
    eq(css_rem(0), "0", "css_rem 0")
    eq(desc_rem(0), "0rem", "desc_rem 0")
    eq(px_eq_rem(16), "16px = 1rem", "px_eq_rem")
    eq(px_dot_rem(24), "24px · 1.5rem", "px_dot_rem")
    eq(fmt(-0.0), "0", "fmt -0")
    eq(fmt(1200), "1200", "fmt 1200")
    eq(rem_is_exact(77.5), True, "exact 77.5")
    eq(rem_is_exact(0.25), False, "exact 0.25")
    eq(per_mode_text({"Desktop": 48, "Tablet": 32, "Mobile": 16}),
       "Desktop 48px = 3rem · Tablet 32px = 2rem · Mobile 16px = 1rem", "per_mode")
    eq(per_mode_text({"Desktop": 16, "Tablet": 16, "Mobile": 16}), "16px = 1rem on every breakpoint", "per_mode eq")
    eq(fixed(68 / 64, 3), "1.063", "half up")
    eq(ratio_text(4.744), "4.7:1", "ratio 1")
    eq(ratio_text(4.744, 2), "4.74:1", "ratio 2")
    eq(fmt2(root_px(320, 390)), "13.13", "root 320")
    eq(fmt2(root_px(5120, 1440)), "56.89", "root 5120")
    eq(em_from_percent(-4), "-0.04em", "em")
    eq(percent_text(8), "+8%", "percent")
    # naming and WEB syntax (figma.md 1.5 prefix table, Client-01 examples)
    cases = [
        ("primitives", "color/neutral/100", "var(--color-neutral-100)"), ("primitives", "color/transparent",
                                                                          "transparent"),
        ("primitives", "color/black-alpha/40", "color-mix(in oklab, var(--color-black) 40%, transparent)"),
        ("primitives", "spacing/0", "0"), ("primitives", "spacing/24", "calc(var(--spacing) * 6)"),
        ("primitives", "radius/4", "0.25rem"), ("primitives", "radius/full", "calc(infinity * 1px)"),
        ("primitives", "border-width/2", "2px"), ("primitives", "font-family/mono", "var(--font-mono)"),
        ("primitives", "font-weight/regular", "var(--font-weight-normal)"), ("primitives", "font-size/192", "12rem"),
        ("primitives", "line-height/16", "calc(var(--spacing) * 4)"),
        ("primitives", "letter-spacing/tightest", "var(--tracking-tightest)"),
        ("primitives", "breakpoint/tablet", "var(--breakpoint-tablet)"),
        ("theme", "surface/page", "var(--background-color-page)"), ("theme", "text/link-hover",
                                                                     "var(--text-color-link-hover)"),
        ("theme", "border/brand", "var(--border-color-brand)"), ("theme", "icon/on-brand", "var(--color-icon-on-brand)"),
        ("theme", "action/primary/bg", "var(--color-action-primary)"),
        ("theme", "action/secondary/bg-pressed", "var(--color-action-secondary-pressed)"),
        ("theme", "action/secondary/border-hover", "var(--color-action-secondary-border-hover)"),
        ("theme", "field/bg", "var(--color-field)"), ("theme", "field/bg-hover", "var(--color-field-hover)"),
        ("theme", "field/border-error", "var(--color-field-border-error)"),
        ("theme", "focus/ring", "var(--color-focus-ring)"), ("theme", "selection/bg", "var(--color-selection)"),
        ("theme", "selection/fg", "var(--color-selection-fg)"),
        ("responsive", "scale/reference-width", "var(--size-reference-width)"),
        ("responsive", "col-span/12", "var(--col-span-12)"),
        ("responsive", "max-width/description", "var(--container-description)"),
        ("responsive", "padding/section-y-sm", "var(--padding-section-y-sm)"),
        ("responsive", "font-family/mono", "var(--font-mono)"),
        ("responsive", "font-weight/body", "var(--font-weight-body)"),
        ("responsive", "font-size/heading/2xl", "var(--text-heading-2xl)"),
        ("responsive", "line-height/body/md", "var(--text-body-md--line-height)"),
        ("responsive", "layout/header-height", "var(--layout-header-height)"),
        ("component", "control/height/md", "var(--control-height-md)"),
        ("component", "focus-ring/offset", "var(--focus-ring-offset)"),
    ]
    for role, name, want in cases:
        eq(web_syntax(role, name), want, "web %s %s" % (role, name))
    eq(web_syntax("primitives", "border-width/1-5"), "1.5px", "web decimal")
    eq((px_segment(1.5), px_segment(12), segment_px("1-5"), segment_px("12"), segment_px("sm")),
       ("1-5", "12", 1.5, 12, None), "px segments")
    eq([floor_applies(x, HOUSE_SMALL_TEXT_FLOOR) for x in (12, 14, 16)], [True, True, False], "floor D30")
    eq([floor_applies(x, CLIENT01_SMALL_TEXT_FLOOR) for x in (12, 14)], [True, False], "floor Client-01")
    eq(floor_sentence(CLIENT01_SMALL_TEXT_FLOOR), "12px text never renders below 11px.", "floor sentence")
    eq(project_small_text_floor({}), HOUSE_SMALL_TEXT_FLOOR, "project floor: the house rule without an answer")
    eq(project_small_text_floor({"layout": {"smallTextFloor": 10}}), {"belowPx": 16, "floorPx": 10}, "project floor 10")
    eq(validate_answers({"format": ANSWERS_FORMAT, "layout": {"smallTextFloor": 10}}), [], "floor 10 is allowed")
    eq(len(validate_answers({"format": ANSWERS_FORMAT, "layout": {"smallTextFloor": 9}})), 1, "floor 9 is refused")
    eq(slugify("Client-01"), "client01", "slug")
    eq(slugify("Kavruk Kahve Şirketi"), "kavrukkahvesirketi", "slug tr")
    eq(style_key("Heading/2XL"), "heading-2xl", "style key")
    # descriptions
    eq(used_by(["a", "b"]), "Used by a, b.", "used_by")
    eq(used_by(list("abcdefgh")), "Used by a, b, c, d, e, f and 2 more.", "used_by cap")
    eq(compose("Padding", per_mode_text({"Desktop": 16, "Tablet": 16, "Mobile": 16}),
               hint_classes="p-(--padding-16)"),
       "Padding. 16px = 1rem on every breakpoint. Tailwind: p-(--padding-16)", "compose")
    eq(description_errors("Default page background. Tailwind: bg-page"), [], "lint ok")
    eq(len(description_errors("Quote \"x\". Tailwind: bg-page.")), 2, "lint bad")
    eq([lvl for lvl, _ in lint_description("Grey text colour. Tailwind: text-x")], [], "lint british")
    eq([lvl for lvl, _ in lint_description("Gray text color.")], ["warn", "warn"], "lint american")
    eq(lint_description("Uses --color-black and color/black.", "variable"), [], "lint tokens")
    eq(fragment("floor", floor=11, rem="0.75rem"), "In code it never renders below 11px: max(0.75rem, 11px).",
       "fragment")
    eq(split_hint("Default page background. Tailwind: bg-page"), ("Default page background.", "bg-page"), "split")
    # house order
    names = ["padding/16", "padding/page-x", "padding/0", "gap/gutter", "padding/section-y"]
    eq([v["name"] for v in house_sort("responsive", [{"name": x} for x in names])],
       ["padding/page-x", "padding/section-y", "padding/0", "padding/16", "gap/gutter"], "house padding")
    cols = ["color/red/500", "color/black", "color/neutral/50", "color/orange/600", "color/white", "color/orange/500",
            "color/black-alpha/10", "color/transparent"]
    eq([v["name"] for v in house_sort("primitives", [{"name": x} for x in cols])],
       ["color/white", "color/black", "color/transparent", "color/neutral/50", "color/red/500", "color/orange/500",
        "color/orange/600", "color/black-alpha/10"], "house colour")
    eq([s["name"] for s in house_sort_styles("text", [{"name": x} for x in ["Body/MD", "Display/MD", "Display/XL",
                                                                             "Heading/2XL"]])],
       ["Display/XL", "Display/MD", "Heading/2XL", "Body/MD"], "house styles")
    eq(grouped([{"name": x} for x in ["a/x", "b/y", "a/z"]]), [{"name": "a/x"}, {"name": "a/z"}, {"name": "b/y"}],
       "grouped")
    eq(contiguity_problems([{"name": x} for x in ["a/x", "b/y", "a/z"]]), ["group a is split into 2 runs"], "runs")
    # defaults and answers
    full, used = apply_defaults({"format": ANSWERS_FORMAT, "project": {"name": "Kavruk"}})
    eq(full["project"]["slug"], "kavruk", "default slug")
    eq([f["family"] for f in full["fonts"]["families"]], ["Google Sans Flex"], "default family: one, no mono")
    eq((full["fonts"]["roles"]["mono"], full["fonts"]["roles"]["overline"]), (None, "body"), "default mono and overline")
    pair, _ = apply_defaults({"format": ANSWERS_FORMAT, "project": {"name": "Kavruk"},
                              "fonts": copy.deepcopy(CLIENT01_FONTS)})
    eq((pair["fonts"]["roles"]["mono"], pair["fonts"]["roles"]["overline"]), ("Google Sans Code", "mono"),
       "Client-01 pair: mono and overline")
    eq(full["shape"], {"corner": "round", "control": "pill"}, "anchor shape")
    eq("weight" in used and "project.slug" in used, True, "used list")
    eq(validate_answers(full), [], "defaults validate")
    eq(validate_answers({"format": ANSWERS_FORMAT}), [], "minimal answers")
    bad = {"format": ANSWERS_FORMAT, "brand": {"colors": [{"hex": "#123456", "role": "accent"}]}}
    eq(len(validate_answers(bad)) >= 1, True, "accent without brand")
    one, _ = apply_defaults({"fonts": {"families": [{"family": "Inter"}]}})
    eq((one["fonts"]["roles"]["body"], one["fonts"]["roles"]["mono"], one["fonts"]["roles"]["overline"]),
       ("Inter", None, "body"), "roles from one family")
    # schema validator on a tiny model
    m = empty_model("Test", "test")
    m["collections"][0]["variables"].append({"name": "color/white", "type": "COLOR", "web": "var(--color-white)",
                                             "scopes": [], "description": "#FFFFFF. Used by surface/page.",
                                             "values": {"Value": hex_to_rgba("#FFFFFF")}})
    for bp, px in (("tablet", 768), ("desktop", 1200)):
        m["collections"][0]["variables"].append({"name": "breakpoint/" + bp, "type": "FLOAT",
                                                 "web": web_syntax("primitives", "breakpoint/" + bp), "scopes": [],
                                                 "description": "%dpx." % px, "values": {"Value": px}})
    m["collections"][1]["variables"].append({"name": "surface/page", "type": "COLOR",
                                             "web": "var(--background-color-page)",
                                             "scopes": ["FRAME_FILL", "SHAPE_FILL"],
                                             "description": "Default page background. Tailwind: bg-page",
                                             "values": {"Light": alias("Primitives", "color/white")}})
    eq(validate_model(m), [], "tiny model")
    m["collections"][1]["variables"][0]["values"]["Light"] = {"alias": "Primitives:color/nope"}
    eq(len(validate_model(m)), 1, "broken alias")
    eq(schema_errors({"a": 1}, {"type": "object", "additionalProperties": False, "properties": {}}),
       ["$: unknown field a"], "schema additional")
    eq(hex_to_rgba("#F5F5F5"), {"r": 0.9608, "g": 0.9608, "b": 0.9608, "a": 1.0}, "hex")
    eq(rgba_to_hex({"r": 0.9608, "g": 0.2863, "b": 0, "a": 1}), "#F54900", "rgba")
    eq(dumps_json({"a": [1, 2.0], "b": "·"}), '{"a": [1, 2], "b": "·"}\n', "dumps")
    # what the designer reads: no internal codes, the margin placeholder, print-only colours, Turkish uppercase
    eq(internal_codes("kural (D7), K-01 #D25A1E color/D1 UD-3 T-C13"), ["D7", "K-01", "UD-3", "T-C13"], "codes found")
    eq(strip_internal_codes("20px is not on the spacing scale (D5)"), "20px is not on the spacing scale", "codes cut")
    eq("pageMargin" in DEFAULT_ANSWERS["layout"], False, "no margin among the defaults")
    eq(len(validate_answers({"format": ANSWERS_FORMAT, "layout": {"pageMargin": dict(PAGE_MARGINS)}})), 1,
       "the placeholder margin is refused")
    eq(validate_answers({"format": ANSWERS_FORMAT, "layout": {"pageMargin": {"Desktop": 24, "Tablet": 24,
                                                                          "Mobile": 16}}}), [], "an answered margin")
    green = {"name": "Yeşil", "hex": "#45B80B", "from": "CMYK", "original": "CMYK 70/20/95/10", "exact": False,
             "role": "print-only", "confirmed": False}
    brand = {"name": "Turuncu", "hex": "#C8552D", "from": "HEX", "role": "brand", "confirmed": True}
    eq(len(validate_answers({"format": ANSWERS_FORMAT, "brand": {"colors": [brand, green]}})), 1,
       "a converted hex on a print-only colour is refused")
    eq(validate_answers({"format": ANSWERS_FORMAT, "brand": {"colors": [brand, dict(green, hex=None)]}}), [],
       "a print-only colour without a hex")
    eq((house_codegen("x")["uppercaseLangNote"], UPPERCASE_NOTE_CSS.isascii(), 'lang="tr"' in UPPERCASE_NOTE_TR),
       (True, True, True), "the uppercase notes")
    return (not fails, "%d checks, %d failed%s" % (n[0], len(fails), (": " + "; ".join(fails[:5])) if fails else ""))


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

def _main(argv=None):
    ap = argparse.ArgumentParser(prog="cw_common.py", description="msay-design shared library: validate an "
                                 "answers or model file, print the default answers, or run the selftest.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="validate a msay-answers/1 or msay-tokens/1 file")
    v.add_argument("file")
    g = v.add_mutually_exclusive_group()
    g.add_argument("--strict", action="store_true", help="models: also check the house structure (default)")
    g.add_argument("--loose", action="store_true", help="models: only the format and the integrity checks")
    d = sub.add_parser("defaults", help="print the default answers, or a file with its defaults filled in")
    d.add_argument("--fill", metavar="FILE", help="answers file to complete")
    sub.add_parser("selftest", help="run the module selftest")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "selftest":
            ok, detail = selftest()
            print(("PASS " if ok else "FAIL ") + detail)
            return 0 if ok else 1
        if a.cmd == "defaults":
            if a.fill:
                full, used = apply_defaults(load_answers(a.fill))
                sys.stdout.write(dumps_json(full))
                print("defaults used: %s" % (", ".join(used) or "none"), file=sys.stderr)
            else:
                sys.stdout.write(dumps_json(DEFAULT_ANSWERS))
            return 0
        data = load_json(a.file)
        fmt_ = data.get("format") if isinstance(data, dict) else None
        if fmt_ == ANSWERS_FORMAT:
            errs = validate_answers(data)
            warns = answers_warnings(apply_defaults(data)[0]) if not errs else []
        elif fmt_ == MODEL_FORMAT:
            errs, warns = validate_model(data, strict=not a.loose), []
        else:
            raise CwError("%s: unknown format %r (expected %s or %s)" % (a.file, fmt_, ANSWERS_FORMAT, MODEL_FORMAT))
        for e in errs[:30]:
            print("error: " + e)
        for w in warns[:15]:
            print("warning: " + w)
        print("%s: %s, %d error(s), %d warning(s)" % (a.file, fmt_, len(errs), len(warns)))
        return 1 if errs else 0
    except CwError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(_main())
