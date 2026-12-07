"""msay-design · tests for cw_figma.py and the JS chunk templates (BLUEPRINT 5 steps 0, 5 and 6).

The JS side runs in tests/figma_mock.js (Node), a small stand-in for the Figma Plugin API that stores numbers as
float32 and returns descriptions HTML-escaped, as Figma does. No test calls Figma. Tests that need Node pass with a
"skipped" note when node is not installed (Node is optional at runtime, BLUEPRINT 7).
"""
import copy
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
SCRIPTS = SKILL_DIR / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import cw_common as C      # noqa: E402
import cw_figma as F       # noqa: E402

NODE = shutil.which("node")
MOCK = TESTS_DIR / "figma_mock.js"
FIXTURE = TESTS_DIR / "fixtures" / "client01" / "model.json"
ANSWERS = TESTS_DIR / "fixtures" / "client01" / "answers.json"
SKIP = (True, "skipped: node not found")
STYLES = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"]


# ---------------------------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------------------------

class Work:
    """A temporary folder under TMPDIR, removed afterwards."""
    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="cw-figma-test-"))
        return self.dir

    def __exit__(self, *exc):
        shutil.rmtree(self.dir, ignore_errors=True)


def cli(*args):
    p = subprocess.run([sys.executable, str(SCRIPTS / "cw_figma.py")] + [str(a) for a in args],
                       capture_output=True, text=True, timeout=300)
    return p.returncode, p.stdout + p.stderr


def fonts_for(model, extra=()):
    fams = sorted({s["fontFamily"] for s in model.get("textStyles") or []} | set(extra))
    return [{"family": f, "style": s} for f in fams for s in STYLES + [x + " Italic" for x in STYLES]]


def mock(state, chunks, fresh=False, fonts=None, mode_limit=None, save_to=None):
    """Run chunk files in the mock; returns [{file, ok, ret, error, bytes}]. save_to: write each return there as
    <chunk>.out.json, as the agent does."""
    cmd = [NODE, str(MOCK), "run", "--state", str(state)]
    if fresh:
        cmd.append("--fresh")
    if fonts is not None:
        fp = Path(str(state) + ".fonts.json")
        fp.write_text(json.dumps(fonts), encoding="utf-8")
        cmd += ["--fonts", str(fp)]
    if mode_limit:
        cmd += ["--mode-limit", str(mode_limit)]
    out = Path(str(state) + ".run.json")
    cmd += ["--out", str(out)] + [str(c) for c in chunks]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if p.returncode:
        raise AssertionError("mock failed: " + (p.stderr or p.stdout)[-600:])
    res = json.loads(out.read_text(encoding="utf-8"))
    if save_to:
        for r in res:
            if r["ret"] is not None:
                (Path(save_to) / r["file"].replace(".js", ".out.json")).write_text(
                    json.dumps(r["ret"], ensure_ascii=False, indent=2), encoding="utf-8")
    return res


def chunks_in(folder, prefix):
    return sorted(p for p in Path(folder).glob(prefix + "*.js"))


def build_and_run(model_path, work, fonts=None, runs=1):
    """build -> run every chunk `runs` times on a fresh mock file; returns (state path, [results per run])."""
    build = work / "build"
    code, out = cli("build", model_path, "--out", build)
    assert code == 0, out
    state = work / "state.json"
    model = C.load_json(model_path)
    allres = []
    for i in range(runs):
        allres.append(mock(state, chunks_in(build, "0"), fresh=(i == 0), fonts=fonts or fonts_for(model)))
    return state, allres


def verify_and_compare(model_path, state, work, out_name="figma-model.json"):
    build = work / "build"
    for p in build.glob("verify-*"):
        p.unlink()
    code, out = cli("verify", model_path, "--out", build)
    assert code == 0, out
    res = mock(state, chunks_in(build, "verify-"), save_to=build)
    code, out = cli("compare", model_path, *sorted(build.glob("verify-*.out.json")), "--out", work / out_name)
    return code, out, res


def strip_ids(x):
    if isinstance(x, dict):
        return {k: strip_ids(v) for k, v in x.items() if k != "id"}
    if isinstance(x, list):
        return [strip_ids(v) for v in x]
    return x


def two_mode_model():
    """The Client-01 model with a Light and a Dark Theme and descriptions holding non-ASCII text."""
    m = copy.deepcopy(C.load_json(FIXTURE))
    prims = next(c for c in m["collections"] if c["name"] == "Primitives")
    theme = next(c for c in m["collections"] if c["name"] == "Theme")
    colours = [v["name"] for v in prims["variables"] if v["type"] == "COLOR"]
    theme["modes"] = ["Light", "Dark"]
    for i, v in enumerate(theme["variables"]):
        light = v["values"]["Light"]
        v["values"]["Dark"] = {"alias": "Primitives:" + colours[(i * 7) % len(colours)]} if i % 3 == 0 else copy.deepcopy(light)
    theme["variables"][0]["description"] += " Light — dark · contrast ≥ 4.5 × 2."
    prims["variables"][0]["description"] += " Sample \U0001F5BC️ çğış."
    m["textStyles"][0]["description"] += " Size ≥ 48 · 1.5× — test."
    m["effectStyles"][0]["description"] += " — soft · 1×."
    m["codegen"]["darkMode"] = {"strategy": "class", "selector": ".dark"}
    return m


def float32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


# ---------------------------------------------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------------------------------------------

def t_syntax():
    """node --check on every generated chunk (wrapped as the async function body use_figma runs)."""
    if not NODE:
        return SKIP
    with Work() as w:
        b = w / "build"
        for args in (("build", FIXTURE), ("verify", FIXTURE), ("dump", "--all"), ("probe", ANSWERS)):
            code, out = cli(*args, "--out", b)
            if code:
                return False, out[-300:]
        code, out = cli("dump", "--names", "Theme:text/primary,Display/XL,Shadow/SM,Grid/Responsive", "--model", FIXTURE,
                        "--out", w / "names")
        files = sorted(b.glob("*.js")) + sorted((w / "names").glob("*.js"))
        bad = []
        for f in files:
            wrapped = w / ("check-" + f.name)
            wrapped.write_text("(async function (figma) {\n" + f.read_text(encoding="utf-8") + "\n});\n", encoding="utf-8")
            p = subprocess.run([NODE, "--check", str(wrapped)], capture_output=True, text=True)
            if p.returncode:
                bad.append("%s: %s" % (f.name, p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "error"))
        return not bad, ("%d chunks pass node --check" % len(files)) if not bad else "; ".join(bad[:4])


def t_sizes():
    """Every chunk is under 45,000 characters; build chunks aim at 30,000; a vars part never aliases forwards."""
    model = C.load_model(FIXTURE, validate=False)
    chunks = F.build_chunks(model)
    sizes = [len(c["code"]) for c in chunks]
    two = F.build_chunks(two_mode_model())
    ok = max(sizes) < F.CHUNK_LIMIT and max(len(c["code"]) for c in two) < F.CHUNK_LIMIT
    over = [c["key"] for c in chunks if len(c["code"]) > F.CHUNK_TARGET + 2000]
    for coll in model["collections"]:
        parts = F.split_collection(coll, 8000)
        index = {v["name"]: i for i, v in enumerate(coll["variables"])}
        for a, b in parts:
            for v in coll["variables"][a:b]:
                for x in v["values"].values():
                    if C.is_alias(x) and x["alias"].startswith(coll["name"] + ":"):
                        if index.get(x["alias"].split(":", 1)[1], -1) >= b:
                            ok = False
    return ok and not over, "%d build chunks, largest %d chars (limit %d, target %d)%s" % (
        len(chunks), max(sizes), F.CHUNK_LIMIT, F.CHUNK_TARGET, "; over target: " + ", ".join(over) if over else "")


def t_build_twice():
    """The Client-01 build runs clean on a new file, and a second run changes nothing (idempotent)."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, (first, second) = build_and_run(FIXTURE, w, runs=2)
        errs = [(r["file"], r["error"] or r["ret"].get("errors")) for r in first + second
                if r["error"] or (r["ret"] or {}).get("errors")]
        if errs:
            return False, "errors: %s" % errs[:3]
        made = sum(r["ret"].get("created", 0) for r in first)
        again = [(r["file"], r["ret"].get("created"), r["ret"].get("updated")) for r in second
                 if r["ret"].get("created") or r["ret"].get("updated") or r["ret"].get("canvas") or r["ret"].get("renamed")]
        st = C.load_json(state)
        pages = [p["name"] for p in st["pages"]]
        want = [p["name"] for p in C.load_json(C.PAGES_FILE)["pages"]]
        if pages != want:
            return False, "pages differ from the house list: %s" % pages[:4]
        if again:
            return False, "second run still changed: %s" % again[:4]
        return True, "first run created %d items in %d chunks; second run: all unchanged" % (made, len(first))


def t_verify_client01():
    """JS and Python hashes agree on the Client-01 model: compare finds 0 mismatches and writes figma-verified."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        code, out, res = verify_and_compare(FIXTURE, state, w)
        if code:
            return False, out[-400:]
        m = C.load_json(w / "figma-model.json")
        return m["source"] == "figma-verified", "%d verify chunks; %s" % (len(res), out.splitlines()[0][:200])


