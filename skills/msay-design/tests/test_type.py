#!/usr/bin/env python3
"""Typography tests for scripts/cw_type.py (ids TY-*), run by tests/run_tests.py.

TY-01 Client-01 regression: derive(answers, CLIENT01_CONTEXT) equals the fixture's type tokens and 21 styles exactly
TY-02 Client-01 under the house policy: only the listed descriptions differ, each for a listed reason
TY-03..05 synthetic brands (Kavruk with a stand-in, Paralel, Minimal Mono): complete, valid systems
TY-06..07 the font reader on synthetic bytes (TTF, OTF, TTC, WOFF; WOFF2 refused) and on local system fonts
TY-08..11 stand-ins, weights, overrides, the small-text floor and the large-text threshold
TY-12 the CLI; TY-13..14 the CSS round trip and the synthetic models through cw_tailwind
TY-15 description lint, scopes, WEB syntax and house order; TY-16 the Figma font probe; TY-17 report data
"""
import copy
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import cw_common as C  # noqa: E402
import cw_tailwind as TW  # noqa: E402
import cw_type as T  # noqa: E402

CLIENT01 = TESTS_DIR / "fixtures" / "client01"
SYN = TESTS_DIR / "fixtures" / "synthetic"
CLI = SCRIPTS_DIR / "cw_type.py"
BRANDS = ["client01", "kavruk", "paralel", "minimal-mono"]
FLOOR_14 = "In code it never renders below 11px: max(0.875rem, 11px)."

# Description differences between the house policy and Client-01's own file, with the rule behind each (TY-02).
HOUSE_DIFFS = {
    ("primitives", "font-family/sans"): "D9 optical-sizing sentence",
    ("responsive", "font-family/overline"): "P-12 project words dropped",
    ("responsive", "font-size/body/sm"): "D30 floor on 14px",
    ("responsive", "font-size/label/md"): "D30 floor on 14px",
    ("responsive", "font-size/overline/md"): "D30 floor on 14px",
    ("responsive", "font-size/mono/md"): "D30 floor on 14px",
    ("style", "Body/SM"): "D30 floor on 14px",
    ("style", "Label/MD"): "D30 floor on 14px",
    ("style", "Overline/MD"): "D30 floor on 14px; P-12 project words dropped",
    ("style", "Mono/MD"): "D30 floor on 14px",
}

_cache = {}


def _answers(name):
    return C.load_json(CLIENT01 / "answers.json" if name == "client01" else SYN / ("%s.json" % name))


def _part(name, client01_context=False):
    key = (name, client01_context)
    if key not in _cache:
        _cache[key] = T.derive(_answers(name), copy.deepcopy(T.CLIENT01_CONTEXT) if client01_context else None)
    return _cache[key]


def _fixture():
    if "model" not in _cache:
        _cache["model"] = C.load_model(CLIENT01 / "model.json", validate=False)
    return _cache["model"]


def _type_vars(model, role):
    groups = T.PRIMITIVE_GROUPS if role == "primitives" else T.ROLE_GROUPS
    return [v for v in C.collection_by_role(model, role)["variables"] if v["name"].split("/")[0] in groups]


def _by_name(items):
    return {x["name"]: x for x in items}


def _diff_client01(part):
    """[(kind, name, field)] where a part differs from the Client-01 fixture: ids are ignored, and text styles are
    compared on the fixture's own keys (the part adds paragraphSpacing 0 and leadingTrim NONE, F-20)."""
    out = []
    for role in ("primitives", "responsive"):
        F, P = _by_name(_type_vars(_fixture(), role)), _by_name(part["variables"][role])
        out += [(role, n, "missing" if n in F else "extra") for n in sorted(set(F) ^ set(P))]
        for n in sorted(set(F) & set(P)):
            out += [(role, n, k) for k in sorted((set(F[n]) | set(P[n])) - {"id"}) if F[n].get(k) != P[n].get(k)]
    FS, PS = _by_name(_fixture()["textStyles"]), _by_name(part["textStyles"])
    out += [("style", n, "missing" if n in FS else "extra") for n in sorted(set(FS) ^ set(PS))]
    for n in sorted(set(FS) & set(PS)):
        out += [("style", n, k) for k in sorted(set(FS[n]) - {"id"}) if FS[n][k] != PS[n].get(k)]
    return out


def _swap_in_place(part):
    """The fixture model with every type variable and text style replaced by the part's, in the fixture's order."""
    m = copy.deepcopy(_fixture())
    for role in ("primitives", "responsive"):
        coll = C.collection_by_role(m, role)
        mine = _by_name(part["variables"][role])
        for i, v in enumerate(coll["variables"]):
            if v["name"] in mine:
                nv = copy.deepcopy(mine.pop(v["name"]))
                nv["id"] = v.get("id")
                coll["variables"][i] = nv
        if mine:
            raise AssertionError("not in the fixture: %s" % sorted(mine)[:3])
    mine = _by_name(part["textStyles"])
    for i, s in enumerate(m["textStyles"]):
        ns = copy.deepcopy(mine[s["name"]])
        ns["id"] = s.get("id")
        m["textStyles"][i] = ns
    return m


def _swap_whole(part):
    """The fixture model with its type tokens, styles, fonts and type codegen replaced wholesale by a part (any
    brand): the type groups go where Client-01's were; the floor and optical sizing follow the part's report."""
    m = copy.deepcopy(_fixture())
    for role in ("primitives", "responsive"):
        coll = C.collection_by_role(m, role)
        groups = T.PRIMITIVE_GROUPS if role == "primitives" else T.ROLE_GROUPS
        at = next(i for i, v in enumerate(coll["variables"]) if v["name"].split("/")[0] in groups)
        rest = [v for v in coll["variables"] if v["name"].split("/")[0] not in groups]
        coll["variables"] = rest[:at] + copy.deepcopy(part["variables"][role]) + rest[at:]
    m["textStyles"] = copy.deepcopy(part["textStyles"])
    m["fonts"] = copy.deepcopy(part["report"]["modelFonts"])
    m["codegen"]["smallTextFloor"] = part["report"]["floor"]["policy"]
    m["codegen"]["base"]["fontOpticalSizing"] = "none" if part["report"]["opticalSizing"]["cssNone"] else None
    return m


def _with(answers, **changes):
    """A deep copy of answers with dotted-path changes: _with(a, **{"direction.tone": "warm"})."""
    a = copy.deepcopy(answers)
    for path, value in changes.items():
        cur = a
        keys = path.split(".")
        for k in keys[:-1]:
            cur = cur.setdefault(k, {})
        cur[keys[-1]] = value
    return a


def _one_family(**fam):
    base = {"family": "Duo Sans", "class": "sans", "source": "figma", "availableInFigma": True, "webLicense": "yes"}
    base.update(fam)
    return {"format": C.ANSWERS_FORMAT, "project": {"name": "Duo"}, "fonts": {"families": [base]}}


def _cli(*args, cwd=None):
    r = subprocess.run([sys.executable, str(CLI)] + [str(a) for a in args], capture_output=True, text=True,
                       timeout=120, cwd=cwd)
    return r.returncode, r.stdout, r.stderr


def _ttc(fonts):
    """A TrueType collection from sfnt byte strings; table offsets are rebased to the start of the file."""
    pos = 12 + 4 * len(fonts)
    blobs, offsets = [], []
    for raw in fonts:
        b = bytearray(raw)
        for i in range(struct.unpack_from(">H", b, 4)[0]):
            rec = 12 + 16 * i
            struct.pack_into(">I", b, rec + 8, struct.unpack_from(">I", b, rec + 8)[0] + pos)
        offsets.append(pos)
        blobs.append(bytes(b))
        pos += len(b)
    return (b"ttcf" + struct.pack(">HHI", 1, 0, len(fonts)) + b"".join(struct.pack(">I", o) for o in offsets)
            + b"".join(blobs))


# ---------------------------------------------------------------------------------------------------------------
# TY-01, TY-02: Client-01 regression
# ---------------------------------------------------------------------------------------------------------------

def t_client01_exact():
    part = _part("client01", client01_context=True)
    d = _diff_client01(part)
    if d:
        return False, "%d differences, first %s" % (len(d), d[:3])
    rep = part["report"]
    fx, mine = _fixture()["fonts"], rep["modelFonts"]
    if [f["family"] for f in fx] != [f["family"] for f in mine]:
        return False, "model.fonts families %s" % [f["family"] for f in mine]
    for a, b in zip(fx, mine):
        bad = [k for k in a if a[k] != b.get(k)]
        if bad:
            return False, "model.fonts %s differs in %s" % (a["family"], bad)
    if rep["counts"] != {"primitives": 45, "responsive": 54, "textStyles": 21}:
        return False, "counts %s" % rep["counts"]
    if not rep["checks"]["ok"]:
        return False, "checks: %s" % rep["checks"]["problems"][:2]
    if not rep["options"]["anchor"] or rep["options"]["displayScale"] != "high":
        return False, "options %s" % rep["options"]
    names = [s["name"] for s in part["textStyles"]]
    if names != [s["name"] for s in _fixture()["textStyles"]] or names != T.STYLE_NAMES:
        return False, "text style order"
    return True, "45 primitives, 54 Responsive tokens, 21 styles and model.fonts equal the fixture (ids aside)"


