"""Layout module tests (scripts/cw_layout.py, references/layout.md).

  - Client-01 regression: tests/fixtures/client01/answers.json reproduces the fixture model's layout primitives,
    Responsive layout variables, Component variables, effect styles and Grid/Responsive. The only differences are
    listed here: the exclusions (D6, D13), the D14 additions and eight description edits (D13, D14, D19).
  - The synthetic answers give complete, valid, lint-clean output in house order.
  - CSS: the Client-01 model with its layout replaced by derived parts generates without issues, and its CSS differs
    from expected.css only by the excluded tokens and the icon stroke.
  - The accessibility numbers of the layout extraction (Appendix A, 2.19 and 3).
  - Options (tone defaults, densities, corners, controls, icon libraries), overrides, the grid tint interface, CLI.

Each test returns (ok, detail). run_tests.py collects TESTS.
"""
import copy
import difflib
import json
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
import cw_common as C  # noqa: E402
import cw_layout as L  # noqa: E402
import cw_tailwind as T  # noqa: E402

CLIENT01 = TESTS_DIR / "fixtures" / "client01"
SYN = TESTS_DIR / "fixtures" / "synthetic"
SYNTHETIC = ["kavruk.json", "paralel.json", "minimal-mono.json"]
ROLES = ("primitives", "responsive", "component")
P = "Primitives"

# Which fixture variables belong to the layout module (None = the whole collection).
LAYOUT_GROUPS = {"primitives": ("spacing", "radius", "border-width", "breakpoint"),
                 "responsive": ("scale", "grid", "col-span", "max-width", "padding", "gap", "layout"),
                 "component": None}
# In the fixture, not derived for new projects (D6, D13).
EXCLUDED = {"primitives": set(), "responsive": {"layout/header-height"},
            "component": {"tag/height", "tag/padding-x", "tag/gap", "indicator/size/sm", "indicator/size/md",
                          "hotspot/size", "hotspot/halo"}}
# Derived, not in the fixture (D14: Client-01's raw 1.5px icon stroke becomes a token).
ADDED = {"primitives": {"border-width/1-5"}, "responsive": set(), "component": {"icon/stroke-width"}}
# The only descriptions that differ from Client-01: (fixture text, replacement) turns the fixture into the derived text.
DESC_EDITS = {
    ("responsive", "scale/unit"): ("formula of board 07", "formula of the theme CSS"),              # D19, no boards
    ("responsive", "scale/reference-width"): ("formula of board 07", "formula of the theme CSS"),
    ("responsive", "scale/min-width"): ("formula of board 07", "formula of the theme CSS"),
    ("responsive", "scale/max-width"): ("formula of board 07", "formula of the theme CSS"),
    ("component", "control/height/sm"): (", small icon buttons and the hotspot label",            # D13, no hotspot
                                         " and small icon buttons"),
    ("component", "media/radius"): ("media and 3D stage frames",                                  # D13, generic
                                    "media frames: images, video and embeds"),
    ("component", "focus-ring/offset"): (", as the board 06 samples do; the UI kit ring layers still use a raw "
                                         "offset", ""),                                           # D19, no boards
    ("component", "icon/size/md"): ("inside controls. Tailwind", "inside controls. Icons: custom outline icons "
                                    "drawn for this project on a 24px grid. Tailwind"),          # D14
}
VAR_KEYS = ["name", "type", "web", "scopes", "description", "values"]

_cache = {}


def _client01_model():
    if "model" not in _cache:
        _cache["model"] = C.load_model(CLIENT01 / "model.json", validate=False)
    return _cache["model"]


def _client01_part():
    if "part" not in _cache:
        _cache["part"] = L.derive(C.load_json(CLIENT01 / "answers.json"))
    return _cache["part"]


def _coll(model, role):
    return next(c for c in model["collections"] if c["role"] == role)["variables"]


def _in_layout(role, name):
    groups = LAYOUT_GROUPS[role]
    return groups is None or name.split("/")[0] in groups


def _by_name(part, role):
    return {v["name"]: v for v in part["variables"][role]}


def _val(part, role, name, mode="Value"):
    x = _by_name(part, role)[name]["values"][mode]
    return x["alias"] if C.is_alias(x) else x


def _model_with(part, base=None, codegen=None):
    """A model: the Client-01 fixture (colour and type kept) with its layout replaced by `part`."""
    m = copy.deepcopy(base or _client01_model())
    for c in m["collections"]:
        r = c["role"]
        keep = [v for v in c["variables"] if r not in ROLES or not _in_layout(r, v["name"])]
        c["variables"] = C.house_sort(r, keep + copy.deepcopy(part["variables"].get(r, [])))
    m["effectStyles"] = copy.deepcopy(part["effectStyles"])
    m["gridStyles"] = copy.deepcopy(part["gridStyles"])
    if codegen is not None:
        m["codegen"] = codegen
    return m


def _standalone_model(part, name="Test"):
    """The part alone in an empty model, plus the colour primitive the shadows bind (cw_color makes it, D27)."""
    m = C.empty_model(name, C.slugify(name))
    for role in ROLES:
        next(c for c in m["collections"] if c["role"] == role)["variables"] = copy.deepcopy(part["variables"][role])
    prims = next(c for c in m["collections"] if c["role"] == "primitives")["variables"]
    prims.insert(0, {"name": "color/black-alpha/10", "type": "COLOR", "web": C.web_syntax("primitives",
                     "color/black-alpha/10"), "scopes": ["EFFECT_COLOR"], "description": "Stub for the test.",
                     "values": {"Value": C.hex_to_rgba("#000000", 0.1)}})
    m["effectStyles"], m["gridStyles"] = copy.deepcopy(part["effectStyles"]), copy.deepcopy(part["gridStyles"])
    return m