def t_verify_two_mode():
    """A two-mode Theme with non-ASCII descriptions (em dash, middle dot, >=, x, an emoji): hashes agree; direct
    JS/Python parity of fnv1a, b36, n4 and hex8 on float32 values."""
    if not NODE:
        return SKIP
    with Work() as w:
        m = two_mode_model()
        errs = C.validate_model(m, strict=False)
        if errs:
            return False, "two-mode model invalid: %s" % errs[:2]
        mp = w / "two.json"
        C.save_json(mp, m)
        state, (first,) = build_and_run(mp, w)
        bad = [r["file"] for r in first if not r["ok"] or r["ret"].get("errors")]
        if bad:
            return False, "build errors in %s" % bad
        code, out, _ = verify_and_compare(mp, state, w)
        if code:
            return False, out[-400:]
        strings = ["", "a", "Display/XL", "·—≥×", "\U0001F5BC️ Cover", "x\x1fy\x1ez",
                   "ça ğüşİı", "&lt;b&gt;"]
        nums = [0.1, -0.04, 16, 0.03125, 1.0625, 0.41, 192, -4, 0.00005, 1e-7, 12.34565, 255.5 / 255]
        cols = [{"r": 1, "g": 0.41, "b": 0, "a": 0.1}, {"r": 0.0784, "g": 0.4118, "b": 0.9999, "a": 1}]
        js = (F.template("core.js") + "\n" + F.template("canon.js") + "\n"
              "const S = %s, N = %s, K = %s;\n"
              "console.log(JSON.stringify({b: S.map(b36), u: S.map(unesc), n: N.map(x => n4(Math.fround(x))), "
              "h: K.map(c => hex8({r: Math.fround(c.r), g: Math.fround(c.g), b: Math.fround(c.b), a: Math.fround(c.a)}))}));\n"
              % (json.dumps(strings), json.dumps(nums), json.dumps(cols)))
        p = subprocess.run([NODE, "-e", js], capture_output=True, text=True)
        if p.returncode:
            return False, p.stderr[-300:]
        got = json.loads(p.stdout)
        want = {"b": [F.b36(s) for s in strings], "n": [F.n4(float32(x)) for x in nums],
                "h": [F.hex8({k: float32(v) for k, v in c.items()}) for c in cols]}
        diff = [k for k in want if got[k] != want[k]]
        if got["u"][-1] != "<b>":
            diff.append("unesc")
        return not diff, ("two-mode build verified; %d strings, %d numbers, %d colours agree" % (
            len(strings), len(nums), len(cols))) if not diff else "JS/Python differ in %s: %s vs %s" % (
            diff, got.get(diff[0]), want.get(diff[0]))


def t_mismatch():
    """A change in Figma is caught by name, compare exits 1, removes the outdated figma-model.json and lists the
    names for dump --names."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        code, out, _ = verify_and_compare(FIXTURE, state, w)
        if code:
            return False, "baseline: " + out[-300:]
        st = C.load_json(state)
        cols = {c["id"]: c["name"] for c in st["collections"]}
        for v in st["variables"]:
            if (cols[v["col"]], v["name"]) == ("Theme", "text/primary"):
                v["desc"] += " Edited."
            if (cols[v["col"]], v["name"]) == ("Primitives", "color/white"):
                v["scopes"] = ["ALL_SCOPES"]
        for s in st["textStyles"]:
            if s["name"] == "Body/MD":
                s["size"] = 17
        for s in st["effectStyles"]:
            if s["name"] == "Shadow/SM":
                s["effects"][0]["boundVariables"] = {}
        st["pages"][1]["bg"][0]["color"] = {"r": 1, "g": 1, "b": 1}
        C.save_json(state, st)
        code, out, _ = verify_and_compare(FIXTURE, state, w)
        rep = C.load_json(w / "verify-report.json")
        want = {"Theme:text/primary", "Primitives:color/white", "Body/MD", "Shadow/SM"}
        names = (w / "dump-names.txt").read_text(encoding="utf-8").split()
        ok = (code == 1 and set(rep["mismatch"]) == want and not (w / "figma-model.json").exists()
              and any("canvas" in e for e in rep["errors"]) and set(names) >= {"Theme:text/primary", "Body/MD"})
        return ok, "mismatch %s; errors %s" % (rep["mismatch"], [e[:60] for e in rep["errors"]])


def t_dump_names_partial():
    """dump --names on the mismatches, then ingest --partial takes Figma's version: verify passes again."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        st = C.load_json(state)
        cols = {c["id"]: c["name"] for c in st["collections"]}
        for v in st["variables"]:
            if (cols[v["col"]], v["name"]) == ("Responsive", "grid/gutter"):
                v["values"][list(v["values"])[2]] = 20
        st["textStyles"] = [s for s in st["textStyles"] if s["name"] != "Mono/SM"]
        C.save_json(state, st)
        code, out, _ = verify_and_compare(FIXTURE, state, w)
        if code != 1:
            return False, "the change was not caught: " + out[-200:]
        build = w / "build"
        code, out = cli("dump", "--names", "@%s" % (w / "dump-names.txt"), "--model", FIXTURE, "--out", build)
        if code:
            return False, out[-300:]
        res = mock(state, chunks_in(build, "dump-"), save_to=build)
        merged = w / "merged.json"
        code, out = cli("ingest", *sorted(build.glob("dump-*.out.json")), "--model", FIXTURE, "--out", merged,
                        "--partial", "--drop-missing", w / "verify-report.json")
        if code:
            return False, out[-300:]
        code, out, _ = verify_and_compare(merged, state, w, "figma-model-2.json")
        return code == 0, "%d dump chunk(s); after the merge: %s" % (len(res), out.splitlines()[0][:160])


def t_dump_all_ingest():
    """dump --all (inventory, then exact pages) and ingest rebuild the Client-01 model (ids aside), source figma."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        build = w / "build"
        code, out = cli("dump", "--all", "--out", build)
        if code:
            return False, out[-300:]
        mock(state, [build / "dump-00.js"], save_to=build)
        code, out = cli("dump", "--all", "--inventory", build / "dump-00.out.json", "--out", build)
        if code:
            return False, out[-300:]
        pages = [p for p in chunks_in(build, "dump-") if p.name != "dump-00.js"]
        res = mock(state, pages, save_to=build)
        cut = [r["file"] for r in res if r["ret"]["next"]]
        code, out = cli("ingest", *sorted(build.glob("dump-*.out.json")), "--model", FIXTURE, "--out", w / "in.json")
        if code:
            return False, out[-400:]
        a, b = C.load_json(FIXTURE), C.load_json(w / "in.json")
        same = [k for k in ("collections", "textStyles", "effectStyles", "gridStyles") if strip_ids(a[k]) == strip_ids(b[k])]
        return len(same) == 4 and b["source"] == "figma" and not cut, "%d page chunks, cut %s, equal: %s" % (
            len(pages), cut, ", ".join(same))


def t_return_sizes():
    """Every chunk return stays under 3,500 bytes (pretty JSON, non-ASCII counted as escapes)."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, (first,) = build_and_run(FIXTURE, w)
        _, _, vres = verify_and_compare(FIXTURE, state, w)
        build = w / "build"
        cli("dump", "--all", "--out", build)
        inv = mock(state, [build / "dump-00.js"], save_to=build)
        cli("dump", "--all", "--inventory", build / "dump-00.out.json", "--out", build)
        dres = mock(state, [p for p in chunks_in(build, "dump-") if p.name != "dump-00.js"])
        cli("probe", ANSWERS, "--out", build)
        pres = mock(state, [build / "00-probe.js"])
        allr = first + vres + inv + dres + pres
        big = max(allr, key=lambda r: r["bytes"])
        return big["bytes"] < F.RETURN_LIMIT, "%d returns, largest %d bytes (%s), limit %d" % (
            len(allr), big["bytes"], big["file"], F.RETURN_LIMIT)


def t_prechecks():
    """Pre-checks stop a chunk before any write: alias targets, chunk order, fonts, and the Starter mode limit."""
    if not NODE:
        return SKIP
    with Work() as w:
        build = w / "build"
        code, out = cli("build", FIXTURE, "--out", build)
        model = C.load_json(FIXTURE)
        fonts = fonts_for(model)
        st = w / "s.json"
        notes = []
        r = mock(st, [build / "03-theme.js"], fresh=True, fonts=fonts)[0]
        s = C.load_json(st)
        ok1 = not r["ok"] and "MISSING_ALIAS_TARGETS" in r["error"] and not s["collections"]
        notes.append("theme first: %s" % ok1)
        mock(st, [build / "01-pages.js", build / "02-primitives.js"], fresh=True, fonts=fonts)
        r = mock(st, [build / "05-responsive-2-component.js"])[0]
        ok2 = not r["ok"] and "ORDER" in r["error"] and len(C.load_json(st)["collections"]) == 1
        notes.append("order: %s" % ok2)
        rest = [p for p in chunks_in(build, "0") if p.name[:2] in ("03", "04", "05")]
        mock(st, rest, fonts=[])
        r = mock(st, [build / "06-text-styles.js"], fonts=[])[0]
        ok3 = not r["ok"] and "MISSING_FONTS" in r["error"] and not C.load_json(st)["textStyles"]
        notes.append("fonts: %s" % ok3)
        r = mock(st, [build / "02-primitives.js", build / "03-theme.js", build / "04-responsive-1.js"], fresh=True,
                 fonts=fonts, mode_limit=1)
        last = r[-1]
        names = [c["name"] for c in C.load_json(st)["collections"]]
        ok4 = (r[0]["ok"] and r[1]["ok"] and not last["ok"] and "MODE_LIMIT" in last["error"]
               and "agency organisation" in last["error"] and "Nothing was written" in last["error"]
               and "Responsive" not in names)
        notes.append("mode limit: %s" % ok4)
        return ok1 and ok2 and ok3 and ok4, "; ".join(notes)