def t_client01_house():
    part = _part("client01")
    d = _diff_client01(part)
    fields = {k for _, _, k in d}
    got = {(kind, n) for kind, n, _ in d}
    if fields != {"description"} or got != set(HOUSE_DIFFS):
        return False, "fields %s; unexpected %s; missing %s" % (sorted(fields), sorted(got - set(HOUSE_DIFFS))[:3],
                                                                 sorted(set(HOUSE_DIFFS) - got)[:3])
    P, R, S = _by_name(part["variables"]["primitives"]), _by_name(part["variables"]["responsive"]), \
        _by_name(part["textStyles"])
    FR, FS = _by_name(_type_vars(_fixture(), "responsive")), _by_name(_fixture()["textStyles"])
    for n in ("body/sm", "label/md", "overline/md", "mono/md"):
        want = FR["font-size/" + n]["description"].replace(" Tailwind: ", " %s Tailwind: " % FLOOR_14)
        if R["font-size/" + n]["description"] != want:
            return False, "font-size/%s: %s" % (n, R["font-size/" + n]["description"])
    for n in ("Body/SM", "Label/MD", "Mono/MD"):
        if S[n]["description"] != FS[n]["description"] + " " + FLOOR_14:
            return False, "%s: %s" % (n, S[n]["description"])
    ov = S["Overline/MD"]["description"]
    if not ov.startswith("Eyebrow above titles. Uppercase.") or not ov.endswith(FLOOR_14) or "project mark" in ov:
        return False, "Overline/MD: %s" % ov
    if R["font-family/overline"]["description"] != FR["font-family/overline"]["description"].replace(
            "Eyebrows, the project mark, tags", "Eyebrows, tags"):
        return False, "font-family/overline: %s" % R["font-family/overline"]["description"]
    sans = P["font-family/sans"]["description"]
    if "optical-size axis (opsz 6 to 144); the theme CSS sets font-optical-sizing: none on body" not in sans:
        return False, "font-family/sans: %s" % sans
    if not part["report"]["opticalSizing"]["cssNone"] or part["report"]["floor"]["policy"] != C.HOUSE_SMALL_TEXT_FLOOR:
        return False, "house policy not applied"
    return True, "10 descriptions differ, each for a listed reason (D30 floor x8, D9 opsz, P-12 x2)"


# ---------------------------------------------------------------------------------------------------------------
# TY-03..05: synthetic brands
# ---------------------------------------------------------------------------------------------------------------

def t_kavruk():
    part = _part("kavruk")
    rep = part["report"]
    if not rep["checks"]["ok"]:
        return False, "checks: %s" % rep["checks"]["problems"][:2]
    P, R, S = _by_name(part["variables"]["primitives"]), _by_name(part["variables"]["responsive"]), \
        _by_name(part["textStyles"])
    if sum(1 for s in part["textStyles"] if all(b.startswith("Responsive:") for b in s["bound"].values())) != 19:
        return False, "not every style is bound to Responsive tokens (19 styles: Kavruk names no monospace family)"
    for n, s in S.items():
        want = "Fraunces" if n.split("/")[0] in ("Display", "Heading") else "Hanken Grotesk"
        if s["fontFamily"] != want:
            return False, "%s fontFamily %s" % (n, s["fontFamily"])
    body = R["font-family/body"]["description"]
    if "Kavruk Sans" not in body or "Hanken Grotesk" not in body:
        return False, "font-family/body: %s" % body
    sans = P["font-family/sans"]
    if sans["values"] != {"Value": "Hanken Grotesk"} or sans["css"].get("family") != "Kavruk Sans":
        return False, "font-family/sans %s %s" % (sans["values"], sans.get("css"))
    stack = TW.font_stack_plain("Hanken Grotesk", sans["css"]["fallback"], "Kavruk Sans")
    if "CSS: %s." % stack not in sans["description"] or "stands in for Kavruk Sans" not in sans["description"] \
            or "probe the fonts again" not in sans["description"]:
        return False, "font-family/sans: %s" % sans["description"]
    holders = [v["name"] for coll in part["variables"].values() for v in coll
               if v["type"] == "STRING" and "Hanken Grotesk" in [x for x in v["values"].values() if isinstance(x, str)]]
    if holders != ["font-family/sans"]:
        return False, "the stand-in must live in one STRING value, found %s" % holders
    if rep["weights"]["roles"] != {"display": 600, "heading": 500, "body": 400, "label": 500, "overline": 500}:
        return False, "weights %s" % rep["weights"]["roles"]
    if S["Display/XL"]["letterSpacing"]["value"] != -2 or S["Body/XL"]["letterSpacing"]["value"] != 0:
        return False, "tracking %s" % rep["tracking"]["assignment"]
    mono_left = [n for n in R if n.split("/")[1] == "mono"] + [n for n in S if n.startswith("Mono/")] + \
        [r for r in rep["roles"] if r == "mono"]
    if mono_left or "technical data" in P["font-family/sans"]["description"]:
        return False, "no monospace family named: no mono role, tokens or styles expected, found %s" % mono_left
    si = [(x["family"], x["standIn"], x["character"], x["standInChoice"]) for x in rep["standIns"]]
    if si != [("Kavruk Sans", "Hanken Grotesk", "grotesk", "proposed")]:
        return False, "stand-ins %s" % si
    mf = {f["family"]: f for f in rep["modelFonts"]}
    if mf["Kavruk Sans"]["standIn"] != "Hanken Grotesk" or mf["Fraunces"]["standIn"] is not None:
        return False, "model.fonts %s" % rep["modelFonts"]
    if not any("Hanken Grotesk" in n and "Kavruk Sans" in n for n in rep["notesTr"]):
        return False, "no Turkish stand-in note"
    if (S["Display/XL"]["fontSize"], rep["options"]["displayScale"]) != (128, "medium"):
        return False, "display scale %s" % rep["options"]["displayScale"]
    if not rep["opticalSizing"]["cssNone"]:
        return False, "Fraunces has opsz: optical sizing none expected (D9)"
    return True, "Fraunces + Kavruk Sans (Hanken Grotesk stands in, one STRING value), 19 bound styles, no mono role, checks ok"


def t_paralel():
    part = _part("paralel")
    rep = part["report"]
    if not rep["checks"]["ok"]:
        return False, "checks: %s" % rep["checks"]["problems"][:2]
    S, R, P = _by_name(part["textStyles"]), _by_name(part["variables"]["responsive"]), \
        _by_name(part["variables"]["primitives"])
    rows = {r["style"]: r for r in rep["scale"]}
    want = {"Display/XL": [96, 64, 48], "Display/LG": [80, 56, 48], "Display/MD": [64, 56, 48]}
    for n, v in want.items():
        if [rows[n]["size"][m] for m in T.MODES] != v:
            return False, "%s sizes %s" % (n, rows[n]["size"])
    for n in ("Overline/MD", "Mono/SM"):
        if S[n]["fontFamily"] != "IBM Plex Mono":
            return False, "%s fontFamily %s" % (n, S[n]["fontFamily"])
    if "The mono role shares this CSS variable, --font-mono." not in P["font-family/mono"]["description"]:
        return False, "font-family/mono primitive"
    if rep["standIns"] or rep["opticalSizing"]["cssNone"]:
        return False, "no stand-in and no opsz expected"
    if rep["weights"]["roles"] != {r: T.WEIGHT_STANDARD[r] - 100 for r in T.ROLES}:
        return False, "weights %s (the default is lighter)" % rep["weights"]["roles"]
    other = T.derive(_with(_answers("paralel"), density="balanced"))
    if other["variables"] != part["variables"] or other["textStyles"] != part["textStyles"]:
        return False, "density changed the type part (BLUEPRINT 3.1: density drives layout only)"
    if "The role and the primitive share one CSS variable, --font-mono." not in R["font-family/mono"]["description"]:
        return False, "font-family/mono role"
    return True, "IBM Plex Sans + Mono, low display scale 96/64/48, density-independent, checks ok"