def _lint(part):
    out = []
    for role in ROLES:
        for v in part["variables"][role]:
            out += ["%s: %s" % (v["name"], m) for _, m in C.lint_description(v["description"])]
    for kind, key in (("effect-style", "effectStyles"), ("grid-style", "gridStyles")):
        for s in part[key]:
            out += ["%s: %s" % (s["name"], m) for _, m in C.lint_description(s["description"], kind)]
    return out


def _scale_problems(part):
    """Every spacing alias is one of the 15 values (D5); no value is 2 or 6."""
    out = []
    for role in ("responsive", "component"):
        for v in part["variables"][role]:
            for mode, x in v["values"].items():
                if C.is_alias(x) and x["alias"].startswith("Primitives:spacing/"):
                    px = C.segment_px(x["alias"].rsplit("/", 1)[1])
                    if px not in C.SPACING_SCALE:
                        out.append("%s %s -> %s" % (v["name"], mode, x["alias"]))
    names = [v["name"] for v in part["variables"]["primitives"]]
    out += [n for n in names if n in ("spacing/2", "spacing/6", "radius/2", "radius/6")]
    return out


def _answers(**kw):
    a = {"format": C.ANSWERS_FORMAT, "project": {"name": "Layout Test"}}
    a.update(kw)
    return a


# ---------------------------------------------------------------------------------------------------------------
# Client-01 regression
# ---------------------------------------------------------------------------------------------------------------

def t_client01_variables():
    model, part = _client01_model(), _client01_part()
    probs, n = [], 0
    for role in ROLES:
        fx = {v["name"]: v for v in _coll(model, role) if _in_layout(role, v["name"])}
        dv = _by_name(part, role)
        if set(fx) - set(dv) != EXCLUDED[role]:
            probs.append("%s missing %s" % (role, sorted(set(fx) - set(dv) - EXCLUDED[role])[:4]))
        if set(dv) - set(fx) != ADDED[role]:
            probs.append("%s extra %s" % (role, sorted(set(dv) - set(fx) - ADDED[role])[:4]))
        for name in sorted(set(fx) & set(dv)):
            a, b = fx[name], dv[name]
            if list(b) != VAR_KEYS:
                probs.append("%s keys %s" % (name, list(b)))
            for k in ("type", "web", "scopes", "values"):
                n += 1
                if a[k] != b[k]:
                    probs.append("%s %s: got %s, want %s" % (name, k, json.dumps(b[k])[:60], json.dumps(a[k])[:60]))
            want = a["description"]
            edit = DESC_EDITS.get((role, name))
            if edit:
                if edit[0] not in want:
                    probs.append("%s: the fixture text no longer holds %r" % (name, edit[0][:40]))
                want = want.replace(edit[0], edit[1])
            n += 1
            if b["description"] != want:
                i = next((j for j, (x, y) in enumerate(zip(b["description"], want)) if x != y),
                         min(len(b["description"]), len(want)))
                probs.append("%s description at %d: %r" % (name, i, b["description"][max(0, i - 20):i + 40]))
    edited = sum(1 for (r, nm) in DESC_EDITS if nm in _by_name(part, r))
    return not probs, "; ".join(probs[:5]) or "%d field checks; %d excluded, %d added, %d edited descriptions" % (
        n, sum(map(len, EXCLUDED.values())), sum(map(len, ADDED.values())), edited)


def t_client01_additions():
    part = _client01_part()
    p, c = _by_name(part, "primitives"), _by_name(part, "component")
    probs = []
    bw = p.get("border-width/1-5")
    if not bw or bw["values"] != {"Value": 1.5} or bw["scopes"] != [] or bw["web"] != "1.5px":
        probs.append("border-width/1-5: %s" % json.dumps(bw)[:120])
    sw = c.get("icon/stroke-width")
    if not sw or sw["values"] != {"Value": C.alias(P, "border-width/1-5")} or sw["scopes"] != ["STROKE_FLOAT"]:
        probs.append("icon/stroke-width: %s" % json.dumps(sw)[:120])
    elif not sw["description"].endswith("Tailwind: stroke-(length:--icon-stroke-width)") or \
            "non-scaling-stroke" not in sw["description"]:
        probs.append("icon/stroke-width description: %s" % sw["description"][:100])
    if [x for x in L.EXCLUDED["component"] if x in c] or "layout/header-height" in _by_name(part, "responsive"):
        probs.append("an excluded token was derived")
    if set(L.EXCLUDED["component"]) != EXCLUDED["component"] or set(L.EXCLUDED["responsive"]) != \
            EXCLUDED["responsive"]:
        probs.append("cw_layout.EXCLUDED differs from the test's list")
    return not probs, "; ".join(probs) or "border-width/1-5 and icon/stroke-width (D14); exclusions listed"