def t_pages_existing():
    """In an existing file the designer's pages are kept as they are, canvas included; the house pages are added in
    order and each of them gets the canvas, the --- dividers included; a second run changes nothing; compare checks
    the canvas of the house pages only. A new file's default page becomes the first page."""
    if not NODE:
        return SKIP
    with Work() as w:
        build = w / "build"
        cli("build", FIXTURE, "--out", build)
        st = w / "s.json"
        C.save_json(st, {"pages": [{"id": "1:1", "name": "Sketches", "kids": 3},
                                   {"id": "1:2", "name": "✅ Screens", "kids": 2},
                                   {"id": "1:3", "name": "Old notes"}]})
        before = {p["name"]: p.get("bg") for p in C.load_json(st)["pages"]}
        r1 = mock(st, [build / "01-pages.js"])[0]
        names = [p["name"] for p in C.load_json(st)["pages"]]
        house = [p["name"] for p in C.load_json(C.PAGES_FILE)["pages"]]
        kept = "Sketches" in names and "Old notes" in names and names.count("✅ Screens") == 1
        order = [n for n in names if n in house or n == "---"]
        r2 = mock(st, [build / "01-pages.js"])[0]
        pages = C.load_json(st)["pages"]

        def bg(p):
            return F.hex8(dict(p["bg"][0]["color"], a=p["bg"][0]["opacity"])) if p.get("bg") else "default"
        house_bgs = {bg(p) for p in pages if p["name"] in house}       # '---' is a house name: dividers count
        own = {p["name"]: bg(p) for p in pages if p["name"] in ("Sketches", "Old notes")}
        untouched = all(v != "111111FF" for v in own.values()) and set(before) >= set(own)
        n_div = house.count("---")
        fresh = w / "f.json"
        r3 = mock(fresh, [build / "01-pages.js"], fresh=True)[0]
        fnames = [p["name"] for p in C.load_json(fresh)["pages"]]
        # compare: the designer's pages with their own canvas are no error
        verify_ok = True
        code, out = cli("verify", FIXTURE, "--out", build)
        vres = mock(st, chunks_in(build, "verify-"), save_to=build)
        rep = F.compare(C.load_json(FIXTURE), [F.unwrap(r["ret"]) for r in vres if r["ret"]])
        if any("canvas" in e for e in rep["errors"]):
            verify_ok = False
        ok = (r1["ok"] and kept and order == house and r2["ret"]["created"] == 0 and r2["ret"]["canvas"] == 0
              and house_bgs == {"111111FF"} and untouched and r1["ret"]["canvas"] == len(house) and verify_ok
              and r1["ret"]["dividers"] == n_div == 3 and r2["ret"]["dividers"] == n_div
              and not r1["ret"]["errors"] and fnames == house and r3["ret"]["renamed"] == 1
              and r3["ret"]["canvas"] == len(house) and r3["ret"]["dividers"] == n_div)
        return ok, "existing: created %d, kept %d, canvas %d, dividers %d (designer pages %s); second run created " \
            "%d, canvas %d; new file: %d pages, renamed %d, canvas %d; compare canvas ok %s" % (
                r1["ret"]["created"], r1["ret"]["kept"], r1["ret"]["canvas"], r1["ret"]["dividers"], own,
                r2["ret"]["created"], r2["ret"]["canvas"], len(fnames), r3["ret"]["renamed"], r3["ret"]["canvas"],
                verify_ok)


def _page_bg(p):
    return F.hex8(dict(p["bg"][0]["color"], a=p["bg"][0]["opacity"])) if p.get("bg") else "default"


def t_dividers_canvas():
    """D1 covers the --- dividers (DECISIONS deviation 45): a new file has the canvas on all 16 house pages and
    verify reads it on all 16; a file whose dividers were left at Figma's default (built before this rule) fails
    compare with a canvas error that names them, writes no figma-verified model, and passes after 01-pages.js ran
    again and recoloured exactly the three dividers."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        house = C.load_json(C.PAGES_FILE)
        want = house["canvas"].lstrip("#").upper() + "FF"
        pages = C.load_json(state)["pages"]
        all16 = len(pages) == 16 and all(_page_bg(p) == want for p in pages)
        div3 = sum(1 for p in pages if p["name"] == "---" and _page_bg(p) == want) == 3
        code1, out1, vres = verify_and_compare(FIXTURE, state, w)
        lines = [ln for r in vres for rec in F.unwrap(r["ret"])["r"] if rec["j"] == "p" for ln in rec["x"].split("\n")]
        read16 = len(lines) == 16 and all(ln.split(" ", 1)[0] == want for ln in lines)
        # a file of the first evaluation round: the dividers kept Figma's default canvas
        st = C.load_json(state)
        for p in st["pages"]:
            if p["name"] == "---":
                p.pop("bg")
        C.save_json(state, st)
        code2, out2, _ = verify_and_compare(FIXTURE, state, w)
        rep2 = C.load_json(w / "verify-report.json")
        named = [e for e in rep2["errors"] if "canvas is not #111111 on 3 house page(s)" in e and "---" in e
                 and "01-pages.js" in e]
        blocked = code2 == 1 and bool(named) and not (w / "figma-model.json").exists()
        r = mock(state, [w / "build" / "01-pages.js"])[0]["ret"]
        fixed = (r["canvas"], r["created"], r["dividers"], r["errors"]) == (3, 0, 3, [])
        code3, out3, _ = verify_and_compare(FIXTURE, state, w)
        passed = code3 == 0 and (w / "figma-model.json").exists()
        # the plan line of the pages chunk (the description sent with the call) states the same rule
        plan = C.load_json(w / "build" / "build-plan.json")["chunks"][0]
        said = plan["step"] == "pages" and plan["description"].endswith(
            "the 16 house pages and the canvas #111111 on each of them, the 3 --- dividers included")
        ok = all16 and div3 and code1 == 0 and read16 and blocked and fixed and passed and said
        return ok, "new file: 16 canvases %s, 3 dividers %s, verify reads 16 %s; default dividers: compare exit %d, " \
            "%d canvas error(s), no figma-model %s; pages again: canvas %d, created %d; compare exit %d; " \
            "plan line %s" % (all16, div3, read16, code2, len(named), blocked, r["canvas"], r["created"], code3, said)


def t_dividers_designer():
    """A --- divider the designer adds next to a house divider stays theirs: the pages chunk and compare take the
    one that already has the canvas as the house divider, so the designer's keeps its own canvas and causes no
    canvas error. The page lines of an older verify chunk ('d' for a divider) are rejected with a clear message. In
    an existing file a --- that already sits where a house divider belongs is that house divider and gets the
    canvas; the designer's other pages keep theirs."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        st = C.load_json(state)
        first = next(i for i, p in enumerate(st["pages"]) if p["name"] == "---")
        st["pages"].insert(first, {"id": "9:9", "name": "---"})          # before the house divider, default canvas
        C.save_json(state, st)
        r = mock(state, [w / "build" / "01-pages.js"])[0]["ret"]
        pages = C.load_json(state)["pages"]
        mine = next(p for p in pages if p["id"] == "9:9")
        kept = (r["canvas"], r["created"], r["kept"], r["dividers"]) == (0, 0, 1, 3) and _page_bg(mine) != "111111FF"
        code, out, vres = verify_and_compare(FIXTURE, state, w)
        rep = C.load_json(w / "verify-report.json")
        clean = code == 0 and not rep["errors"] and any("1 page(s) of the designer" in n for n in rep["notes"])
        # the same file read by a verify chunk of the first version
        rets = [F.unwrap(x["ret"]) for x in vres if x["ret"]]
        for ret in rets:
            for rec in ret["r"]:
                if rec["j"] == "p":
                    rec["x"] = "\n".join("d ---" if ln.endswith(" ---") else ln for ln in rec["x"].split("\n"))
        old = F.compare(C.load_json(FIXTURE), rets)
        stale = not old["ok"] and any("older version" in e and "cw_figma.py verify" in e for e in old["errors"])
        # An existing file, first run: a --- that already sits where a house divider belongs (here before Screens)
        # is taken as that house divider, as before, and now gets the canvas; no second divider is created there.
        st2 = w / "existing.json"
        C.save_json(st2, {"pages": [{"id": "1:1", "name": "Sketches", "kids": 3}, {"id": "1:2", "name": "---"},
                                    {"id": "1:3", "name": "✅ Screens", "kids": 2}, {"id": "1:4", "name": "Old notes"}]})
        r2 = mock(st2, [w / "build" / "01-pages.js"])[0]["ret"]
        after = C.load_json(st2)["pages"]
        names = [p["name"] for p in after]
        taken = next(p for p in after if p["id"] == "1:2")
        own = [_page_bg(p) for p in after if p["name"] in ("Sketches", "Old notes")]
        adopted = ((r2["created"], r2["dividers"], r2["kept"], r2["errors"]) == (14, 3, 2, [])
                   and names.count("---") == 3 and _page_bg(taken) == "111111FF"
                   and names.index("---") < names.index("✅ Screens") and "111111FF" not in own)
        return kept and clean and stale and adopted, "pages again: canvas %d, kept %d, the designer's divider %s; " \
            "compare exit %d, errors %d; an old 'd' line is rejected %s; existing file: a --- in a house position " \
            "is the house divider %s (created %d, kept %d)" % (
                r["canvas"], r["kept"], _page_bg(mine), code, len(rep["errors"]), stale, adopted, r2["created"],
                r2["kept"])


