"""Checks and report: cw_check.py and cw_report.py (BLUEPRINT task "checks").

On the Client-01 fixture every check passes except the documented exceptions (references/checks.md section 6). For
every check, a deliberately broken copy of the fixture proves that it fires, and the Client-01 exceptions disappear
when their fix hints are applied. Each test returns (ok, detail); run_tests.py collects TESTS.
"""
import copy
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
import cw_common as C  # noqa: E402
import cw_check as K  # noqa: E402
import cw_report as R  # noqa: E402
import cw_tailwind as T  # noqa: E402

CLIENT01 = TESTS_DIR / "fixtures" / "client01"
CHECKS_MD = SKILL_DIR / "references" / "checks.md"
CHECK_PY = SCRIPTS_DIR / "cw_check.py"
REPORT_PY = SCRIPTS_DIR / "cw_report.py"
_cache = {}


# ---------------------------------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------------------------------

def _client01():
    if "model" not in _cache:
        _cache["model"] = C.load_json(CLIENT01 / "model.json")
    return copy.deepcopy(_cache["model"])


def _answers():
    if "answers" not in _cache:
        _cache["answers"] = C.load_json(CLIENT01 / "answers.json")
    return copy.deepcopy(_cache["answers"])


def _coll(m, name):
    return next(c for c in m["collections"] if c["name"] == name)


def _var(m, coll, name):
    for v in _coll(m, coll)["variables"]:
        if v["name"] == name:
            return v
    raise KeyError("%s:%s" % (coll, name))


def _style(m, name, key="textStyles"):
    return next(s for s in m[key] if s["name"] == name)


def _sub(obj, old, new, key="description"):
    """Replace text in a description; fails loudly when the fixture wording has changed."""
    if old not in (obj.get(key) or ""):
        raise AssertionError("fixture text %r not found in %s" % (old, obj.get("name")))
    obj[key] = obj[key].replace(old, new, 1)


def _alias(name, coll="Primitives"):
    return {"alias": "%s:%s" % (coll, name)}


def _set(m, coll, name, mode, value):
    _var(m, coll, name)["values"][mode] = value


def _key(f):
    return f["severity"], f["item"], f["message"]


def _row(res, cid):
    return next(r for r in res["checks"] if r["id"] == cid)


def _baseline(cid, answers):
    k = ("base", cid, answers)
    if k not in _cache:
        res = K.run_checks(_client01(), answers=_answers() if answers else None, only=[cid])
        _cache[k] = {_key(f) for f in _row(res, cid)["findings"]}
    return _cache[k]


def _fires(cid, mutate, sev="error", needle=None, answers=False, **kw):
    """Mutate a copy of the Client-01 model, run one check, and expect a new finding of severity sev (one the
    unmutated fixture does not have) whose item or message contains needle."""
    m = _client01()
    mutate(m)
    res = K.run_checks(m, answers=_answers() if answers else None, only=[cid], **kw)
    row = _row(res, cid)
    base = _baseline(cid, answers)
    new = [f for f in row["findings"] if f["severity"] == sev and _key(f) not in base and
           (needle is None or needle in "%s %s" % (f["item"], f["message"]))]
    if new:
        return True, "%s: %s" % (new[0]["item"], new[0]["message"][:110])
    return False, "%s did not fire %s%s (status %s: %s)" % (
        cid, sev, (" on %r" % needle) if needle else "", row["status"],
        "; ".join(f["message"][:70] for f in row["findings"][:2]) or "no findings")


def _statuses(res, levels=("error", "warn")):
    return {r["id"]: r["status"] for r in res["checks"] if r["status"] in levels}


def _cli(script, *args):
    p = subprocess.run([sys.executable, str(script)] + [str(a) for a in args], capture_output=True, text=True,
                       timeout=120)
    return p.returncode, p.stdout, p.stderr


# ---------------------------------------------------------------------------------------------------------------
# Mutations: one broken variant per check (cw_check section 5 of references/checks.md)
# ---------------------------------------------------------------------------------------------------------------

def _m_k03(m):
    _set(m, "Primitives", "spacing/24", "Value", 25)


def _m_k15(m):
    _var(m, "Theme", "surface/page")["web"] = "var(--bg-page)"


def _m_twf(m):
    _var(m, "Theme", "text/primary")["web"] = "var(--text-color-body-md)"     # text-body-md: a colour and a size


def _m_figl1(m):
    vs = _coll(m, "Primitives")["variables"]
    vs.append(vs.pop(0))                                                      # color/white after the last group


def _m_k14(m):
    vs = _coll(m, "Primitives")["variables"]
    i = next(k for k, v in enumerate(vs) if v["name"] == "color/neutral/50")
    j = next(k for k, v in enumerate(vs) if v["name"] == "color/neutral/100")
    vs[i], vs[j] = vs[j], vs[i]


def _m_figl2(m):
    _var(m, "Theme", "surface/page")["scopes"] = ["ALL_FILLS"]


def _m_d31(m):
    _var(m, "Theme", "surface/page")["hidden"] = True


def _m_col1(m):
    _set(m, "Theme", "text/secondary", "Light", {"r": 0.3, "g": 0.3, "b": 0.3, "a": 1})


def _m_col1_theme(m):
    _set(m, "Theme", "text/secondary", "Light", _alias("text/primary", "Theme"))


def _m_tc04(m):
    _set(m, "Responsive", "padding/24", "Desktop", 24)


def _m_col2(m):
    vs = _coll(m, "Primitives")["variables"]
    extra = copy.deepcopy(_var(m, "Primitives", "color/neutral/800"))
    extra.update(name="color/neutral/950", web="var(--color-neutral-950)", description="#0A0A0A.",
                 values={"Value": C.hex_to_rgba("#0A0A0A")})
    vs.insert(vs.index(_var(m, "Primitives", "color/neutral/800")) + 1, extra)


def _m_k10(m):
    _sub(_var(m, "Theme", "surface/page"), "Default page background.", "Default page background, the <body> colour.")


def _m_k07(m):
    _var(m, "Primitives", "color/neutral/500")["description"] = \
        "Grey. Used by text/tertiary, text/placeholder, icon/secondary, field/border."


def _m_k06(m):
    _sub(_var(m, "Responsive", "padding/24"), "Mobile 20px = 1.25rem", "Mobile 20px = 1.3rem")


def _m_k09(m):
    _var(m, "Primitives", "spacing/24")["description"] += " Tailwind: p-6"


def _m_k11(m):
    _sub(_var(m, "Theme", "text/secondary"), "Supporting copy.", "Supporting copy; pairs with surface/nope.")


def _m_twe(m):
    _sub(_var(m, "Responsive", "padding/24"), "p-(--padding-24)", "p-(--padding-25)")


def _m_twe2(m):
    _sub(_style(m, "Body/MD"), "Tailwind: font-body text-body-md.", "Tailwind: font-body text-body-lg.")


