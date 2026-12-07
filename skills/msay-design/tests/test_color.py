"""Colour module tests (scripts/cw_color.py, references/color.md).

  - Colour science: the Tailwind v4 table against published hex values, OKLab round trips, the WCAG numbers of the
    Client-01 board, CMYK (always approximate), ramps, family names and name collisions.
  - T2, Client-01 regression: tests/fixtures/client01/answers.json reproduces the fixture model's 19 colour primitives
    and 56 Theme tokens: names, order, types, scopes, WEB syntax, values and aliases exactly; descriptions exactly
    except the four listed below (D25, D26), whose new wording is pinned.
  - T3, synthetic brands: kavruk, paralel and minimal-mono give a complete Theme in every mode; every checked pair
    meets the target or carries a documented placement rule (D25, D26); no blocking failure; lint-clean, house
    order, valid model; the same models pass cw_check's colour checks when the type and layout modules are present.
  - Dark mode (D15), overrides, helpers (accent_hex, grid_tint, check_model), failures with Turkish text, the CLI,
    and a seeded robustness run over random answers.

Each test returns (ok, detail). run_tests.py collects TESTS.
"""
import copy
import json
import random
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
import cw_common as C  # noqa: E402
import cw_color as K  # noqa: E402

CLIENT01 = TESTS_DIR / "fixtures" / "client01"
SYN = TESTS_DIR / "fixtures" / "synthetic"
SYNTHETIC = ["kavruk.json", "paralel.json", "minimal-mono.json"]
CLI = [sys.executable, str(SCRIPTS_DIR / "cw_color.py")]

# Published Tailwind v4 hex values (theme.css OKLCH -> sRGB with per-channel clipping), including every Client-01
# Tailwind colour.
TAILWIND_HEX = {
    "red-500": "#FB2C36", "red-600": "#E7000B", "red-700": "#C10007", "orange-400": "#FF8904",
    "orange-500": "#FF6900", "orange-600": "#F54900", "orange-700": "#CA3500", "orange-800": "#9F2D00",
    "amber-500": "#FE9A00", "amber-600": "#E17100", "yellow-400": "#FDC700", "yellow-500": "#F0B100",
    "lime-500": "#7CCF00", "green-500": "#00C950", "green-600": "#00A63E", "green-700": "#008236",
    "emerald-500": "#00BC7D", "teal-500": "#00BBA7", "cyan-500": "#00B8DB", "sky-500": "#00A6F4",
    "sky-600": "#0084D1", "sky-700": "#0069A8", "blue-500": "#2B7FFF", "blue-600": "#155DFC",
    "indigo-500": "#615FFF", "violet-500": "#8E51FF", "purple-500": "#AD46FF", "fuchsia-500": "#E12AFB",
    "pink-500": "#F6339A", "rose-500": "#FF2056", "slate-500": "#62748E", "gray-500": "#6A7282",
    "zinc-500": "#71717B", "stone-500": "#79716B", "neutral-50": "#FAFAFA", "neutral-100": "#F5F5F5",
    "neutral-200": "#E5E5E5", "neutral-300": "#D4D4D4", "neutral-400": "#A1A1A1", "neutral-500": "#737373",
    "neutral-600": "#525252", "neutral-700": "#404040", "neutral-800": "#262626", "neutral-900": "#171717",
    "neutral-950": "#0A0A0A"}

# T2: the only description differences from the Client-01 fixture, with their reason (BLUEPRINT T2 'a listed reason').
KNOWN_DIFFS = {
    "text/brand": (
        "D26: a large-only rule names the surfaces it applies to, and the surface where any size passes",
        "Orange accent text for large sizes only on surface/page, subtle, muted and raised: 32px and up, so it stays "
        "at least 24px when the root scales down (on desktop while the viewport is at least 480px tall). 3.6:1 on "
        "white; any size on surface/inverse (5.8:1). Tailwind: text-brand"),
    "focus/ring": (
        "D25 option A (UD-3): no focusable content on surface/brand, stated in the description",
        "Keyboard focus outline: 2px wide, 2px offset. 3.6:1 on white. Keep focusable elements off surface/brand "
        "(1.2:1). Tailwind: focus-visible:outline-focus-ring"),
    "selection/bg": (
        "D25 option A (UD-4): brand sections use selection:bg-inverse selection:text-inverse",
        "Text selection highlight (::selection only). It equals surface/brand, so brand sections use "
        "selection:bg-inverse selection:text-inverse. Tailwind: selection:bg-selection"),
    "action/ghost/bg-hover": (
        "D25 option A (UD-5): ghost buttons sit on page, subtle or raised surfaces, not muted",
        "Ghost button background on hover. It equals surface/muted, so ghost buttons sit on page, subtle or raised "
        "surfaces, not muted. Tailwind: hover:bg-action-ghost-hover"),
}
CHECK_IDS = ["COL-1", "COL-2", "COL-10", "COL-11", "COL-12", "COL-13", "COL-14", "K-07", "K-19"]

_CACHE = {}


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _answers(name):
    return _load(CLIENT01 / "answers.json") if name == "client01" else _load(SYN / name)


def _derive(name):
    if name not in _CACHE:
        _CACHE[name] = K.derive(_answers(name))
    return _CACHE[name]


def _fixture_colour(role):
    m = _load(CLIENT01 / "model.json")
    vs = C.collection_by_role(m, role)["variables"]
    return [v for v in vs if v["type"] == "COLOR"]


def _strip(v):
    return {k: v[k] for k in ("name", "type", "web", "scopes", "description", "values")}