def t_dividers_no_house_page():
    """An existing file that holds no house page yet: the designer's own --- dividers stay theirs, whatever their
    canvas (ground rule 3). The 16 house pages are created as one block at the start, the designer's pages follow in
    their own order with their own canvases, a second run changes nothing, and compare takes the three house
    dividers. Before the build compare reports the house dividers as missing; it never asks to recolour the
    designer's."""
    if not NODE:
        return SKIP
    with Work() as w:
        build = w / "build"
        cli("build", FIXTURE, "--out", build)
        house = [p["name"] for p in C.load_json(C.PAGES_FILE)["pages"]]
        dark = [{"type": "SOLID", "color": {"r": 17 / 255, "g": 17 / 255, "b": 17 / 255}, "opacity": 1, "visible": True}]
        own = [{"id": "1:1", "name": "Cover", "kids": 1}, {"id": "1:2", "name": "---"},
               {"id": "1:3", "name": "Home", "kids": 4}, {"id": "1:4", "name": "---", "bg": dark},
               {"id": "1:5", "name": "Old"}]
        st = w / "own.json"
        C.save_json(st, {"pages": copy.deepcopy(own)})
        # before the build: nothing of the designer's is read as a house page
        cli("verify", FIXTURE, "--out", build)
        pre = F.compare(C.load_json(FIXTURE), [F.unwrap(r["ret"]) for r in mock(st, chunks_in(build, "verify-"),
                                                                              save_to=build) if r["ret"]])
        before = (not any("canvas is not" in e for e in pre["errors"])
                  and sum(1 for m in pre["missing"] if m.startswith("page:---")) == 3 and pre["jobs"]["pages"][0] == 0)
        r1 = mock(st, [build / "01-pages.js"])[0]["ret"]
        pages = C.load_json(st)["pages"]
        names = [p["name"] for p in pages]
        mine = [p for p in pages if p["id"] in {q["id"] for q in own}]
        untouched = ([(p["id"], p["name"], _page_bg(p) == "111111FF") for p in mine]
                     == [(q["id"], q["name"], bool(q.get("bg"))) for q in own])   # only their own dark divider is dark
        block = names[:len(house)] == house and names[len(house):] == [q["name"] for q in own]
        first = (r1["created"], r1["canvas"], r1["dividers"], r1["kept"], r1["errors"]) == (16, 16, 3, 5, [])
        r2 = mock(st, [build / "01-pages.js"])[0]["ret"]
        again = (r2["created"], r2["canvas"], r2["unchanged"], r2["dividers"], r2["kept"]) == (0, 0, 16, 3, 5)
        cli("verify", FIXTURE, "--out", build)
        post = F.compare(C.load_json(FIXTURE), [F.unwrap(r["ret"]) for r in mock(st, chunks_in(build, "verify-"),
                                                                               save_to=build) if r["ret"]])
        after = (post["jobs"]["pages"] == [16, 16] and not any("canvas" in e or "order" in e for e in post["errors"])
                 and not any(m.startswith("page:") for m in post["missing"])
                 and any("5 page(s) of the designer" in n for n in post["notes"]))
        ok = before and first and untouched and block and again and after
        return ok, "before: no canvas error, 3 house dividers missing %s; build: created %d, kept %d, dividers %d; the " \
            "designer's 5 pages untouched %s, house block first %s; second run unchanged %s; compare pages %s" % (
                before, r1["created"], r1["kept"], r1["dividers"], untouched, block, again, post["jobs"].get("pages"))


def _designer_file():
    """A file with the designer's own work: a page, a collection named Theme with the modes Default and Campaign
    (the house name, other modes) and a second collection."""
    rgb = lambda r, g, b: {"r": r, "g": g, "b": b, "a": 1}
    return {
        "pages": [{"id": "1:1", "name": "Moodboard", "kids": 3}],
        "collections": [
            {"id": "VariableCollectionId:9:1", "name": "Theme", "varIds": ["VariableID:9:2", "VariableID:9:3"],
             "modes": [{"modeId": "9:0", "name": "Default"}, {"modeId": "9:1", "name": "Campaign"}]},
            {"id": "VariableCollectionId:9:4", "name": "Legacy Spacing", "varIds": ["VariableID:9:5"],
             "modes": [{"modeId": "9:6", "name": "Mode 1"}]}],
        "variables": [
            {"id": "VariableID:9:2", "name": "brand/primary", "type": "COLOR", "col": "VariableCollectionId:9:1",
             "values": {"9:0": rgb(0.06, 0.38, 1), "9:1": rgb(0.85, 0.12, 0.16)}, "desc": "Kampanya ana rengi"},
            {"id": "VariableID:9:3", "name": "background/base", "type": "COLOR", "col": "VariableCollectionId:9:1",
             "values": {"9:0": rgb(0.95, 0.96, 0.97), "9:1": rgb(1, 0.95, 0.95)}},
            {"id": "VariableID:9:5", "name": "space/small", "type": "FLOAT", "col": "VariableCollectionId:9:4",
             "values": {"9:6": 6}}],
    }


def _held(state_path):
    """What the file holds, without the mock's id counter: for 'nothing was written' comparisons."""
    s = C.load_json(state_path)
    return {k: s.get(k) for k in ("pages", "collections", "variables", "textStyles", "effectStyles", "gridStyles")}


