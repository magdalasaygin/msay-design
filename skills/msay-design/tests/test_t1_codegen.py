"""T1, the Client-01 codegen regression (BLUEPRINT 6), plus the generator's dark mode, CLI and the shared fixtures.

Each test returns (ok, detail). run_tests.py collects TESTS.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
import cw_common as C  # noqa: E402
import cw_tailwind as T  # noqa: E402

CLIENT01 = TESTS_DIR / "fixtures" / "client01"
SYN = TESTS_DIR / "fixtures" / "synthetic"
EXPECTED_SHA1 = "f962cf0536ddd18f32db7ed799fc9defafb819b9"
SCRATCH = Path(os.environ.get("CLIENT01_SOURCES", "client01-sources"))   # optional sources; tests skip parts without them
ANSWER_FILES = [CLIENT01 / "answers.json", SYN / "kavruk.json", SYN / "paralel.json", SYN / "minimal-mono.json",
                SYN / "kavruk-preapproved.json"]     # the same brand in pre-approved mode: answers.assumptions

_cache = {}


def _client01_model():
    if "model" not in _cache:
        _cache["model"] = C.load_model(CLIENT01 / "model.json", validate=False)
    return _cache["model"]


def _client01_result():
    if "result" not in _cache:
        _cache["result"] = T.generate(_client01_model())
    return _cache["result"]


def _sha1(data):
    return hashlib.sha1(data).hexdigest()


def _first_diff(a, b):
    la, lb = a.split("\n"), b.split("\n")
    for i, (x, y) in enumerate(zip(la, lb)):
        if x != y:
            return "line %d: got %r, want %r" % (i + 1, x[:90], y[:90])
    return "lengths differ: %d vs %d lines" % (len(la), len(lb))


def _cli(args, cwd):
    p = subprocess.run([sys.executable, str(SCRIPTS_DIR / "cw_tailwind.py")] + args, cwd=cwd, capture_output=True,
                       text=True, timeout=120)
    return p.returncode, p.stdout, p.stderr


# ---------------------------------------------------------------------------------------------------------------

def t_fixtures():
    need = ["convert_dumps.py", "model.json", "codegen.json", "expected.css", "expected.sha1", "answers.json"]
    missing = [n for n in need if not (CLIENT01 / n).exists()]
    if missing:
        return False, "missing fixtures: %s" % ", ".join(missing)
    sha = _sha1((CLIENT01 / "expected.css").read_bytes())
    recorded = (CLIENT01 / "expected.sha1").read_text().split()[0]
    if not sha == recorded == EXPECTED_SHA1:
        return False, "expected.css sha1 %s, recorded %s, blueprint %s" % (sha, recorded, EXPECTED_SHA1)
    errs = C.validate_model(_client01_model(), strict=True)
    if errs:
        return False, "model.json does not validate: %s" % errs[:3]
    if _client01_model()["codegen"] != C.load_json(CLIENT01 / "codegen.json"):
        return False, "model.json codegen differs from codegen.json"
    counts = [len(c["variables"]) for c in _client01_model()["collections"]]
    if counts != [88, 56, 116, 30]:
        return False, "variable counts %s, want 88/56/116/30" % counts
    return True, "6 files; expected.css sha1 ok; model valid (strict), 290 variables, 21/2/4 styles"


def t_css():
    got = _client01_result()["css"]
    want = (CLIENT01 / "expected.css").read_text(encoding="utf-8")
    if got != want:
        return False, _first_diff(got, want)
    sha = _sha1(got.encode("utf-8"))
    return sha == EXPECTED_SHA1, "byte-identical, sha1 %s, %d lines" % (sha[:12], got.count("\n"))


def t_selfcheck():
    r = _client01_result()["report"]
    ok = (r["checks"], r["mismatches"], r["issueCount"]) == (693, 0, 0) and \
        r["checksByType"] == {"FLOAT": 453, "COLOR": 216, "STRING": 24} and r["declared"] == 230
    return ok, "checks %d (%s), mismatches %d, issues %d, declared %d" % (
        r["checks"], "/".join(str(v) for v in r["checksByType"].values()), r["mismatches"], r["issueCount"],
        r["declared"])


def t_meta():
    m = _client01_result()["meta"]
    place = [list(m["placement"].values()).count(k) for k in ("theme", "root")]
    probs = []
    if len(m["declared"]) != 230 or len(m["typeRows"]) != 21:
        probs.append("declared %d, typeRows %d" % (len(m["declared"]), len(m["typeRows"])))
    if place != [142, 88]:
        probs.append("placement theme/root %s" % place)
    if [b["mode"] for b in m["bands"]] != ["Mobile", "Tablet", "Desktop"] or m["bands"][2]["breakpointPx"] != 1200:
        probs.append("bands %s" % m["bands"])
    if m["unitKind"].get("--control-radius") != "pill" or m["unitKind"].get("--size-unit") != "unitless" or \
            m["unitKind"].get("--padding-48") != "rem" or m["darkOverrides"] is not None:
        probs.append("unitKind or darkOverrides")
    if m["declared"].get("--font-mono") != "Primitives:font-family/mono":
        probs.append("--font-mono owner %s" % m["declared"].get("--font-mono"))
    return not probs, "; ".join(probs) or "230 declared (142 @theme, 88 :root), 21 type rows, 3 bands, unit kinds"


def t_cli():
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(CLIENT01 / "model.json", Path(d) / "model.json")
        rc, out, err = _cli(["model.json"], d)
        css = Path(d) / "tokens" / "client01-theme.css"
        meta = Path(str(css) + ".meta.json")
        if rc != 0 or not css.exists() or not meta.exists():
            return False, "rc %d, css %s, meta %s, %s" % (rc, css.exists(), meta.exists(), (err or out)[:200])
        if _sha1(css.read_bytes()) != EXPECTED_SHA1:
            return False, "CLI output differs from expected.css"
        if len(json.loads(meta.read_text())["declared"]) != 230:
            return False, "meta declared count"
        if len(out) > 4000:
            return False, "report longer than 4 KB"
        report = json.loads(out)
        dry = Path(d) / "dry"
        dry.mkdir()
        shutil.copy(CLIENT01 / "model.json", dry / "model.json")
        rc2, _, _ = _cli(["model.json", "--dry-run"], dry)
        if rc2 != 0 or (dry / "tokens").exists():
            return False, "--dry-run wrote files or failed (rc %d)" % rc2
    return True, "exit 0, wrote tokens/client01-theme.css + meta (%d checks); --dry-run writes nothing" % report["checks"]


def t_refuse_spec():
    with tempfile.TemporaryDirectory() as d:
        m = dict(_client01_model(), source="spec")
        C.save_json(Path(d) / "model.json", m)
        rc, out, err = _cli(["model.json"], d)
        wrote = (Path(d) / "tokens").exists()
    ok = rc == 2 and "D18" in err and not wrote
    return ok, "exit %d, %s" % (rc, "refused with D18, nothing written" if ok else (err or out)[:200])


def t_dirty():
    with tempfile.TemporaryDirectory() as d:
        m = json.loads(json.dumps(_client01_model()))
        for s in m["textStyles"]:
            if s["name"] == "Body/MD":
                s["fontFamily"] = "Arial"
        C.save_json(Path(d) / "model.json", m)
        rc, out, _ = _cli(["model.json"], d)
        wrote = (Path(d) / "tokens").exists()
        rc2, _, _ = _cli(["model.json", "--force"], d)
        forced = (Path(d) / "tokens" / "client01-theme.css").exists()
    ok = rc == 1 and not wrote and "family differs" in out and rc2 == 1 and forced
    return ok, "issue -> exit %d, nothing written; --force -> exit %d, written %s" % (rc, rc2, forced)


def t_dark():
    light = T.generate(T.example_model(False))
    dark = T.generate(T.example_model(True))
    css = dark["css"]
    probs = []
    if not dark["report"]["clean"] or dark["report"]["mismatches"]:
        probs.append("not clean: %s" % dark["report"]["issues"][:3])
    if "@custom-variant dark (&:where(.dark, .dark *));" not in css:
        probs.append("no custom variant")
    i_theme, i_dark, i_root = css.find("@theme static {"), css.find("\n.dark {"), css.find("\n:root {")
    if not 0 <= i_theme < i_dark < i_root:
        probs.append("block order @theme, .dark, :root")
    block = css[i_dark:css.find("\n}", i_dark)]
    names = sorted(x.split(":")[0].strip() for x in block.split("\n") if x.strip().startswith("--"))
    if names != ["--background-color-page", "--text-color-primary"]:
        probs.append("dark block names %s" % names)
    if dark["report"]["checks"] != light["report"]["checks"] + 18:
        probs.append("checks %d vs light %d" % (dark["report"]["checks"], light["report"]["checks"]))
    # the self-check must catch a wrong Dark value
    g = T._Gen(T.example_model(True), T.example_model(True)["codegen"])
    text = g.assemble()
    bad = text.replace("--text-color-primary: var(--color-white);", "--text-color-primary: var(--color-black);")
    if bad == text or g.self_check(bad)["mismatches"] < 1:
        probs.append("self-check missed a wrong Dark value")
    errs = C.validate_model(T.example_model(True), strict=True)
    if errs:
        probs.append("example model not valid: %s" % errs[:2])
    return not probs, "; ".join(probs) or "custom variant, .dark holds the 2 differing Theme colours, %d checks " \
                                         "(light %d), a wrong Dark value is caught" % (dark["report"]["checks"],
                                                                                       light["report"]["checks"])


def t_floor():
    css = T.generate(T.example_model(False))["css"].split("\n")
    want = ["  --text-body-xs: max(0.75rem, 11px); /* 12px, never below 11px */", "  --text-body-md: 1rem; /* 16px */"]
    missing = [w for w in want if w not in css]
    if missing:
        return False, "missing %s" % missing
    m = T.example_model(False)
    m["codegen"]["smallTextFloor"] = None
    css2 = T.generate(m)["css"]
    if "max(" in css2.split("@layer base")[0]:
        return False, "floor emitted with smallTextFloor null"
    return True, "D30 floor on 12px (not 16px); none when smallTextFloor is null"


def t_determinism():
    a = T.generate(_client01_model())["css"]
    b = T.generate(json.loads(json.dumps(_client01_model())))["css"]
    if a != b:
        return False, "two runs differ"
    raw = (CLIENT01 / "model.json").read_text(encoding="utf-8")
    if C.dumps_json(json.loads(raw)) != raw:
        return False, "model.json is not in the stable dumps_json format"
    detail = "same CSS twice; model.json in stable format"
    data, apply3 = SCRATCH / "audit3" / "data", SCRATCH / "apply3" / "vars_styles.json"
    if data.exists() and apply3.exists():
        sys.path.insert(0, str(CLIENT01))
        import convert_dumps
        again, _ = convert_dumps.convert(data, apply3)
        if C.dumps_json(again) != raw:
            return False, "convert_dumps.py no longer reproduces model.json"
        detail += "; convert_dumps.py reproduces model.json"
    else:
        detail += "; audit3 dumps not present, conversion not re-run"
    return True, detail


def _to_tsv(model):
    """A #DUMP-V4 writer for the test (the inverse of model_from_v4_tsv)."""
    def val(x, t):
        if C.is_alias(x):
            return "@" + x["alias"]
        if t == "COLOR":
            return ",".join(C.fmt(x[k], 4) for k in "rgba")
        return C.fmt(x) if t == "FLOAT" else str(x)
    out = ["#DUMP-V4"]
    for c in model["collections"]:
        out.append("#C\t%s\t%s" % (c["name"], ",".join(c["modes"])))
        for v in c["variables"]:
            out.append("V\t%s\t%s\t%s\t%s\t%s" % (v["name"], v["type"][0], v["web"],
                                                  "|".join(val(v["values"][m], v["type"]) for m in c["modes"]),
                                                  ",".join(v["scopes"])))
    for s in model["textStyles"]:
        lh = s["lineHeight"]
        out.append("S\t%s\t%s\t%s\t%s\t%s\t%s:%s\t%s\t%s\t%s" % (
            s["name"], s["fontFamily"], s["fontStyle"], C.fmt(s["fontSize"]),
            lh["unit"] + (":" + C.fmt(lh["value"]) if "value" in lh else ""), s["letterSpacing"]["unit"],
            C.fmt(s["letterSpacing"]["value"]), s["textCase"], s["textDecoration"],
            ";".join("%s=%s" % kv for kv in s["bound"].items())))
    for e in model["effectStyles"]:
        out.append("E\t%s\t%s" % (e["name"], ";".join(
            "%s,%s,%s,%s,%s,%s,%s,%s" % (x["type"], "true" if x["visible"] else "false", C.fmt(x["x"]), C.fmt(x["y"]),
                                         C.fmt(x["blur"]), C.fmt(x["spread"]),
                                         "/".join(C.fmt(x["color"][k], 4) for k in "rgba"), x.get("boundColor", ""))
            for x in e["layers"])))
    out.append("#END-OF-DUMP-V4")
    return "\n".join(out) + "\n"