def t_client01_styles():
    model, part = _client01_model(), _client01_part()
    probs = []
    fe = [{k: v for k, v in s.items() if k != "id"} for s in model["effectStyles"]]
    if fe != part["effectStyles"]:
        probs.append("effect styles differ: %s" % json.dumps(part["effectStyles"])[:160])
    fg = {s["name"]: s for s in model["gridStyles"]}
    dg = {s["name"]: s for s in part["gridStyles"]}
    if set(dg) != {"Grid/Responsive"} or set(fg) - set(dg) != set(L.EXCLUDED["gridStyles"]):
        probs.append("grid styles: derived %s, fixture %s" % (sorted(dg), sorted(fg)))
    else:
        a = copy.deepcopy(fg["Grid/Responsive"])
        b = copy.deepcopy(dg["Grid/Responsive"])
        a.pop("id", None)
        bound = b["layoutGrids"][0].pop("boundColor", None)        # a record only (D27), never written to Figma
        if bound not in (None, "Primitives:color/orange/500"):
            probs.append("grid boundColor %s" % bound)
        if a != b:                                                 # colour included: r 1, g 0.41, b 0, a 0.1
            probs.append("Grid/Responsive differs: %s" % json.dumps(b)[:200])
    return not probs, "; ".join(probs) or "Shadow/SM and Shadow/LG equal; Grid/Responsive equal, colour included " \
        "(tint from %s)" % part["report"]["gridTint"]["source"]


def t_house_order():
    probs = []
    parts = [("client01", _client01_part())] + [(f, L.derive(C.load_json(SYN / f))) for f in SYNTHETIC]
    for label, part in parts:
        for role in ROLES:
            probs += ["%s %s: %s" % (label, role, x) for x in C.house_order_problems(role, part["variables"][role])]
    return not probs, "; ".join(probs[:3]) or "%d parts in house order" % len(parts)


# ---------------------------------------------------------------------------------------------------------------
# Synthetic answers
# ---------------------------------------------------------------------------------------------------------------

SYN_EXPECT = {
    "kavruk.json": {
        "options": {"corner": ("soft", "answer"), "control": ("rounded", "answer"), "density": ("balanced", "answer")},
        "values": {("component", "card/radius"): "Primitives:radius/12",
                   ("component", "control/radius"): "Primitives:radius/8",
                   ("component", "icon/stroke-width"): "Primitives:border-width/1-5",
                   ("responsive", "grid/margin"): "Primitives:spacing/48"},
        "absent": [("primitives", "radius/full")],
    },
    "paralel.json": {
        "options": {"corner": ("sharp", "answer"), "control": ("square", "answer"), "density": ("compact", "answer")},
        "values": {("component", "card/radius"): "Primitives:radius/0",
                   ("component", "control/radius"): "Primitives:radius/0",
                   ("component", "control/height/lg"): "Primitives:spacing/40",
                   ("component", "icon/stroke-width"): "Primitives:border-width/2",
                   ("responsive", "grid/margin"): "Primitives:spacing/24",
                   ("responsive", "grid/gutter"): "Primitives:spacing/24",
                   ("responsive", "grid/column-width"): 94},
        "absent": [("primitives", "border-width/1-5"), ("primitives", "radius/full")],
    },
    "minimal-mono.json": {
        "options": {"corner": ("round", "tone:minimal"), "control": ("pill", "answer"),
                    "density": ("balanced", "tone:minimal")},
        "values": {("component", "control/radius"): "Primitives:radius/full",
                   ("component", "card/radius"): "Primitives:radius/24",
                   ("component", "icon/stroke-width"): "Primitives:border-width/1-5"},
        "absent": [],
    },
}


def t_synthetic():
    probs, counts = [], []
    for f in SYNTHETIC:
        part = L.derive(C.load_json(SYN / f))
        exp = SYN_EXPECT[f]
        errs = C.validate_model(_standalone_model(part), strict=True)
        probs += ["%s model: %s" % (f, e) for e in errs[:2]]
        probs += ["%s lint: %s" % (f, e) for e in _lint(part)[:2]]
        probs += ["%s scale: %s" % (f, e) for e in _scale_problems(part)[:2]]
        if part["report"]["warnings"]:
            probs.append("%s warnings: %s" % (f, part["report"]["warnings"][0]))
        o = part["report"]["options"]
        for k, (v, src) in exp["options"].items():
            if (o[k]["value"], o[k]["source"]) != (v, src):
                probs.append("%s %s: %s (%s)" % (f, k, o[k]["value"], o[k]["source"]))
        for (role, name), want in exp["values"].items():
            got = _val(part, role, name, "Desktop" if role == "responsive" else "Value")
            if got != want:
                probs.append("%s %s: %s, want %s" % (f, name, got, want))
        for role, name in exp["absent"]:
            if name in _by_name(part, role):
                probs.append("%s: unexpected %s" % (f, name))
        bound = part["gridStyles"][0]["layoutGrids"][0].get("boundColor")
        colour = L._colour_module()
        if colour is not None:
            prims = {v["name"] for v in colour.derive(C.load_json(SYN / f))["variables"]["primitives"]}
            if not bound or C.parse_ref(bound)[1] not in prims:
                probs.append("%s grid boundColor %s is not a colour primitive" % (f, bound))
        if [len(part["variables"][r]) for r in ("responsive", "component")] != [61, 24]:
            probs.append("%s counts %s" % (f, [len(part["variables"][r]) for r in ROLES]))
        counts.append("%s %d/%d/%d" % (f.split(".")[0], *[len(part["variables"][r]) for r in ROLES]))
    return not probs, "; ".join(probs[:5]) or "valid (strict), lint-clean, on the scale: " + ", ".join(counts)


# ---------------------------------------------------------------------------------------------------------------
# CSS generation (cw_tailwind) from derived parts
# ---------------------------------------------------------------------------------------------------------------