def t_existing_collisions():
    """A designer's collection under a house name is never built over. Other modes: the read-only probe names the
    collection and its modes and probe-read exits 1; the variables chunk stops with MODES and writes nothing. After
    the designer's own rename the build makes a house Theme of its own and the designer's collections are as they
    were. Another type under a house name: the probe names the variable only when it is given the model; the
    variables chunk stops with TYPE_CLASH and writes nothing."""
    if not NODE:
        return SKIP
    with Work() as w:
        build = w / "build"
        cli("build", FIXTURE, "--out", build)
        model = C.load_json(FIXTURE)
        fonts = fonts_for(model, extra=["Google Sans Code"])
        st = w / "s.json"
        noop = w / "noop.js"     # one run through the mock writes the state in the mock's own form
        noop.write_text("return {k: 'noop'};\n", encoding="utf-8")
        C.save_json(st, _designer_file())
        mock(st, [noop], fonts=fonts)
        start = _held(st)
        notes = []

        # 1. other modes: the probe says it before any write, and it writes nothing itself
        code, out = cli("probe", ANSWERS, "--model", FIXTURE, "--out", build)
        text = (build / "00-probe.js").read_text(encoding="utf-8")
        r = mock(st, [build / "00-probe.js"], save_to=build)[0]
        code, out = cli("probe-read", build / "00-probe.out.json", ANSWERS, "--out", w / "a1.json")
        ok1 = (r["ok"] and len(text) < F.CHUNK_LIMIT and r["bytes"] < F.RETURN_LIMIT and r["ret"]["clash"] == []
               and _held(st) == start and code == 1
               and "problem: Theme has the modes Default/Campaign; the house needs Light" in out
               and "MODES" in out and "Never build over it" in out
               and "collection Legacy Spacing (1 variables) is the designer's" in out)
        notes.append("modes: probe %d chars, probe-read exit %d %s" % (len(text), code, ok1))

        # 2. the chunk refuses the same collection and leaves it as it was
        res = mock(st, [build / "02-primitives.js", build / "03-theme.js"], fonts=fonts)
        s = C.load_json(st)
        mine = lambda x: {k: [i for i in x[k] if ":9:" in i["id"]] for k in ("collections", "variables")}
        err = res[1]["error"] or ""
        ok2 = (res[0]["ok"] and not res[1]["ok"] and err.startswith("MODES: Theme has the modes Default, Campaign")
               and "Nothing was written" in err and "Do not build over this collection" in err
               and mine(s) == mine(start) and [c["name"] for c in s["collections"]].count("Theme") == 1)
        notes.append("chunk stops with MODES, the designer's collection as it was %s" % ok2)

        # 3. the designer renames it: the probe is clean and the house Theme is a collection of its own
        C.save_json(st, _designer_file())
        s = C.load_json(st)
        s["collections"][0]["name"] = "Theme (legacy)"
        C.save_json(st, s)
        mock(st, [noop], fonts=fonts)
        renamed = _held(st)
        mock(st, [build / "00-probe.js"], save_to=build)
        code, out = cli("probe-read", build / "00-probe.out.json", ANSWERS, "--out", w / "a2.json")
        res = mock(st, chunks_in(build, "0")[1:], fonts=fonts)
        s = C.load_json(st)
        house = [c for c in s["collections"] if c["name"] == "Theme"]
        ok3 = (code == 0 and "problem:" not in out and "collection Theme (legacy) (2 variables) is the designer's" in out
               and all(x["ok"] for x in res) and mine(s) == mine(renamed) and len(house) == 1
               and [m["name"] for m in house[0]["modes"]] == ["Light"]
               and not {"VariableID:9:2", "VariableID:9:3"} & set(house[0]["varIds"])
               and len(house[0]["varIds"]) == len(next(c for c in model["collections"] if c["name"] == "Theme")["variables"])
               and [p for p in s["pages"] if p["id"] == "1:1"] == [p for p in renamed["pages"] if p["id"] == "1:1"])
        notes.append("after the rename: probe-read exit %d, %d chunks ok, a house Theme of its own %s" % (
            code, sum(1 for x in res if x["ok"]), ok3))

        # 4. another type under a house name: only the probe with the model names it
        clash = {"pages": [{"id": "1:1", "name": "Moodboard"}],
                 "collections": [{"id": "VariableCollectionId:9:1", "name": "Primitives", "varIds": ["VariableID:9:2"],
                                  "modes": [{"modeId": "9:0", "name": "Value"}]}],
                 "variables": [{"id": "VariableID:9:2", "name": "color/white", "type": "STRING",
                                "col": "VariableCollectionId:9:1", "values": {"9:0": "#fff"}}]}
        C.save_json(st, clash)
        mock(st, [noop], fonts=fonts)
        start = _held(st)
        cli("probe", ANSWERS, "--out", build)
        r0 = mock(st, [build / "00-probe.js"], save_to=build)[0]
        code0, out0 = cli("probe-read", build / "00-probe.out.json", ANSWERS, "--out", w / "a3.json")
        cli("probe", ANSWERS, "--model", FIXTURE, "--out", build)
        r1 = mock(st, [build / "00-probe.js"], save_to=build)[0]
        code1, out1 = cli("probe-read", build / "00-probe.out.json", ANSWERS, "--out", w / "a4.json")
        r2 = mock(st, [build / "02-primitives.js"], fonts=fonts)[0]
        err = r2["error"] or ""
        ok4 = ("clash" not in r0["ret"] and code0 == 0 and "variable types not checked" in out0
               and r1["ret"]["clash"] == [["Primitives", "color/white", "STRING"]] and code1 == 1
               and "Primitives:color/white (STRING in the file)" in out1 and "TYPE_CLASH" in out1
               and not r2["ok"] and err.startswith("TYPE_CLASH: color/white") and "Nothing was written" in err
               and "Do not change them" in err and _held(st) == start)
        notes.append("type: without the model exit %d, with it exit %d and %s; chunk stops with TYPE_CLASH %s" % (
            code0, code1, r1["ret"].get("clash"), ok4))

        # 5. the designer's own Theme with Figma's default mode and no house-named variable: the modes fit, yet it
        # is not an earlier build. The probe with the model says so and the chunk leaves it alone, mode name included.
        own = _designer_file()
        own["collections"][0]["modes"] = [{"modeId": "9:0", "name": "Mode 1"}]
        for v in own["variables"][:2]:
            v["values"] = {"9:0": v["values"]["9:0"]}
        C.save_json(st, own)
        mock(st, [noop], fonts=fonts)
        start = _held(st)
        r = mock(st, [build / "00-probe.js"], save_to=build)[0]
        code, out = cli("probe-read", build / "00-probe.out.json", ANSWERS, "--out", w / "a5.json")
        res = mock(st, [build / "02-primitives.js", build / "03-theme.js"], fonts=fonts)
        s = C.load_json(st)
        err = res[1]["error"] or ""
        ok5 = (r["ret"]["cols"][0] == ["Theme", "Mode 1", 2, 0, 0] and len(r["ret"]["cols"][1]) == 4 and code == 1
               and "problem: Theme holds 2 variable(s) and none under a house name" in out
               and "FOREIGN_COLLECTION" in out and "Never build over it" in out
               and res[0]["ok"] and not res[1]["ok"] and err.startswith("FOREIGN_COLLECTION: Theme already exists with 2")
               and "Nothing was written" in err and mine(s) == mine(start))
        # an earlier build is not mistaken for one: the house Theme with one variable of the designer's builds again
        C.save_json(st, {"pages": [{"id": "1:1", "name": "Moodboard"}]})
        mock(st, chunks_in(build, "0")[1:], fonts=fonts)
        s = C.load_json(st)
        theme = next(c for c in s["collections"] if c["name"] == "Theme")
        s["variables"].append({"id": "VariableID:9:9", "name": "custom/foo", "type": "COLOR", "col": theme["id"],
                               "values": {theme["modes"][0]["modeId"]: {"r": 1, "g": 0, "b": 0, "a": 1}}})
        theme["varIds"].append("VariableID:9:9")
        C.save_json(st, s)
        r = mock(st, [build / "00-probe.js"], save_to=build)[0]
        code, out = cli("probe-read", build / "00-probe.out.json", ANSWERS, "--out", w / "a6.json")
        res = mock(st, chunks_in(build, "0")[1:], fonts=fonts)
        n_theme = len(next(c for c in model["collections"] if c["name"] == "Theme")["variables"])
        row = next(c for c in r["ret"]["cols"] if c[0] == "Theme")
        ok6 = (row[2:] == [n_theme + 1, 0, n_theme] and code == 0 and "problem:" not in out
               and "%d under a house name and modes that fit: it is read as an earlier build" % n_theme in out
               and all(x["ok"] for x in res)
               and any(v["id"] == "VariableID:9:9" and v["name"] == "custom/foo" for v in C.load_json(st)["variables"]))
        notes.append("default mode, no house name: probe-read exit 1 and FOREIGN_COLLECTION %s; an earlier build with "
                     "a variable of the designer's builds again %s" % (ok5, ok6))
        return ok1 and ok2 and ok3 and ok4 and ok5 and ok6, "; ".join(notes)


def t_probe_file_key():
    """The probe knows the file by its key, never by its name: through the Figma connector the document root is
    named "Document" whatever the file is called. The return carries the key and no name; probe-read names the key
    and exits 1 when the session is open on another file than the one answers.json names."""
    if not NODE:
        return SKIP
    with Work() as w:
        build = w / "build"
        model = C.load_json(FIXTURE)
        a = C.load_json(ANSWERS)
        a["project"]["figma"] = {"mode": "existing", "fileKey": "AbCdEfGh12345678"}
        ap = w / "answers.json"
        C.save_json(ap, a)
        cli("probe", ap, "--out", build)
        fonts = fonts_for(model, extra=["Google Sans Code"])
        st = w / "s.json"
        C.save_json(st, {"name": "Document", "fileKey": "AbCdEfGh12345678", "pages": [{"id": "1:1", "name": "Home"}]})
        r = mock(st, [build / "00-probe.js"], fonts=fonts, save_to=build)[0]
        code1, out1 = cli("probe-read", build / "00-probe.out.json", ap, "--out", w / "a1.json")
        C.save_json(st, {"name": "Document", "fileKey": "ZzZzZzZz87654321", "pages": [{"id": "1:1", "name": "Home"}]})
        mock(st, [build / "00-probe.js"], fonts=fonts, save_to=build)
        code2, out2 = cli("probe-read", build / "00-probe.out.json", ap, "--out", w / "a2.json")
        ret = C.load_json(build / "00-probe.out.json")
        ret["file"].pop("key")
        C.save_json(build / "00-probe.out.json", ret)
        code3, out3 = cli("probe-read", build / "00-probe.out.json", ap, "--out", w / "a3.json")
        ok = (r["ok"] and r["ret"]["file"].get("key") == "AbCdEfGh12345678" and "name" not in r["ret"]["file"]
              and code1 == 0 and "note: file AbCdEfGh12345678: 1 page(s)" in out1 and "Document" not in out1
              and code2 == 1 and "problem: the probe ran in the file ZzZzZzZz87654321, but answers.json names "
                                 "AbCdEfGh12345678" in out2 and "Write nothing" in out2
              and code3 == 0 and "Figma returned no key" in out3)
        return ok, "the chosen file: exit %d; another file: exit %d; no key returned: exit %d; the return holds %s" % (
            code1, code2, code3, sorted(r["ret"]["file"]))