def _m_k04(m):
    _set(m, "Responsive", "padding/24", "Mobile", _alias("spacing/24"))           # the ladder gives 20 on Mobile


def _m_k24(m):
    _set(m, "Responsive", "grid/column-width", "Desktop", 91)


def _m_lay13(m):
    _style(m, "Grid/Desktop 12", "gridStyles")["layoutGrids"][0]["gutterSize"] = 20


def _m_twm(m):
    _set(m, "Responsive", "scale/safe-height", "Desktop", 700)


def _m_tc01(m):
    m["textStyles"] = [s for s in m["textStyles"] if s["name"] != "Body/XS"]


def _m_tc02(m):
    _style(m, "Body/MD")["bound"]["fontSize"] = "Responsive:font-size/body/lg"


def _m_tc03(m):
    _style(m, "Body/MD")["fontSize"] = 17


def _m_tc05(m):
    _set(m, "Responsive", "font-size/body/sm", "Desktop", _alias("font-size/24"))   # Body/SM above Body/MD


def _m_tc06(m):
    _style(m, "Body/MD")["letterSpacing"] = {"unit": "PERCENT", "value": -7}


def _m_twn(m):
    m["codegen"]["smallTextFloor"] = None


def _m_tc13(m):
    m["codegen"]["smallTextFloor"] = {"sizePx": 14, "floorPx": 11}                # 12px loses its floor


def _m_k30(m):
    m["fonts"][0]["axes"] = {"opsz": {"min": 6, "default": 18, "max": 144, "inFigma": False}}


def _m_k29(m):
    m["fonts"][0]["availableInFigma"] = False                                     # and no stand-in recorded


def _m_col10(m):
    _set(m, "Theme", "text/secondary", "Light", _alias("color/neutral/400"))       # 2.58:1 on white


def _m_k19(m):
    _sub(_var(m, "Theme", "text/secondary"), "7.8:1 on white", "7.9:1 on white")


def _m_col11(m):
    _sub(_var(m, "Theme", "text/brand"), "32px and up", "24px and up")


def _m_col12(m):
    _set(m, "Theme", "selection/bg", "Light", _alias("color/white"))               # invisible on surface/page


def _m_col13(m):
    _sub(_var(m, "Theme", "text/brand"), "3.6:1 on white.", "3.6:1 on white. Readable at any size.")


def _m_col14(m):
    a, b = _var(m, "Theme", "action/primary/bg-hover"), _var(m, "Theme", "action/primary/bg-pressed")
    a["values"], b["values"] = b["values"], a["values"]


def _m_col20(m):
    _style(m, "Shadow/SM", "effectStyles")["layers"][0]["blur"] = 4                 # the description says 3px


def _m_twa(m):
    m["codegen"]["darkMode"] = {"strategy": "class", "selector": ".dark"}         # no Dark mode: the generator refuses


def _m_twb(m):
    _style(m, "Body/MD")["letterSpacing"] = {"unit": "PERCENT", "value": -7}          # no tracking primitive


MUTATIONS = [
    # (check id, what breaks, mutate, severity, needle)
    ("K-03", "spacing/24 holds 25", _m_k03, "error", "spacing/24"),
    ("K-15", "a WEB syntax off the house rule", _m_k15, "error", "surface/page"),
    ("TW-F", "text-body-md as both a colour and a size", _m_twf, "error", "text-body-md"),
    ("FIG-L1", "the colour group split in Primitives", _m_figl1, "warn", "Primitives"),
    ("K-14", "two neutral steps swapped", _m_k14, "warn", "Primitives"),
    ("FIG-L2", "ALL_FILLS on surface/page", _m_figl2, "error", "surface/page"),
    ("CW-D31", "a variable hidden from publishing", _m_d31, "error", "surface/page"),
    ("COL-1", "a raw colour in Theme", _m_col1, "error", "raw value"),
    ("T-C04", "a raw number in padding/24", _m_tc04, "error", "padding/24"),
    ("COL-2", "an unused primitive", _m_col2, "error", "neutral/950"),
    ("K-10", "a < in a description", _m_k10, "error", "surface/page"),
    ("K-07", "a colour primitive without its hex lead", _m_k07, "error", "neutral/500"),
    ("K-06", "a wrong rem in a statement", _m_k06, "error", "1.3rem"),
    ("K-09", "a Tailwind hint on a primitive", _m_k09, "error", "spacing/24"),
    ("K-11", "a cited name that does not exist", _m_k11, "error", "surface/nope"),
    ("TW-E", "a hint naming no declared variable", _m_twe, "error", "padding-25"),
    ("TW-E2", "a text-style hint for the wrong size", _m_twe2, "error", "Body/MD"),
    ("K-04", "a Mobile padding off the ladder", _m_k04, "error", "padding/24"),
    ("K-24", "a column width off the maths", _m_k24, "error", "Desktop"),
    ("LAY-13", "a static grid copy that disagrees", _m_lay13, "error", "Grid/Desktop 12"),
    ("TW-M", "a Desktop safe height off the house", _m_twm, "error", "safe height"),
    ("T-C01", "a missing text style", _m_tc01, "error", "Body/XS"),
    ("T-C02", "a style bound to another size", _m_tc02, "error", "Body/MD"),
    ("T-C03", "a style static off its token", _m_tc03, "error", "Body/MD"),
    ("T-C05", "a smaller style larger than its neighbour", _m_tc05, "error", "larger"),
    ("T-C06", "a letter spacing with no primitive", _m_tc06, "error", "Body/MD"),
    ("TW-N", "no small-text floor", _m_twn, "error", "floor"),
    ("T-C13", "12px loses its floor", _m_tc13, "error", "Body/XS"),
    ("K-30", "an opsz axis with optical sizing auto", _m_k30, "error", "opsz"),
    ("K-29", "a family not in Figma without a stand-in", _m_k29, "error", "stand-in"),
    ("COL-10", "text/secondary at 2.58:1", _m_col10, "error", "text/secondary"),
    ("K-19", "a ratio claim off by 0.1", _m_k19, "error", "7.9:1"),
    ("COL-11", "a large-text threshold of 24px", _m_col11, "error", "24px"),
    ("COL-12", "selection/bg equal to surface/page", _m_col12, "error", "surface/page"),
    ("COL-13", "an any-size claim at 3.6:1", _m_col13, "error", "text/brand"),
    ("COL-14", "hover and pressed swapped", _m_col14, "warn", "action/primary"),
    ("COL-20", "a shadow whose geometry the description does not state", _m_col20, "error", "geometry"),
    ("TW-A", "a model the generator refuses", _m_twa, "error", "refused"),
    ("TW-B", "a letter spacing the generator cannot map", _m_twb, "error", "Body/MD"),
]


def _mutation_test(cid, mutate, sev, needle):
    def fn():
        return _fires(cid, mutate, sev, needle)
    return fn