def t_minimal_mono():
    part = _part("minimal-mono")
    rep = part["report"]
    if not rep["checks"]["ok"]:
        return False, "checks: %s" % rep["checks"]["problems"][:2]
    fams = {s["fontFamily"] for s in part["textStyles"]}
    if fams != {"Inter"} or [v["name"] for v in part["variables"]["primitives"] if
                             v["name"].startswith("font-family/")] != ["font-family/sans"]:
        return False, "families %s" % fams
    R, P = _by_name(part["variables"]["responsive"]), _by_name(part["variables"]["primitives"])
    mono_left = [n for n in R if n.split("/")[1] == "mono"] + \
        [s["name"] for s in part["textStyles"] if s["name"].startswith("Mono/")] + [r for r in rep["roles"] if r == "mono"]
    if mono_left or rep["counts"] != {"primitives": 44, "responsive": 48, "textStyles": 19}:
        return False, "one family and no monospace face: five roles and 19 styles expected, found %s, counts %s" % (
            mono_left, rep["counts"])
    if [s["name"] for s in part["textStyles"]] != T.project_styles(False):
        return False, "the 19 styles are not in house order"
    if "font-optical-sizing: none" not in P["font-family/sans"]["description"] or not rep["opticalSizing"]["cssNone"]:
        return False, "Inter has opsz: D9 sentence and cssNone expected"
    if rep["counts"]["primitives"] != 44 or not rep["noMonoFace"]:
        return False, "counts %s" % rep["counts"]
    if rep["roles"]["overline"]["family"] != "Inter":
        return False, "overline %s" % rep["roles"]["overline"]
    return True, "Inter on the five roles, no mono role (19 styles, 48 Responsive tokens), opsz none, 44 primitives, checks ok"


# ---------------------------------------------------------------------------------------------------------------
# TY-06, TY-07: the font reader
# ---------------------------------------------------------------------------------------------------------------

def t_parser_synthetic():
    raw = T._synthetic_font("Probe Grotesk", "Bold", 700, axes=[("wght", 100, 400, 900), ("opsz", 8, 14, 72)],
                            family_class=0x0806)
    f = T.read_font_bytes(raw)[0]
    axes = {a["tag"]: (a["min"], a["default"], a["max"]) for a in f["axes"]}
    if (f["family"], f["subfamily"], f["weight"]) != ("Probe Grotesk", "Bold", 700):
        return False, "names %s %s %s" % (f["family"], f["subfamily"], f["weight"])
    if axes != {"wght": (100, 400, 900), "opsz": (8, 14, 72)}:
        return False, "axes %s" % axes
    if [(i["name"], i["coords"]["wght"]) for i in f["instances"]] != [("Light", 100), ("Black", 900)]:
        return False, "instances %s" % f["instances"]
    if T.classify_face(f)[:2] != ("sans", "grotesk"):
        return False, "class %s" % (T.classify_face(f),)
    mono = T.read_font_bytes(T._synthetic_font("Probe Code", fixed_pitch=True, family_class=0))[0]
    serif = T.read_font_bytes(T._synthetic_font("Probe Text", family_class=0x0102, sfnt=b"OTTO"))[0]
    if T.classify_face(mono)[:2] != ("mono", "mono") or T.classify_face(serif)[:2] != ("serif", "text-serif"):
        return False, "classification %s %s" % (T.classify_face(mono), T.classify_face(serif))
    if serif["format"] != "OpenType CFF":
        return False, "format %s" % serif["format"]
    ttc = T.read_font_bytes(_ttc([raw, T._synthetic_font("Probe Grotesk", "Light", 300, family_class=0x0806)]))
    if [(x["subfamily"], x["weight"]) for x in ttc] != [("Bold", 700), ("Light", 300)]:
        return False, "collection %s" % [(x["subfamily"], x["weight"]) for x in ttc]
    woff = T.read_font_bytes(T._woff_wrap(raw))[0]
    if (woff["family"], len(woff["axes"]), woff["licence"][:6]) != ("Probe Grotesk", 2, "Licens"):
        return False, "WOFF %s" % woff["family"]
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "probe.ttf").write_bytes(raw)
        (d / "probe.woff").write_bytes(T._woff_wrap(raw))
        (d / "probe.ttc").write_bytes(_ttc([raw]))
        (d / "probe.woff2").write_bytes(b"wOF2" + b"\x00" * 60)
        (d / "junk.otf").write_bytes(b"not a font at all")
        (d / "cut.ttf").write_bytes(raw[:30])
        for name, words in (("probe.woff2", "TTF or OTF"), ("junk.otf", "not a TTF"), ("cut.ttf", "truncated")):
            try:
                T.read_font(d / name)
                return False, "%s was read" % name
            except C.CwError as e:
                if words not in str(e):
                    return False, "%s: %s" % (name, e)
        res = T.inspect_files([d])
        fam = [x for x in res["families"] if x["family"] == "Probe Grotesk"]
        if len(fam) != 1 or len(fam[0]["files"]) != 3 or len(res["errors"]) != 3:
            return False, "inspect %s errors %d" % ([(x["family"], len(x["files"])) for x in res["families"]],
                                                    len(res["errors"]))
        fam = fam[0]
        if not fam["variable"] or fam["licenceHint"] != "OFL" or fam["characterGuess"] != "grotesk":
            return False, "inspect family %s" % {k: fam[k] for k in ("variable", "licenceHint", "characterGuess")}
        ans = {"format": C.ANSWERS_FORMAT, "project": {"name": "Probe"}, "fonts": {"families": [fam["answersFamily"]]}}
        errs = C.validate_answers(ans)
        if errs:
            return False, "answersFamily: %s" % errs[:2]
    return True, "TTF, OTF, TTC and WOFF read (name, OS/2, fvar, post); WOFF2, junk and truncated files refused"


def t_parser_system_fonts():
    extra = [p for p in os.environ.get("CW_TEST_FONTS", "").split(os.pathsep) if p]
    candidates = ["/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Helvetica.ttc",
                  "/System/Library/Fonts/NewYork.ttf", "/System/Library/Fonts/SFNS.ttf"] + extra
    present = [p for p in candidates if Path(p).is_file()]
    if not present:
        return True, "skipped: no system fonts on this machine"
    res = T.inspect_files(present)
    if res["errors"]:
        return False, "errors %s" % res["errors"][:2]
    fams = {d["family"]: d for d in res["families"]}
    if "Menlo" in fams and fams["Menlo"]["classGuess"] != "mono":
        return False, "Menlo classified %s" % fams["Menlo"]["classGuess"]
    variable = [d["family"] for d in res["families"] if d["variable"]]
    for d in res["families"]:
        if d["variable"] and not all(a["min"] <= a["default"] <= a["max"] for a in d["axes"].values()):
            return False, "%s axis ranges %s" % (d["family"], d["axes"])
    text = T.inspect_text(res)
    if len(text.encode("utf-8")) > 4096:
        return False, "inspect text over 4 KB"
    return True, "%d files, %d faces, %d families (%d variable) read without error" % (
        res["files"], res["faces"], len(res["families"]), len(variable))


# ---------------------------------------------------------------------------------------------------------------
# TY-08..11: stand-ins, weights, overrides, floor
# ---------------------------------------------------------------------------------------------------------------