def t_designer_styles_present():
    """In a file that already holds styles of the designer's, the style chunks run without an error: Figma refuses
    to move a style next to one in another folder (found in a real file on 2026-12-07), and the designer's styles
    stay as they were."""
    if not NODE:
        return SKIP
    with Work() as w:
        build = w / "build"
        code, out = cli("build", FIXTURE, "--out", build)
        assert code == 0, out
        state = w / "state.json"
        mine = {
            "pages": [{"id": "1:1", "name": "Moodboard", "kids": 3}],
            "textStyles": [{"id": "S:9:1", "name": "Legacy/Body", "size": 15}],
            "effectStyles": [{"id": "S:9:2", "name": "Legacy/Card Shadow", "effects": []}],
            "gridStyles": [],
        }
        state.write_text(json.dumps(mine), encoding="utf-8")
        model = C.load_json(FIXTURE)
        first = mock(state, chunks_in(build, "0"), fonts=fonts_for(model))
        second = mock(state, chunks_in(build, "0"), fonts=fonts_for(model))
        errs = [(r["file"], r["error"] or r["ret"].get("errors")) for r in first + second
                if r["error"] or (r["ret"] or {}).get("errors")]
        if errs:
            return False, "errors: %s" % errs[:3]
        st = C.load_json(state)
        names = [t["name"] for t in st["textStyles"]]
        kept = [t for t in st["textStyles"] if t["name"] == "Legacy/Body"]
        if len(kept) != 1 or kept[0].get("size") != 15 or kept[0].get("bound"):
            return False, "the designer's text style changed: %s" % kept
        if not any(e["name"] == "Legacy/Card Shadow" for e in st["effectStyles"]):
            return False, "the designer's effect style is gone"
        house = [n for n in names if n != "Legacy/Body"]
        again = [(r["file"], r["ret"].get("created"), r["ret"].get("updated")) for r in second
                 if r["ret"].get("created") or r["ret"].get("updated")]
        if again:
            return False, "second run still changed: %s" % again[:4]
        return True, "%d house text styles next to the designer's, no error in %d chunks; second run unchanged" % (
            len(house), len(first))


def t_verify_continue():
    """A verify page cut by the byte budget returns next; verify --from writes the rest and compare passes."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        build = w / "build"
        cli("verify", FIXTURE, "--out", build)
        first = build / "verify-01.js"
        first.write_text(first.read_text(encoding="utf-8").replace('"b":3300', '"b":1200', 1), encoding="utf-8")
        res = mock(state, chunks_in(build, "verify-"), save_to=build)
        cut = [r["file"] for r in res if r["ret"]["next"]]
        code, out = cli("compare", FIXTURE, *sorted(build.glob("verify-*.out.json")), "--out", w / "fm.json")
        if code != 1 or not cut:
            return False, "the cut page was not reported: %s %s" % (cut, out[-200:])
        code, out = cli("verify", "--from", build, "--out", build)
        new = [p for p in chunks_in(build, "verify-") if p.name not in {"verify-0%d.js" % i for i in range(1, 5)}]
        mock(state, new, save_to=build)
        code2, out2 = cli("compare", FIXTURE, *sorted(build.glob("verify-*.out.json")), "--out", w / "fm.json")
        return code2 == 0 and new, "cut %s; --from wrote %s; then: %s" % (cut, [p.name for p in new], out2.splitlines()[0][:120])


def t_probe():
    """probe returns file basics and font styles under budget; probe-read sets availableInFigma and replaces a
    stand-in Figma lacks with one it has (D17)."""
    if not NODE:
        return SKIP
    with Work() as w:
        build = w / "build"
        a = C.load_json(SKILL_DIR / "assets" / "example-answers" / "kavruk.json")
        for f in a["fonts"]["families"]:
            if f["family"] == "Kavruk Sans":
                f["standIn"] = None
        ap = w / "answers.json"
        C.save_json(ap, a)
        code, out = cli("probe", ap, "--out", build)
        if code:
            return False, out[-300:]
        code_text = (build / "00-probe.js").read_text(encoding="utf-8")
        fonts = [{"family": "Fraunces", "style": s} for s in ("Light", "Regular", "Medium", "SemiBold", "Bold")]
        cands = [x for x in ("Archivo", "Libre Franklin", "Hanken Grotesk", "Inter") if x in code_text]
        avail = cands[1:2] or cands[:1]
        fonts += [{"family": f, "style": s} for f in avail for s in ("Light", "Regular", "Medium", "SemiBold", "Bold")]
        st = w / "s.json"
        r = mock(st, [build / "00-probe.js"], fresh=True, fonts=fonts, save_to=build)[0]
        code, out = cli("probe-read", build / "00-probe.out.json", ap, "--out", w / "a2.json")
        a2 = C.load_json(w / "a2.json")
        ent = {f["family"]: f for f in a2["fonts"]["families"]}
        ok = (r["ok"] and r["bytes"] < F.RETURN_LIMIT and ent["Fraunces"]["availableInFigma"] is True
              and ent["Kavruk Sans"]["availableInFigma"] is False and ent["Kavruk Sans"]["standIn"] in avail + [None])
        return ok, "probe %d bytes; Kavruk Sans stand-in: %s (Figma has %s)" % (r["bytes"], ent["Kavruk Sans"]["standIn"], avail)


def t_probe_assumption():
    """A stand-in that probe-read picks itself is nobody's choice: it is written into answers.assumptions, the
    answers still validate and cw_type labels it as an assumption. Once the real family is in Figma, the assumed
    stand-in and its entry are removed; a stand-in the designer named stays."""
    if not NODE:
        return SKIP
    import cw_type as T  # noqa: WPS433
    with Work() as w:
        build = w / "build"
        a = C.load_json(SKILL_DIR / "assets" / "example-answers" / "kavruk.json")
        idx = next(i for i, f in enumerate(a["fonts"]["families"]) if f["family"] == "Kavruk Sans")
        a["fonts"]["families"][idx]["standIn"] = None
        ap = w / "answers.json"
        C.save_json(ap, a)
        code, out = cli("probe", ap, "--out", build)
        if code:
            return False, out[-300:]
        code_text = (build / "00-probe.js").read_text(encoding="utf-8")
        five = ("Light", "Regular", "Medium", "SemiBold", "Bold")
        cands = [x for x in ("Archivo", "Libre Franklin", "Hanken Grotesk", "Inter") if x in code_text]
        first = T.derive(a)["report"]["standIns"][0]["standIn"]
        avail = [x for x in cands if x != first][:1]              # the default pick is missing, another one is there
        fonts = [{"family": f, "style": st} for f in ["Fraunces"] + avail for st in five]
        st = w / "s.json"
        mock(st, [build / "00-probe.js"], fresh=True, fonts=fonts, save_to=build)
        code, out = cli("probe-read", build / "00-probe.out.json", ap, "--out", w / "a2.json")
        a2 = C.load_json(w / "a2.json")
        path = "fonts.families[%d].standIn" % idx
        ent = [e for e in a2.get("assumptions") or [] if e["path"] == path]
        picked = a2["fonts"]["families"][idx]["standIn"]
        recorded = (len(ent) == 1 and ent[0]["value"] == picked and picked in avail and first in ent[0]["reason"]
                    and "under assumptions" in out and not C.validate_answers(a2))
        labelled = T.derive(a2)["report"]["standIns"][0]["standInChoice"] == "assumption"
        # the real family arrives in Figma: the skill's own pick goes, with its entry
        probe = [{"family": "Kavruk Sans", "styles": list(five)}, {"family": "Fraunces", "styles": list(five)}]
        a3, ch3 = T.apply_probe(a2, probe)
        gone = (a3["fonts"]["families"][idx]["standIn"] is None and "assumptions" not in a3
                and any("assumptions entry were removed" in c for c in ch3) and not C.validate_answers(a3)
                and not T.derive(a3)["report"]["standIns"])
        # a stand-in the designer named is theirs: it stays in the answers
        named = copy.deepcopy(a)
        named["fonts"]["families"][idx]["standIn"] = "Archivo"
        a4, _ = T.apply_probe(named, probe)
        stays = a4["fonts"]["families"][idx]["standIn"] == "Archivo"
        return recorded and labelled and gone and stays, "probe-read picked %s (default %s missing): entry %s, " \
            "label %s; real font in Figma: removed %s; a named stand-in stays %s" % (picked, first, recorded,
                                                                                    labelled, gone, stays)


def t_cli():
    """Every command has --help (exit 0); bad input exits 2 with a short message; outputs stay under 4 KB."""
    bad = []
    for cmd in ("probe", "probe-read", "build", "status", "verify", "compare", "dump", "ingest", "selftest"):
        code, out = cli(cmd, "--help")
        if code != 0 or "usage" not in out:
            bad.append(cmd)
    code, out = cli("build", "/nonexistent/model.json", "--out", tempfile.gettempdir())
    if code != 2 or len(out) > 600:
        bad.append("missing model exit %d" % code)
    with Work() as w:
        p = w / "broken.out.json"
        p.write_text("Error: something went wrong", encoding="utf-8")
        code, out = cli("compare", FIXTURE, p, "--out", w / "fm.json")
        if code != 2:
            bad.append("unreadable return exit %d" % code)
        code, out = cli("build", FIXTURE, "--out", w / "b")
        if code or len(out.encode("utf-8")) > 4000:
            bad.append("build output %d bytes" % len(out))
        # status: the resume point after a lost context (SKILL.md step 5)
        code, out = cli("status", "--out", w / "b")
        if code != 1 or "0 of" not in out or "01-pages.js" not in out.splitlines()[-1]:
            bad.append("status before any run: exit %d %s" % (code, out[-120:]))
        if NODE:
            mock(w / "st.json", chunks_in(w / "b", "0"), fresh=True, fonts=fonts_for(C.load_json(FIXTURE)),
                 save_to=w / "b")
            code, out = cli("status", "--out", w / "b")
            if code != 0 or "every chunk is done" not in out:
                bad.append("status after the run: exit %d %s" % (code, out[-120:]))
    return not bad, "ok" if not bad else "; ".join(bad)


def _var_of(model, coll, name):
    c = next(c for c in model["collections"] if c["name"] == coll)
    return next(v for v in c["variables"] if v["name"] == name)


def t_type_change_fonts():
    """A re-run that changes a type variable (font size) on a file whose text styles are bound to it loads the
    styles' fonts first: the mock refuses setValueForMode on bound text with unloaded fonts, as Figma does."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        m2 = C.load_json(FIXTURE)
        _var_of(m2, "Responsive", "font-size/body/md")["values"]["Desktop"] = {"alias": "Primitives:font-size/18"}
        _var_of(m2, "Primitives", "line-height/24")["values"]["Value"] = 25
        mp = w / "m2.json"
        C.save_json(mp, m2)
        code, out = cli("build", mp, "--out", w / "b2")
        if code:
            return False, out[-300:]
        res = mock(state, chunks_in(w / "b2", "0"), fonts=fonts_for(m2))
        errs = [(r["file"], r["error"] or r["ret"].get("errors")) for r in res
                if r["error"] or (r["ret"] or {}).get("errors")]
        upd = {r["file"]: (r["ret"].get("updated"), r["ret"].get("fonts")) for r in res
               if r["ret"] and r["ret"].get("updated")}
        ok = not errs and any(f.startswith("02-") for f in upd) and any("responsive" in f for f in upd) and \
            all(v[1] for k, v in upd.items() if k.startswith(("02-", "04-")))
        return ok, "errors %s; updated (count, fonts loaded): %s" % (errs[:2], upd)