# ---------------------------------------------------------------------------------------------------------------
# Tests: the fixture, the catalogue, the special checks
# ---------------------------------------------------------------------------------------------------------------

def t_client01_exceptions():
    res = K.run_checks(_client01())
    got = _statuses(res)
    if got != K.client01_exceptions():
        return False, "Client-01 error/warn set %s, documented %s" % (got, K.client01_exceptions())
    others = {r["id"]: r["status"] for r in res["checks"] if r["id"] not in got and r["status"] not in ("pass", "info")}
    if others:
        return False, "unexpected statuses %s" % others
    with_answers = _statuses(K.run_checks(_client01(), answers=_answers()))
    want = dict(K.client01_exceptions(), **{"K-30": "error"})
    if with_answers != want:
        return False, "with answers.json %s, documented %s" % (with_answers, want)
    n = {r["id"]: len([f for f in r["findings"] if f["severity"] == r["status"]]) for r in res["checks"]
         if r["id"] in got}
    return True, "exceptions %s" % ", ".join("%s %s×%d" % (k, got[k], n[k]) for k in got)


def t_client01_documented():
    text = CHECKS_MD.read_text(encoding="utf-8")
    sec = text.split("## 6.", 1)[1].split("\n## ", 1)[0]
    rows = {m.group(1): (m.group(2), int(m.group(3))) for m in re.finditer(
        r"^\| ([A-Z]+-[A-Z0-9]+) \| (error|warn) \| (\d+) \|", sec, re.M)}
    want = dict(K.client01_exceptions(), **{"K-30": "error"})
    if {k: v[0] for k, v in rows.items()} != want:
        return False, "checks.md section 6 lists %s, the code %s" % ({k: v[0] for k, v in rows.items()}, want)
    res = K.run_checks(_client01(), answers=_answers())
    counts = {r["id"]: len([f for f in r["findings"] if f["severity"] in ("error", "warn")]) for r in res["checks"]}
    off = {k: (v[1], counts.get(k)) for k, v in rows.items() if counts.get(k) != v[1]}
    if off:
        return False, "documented finding counts differ (doc, run): %s" % off
    return True, "%d exceptions documented with matching counts" % len(rows)


def t_catalogue():
    text = CHECKS_MD.read_text(encoding="utf-8")
    entries = {m.group(1): m.group(2).strip() for m in re.finditer(r"^\*\*([A-Z]+-[A-Z0-9]+) · (.+?)\*\* \(", text,
                                                                    re.M)}
    ids = [c["id"] for c in K.CHECKS]
    problems = []
    if len(ids) != len(set(ids)):
        problems.append("duplicate ids in CHECKS")
    missing = [i for i in ids if i not in entries]
    extra = [i for i in entries if i not in ids]
    if missing or extra:
        problems.append("catalogue missing %s, extra %s" % (missing, extra))
    for c in K.CHECKS:
        if not (c["refs"] and c["fix"] and c["title"]):
            problems.append("%s lacks refs, fix or title" % c["id"])
        if c["id"] in entries and not c["title"].startswith(entries[c["id"]].split(" (")[0]):
            problems.append("%s title %r vs %r" % (c["id"], entries[c["id"]], c["title"]))
        if c["id"] not in R.TR_CHECK or c["id"] not in R.TR_FIX:
            problems.append("%s has no Turkish title or fix in cw_report" % c["id"])
    tested = {x[0] for x in MUTATIONS} | {"K-02", "CW-D18", "K-01", "TW-C"}
    if set(ids) - tested:
        problems.append("no broken variant for %s" % sorted(set(ids) - tested))
    return not problems, "; ".join(problems[:4]) or "%d checks catalogued, each with a broken variant" % len(ids)


def t_k02():
    m = _client01()
    del m["collections"][0]["modes"]                                 # the schema requires modes
    res = K.run_checks(m)
    skipped = [r["id"] for r in res["checks"] if r["status"] == "skipped"]
    if _row(res, "K-02")["status"] != "error" or len(skipped) != len(K.CHECKS) - 1:
        return False, "schema break: K-02 %s, %d skipped" % (_row(res, "K-02")["status"], len(skipped))
    ok, detail = _fires("K-02", lambda x: _set(x, "Theme", "text/secondary", "Light", _alias("color/neutral/650")),
                        "error", "neutral/650")
    if not ok:
        return False, "unknown alias: " + detail
    return True, "schema break skips %d checks; unknown alias: %s" % (len(skipped), detail[:80])


def t_d18():
    fig = _client01()
    fig["source"] = "spec"
    res = K.run_checks(fig, spec=_client01(), only=["CW-D18"])
    if _row(res, "CW-D18")["status"] != "error":
        return False, "a spec as the Figma model: %s" % _row(res, "CW-D18")["status"]
    res = K.run_checks(fig, only=["CW-D18"])
    if _row(res, "CW-D18")["status"] != "info":
        return False, "a spec alone should be info, got %s" % _row(res, "CW-D18")["status"]
    return True, "a spec in the round trip is an error; a spec alone is info"


def _figma_variant():
    fig = _client01()
    _set(fig, "Component", "control/height/md", "Value", 41)                      # value differs
    th = _coll(fig, "Theme")
    th["variables"] = [v for v in th["variables"] if v["name"] != "surface/subtle"]   # missing in Figma
    extra = copy.deepcopy(_var(fig, "Component", "tag/gap"))
    extra["name"] = "tag/gap-lg"                                                  # only in Figma
    _coll(fig, "Component")["variables"].append(extra)
    return fig


def t_round_trip():
    spec, fig = _client01(), _figma_variant()
    res = K.run_checks(fig, spec=spec, only=["K-01"])
    rows = res["roundTrip"]
    want = {("error", "Component:control/height/md", "value Value"), ("error", "Theme:surface/subtle", "exists"),
            ("warn", "Component:tag/gap-lg", "exists")}
    got = {(r["severity"], r["item"], r["field"]) for r in rows}
    if not want <= got:
        return False, "round trip rows %s, missing %s" % (sorted(got)[:5], sorted(want - got))
    if _row(res, "K-01")["status"] != "error":
        return False, "K-01 status %s" % _row(res, "K-01")["status"]
    synced = K.run_checks(fig, spec=spec, only=["K-01"], sync=True)
    if _row(synced, "K-01")["status"] != "warn":
        return False, "--sync should turn the differences into warnings, got %s" % _row(synced, "K-01")["status"]
    same = K.run_checks(_client01(), spec=_client01(), only=["K-01"])
    if same["roundTrip"] or _row(same, "K-01")["status"] != "pass":
        return False, "identical models: %d rows" % len(same["roundTrip"] or [])
    return True, "%d differences (value, missing, extra); --sync warns; identical models pass" % len(rows)