_CSS_REMOVED = re.compile(r"^\s*$|--layout-header-height|--tag-|--indicator-|--hotspot-|"
                          r"/\* (Responsive / layout|Component / (tag|indicator|hotspot)) \*/")


def t_css():
    probs = []
    m = _model_with(_client01_part())
    errs = C.validate_model(m, strict=True)
    if errs:
        probs.append("Client-01 model: %s" % errs[:2])
    r = T.generate(m, allow_unverified=True)
    if r["report"]["issueCount"] or r["report"]["mismatches"]:
        probs.append("Client-01: issues %s, mismatches %d" % (r["report"]["issues"][:2], r["report"]["mismatches"]))
    want = (CLIENT01 / "expected.css").read_text(encoding="utf-8").split("\n")
    diff = [x for x in difflib.unified_diff(want, r["css"].split("\n"), lineterm="", n=0)
            if not x.startswith(("@@", "---", "+++"))]
    added = [x[1:] for x in diff if x.startswith("+")]
    removed = [x[1:] for x in diff if x.startswith("-")]
    if added != ["  --icon-stroke-width: 1.5px;"]:
        probs.append("Client-01 CSS added %s" % added[:3])
    odd = [x for x in removed if not _CSS_REMOVED.search(x)]
    if odd:
        probs.append("Client-01 CSS removed %s" % odd[:3])
    checks = [r["report"]["checks"]]
    for f in SYNTHETIC:
        a = C.load_json(SYN / f)
        part = L.derive(a)
        m = _model_with(part, codegen=C.house_codegen(C.slugify(a["project"]["name"])))
        errs = C.validate_model(m, strict=True)
        r = T.generate(m, allow_unverified=True)
        if errs or r["report"]["issueCount"] or r["report"]["mismatches"]:
            probs.append("%s: model %s, issues %s" % (f, errs[:1], r["report"]["issues"][:2]))
        checks.append(r["report"]["checks"])
    return not probs, "; ".join(probs[:4]) or "0 issues, 0 mismatches (checks %s); Client-01 CSS = expected.css minus " \
        "the %d excluded lines, plus --icon-stroke-width" % ("/".join(map(str, checks)), len(removed))


# ---------------------------------------------------------------------------------------------------------------
# Accessibility numbers (layout extraction Appendix A, 2.19, 3)
# ---------------------------------------------------------------------------------------------------------------

ROOT_TABLE = {320: (13.13, 0.82), 360: (14.77, 0.92), 390: (16, 1.0), 430: (17.64, 1.1), 480: (19.69, 1.23),
              768: (16, 1.0), 834: (17.38, 1.09), 960: (20, 1.25), 1200: (13.33, 0.83), 1280: (14.22, 0.89),
              1366: (15.18, 0.95), 1440: (16, 1.0), 1536: (17.07, 1.07), 1728: (19.2, 1.2), 1920: (21.33, 1.33),
              2560: (28.44, 1.78), 3840: (42.67, 2.67), 5120: (56.89, 3.56)}
ZOOM_200 = {1280: 2.769, 1440: 2.462, 1920: 1.875, 2560: 1.0, 3840: 1.0, 5120: 1.0, 6000: 1.172}
SCROLLBAR = {320: [5.11, 5.79], 390: [4.19, 4.75], 480: [3.4, 3.86], 768: [2.13, 2.41], 960: [1.7, 1.93],
             1200: [1.34, 1.52], 1440: [1.12, 1.26]}


def t_a11y():
    a = _client01_part()["report"]
    x = a["a11y"]
    probs = []
    rows = {r["from"]: r for r in a["rootTable"]}
    for w, (root, scale) in ROOT_TABLE.items():
        if w not in rows or (rows[w]["rootPx"], rows[w]["scale"]) != (root, scale):
            probs.append("root at %d: %s" % (w, rows.get(w)))
    if (rows[480]["to"], rows[960]["to"]) != (767, 1199):
        probs.append("capped ranges")
    zoom = {r["viewport"]: r["factor"] for r in x["zoom"]["rows"] if r["zoom"] == 200}
    if zoom != ZOOM_200:
        probs.append("zoom %s" % zoom)
    if x["zoom"]["unchangedAt200"] != (2400, 5120):
        probs.append("unchanged at 200%%: %s" % (x["zoom"]["unchangedAt200"],))
    sb = {r["viewport"]: r["lossPercent"] for r in x["scrollbar"]}
    for w, want in SCROLLBAR.items():
        if sb.get(w) != want:
            probs.append("scrollbar %d: %s" % (w, sb.get(w)))
    lt = x["largeText"]
    if (lt["minScale"], lt["regularPx"], lt["figmaPx"], lt["desktopMinHeightPx"]) != (0.8205, 29.25, 32, 480):
        probs.append("large text %s" % lt)
    if (x["lowHeight"]["rootUnderSmallestBandRootBelowHeightPx"], x["lowHeight"]["floor"]) != (525, None):
        probs.append("low height %s" % x["lowHeight"])
    f12 = next(f for f in x["smallTextFloor"] if f["sizePx"] == 12)
    if (f12["rootBelowPx"], f12["bands"]["Mobile"]["belowWidth"], f12["bands"]["Tablet"]["belowWidth"],
            f12["bands"]["Desktop"]["belowWidth"], f12["bands"]["Desktop"]["belowHeight"]) != (14.67, 358, None,
                                                                                               1320, 587):
        probs.append("12px floor %s" % f12)
    edges = [(e["at"], e["rootBelowPx"], e["rootAtPx"]) for e in a["bandEdges"]]
    if edges != [(768, 19.69, 16), (1200, 20, 13.33)]:
        probs.append("band edges %s" % edges)
    bnds = L.bands()
    s40, s56 = L.target_sentence(40, bnds), L.target_sentence(56, bnds)
    if "from 429px wide on mobile, from 845px wide on tablet, and from 1584px wide and 704px tall on desktop" \
            not in s40 or "32.8px at 320px wide, 40px at 768px wide and 33.3px at 1200px wide" not in s40:
        probs.append("40px sentence: %s" % s40[60:200])
    if "always on mobile and tablet, and on desktop while the viewport is at least 503px tall" not in s56:
        probs.append("56px sentence: %s" % s56[60:200])
    lines = x["linesTr"]
    if len(lines) < 9 or not all(isinstance(s, str) and s.endswith(".") for s in lines) or \
            not any("ı" in s or "ş" in s for s in lines):
        probs.append("Turkish lines")
    return not probs, "; ".join(probs[:4]) or "root table, zoom, scrollbar, large text 32px/480px, 525px, " \
        "12px floor 358/1320/587, targets 40/48/56px and %d Turkish lines match" % len(lines)