def t_tsv():
    ex = T.example_model(False)
    model = T.model_from_v4_tsv(_to_tsv(ex), "Example", "example", ex["codegen"])
    a, b = T.generate(model), T.generate(ex)
    if a["css"] != b["css"] or not a["report"]["clean"]:
        return False, "TSV round trip differs: %s" % _first_diff(a["css"], b["css"])
    detail = "example model -> V4 TSV -> model -> same CSS"
    dump4 = SCRATCH / "audit3" / "data" / "dump4.tsv"
    if dump4.exists():
        m = T.model_from_v4_tsv(dump4.read_text(encoding="utf-8"), "Client-01", "client01",
                                C.load_json(CLIENT01 / "codegen.json"))
        r = T.generate(m)
        if _sha1(r["css"].encode("utf-8")) != EXPECTED_SHA1 or r["report"]["checks"] != 693:
            return False, "Client-01 dump4.tsv no longer reproduces expected.css"
        detail += "; Client-01 dump4.tsv -> byte-identical CSS"
    else:
        detail += "; dump4.tsv not present, Client-01 part skipped"
    return True, detail


def t_answers():
    probs, used = [], {}
    for p in ANSWER_FILES:
        a = C.load_json(p)
        errs = C.validate_answers(a)
        if errs:
            probs.append("%s: %s" % (p.name, errs[:2]))
            continue
        full, u = C.apply_defaults(a)
        used[p.stem] = len(u)
        if C.validate_answers(full):
            probs.append("%s: the filled answers do not validate" % p.name)
    full = {p.parent.name + "/" + p.stem: C.apply_defaults(C.load_json(p))[0] for p in ANSWER_FILES}
    if used.get("answers") != 0:
        probs.append("Client-01 answers should need no defaults, used %s" % used.get("answers"))
    client01 = full["client01/answers"]
    anchor = {k: v for k, v in C.ANCHOR.items()}
    for path, want in anchor.items():
        x = client01
        for part in path.split("."):
            x = x[part]
        if x != want:
            probs.append("Client-01 %s = %r, anchor %r" % (path, x, want))
    if full["synthetic/minimal-mono"]["project"]["slug"] != "minimalmono":
        probs.append("minimal-mono slug")
    if full["synthetic/kavruk"]["fonts"]["roles"]["overline"] != "body":
        probs.append("kavruk overline")
    if not full["synthetic/paralel"]["theme"]["dark"]:
        probs.append("paralel dark")
    bad = {"format": C.ANSWERS_FORMAT, "brand": {"colors": [{"hex": "#12345", "role": "brand"}]}, "extra": 1}
    if len(C.validate_answers(bad)) < 2:
        probs.append("a bad answers file passed")
    return not probs, "; ".join(probs) or "%d files valid; defaults used %s; Client-01 equals the anchor" % (
        len(ANSWER_FILES), used)