def t_round_trip_cli():
    with tempfile.TemporaryDirectory() as d:
        figp = Path(d) / "figma-model.json"
        C.save_json(figp, _figma_variant())
        code, out, err = _cli(CHECK_PY, CLIENT01 / "model.json", figp)
        if code != 1:
            return False, "exit %d (want 1): %s" % (code, (err or out)[-200:])
        if "Round trip (spec vs Figma): 3 differences" not in out or "SEV" not in out or \
                "Component:control/height/md" not in out:
            return False, "no diff table: %s" % out[:300]
        if len(out.encode("utf-8")) > 4096:
            return False, "output %d bytes" % len(out.encode("utf-8"))
        code2, out2, _ = _cli(CHECK_PY, CLIENT01 / "model.json", figp, "--sync", "--only", "K-01")
        if code2 != 0:
            return False, "--sync --only K-01 exit %d: %s" % (code2, out2[:200])
    return True, "diff table printed, exit 1; --sync exit 0"


def t_twc():
    m = _client01()
    g = T.generate(copy.deepcopy(m))
    with tempfile.TemporaryDirectory() as d:
        css, meta = Path(d) / "theme.css", Path(d) / "theme.css.meta.json"
        css.write_text(g["css"], encoding="utf-8")
        meta.write_text(json.dumps(C.normalise_numbers(g["meta"]), indent=1), encoding="utf-8")
        res = K.run_checks(m, css_path=str(css), meta_path=str(meta), only=["TW-C"])
        if _row(res, "TW-C")["status"] != "info":
            return False, "fresh files: %s %s" % (_row(res, "TW-C")["status"],
                                                 [f["message"] for f in _row(res, "TW-C")["findings"]][:2])
        css.write_text(g["css"] + "/* edited by hand */\n", encoding="utf-8")
        res = K.run_checks(m, css_path=str(css), meta_path=str(meta), only=["TW-C"])
        if _row(res, "TW-C")["status"] != "error":
            return False, "an edited CSS was not caught"
        css.unlink()
        res = K.run_checks(m, css_path=str(css), only=["TW-C"])
        msgs = [f["message"] for f in _row(res, "TW-C")["findings"]]
        if not any("missing" in x for x in msgs):
            return False, "a missing CSS was not caught: %s" % msgs
    return True, "fresh files info; a hand edit and a missing file are errors"


def t_twa_meta():
    m = _client01()
    with tempfile.TemporaryDirectory() as d:
        meta = Path(d) / "theme.css.meta.json"
        C.save_json(meta, {"selfCheck": {"checks": 12, "mismatches": 1,
                                         "issues": ["mismatch: --padding-24 Mobile 1.3rem != 1.25rem"]}})
        res = K.run_checks(m, meta_path=str(meta), only=["TW-A"])
        f = _row(res, "TW-A")["findings"]
        if _row(res, "TW-A")["status"] != "error" or "padding-24" not in f[0]["message"]:
            return False, "meta mismatch not passed through: %s" % [x["message"] for x in f]
        C.save_json(meta, {"selfCheck": {"checks": 12, "mismatches": 0, "issues": []}})
        res = K.run_checks(m, meta_path=str(meta), only=["TW-A"])
        f = _row(res, "TW-A")["findings"]
        if _row(res, "TW-A")["status"] != "info" or "12 self-checks" not in f[0]["message"]:
            return False, "clean meta not passed through: %s" % [x["message"] for x in f]
    res = K.run_checks(m, only=["TW-A"])
    msg = _row(res, "TW-A")["findings"][0]["message"]
    if not msg.startswith("693 self-checks"):
        return False, "in-memory self-check: %s" % msg
    return True, "meta selfCheck passed through (mismatch error, clean info); in memory: %s" % msg


def t_fixes():
    """The Client-01 exceptions disappear when their fix hints are applied."""
    problems, done = [], []

    def expect(cid, mutate, want, answers=False):
        m = _client01()
        mutate(m)
        res = K.run_checks(m, answers=_answers() if answers else None, only=[cid])
        st = _row(res, cid)["status"]
        (done if st in want else problems).append("%s %s" % (cid, st))

    def house_order(m):
        for c in m["collections"]:
            c["variables"] = C.house_sort(c["role"], c["variables"])
    expect("FIG-L1", house_order, ("pass",))
    expect("K-14", house_order, ("pass",))
    expect("LAY-13", lambda m: m.__setitem__("gridStyles", [g for g in m["gridStyles"]
                                                            if g["name"] == "Grid/Responsive"]), ("pass",))
    expect("T-C13", lambda m: m["codegen"].__setitem__("smallTextFloor", {"belowPx": 16, "floorPx": 11}), ("pass",))
    expect("K-30", lambda m: m["codegen"]["base"].__setitem__("fontOpticalSizing", "none"), ("pass",), answers=True)

    def option_a(m):
        _sub(_var(m, "Theme", "focus/ring"), "Keyboard focus outline: 2px wide, 2px offset.",
             "Keyboard focus outline: 2px wide, 2px offset. Do not place focusable content on surface/brand.")
        _sub(_var(m, "Theme", "selection/bg"), "Text selection highlight (::selection only).",
             "Text selection highlight (::selection only). Brand sections use selection:bg-inverse "
             "selection:text-inverse.")
        _sub(_var(m, "Theme", "action/ghost/bg-hover"), "Ghost button background on hover.",
             "Ghost button background on hover. Not on surface/muted.")
    expect("COL-12", option_a, ("info",))

    def name_surfaces(m):
        _sub(_var(m, "Theme", "text/brand"), "Orange accent text for large sizes only:",
             "Orange accent text for large sizes only on surface/page, surface/subtle, surface/muted and "
             "surface/raised:")
    expect("COL-10", name_surfaces, ("pass",))
    return not problems, ("not fixed: " + ", ".join(problems)) if problems else "fixed: " + ", ".join(done)


def t_accept():
    res = K.run_checks(_client01(), accept=["T-C13", "COL-10:text/brand"])
    st = _statuses(res)
    if "T-C13" in st or "COL-10" in st:
        return False, "accepted checks still fail: %s" % st
    f = _row(res, "T-C13")["findings"][0]
    if f["severity"] != "info" or f.get("accepted", {}).get("was") != "error":
        return False, "accepted finding: %s" % f
    m = _client01()
    m["meta"]["acceptedExceptions"] = [{"check": "LAY-13", "item": "Grid/Desktop 12",
                                        "reason": "kept for the live Client-01 file"}]
    res = K.run_checks(m, only=["LAY-13"])
    sev = sorted(f["severity"] for f in _row(res, "LAY-13")["findings"])
    if sev != ["info", "warn", "warn"]:
        return False, "meta.acceptedExceptions: %s" % sev
    acc = [f for f in _row(res, "LAY-13")["findings"] if f.get("accepted")]
    if acc[0]["accepted"]["reason"] != "kept for the live Client-01 file":
        return False, "reason lost: %s" % acc[0]
    return True, "--accept turns findings into info with the old severity; meta exceptions match by item"