# ---------------------------------------------------------------------------------------------------------------
# Options
# ---------------------------------------------------------------------------------------------------------------

def t_tone_defaults():
    probs = []
    for tone, want in L.TONE_DEFAULTS.items():
        part = L.derive(_answers(direction={"tone": tone}))
        o = part["report"]["options"]
        for k, v in want.items():
            if (o[k]["value"], o[k]["source"]) != (v, "tone:" + tone):
                probs.append("%s %s: %s (%s)" % (tone, k, o[k]["value"], o[k]["source"]))
        given = L.derive(_answers(direction={"tone": tone}, shape={"corner": "round", "control": "pill"},
                                  density="balanced"))["report"]["options"]
        if any(given[k]["source"] != "answer" for k in ("corner", "control", "density")):
            probs.append("%s: answered fields not kept" % tone)
    # the context can name the defaults when the caller only has completed answers
    full, _ = C.apply_defaults(_answers(direction={"tone": "editorial"}))
    o = L.derive(full, {"defaultsUsed": ["shape", "density"]})["report"]["options"]
    if (o["corner"]["value"], o["density"]["value"]) != ("sharp", "airy"):
        probs.append("context defaultsUsed ignored")
    if L.TONE_DEFAULTS["minimal"] != {"corner": "round", "control": "pill", "density": "balanced"}:
        probs.append("minimal is not the Client-01 anchor")
    return not probs, "; ".join(probs[:4]) or "%d tones fill only unanswered fields; anchor = minimal" % len(
        L.TONE_DEFAULTS)


def t_densities():
    probs = []
    bal = L.DENSITIES["balanced"]
    if bal["grid/margin"] != C.PAGE_MARGINS or L.GRID_GUTTERS != {"Desktop": 24, "Tablet": 24, "Mobile": 16}:
        probs.append("balanced margins or the gutters are not Client-01's (D6)")
    for name, d in L.DENSITIES.items():
        for k, v in d.items():
            vals = list(v.values()) if isinstance(v, dict) else [v]
            ref = list(bal[k].values()) if isinstance(bal[k], dict) else [bal[k]]
            for x, y in zip(vals, ref):
                steps = abs(C.SPACING_SCALE.index(x) - C.SPACING_SCALE.index(y)) if x in C.SPACING_SCALE else None
                if steps is None or x in (2, 6):
                    probs.append("%s %s %s off the scale" % (name, k, x))
                elif k != "grid/margin" and steps > 1:      # margins are bound by grid exactness instead
                    probs.append("%s %s %s is %d steps from %s" % (name, k, x, steps, y))
        for k in ("padding/section-y", "padding/section-y-sm", "grid/margin"):
            v = d[k]
            if not v["Desktop"] >= v["Tablet"] >= v["Mobile"]:
                probs.append("%s %s grows towards Mobile" % (name, k))
        h = [d["control/height/" + s] for s in ("sm", "md", "lg")]
        if h != sorted(set(h)):
            probs.append("%s control heights %s" % (name, h))
        geo = L.grid_geometry(C.REFERENCE_WIDTHS, d["grid/margin"], L.GRID_GUTTERS, C.GRID_COLUMNS)
        bad = ["%s/%d" % (m, n) for m in L.MODES for n in range(1, 13) if not L._half_exact(L.span_px(geo, m, n))]
        if bad:
            probs.append("%s inexact spans %s" % (name, bad[:3]))
        part = L.derive(_answers(density=name))
        if [_val(part, "responsive", "grid/gutter", m) for m in L.MODES] != [
                "Primitives:spacing/24", "Primitives:spacing/24", "Primitives:spacing/16"]:
            probs.append("%s moved the gutters (D6)" % name)
        if part["report"]["warnings"] or _scale_problems(part) or _lint(part):
            probs.append("%s: %s" % (name, (part["report"]["warnings"] + _scale_problems(part) + _lint(part))[:1]))
    # an answered page margin that differs from 48/32/16 wins over density; the default value does not
    own = L.derive(_answers(density="airy", layout={"pageMargin": {"Desktop": 24, "Tablet": 24, "Mobile": 16}}))
    if own["report"]["options"]["pageMargin"] != {"source": "answer", "values": {"Desktop": 24, "Tablet": 24,
                                                                                 "Mobile": 16}}:
        probs.append("answered margins: %s" % own["report"]["options"]["pageMargin"])
    # 48/32/16 is the placeholder for "not answered": the answers validation refuses it (so it is never written), and
    # cw_layout.parameters itself reads it as no answer; a partial answer keeps the density's margin elsewhere
    try:
        L.derive(_answers(density="airy", layout={"pageMargin": dict(C.PAGE_MARGINS)}))
        probs.append("the placeholder margins 48/32/16 were accepted in answers.json")
    except C.CwError as e:
        if "placeholder" not in str(e):
            probs.append("placeholder margins refused for another reason: %s" % str(e)[:80])

    def prm(**layout):
        full, used = C.apply_defaults(_answers(density="airy", **({"layout": layout} if layout else {})))
        opts, _ = L.resolve_options(full, used)
        got = L.parameters(full, opts, L.collect_overrides(full)[0], used)
        return got["marginSource"], got["margin"]
    airy = dict(L.DENSITIES["airy"]["grid/margin"])
    if prm() != ("density", airy) or prm(pageMargin=dict(C.PAGE_MARGINS)) != ("density", airy):
        probs.append("no margin answer (or the placeholder) did not keep the density's margins: %s" % (prm(),))
    if prm(pageMargin={"Mobile": 24}) != ("answer", dict(airy, Mobile=24)):
        probs.append("a partial margin answer: %s" % (prm(pageMargin={"Mobile": 24}),))
    if "pageMargin" in C.DEFAULT_ANSWERS["layout"] or "pageMargin" in C.apply_defaults(_answers())[0]["layout"]:
        probs.append("the defaults still write layout.pageMargin")
    return not probs, "; ".join(probs[:4]) or "3 densities on the 15-value scale, one step from balanced, gutters " \
        "fixed (D6), margins 24/48/120 on Desktop keep rem-exact grids at 1440/768/390"


