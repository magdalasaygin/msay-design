#!/usr/bin/env python3
"""Run every msay-design test and print a pass/fail table.

What runs:
  - selftest() of every scripts/cw_*.py module (a module that does not import, or has no selftest, fails);
  - every test in tests/test_*.py. Each file exposes TESTS = [(id, title, fn)]; fn() returns (ok, detail).
    Returning None counts as a pass; raising counts as a failure.

Usage:
  run_tests.py                 run everything
  run_tests.py -k T1           only ids or titles containing T1 (case-insensitive)
  run_tests.py --list          list the tests without running them
  run_tests.py --verbose       full details and tracebacks
Exit 0 when everything passes, 1 when anything fails, 2 on a usage error.
"""
import argparse
import importlib.util
import os
import sys
import time
import traceback
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
COMPACT_LIMIT = 3500          # bytes of table output before passing rows are folded (unless --verbose)


def _load(path):
    name = path.stem
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


def _run(fn, verbose):
    cwd = os.getcwd()
    t0 = time.time()
    try:
        res = fn()
        if res is None:
            ok, detail = True, ""
        elif isinstance(res, tuple):
            ok, detail = bool(res[0]), (str(res[1]) if len(res) > 1 else "")
        else:
            ok, detail = bool(res), ""
    except BaseException as e:            # a crash is a failure, never the end of the run
        if isinstance(e, KeyboardInterrupt):
            raise
        tb = traceback.format_exc() if verbose else traceback.format_exc().strip().split("\n")[-1]
        ok, detail = False, "raised %s" % tb
    finally:
        os.chdir(cwd)
    return ok, detail, time.time() - t0


def collect():
    """[(id, title, fn or None, load error or None)] in run order: module selftests first, then test files."""
    sys.path[:0] = [str(SCRIPTS_DIR), str(TESTS_DIR)]
    entries = []
    for p in sorted(SCRIPTS_DIR.glob("cw_*.py")):
        try:
            mod = _load(p)
        except BaseException as e:
            entries.append(("ST-" + p.stem, p.name + " import", None, "import failed: %s: %s" % (type(e).__name__, e)))
            continue
        fn = getattr(mod, "selftest", None)
        if not callable(fn):
            entries.append(("ST-" + p.stem, p.name + " selftest()", None, "no selftest() function"))
        else:
            entries.append(("ST-" + p.stem, p.stem + ".selftest()", fn, None))
    for p in sorted(TESTS_DIR.glob("test_*.py")):
        try:
            mod = _load(p)
        except BaseException as e:
            entries.append(("IMPORT-" + p.stem, p.name, None, "import failed: %s: %s" % (type(e).__name__, e)))
            continue
        tests = getattr(mod, "TESTS", None)
        if not isinstance(tests, list):
            entries.append(("IMPORT-" + p.stem, p.name, None, "no TESTS list"))
            continue
        for item in tests:
            tid, title, fn = item
            entries.append((tid, title, fn, None))
    return entries


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the msay-design tests and module selftests; print a table.")
    ap.add_argument("-k", metavar="PATTERN", help="only tests whose id or title contains PATTERN")
    ap.add_argument("--list", action="store_true", help="list the tests and exit")
    ap.add_argument("--verbose", action="store_true", help="full details and tracebacks")
    a = ap.parse_args(argv)
    entries = collect()
    if a.k:
        pat = a.k.lower()
        entries = [e for e in entries if pat in e[0].lower() or pat in e[1].lower()]
    if a.list:
        for tid, title, _, err in entries:
            print("%-22s %s%s" % (tid, title, "  [%s]" % err if err else ""))
        return 0
    rows = []
    for tid, title, fn, err in entries:
        if err:
            rows.append((tid, title, False, err, 0.0))
            continue
        ok, detail, secs = _run(fn, a.verbose)
        rows.append((tid, title, ok, detail, secs))
    width = 300 if a.verbose else 150
    lines = ["%-22s %-4s %6s  %s" % ("ID", "", "TIME", "TITLE: DETAIL")]
    for tid, title, ok, detail, secs in rows:
        text = title + (": " + detail if detail else "")
        if not a.verbose and len(text) > width:
            text = text[:width - 1] + "…"
        lines.append("%-22s %-4s %5.1fs  %s" % (tid, "PASS" if ok else "FAIL", secs, text))
    failed = [r for r in rows if not r[2]]
    summary = "%d passed, %d failed, %d total" % (len(rows) - len(failed), len(failed), len(rows))
    out = "\n".join(lines)
    if not a.verbose and len(out) > COMPACT_LIMIT:
        passed = [r[0] for r in rows if r[2]]
        out = "\n".join([lines[0]] + ["%-22s %-4s %5.1fs  %s" % (r[0], "FAIL", r[4], (r[1] + ": " + r[3])[:width])
                                      for r in failed] + ["PASS: " + ", ".join(passed)])
    print(out)
    print(summary)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