def t_contrast():
    ctx = K.Ctx(_client01())
    rows = {(r["fg"], r["bg"]): r for r in K.contrast_matrix(ctx)}
    want = {("text/secondary", "surface/page"): ("7.81:1", "pass"),
            ("text/tertiary", "surface/muted"): ("4.35:1", "placement"),
            ("text/disabled", "surface/page"): ("2.58:1", "exempt"),
            ("border/default", "surface/page"): ("1.26:1", "exempt"),
            ("text/brand", "surface/page"): ("3.60:1", "warn"),
            ("text/brand-strong", "surface/inverse"): ("4.02:1", "large"),
            ("overlay/hairline", "surface/page"): ("1.25:1", "exempt")}
    bad = {k: (C.ratio_text(rows[k]["ratio"], 2), rows[k]["verdict"]) for k in want if k in rows and
           (C.ratio_text(rows[k]["ratio"], 2), rows[k]["verdict"]) != want[k]}
    bad.update({k: "missing" for k in want if k not in rows})
    if bad:
        return False, "matrix rows differ: %s" % bad
    lt = K.large_text_threshold(ctx)
    if (lt["sizePx"], lt["minHeightPx"], round(lt["exactPx"], 2)) != (32.0, 480, 29.25):
        return False, "large text %s" % lt
    aaa = K.run_checks(_client01(), target="AAA", only=["COL-10"])
    if _row(aaa, "COL-10")["status"] != "error":
        return False, "AAA: text/tertiary 4.74:1 must fail 7:1"
    return True, "%d pairs; known ratios and verdicts; 32px from 480px tall; AAA fails 4.74:1" % len(rows)


def t_dark():
    m = T.example_model(dark=True)
    base = K.run_checks(m, only=["COL-10"])
    _set(m, "Theme", "text/primary", "Dark", _alias("color/neutral/900"))         # equals the Dark page
    res = K.run_checks(m, only=["COL-10"])
    old = {_key(f) for f in _row(base, "COL-10")["findings"]}
    new = [f for f in _row(res, "COL-10")["findings"] if _key(f) not in old]
    if not new or "(Dark)" not in new[0]["item"] or "text/primary" not in new[0]["item"]:
        return False, "a Dark-only failure was not reported per mode: %s" % [f["item"] for f in new]
    ctx = K.Ctx(m)
    modes = {r["mode"] for r in K.contrast_matrix(ctx)}
    if modes != {"Light", "Dark"}:
        return False, "matrix modes %s" % modes
    return True, "matrix per mode; Dark-only failure: %s" % new[0]["message"][:60]


def t_cli():
    problems = []
    code, out, _ = _cli(CHECK_PY, "--help")
    if code != 0 or "--accept" not in out or "--sync" not in out:
        problems.append("--help exit %d" % code)
    code, out, _ = _cli(CHECK_PY, "--list")
    if code != 0 or len(out.strip().splitlines()) != len(K.CHECKS):
        problems.append("--list %d lines" % len(out.strip().splitlines()))
    code, out, _ = _cli(CHECK_PY, "--selftest")
    if code != 0 or not out.startswith("PASS"):
        problems.append("--selftest: %s" % out[:120])
    code, out, _ = _cli(CHECK_PY, CLIENT01 / "model.json")
    if code != 1 or "T-C13" not in out or len(out.encode("utf-8")) > 4096:
        problems.append("Client-01 run exit %d, %d bytes" % (code, len(out.encode("utf-8"))))
    accept = []
    for cid in K.client01_exceptions():
        accept += ["--accept", cid]
    code, out, _ = _cli(CHECK_PY, CLIENT01 / "model.json", *accept)
    if code != 0:
        problems.append("all Client-01 exceptions accepted: exit %d: %s" % (code, out[:160]))
    code, out, _ = _cli(CHECK_PY, CLIENT01 / "model.json", "--accept", "T-C13", "--fail-on", "warn")
    if code != 1:
        problems.append("--fail-on warn exit %d" % code)
    code, out, _ = _cli(CHECK_PY, CLIENT01 / "model.json", "--json", "--only", "COL-")
    try:
        j = json.loads(out)
        if {c["id"] for c in j["checks"]} != {c["id"] for c in K.CHECKS if c["id"].startswith("COL-")}:
            problems.append("--only COL- ran %s" % [c["id"] for c in j["checks"]])
        if j["format"] != "msay-checks/1" or len(out.encode("utf-8")) > 4096:
            problems.append("--json format or size")
    except ValueError as e:
        problems.append("--json is not JSON: %s" % e)
    code, out, err = _cli(CHECK_PY, "/nonexistent/model.json")
    if code != 2:
        problems.append("missing file exit %d" % code)
    code, out, err = _cli(CHECK_PY, CLIENT01 / "answers.json")
    if code != 2:
        problems.append("a non-model file exit %d" % code)
    with tempfile.TemporaryDirectory() as d:
        outp = Path(d) / "checks.json"
        code, out, _ = _cli(CHECK_PY, CLIENT01 / "model.json", "--out", outp, "--verbose")
        full = C.load_json(outp) if outp.exists() else {}
        if code != 1 or len(full.get("checks") or []) != len(K.CHECKS):
            problems.append("--out wrote %d checks" % len(full.get("checks") or []))
    return not problems, "; ".join(problems) or "help, list, selftest, exit 0/1/2, under 4 KB, json, only, out, " \
                                                 "accept, fail-on"


# ---------------------------------------------------------------------------------------------------------------
# Tests: the report
# ---------------------------------------------------------------------------------------------------------------

def _report(**kw):
    text, d = R.build_report(_client01(), answers=_answers(), date="2026-12-04", **kw)
    return text, d