def t_web():
    n, bad = 0, []
    for c in _client01_model()["collections"]:
        for v in c["variables"]:
            n += 1
            got = C.web_syntax(c["role"], v["name"])
            if got != v["web"]:
                bad.append("%s:%s %s != %s" % (c["name"], v["name"], got, v["web"]))
    return not bad, "%d/%d WEB syntaxes match%s" % (n - len(bad), n, (": " + "; ".join(bad[:4])) if bad else "")


def t_order():
    probs = []
    for c in _client01_model()["collections"]:
        g = [v["name"] for v in C.grouped(c["variables"])]
        h = [v["name"] for v in C.house_sort(c["role"], c["variables"])]
        if g != h:
            i = next(i for i, (x, y) in enumerate(zip(g, h)) if x != y)
            probs.append("%s at %d: panel %s, house %s" % (c["name"], i, g[i], h[i]))
        if C.house_order_problems(c["role"], C.grouped(c["variables"])):
            probs.append("%s: %s" % (c["name"], C.house_order_problems(c["role"], C.grouped(c["variables"]))[:1]))
    m = _client01_model()
    for kind, key in (("text", "textStyles"), ("effect", "effectStyles"), ("grid", "gridStyles")):
        want = [s["name"] for s in m[key]]
        got = [s["name"] for s in C.house_sort_styles(kind, list(reversed(m[key])))]
        if got != want:
            probs.append("%s styles %s" % (kind, got[:4]))
    splits = sum(len(C.contiguity_problems(c["variables"])) for c in m["collections"])
    return not probs, "; ".join(probs) or "HOUSE_ORDER reproduces the Client-01 panel order of all 4 collections " \
                                         "and the 3 style kinds (the API order has %d split groups, L1)" % splits