def t_standins():
    seen = set()
    for ch, rows in T.STAND_INS.items():
        if ch not in T.CHARACTERS or len(rows) != 3:
            return False, "row %s" % ch
        for e in rows:
            if e["family"] in seen or not e["weights"] or any(w % 100 or not 100 <= w <= 900 for w in e["weights"]):
                return False, "entry %s" % e
            seen.add(e["family"])
    pick = T.pick_stand_in
    cases = [
        (pick("humanist", [100])["family"], "Fira Sans"),                       # Source Sans 3 starts at 200
        (pick("display-serif", [400], {"Playfair Display"})["family"], "Fraunces"),  # already in the project
        (pick("neo-grotesk", [400], (), {"Inter": []})["family"], "Roboto"),      # probe: Inter not in Figma
        (pick("neo-grotesk", [300], (), {"Inter": ["Regular"], "Roboto": ["Light", "Regular"]})["family"], "Roboto"),
        (pick("slab", [900])["family"], "Roboto Slab"),
    ]
    for got, want in cases:
        if got != want:
            return False, "pick %s, want %s" % (got, want)
    ctx = T._context({"characters": {"Acme Slab": "display-serif"}})
    chars = [
        (T.character_for({"family": "Acme Slab", "class": "serif"}, ["body"], "minimal"), "slab"),
        (T.character_for({"family": "Acme Slab", "class": "serif"}, ["body"], "minimal", ctx), "display-serif"),
        (T.character_for({"family": "Acme", "class": "serif"}, ["display", "heading"], "minimal"), "display-serif"),
        (T.character_for({"family": "Acme", "class": "serif"}, ["heading", "body"], "minimal"), "text-serif"),
        (T.character_for({"family": "Acme", "class": "mono"}, ["mono"], "warm"), "mono"),
        (T.character_for({"family": "Acme", "class": "sans"}, ["body"], "warm"), "humanist"),
        (T.character_for({"family": "Acme", "class": "sans"}, ["body"], "playful",
                         inspected={"characterGuess": "geometric", "basis": "OS/2 family class 8.3"}), "geometric"),
    ]
    for (got, basis), want in chars:
        if got != want:
            return False, "character %s (%s), want %s" % (got, basis, want)
    kav = _answers("kavruk")
    kav["fonts"]["families"][1]["standIn"] = "Archivo"
    si = T.derive(kav)["report"]["standIns"]
    if [(x["standIn"], x["standInChoice"]) for x in si] != [("Archivo", "designer")]:
        return False, "designer stand-in %s" % si
    client01 = _answers("client01")
    client01["fonts"]["families"][0]["standIn"] = "Inter"
    rep = T.derive(client01, copy.deepcopy(T.CLIENT01_CONTEXT))["report"]
    if rep["standIns"] or not any("not used" in w for w in rep["warnings"]):
        return False, "an available family must ignore its stand-in"
    hum = T.derive(_answers("kavruk"), {"characters": {"Kavruk Sans": "humanist"}})["report"]["standIns"][0]
    if (hum["standIn"], hum["basis"]) != ("Source Sans 3", "designer"):
        return False, "context character %s" % hum
    return True, "8 rows x 3 families; pick rule (project, probe, weights); character order; designer stand-in wins"


def t_weights():
    for option, delta in (("lighter", -100), ("standard", 0), ("bolder", 100)):
        rep = T.derive(_with(_answers("client01"), weight=option))["report"]
        want = {r: T.WEIGHT_STANDARD[r] + delta for r in T.ROLES}
        if rep["weights"]["roles"] != want:
            return False, "%s: %s" % (option, rep["weights"]["roles"])
        if option == "lighter" and want != {"display": 500, "heading": 400, "body": 300, "label": 400,
                                            "overline": 400, "mono": 300}:
            return False, "lighter is not Client-01"
    rep = T.derive(_one_family(weights=[400, 700]))["report"]
    if rep["weights"]["roles"] != {r: 400 for r in T.project_roles(False)} or len(rep["weights"]["snapped"]) != 2:
        return False, "snap to 400/700: %s" % rep["weights"]
    if not any("ağırlığını içermiyor" in n for n in rep["notesTr"]):
        return False, "no Turkish snap note"
    lighter = T.derive(_one_family(weights=[400, 600]))["report"]["weights"]["roles"]
    standard = T.derive(_with(_one_family(weights=[400, 600]), weight="standard"))["report"]["weights"]["roles"]
    if (lighter["display"], standard["heading"], standard["display"]) != (400, 600, 600):
        return False, "ties: lighter %s, standard %s" % (lighter, standard)
    part = T.derive(_one_family(weights=[400, 600, 700]), {"figmaStyles": {"Duo Sans": ["Regular", "Semibold",
                                                                                       "Bold"]}})
    if _by_name(part["textStyles"])["Display/XL"]["fontStyle"] != "Regular" or not part["report"]["checks"]["ok"]:
        return False, "probe spelling: %s" % _by_name(part["textStyles"])["Display/XL"]["fontStyle"]
    part = T.derive(_with(_one_family(weights=[400, 600, 700]), weight="bolder"),
                    {"figmaStyles": {"Duo Sans": ["Regular", "Semibold", "Bold"]}})
    if _by_name(part["textStyles"])["Heading/XL"]["fontStyle"] != "Semibold":
        return False, "probed style name not used: %s" % _by_name(part["textStyles"])["Heading/XL"]["fontStyle"]
    kav = T.derive(_answers("kavruk"))["report"]
    if not any("Fraunces: the style name for 600 is not confirmed" in w for w in kav["warnings"]):
        return False, "unconfirmed SemiBold spelling not flagged: %s" % kav["warnings"]
    probe = [{"family": "Fraunces", "count": 18, "near": [],
              "styles": ["Thin", "Light", "Regular", "Medium", "Semi Bold", "Bold", "Black"]}]
    part = T.derive(_answers("kavruk"), {"figmaStyles": probe})
    if _by_name(part["textStyles"])["Display/XL"]["fontStyle"] != "Semi Bold" or \
            any("Fraunces: the style name" in w for w in part["report"]["warnings"]) or \
            not part["report"]["checks"]["ok"]:
        return False, "probe list as figmaStyles: %s" % _by_name(part["textStyles"])["Display/XL"]["fontStyle"]
    ov = _with(_one_family(weights=[400, 700]),
               overrides=[{"token": "Responsive:font-weight/body", "value": 500, "note": "test"}])
    rep = T.derive(ov)["report"]
    if rep["weights"]["roles"]["body"] != 500 or not any("override keeps it" in w for w in rep["warnings"]):
        return False, "explicit override must stay unsnapped and be flagged"
    return True, "lighter = Client-01, standard, bolder (+100); snap with option-aware ties; probed style names"


def t_overrides():
    owns = [T.owns_override(t) for t in ("Responsive:font-size/body/sm", "Primitives:letter-spacing/tight",
                                         "Primitives:font-size/14", "Responsive:font-family/body")]
    not_owned = [T.owns_override(t) for t in ("Theme:surface/page", "Responsive:padding/md", "nonsense")]
    if not all(owns) or any(not_owned):
        return False, "owns_override %s %s" % (owns, not_owned)
    ovs = [
        {"token": "Responsive:font-size/body/sm", "mode": "Mobile", "value": 13},
        {"token": "Responsive:line-height/heading/md", "mode": "Mobile", "value": 32},
        {"token": "Primitives:letter-spacing/tight", "value": -2.5},
        {"token": "Responsive:line-height/heading/sm", "value": 30},
        {"token": "Responsive:font-weight/body", "mode": "Desktop", "value": 400},
        {"token": "Responsive:font-weight/label", "value": 450},
        {"token": "Primitives:letter-spacing/snug", "value": -3},
        {"token": "Responsive:font-family/body", "value": "Inter"},
        {"token": "Primitives:font-size/14", "value": 15},
        {"token": "Responsive:font-size/body/xxl", "value": 30},
        {"token": "Theme:surface/page", "value": "#FFFFFF"},
    ]
    a = _with(_answers("client01"), overrides=ovs)
    if C.validate_answers(a):
        return False, "test answers invalid: %s" % C.validate_answers(a)[:2]
    part = T.derive(a)
    rep = part["report"]
    applied = [o["index"] for o in rep["overrides"]["applied"]]
    rejected = [o["index"] for o in rep["overrides"]["rejected"]]
    if applied != [0, 1, 2] or rejected != [3, 4, 5, 6, 7, 8, 9]:
        return False, "applied %s rejected %s" % (applied, rejected)
    rows = {r["style"]: r for r in rep["scale"]}
    if (rows["Body/SM"]["size"]["Mobile"], rows["Body/SM"]["lineHeight"]["Mobile"]) != (13, 20):
        return False, "Body/SM Mobile %s/%s" % (rows["Body/SM"]["size"]["Mobile"], rows["Body/SM"]["lineHeight"]["Mobile"])
    if rows["Heading/MD"]["lineHeight"] != {"Desktop": 36, "Tablet": 32, "Mobile": 32}:
        return False, "Heading/MD line height %s" % rows["Heading/MD"]["lineHeight"]
    if _by_name(part["textStyles"])["Heading/LG"]["letterSpacing"]["value"] != -2.5:
        return False, "letter-spacing/tight not applied"
    R = _by_name(part["variables"]["responsive"])
    want = ("Font size. Desktop 14px = 0.875rem · Tablet 14px = 0.875rem · Mobile 13px = 0.8125rem. In code it never "
            "renders below 11px: max(0.875rem, 11px). Per breakpoint: max(0.875rem, 11px) on Desktop and Tablet, "
            "max(0.8125rem, 11px) on Mobile. Tailwind: text-body-sm")
    if R["font-size/body/sm"]["description"] != want:
        return False, "font-size/body/sm: %s" % R["font-size/body/sm"]["description"]
    # cw_check TW-N reads the first floor sentence; its rem must be one of the floored sizes (D30).
    import re
    import cw_check as K
    rx = re.compile(r"In code it never renders below (%s)px: max\((%s)rem, (%s)px\)\." % ((K.NUM_RE,) * 3))
    for item, text in (("font-size/body/sm", want), ("Body/SM", _by_name(part["textStyles"])["Body/SM"]["description"])):
        m = rx.search(text)
        if not m or m.group(2) + "rem" not in {"0.875rem", "0.8125rem"} or m.group(1) != "11" or m.group(3) != "11":
            return False, "TW-N cannot read the floor sentence of %s: %s" % (item, text)
    if not rep["checks"]["ok"] or rep["options"]["anchor"]:
        return False, "checks %s, anchor %s" % (rep["checks"]["problems"][:2], rep["options"]["anchor"])
    bad = T.derive(_with(_answers("client01"), overrides=[{"token": "Responsive:font-size/body/sm", "mode": "Desktop",
                                                          "value": 18}]))["report"]["checks"]
    if bad["ok"] or not any(p.startswith("T-C05") for p in bad["problems"]):
        return False, "F-27 violation not caught: %s" % bad["problems"][:2]
    return True, "3 applied (size per mode, line height, tracking), 7 rejected with reasons; F-27 caught"