def t_report():
    text, d = _report()
    problems = [t for t in R.SECTION_TITLES if t not in text]
    sec4 = text.split("## 4. Kontrast", 1)[1].split("\n## 5.", 1)[0]
    ratios = re.findall(r"\| (\d+\.\d+):1 \|", sec4)
    if not ratios or any(len(x.split(".")[1]) != 2 for x in ratios):
        problems.append("contrast ratios without 2 decimals")
    if len(ratios) != len(K.contrast_matrix(d.ctx)) + 3:                # the matrix plus the three D25 rows
        problems.append("contrast rows %d vs matrix %d" % (len(ratios), len(K.contrast_matrix(d.ctx))))
    for want in ("| `text/tertiary` | `surface/muted` | metin | 4.35:1 | yerleşim kuralı: bu yüzeyde kullanılmaz |",
                 "| `text/disabled` | `surface/page` | muaf (devre dışı) | 2.58:1 | muaf |",
                 "| `color/orange/500` | #FF6900 | kimlik: Orange, tarif (en yakın Tailwind rengi) |",
                 "| Body/XS | Google Sans Flex | 300 | 12/16 · 0.75rem | 12/16 · 0.75rem | 12/16 · 0.75rem | 0% (0em) | — "
                 "| max(0.75rem, 11px) |",
                 "| Desktop | 12 | 48px · 3rem | 24px · 1.5rem | 90px · 5.625rem | 1344px · 84rem |",
                 "| `padding/24` | 24px · 1.5rem | 24px · 1.5rem | 20px · 1.25rem |",
                 "| `control/radius` | 9999px | `calc(infinity * 1px)` | CORNER_RADIUS |",
                 "Self-check: 693 kontrol, 0 uyuşmazlık, 0 sorun",
                 "`col-span-full tablet:col-span-6`",
                 "1200×480: Body/SM 10.5px görünüyor, 11px tabanının altında",
                 "- **Ekrandaki boyut sırası** (hata, 8 bulgu; ilki ",
                 "| T-C13 | Ekrandaki boyut sırası | hata (8 bulgu) | ",
                 "## Ek: Kural ve kontrol kodları",
                 "| D30 | 11px'in altında metin olmaz; küçük stil büyüğünden büyük görünmez. İsterseniz proje bu sınırı 10px'e "
                 "indirebilir |",
                 "16 sayfa, bu sırayla; hepsinin kanvası #111111 (3 ayraç dahil):",
                 "### 8.1 Varsayımlar\n\nKayıtlı varsayım yok.",
                 "### 8.2 Ajans varsayılanları\n\nHiçbir alan ajans varsayılanıyla doldurulmadı."):
        if want not in text:
            problems.append("missing %r" % want[:60])
    # Self-review items 1 and 2: no claim the files cannot back (who chose a value; an exception for the dividers).
    for bad in ("tasarımcının cevabından geldi", "Her alan", "ayraç hariç", "tuvali"):
        if bad in text:
            problems.append("the report still says %r" % bad)
    if not all(ch in text for ch in "çğıöşü"):
        problems.append("Turkish characters missing")
    return not problems, "; ".join(problems[:4]) or "11 sections, %d contrast rows at 2 decimals, %d lines" % (
        len(ratios), text.count("\n"))


def t_report_sidecar():
    side = {"format": R.SIDECAR_FORMAT,
            "parts": {"layout": {"a11y": {"linesTr": ["Ölçekleme notu: kök görüntü alanıyla büyür."]},
                                 "pageContainer": {"css": ".page-container { max-width: 90rem; }"},
                                 "defaultsUsed": ["density"]},
                      "type": {"notesTr": ["Tip notu: optik boyut kapalı."], "warnings": ["a type warning"]},
                      "color": {"warnings": [{"code": "brand-page", "text": "x", "tr": "Marka rengi sayfaya yakın."}]}},
            "openItems": ["Logo dosyası bekleniyor."], "notes": ["Toplantı notu."]}
    m = _client01()
    m["meta"]["acceptedExceptions"] = [{"check": "LAY-13", "item": "", "reason": "Client-01 canlı dosyası"}]
    text, d = R.build_report(m, answers=_answers(), sidecar=side, date="2026-12-04")
    problems = [w for w in ("Ölçekleme notu: kök görüntü alanıyla büyür.", "- Tip notu: optik boyut kapalı.",
                            "- Marka rengi sayfaya yakın.", "(type modülü, İngilizce) a type warning",
                            "- Logo dosyası bekleniyor.", "- Toplantı notu.", ".page-container { max-width: 90rem; }",
                            "| Yoğunluk | `density` | balanced |",
                            "**Statik grid kopyaları** `grid Grid/Desktop 12`: Client-01 canlı dosyası (önceki önem: uyarı)",
                            "| LAY-13 | Statik grid kopyaları |")
                if w not in text]
    return not problems, ("missing " + "; ".join(p[:50] for p in problems[:3])) if problems else \
        "module notes, warnings, open items, defaults and accepted exceptions reported"


def t_report_round_trip():
    text, d = R.build_report(_client01(), built=_figma_variant(), answers=_answers(), date="2026-12-04")
    problems = []
    if "| Gidiş-dönüş (spec ↔ Figma) | 3 fark (10. bölüm) |" not in text:
        problems.append("no round-trip row")
    if "- **Gidiş-dönüş: spec ve Figma** (hata" not in text:
        problems.append("the round trip is not in the open items")
    if "| K-01 | Gidiş-dönüş: spec ve Figma | hata (3 bulgu) |" not in text.split(R.APPENDIX_TITLE, 1)[-1]:
        problems.append("the appendix does not list K-01 with its result")
    if "| `control/height/md` | 41px |" not in text:
        problems.append("tables do not come from the Figma model")
    return not problems, "; ".join(problems) or "summary row, K-01 open item, tables from the Figma model"


def t_report_defaults():
    answers = {"format": "msay-answers/1", "project": {"name": "Test Studio"}}
    text, d = R.build_report(_client01(), answers=answers, date="2026-12-04")
    sec = text.split("## 8. Varsayımlar ve varsayılanlar", 1)[1].split("\n## 9.", 1)[0]
    full, used = C.apply_defaults(answers)
    # a default that leaves the field empty (no Figma file key yet, no overrides) says nothing and gets no row
    empty = [u for u in used if R._get_path(full, u) in (None, [], {}, "")]
    used = [u for u in used if u not in empty]
    missing = [u for u in used if "`%s`" % u not in sec]
    shown_empty = [u for u in empty if "`%s`" % u in sec]
    if not used or missing or shown_empty or "overrides" not in empty or "layout.referenceWidths" not in used \
            or "layout.pageMargin" in used or "`layout`" in sec:
        return False, "defaults used %d, missing in the report %s, empty ones shown %s" % (
            len(used), missing[:4], shown_empty[:4])
    unlabelled = [u for u in used if R.default_label(u, answers) == u]
    if unlabelled:
        return False, "defaults without a Turkish label: %s" % unlabelled[:4]
    fam = {"fonts": {"families": [{"family": "Inter"}]}}
    want = {("fonts.families[0].webLicense", "Inter: web lisansı"),
            ("fonts.families[3].class", "Font ailesi 4: font sınıfı"),
            ("layout.referenceWidths.Desktop", "Referans genişlikler: Desktop"),
            ("some.unknown.path", "some.unknown.path")}
    wrong = [(p, R.default_label(p, fam)) for p, label in want if R.default_label(p, fam) != label]
    if wrong:
        return False, "label fallbacks wrong: %s" % wrong
    return True, "%d defaults listed with Turkish labels and values; 4 label fallbacks right" % len(used)