def t_pages():
    d = C.load_json(C.PAGES_FILE)
    names = [p["name"] for p in d["pages"]]
    probs = []
    if len(names) != 16 or d["canvas"] != "#111111":
        probs.append("%d pages, canvas %s" % (len(names), d["canvas"]))
    if [i for i, p in enumerate(d["pages"]) if p["separator"]] != [3, 8, 12] or \
            any(names[i] != "---" for i in (3, 8, 12)):
        probs.append("separators")
    if names[0] != "\U0001F5BC️ Cover" or names[15] != "❌ Archived" or names[10] != "➡️ Flows":
        probs.append("names %r %r %r" % (names[0], names[10], names[15]))
    for p in d["pages"]:
        if " ".join("%X" % ord(ch) for ch in p["name"]) != p["codepoints"]:
            probs.append("codepoints of %s" % p["name"])
    return not probs, "; ".join(probs) or "16 pages, 3 separators, canvas #111111, codepoints match"


def t_schemas():
    probs = []
    for kind in ("answers", "model"):
        s = C.load_schema(kind)
        if "$defs" not in s:
            probs.append(kind + " schema has no $defs")
    m = json.loads(json.dumps(_client01_model()))
    m["collections"][0]["variables"][0]["name"] = "border-width/1.5"
    errs = C.validate_model(m)
    if not any("cannot contain a dot" in e for e in errs):
        probs.append("a dotted name was not explained")
    cg = C.house_codegen("kavruk", dark=True, optical_sizing_none=True)
    schema = C.load_schema("model")
    errs = C.schema_errors(cg, {"$ref": "#/$defs/codegen", "$defs": schema["$defs"]})
    if errs:
        probs.append("house_codegen invalid: %s" % errs[:2])
    if cg["smallTextFloor"] != C.HOUSE_SMALL_TEXT_FLOOR or cg["darkMode"]["selector"] != ".dark":
        probs.append("house_codegen floor or dark mode")
    return not probs, "; ".join(probs) or "schemas load; dotted names explained; house_codegen valid (D30 floor, " \
                                         "dark class)"