def t_floor():
    th = T.floor_thresholds(12, C.CLIENT01_SMALL_TEXT_FLOOR)
    got = (th["rootBelowPx"], th["mobileBelowWidth"], th["tabletBelowWidth"], th["desktopBelowWidth"],
           th["desktopBelowHeight"])
    if got != (14.67, 357.5, None, 1320.0, 586.7):
        return False, "Client-01 12px thresholds %s" % (got,)
    roots = [T.root_for(w, h)[1] for w, h in ((1440, 900), (1440, 480), (390, 800), (5120, 2160), (768, 900))]
    if [round(r, 4) for r in roots] != [16.0, 12.0, 16.0, 54.0, 16.0]:
        return False, "roots %s" % roots
    inv = _part("client01", client01_context=True)["report"]["floor"]["invariant"]
    if inv["ok"] or not any("Body/SM (14px) renders 10.5px" in p for p in inv["problems"]):
        return False, "Client-01's own floor must fail the invariant: %s" % inv["problems"][:1]
    for b in BRANDS:
        rep = _part(b)["report"]
        if not rep["floor"]["invariant"]["ok"]:
            return False, "%s invariant %s" % (b, rep["floor"]["invariant"]["problems"][:1])
        lt = rep["largeText"]
        if (lt["px"], lt["minScale"], lt["desktopMinHeightPx"]) != (32, 0.8205, 480):
            return False, "%s large text %s" % (b, lt)
        R = _by_name(_part(b)["variables"]["responsive"])
        for n, v in R.items():
            if n.startswith("font-size/"):
                sizes = [s for s in (C.segment_px(C.parse_ref(v["values"][m]["alias"])[1].split("/")[-1])
                                     for m in T.MODES)]
                if ("never renders below 11px" in v["description"]) != (min(sizes) < 16):
                    return False, "%s %s floor sentence" % (b, n)
    client01_r = _by_name(_part("client01", client01_context=True)["variables"]["responsive"])
    floored = sorted(n for n, v in client01_r.items() if "never renders below" in v["description"])
    if floored != ["font-size/body/xs", "font-size/label/sm", "font-size/mono/sm", "font-size/overline/sm"]:
        return False, "Client-01 floored tokens %s" % floored
    if "%82'ye" not in _part("client01")["report"]["largeText"]["sentenceTr"] or T._tr_dative(90) != "'a":
        return False, "Turkish large-text sentence"
    return True, "thresholds 14.67 root / 357.5 / 1320 / 586.7; Client-01 floor fails at 14px, house floor holds; 32px"


# ---------------------------------------------------------------------------------------------------------------
# TY-12: CLI
# ---------------------------------------------------------------------------------------------------------------

def t_cli():
    for args in ([], ["inspect"], ["derive"], ["table"], ["standins"], ["probe-js"], ["apply-probe"], ["fit-js"],
                 ["fit-check"], ["selftest"]):
        code, out, err = _cli(*(args + ["--help"]))
        if code != 0 or "usage" not in out:
            return False, "%s --help exit %d" % (args, code)
    code, out, _ = _cli()
    if code != 2:
        return False, "no command exit %d" % code
    code, out, _ = _cli("derive", CLIENT01 / "answers.json", "--client01")
    if code != 0 or "checks ok" not in out or len(out.encode("utf-8")) > 4096:
        return False, "derive --client01 exit %d, %d bytes" % (code, len(out))
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        code, out, _ = _cli("derive", SYN / "kavruk.json", "--out", d / "part.json")
        part = C.load_json(d / "part.json") if (d / "part.json").exists() else {}
        if code != 0 or len(part.get("textStyles", [])) != 19 or "Hanken Grotesk" not in out:   # no mono family
            return False, "derive --out exit %d" % code
        code, out, _ = _cli("table", SYN / "kavruk.json")
        rows = [ln for ln in out.split("\n") if ln.startswith("| ") and "/" in ln.split("|")[1]]
        if code != 0 or "Masaüstü" not in out or len(rows) != 19 or "\\*" not in out:
            return False, "table exit %d, %d rows" % (code, len(rows))
        code, out, _ = _cli("table", SYN / "paralel.json", "--lang", "en")
        if code != 0 or "| Style | Desktop (px · rem) |" not in out:
            return False, "table --lang en"
        code, out, _ = _cli("standins", "--json")
        if code != 0 or len(json.loads(out)) != 8:
            return False, "standins --json"
        code, out, _ = _cli("standins", "--character", "mono")
        if code != 0 or "IBM Plex Mono" not in out:
            return False, "standins --character"
        (d / "probe.ttf").write_bytes(T._synthetic_font("Probe Sans", axes=[("wght", 100, 400, 900)]))
        code, out, _ = _cli("inspect", d / "probe.ttf")
        if code != 0 or "Probe Sans" not in out or "wght 100–900" not in out:
            return False, "inspect exit %d: %s" % (code, out[:200])
        code, out, _ = _cli("inspect", d / "probe.ttf", "--json")
        if code != 0 or json.loads(out)["families"][0]["answersFamily"]["family"] != "Probe Sans":
            return False, "inspect --json"
        (d / "probe.woff2").write_bytes(b"wOF2" + b"\x00" * 40)
        code, out, err = _cli("inspect", d / "probe.woff2")
        if code != 2 or "TTF or OTF" not in out:
            return False, "inspect woff2 exit %d" % code
        code, out, _ = _cli("inspect", d / "probe.ttf", d / "probe.woff2")
        if code != 1:
            return False, "inspect with one bad file exit %d" % code
        code, _, err = _cli("derive", d / "missing.json")
        if code != 2 or "error" not in err:
            return False, "missing answers exit %d" % code
        (d / "bad.json").write_text(json.dumps(_with(_answers("paralel"), **{"direction.tone": "loud"})))
        code, _, err = _cli("derive", d / "bad.json")
        if code != 2:
            return False, "invalid answers exit %d" % code
        code, out, _ = _cli("probe-js", "Inter", "IBM Plex Mono")
        if code != 0 or "listAvailableFontsAsync" not in out or '"IBM Plex Mono"' not in out:
            return False, "probe-js"
        shutil.copy(SYN / "paralel.json", d / "paralel.json")
        (d / "probe.json").write_text(json.dumps([{"family": "IBM Plex Sans", "styles": ["Regular", "Bold"],
                                                   "near": []}]))
        code, out, _ = _cli("apply-probe", d / "paralel.json", d / "probe.json")
        if code != 0 or C.load_json(d / "paralel.json")["fonts"]["families"][0]["availableInFigma"] is not True:
            return False, "apply-probe exit %d: %s" % (code, out[:200])
    code, out, _ = _cli("selftest")
    if code != 0 or not out.startswith("ok"):
        return False, "selftest: %s" % out[:200]
    return True, "help on 9 commands; derive, table, standins, inspect, probe-js, apply-probe; exits 0/1/2"


# ---------------------------------------------------------------------------------------------------------------
# TY-13, TY-14: CSS
# ---------------------------------------------------------------------------------------------------------------

def t_css_roundtrip():
    model = _swap_in_place(_part("client01", client01_context=True))
    errs = C.validate_model(model, strict=True)
    if errs:
        return False, "model: %s" % errs[:2]
    res = TW.generate(model)
    want = (CLIENT01 / "expected.css").read_bytes()
    got = res["css"].encode("utf-8")
    sha = hashlib.sha1(got).hexdigest()
    recorded = (CLIENT01 / "expected.sha1").read_text().split()[0]
    if got != want or sha != recorded:
        return False, "CSS differs (sha1 %s, expected %s)" % (sha[:8], recorded[:8])
    if not res["report"]["clean"]:
        return False, "generator issues %s" % res["issues"][:2]
    return True, "derived Client-01 type tokens give byte-identical CSS (sha1 %s)" % sha[:8]