def t_report_cli():
    problems = []
    code, out, _ = _cli(REPORT_PY, "--help")
    if code != 0 or "--sidecar" not in out:
        problems.append("--help exit %d" % code)
    code, out, _ = _cli(REPORT_PY, "--selftest")
    if code != 0 or not out.startswith("PASS"):
        problems.append("--selftest: %s" % out[:120])
    with tempfile.TemporaryDirectory() as d:
        rep = Path(d) / "FOUNDATION-REPORT.md"
        code, out, err = _cli(REPORT_PY, CLIENT01 / "model.json", "--answers", CLIENT01 / "answers.json", "--out", rep,
                              "--date", "2026-12-04")
        if code != 1 or not rep.exists():
            problems.append("Client-01 report exit %d (want 1: T-C13 and K-30 errors): %s" % (code, (err or out)[:160]))
        elif "## 11. Sonraki adımlar" not in rep.read_text(encoding="utf-8"):
            problems.append("report incomplete")
        if len(out.encode("utf-8")) > 4096:
            problems.append("CLI output %d bytes" % len(out.encode("utf-8")))
        chk = Path(d) / "checks.json"
        _cli(CHECK_PY, CLIENT01 / "model.json", "--out", chk)
        code, out, err = _cli(REPORT_PY, CLIENT01 / "model.json", "--checks", chk, "--out", rep)
        if code != 1 or "checks: 1 error" not in out:
            problems.append("--checks file: exit %d %s" % (code, out[:120]))
        code, out, err = _cli(REPORT_PY, CLIENT01 / "model.json", "--checks", CLIENT01 / "answers.json", "--out", rep)
        if code != 2:
            problems.append("a wrong --checks file exit %d" % code)
        code, out, err = _cli(REPORT_PY, CLIENT01 / "model.json", "--date", "4 Dec", "--out", rep)
        if code != 2:
            problems.append("a bad --date exit %d" % code)
    code, out, err = _cli(REPORT_PY, "/nonexistent/model.json")
    if code != 2:
        problems.append("missing model exit %d" % code)
    return not problems, "; ".join(problems) or "help, selftest, write, --checks, exit 1/2, compact output"


def t_report_broken_model():
    m = _client01()
    del m["collections"][0]["modes"]
    text, d = R.build_report(m, date="2026-12-04")
    if "Model şemaya uymuyor" not in text or "## 10. Açık konular" not in text or "K-02" not in text:
        return False, "a broken model should still give the summary and the open items"
    return True, "a schema failure is reported, not a crash"


def _m_k06_ratio(m):
    _sub(_var(m, "Theme", "text/danger"), "4.8:1 on white", "5.8:1 on white")


def _k0607_errors(m):
    res = K.run_checks(m, only=["K-06", "K-07"])
    return ["%s %s" % (f["item"], f["message"]) for r in res["checks"] for f in r["findings"] if f["severity"] == "error"]


def _sync_edits(m):
    """The edits a designer makes in Figma that a sync takes in (defect 9): a darker orange, text/secondary moved to
    black, a larger body size on Desktop, and the real family set on a variable that held a stand-in."""
    _set(m, "Primitives", "color/orange/600", "Value", {"r": 0.6, "g": 0.25, "b": 0.05, "a": 1})
    _set(m, "Theme", "text/secondary", "Light", _alias("color/black"))
    _set(m, "Responsive", "font-size/body/md", "Desktop", _alias("font-size/18"))
    f = m["fonts"][0]
    f["standIn"], f["availableInFigma"] = "Inter", False
    v = _var(m, "Primitives", "font-family/sans")
    v["description"] = ("Inter stands in for %s, which is not available in Figma yet; when it is, ask Claude to probe "
                        "the fonts again and update the foundation. " % f["family"]) + v["description"]


def t_refresh():
    """cw_check.refresh_model rewrites exactly the stated values K-06/K-07 check; the rest of each text stays."""
    base = _client01()
    m = _client01()
    _sync_edits(m)
    before = _k0607_errors(m)
    if len(before) < 4:
        return False, "the edits should break the statements first: %s" % before[:3]
    m2, changes, notes = K.refresh_model(m)
    after = _k0607_errors(m2)
    if after:
        return False, "left after refresh: %s" % after[:3]
    names = {n for _, n in changes}
    for need in ("color/orange/600", "text/brand", "font-size/body/md", "Body/MD", "font-family/sans"):
        if need not in names:
            return False, "%s not refreshed: %s" % (need, sorted(names)[:12])
    f = m2["fonts"][0]
    if f["standIn"] is not None or f["availableInFigma"] is not True or not notes:
        return False, "fonts[] not updated: %s %s" % (f, notes)
    if _var(m2, "Primitives", "font-family/sans")["description"] != _var(base, "Primitives", "font-family/sans")["description"]:
        return False, "the stand-in sentence is not dropped cleanly"
    d = _var(m2, "Theme", "text/brand")["description"]
    if not d.startswith(_var(base, "Theme", "text/brand")["description"][:60]) or "3.6:1 on white" in d:
        return False, "text/brand: %s" % d[-90:]
    _, again, _ = K.refresh_model(m2)
    if again:
        return False, "a second refresh changed %s" % again[:3]
    _, untouched, _ = K.refresh_model(base)
    if untouched:
        return False, "refresh changed the unedited fixture: %s" % untouched[:3]
    return True, "%d K-06/K-07 errors -> 0; %d descriptions rewritten; idempotent" % (len(before), len(changes))


def t_refresh_cli():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        m = _client01()
        _sync_edits(m)
        src = Path(tmp) / "model.json"
        C.save_json(src, m)
        code, out, err = _cli(SCRIPTS_DIR / "cw_figma.py", "refresh", src, "--out", Path(tmp) / "refreshed.json")
        if code != 0 or "next: cw_figma.py build" not in out or "theme" not in out or len(out) > 4000:
            return False, "refresh exit %s: %s %s" % (code, out[-200:], err[-200:])
        code2, out2, _ = _cli(SCRIPTS_DIR / "cw_figma.py", "refresh", Path(tmp) / "refreshed.json")
        if code2 != 0 or "nothing to change" not in out2:
            return False, "second refresh exit %s: %s" % (code2, out2[-160:])
        broken = _client01()
        _sync_edits(broken)
        # a numeric primitive is not a refresh statement: its name states the value (K-03), so it stays an error
        _sub(_var(broken, "Primitives", "spacing/24"), "24px · 1.5rem", "26px · 1.625rem")
        C.save_json(src, broken)
        code3, out3, _ = _cli(SCRIPTS_DIR / "cw_figma.py", "refresh", src, "--out", Path(tmp) / "r3.json")
        if code3 != 1 or "cannot rewrite" not in out3 or "spacing/24" not in out3:
            return False, "a statement refresh cannot rewrite should exit 1, got %s: %s" % (code3, out3[-200:])
        code4, _, _ = _cli(SCRIPTS_DIR / "cw_figma.py", "refresh", Path(tmp) / "missing.json")
        if code4 != 2:
            return False, "a missing model should exit 2, got %s" % code4
    return True, "exit 0 with the chunks to send, 0 on a second run, 1 with a statement left, 2 on a missing file"