TESTS = [
    ("T1-fixtures", "Client-01 fixtures present and valid", t_fixtures),
    ("T1-css", "Client-01 CSS byte-identical to expected.css", t_css),
    ("T1-selfcheck", "Client-01 self-check 693 / 0 / 0", t_selfcheck),
    ("T1-meta", "Client-01 meta: declared, placement, bands, unit kinds", t_meta),
    ("T1-cli", "cw_tailwind.py CLI writes the CSS and meta", t_cli),
    ("T1-refuse-spec", "a spec model is refused (D18)", t_refuse_spec),
    ("T1-dirty", "issues block the write unless --force", t_dirty),
    ("T1-dark", "dark mode: custom variant and .dark overrides (D15)", t_dark),
    ("T1-floor", "small-text floor (D30)", t_floor),
    ("T1-determinism", "stable output and fixture", t_determinism),
    ("T1-tsv", "V4 TSV adapter", t_tsv),
    ("FX-answers", "answers fixtures validate (anchor rule)", t_answers),
    ("FX-web", "WEB syntax helper reproduces Client-01", t_web),
    ("FX-order", "HOUSE_ORDER reproduces the Client-01 order", t_order),
    ("FX-pages", "assets/pages.json (D1)", t_pages),
    ("FX-schemas", "schemas and house_codegen", t_schemas),
]