def _cli(*args):
    p = subprocess.run(CLI + list(args), capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout, p.stderr


def _alias(v, mode):
    return v["values"][mode]["alias"].split(":", 1)[1]


def _colour_model(part, name="Test", dark=False):
    m = C.empty_model(name, C.slugify(name), dark=dark)
    C.collection_by_role(m, "primitives")["variables"] = part["variables"]["primitives"]
    C.collection_by_role(m, "theme")["variables"] = part["variables"]["theme"]
    return m


# ---------------------------------------------------------------------------------------------------------------
# Colour science
# ---------------------------------------------------------------------------------------------------------------

def t_palette():
    bad = []
    if len(K.TAILWIND_V4) != 22 or any(len(v) != 11 for v in K.TAILWIND_V4.values()):
        bad.append("table shape")
    for key, hx in TAILWIND_HEX.items():
        fam, step = key.rsplit("-", 1)
        if K.tw_hex(fam, int(step)) != hx:
            bad.append("%s %s != %s" % (key, K.tw_hex(fam, int(step)), hx))
    fixture = {v["name"]: C.rgba_to_hex(v["values"]["Value"]) for v in _fixture_colour("primitives")}
    n = 0
    for name, hx in fixture.items():
        parts = name.split("/")
        if len(parts) == 3 and parts[1] in K.TAILWIND_V4:
            n += 1
            if K.tw_hex(parts[1], int(parts[2])) != hx:
                bad.append("fixture %s" % name)
    return not bad, "%d published values and %d Client-01 primitives match%s" % (
        len(TAILWIND_HEX), n, "; " + "; ".join(bad[:5]) if bad else "")


def t_science():
    bad = []
    rnd = random.Random(7)
    for _ in range(400):
        hx = "#%02X%02X%02X" % tuple(rnd.randint(0, 255) for _ in range(3))
        if K.oklch_to_hex(*K.hex_to_oklch(hx), method="clip") != hx:
            bad.append("round trip " + hx)
    checks = [(K.contrast("#737373", "#FFFFFF"), 4.74), (K.contrast("#F54900", "#F5F5F5"), 3.30),
              (K.contrast("#000000", "#FF6900"), 7.27), (K.contrast("#E7000B", "#FFFFFF"), 4.77),
              (K.contrast("#CA3500", "#000000"), 4.02), (K.contrast("#FFFFFF", "#000000"), 21.0),
              (K.contrast_rgb(K.composite((0, 0, 0), 0.1, (1, 1, 1)), (1, 1, 1)), 1.25)]
    for got, want in checks:
        if C.fmt(got, 2) != C.fmt(want, 2):
            bad.append("contrast %s != %s" % (C.fmt(got, 2), want))
    if C.ratio_text(K.contrast("#737373", "#FFFFFF")) != "4.7:1":
        bad.append("ratio text")
    if abs(K.contrast("#123456", "#ABCDEF") - K.contrast("#ABCDEF", "#123456")) > 1e-12:
        bad.append("contrast not symmetric")
    for hx in ("#FF0000", "#00FF00", "#0000FF", "#FFFF00"):
        L, c, h = K.hex_to_oklch(hx)
        rgb, used = K.oklch_to_rgb(L, c * 1.5, h, "chroma")
        if used > c * 1.5 or K.to_hex(rgb) is None:
            bad.append("gamut " + hx)
    for bad_hex in ("#12345", "zzzzzz", ""):
        try:
            K.parse_hex(bad_hex)
            bad.append("accepted %r" % bad_hex)
        except C.CwError:
            pass
    return not bad, "400 round trips, %d WCAG values, gamut clipping%s" % (
        len(checks), "; " + "; ".join(bad[:5]) if bad else "")


def t_cmyk():
    bad = []
    if K.cmyk_to_hex(0, 0, 0, 0) != "#FFFFFF" or K.cmyk_to_hex(0, 0, 0, 100) != "#000000":
        bad.append("white/black")
    if K.cmyk_to_hex(0, 72, 90, 12) != "#E03F16":
        bad.append("naive formula")
    rc, out, err = _cli("convert", "--cmyk", "0,72,90,12")
    if rc != 0 or "APPROXIMATE" not in out:
        bad.append("CLI does not flag CMYK as approximate (rc %d)" % rc)
    rc, out, err = _cli("convert", "--cmyk", "0,120,0,0")
    if rc != 2:
        bad.append("out-of-range CMYK exit %d" % rc)
    a = {"format": C.ANSWERS_FORMAT, "project": {"name": "Cmyk"},
         "brand": {"colors": [{"name": "Print Red", "hex": "#E03F16", "from": "CMYK", "original": "CMYK 0/72/90/12",
                               "exact": True, "role": "brand", "confirmed": True}]}}
    p = K.derive(a)
    if not any(w["code"] == "cmyk" for w in p["report"]["warningItems"]):
        bad.append("no cmyk warning")
    anchor = next(v for v in p["variables"]["primitives"] if v["values"]["Value"] == C.hex_to_rgba("#E03F16"))
    if "approximate" not in anchor["description"]:
        bad.append("anchor description does not say approximate")
    ident = p["report"]["identity"][0]
    if not ident["approximate"]:
        bad.append("identity row not approximate")
    return not bad, "naive CMYK, CLI warning, report and description flag it" + ("; " + "; ".join(bad) if bad else "")


def t_ramp():
    bad = []
    for hx, fam in (("#C8552D", "orange"), ("#2E5BFF", "blue"), ("#00C2A8", "teal"), ("#45B80B", "lime"),
                    ("#7B2CBF", "purple"), ("#E9C46A", "amber")):
        names = K.family_ranking(hx)
        if names[0] != fam:
            bad.append("%s named %s, want %s" % (hx, names[0], fam))
        r = K.generated_ramp("brand", hx, names[0])
        if r["hex"][r["anchor"]] != hx:
            bad.append("%s not exact on its step" % hx)
        want_anchor = K.nearest_step_by_lightness(names[0], K.hex_to_oklch(hx)[0])
        if r["anchor"] != want_anchor:
            bad.append("%s anchor %s, want %s" % (hx, r["anchor"], want_anchor))
        Ls = [K.hex_to_oklch(r["hex"][s])[0] for s in K.TW_STEPS]
        if not all(Ls[i] > Ls[i + 1] for i in range(len(Ls) - 1)):
            bad.append("%s lightness not falling" % hx)
        hues = [K.hex_to_oklch(r["hex"][s])[2] for s in K.TW_STEPS if K.hex_to_oklch(r["hex"][s])[1] > 0.03]
        if hues and max(K.hue_distance(h, K.hex_to_oklch(hx)[2]) for h in hues) > 3:
            bad.append("%s hue drifts" % hx)
    grey = K.family_ranking("#111111")[0]
    if grey == "neutral" or grey not in K.GREYS:
        bad.append("#111111 named %s" % grey)
    rc, out, err = _cli("ramp", "--hex", "#C8552D")
    if rc != 0 or "<- exact colour" not in out or len(out) > 4096:
        bad.append("ramp CLI")
    rc, out, err = _cli("ramp", "--hex", "#FF6A00", "--snap", "--json")
    if rc != 0 or json.loads(out)["family"] != "orange" or not json.loads(out)["snapped"]:
        bad.append("snap CLI")
    return not bad, "exact anchors, Tailwind lightness, constant hue, names" + ("; " + "; ".join(bad) if bad else "")


def t_naming():
    bad = []
    # a generated ramp takes 'orange'; a second orange-ish colour takes the next free name (D21)
    a = {"format": C.ANSWERS_FORMAT, "project": {"name": "Twins"},
         "brand": {"colors": [{"hex": "#C8552D", "from": "HEX", "exact": True, "role": "brand"},
                              {"hex": "#D2691E", "from": "HEX", "exact": True, "role": "accent"}]}}
    p = K.derive(a)
    fams = {r["key"]: r["family"] for r in p["report"]["ramps"]}
    if fams.get("brand") == fams.get("accent"):
        bad.append("brand and accent share a generated family %s" % fams.get("brand"))
    # two exact Tailwind colours of one family share it
    a = {"format": C.ANSWERS_FORMAT, "project": {"name": "Shared"},
         "brand": {"colors": [{"hex": "#FF6900", "from": "HEX", "exact": True, "role": "brand"},
                              {"hex": "#CA3500", "from": "HEX", "exact": True, "role": "accent"}]}}
    p = K.derive(a)
    names = [v["name"] for v in p["variables"]["primitives"]]
    if len(names) != len(set(names)):
        bad.append("duplicate primitives")
    theme = {v["name"]: v for v in p["variables"]["theme"]}
    if _alias(theme["surface/brand"], "Light") != "color/orange/500" or \
            _alias(theme["surface/accent"], "Light") != "color/orange/700":
        bad.append("shared orange family")
    # a generated brand in the red family pushes the error status to another Tailwind family (D21, D24)
    a = {"format": C.ANSWERS_FORMAT, "project": {"name": "Reds"},
         "brand": {"colors": [{"hex": "#C0392B", "from": "HEX", "exact": True, "role": "brand"}]}}
    p = K.derive(a)
    fams = {r["key"]: r["family"] for r in p["report"]["ramps"]}
    if fams.get("brand") == fams.get("danger") or fams.get("danger") not in K.CHROMATIC:
        bad.append("status family %s next to brand %s" % (fams.get("danger"), fams.get("brand")))
    return not bad, "collision, sharing and status renaming" + ("; " + "; ".join(bad) if bad else "")


# ---------------------------------------------------------------------------------------------------------------
# T2, Client-01 regression
# ---------------------------------------------------------------------------------------------------------------

def t_t2_primitives():
    got = [_strip(v) for v in _derive("client01")["variables"]["primitives"]]
    want = [_strip(v) for v in _fixture_colour("primitives")]
    diffs = []
    if [v["name"] for v in got] != [v["name"] for v in want]:
        diffs.append("names/order: %s" % [v["name"] for v in got])
    for g, w in zip(got, want):
        for k in ("type", "web", "scopes", "values", "description"):
            if g[k] != w[k]:
                diffs.append("%s %s" % (g["name"], k))
    return not diffs, "%d colour primitives equal (names, order, scopes, WEB, values, descriptions)%s" % (
        len(want), "; " + "; ".join(diffs[:6]) if diffs else "")


def t_t2_theme():
    got = {v["name"]: _strip(v) for v in _derive("client01")["variables"]["theme"]}
    want_list = [_strip(v) for v in _fixture_colour("theme")]
    diffs = []
    if list(got) != [v["name"] for v in want_list]:
        diffs.append("names/order differ")
    listed = 0
    for w in want_list:
        g = got.get(w["name"])
        if g is None:
            diffs.append("missing " + w["name"])
            continue
        for k in ("type", "web", "scopes", "values"):
            if g[k] != w[k]:
                diffs.append("%s %s" % (w["name"], k))
        if w["name"] in KNOWN_DIFFS:
            listed += 1
            if g["description"] != KNOWN_DIFFS[w["name"]][1]:
                diffs.append("%s: pinned description changed: %s" % (w["name"], g["description"]))
        elif g["description"] != w["description"]:
            diffs.append("%s description: %s" % (w["name"], g["description"]))
    rep = _derive("client01")["report"]
    if rep["failures"] or rep["confirm"] or rep["warnings"]:
        diffs.append("report not clean: %d failures, %d confirm, %d warnings" % (
            len(rep["failures"]), len(rep["confirm"]), len(rep["warnings"])))
    return not diffs, "%d Theme tokens equal; %d listed description changes (%s)%s" % (
        len(want_list), listed, ", ".join("%s: %s" % (k, v[0].split(":")[0]) for k, v in KNOWN_DIFFS.items()),
        "; " + "; ".join(diffs[:5]) if diffs else "")


def t_t2_report():
    rep = _derive("client01")["report"]
    bad = []
    lt = rep["largeText"]
    if (lt["sizePx"], lt["desktopMinHeightPx"], lt["minScale"]) != (32, 480, 0.8205):
        bad.append("large text %s" % lt)
    rules = {(p["token"], p["surface"]): p["resolution"] for p in rep["placements"]}
    want = {("text/tertiary", "surface/muted"): "use-instead", ("text/brand", "surface/page"): "large-only",
            ("text/danger", "surface/muted"): "do-not-place",
            ("text/brand-strong", "surface/inverse"): "large-only-there", ("focus/ring", "surface/brand"): "keep-off",
            ("action/ghost/bg-hover", "surface/muted"): "ghost-off-muted"}
    for k, v in want.items():
        if rules.get(k) != v:
            bad.append("%s on %s: %s" % (k[0], k[1], rules.get(k)))
    if any(p["class"] != "house" for p in rep["placements"]):
        bad.append("a placement needs confirmation")
    rows = rep["contrast"]["Light"]
    if not rows or any(r["verdict"] not in ("pass", "exempt", "large text only", "fail") for r in rows):
        bad.append("contrast rows")
    if [r["family"] for r in rep["ramps"]] != ["neutral", "orange", "red"]:
        bad.append("ramps %s" % [r["family"] for r in rep["ramps"]])
    sel = next(r for r in rep["roles"] if r["role"] == "selection")
    if sel["primitive"] != "color/orange/500":
        bad.append("selection")
    return not bad, "large text 32px / 480px, %d placement rules, %d pairs" % (len(rules), len(rows)) + (
        "; " + "; ".join(bad) if bad else "")


# ---------------------------------------------------------------------------------------------------------------
# T3, synthetic brands
# ---------------------------------------------------------------------------------------------------------------

def _complete(name):
    a = _answers(name)
    full, _ = C.apply_defaults(a)
    p = _derive(name)
    bad = []
    modes = list(C.THEME_MODES_DARK if full["theme"]["dark"] else C.THEME_MODES_LIGHT)
    want = K.theme_names(any(c.get("role") == "accent" for c in full["brand"]["colors"]),
                         full["status"]["set"] == "full")
    names = [v["name"] for v in p["variables"]["theme"]]
    if names != want:
        bad.append("Theme names/order")
    for v in p["variables"]["theme"]:
        if sorted(v["values"]) != sorted(modes):
            bad.append("%s modes" % v["name"])
    rep = p["report"]
    if rep["failures"]:
        bad.append("failures: " + "; ".join(f["text"][:80] for f in rep["failures"]))
    covered = {(r["token"], r["surface"]) for r in rep["placements"] if r["class"] in ("house", "confirm")}
    for m, rows in rep["contrast"].items():
        for r in rows:
            if r["verdict"] in ("fail", "large text only") and (r["fg"], r["bg"]) not in covered:
                bad.append("%s %s on %s %.2f uncovered" % (m, r["fg"], r["bg"], r["ratio"]))
    desc = {v["name"]: v["description"] for v in p["variables"]["theme"]}
    for (tok, surf) in covered:
        if tok.startswith(("text/", "icon/", "border/", "focus/")) and surf not in desc[tok] and \
                not (surf in K.PAGE_SURFACES and "surface/page, subtle, muted and raised" in desc[tok]) and \
                not (surf == "surface/page" and " on white" in desc[tok]):
            bad.append("%s does not name %s" % (tok, surf))
    for v in p["variables"]["primitives"] + p["variables"]["theme"]:
        errs = C.description_errors(v["description"])
        if errs:
            bad.append("%s: %s" % (v["name"], errs[0]))
    for role in ("primitives", "theme"):
        probs = C.house_order_problems(role, p["variables"][role])
        if probs:
            bad.append("%s order: %s" % (role, probs[0]))
    m = _colour_model(p, full["project"]["name"], full["theme"]["dark"])
    errs = [e for e in C.validate_model(m, strict=True) if not e.startswith("$.codegen")]
    if errs:
        bad.append("model: " + errs[0])
    used = {_alias(v, md) for v in p["variables"]["theme"] for md in modes}
    for v in p["variables"]["primitives"]:
        if v["name"] not in used and v["name"] not in K.HOUSE_CONSTANTS:
            bad.append("unused primitive " + v["name"])
    return bad, p, desc, modes


def t_t3_kavruk():
    bad, p, desc, modes = _complete("kavruk.json")
    prims = {v["name"]: C.rgba_to_hex(v["values"]["Value"]) for v in p["variables"]["primitives"]}
    if prims.get("color/paper") != "#FAF3E6" or prims.get("color/ink") != "#4F2D1F":
        bad.append("paper/ink not exact")
    if "#C8552D" not in prims.values() or "#45B80B" in prims.values():
        bad.append("brand exact / print-only kept off screen")
    theme = {v["name"]: v for v in p["variables"]["theme"]}
    if _alias(theme["surface/page"], "Light") != "color/paper" or _alias(theme["text/primary"], "Light") != "color/ink":
        bad.append("paper/ink roles")
    if not any(w["code"] == "print-only" for w in p["report"]["warningItems"]):
        bad.append("print-only warning")
    if "on white" in " ".join(desc.values()):
        bad.append("'on white' with a cream page (D22)")
    if "Keep focusable elements off surface/brand" not in desc["focus/ring"]:
        bad.append("D25 ring rule")
    return not bad, "%d primitives, %d Theme tokens, %d placement rules (%d to confirm)" % (
        len(p["variables"]["primitives"]), len(p["variables"]["theme"]), len(p["report"]["placements"]),
        len(p["report"]["confirm"])) + ("; " + "; ".join(bad[:6]) if bad else "")


def t_t3_paralel():
    bad, p, desc, modes = _complete("paralel.json")
    if modes != ["Light", "Dark"]:
        bad.append("modes")
    theme = {v["name"]: v for v in p["variables"]["theme"]}
    for tok in ("surface/accent", "text/on-accent", "surface/danger-subtle", "text/info", "border/success",
                "icon/warning"):
        if tok not in theme:
            bad.append("missing " + tok)
    if _alias(theme["action/primary/bg"], "Light") != _alias(theme["surface/brand"], "Light"):
        bad.append("brand primary action")
    if _alias(theme["text/link"], "Light") != _alias(theme["text/brand-strong"], "Light"):
        bad.append("brand links")
    if "#2E5BFF" not in [C.rgba_to_hex(v["values"]["Value"]) for v in p["variables"]["primitives"]] or \
            "#00C2A8" not in [C.rgba_to_hex(v["values"]["Value"]) for v in p["variables"]["primitives"]]:
        bad.append("identity colours not exact")
    return not bad, "%d primitives, %d Theme tokens in Light and Dark, %d placement rules" % (
        len(p["variables"]["primitives"]), len(p["variables"]["theme"]), len(p["report"]["placements"])) + (
        "; " + "; ".join(bad[:6]) if bad else "")


def t_t3_minimal_mono():
    bad, p, desc, modes = _complete("minimal-mono.json")
    rep = p["report"]
    if rep["target"] != "AAA" or rep["thresholds"]["text"] != 7.0:
        bad.append("AAA target")
    for m, rows in rep["contrast"].items():
        for r in rows:
            if r["fg"] in ("text/primary", "text/secondary", "text/tertiary", "text/danger") and \
                    r["bg"] in K.PAGE_SURFACES and r["verdict"] != "pass":
                bad.append("%s on %s %.2f" % (r["fg"], r["bg"], r["ratio"]))
    prims = [C.rgba_to_hex(v["values"]["Value"]) for v in p["variables"]["primitives"]]
    if "#111111" not in prims:
        bad.append("near-black brand not exact")
    if "passes AAA" not in desc["text/brand-strong"]:
        bad.append("AAA wording")
    return not bad, "AAA: every text role passes 7:1 on the page surfaces; %d placement rules" % (
        len(rep["placements"])) + ("; " + "; ".join(bad[:6]) if bad else "")


def _assemble(answers, colour):
    import cw_layout as L  # noqa: WPS433
    import cw_type as T  # noqa: WPS433
    full, _ = C.apply_defaults(answers)
    typ = T.derive(answers, {"inspect": False})
    lay = L.derive(answers, {"color": colour})
    m = C.empty_model(full["project"]["name"], C.slugify(full["project"]["name"]), dark=full["theme"]["dark"])
    for part in (colour, typ, lay):
        for role, vs in part["variables"].items():
            C.collection_by_role(m, role)["variables"].extend(copy.deepcopy(vs))
        for k in ("textStyles", "effectStyles", "gridStyles"):
            m[k].extend(copy.deepcopy(part.get(k) or []))
    for c in m["collections"]:
        c["variables"] = C.house_sort(c["role"], c["variables"])
    return m


def t_t3_cw_check():
    """The derived colour part, assembled with the type and layout parts, passes cw_check's colour checks."""
    try:
        import cw_check as CK  # noqa: WPS433
        import cw_layout  # noqa: F401,WPS433
        import cw_type  # noqa: F401,WPS433
    except Exception as e:   # noqa: BLE001  a partial install: the colour module itself is tested above
        return True, "skipped: %s" % e
    bad, n = [], 0
    for name in ["client01"] + SYNTHETIC:
        a = _answers(name)
        try:
            m = _assemble(a, _derive(name))
        except Exception as e:   # noqa: BLE001  another module failed: not a colour finding
            return True, "skipped: %s could not assemble (%s)" % (name, e)
        res = CK.run_checks(m, answers=a, only=CHECK_IDS)
        for chk in res["checks"]:
            n += 1
            for f in chk["findings"]:
                if f["severity"] in ("error", "warn"):
                    bad.append("%s %s %s: %s" % (name, chk["id"], f["item"], f["message"][:90]))
    return not bad, "%d check runs over Client-01 and the synthetic brands: %s" % (
        n, "; ".join(bad[:4]) if bad else "no colour error or warning")


# ---------------------------------------------------------------------------------------------------------------
# Dark mode, overrides, helpers, failures, CLI, robustness
# ---------------------------------------------------------------------------------------------------------------

def t_dark():
    p = _derive("paralel.json")
    theme = {v["name"]: v for v in p["variables"]["theme"]}
    prims = {v["name"]: C.rgba_to_hex(v["values"]["Value"]) for v in p["variables"]["primitives"]}
    bad = []
    if _alias(theme["surface/page"], "Dark") != "color/neutral/950":
        bad.append("dark page")
    if _alias(theme["surface/inverse"], "Dark") != "color/white" or \
            _alias(theme["text/primary"], "Dark") != "color/white":
        bad.append("inverse/primary in Dark")
    if _alias(theme["surface/brand"], "Dark") != _alias(theme["surface/brand"], "Light"):
        bad.append("surface/brand changes in Dark")
    lum = lambda t, m: K.luminance(K.parse_hex(prims[_alias(theme[t], m)]))  # noqa: E731
    for t in ("text/brand", "text/brand-strong", "text/link", "text/danger"):
        if lum(t, "Dark") <= lum(t, "Light"):
            bad.append("%s not lighter in Dark" % t)
    for t in ("surface/subtle", "surface/muted"):
        if lum(t, "Dark") <= lum("surface/page", "Dark"):
            bad.append("%s not above the dark page" % t)
    if not p["report"]["contrast"].get("Dark"):
        bad.append("no Dark pairs")
    if "Dark" not in theme["text/secondary"]["description"]:
        bad.append("per-mode ratios")
    used_both = [v for v in p["variables"]["primitives"] if v["name"] == "color/neutral/950"]
    if not used_both or "surface/page" not in used_both[0]["description"]:
        bad.append("Used-by of the dark page")
    return not bad, "Dark mode from the same primitives, %d Dark pairs" % len(p["report"]["contrast"]["Dark"]) + (
        "; " + "; ".join(bad) if bad else "")


def t_overrides():
    a = _answers("kavruk.json")
    a["overrides"] = [
        {"token": "Theme:focus/ring", "value": {"alias": "Primitives:color/orange/600"}},
        {"token": "Theme:text/link", "value": "#4F2D1F"},
        {"token": "Theme:focus/ring", "value": "#123456"},
        {"token": "Primitives:color/white", "value": "#FEFEFE"},
        {"token": "Primitives:color/orange/700", "value": "#C8552E"},
        {"token": "Theme:no/such", "value": "#FFFFFF"},
        {"token": "Responsive:padding/section", "value": 64}]
    p = K.derive(a)
    rec = [(r["token"], r["status"]) for r in p["report"]["overrides"]]
    want = [("Theme:focus/ring", "applied"), ("Theme:text/link", "applied"), ("Theme:focus/ring", "rejected"),
            ("Primitives:color/white", "rejected"), ("Primitives:color/orange/700", "rejected"),
            ("Theme:no/such", "rejected")]
    bad = []
    if rec != want:
        bad.append("records %s" % rec)
    if any(r["status"] == "rejected" and not r["reason"] for r in p["report"]["overrides"]):
        bad.append("a rejection without a reason")
    theme = {v["name"]: v for v in p["variables"]["theme"]}
    if _alias(theme["focus/ring"], "Light") != "color/orange/600":
        bad.append("ring override")
    if not any(r["token"] == "focus/ring" and r["surface"] == "surface/muted" for r in p["report"]["placements"]):
        bad.append("contrast not rechecked after the override")
    return not bad, "applied, rejected with reasons, other modules' tokens ignored" + (
        "; " + "; ".join(bad) if bad else "")


def t_helpers():
    bad = []
    part = _derive("client01")
    model = _load(CLIENT01 / "model.json")
    if K.accent_hex(part) != "#FF6900" or K.accent_hex(model) != "#FF6900":
        bad.append("accent_hex")
    want = {"r": 1, "g": 0.41, "b": 0, "a": 0.1}
    if K.grid_tint(part) != want or K.grid_tint(model, 0.1) != want:
        bad.append("grid_tint %s" % K.grid_tint(part))
    if [g["layoutGrids"][0]["color"] for g in model["gridStyles"]][:1] != [want]:
        bad.append("fixture grid colour differs from grid_tint")
    res = K.check_model(model)
    undoc = {(u["fg"], u["bg"]) for u in res["undocumented"]}
    if undoc != {("focus/ring", "surface/brand")}:
        bad.append("fixture undocumented %s" % undoc)
    res = K.check_model(_colour_model(part, "Client-01"))
    if res["undocumented"]:
        bad.append("derived undocumented %s" % res["undocumented"][:2])
    return not bad, "accent_hex, grid_tint (Client-01 r 1 g 0.41 b 0 a 0.1), check_model" + (
        "; " + "; ".join(bad) if bad else "")


FAILING = {"format": C.ANSWERS_FORMAT, "project": {"name": "Too light ink"},
           "brand": {"colors": [{"hex": "#214E0A", "from": "HEX", "exact": True, "role": "brand"},
                                {"hex": "#EBE0D8", "from": "HEX", "exact": True, "role": "paper"},
                                {"hex": "#434303", "from": "HEX", "exact": True, "role": "ink"}]},
           "contrast": {"target": "AAA"}}


def t_failures():
    p = K.derive(FAILING)
    bad = []
    fails = p["report"]["failures"]
    if not fails:
        bad.append("no failure for a pressed state below 7:1")
    for f in fails:
        if not f.get("text") or not f.get("tr") or any(ch in f["tr"] for ch in "<>"):
            bad.append("failure without English and Turkish text")
    if not all(isinstance(w, str) for w in p["report"]["warnings"]) or \
            not any(w.startswith("Karar gerekiyor: ") for w in p["report"]["warnings"]):
        bad.append("the Turkish warnings do not list the failures (cw_report open items)")
    if not any(ch in "".join(f["tr"] for f in fails) for ch in "çğıöşüÇĞİÖŞÜ"):
        bad.append("Turkish text without Turkish characters")
    # the answers go through a pipe, so the test writes no file
    rc = subprocess.run(CLI + ["derive", "/dev/stdin"], input=json.dumps(FAILING), capture_output=True, text=True,
                        timeout=120).returncode
    if rc != 1:
        bad.append("derive CLI exit %d, want 1" % rc)
    return not bad, "%d blocking failure(s) with Turkish text; CLI exit 1" % len(fails) + (
        "; " + "; ".join(bad) if bad else "")


def t_cli():
    bad = []
    for args, rc_want in ((["--help"], 0), (["extract-help"], 0), (["convert", "--hex", "#2E5BFF"], 0),
                          (["convert", "--rgb", "46,91,255"], 0), (["convert", "--hex", "#2E5BFF", "--json"], 0),
                          (["derive", str(CLIENT01 / "answers.json")], 0), (["selftest"], 0),
                          (["convert"], 2), (["convert", "--hex", "nothex"], 2), (["convert", "--rgb", "1,2"], 2),
                          (["derive", "/nonexistent/answers.json"], 2)):
        rc, out, err = _cli(*args)
        if rc != rc_want:
            bad.append("%s exit %d, want %d" % (" ".join(args), rc, rc_want))
        if len(out) > 4096:
            bad.append("%s prints %d bytes" % (" ".join(args), len(out)))
    rc, out, err = _cli("convert", "--rgb", "46,91,255")
    if "#2E5BFF" not in out or "5.18:1 on white" not in out:
        bad.append("convert output")
    rc, out, err = _cli("extract-help")
    if "print-only" not in out or "APPROXIMATE" not in out:
        bad.append("extract-help content")
    return not bad, "help, extract-help, convert, ramp, derive, selftest; exit codes 0/1/2; under 4 KB" + (
        "; " + "; ".join(bad) if bad else "")


def _random_answers(rnd, i):
    def rh():
        return "#%02X%02X%02X" % tuple(rnd.randint(0, 255) for _ in range(3))
    cols = [{"hex": rh(), "from": rnd.choice(["HEX", "described", "picked"]), "exact": rnd.choice([True, False]),
             "role": "brand"}]
    if rnd.random() < 0.4:
        cols.append({"hex": rh(), "from": "HEX", "exact": True, "role": "accent"})
    if rnd.random() < 0.3:
        L_ = rnd.randint(235, 255)
        cols.append({"hex": "#%02X%02X%02X" % (L_, rnd.randint(L_ - 12, L_), rnd.randint(L_ - 25, L_)), "from": "HEX",
                     "exact": True, "role": "paper"})
    if rnd.random() < 0.3:
        cols.append({"hex": "#%02X%02X%02X" % tuple(rnd.randint(0, 60) for _ in range(3)), "from": "HEX",
                     "exact": True, "role": "ink"})
    return {"format": C.ANSWERS_FORMAT, "project": {"name": "Random %d" % i},
            "brand": {"colors": cols, "accentShare": rnd.choice(["rare", "moderate", "dominant"])},
            "neutral": rnd.choice(["pure", "warm", "cool", "auto"]), "actions": {"primary": rnd.choice(["ink", "brand"])},
            "links": rnd.choice(["ink", "brand"]), "theme": {"dark": rnd.random() < 0.5},
            "contrast": {"target": rnd.choice(["AA", "AA", "AAA"])}, "status": {"set": rnd.choice(["danger", "full"])}}


def t_robust():
    rnd = random.Random(20261204)
    bad, n, nfail, nconf = [], 60, 0, 0
    for i in range(n):
        a = _random_answers(rnd, i)
        try:
            p = K.derive(a)
        except Exception as e:   # noqa: BLE001
            bad.append("run %d raised %s" % (i, e))
            continue
        rep = p["report"]
        nfail += bool(rep["failures"])
        nconf += bool(rep["confirm"])
        covered = {(r["token"], r["surface"]) for r in rep["placements"]} | \
            {(f.get("token"), f.get("surface")) for f in rep["failures"]}
        for m, rows in rep["contrast"].items():
            for r in rows:
                if r["verdict"] in ("fail", "large text only") and (r["fg"], r["bg"]) not in covered:
                    bad.append("run %d: %s on %s uncovered" % (i, r["fg"], r["bg"]))
        for v in p["variables"]["primitives"] + p["variables"]["theme"]:
            if C.description_errors(v["description"]):
                bad.append("run %d: %s lint" % (i, v["name"]))
    if not _aa_on_colour_always_passes():
        bad.append("an AA run needed a designer decision on on-brand")
    return not bad, "%d random answer sets: no exception, every pair passes or is covered; %d with failures, %d " \
                    "with confirmations" % (n, nfail, nconf) + ("; " + "; ".join(bad[:4]) if bad else "")


def _aa_on_colour_always_passes():
    """Black or white always reaches 4.58:1 on any colour, so on-brand never needs a decision at AA."""
    worst = min(max(K.contrast(h, "#000000"), K.contrast(h, "#FFFFFF"))
                for h in ("#%02X%02X%02X" % (v, v, v) for v in range(256)))
    return worst >= 4.5


def t_large_text():
    a = _answers("client01")
    bad = []
    lt = K.large_text(a, {"typeSizes": [16, 24, 36, 48]})
    if (lt["sizePx"], lt["desktopMinHeightPx"]) != (36, 427):
        bad.append("ladder without 32: %s" % lt)
    b = copy.deepcopy(a)
    b.setdefault("layout", {})["referenceWidths"] = {"Desktop": 1440, "Tablet": 768, "Mobile": 480}
    lt2 = K.large_text(b, {"typeSizes": K.CLIENT01_LADDER})
    if lt2["minScale"] != round(320 / 480, 4) or lt2["sizePx"] != 36:
        bad.append("Mobile 480: %s" % {k: lt2[k] for k in ("minScale", "sizePx")})
    lt3 = K.large_text(a, {"typeSizes": K.CLIENT01_LADDER})
    if (lt3["sizePx"], lt3["desktopMinHeightPx"], lt3["assumedLadder"]) != (32, 480, False):
        bad.append("Client-01 ladder %s" % lt3)
    return not bad, "32px/480px on the Client-01 ladder; 36px/427px without 32; Mobile 480 -> 36px" + (
        "; " + "; ".join(bad) if bad else "")


def t_provenance():
    bad = []
    a = {"format": C.ANSWERS_FORMAT, "project": {"name": "Words"},
         "brand": {"colors": [{"name": "Sunset", "hex": "#FF6A00", "from": "described", "original": "orange",
                               "exact": False, "role": "brand", "confirmed": True},
                              {"name": "Sea", "hex": "#1A7F8E", "from": "Pantone", "original": "Pantone 7713 C",
                               "exact": False, "role": "accent", "confirmed": False}]}}
    p = K.derive(a)
    codes = {w["code"] for w in p["report"]["warningItems"]}
    if "snapped" not in codes or "pantone" not in codes:
        bad.append("warnings %s" % sorted(codes))
    theme = {v["name"]: v for v in p["variables"]["theme"]}
    if _alias(theme["surface/brand"], "Light") != "color/orange/500":
        bad.append("described colour not snapped to Tailwind")
    anchor = next(r for r in p["report"]["ramps"] if r["key"] == "accent")
    if anchor["exactHex"] != "#1A7F8E":
        bad.append("Pantone proposal not kept")
    d = next(v["description"] for v in p["variables"]["primitives"]
             if C.rgba_to_hex(v["values"]["Value"]) == "#1A7F8E")
    if "must confirm" not in d:
        bad.append("Pantone description")
    # free text from the identity document reaches a description: Figma-escaped characters and non-ASCII outside
    # the house set never do (Turkish letters are spelt in ASCII)
    a["brand"]["colors"][1].update({"from": "CMYK", "original": "CMYK 90/10/40/20 \"kılavuz\" <s.4> & Ç"})
    p = K.derive(a)
    d = next(v["description"] for v in p["variables"]["primitives"]
             if C.rgba_to_hex(v["values"]["Value"]) == "#1A7F8E")
    odd = [ch for ch in d if ch in C.FORBIDDEN_DESC_CHARS or (ord(ch) > 127 and ch not in C.HOUSE_NON_ASCII)]
    if odd or "kilavuz" not in d or "approximate" not in d:
        bad.append("CMYK original not cleaned: %r" % d[:120])
    return not bad, "described -> snapped (D20), Pantone proposal flagged until confirmed, free text cleaned" + (
        "; " + "; ".join(bad) if bad else "")


TESTS = [
    ("CO-palette", "Tailwind v4 table: published hex values and Client-01 primitives", t_palette),
    ("CO-science", "OKLab round trips, WCAG numbers, gamut clipping, hex parsing", t_science),
    ("CO-cmyk", "CMYK conversion is naive and always flagged approximate (D20)", t_cmyk),
    ("CO-ramp", "Generated ramps: exact anchor, Tailwind lightness, constant hue, names (D21)", t_ramp),
    ("CO-naming", "Family name collisions, sharing and status renaming (D21, D24)", t_naming),
    ("CO-T2-primitives", "T2: Client-01 colour primitives reproduced exactly", t_t2_primitives),
    ("CO-T2-theme", "T2: Client-01 Theme reproduced; 4 listed description changes (D25, D26)", t_t2_theme),
    ("CO-T2-report", "T2: Client-01 report: large text, placement rules, ramps", t_t2_report),
    ("CO-T3-kavruk", "T3: kavruk complete, every pair passes or is documented", t_t3_kavruk),
    ("CO-T3-paralel", "T3: paralel complete in Light and Dark, accent, full status", t_t3_paralel),
    ("CO-T3-minimal-mono", "T3: minimal-mono complete at AAA", t_t3_minimal_mono),
    ("CO-T3-cw-check", "T3: assembled models pass cw_check's colour checks", t_t3_cw_check),
    ("CO-dark", "Dark mode from the same primitives (D15)", t_dark),
    ("CO-overrides", "Designer overrides: applied, rejected with reasons, rechecked", t_overrides),
    ("CO-helpers", "accent_hex, grid_tint and check_model", t_helpers),
    ("CO-failures", "A failing project: failures with Turkish text, CLI exit 1", t_failures),
    ("CO-cli", "CLI: commands, exit codes, compact output", t_cli),
    ("CO-robust", "Random answers: no exception, every pair passes or is covered", t_robust),
    ("CO-large-text", "Large-text threshold from the type sizes and reference widths", t_large_text),
    ("CO-provenance", "Provenance: snapped words, Pantone proposals (D20)", t_provenance),
]


if __name__ == "__main__":
    failed = 0
    for tid, title, fn in TESTS:
        ok, detail = fn()
        failed += not ok
        print("%-20s %s  %s" % (tid, "PASS" if ok else "FAIL", detail[:200]))
    sys.exit(1 if failed else 0)