def t_tc03_numeric():
    """A family that names its styles by number (TWK Lausanne Pan: 400, 500, 600): a style named by its role weight
    passes T-C03, and a number of another weight still warns."""
    import cw_type

    def named(mutate):
        m = _client01()
        for s in m["textStyles"]:
            w, _ = cw_type.weight_of_style(s["fontStyle"])
            s["fontStyle"] = str(w)
        mutate(m)
        row = _row(K.run_checks(m, only=["T-C03"]), "T-C03")
        return [f for f in row["findings"] if "does not name weight" in f["message"]]

    ok = named(lambda m: None)
    if ok:
        return False, "numeric style names warn: %s %s" % (ok[0]["item"], ok[0]["message"][:90])
    off = named(lambda m: _style(m, "Body/MD").__setitem__("fontStyle", "900"))
    if [f["item"] for f in off] != ["style Body/MD"]:
        return False, "a style named 900 at another weight: %s" % [f["item"] for f in off]
    return True, "21 styles named by their weight pass; Body/MD named 900 warns"


def t_tc01_no_mono():
    """The owner's decision of 2026-12-07: a project that names no monospace family has five roles and 19 styles, with
    no mono token, no Mono style and no mono font in the CSS. T-C01 passes for it with and without the answers; a
    project that does name a monospace family and loses its mono role still gets a finding."""
    import cw_model
    ans = C.load_json(TESTS_DIR.parent / "assets" / "example-answers" / "minimal-mono.json")
    m = cw_model.build(ans, checks=False)["model"]
    names = [x["name"] for x in m["textStyles"]]
    resp = [v["name"] for c in m["collections"] if c["role"] == "responsive" for v in c["variables"]]
    if len(names) != 19 or [n for n in names if n.startswith("Mono/")] or [n for n in resp if "/mono" in n]:
        return False, "minimal-mono: %d styles, mono items %s" % (len(names), [n for n in names + resp if "ono" in n])
    if C.validate_model(m, strict=True):
        return False, "the five-role model does not validate: %s" % C.validate_model(m, strict=True)[:2]
    for answers in (None, ans):
        res = K.run_checks(m, answers=copy.deepcopy(answers) if answers else None)
        bad = [(r["id"], f["message"][:70]) for r in res["checks"] for f in r["findings"]
               if f["severity"] in ("error", "warn")]
        if bad:
            return False, "five roles %s the answers: %s" % ("with" if answers else "without", bad[:3])
    css = T.generate(dict(copy.deepcopy(m), source="figma-verified"))["css"]    # D18: never from a spec model
    if "--font-mono" in css or "text-mono" in css or "--text-body-md" not in css:
        return False, "the CSS of a five-role project still has a mono font or mono utilities"
    c01 = _client01()
    c01["textStyles"] = [x for x in c01["textStyles"] if not x["name"].startswith("Mono/")]
    for c in c01["collections"]:
        if c["role"] == "responsive":
            c["variables"] = [v for v in c["variables"] if "/mono" not in v["name"]]
    row = _row(K.run_checks(c01, only=["T-C01"]), "T-C01")
    if not [f for f in row["findings"] if f["severity"] == "warn" and "mono role is absent" in f["message"]]:
        return False, "Client-01 names Google Sans Code: a lost mono role must be a finding, got %s" % row["status"]
    return True, "19 styles, 48 type tokens and no mono CSS without a monospace family; a lost mono role warns"


TESTS = [
    ("CK-T-C01-no-mono", "T-C01: five roles and 19 styles without a monospace family", t_tc01_no_mono),
    ("CK-T-C03-numeric", "T-C03 accepts a family that names its styles by number", t_tc03_numeric),
    ("CK-client01", "Client-01: only the documented exceptions fail", t_client01_exceptions),
    ("CK-client01-doc", "checks.md section 6 matches the code and the run", t_client01_documented),
    ("CK-catalogue", "every check catalogued, translated and broken once", t_catalogue),
    ("CK-K-02", "K-02 fires on a schema break and on an unknown alias", t_k02),
    ("CK-CW-D18", "CW-D18: a spec as the Figma model", t_d18),
    ("CK-K-01", "K-01 round trip: value, missing, extra, --sync", t_round_trip),
    ("CK-K-01-cli", "round-trip diff table on the command line", t_round_trip_cli),
] + [("CK-" + cid, "%s fires: %s" % (cid, what), _mutation_test(cid, fn, sev, needle))
     for cid, what, fn, sev, needle in MUTATIONS] + [
    ("CK-COL-1b", "COL-1 fires on a Theme-to-Theme alias",
     lambda: _fires("COL-1", _m_col1_theme, "error", "Theme-to-Theme")),
    ("CK-FIG-L1b", "FIG-L1 is an error for a spec model",
     lambda: _fires("FIG-L1", lambda m: m.__setitem__("source", "spec"), "error", "Responsive")),
    ("CK-K-30b", "K-30 fires from answers.json (Client-01 R3-V-01)",
     lambda: (lambda r: (r["status"] == "error", "K-30 %s with answers" % r["status"]))(
         _row(K.run_checks(_client01(), answers=_answers(), only=["K-30"]), "K-30"))),
    ("CK-TW-A-meta", "TW-A passes the meta self-check through", t_twa_meta),
    ("CK-TW-C", "TW-C: CSS on disk vs a fresh generation", t_twc),
    ("CK-fixes", "Client-01 exceptions disappear with their fixes", t_fixes),
    ("CK-accept", "accepted exceptions: --accept and meta.acceptedExceptions", t_accept),
    ("CK-contrast", "contrast matrix, large-text threshold, AAA target", t_contrast),
    ("CK-dark", "contrast per Theme mode (Dark)", t_dark),
    ("CK-cli", "cw_check.py CLI: exits, size, json, only, accept", t_cli),
    ("RP-report", "FOUNDATION-REPORT.md: sections, Turkish, 2-decimal contrast", t_report),
    ("RP-sidecar", "report: module data, open items, accepted exceptions", t_report_sidecar),
    ("RP-round-trip", "report from spec + Figma model", t_report_round_trip),
    ("RP-defaults", "report lists the defaults used with Turkish labels", t_report_defaults),
    ("RP-cli", "cw_report.py CLI", t_report_cli),
    ("RP-broken", "report on a model that fails the schema", t_report_broken_model),
    ("CK-K-06-ratio", "K-06 fires on a stated contrast ratio the colours contradict",
     lambda: _fires("K-06", _m_k06_ratio, "error", "text/danger")),
    ("CK-refresh", "refresh after a sync: value statements rewritten, fonts[] follows, idempotent", t_refresh),
    ("CK-refresh-cli", "cw_figma.py refresh: exit codes and the chunks to send", t_refresh_cli),
]