def t_css_brands():
    want = {
        "kavruk": ['--font-sans: "Kavruk Sans", "Hanken Grotesk", ui-sans-serif, system-ui, sans-serif;',
                   "--font-display: var(--font-serif);"],
        "paralel": ['--font-mono: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace;',
                    "--font-overline: var(--font-mono);"],
        "minimal-mono": ["--font-sans: Inter, ui-sans-serif, system-ui, sans-serif;"],
        "client01": ['--font-sans: "Google Sans Flex", ui-sans-serif, system-ui, sans-serif;'],
    }
    for b in BRANDS:
        part = _part(b)
        model = _swap_whole(part)
        errs = C.validate_model(model, strict=True)
        if errs:
            return False, "%s model: %s" % (b, errs[:2])
        res = TW.generate(model)
        css = res["css"]
        if not res["report"]["clean"] or res["report"]["mismatches"]:
            return False, "%s generator: %s" % (b, res["issues"][:2])
        lines = {ln.strip() for ln in css.split("\n")}
        missing = [w for w in want[b] + ["--text-body-sm: max(0.875rem, 11px); /* 14px, never below 11px */"]
                   if w not in lines]
        if missing:
            return False, "%s CSS lacks %s" % (b, missing[:2])
        if b in ("kavruk", "minimal-mono") and ("--font-mono" in css or "text-mono" in css):
            return False, "%s names no monospace family: the CSS must have no mono font and no mono utilities" % b
        if ("font-optical-sizing: none;" in lines) != part["report"]["opticalSizing"]["cssNone"]:
            return False, "%s optical sizing" % b
    return True, "4 brands: strict model, clean CSS self-check, stacks, floor and optical sizing as derived"


# ---------------------------------------------------------------------------------------------------------------
# TY-15..17: lint and order, probe, report data
# ---------------------------------------------------------------------------------------------------------------

def t_lint_order():
    n = 0
    for b in BRANDS:
        part = _part(b)
        for role in ("primitives", "responsive"):
            vs = part["variables"][role]
            probs = C.house_order_problems(role, vs)
            if probs:
                return False, "%s %s order: %s" % (b, role, probs[:2])
            for v in vs:
                n += 1
                msgs = C.lint_description(v["description"], "variable")
                if msgs:
                    return False, "%s %s: %s" % (b, v["name"], msgs[:2])
                if v["web"] != C.web_syntax(role, v["name"]):
                    return False, "%s %s WEB %s" % (b, v["name"], v["web"])
                want = [] if role == "primitives" else T.GROUP_SCOPES[v["name"].split("/")[0]]
                if v["scopes"] != want:
                    return False, "%s %s scopes %s" % (b, v["name"], v["scopes"])
        for s in part["textStyles"]:
            n += 1
            msgs = C.lint_description(s["description"], "text-style")
            if msgs:
                return False, "%s %s: %s" % (b, s["name"], msgs[:2])
        if [s["name"] for s in part["textStyles"]] != T.project_styles(b in ("client01", "paralel")):
            return False, "%s style order" % b
        if part["variables"]["theme"] or part["variables"]["component"] or part["effectStyles"] or \
                part["gridStyles"]:
            return False, "%s: the type part fills only primitives, responsive and text styles" % b
        if set(part) != {"variables", "textStyles", "effectStyles", "gridStyles", "report"}:
            return False, "%s part keys %s" % (b, sorted(part))
    return True, "%d descriptions lint clean; WEB syntax, scopes and house order hold for 4 brands" % n


def t_probe():
    fams = T.probe_families(_answers("kavruk"))
    if fams != ["Fraunces", "Kavruk Sans", "Hanken Grotesk", "Archivo", "Libre Franklin"]:
        return False, "probe families %s" % fams
    js = T.probe_js(fams)
    node = shutil.which("node")
    detail = "node not found: syntax and mock run skipped"
    if node:
        mock = [["Fraunces", "Regular"], ["Fraunces", "Bold"], ["Hanken Grotesk", "Regular"],
                ["Hanken Grotesk", "Medium"], ["kavruk sans", "Regular"]]
        script = ("const figma = { listAvailableFontsAsync: async () => %s.map(([family, style]) => "
                  "({ fontName: { family, style } })) };\n(async () => {\n%s\n})().then(r => "
                  "console.log(JSON.stringify(r)));\n" % (json.dumps(mock), js))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "probe.js"
            p.write_text(script, encoding="utf-8")
            chk = subprocess.run([node, "--check", str(p)], capture_output=True, text=True, timeout=60)
            run = subprocess.run([node, str(p)], capture_output=True, text=True, timeout=60)
        if chk.returncode or run.returncode:
            return False, "node: %s" % (chk.stderr or run.stderr)[:200]
        result = json.loads(run.stdout)
        got = {r["family"]: (r["styles"], r["near"]) for r in result}
        if got["Kavruk Sans"] != ([], ["kavruk sans"]) or got["Hanken Grotesk"][0] != ["Regular", "Medium"]:
            return False, "probe result %s" % got
        if len(run.stdout.encode("utf-8")) > 3500:
            return False, "probe return over 3.5 KB"
        new, changes = T.apply_probe(_answers("kavruk"), result)
        if not any("check the spelling" in c for c in changes):
            return False, "near match not reported: %s" % changes
        if not any(c.startswith("Kavruk Sans: needs a stand-in; closest in Figma: Hanken Grotesk") for c in changes):
            return False, "stand-in proposal missing: %s" % changes
        detail = "node --check and a mock run pass"
    one = _one_family(availableInFigma=None)
    new, changes = T.apply_probe(one, [{"family": "Duo Sans", "styles": ["Regular", "Bold", "Bold Italic"],
                                        "near": []}])
    f = new["fonts"]["families"][0]
    if (f["availableInFigma"], f.get("weights")) != (True, [400, 700]) or one["fonts"]["families"][0].get("weights"):
        return False, "apply_probe %s" % f
    new, _ = T.apply_probe(one, {"result": [{"family": "Duo Sans", "styles": [], "near": []}]})
    if new["fonts"]["families"][0]["availableInFigma"] is not False:
        return False, "missing family not marked"
    try:
        T.probe_js([])
        return False, "empty probe accepted"
    except C.CwError:
        pass
    return True, "one probe covers the families and the stand-in row; %s; apply_probe" % detail


def t_report():
    rep = _part("client01")["report"]
    fit = rep["fit"]
    if fit["containers"] != {"Desktop": 1344, "Tablet": 704, "Mobile": 358}:
        return False, "containers %s" % fit["containers"]
    if fit["scrollbarLossPct"] != {"Desktop": 1.52, "Tablet": 2.41, "Mobile": 5.79}:
        return False, "scrollbar loss %s" % fit["scrollbarLossPct"]
    word = T.derive(_answers("client01"), {"headline": "AN ICON. REASSEMBLED."})["report"]["fit"]["testWord"]
    if word != "REASSEMBLED.":
        return False, "test word %s" % word
    rows = {r["style"]: r for r in rep["scale"]}
    xl = rows["Display/XL"]
    if (xl["sizeRem"], xl["ratio"]["Desktop"], xl["tracking"]["em"]) != (
            {"Desktop": "12", "Tablet": "6", "Mobile": "3"}, "0.917", "-0.04em"):
        return False, "Display/XL row %s" % xl
    if rows["Body/XS"]["floor"] != {m: "max(0.75rem, 11px)" for m in T.MODES}:
        return False, "Body/XS floor %s" % rows["Body/XS"]["floor"]
    md = T.scale_markdown(rep["scale"], "tr")
    if md.count("\n| ") != 21 or "BÜYÜK HARF" not in md or "11px'in altına inmez" not in md:
        return False, "Markdown table"
    if len(json.dumps(rep, ensure_ascii=False)) > 60000:
        return False, "report too large"
    return True, "scale rows (px, rem, ratio, tracking, floor), fit data, Turkish table"


