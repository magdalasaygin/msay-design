#!/usr/bin/env python3
"""T3, the synthetic projects end to end (BLUEPRINT 6): Kavruk, Paralel (dark mode) and Minimal Mono.

Each fixture runs the pipeline of SKILL.md with the real CLIs, in a temporary $OUT, as the agent would:
  step 1  cw_common.py validate answers.json
  step 3  cw_model.py answers.json --out model.json --preview preview.md          (exit 0: nothing to decide)
  step 5  cw_figma.py build model.json --out build/, then every build chunk in the Node mock of the Plugin API
  step 6  cw_figma.py verify, the verify chunks in the mock, their returns saved as build/verify-NN.out.json,
          cw_figma.py compare (figma-model.json, source figma-verified), cw_check.py model.json figma-model.json
  step 7  cw_tailwind.py figma-model.json (self-check 0 mismatches), cw_report.py model.json figma-model.json
Without Node the round trip falls back to the Python side of the hash contract (cw_figma._fake_verify): it proves
less, and the detail says which one ran. Contrast (D11, D25, D26): every Theme pair meets the target in every Theme
mode, or a documented placement rule covers it.

Run directly for the table:  python3 tests/test_t3_synthetic.py [--keep DIR] [--verbose]
Each test returns (ok, detail). run_tests.py collects TESTS.
"""
import argparse
import atexit
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
for _p in (str(SCRIPTS_DIR), str(TESTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import cw_common as C  # noqa: E402
import cw_figma as F  # noqa: E402
import cw_model as M  # noqa: E402
import test_figma as TF  # noqa: E402  the Node mock helpers

SYN = TESTS_DIR / "fixtures" / "synthetic"
FIXTURES = ["kavruk", "paralel", "minimal-mono"]
REPORT_SECTIONS = 11
_TR = re.compile(r"[çğıİöşüÇĞÖŞÜ]")

_cache = {}
_keep = {"dir": None}


def _cli(script, args, cwd):
    p = subprocess.run([sys.executable, str(SCRIPTS_DIR / script)] + [str(a) for a in args], cwd=str(cwd),
                       capture_output=True, text=True, timeout=600)
    return p.returncode, (p.stdout + p.stderr).strip()


def _round_trip_mock(out, model):
    """Build chunks and verify chunks in the Node mock; returns (step rows, compare exit code, compare output)."""
    rows = []
    state = out / "build" / "mock-state.json"
    res = TF.mock(state, TF.chunks_in(out / "build", "0"), fresh=True, fonts=TF.fonts_for(model))
    errs = [(r["file"], r["error"] or (r["ret"] or {}).get("errors")) for r in res
            if r["error"] or (r["ret"] or {}).get("errors")]
    made = sum((r["ret"] or {}).get("created", 0) for r in res)
    rows.append(("mock build", 1 if errs else 0, "%d chunks, %d items created%s" % (
        len(res), made, "; errors %s" % errs[:2] if errs else "")))
    code, text = _cli("cw_figma.py", ["verify", "model.json", "--out", "build/"], out)
    rows.append(("cw_figma verify", code, text.splitlines()[0][:120] if text else ""))
    vres = TF.mock(state, TF.chunks_in(out / "build", "verify-"), save_to=out / "build")
    rows.append(("mock verify", 0 if all(r["ok"] for r in vres) else 1, "%d chunks" % len(vres)))
    code, text = _cli("cw_figma.py", ["compare", "model.json"] + sorted(
        str(p.relative_to(out)) for p in (out / "build").glob("verify-*.out.json")) +
        ["--out", "figma-model.json"], out)
    return rows, code, text


def _round_trip_python(out, model):
    """No Node: the verify returns the Python hash contract predicts for an equal file, compared in process."""
    pages = F.plan_pages(F.verify_jobs(model), F.PLAN_BUDGET)
    rep = F.compare(model, F._fake_verify(model, pages))
    if rep["ok"]:
        m = copy.deepcopy(model)
        m["source"] = "figma-verified"
        C.save_model(out / "figma-model.json", m, validate=True, strict=False)
    return [("python hashes", 0 if rep["ok"] else 1, "%d verify pages" % len(pages))], 0 if rep["ok"] else 1, \
        "compare (python): %s" % ("OK" if rep["ok"] else rep["mismatch"][:3] or rep["gaps"][:3])


def pipeline(name):
    """Run every step for one fixture; returns a dict with the step rows, the in-process build and the outputs."""
    if name in _cache:
        return _cache[name]
    base = Path(_keep["dir"]) if _keep["dir"] else _temp_base()
    out = base / name
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copy(SYN / ("%s.json" % name), out / "answers.json")
    r = {"name": name, "out": out, "rows": [], "ok": False}
    rows = r["rows"]
    try:
        code, text = _cli("cw_common.py", ["validate", "answers.json"], out)
        rows.append(("validate", code, text.splitlines()[0][:120] if text else ""))
        code, text = _cli("cw_model.py", ["answers.json", "--out", "model.json", "--preview", "preview.md"], out)
        rows.append(("cw_model", code, text.splitlines()[0][:140] if text else ""))
        r["model_out"] = text
        if code != 0:
            return _done(r)
        model = C.load_model(out / "model.json")
        r["model"] = model
        r["build"] = M.build(C.load_json(out / "answers.json"), base_dir=out)    # the contrast detail, in process
        code, text = _cli("cw_figma.py", ["build", "model.json", "--out", "build/"], out)
        rows.append(("cw_figma build", code, text.splitlines()[0][:120] if text else ""))
        if code != 0:
            return _done(r)
        r["method"] = "node mock" if TF.NODE else "python hashes"
        trip, code, text = (_round_trip_mock if TF.NODE else _round_trip_python)(out, model)
        rows.extend(trip)
        rows.append(("cw_figma compare", code, text.splitlines()[0][:140] if text else ""))
        if code != 0:
            return _done(r)
        fm = C.load_model(out / "figma-model.json")
        r["figma"] = fm
        code, text = _cli("cw_check.py", ["model.json", "figma-model.json", "--answers", "answers.json",
                                          "--out", "checks.json"], out)
        rows.append(("cw_check", code, text.splitlines()[0][:140] if text else ""))
        r["checks"] = C.load_json(out / "checks.json") if (out / "checks.json").exists() else None
        code, text = _cli("cw_tailwind.py", ["figma-model.json"], out)
        rows.append(("cw_tailwind", code, text.splitlines()[0][:140] if text else ""))
        try:   # the CLI prints its report as one JSON line: self-check counts, mismatches, issues, written path
            r["tw"] = json.loads(text.splitlines()[0])
        except (ValueError, IndexError):
            r["tw"] = {}
        css = out / fm["codegen"]["outFile"]
        r["css"] = css.read_text(encoding="utf-8") if css.exists() else ""
        meta = Path(str(css) + ".meta.json")
        r["meta"] = C.load_json(meta) if meta.exists() else None
        code, text = _cli("cw_report.py", ["model.json", "figma-model.json"], out)
        rows.append(("cw_report", code, text.splitlines()[0][:140] if text else ""))
        rep = out / "FOUNDATION-REPORT.md"
        r["report"] = rep.read_text(encoding="utf-8") if rep.exists() else ""
        r["ok"] = all(c == 0 for _, c, _ in rows)
    except Exception as e:  # noqa: BLE001  a crash is a failed step, reported in the table
        rows.append(("crash", 1, "%s: %s" % (type(e).__name__, e)))
    return _done(r)


def _temp_base():
    """One temporary folder per run, removed when the process ends (--keep keeps the files instead)."""
    if "tmp" not in _cache:
        _cache["tmp"] = Path(tempfile.mkdtemp(prefix="cw-t3-"))
        atexit.register(shutil.rmtree, str(_cache["tmp"]), True)
    return _cache["tmp"]


def _done(r):
    _cache[r["name"]] = r
    return r


def _failed_step(r):
    bad = [(s, c, t) for s, c, t in r["rows"] if c != 0]
    return ("%s exit %d: %s" % bad[0]) if bad else None


# ---------------------------------------------------------------------------------------------------------------
# Per-fixture assertions
# ---------------------------------------------------------------------------------------------------------------

def _contrast(r):
    """(ok, text): every Theme mode of the model has a contrast summary and no uncovered pair."""
    modes = next(c["modes"] for c in r["model"]["collections"] if c["role"] == "theme")
    summ = r["build"]["contrast"]
    missing = [m for m in modes if m not in summ]
    unc = {m: s["uncovered"] for m, s in summ.items() if s["uncovered"]}
    parts = ["%s %d pairs: %d pass, %d large, %d exempt, %d covered by a rule" % (
        m, s["pairs"], s["pass"], s["large"], s["exempt"], s["covered"]) for m, s in summ.items()]
    if missing or unc:
        return False, "modes without a summary %s; uncovered %s" % (missing, unc)
    return True, "; ".join(parts)


def _check_summary(r):
    res = r["checks"] or {}
    st = (res.get("summary") or {}).get("byStatus") or {}
    warns = sorted({c["id"] for c in res.get("checks") or [] if c.get("status") == "warn"})
    return st, warns


def evaluate(name):
    """(ok, detail) for one fixture: every step exits 0 and every output holds what the next reader needs."""
    r = pipeline(name)
    bad = _failed_step(r)
    if bad:
        return False, bad
    fm, css, meta, rep = r["figma"], r["css"], r["meta"], r["report"]
    probs = []
    if fm.get("source") != "figma-verified":
        probs.append("figma-model source %r" % fm.get("source"))
    st, warns = _check_summary(r)
    if st.get("error"):
        probs.append("%d check errors" % st["error"])
    if r["checks"] and r["checks"].get("roundTrip"):
        probs.append("round trip differences %s" % r["checks"]["roundTrip"][:2])
    if r["build"]["decisions"]:
        probs.append("decisions %s" % [d["text"] for d in r["build"]["decisions"]][:2])
    ok_c, ctext = _contrast(r)
    if not ok_c:
        probs.append(ctext)
    tw = r.get("tw") or {}
    if not css or meta is None or tw.get("mismatches") != 0 or not tw.get("clean") or not tw.get("checks"):
        probs.append("CSS %d chars, meta %s, self-check %s checks, %s mismatches, clean %s" % (
            len(css), "found" if meta else "missing", tw.get("checks"), tw.get("mismatches"), tw.get("clean")))
    dark = any(c["role"] == "theme" and "Dark" in c["modes"] for c in fm["collections"])
    if dark and ".dark" not in css:
        probs.append("a Dark Theme mode but no .dark block in the CSS")
    nsec = len(re.findall(r"^## \d+\. ", rep, re.M))
    if nsec != REPORT_SECTIONS or not _TR.search(rep):
        probs.append("report: %d sections, Turkish characters %s" % (nsec, bool(_TR.search(rep))))
    eng = [ln for ln in rep.splitlines() if "modülü, İngilizce)" in ln or "(İngilizce) " in ln]
    if eng:   # an English module warning without a Turkish version (cw_model.tr_warning)
        probs.append("report has untranslated module text: %s" % eng[0][:140])
    if probs:
        return False, "; ".join(probs)[:600]
    cnt = "/".join(str(len(c["variables"])) for c in fm["collections"])
    return True, "%s; %s vars, %d/%d/%d styles; %s round trip, figma-verified; checks %d errors, %d warn%s; CSS %d " \
                 "lines, self-check %d values, 0 mismatches%s; report %d sections" % (
                     ", ".join(fm["collections"][1]["modes"]), cnt, len(fm["textStyles"]), len(fm["effectStyles"]),
                     len(fm["gridStyles"]), r["method"], st.get("error", 0), st.get("warn", 0),
                     (" (%s)" % ", ".join(warns)) if warns else "", css.count("\n") + 1, tw["checks"],
                     ", .dark block" if dark else "", nsec)


def t_fixture(name):
    return lambda: evaluate(name)


def t_contrast():
    """D11: every Theme pair meets the target in every mode, or has a documented placement rule (D25, D26)."""
    out = []
    for name in FIXTURES:
        r = pipeline(name)
        if "build" not in r:
            return False, "%s: %s" % (name, _failed_step(r))
        ok, text = _contrast(r)
        if not ok:
            return False, "%s: %s" % (name, text)
        out.append("%s: %s" % (name, text))
    return True, " | ".join(out)


def t_report_defaults():
    """The report's defaults section shows the value the derivation used and why (tone, identity, anchor)."""
    out = []
    for name in FIXTURES:
        r = pipeline(name)
        if not r.get("report"):
            return False, "%s: %s" % (name, _failed_step(r) or "no report")
        sec = r["report"].split("## 8. ", 1)[1].split("\n## ", 1)[0]
        ds = r["build"]["defaults"]
        if ds and "| Neden |" not in sec:
            return False, "%s: the defaults table has no reason column" % name
        tone = [d for d in ds if str(d["source"]).startswith("tone:")]
        for d in tone:
            if "tonun önerisi" not in sec or d["path"] not in sec:
                return False, "%s: %s (%s) not explained in section 8" % (name, d["path"], d["source"])
        out.append("%s %d defaults (%d from the tone)" % (name, len(ds), len(tone)))
    return True, "; ".join(out)


def t_preview():
    """preview.md (Turkish, step 4) holds the palette with contrast, the type scale in px and rem per mode, shape,
    density, icons, defaults and the checks."""
    heads = ["Renkler ve kontrast", "Tipografi", "Şekil, yoğunluk, ikonlar", "Varsayımlar ve varsayılanlar",
             "### Varsayımlar", "### Ajans varsayılanları", "hepsinin kanvası #111111 (3 ayraç dahil)"]
    for name in FIXTURES:
        r = pipeline(name)
        p = r["out"] / "preview.md"
        if not p.exists():
            return False, "%s: no preview.md (%s)" % (name, _failed_step(r))
        text = p.read_text(encoding="utf-8")
        miss = [h for h in heads if h not in text]
        if miss or "rem" not in text or "Mobil" not in text:
            return False, "%s: preview lacks %s" % (name, miss or "rem or Mobil")
    return True, "3 previews with palette, contrast, type (px, rem, three modes), shape and defaults"


TESTS = [("T3-%s" % n, "T3 %s: answers -> Figma mock -> CSS and report" % n, t_fixture(n)) for n in FIXTURES] + [
    ("T3-contrast", "T3 every Theme pair passes or has a placement rule, per mode", t_contrast),
    ("T3-defaults", "T3 report section 8 explains every default (tone, identity, anchor)", t_report_defaults),
    ("T3-preview", "T3 preview.md complete for the designer (Turkish)", t_preview),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description="T3: run Kavruk, Paralel and Minimal Mono end to end and print a table.")
    ap.add_argument("--keep", metavar="DIR", help="run in DIR/<fixture> and keep the files")
    ap.add_argument("--verbose", action="store_true", help="every step of every fixture")
    a = ap.parse_args(argv)
    if a.keep:
        _keep["dir"] = a.keep
    ok_all = True
    for tid, title, fn in TESTS:
        ok, detail = fn()
        ok_all &= bool(ok)
        line = "%-16s %-4s %s" % (tid, "PASS" if ok else "FAIL", detail)
        print(line if a.verbose else line[:240])
    if a.verbose:
        for name in FIXTURES:
            for step, code, text in pipeline(name)["rows"]:
                print("  %-13s %-17s %d  %s" % (name, step, code, text))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