def t_shapes():
    probs = []
    for corner, radii in L.CORNERS.items():
        for control, cr in L.CONTROLS.items():
            part = L.derive(_answers(shape={"corner": corner, "control": control}))
            c, p = _by_name(part, "component"), _by_name(part, "primitives")
            used = {c[k]["values"]["Value"]["alias"].split(":")[1] for k in list(radii) + ["control/radius"]}
            have = {n for n in p if n.startswith("radius/")}
            if used != have:
                probs.append("%s/%s radius primitives %s, used %s" % (corner, control, sorted(have), sorted(used)))
            for k, v in radii.items():
                if c[k]["values"]["Value"]["alias"] != C.alias(P, "radius/%d" % v)["alias"]:
                    probs.append("%s %s" % (corner, k))
            want = "radius/full" if cr == L.FULL else "radius/%d" % cr
            if c["control/radius"]["values"]["Value"]["alias"] != "Primitives:" + want:
                probs.append("%s control/radius" % control)
            if c["control/radius"]["scopes"] != ["CORNER_RADIUS"]:
                probs.append("control/radius scopes")
    return not probs, "; ".join(probs[:4]) or "9 corner x control pairs: radii as tabled, primitives only for " \
        "the steps in use"


def t_icon_libraries():
    probs, n = [], 0
    for key, lib in L.ICON_LIBRARIES.items():
        styles = lib["styles"] or {"outline": None}
        for style, stroke in styles.items():
            sw = 1.5 if key == "custom" else None
            stroke = sw if key == "custom" else stroke
            part = L.derive(_answers(icons={"library": key, "style": style, "strokeWidth": sw}))
            n += 1
            c, p = _by_name(part, "component"), _by_name(part, "primitives")
            sizes = [C.segment_px(c["icon/size/" + s]["values"]["Value"]["alias"].rsplit("/", 1)[1])
                     for s in ("sm", "md", "lg")]
            if sizes != list(lib["sizes"]) or any(x not in C.SPACING_SCALE for x in sizes):
                probs.append("%s sizes %s" % (key, sizes))
            widths = sorted(C.segment_px(nm.split("/")[1]) for nm in p if nm.startswith("border-width/"))
            want = sorted({1, 2} | ({stroke} if stroke else set()))
            if widths != want:
                probs.append("%s %s border widths %s, want %s" % (key, style, widths, want))
            if bool(stroke) != ("icon/stroke-width" in c):
                probs.append("%s %s stroke token" % (key, style))
            md = c["icon/size/md"]["description"]
            if key != "custom" and (lib["packages"][0] not in md or lib["licence"] not in md):
                probs.append("%s: library line missing in icon/size/md" % key)
            if part["report"]["warnings"] or _lint(part):
                probs.append("%s %s: %s" % (key, style, (part["report"]["warnings"] + _lint(part))[:1]))
    # an answered stroke wins only for adjustable libraries; Heroicons stays 1.5 with a warning
    part = L.derive(_answers(icons={"library": "lucide", "style": None, "strokeWidth": 1.5}))
    if _val(part, "component", "icon/stroke-width") != "Primitives:border-width/1-5":
        probs.append("lucide 1.5 not kept")
    part = L.derive(_answers(icons={"library": "heroicons", "style": "outline", "strokeWidth": 2}))
    if _val(part, "component", "icon/stroke-width") != "Primitives:border-width/1-5" or \
            not part["report"]["warnings"]:
        probs.append("heroicons 2 not refused")
    part = L.derive(_answers(icons={"library": "custom", "style": "outline", "strokeWidth": None}))
    if "icon/stroke-width" in _by_name(part, "component") or not part["report"]["warnings"]:
        probs.append("custom outline without stroke: no warning")
    return not probs, "; ".join(probs[:4]) or "%d library styles: sizes, strokes, border widths and the library " \
        "line as tabled" % n