def t_checks_catch():
    base = _part("client01")

    def broken(fn):
        p = copy.deepcopy(base)
        fn(p)
        return T.check_part(p)

    def R(p, n):
        return _by_name(p["variables"]["responsive"])[n]

    def P(p, n):
        return _by_name(p["variables"]["primitives"])[n]

    def S(p, n):
        return _by_name(p["textStyles"])[n]

    def extra_prim(p):
        p["variables"]["primitives"].append(dict(P(p, "font-size/12"), name="font-size/13", values={"Value": 13}))

    cases = [
        ("T-C01", lambda p: p["variables"]["responsive"].remove(R(p, "font-size/body/md"))),
        ("T-C02", lambda p: S(p, "Body/MD")["bound"].update(fontSize="Responsive:font-size/body/lg")),
        ("T-C03", lambda p: S(p, "Body/MD").update(fontStyle="Bold")),
        ("T-C03", lambda p: S(p, "Display/XL").update(textCase="ORIGINAL")),
        ("T-C04", extra_prim),
        ("T-C05", lambda p: R(p, "line-height/body/md")["values"].update(
            Desktop=C.alias("Primitives", "line-height/28"))),
        ("T-C06", lambda p: P(p, "letter-spacing/wide").update(
            description=P(p, "letter-spacing/wide")["description"].replace(" and Overline/SM", ""))),
        ("T-C07", lambda p: R(p, "font-size/body/md").update(description="Font size & more. Tailwind: text-body-md")),
        ("T-C07", lambda p: R(p, "font-size/body/xs").update(
            description=R(p, "font-size/body/xs")["description"].replace(
                " In code it never renders below 11px: max(0.75rem, 11px).", ""))),
        ("T-C09", lambda p: R(p, "font-size/body/md").update(web="--text-body")),
        ("T-C10", lambda p: P(p, "font-size/12").update(scopes=["FONT_SIZE"])),
        ("T-C16", lambda p: R(p, "font-family/label").update(
            description="Buttons, tags and form text. Tailwind: font-label")),
        ("T-C17", lambda p: P(p, "font-size/12").update(description="12px · 0.75rem. Tailwind: text-xs")),
        ("order", lambda p: p["textStyles"].reverse()),
    ]
    for want, fn in cases:
        probs = broken(fn)
        if not any(x.startswith(want) for x in probs):
            return False, "%s not caught: %s" % (want, probs[:2])
    a = {"format": C.ANSWERS_FORMAT, "project": {"name": "Duo"}, "fonts": {
        "families": [{"family": "Display Sans", "class": "sans", "source": "figma", "availableInFigma": True},
                     {"family": "Body Sans", "class": "sans", "source": "figma", "availableInFigma": True}],
        "roles": {"display": "Display Sans", "heading": "Display Sans", "body": "Body Sans", "label": "Body Sans"}}}
    part = T.derive(a)
    prim = _by_name(part["variables"]["primitives"])
    if sorted(n for n in prim if n.startswith("font-family/")) != ["font-family/display", "font-family/sans"]:
        return False, "two sans families: %s" % sorted(prim)
    if not part["report"]["checks"]["ok"] or "The display role shares this CSS variable, --font-display." not in \
            prim["font-family/display"]["description"]:
        return False, "shared CSS name: %s" % part["report"]["checks"]["problems"][:2]
    lh = _with(_answers("client01"), overrides=[{"token": "Responsive:line-height/body/md", "value": 28}])
    part = T.derive(lh)
    if not part["report"]["checks"]["ok"] or not any(x.startswith("T-C05") for x in T.check_part(part)):
        return False, "line-height override: exempt in derive, judged without the exemption"
    return True, "%d faults caught (T-C01..T-C17, order); shared --font-display documented; overrides exempt" % len(
        cases)


def t_fit():
    part = _part("client01", client01_context=True)
    res = T.fit_check(part, {"widths": {"Desktop": 1275, "Tablet": 637.5, "Mobile": 318.75}})
    pcts = [res["rows"][m]["pct"] for m in T.MODES]
    if not res["ok"] or pcts != [94.87, 90.55, 89.04] or res["advice"]:
        return False, "Client-01 fit %s %s" % (pcts, res["advice"])
    wide = T.fit_check(part, {"Desktop": 1300, "Tablet": 690, "Mobile": 320})
    adv = [(x["mode"], x["value"]) for x in wide["advice"]]
    if wide["ok"] or adv != [("Desktop", 128), ("Tablet", 80)]:
        return False, "too wide: %s" % adv
    small = T.derive(_with(_answers("client01"), overrides=[{"token": "Responsive:font-size/display/xl",
                                                            "mode": "Desktop", "value": 128}]))
    up = T.fit_check(small, {"Desktop": 600, "Tablet": 400, "Mobile": 200})["advice"]
    if [(x["mode"], x["value"]) for x in up] != [("Desktop", 192)]:
        return False, "step-up advice %s" % up
    if T.fit_check(_part("kavruk"), {"Desktop": 300, "Tablet": 200, "Mobile": 100})["advice"]:
        return False, "no step-up advice on a medium display scale"
    try:
        T.fit_js(part, "")
        return False, "fit-js without a headline"
    except C.CwError:
        pass
    js = T.fit_js(part, "AN ICON. REASSEMBLED.")
    node = shutil.which("node")
    if not node:
        return True, "fit verdicts ok; node not found, JS mock skipped"
    mock = ("const made = []; const figma = { loadFontAsync: async () => {}, createText: () => { const t = "
            "{ characters: '', fontSize: 12, letterSpacing: null, remove() { this.removed = true; } }; "
            "Object.defineProperty(t, 'width', { get() { return this.characters.length * this.fontSize * "
            "(0.6 + this.letterSpacing.value / 100); } }); made.push(t); return t; } };\n(async () => {\n%s\n})()"
            ".then(r => console.log(JSON.stringify({ r, removed: made.every(t => t.removed), n: made.length })));\n"
            % js)
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "fit.js"
        p.write_text(mock, encoding="utf-8")
        run = subprocess.run([node, str(p)], capture_output=True, text=True, timeout=60)
    if run.returncode:
        return False, "node: %s" % run.stderr[:200]
    out = json.loads(run.stdout)
    if not out["removed"] or out["n"] != 3 or out["r"]["word"] != "REASSEMBLED." or \
            out["r"]["widths"]["Desktop"] != round(12 * 192 * 0.56, 2):
        return False, "fit JS result %s" % out
    return True, "Client-01 94.87/90.55/89.04%%; too-wide and step-up advice; JS mock removes its %d nodes" % out["n"]


def t_probe_cut():
    """Defect 5: the probe lists the plain weights first and says cut: true when it drops styles; a cut list is not
    used to snap weights; optical-size and cut prefixes read as the weight."""
    want = {"9pt Bold": (700, False), "Display SemiBold": (600, False), "Caption Regular": (400, False),
            "Text Medium": (500, False), "Display": (None, False), "Bold Italic": (700, True),
            "600": (600, False), "400 Italic": (400, True), "1000": (1000, False)}
    bad = ["%s -> %s" % (k, T.weight_of_style(k)) for k, v in want.items() if T.weight_of_style(k) != v]
    if bad:
        return False, "weight_of_style: " + "; ".join(bad)
    cut = {"family": "Fraunces", "count": 40, "styles": ["9pt Bold"], "near": [], "cut": True}
    if "Fraunces" in T.styles_from_probe([cut]):
        return False, "styles_from_probe used a cut list"
    one = _one_family(availableInFigma=None)
    new, changes = T.apply_probe(one, [dict(cut, family="Duo Sans")])
    f = new["fonts"]["families"][0]
    if f.get("weights") or not any("more styles than the probe returned" in c for c in changes):
        return False, "apply_probe on a cut list: %s; %s" % (f.get("weights"), changes)
    node = shutil.which("node")
    if not node:
        return True, "weight_of_style, styles_from_probe and apply_probe; node not found: mock run skipped"
    opt = ["%s %s" % (o, w) for o in ("9pt", "Display", "Caption", "Text", "Small", "Subhead")
           for w in ("Thin", "Light", "Regular", "Medium", "SemiBold", "Bold", "Black")]      # 42 optical cuts
    plain = ["Light", "Regular", "Medium", "SemiBold", "Bold", "Black"]
    numeric = [str(n) for n in range(50, 1001, 50)]     # a family that names its 20 weights by number
    mock = [["Fraunces", s] for s in opt + ["Italic"] + plain] + [["Inter", "Regular"], ["Inter", "Bold"]] + \
        [["Numeric Sans", s] for s in numeric + ["400 Italic"]]
    script = ("const figma = { listAvailableFontsAsync: async () => %s.map(([family, style]) => "
              "({ fontName: { family, style } })) };\n(async () => {\n%s\n})().then(r => "
              "console.log(JSON.stringify(r)));\n" % (json.dumps(mock), T.probe_js(["Fraunces", "Inter", "Numeric Sans"])))
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "probe.js"
        p.write_text(script, encoding="utf-8")
        run = subprocess.run([node, str(p)], capture_output=True, text=True, timeout=60)
    if run.returncode:
        return False, "node: %s" % run.stderr[:200]
    got = {r["family"]: r for r in json.loads(run.stdout)}
    fr, it, nu = got["Fraunces"], got["Inter"], got["Numeric Sans"]
    if fr["styles"][:len(plain)] != plain or len(fr["styles"]) != 40 or fr.get("cut") is not True:
        return False, "Fraunces probe %s" % fr
    if it.get("cut") or it["styles"] != ["Regular", "Bold"]:
        return False, "Inter probe %s" % it
    if nu.get("cut") or sorted(nu["styles"], key=int) != numeric:
        return False, "Numeric Sans probe %s" % nu
    read = sorted({w for w, ital in map(T.weight_of_style, T.styles_from_probe([nu])["Numeric Sans"]) if not ital})
    if read != list(range(50, 1001, 50)):
        return False, "numeric style names read as %s" % read
    num_ctx = {"figmaStyles": T.styles_from_probe([nu])}
    if (T._font_style("Numeric Sans", 600, num_ctx), T._font_style("Numeric Sans", 400, num_ctx)) != ("600", "400"):
        return False, "numeric family: the style for 600 and 400 is %s, %s" % (
            T._font_style("Numeric Sans", 600, num_ctx), T._font_style("Numeric Sans", 400, num_ctx))
    return True, ("plain weights first, cut: true past 40, cut lists not snapped, prefixes parsed, "
                  "a 20-weight numeric family read whole")