_SEED_DESIGNER = """
const cols = await figma.variables.getLocalVariableCollectionsAsync();
const th = cols.find(c => c.name === 'Theme');
const v1 = figma.variables.createVariable('custom/foo', th, 'COLOR');
v1.setValueForMode(th.modes[0].modeId, {r: 1, g: 0, b: 0, a: 1});
const bk = figma.variables.createVariableCollection('Brand Kit');
const v2 = figma.variables.createVariable('x/y', bk, 'FLOAT'); v2.setValueForMode(bk.modes[0].modeId, 7);
await figma.loadFontAsync(FONT);
const t = figma.createTextStyle(); t.name = 'My/Title'; t.fontName = FONT; t.fontSize = 50;
const e = figma.createEffectStyle(); e.name = 'My/Glow';
e.effects = [{type: 'LAYER_BLUR', blurType: 'NORMAL', radius: 4, visible: true}];
const p = figma.createPage(); p.name = 'My Page';
return {k: 'seed', ok: 1};
"""


def t_sync_designer_items():
    """The sync flow with the designer's own items in the file (a Theme variable, a collection, a text and an effect
    style, a page): compare lists them as designer items and keeps them out of dump-names.txt; ingest --partial takes
    in only the house change and writes a valid model; verify passes again. A house-named extra that would make the
    model invalid is refused: ingest exits 1 and writes nothing."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        model = C.load_json(FIXTURE)
        font = {"family": model["textStyles"][0]["fontFamily"], "style": "Regular"}
        seed = w / "seed.js"
        seed.write_text("const FONT = %s;\n%s" % (json.dumps(font), _SEED_DESIGNER), encoding="utf-8")
        r = mock(state, [seed], fonts=fonts_for(model))[0]
        if not r["ok"]:
            return False, "seed: %s" % r["error"]
        st = C.load_json(state)
        cols = {c["id"]: c["name"] for c in st["collections"]}
        for v in st["variables"]:
            if (cols[v["col"]], v["name"]) == ("Responsive", "grid/gutter"):
                v["values"][list(v["values"])[2]] = 20
        C.save_json(state, st)
        notes = []
        code, out, _ = verify_and_compare(FIXTURE, state, w)
        rep = C.load_json(w / "verify-report.json")
        names = (w / "dump-names.txt").read_text(encoding="utf-8").split("\n")
        designer = {"Theme:custom/foo", "My/Title", "My/Glow"}
        ok1 = (code == 1 and set(rep["designer"]) == designer and not designer & set(names)
               and "Responsive:grid/gutter" in names and not any("canvas" in e for e in rep["errors"]))
        notes.append("compare: designer %s, names %s" % (sorted(rep["designer"]), [n for n in names if n]))
        build = w / "build"
        code, out = cli("dump", "--names", "@%s" % (w / "dump-names.txt"), "--model", FIXTURE, "--out", build)
        mock(state, chunks_in(build, "dump-"), save_to=build)
        merged = w / "merged.json"
        code, out = cli("ingest", *sorted(build.glob("dump-*.out.json")), "--model", FIXTURE, "--out", merged,
                        "--partial", "--drop-missing", w / "verify-report.json")
        ok2 = code == 0 and not C.validate_model(C.load_json(merged), strict=False)
        notes.append("ingest exit %d" % code)
        code, out, _ = verify_and_compare(merged, state, w, "figma-model-2.json")
        ok3 = code == 0 and "designer items (3)" in out
        notes.append("verify again exit %d" % code)
        # the designer's names given by hand: dumped, then skipped by ingest with a note
        code, out = cli("dump", "--names", "Theme:custom/foo,My/Title,Responsive:grid/gutter", "--model", merged,
                        "--out", build)
        mock(state, chunks_in(build, "dump-"), save_to=build)
        m3 = w / "m3.json"
        code, out = cli("ingest", *sorted(build.glob("dump-*.out.json")), "--model", merged, "--out", m3,
                        "--partial")
        ok4 = code == 0 and "designer items kept in Figma" in out and \
            not any(v["name"] == "custom/foo" for c in C.load_json(m3)["collections"] for v in c["variables"])
        notes.append("by hand: exit %d" % code)
        # a house-named extra without a WEB code syntax: the merged model would be invalid, so nothing is written
        st = C.load_json(state)
        theme_id = next(c["id"] for c in st["collections"] if c["name"] == "Theme")
        mode = next(c for c in st["collections"] if c["name"] == "Theme")["modes"][0]["modeId"]
        st["variables"].append({"id": "VariableID:999:1", "name": "text/success", "type": "COLOR", "col": theme_id,
                                "values": {mode: {"r": 0, "g": 0.5, "b": 0, "a": 1}}, "scopes": ["TEXT_FILL"]})
        next(c for c in st["collections"] if c["id"] == theme_id)["varIds"].append("VariableID:999:1")
        C.save_json(state, st)
        code, out, _ = verify_and_compare(merged, state, w, "figma-model-3.json")
        code, out = cli("dump", "--names", "@%s" % (w / "dump-names.txt"), "--model", merged, "--out", build)
        mock(state, chunks_in(build, "dump-"), save_to=build)
        m4 = w / "m4.json"
        code, out = cli("ingest", *sorted(build.glob("dump-*.out.json")), "--model", merged, "--out", m4,
                        "--partial")
        ok5 = code == 1 and not m4.exists() and "nothing written" in out
        notes.append("invalid merge: exit %d, written %s" % (code, m4.exists()))
        return ok1 and ok2 and ok3 and ok4 and ok5, "; ".join(notes)


def t_stale_verify():
    """A new verify round gets a new nonce and forgets the last round's returns: returns saved in an earlier round
    are ignored, so compare cannot confirm a file the designer changed since (D18)."""
    if not NODE:
        return SKIP
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        build = w / "build"
        code, out = cli("verify", FIXTURE, "--out", build)
        mock(state, chunks_in(build, "verify-"), save_to=build)
        old_nonce = C.load_json(build / "verify-plan.json")["nonce"]
        keep = w / "old"
        keep.mkdir()
        for p in build.glob("verify-*.out.json"):
            shutil.copy(p, keep / p.name)
        code, out = cli("compare", FIXTURE, *sorted(build.glob("verify-*.out.json")), "--out", w / "fm.json")
        if code:
            return False, "baseline compare: " + out[-200:]
        st = C.load_json(state)
        for v in st["variables"]:
            if v["name"] == "surface/page":
                v["desc"] += " Edited."
        C.save_json(state, st)
        code, out = cli("verify", FIXTURE, "--out", build)
        new_nonce = C.load_json(build / "verify-plan.json")["nonce"]
        forgot = not list(build.glob("verify-*.out.json"))
        # the agent runs only the first chunk; the earlier returns of the others are still around
        mock(state, [build / "verify-01.js"], save_to=build)
        for p in keep.glob("*.out.json"):
            if not (build / p.name).exists():
                shutil.copy(p, build / p.name)
        code, out = cli("compare", FIXTURE, *sorted(build.glob("verify-*.out.json")), "--out", w / "fm.json")
        ok = (new_nonce != old_nonce and forgot and code == 1 and "older plan" in out
              and not (w / "fm.json").exists())
        return ok, "nonce %s -> %s; old returns removed %s; compare exit %d: %s" % (
            old_nonce, new_nonce, forgot, code, [ln for ln in out.splitlines() if "older" in ln or "FAILED" in ln][:2])


def t_transcription():
    """Every build chunk checks the hash of its data before any write: one changed digit in a copied chunk stops it
    with TRANSCRIPTION_MISMATCH and writes nothing. js_stringify writes what JSON.stringify writes in Node."""
    if not NODE:
        return SKIP
    vals = [0.1, 1e-7, 5e-05, 0.000123, 1.5e16, 1e21, 1e22, 123.456, -0.04, 16, 2 ** 53, -1.25e-9, "çğ · ≥  ",
            {"10": 1, "a": [None, True], "2": 3}, [[1, "x"], {"b": 0.5}]]
    p = subprocess.run([NODE, "-e", "const v = %s; console.log(JSON.stringify(v.map(x => JSON.stringify(x))));"
                        % F.js_json(vals)], capture_output=True, text=True)
    if p.returncode:
        return False, p.stderr[-200:]
    node = json.loads(p.stdout)
    bad = [(v, a, F.js_stringify(C.normalise_numbers(v))) for v, a in zip(vals, node)
           if a != F.js_stringify(C.normalise_numbers(v))]
    with Work() as w:
        build = w / "build"
        cli("build", FIXTURE, "--out", build)
        model = C.load_json(FIXTURE)
        st = w / "s.json"
        mock(st, [build / "01-pages.js", build / "02-primitives.js"], fresh=True, fonts=fonts_for(model))
        theme = build / "03-theme.js"
        text = theme.read_text(encoding="utf-8")
        start = text.index("const D = ")
        i = next(j for j in range(start, len(text)) if text[j].isdigit() and text[j - 1] in ".:")
        digit = "1" if text[i] != "1" else "2"
        theme.write_text(text[:i] + digit + text[i + 1:], encoding="utf-8")
        r = mock(st, [theme], fonts=fonts_for(model))[0]
        names = [c["name"] for c in C.load_json(st)["collections"]]
        changed = (not r["ok"] and "TRANSCRIPTION_MISMATCH" in (r["error"] or "") and "Theme" not in names)
        others = []
        for f in chunks_in(build, "0"):
            t = f.read_text(encoding="utf-8")
            others.append("TRANSCRIPTION_MISMATCH" in t)
    ok = not bad and changed and all(others)
    return ok, "js_stringify vs JSON.stringify: %s; changed digit: %s; every build chunk checks: %s" % (
        "agree on %d values" % len(vals) if not bad else bad[:2], (r["error"] or "")[:70], all(others))


def t_prune():
    """prune removes named leftovers only. A model that lost the mono role leaves the Mono styles and tokens in Figma
    as extra items: prune refuses a name outside that list, stops with IN_USE while an item that stays still uses one
    on the list, removes exactly the names given, and the next verify is clean."""
    if not NODE:
        return SKIP
    drop_styles = {"Mono/MD", "Mono/SM"}
    drop_vars = {"font-family/mono", "font-weight/mono", "font-size/mono/md", "font-size/mono/sm",
                 "line-height/mono/md", "line-height/mono/sm"}
    extra = {"Responsive:" + n for n in drop_vars} | drop_styles
    with Work() as w:
        state, _ = build_and_run(FIXTURE, w)
        small = C.load_json(FIXTURE)
        small["textStyles"] = [x for x in small["textStyles"] if x["name"] not in drop_styles]
        for c in small["collections"]:
            if c["name"] == "Responsive":
                c["variables"] = [v for v in c["variables"] if v["name"] not in drop_vars]
        mp = w / "small.json"
        C.save_json(mp, small)
        build = w / "build"
        code, out, _ = verify_and_compare(mp, state, w)
        rep = C.load_json(w / "verify-report.json")
        if code or set(rep["extra"]) != extra:
            return False, "baseline: exit %s, extra %s" % (code, rep["extra"])
        code, out = cli("prune", mp, "--names", "Theme:text/primary", "--out", build)
        if code != 2 or "not among the extra items" not in out or (build / "prune.js").exists():
            return False, "a name outside the extra list: exit %s, %s" % (code, out[-160:])
        code, out = cli("prune", mp, "--names", *sorted("Responsive:" + n for n in drop_vars), "--out", build)
        res = mock(state, [build / "prune.js"])
        st = C.load_json(state)
        if code or res[0]["ok"] or "IN_USE" not in (res[0]["error"] or "") or len(st["textStyles"]) != 21 or \
                len(st["variables"]) != sum(len(c["variables"]) for c in C.load_json(FIXTURE)["collections"]):
            return False, "variables still bound by the Mono styles: %s" % (res[0]["error"] or res[0]["ret"])
        code, out = cli("prune", mp, "--names", *sorted(extra), "--out", build)
        text = (build / "prune.js").read_text(encoding="utf-8")
        res = mock(state, [build / "prune.js"], save_to=build)
        ret = res[0]["ret"] or {}
        if code or not res[0]["ok"] or (ret.get("removed"), ret.get("variables"), ret.get("text"), ret.get("gone"),
                                        ret.get("errors")) != (8, 6, 2, [], []):
            return False, "prune: exit %s, %s" % (code, res[0]["error"] or ret)
        if res[0]["bytes"] > F.RETURN_LIMIT or len(text) > F.CHUNK_LIMIT:
            return False, "prune sizes: return %d bytes, chunk %d chars" % (res[0]["bytes"], len(text))
        code, out, _ = verify_and_compare(mp, state, w)
        rep = C.load_json(w / "verify-report.json")
        if code or rep["extra"] or rep["mismatch"] or rep["missing"]:
            return False, "after prune: exit %s, %s" % (code, {k: rep[k] for k in ("extra", "mismatch", "missing")})
        code, out = cli("prune", mp, "--names", "Mono/MD", "--out", build)
        if code != 2:
            return False, "a second prune of a removed name: exit %s" % code
        bad = build / "prune-edited.js"
        code, out = cli("verify", mp, "--out", build)
        bad.write_text(text.replace('"Mono/SM"', '"Body/MD"'), encoding="utf-8")
        res = mock(state, [bad])
        if res[0]["ok"] or "TRANSCRIPTION_MISMATCH" not in (res[0]["error"] or ""):
            return False, "an edited prune chunk ran: %s" % (res[0]["error"] or res[0]["ret"])
        return True, ("8 leftovers removed by name (6 variables, 2 text styles); a name outside the extra list is "
                      "refused; IN_USE and an edited chunk stop before removing; verify is clean afterwards")


TESTS = [
    ("F01", "figma: chunks pass node --check", t_syntax),
    ("F02", "figma: chunk sizes and forward-alias-safe splits", t_sizes),
    ("F03", "figma: build twice on the mock, second run unchanged", t_build_twice),
    ("F04", "figma: verify Client-01, JS and Python hashes agree", t_verify_client01),
    ("F05", "figma: two-mode model, non-ASCII, direct hash parity", t_verify_two_mode),
    ("F06", "figma: compare catches changes by name", t_mismatch),
    ("F07", "figma: dump --names and ingest --partial", t_dump_names_partial),
    ("F08", "figma: dump --all and ingest round trip", t_dump_all_ingest),
    ("F09", "figma: every return under 3.5 KB", t_return_sizes),
    ("F10", "figma: pre-checks stop before writing", t_prechecks),
    ("F11", "figma: pages in an existing and a new file", t_pages_existing),
    ("F12", "figma: verify --from continues a cut page", t_verify_continue),
    ("F13", "figma: probe and probe-read", t_probe),
    ("F14", "figma: CLI help, exit codes, compact output", t_cli),
    ("F15", "figma: a type-variable change loads the bound styles' fonts", t_type_change_fonts),
    ("F16", "figma: sync keeps the designer's items out and never writes an invalid model", t_sync_designer_items),
    ("F17", "figma: a new verify round rejects the returns of an earlier one", t_stale_verify),
    ("F18", "figma: a changed copy of a build chunk stops before writing", t_transcription),
    ("F19", "figma: the --- dividers carry the canvas and compare checks them", t_dividers_canvas),
    ("F20", "figma: an extra --- of the designer's is left alone; one in a house position is the house divider",
     t_dividers_designer),
    ("F21", "figma: a stand-in probe-read picks is recorded as an assumption", t_probe_assumption),
    ("F22", "figma: in a file with no house page the designer's --- dividers stay theirs", t_dividers_no_house_page),
    ("F23", "figma: a designer's collection under a house name is reported by the probe and never built over",
     t_existing_collisions),
    ("F24", "figma: the probe knows the file by its key, never by its name; another file's key is refused",
     t_probe_file_key),
    ("F25", "figma: with the designer's own styles in the file the style chunks run without an error",
     t_designer_styles_present),
    ("F26", "figma: prune removes named leftovers only; other names, items in use and edited chunks stop it",
     t_prune),
]

if __name__ == "__main__":
    fails = 0
    for tid, title, fn in TESTS:
        try:
            ok, detail = fn()
        except Exception as e:          # report and go on, as run_tests.py does
            ok, detail = False, "raised %s: %s" % (type(e).__name__, e)
        fails += not ok
        print("%s %-4s %s: %s" % ("PASS" if ok else "FAIL", tid, title, str(detail)[:300]))
    sys.exit(1 if fails else 0)