def _interview_icon_rows():
    """(library, style, strokeWidth) for every row of the icon question in references/interview.md 8.1."""
    rows = []
    text = (SKILL_DIR / "references" / "interview.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        m = re.match(r"^\|[^|]+\|[^|]+\| `([a-z-]+)` \| (`[a-z]+`|ask) \| ([0-9.]+|null|ask) \|$", line)
        if m:
            rows.append(m.groups())
    return rows


def t_icon_libraries_model():
    """Every icon library the interview offers runs through cw_model with the checks: no decision (a check error
    would make cw_model exit 1 and leave the designer stuck with that library)."""
    import cw_model as M
    rows = _interview_icon_rows()
    probs = []
    if len(rows) < 7:
        probs.append("interview.md 8.1 lists %d icon rows, want 7" % len(rows))
    keys = {r[0] for r in rows}
    if keys != set(L.ICON_LIBRARIES):
        probs.append("interview rows %s differ from cw_layout.ICON_LIBRARIES" % sorted(keys ^ set(L.ICON_LIBRARIES)))
    base = json.loads((SYN / "kavruk.json").read_text(encoding="utf-8"))
    for lib, style, sw in rows:
        a = copy.deepcopy(base)
        st = "outline" if style == "ask" else style.strip("`")
        a["icons"] = {"library": lib, "style": st,
                      "strokeWidth": None if sw == "null" else (1.5 if sw == "ask" else float(sw))}
        res = M.build(a, base_dir=SYN, checks=True)
        if res["decisions"]:
            probs.append("%s %s: %s" % (lib, st, res["decisions"][0].get("text")))
        comp = {v["name"]: v for v in C.collection_by_role(res["model"], "component")["variables"]}
        want = ["WIDTH_HEIGHT", "FONT_SIZE"] if L.ICON_LIBRARIES[lib]["font"] else ["WIDTH_HEIGHT"]
        if comp["icon/size/md"]["scopes"] != want:
            probs.append("%s icon/size/md scopes %s, want %s" % (lib, comp["icon/size/md"]["scopes"], want))
    return not probs, "; ".join(probs[:3]) or "%d interview icon options derive with every check passing" % len(rows)


# ---------------------------------------------------------------------------------------------------------------
# Overrides and the grid tint interface
# ---------------------------------------------------------------------------------------------------------------

def t_overrides():
    probs = []
    ovr = [{"token": "Responsive:grid/margin", "mode": "Desktop", "value": 24, "note": "wider content"},
           {"token": "Component:control/height/lg", "value": {"alias": "Primitives:spacing/56"}},
           {"token": "Component:card/radius", "value": "full"},
           {"token": "Component:control/gap", "value": 6},
           {"token": "Responsive:scale/unit", "value": 20},
           {"token": "Theme:surface/page", "value": "#FFFFFF"}]
    part = L.derive(_answers(overrides=ovr))
    rec = {(r["token"], r["status"]) for r in part["report"]["overrides"]}
    want = {("Responsive:grid/margin", "applied"), ("Component:control/height/lg", "applied"),
            ("Component:card/radius", "applied"), ("Component:control/gap", "rejected"),
            ("Responsive:scale/unit", "rejected")}
    if rec != want:
        probs.append("records %s" % sorted(rec))
    if [_val(part, "responsive", "grid/margin", m) for m in L.MODES] != [
            "Primitives:spacing/24", "Primitives:spacing/32", "Primitives:spacing/16"]:
        probs.append("grid/margin")
    if _val(part, "responsive", "grid/container", "Desktop") != 1392 or \
            _val(part, "responsive", "grid/column-width", "Desktop") != 94:
        probs.append("grid maths after the override")
    if _val(part, "component", "control/height/lg") != "Primitives:spacing/56" or \
            _val(part, "component", "card/radius") != "Primitives:radius/full":
        probs.append("component overrides")
    if len([w for w in part["report"]["warnings"] if w.startswith("override")]) != 2:
        probs.append("rejections not warned: %s" % part["report"]["warnings"][:2])
    if "Grid/Responsive" not in part["gridStyles"][0]["name"] or "margin 24px" not in \
            part["gridStyles"][0]["description"]:
        probs.append("grid style ignores the override")
    inexact = L.derive(_answers(overrides=[{"token": "Responsive:grid/margin", "mode": "Desktop", "value": 64}]))
    if not any(w.startswith("grid:") for w in inexact["report"]["warnings"]):
        probs.append("no warning for 87.33px columns")
    return not probs, "; ".join(probs[:4]) or "3 applied, 2 rejected with reasons, colour overrides left alone; " \
        "inexact grids warned"


def _colour_part(hexv, step):
    return {"variables": {
        "primitives": [{"name": step, "type": "COLOR", "values": {"Value": C.hex_to_rgba(hexv)}}],
        "theme": [{"name": "surface/brand", "type": "COLOR", "values": {"Light": C.alias(P, step)}}]}, "report": {}}


def t_grid_tint():
    probs = []
    ans = C.load_json(CLIENT01 / "answers.json")

    def tint(ctx):
        part = L.derive(ans, ctx)
        g = part["gridStyles"][0]["layoutGrids"][0]
        t = part["report"]["gridTint"]
        return t["hex"], g.get("boundColor"), t["source"], g["color"] == L._tint_rgba(t["hex"]), \
            part["report"]["warnings"]

    want = {"hex": ("#123456", None, "context.color", True, []),
            "dict": ("#FF6900", "Primitives:color/orange/500", "context.color", True, []),
            "part": ("#2E5BFF", "Primitives:color/blue/600", "context.color", True, [])}
    got = {"hex": tint({"color": "#123456"}),
           "dict": tint({"color": {"hex": "#FF6900", "primitive": "Primitives:color/orange/500"}}),
           "part": tint({"color": _colour_part("#2E5BFF", "color/blue/600")})}
    probs += ["%s: %s" % (k, got[k]) for k in want if got[k] != want[k]]
    if L._tint_rgba("#FF6900") != {"r": 1, "g": 0.41, "b": 0, "a": 0.1}:
        probs.append("2-decimal channels: %s" % L._tint_rgba("#FF6900"))
    fake = types.ModuleType("cw_color")
    fake.derive = lambda answers, context=None: _colour_part("#3355FF", "color/blue/500")
    saved = sys.modules.get("cw_color")
    sys.modules["cw_color"] = fake
    try:
        if tint(None) != ("#3355FF", "Primitives:color/blue/500", "cw_color.derive", True, []):
            probs.append("cw_color.derive not used: %s" % (tint(None),))

        def boom(answers, context=None):
            raise C.CwError("no colours")
        fake.derive = boom
        t = tint(None)
        if t[:4] != ("#FF6900", None, "answers.brand.colors (brand)", True) or len(t[4]) != 1:
            probs.append("a failing cw_color must fall back to the answers with a warning: %s" % (t,))
    finally:
        if saved is None:
            sys.modules.pop("cw_color", None)
        else:
            sys.modules["cw_color"] = saved
    try:
        L.derive(ans, {"color": "orange"})
        probs.append("a bad context colour was accepted")
    except C.CwError:
        pass
    return not probs, "; ".join(probs[:4]) or "context hex, dict and colour part; cw_color.derive; answers " \
        "fallback with a warning; 2-decimal channels (D27)"


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

def _cli(args):
    p = subprocess.run([sys.executable, str(SCRIPTS_DIR / "cw_layout.py")] + args, capture_output=True, text=True,
                       timeout=120)
    return p.returncode, p.stdout, p.stderr


def t_cli():
    probs = []
    code, out, _ = _cli(["--help"])
    if code != 0 or "derive" not in out:
        probs.append("--help")
    for sub in ("derive", "options", "selftest"):
        if _cli([sub, "--help"])[0] != 0:
            probs.append(sub + " --help")
    code, out, _ = _cli(["derive", str(CLIENT01 / "answers.json")])
    if code != 0 or len(out.encode("utf-8")) >= 4096 or "grid tint: #FF6900" not in out:
        probs.append("derive exit %d, %d bytes" % (code, len(out)))
    code, out, _ = _cli(["options"])
    if code != 0 or len(out.encode("utf-8")) >= 4096:
        probs.append("options exit %d, %d bytes" % (code, len(out)))
    with tempfile.TemporaryDirectory() as d:
        dst = Path(d) / "layout.json"
        code, out, _ = _cli(["derive", str(SYN / "paralel.json"), "--color", "#2E5BFF", "--out", str(dst)])
        if code != 0 or not dst.exists():
            probs.append("--out exit %d" % code)
        elif C.load_json(dst) != json.loads(json.dumps(L.derive(C.load_json(SYN / "paralel.json"),
                                                                {"color": "#2E5BFF"}))):
            probs.append("--out content")
        bad = Path(d) / "bad.json"
        bad.write_text(json.dumps({"format": "msay-answers/1", "density": "loose"}))
        code, _, err = _cli(["derive", str(bad)])
        if code == 0 or not err:
            probs.append("invalid answers accepted (exit %d)" % code)
    code, _, _ = _cli(["derive", str(SYN / "missing.json")])
    if code == 0:
        probs.append("missing file exit 0")
    return not probs, "; ".join(probs) or "help, derive, --out, options and errors behave; output under 4 KB"


TESTS = [
    ("LAY-client01-vars", "Client-01 layout variables reproduce the fixture (listed differences only)", t_client01_variables),
    ("LAY-client01-add", "Client-01 additions (D14) and exclusions (D6, D13)", t_client01_additions),
    ("LAY-client01-styles", "Client-01 effect styles and Grid/Responsive", t_client01_styles),
    ("LAY-order", "derived variables are in house order", t_house_order),
    ("LAY-synthetic", "synthetic answers give complete, valid output", t_synthetic),
    ("LAY-css", "CSS from derived layout parts", t_css),
    ("LAY-a11y", "root scaling accessibility numbers", t_a11y),
    ("LAY-tone", "tone defaults fill only unanswered fields", t_tone_defaults),
    ("LAY-density", "densities move by whole steps of the 15-value scale", t_densities),
    ("LAY-shape", "corner and control radii", t_shapes),
    ("LAY-icons", "icon libraries: sizes, stroke and border widths", t_icon_libraries),
    ("LAY-icons-model", "every interview icon library passes cw_model with checks", t_icon_libraries_model),
    ("LAY-overrides", "layout overrides applied or rejected", t_overrides),
    ("LAY-tint", "grid tint interface (D27)", t_grid_tint),
    ("LAY-cli", "cw_layout.py CLI", t_cli),
]


if __name__ == "__main__":
    bad = 0
    for tid, title, fn in TESTS:
        ok, detail = fn()
        bad += not ok
        print("%s %-14s %s" % ("PASS" if ok else "FAIL", tid, detail))
    sys.exit(1 if bad else 0)