def t_standin_source():
    """A stand-in is labelled by where it really came from, and its note gives the probe-again path of SKILL.md
    ('Later: the real font is in Figma'), never 'set the variable by hand' (self-review item 3)."""
    kav = _answers("kavruk")
    kav["fonts"]["families"][1].pop("standIn", None)
    idx = 1
    cases = {}
    cases["proposed"] = T.derive(copy.deepcopy(kav))["report"]["standIns"][0]
    named = copy.deepcopy(kav)
    named["fonts"]["families"][idx]["standIn"] = "Archivo"
    cases["designer"] = T.derive(named)["report"]["standIns"][0]
    noted = copy.deepcopy(named)
    noted["assumptions"] = [{"path": "fonts.families[%d].standIn" % idx, "value": "Archivo",
                             "reason": "Kavruk Sans dosyası yok; sade bir grotesk seçildi."}]
    cases["assumption"] = T.derive(noted)["report"]["standIns"][0]
    want = {"proposed": "grotesk sans karakterine en yakın Google Fonts ailesi", "designer": "sizin seçiminiz",
            "assumption": "size sorulmadan seçildi; nedeni varsayımlar listesinde"}
    problems = []
    for choice, x in cases.items():
        note = x["noteTr"]
        if x["standInChoice"] != choice:
            problems.append("%s read as %s" % (choice, x["standInChoice"]))
        if x.get("standInSourceTr") != want[choice] or "(%s)" % want[choice] not in note:
            problems.append("%s: source %r" % (choice, x.get("standInSourceTr")))
        for bad in ("tasarımcının seçimi", "yapmak yeterli", "değişkeninin değerini"):
            if bad in note:
                problems.append("%s: the note still says %r" % (choice, bad))
        for good in ("Claude'a haber verin; fontları yeniden yoklayıp temeli günceller",
                     "font-family/sans değişkenini elle değiştirmeyin",
                     "Kod zaten önce Kavruk Sans ailesini çağırıyor"):
            if good not in note:
                problems.append("%s: the note lacks %r" % (choice, good[:40]))
    if cases["assumption"].get("reason") != noted["assumptions"][0]["reason"]:
        problems.append("the assumption's reason is not carried")
    if "sizin seçiminiz" in cases["assumption"]["noteTr"] or "sizin seçiminiz" in cases["proposed"]["noteTr"]:
        problems.append("a stand-in nobody named is called the designer's choice")
    # an assumption about another stand-in value does not relabel this one
    other = copy.deepcopy(noted)
    other["fonts"]["families"][idx]["standIn"] = "Inter"
    other["assumptions"] = []
    if T.derive(other)["report"]["standIns"][0]["standInChoice"] != "designer":
        problems.append("a named stand-in without an entry must stay 'designer'")
    with tempfile.TemporaryDirectory() as d:          # the CLI summary names the source too
        f = Path(d) / "answers.json"
        f.write_text(json.dumps(noted), encoding="utf-8")
        code, out, _ = _cli("derive", f)
        if "stand-in: Kavruk Sans -> Archivo (assumption)" not in out:
            problems.append("CLI: %s" % [ln for ln in out.splitlines() if ln.startswith("stand-in")][:1])
    return not problems, "; ".join(problems[:3]) or "proposed, designer and assumption labelled by source; the " \
        "note sends the designer to Claude for a new probe"


def t_project_floor():
    """The owner's decision of 2026-12-08: the house floor stays 11px, and a project may lower it to 10px."""
    small = [{"token": "Responsive:font-size/overline/sm", "mode": None, "value": 10, "note": "smaller overline"}]
    base = _with(_answers("minimal-mono"), overrides=small)
    house = T.derive(base)["report"]["floor"]
    if house["policy"] != C.HOUSE_SMALL_TEXT_FLOOR or house["invariant"]["ok"]:
        return False, "10px under the house floor must fail the invariant: %s" % house["invariant"]
    if "layout.smallTextFloor" not in house["invariant"]["problems"][0]:
        return False, "the problem does not name the way out: %s" % house["invariant"]["problems"][0]
    low = _with(base, layout=dict(base.get("layout") or {}, smallTextFloor=10))
    if C.validate_answers(low):
        return False, "floor 10 does not validate: %s" % C.validate_answers(low)
    rep = T.derive(low)["report"]["floor"]
    if rep["policy"] != {"belowPx": 16, "floorPx": 10} or not rep["invariant"]["ok"]:
        return False, "floor 10: %s %s" % (rep["policy"], rep["invariant"])
    for bad in (9, 9.5, 12, "10"):
        if not C.validate_answers(_with(base, layout={"smallTextFloor": bad})):
            return False, "floor %r must be refused" % (bad,)
    kept = T.derive(low, {"smallTextFloor": dict(C.CLIENT01_SMALL_TEXT_FLOOR)})["report"]["floor"]["policy"]
    if kept != C.CLIENT01_SMALL_TEXT_FLOOR:
        return False, "a context floor must win over the answer: %s" % kept
    return None


TESTS = [
    ("TY-01", "type: Client-01 tokens and styles reproduced exactly", t_client01_exact),
    ("TY-02", "type: house policy differs from Client-01 only where listed", t_client01_house),
    ("TY-03", "type: Kavruk (Fraunces + Kavruk Sans with a stand-in)", t_kavruk),
    ("TY-04", "type: Paralel (IBM Plex, technical, compact)", t_paralel),
    ("TY-05", "type: Minimal Mono (Inter only)", t_minimal_mono),
    ("TY-06", "type: font reader on synthetic TTF/OTF/TTC/WOFF bytes", t_parser_synthetic),
    ("TY-07", "type: font reader on local system fonts (read-only)", t_parser_system_fonts),
    ("TY-08", "type: stand-in table, pick rule and character order", t_standins),
    ("TY-09", "type: weight options, snapping and probed style names", t_weights),
    ("TY-10", "type: overrides applied and rejected", t_overrides),
    ("TY-11", "type: small-text floor, invariant and large text", t_floor),
    ("TY-12", "type: CLI commands and exit codes", t_cli),
    ("TY-13", "type: Client-01 CSS byte-identical from derived tokens", t_css_roundtrip),
    ("TY-14", "type: synthetic brands through cw_tailwind", t_css_brands),
    ("TY-15", "type: description lint, WEB syntax, scopes, house order", t_lint_order),
    ("TY-16", "type: Figma font probe (JS mock) and apply_probe", t_probe),
    ("TY-17", "type: report data and the Turkish scale table", t_report),
    ("TY-18", "type: the checks catch broken parts", t_checks_catch),
    ("TY-19", "type: Display/XL fit measurement and verdict (T-C14)", t_fit),
    ("TY-20", "type: a cut probe list counts as unknown; optical-size prefixes (defect 5)", t_probe_cut),
    ("TY-21", "type: a stand-in is labelled by its real source; the note gives the probe-again path", t_standin_source),
    ("TY-22", "type: a size under the floor is a problem; layout.smallTextFloor lowers the floor to 10px", t_project_floor),
]


if __name__ == "__main__":
    failed = 0
    for tid, title, fn in TESTS:
        try:
            res = fn()
            ok, detail = (True, "") if res is None else res
        except Exception as e:  # noqa: BLE001
            ok, detail = False, "raised %s: %s" % (type(e).__name__, e)
        failed += not ok
        print("%-6s %s  %s: %s" % (tid, "PASS" if ok else "FAIL", title, detail))
    sys.exit(1 if failed else 0)
