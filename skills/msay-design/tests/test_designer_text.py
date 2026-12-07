"""What the designer reads (self-review iteration 1, section 4, items 4 to 12).

  4  page margins: the density's margin is recorded as the default, 48 / 32 / 16 is never written into answers.json;
  5  the identity follow-ups have a place in the question queue (interview.md, SKILL.md);
  6  the tone options are ranked by the evidence (interview.md);
  7  a print-only colour keeps hex null; the naive conversion appears only in the report's open items, "yaklaşık";
  8  Turkish uppercase: the lang="tr" note in the preview, the report, the hand-off and the CSS header;
  9  the progress line and the budget for reading the reference sites (interview.md, SKILL.md);
  10 no internal codes in Turkish text: only the report's appendix carries them;
  11 the hand-off: at most 25 lines of text, written by cw_report.py from the report's data;
  12 "ajans kuralı", never "ev kuralı".
Each test returns (ok, detail); run_tests.py collects TESTS.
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
sys.path[:0] = [str(SCRIPTS_DIR), str(TESTS_DIR)]
import cw_common as C  # noqa: E402
import cw_layout as L  # noqa: E402
import cw_model as M  # noqa: E402
import cw_report as R  # noqa: E402
import cw_tailwind as TW  # noqa: E402
import test_t3_synthetic as T3  # noqa: E402

SYN = TESTS_DIR / "fixtures" / "synthetic"
CLIENT01 = TESTS_DIR / "fixtures" / "client01"
EXAMPLES = SKILL_DIR / "assets" / "example-answers"
REFS = SKILL_DIR / "references"
CHAINS = ["kavruk", "paralel", "minimal-mono", "kavruk-preapproved"]
EV_WORDS = re.compile(r"\b[Ee]v (kural|sabit|değer|kapsam|şablon|bant|stil|sıra)")
_cache = {}


def _answers(**extra):
    a = {"format": "msay-answers/1", "project": {"name": "T"},
         "brand": {"colors": [{"name": "Turuncu", "hex": "#C8552D", "from": "HEX", "role": "brand",
                               "confirmed": True}]}}
    a.update(extra)
    return a


def _chain(name):
    """The whole chain of a synthetic fixture (test_t3_synthetic.pipeline), with its three Turkish outputs."""
    r = T3.pipeline(name)
    if not r.get("report"):
        raise AssertionError("%s: the chain did not reach the report: %s" % (name, r.get("rows", [])[-1:]))
    if "texts" not in r:
        hand = r["out"] / R.HANDOFF_NAME
        r["texts"] = {"preview.md": (r["out"] / "preview.md").read_text(encoding="utf-8"),
                      "report": r["report"].split(R.APPENDIX_TITLE)[0],
                      "handoff.md": hand.read_text(encoding="utf-8") if hand.exists() else ""}
        r["appendix"] = r["report"].split(R.APPENDIX_TITLE, 1)[1] if R.APPENDIX_TITLE in r["report"] else ""
    return r


def _client01_report():
    if "client01" not in _cache:
        _cache["client01"] = R.build_report(C.load_json(CLIENT01 / "model.json"), answers=C.load_json(CLIENT01 / "answers.json"),
                                      date="2026-12-05")[0]
    return _cache["client01"]


def _doc(name):
    """A reference file (or SKILL.md) as one line of text: quote markers and line breaks folded."""
    p = SKILL_DIR / name if name == "SKILL.md" else REFS / name
    return re.sub(r"\s+", " ", re.sub(r"(?m)^\s*>\s?", "", p.read_text(encoding="utf-8")))


# ---------------------------------------------------------------------------------------------------------------
# Item 4: page margins
# ---------------------------------------------------------------------------------------------------------------

def t_margin_placeholder():
    probs = []
    errs = C.validate_answers(_answers(density="airy", layout={"pageMargin": dict(C.PAGE_MARGINS)}))
    if len(errs) != 1 or "placeholder" not in errs[0] or "$.layout.pageMargin" not in errs[0]:
        probs.append("48/32/16 with airy is not refused: %s" % errs[:1])
    if C.validate_answers(_answers(density="airy", layout={"pageMargin": {"Desktop": 24, "Tablet": 24, "Mobile": 16}})):
        probs.append("a real margin answer is refused")
    if C.validate_answers(_answers(density="airy")):
        probs.append("answers without layout are refused")
    if "pageMargin" in C.DEFAULT_ANSWERS["layout"]:
        probs.append("DEFAULT_ANSWERS still holds layout.pageMargin")
    full, used = C.apply_defaults(_answers(density="airy"))
    if "pageMargin" in full["layout"] or "layout" in used or "layout.referenceWidths" not in used:
        probs.append("apply_defaults: layout %s, used %s" % (full["layout"], [u for u in used if "layout" in u]))
    files = sorted(EXAMPLES.glob("*.json")) + sorted(SYN.glob("*.json")) + [CLIENT01 / "answers.json"]
    written = [p.name for p in files
               if ((C.load_json(p).get("layout") or {}).get("pageMargin")) == C.PAGE_MARGINS]
    invalid = [p.name for p in files if C.validate_answers(C.load_json(p))]
    if written or invalid:
        probs.append("examples that write the placeholder %s; examples that do not validate %s" % (written, invalid))
    return not probs, "; ".join(probs) or "48/32/16 refused in answers.json, never a default; %d example and " \
        "fixture files hold no placeholder and validate" % len(files)


def t_margin_default():
    probs = []
    want = {"airy": {"Desktop": 120, "Tablet": 40, "Mobile": 20}, "compact": {"Desktop": 24, "Tablet": 24, "Mobile": 16},
            "balanced": {"Desktop": 48, "Tablet": 32, "Mobile": 16}}
    for density, margin in want.items():
        _, full, defaults = M.effective_answers(_answers(density=density))
        rec = [d for d in defaults if d["path"] == "layout.pageMargin"]
        if rec != [{"path": "layout.pageMargin", "value": margin, "source": "density:" + density}]:
            probs.append("%s: %s" % (density, rec))
        if any(d["path"] == "layout" for d in defaults):
            probs.append("%s: the whole layout object is still listed as a default" % density)
    own = M.effective_answers(_answers(density="airy", layout={"pageMargin": {"Desktop": 24, "Tablet": 24,
                                                                              "Mobile": 16}}))[2]
    ovr = M.effective_answers(_answers(density="airy", overrides=[
        {"token": "Responsive:grid/margin", "mode": "Desktop", "value": 48}]))[2]
    if any(d["path"] == "layout.pageMargin" for d in own + ovr):
        probs.append("an answered or overridden margin is listed as a default")
    if R.default_source_label("density:airy") != "yoğunluğa göre (Ferah)" or R.TR_DENSITY != M.TR_DENSITY:
        probs.append("label %r" % R.default_source_label("density:airy"))
    res = M.build(_answers(density="airy"))
    prev = M.preview_markdown(res)
    row = "| Sayfa kenar boşlukları | `layout.pageMargin` | Desktop 120 · Tablet 40 · Mobile 20 | yoğunluğa göre (Ferah) |"
    if row not in prev or "sayfa kenar boşluğu 120 / 40 / 20px" not in prev or "Desktop 48 · Tablet 32" in prev:
        probs.append("the preview does not give one margin (120 / 40 / 20) in both places")
    text, _ = R.build_report(res["model"], answers=_answers(density="airy"), sidecar=res["sidecar"],
                             date="2026-12-05")
    sec8 = text.split("### 8.2", 1)[1].split("\n## 9.", 1)[0]
    grid = text.split("### 6.4 Grid", 1)[1].split("###", 1)[0]
    if row not in sec8 or "| Desktop | 12 | 120px" not in grid or "48 · Tablet 32" in sec8:
        probs.append("the report's section 8.2 and its grid table disagree on the margin")
    return not probs, "; ".join(probs) or "the density's margin is the recorded default (3 densities); an answer or " \
        "an override is not; preview and report give one margin"


def t_defaults_rows():
    recs = [{"path": "project.figma.fileKey", "value": None, "source": "anchor"},
            {"path": "overrides", "value": [], "source": "anchor"},
            {"path": "fonts.roles.mono", "value": None, "source": "derived"},
            {"path": "deferred", "value": ["motion", "z-index"], "source": "anchor"}]
    shown = [r["path"] for r in R.shown_defaults(recs)]
    probs = [] if shown == ["deferred"] else ["shown_defaults kept %s" % shown]
    r = _chain("kavruk-preapproved")
    for name in ("preview.md", "report"):
        t = r["texts"][name]
        for path in ("`project.figma.fileKey`", "`overrides`", "`layout` |"):
            if path in t:
                probs.append("%s lists the empty default %s" % (name, path))
    if len(r["build"]["defaults"]) <= len(R.shown_defaults(r["build"]["defaults"])):
        probs.append("the sidecar should keep every default record")
    # two fields whose stored value is a word of the format are shown in words
    roles = {"fonts": {"roles": {"body": "Kavruk Sans", "mono": None}}}
    want = {("fonts.roles.overline", "body"): "Body rolüyle aynı (Kavruk Sans)",
            ("fonts.roles.overline", "mono"): "Mono rolüyle aynı",
            ("fonts.roles.overline", "Fraunces"): "Fraunces",
            ("deferred", ("motion", "z-index")): "hareket (motion), z-index",
            ("layout.pageMargin", None): "—"}
    for (path, value), text in want.items():
        got = R.default_value(path, list(value) if isinstance(value, tuple) else value, roles)
        if got != text:
            probs.append("default_value(%s, %r) = %r" % (path, value, got))
    k = _chain("kavruk")
    row = "| Overline rolünün fontu | `fonts.roles.overline` | Body rolüyle aynı (Kavruk Sans) | cevaplardan türetildi |"
    deferred = "| Ertelenen konular | `deferred` | hareket (motion), z-index | ajans varsayılanı |"
    for name in ("preview.md", "report"):
        if row not in k["texts"][name] or deferred not in k["texts"][name]:
            probs.append("kavruk %s: the overline or the deferred row is not in words" % name)
    return not probs, "; ".join(probs) or "empty defaults get no row in the preview and the report; the sidecar " \
        "keeps all %d records" % len(r["build"]["defaults"])


# ---------------------------------------------------------------------------------------------------------------
# Item 7: print-only colours
# ---------------------------------------------------------------------------------------------------------------

def _print_only(**c):
    col = {"name": "Yaprak Yeşili", "hex": None, "from": "CMYK", "original": "CMYK 70/20/95/10", "exact": False,
           "role": "print-only", "confirmed": False}
    col.update(c)
    a = _answers()
    a["brand"]["colors"].append(col)
    return a


def t_print_only_answers():
    probs = []
    for src in ("CMYK", "Pantone"):
        errs = C.validate_answers(_print_only(hex="#45B80B", **{"from": src}))
        if len(errs) != 1 or "keeps hex null" not in errs[0]:
            probs.append("a print-only %s colour with a hex is not refused: %s" % (src, errs[:1]))
    if C.validate_answers(_print_only()):
        probs.append("a print-only colour with hex null is refused")
    if C.validate_answers(_print_only(hex="#45B80B", original="#45B80B", **{"from": "HEX"})):
        probs.append("a print-only colour the document gives in HEX is refused")
    want = {"CMYK 70/20/95/10": "#45B80B", "C70 M20 Y95 K10": "#45B80B", "70, 20, 95, 10": "#45B80B",
            "CMYK 0/0/0/0": "#FFFFFF", "CMYK 70/20/95": None, "Pantone 361 C": None, None: None}
    for orig, hx in want.items():
        got = R.approximate_hex({"from": "CMYK", "hex": None, "original": orig})
        if got != hx:
            probs.append("approximate_hex(%r) = %r, want %r" % (orig, got, hx))
    if R.approximate_hex({"from": "CMYK", "hex": "#45B80B", "original": "CMYK 70/20/95/10"}) is not None:
        probs.append("a colour with a screen value gets an approximation")
    stored = [p.name for p in list(EXAMPLES.glob("*.json")) + list(SYN.glob("*.json"))
              for c in (C.load_json(p).get("brand") or {}).get("colors", [])
              if c.get("role") == "print-only" and c.get("hex")]
    if stored:
        probs.append("examples store a hex on a print-only colour: %s" % stored)
    pre = C.load_json(SYN / "kavruk-preapproved.json")
    if any(c.get("confirmed") for c in pre["brand"]["colors"]):
        probs.append("the pre-approved fixture confirms a role nobody confirmed")
    return not probs, "; ".join(probs) or "validate keeps hex null for print-only CMYK and Pantone; the naive " \
        "conversion is computed from 'original' only; no example stores it"


def t_print_only_outputs():
    probs = []
    for name in ("kavruk", "kavruk-preapproved"):
        r = _chain(name)
        rep, prev, hand = r["texts"]["report"], r["texts"]["preview.md"], r["texts"]["handoff.md"]
        line = ("- Yaprak Yeşili (CMYK 70/20/95/10) yalnız baskı rengidir; ekranda kullanılmıyor. Basit dönüşümle ekran "
                "karşılığı yaklaşık #45B80B olur;")
        sec10 = rep.split("## 10. Açık konular", 1)[1].split("\n## ", 1)[0]
        sec3 = rep.split("## 3. Renkler", 1)[1].split("\n## 4.", 1)[0]
        if line not in sec10:
            probs.append("%s: section 10 lacks the approximate conversion" % name)
        if "#45B80B" in sec3 or "#45B80B" in prev or "#45B80B" in r["css"]:
            probs.append("%s: the converted value appears outside the open items" % name)
        if any("yaklaşık" not in ln for ln in rep.splitlines() if "#45B80B" in ln):
            probs.append("%s: the converted value is shown without 'yaklaşık'" % name)
        # one place only: the hand-off names the colour and points at section 10, without the converted value
        short = ("- Yaprak Yeşili (CMYK 70/20/95/10) yalnız baskı rengidir; ekranda kullanılmıyor (ayrıntı raporun "
                 "10. bölümünde).")
        if "#45B80B" in hand or "Basit dönüşümle" in hand or (short not in hand and "Yaprak Yeşili" in hand):
            probs.append("%s: the hand-off repeats the conversion of the print-only colour" % name)
        if "| Yaprak Yeşili | yalnız baskı | CMYK | CMYK 70/20/95/10 | — | — | Yalnız baskı; ekranda kullanılmıyor. |" \
                not in sec3:
            probs.append("%s: the identity table claims a conversion for the print-only colour" % name)
        if "| Yaprak Yeşili | yalnız baskı | CMYK 70/20/95/10 | — | — | — |" not in prev:
            probs.append("%s: the preview's identity table" % name)
        prims = {C.rgba_to_hex(v["values"]["Value"]) for v in r["figma"]["collections"][0]["variables"]
                 if isinstance(v["values"].get("Value"), dict) and "r" in v["values"]["Value"]}
        if "#45B80B" in prims:
            probs.append("%s: the print-only colour became a primitive" % name)
    shown = sum(1 for name in ("kavruk", "kavruk-preapproved")
                if "Yaprak Yeşili" in _chain(name)["texts"]["handoff.md"])
    if not shown:
        probs.append("no fixture shows the print-only colour in the hand-off: the short form is not tested")
    return not probs, "; ".join(probs) or "the naive conversion is in section 10 of the report only, marked yaklaşık; " \
        "the hand-off (%d of 2 show the colour), the tables, the preview, the CSS and the primitives never carry it" % shown


# ---------------------------------------------------------------------------------------------------------------
# Item 8: Turkish uppercase
# ---------------------------------------------------------------------------------------------------------------

def t_uppercase():
    probs = []
    for name in CHAINS:
        r = _chain(name)
        for doc, text in r["texts"].items():
            if C.UPPERCASE_NOTE_TR not in text:
                probs.append("%s %s: no lang=tr note" % (name, doc))
        head = r["css"].split("*/", 1)[0]
        if C.UPPERCASE_NOTE_CSS not in head or not r["figma"]["codegen"].get("uppercaseLangNote"):
            probs.append("%s: the CSS header has no lang=tr comment" % name)
    if not C.UPPERCASE_NOTE_CSS.isascii() or 'lang="tr"' not in C.UPPERCASE_NOTE_CSS \
            or 'lang="tr"' not in C.UPPERCASE_NOTE_TR:
        probs.append("the notes must name lang=\"tr\" (the CSS one in ASCII)")
    # Client-01's own codegen block has no such key: its CSS is byte-identical, without the comment
    client01_css = (CLIENT01 / "expected.css").read_text(encoding="utf-8")
    got = TW.generate(C.load_json(CLIENT01 / "model.json"), codegen=C.load_json(CLIENT01 / "codegen.json"),
                      allow_unverified=True)["css"]
    if C.UPPERCASE_NOTE_CSS in client01_css or got != client01_css:
        probs.append("the Client-01 CSS changed")
    plain = TW.generate(TW.example_model(), allow_unverified=True)["css"]
    if C.UPPERCASE_NOTE_CSS in plain:
        probs.append("a model without an uppercase style gets the comment")
    root, errs = C.load_schema("model"), []
    C._check(dict(C.house_codegen("x")), root["$defs"]["codegen"], root, "$.codegen", errs)
    if C.house_codegen("x").get("uppercaseLangNote") is not True or errs:
        probs.append("house_codegen does not set a valid uppercaseLangNote: %s" % errs[:1])
    bad = []
    C._check(dict(C.house_codegen("x"), uppercaseLangNote="yes"), root["$defs"]["codegen"], root, "$.codegen", bad)
    if not bad:
        probs.append("the model schema accepts a non-boolean uppercaseLangNote")
    for doc in ("typography.md", "interview.md"):
        if C.UPPERCASE_NOTE_TR not in _doc(doc):
            probs.append("%s does not quote the note word for word" % doc)
    if _doc("interview.md").count(C.UPPERCASE_NOTE_TR) < 3:
        probs.append("interview.md: the note belongs in the preview template, the hand-off template and the answers")
    if "uppercaseLangNote" not in _doc("tailwind.md"):
        probs.append("tailwind.md does not name codegen.uppercaseLangNote")
    return not probs, "; ".join(probs[:4]) or "the lang=tr note is in the preview, the report, the hand-off and the " \
        "CSS header of %d chains; Client-01's CSS is unchanged; typography.md and interview.md quote it" % len(CHAINS)


# ---------------------------------------------------------------------------------------------------------------
# Items 10 and 12: no internal codes, "ajans" wording
# ---------------------------------------------------------------------------------------------------------------

def t_code_helpers():
    probs = []
    got = C.internal_codes("kural (D7), K-01 #D25A1E color/D1 UD-3 F-ARCH-5 T-C13 TW-A TW-E2 CW-D18 FIG-L1 LAY-13 COL-2 "
                           "#4F2D1F D65x 3D AA-D2 WCAG 2.2 (D21, F-ARCH-5)")
    want = ["D7", "K-01", "UD-3", "F-ARCH-5", "T-C13", "TW-A", "TW-E2", "CW-D18", "FIG-L1", "LAY-13", "COL-2", "D21"]
    if got != want:
        probs.append("internal_codes: %s" % got)
    for src, out in (("20px is not on the spacing scale (D5)", "20px is not on the spacing scale"),
                     ("static copy (D6; UD-7 option A) found", "static copy found"),
                     ("Brand surface (D25, UD-3)", "Brand surface"), ("colour #D25A1E stays", "colour #D25A1E stays")):
        if C.strip_internal_codes(src) != out or C.internal_codes(C.strip_internal_codes(src)):
            probs.append("strip_internal_codes(%r) = %r" % (src, C.strip_internal_codes(src)))
    coded = [k for k, v in list(R.TR_CHECK.items()) + list(R.TR_FIX.items()) if C.internal_codes(v)]
    coded += [k for k, v in R.TR_RULES if C.internal_codes(v)]
    if coded:
        probs.append("Turkish check titles, fixes or rule titles with a code: %s" % coded[:4])
    if [k for k, _ in R.TR_RULES] != ["D%d" % i for i in range(1, 32)]:
        probs.append("TR_RULES is not D1 to D31")
    unknown = {"id": "X-99", "title": "Spacing scale and ladder (D5)", "fix": "Use the scale (D5; UD-7 option A)."}
    if R.check_title(unknown) != "Spacing scale and ladder" or R.check_fix(unknown) != "Use the scale." or \
            R.check_title({"id": "K-04", "title": "Spacing scale and ladder (D5)"}) != R.TR_CHECK["K-04"]:
        probs.append("check_title or check_fix: %r, %r" % (R.check_title(unknown), R.check_fix(unknown)))
    return not probs, "; ".join(probs) or "codes found and stripped (hex colours and token names left alone); %d " \
        "check titles, %d fixes and %d rule titles carry none" % (len(R.TR_CHECK), len(R.TR_FIX), len(R.TR_RULES))


def t_no_codes_in_outputs():
    probs, n = [], 0
    for name in CHAINS:
        r = _chain(name)
        for doc, text in r["texts"].items():
            n += 1
            hits = [(i, C.internal_codes(ln)) for i, ln in enumerate(text.splitlines(), 1) if C.internal_codes(ln)]
            if hits:
                probs.append("%s %s line %d: %s" % (name, doc, hits[0][0], hits[0][1]))
            ev = [ln[:60] for ln in text.splitlines() if EV_WORDS.search(ln)]
            if ev:
                probs.append("%s %s says %r" % (name, doc, ev[0]))
        ids = [c["id"] for c in r["checks"]["checks"]]
        missing = [i for i in ids if "| %s | " % i not in r["appendix"]]
        rules = [k for k, _ in R.TR_RULES if "| %s | " % k not in r["appendix"]]
        if missing or rules or not r["appendix"]:
            probs.append("%s: the appendix lacks %s" % (name, (missing + rules)[:4] or "everything"))
        if len(re.findall(r"(?m)^## \d+\. ", r["report"])) != 11 or r["report"].count(R.APPENDIX_TITLE) != 1:
            probs.append("%s: the report needs 11 numbered sections and one appendix" % name)
        if "ajans kuralı" not in r["texts"]["preview.md"]:
            probs.append("%s: the preview's placement table does not say 'ajans kuralı'" % name)
    return not probs, "; ".join(probs[:4]) or "%d Turkish documents of %d chains carry no internal code and no " \
        "'ev' wording; each appendix lists D1 to D31 and every check id" % (n, len(CHAINS))


def t_no_codes_failing_checks():
    """Client-01's report has failing checks: the body names them in Turkish, the appendix carries the ids and the
    English findings. The preview's check table and its decision lines follow the same rule."""
    probs = []
    text = _client01_report()
    body, _, appendix = text.partition(R.APPENDIX_TITLE)
    hits = [(i, C.internal_codes(ln)) for i, ln in enumerate(body.splitlines(), 1) if C.internal_codes(ln)]
    if hits:
        probs.append("report body line %d: %s" % (hits[0][0], hits[0][1]))
    for want in ("- **Ekrandaki boyut sırası** (hata, 8 bulgu; ilki ", "Kontrolün çıktısı ekte."):
        if want not in body:
            probs.append("the body lacks %r" % want)
    if "| T-C13 | Ekrandaki boyut sırası | hata (8 bulgu) | " not in appendix or "renders" not in appendix:
        probs.append("the appendix lacks T-C13 with its finding")
    if EV_WORDS.search(body):
        probs.append("the body still says 'ev …'")
    checks = {"summary": {"checks": 1, "byStatus": {"pass": 0, "error": 1, "warn": 0, "info": 0, "skipped": 0}},
              "checks": [{"id": "K-04", "title": "Spacing scale and ladder (D5)", "status": "error", "fix": "x (D5)",
                          "findings": [{"severity": "error", "item": "Responsive:padding/6",
                                        "message": "6px is not on the spacing scale (D5)"}]}]}
    table = "\n".join(M._preview_checks({"checks": checks}, R))
    if C.internal_codes(table) or "| Boşluk ölçeği ve merdiveni | hata | 1 | `Responsive:padding/6` | " not in table \
            or "(cw_check)" in table:
        probs.append("the preview's check table: %s" % table[-200:])
    src = (SCRIPTS_DIR / "cw_model.py").read_text(encoding="utf-8") + (SCRIPTS_DIR / "cw_report.py").read_text(
        encoding="utf-8")
    if "ev kuralı" in src or "ev sabiti" in src:
        probs.append("a script still writes 'ev kuralı' or 'ev sabiti'")
    return not probs, "; ".join(probs[:4]) or "failing checks are named by their Turkish title in the report body and " \
        "the preview; ids and English findings only in the appendix"


def t_contrast_line():
    """The preview's contrast line per mode: its numbers add up to the pairs, and the hand-off gives the same total."""
    probs = []
    s = {"pairs": 215, "pass": 172, "large": 8, "exempt": 33, "fail": 2, "covered": 10, "uncovered": []}
    want = ("- **Light:** 215 çift · 172 geçti · 33 muaf (devre dışı ya da dekoratif) · 10 eşiğin altında (8 tanesi "
            "yalnız büyük metinde geçiyor). Eşiğin altındaki her çift, açıklamaya yazılmış bir yerleşim kuralına bağlı.")
    if M.contrast_line("Light", s) != want:
        probs.append("all covered: %s" % M.contrast_line("Light", s))
    clean = dict(s, **{"pass": 182, "large": 0, "fail": 0, "covered": 0})
    if M.contrast_line("Dark", clean) != "- **Dark:** 215 çift · 182 geçti · 33 muaf (devre dışı ya da dekoratif) · " \
            "eşiğin altında çift yok.":
        probs.append("nothing below: %s" % M.contrast_line("Dark", clean))
    crep = {"placements": [{"token": "text/tertiary", "surface": "surface/muted", "modes": ["Light"], "class": "house"}],
            "contrast": {"Light": [
                {"fg": "text/primary", "bg": "surface/page", "ratio": 21, "verdict": "pass"},
                {"fg": "text/tertiary", "bg": "surface/muted", "ratio": 4.35, "verdict": "large text only"},
                {"fg": "text/brand", "bg": "surface/muted", "ratio": 2.5, "verdict": "fail"},
                {"fg": "border/subtle", "bg": "surface/page", "ratio": 1.2, "verdict": "exempt"}]}}
    summ = M.contrast_summary(crep)["Light"]
    line = M.contrast_line("Light", summ)
    if summ["uncoveredTr"] != ["`text/brand`, `surface/muted` üzerinde 2.50:1"] or len(summ["uncovered"]) != 1 or \
            line != ("- **Light:** 4 çift · 1 geçti · 1 muaf (devre dışı ya da dekoratif) · 2 eşiğin altında (1 tanesi "
                     "yalnız büyük metinde geçiyor). Bunlardan 1 tanesi açıklamaya yazılmış bir yerleşim kuralına "
                     "bağlı; **kuralsız kalan: `text/brand`, `surface/muted` üzerinde 2.50:1**."):
        probs.append("an uncovered pair: %s" % line)
    for name in CHAINS:
        r = _chain(name)
        prev, hand, below = r["texts"]["preview.md"], r["texts"]["handoff.md"], 0
        for mode, sm in r["build"]["contrast"].items():
            line = M.contrast_line(mode, sm)
            nums = [int(x) for x in re.findall(r"· (\d+) (?:geçti|muaf|eşiğin)", line)]
            if line not in prev or sum(nums) != sm["pairs"]:
                probs.append("%s %s: %s does not add up to %d pairs, or is not in the preview" % (
                    name, mode, nums, sm["pairs"]))
            below += sm["fail"] + sm["large"]
        if below and "eşiğin altındaki %d çiftin her biri bir yerleşim kuralına bağlı" % below not in hand:
            probs.append("%s: the preview has %d pairs below the threshold, the hand-off another number" % (name, below))
    return not probs, "; ".join(probs[:4]) or "passed + exempt + below = pairs in every mode of %d chains; the " \
        "hand-off's total equals the preview's" % len(CHAINS)


def t_target_line():
    """A control that renders below 24px: the line gives the token's own value and the size it shrinks to, so that it
    cannot be read as a second value for the control heights listed above it."""
    probs = []
    prev = M.preview_markdown(M.build(_answers(density="compact")))
    want = ("- Dikkat: en dar görüntü alanında control/height/sm (24px) 18px'e iner; bu, WCAG 2.5.8'in 24px'lik en küçük "
            "hedef boyutunun altındadır. Bu hedeflerin çevresinde 24px boşluk bırakın.")
    if want not in prev or "- Kontrol yükseklikleri: 24px / 32px / 40px" not in prev or "control/height/sm (18px)" in prev:
        probs.append("compact: %s" % [ln for ln in prev.splitlines() if "Dikkat" in ln][:1])
    for density in ("balanced", "airy"):
        if "Dikkat: en dar" in M.preview_markdown(M.build(_answers(density=density))):
            probs.append("%s: a warning although every control stays at 24px or more" % density)
    return not probs, "; ".join(probs) or "compact: control/height/sm (24px) is said to shrink to 18px; balanced and " \
        "airy get no such line"


def t_warnings_and_decisions():
    """The preview's warnings and its decision for a failing check: Turkish sentences that name things in words."""
    import cw_check  # noqa: WPS433
    probs = []
    a = _answers()
    a["brand"]["colors"][0]["confirmed"] = False
    a["fonts"] = {"families": [{"family": "Kavruk Sans", "class": "sans", "availableInFigma": False,
                                "webLicense": "no"}, {"family": "Fraunces", "class": "serif"}],
                  "roles": {"heading": "Fraunces", "body": "Kavruk Sans", "mono": "Fraunces"}}
    prev = M.preview_markdown(M.build(a))
    warn = prev.split("Uyarılar ve açık konular", 1)[1].split("\n## ", 1)[0]
    for want in ("- Turuncu renginin rolü (marka) henüz onaylanmadı.",
                 "- Kavruk Sans Figma'da yok ve yedek font seçilmedi.",
                 "- Kavruk Sans için web lisansı yok: sitede kullanılamaz.",
                 "- Fraunces: Figma'da olup olmadığı henüz kontrol edilmedi; kurulumdan önce fontlar Figma'da yoklanır.",
                 "- Mono rolü Fraunces ailesini kullanıyor; bu aile monospace olarak işaretli değil."):
        if want not in warn:
            probs.append("the warnings lack %r" % want[:60])
    none = _answers()
    none["brand"]["colors"] = []
    if "Kimlik rengi verilmedi; renk listesi boşken marka skalası oluşmaz." not in M.preview_markdown(M.build(none)):
        probs.append("the warning for an empty colour list")
    if [ln for ln in prev.splitlines() if C.internal_codes(ln)] or re.search(r"\d\. adım|\(probe", prev):
        probs.append("a warning carries a code, a step number or a command")
    real = cw_check.run_checks

    def failing(model, answers=None, **kw):
        res = real(model, answers=answers, **kw)
        r = next(c for c in res["checks"] if c["id"] == "K-04")
        r["status"] = "error"
        r["findings"] = [{"severity": "error", "item": "Responsive:padding/6",
                          "message": "6px is not on the spacing scale (D5)"}]
        return res
    cw_check.run_checks = failing
    try:
        res = M.build(_answers())
    finally:
        cw_check.run_checks = real
    dec = [d for d in res["decisions"] if d.get("kind") == "check"]
    want = ("\"Boşluk ölçeği ve merdiveni\" kontrolü hata verdi (1 bulgu; ilki `Responsive:padding/6`). Ne yapmalı: "
            "Yalnız 15 boşluk değerini kullanın;")
    blocked = M.preview_markdown(res)
    if len(dec) != 1 or not dec[0]["tr"].startswith(want) or C.internal_codes(dec[0]["tr"]) or \
            dec[0]["code"] != "K-04" or "(D5)" not in dec[0]["text"]:
        probs.append("the decision for a failing check: %s" % dec[:1])
    if "- **Karar gerekiyor:** " + want not in blocked or "**Durum: karar gerekiyor (1 konu).**" not in blocked or \
            [ln for ln in blocked.splitlines() if C.internal_codes(ln)]:
        probs.append("the blocked preview names the check by a code, or not at all")
    return not probs, "; ".join(probs[:4]) or "6 warnings and the decision for a failing check are Turkish sentences " \
        "without a code, a step number or a command; the English text keeps the id"


def _turkish_literals():
    """Every string literal of the scripts that holds a Turkish letter: (file, line, text). Docstrings are left out,
    and so are the self-tests, which quote what they expect (a row of the appendix, with its code)."""
    import ast
    out = []
    for p in sorted(SCRIPTS_DIR.glob("cw_*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        skip = {id(n.body[0].value) for n in ast.walk(tree)
                if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
        for fn in ast.walk(tree):
            if isinstance(fn, ast.FunctionDef) and fn.name == "selftest":
                skip |= {id(n) for n in ast.walk(fn)}
        out += [(p.name, n.lineno, n.value) for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip
                and re.search(r"[çğıöşüÇĞİÖŞÜ]", n.value)]
    return out


def t_script_strings():
    """The Turkish strings of every script, at the source: no internal code, no 'ev' wording, and the designer is
    addressed as 'siz', never spoken about ('tasarımcı onaylamalı')."""
    lits = _turkish_literals()
    rules = dict(R.TR_RULES)
    probs = []
    for name, line, text in lits:
        if text in rules.values() or text in rules:
            continue                             # the appendix states the agency rules in general terms
        if C.internal_codes(text):
            probs.append("%s:%d code %s" % (name, line, C.internal_codes(text)))
        if EV_WORDS.search(text):
            probs.append("%s:%d says 'ev …'" % (name, line))
        if re.search(r"(?i)\btasarımcı(nın|ya|yı|dan|\b)", text):
            probs.append("%s:%d speaks about the designer: %r" % (name, line, text[:50]))
        if "tarafından" in text:                 # "X tarafından hesaplandı": the passive calqued from English
            probs.append("%s:%d says 'tarafından': %r" % (name, line, text[:50]))
        if re.search(r"\d\. adım|\(probe(-js)?\)", text):   # a step of SKILL.md or a script command means nothing to the designer
            probs.append("%s:%d names an internal step or command: %r" % (name, line, text[:50]))
    if len(lits) < 500:
        probs.append("only %d Turkish literals found: the scan is broken" % len(lits))
    # the colour module's lines that reach the preview
    import cw_color as K2  # noqa: WPS433
    a = _answers()
    a["brand"]["colors"].append({"name": "Mavi", "hex": "#0057B8", "from": "Pantone", "original": "Pantone 2935 C",
                                 "exact": False, "role": "accent", "confirmed": False})
    prev = M.preview_markdown(M.build(a))
    if "Mavi Pantone ile verildi (Pantone 2935 C); önerilen ekran değeri #0057B8 onayınızı bekliyor." not in prev:
        probs.append("the preview's Pantone line")
    none = _answers()
    none["brand"]["colors"] = []
    res = M.build(none)
    if "siz bir renk seçene kadar marka rolleri mürekkep (ink) rengini kullanıyor" not in M.preview_markdown(res):
        probs.append("the preview's no-brand line")
    return not probs, "; ".join(probs[:4]) or "%d Turkish string literals in the scripts: no code, no 'ev' wording, " \
        "none speaks about the designer in the third person" % len(lits)


# ---------------------------------------------------------------------------------------------------------------
# Item 11: the hand-off
# ---------------------------------------------------------------------------------------------------------------

def t_handoff():
    probs, sizes = [], []
    for name in CHAINS:
        r = _chain(name)
        hand, rep, fm = r["texts"]["handoff.md"], r["texts"]["report"], r["figma"]
        if not hand:
            probs.append("%s: no handoff.md" % name)
            continue
        lines = R.handoff_text_lines(hand)
        sizes.append("%s %d" % (name, len(lines)))
        if len(lines) > R.HANDOFF_MAX_LINES or R.HANDOFF_MAX_LINES != 25:
            probs.append("%s: %d lines of text (cap %d)" % (name, len(lines), R.HANDOFF_MAX_LINES))
        recs = r["build"]["assumptions"]
        heads = re.findall(r"(?m)^\*\*([^*(]+?)\*\*", hand)[1:]
        sec10 = [ln for ln in rep.split("## 10. Açık konular", 1)[1].split("\n## ", 1)[0].split(
            "Kabul edilen istisnalar", 1)[0].splitlines() if ln.startswith("- ") and ln != "- Açık konu yok."]
        open_n = len(sec10)
        # the line that sends the reader to the assumptions is the hand-off's own block "Varsayımlarım"
        nothing_open = not [ln for ln in sec10 if "8.1 Varsayımlar" not in ln]
        want = ["Kurulanlar", "Kararlar"] + (["Varsayımlarım"] if recs else []) + \
            ([] if nothing_open else ["Açık konular"]) + ["Dosyalar"]
        if heads != want:
            probs.append("%s: blocks %s, want %s" % (name, heads, want))
        colls = fm["collections"]
        n_items = 16 + sum(len(c["variables"]) for c in colls) + len(fm["textStyles"]) + len(fm["effectStyles"]) + \
            len(fm["gridStyles"])
        pairs = sum(s["pairs"] for s in r["build"]["contrast"].values())
        for want in ["- 16 sayfa, ajans sırasıyla; hepsinin kanvası #111111 (3 ayraç dahil)",
                     "; toplam %d" % sum(len(c["variables"]) for c in colls),
                     "Figma'daki %d öğe modelle birebir aynı" % n_items,
                     "%d çift ölçüldü" % pairs,
                     "- Tailwind CSS: `%s`" % fm["codegen"]["outFile"],
                     "- Rapor: `FOUNDATION-REPORT.md` (yerleşim kuralları 4., tip ölçeği 5., örnek Tailwind sınıfları "
                     "7. bölümde)"] + ["%s %d" % (c["name"], len(c["variables"])) for c in colls]:
            if want not in hand:
                probs.append("%s: the hand-off lacks %r" % (name, want[:50]))
        if recs:
            m = re.search(r"\*\*Varsayımlarım\*\* \((\d+); size sormadan seçtiklerim, nedenleri raporun 8\.1", hand)
            block = hand.split("**Varsayımlarım**", 1)[1].split("\n\n", 1)[0].splitlines()[1:]
            named = sum(len(ln.split(": ", 1)[1].split("; ")) for ln in block)
            if not m or int(m.group(1)) != len(recs) or named != len(recs) or len(block) > 5:
                probs.append("%s: %d assumptions, the hand-off names %d on %d lines" % (
                    name, len(recs), named, len(block)))
        if not nothing_open:
            m = re.search(r"\*\*Açık konular\*\* \((\d+)", hand)
            shown = len(hand.split("**Açık konular**", 1)[1].split("\n\n", 1)[0].splitlines()) - 1
            if not m or int(m.group(1)) != open_n or shown > R.HANDOFF_OPEN_MAX:
                probs.append("%s: %d open items in section 10, the hand-off says %s and shows %d" % (
                    name, open_n, m.group(1) if m else None, shown))
        if "|" in hand or re.search(r"`(font|text|col-span|grid|bg|px|py)-", hand) or "Display/XL" in hand:
            probs.append("%s: the hand-off repeats tables, class names or the type scale" % name)
        crep = r["build"]["parts"]["color"]["report"]
        placements = M.placement_rows(crep, C.load_json(r["out"] / "answers.json"))
        pairs_with_rule = {(p["token"], p["surface"], p["resolution"]) for p in crep.get("placements") or []}
        sec4 = rep.split("## 4. Kontrast", 1)[1].split("\n## 5.", 1)[0]
        table = sec4.split("Yerleşim kuralları", 1)[1] if "Yerleşim kuralları" in sec4 else ""
        if table.count("\n| `") != len(placements) or len(placements) != len(pairs_with_rule) or \
                any("| %s | %s | %s | %s | %s |" % row not in table for row in placements) or \
                any("| %s | %s | %s | %s | %s |" % row not in r["texts"]["preview.md"] for row in placements):
            probs.append("%s: %d placement rules for %d pairs; section 4 lists %d" % (
                name, len(placements), len(pairs_with_rule), table.count("\n| `")))
        if "Örnek sınıflar" not in rep:
            probs.append("%s: the report has no example classes" % name)
    # a long open item is cut at a word, in the hand-off and in section 1 of the report (section 10 has it whole)
    long_item = "- " + "kelime " * 60 + "son."
    cut = R._cut(long_item, 240)
    if len(cut) > 240 or not cut.endswith("kelime …") or R._cut("kısa", 240) != "kısa":
        probs.append("_cut: %r" % cut[-30:])
    k = _chain("kavruk-preapproved")["texts"]["report"]
    sec1 = k.split("**Sizden beklenenler", 1)[1].split("\n## 2.", 1)[0]
    cut_lines = [ln for ln in sec1.splitlines() if ln.endswith("…")]
    if any(not ln.endswith(" …") or len(ln) > 240 for ln in cut_lines):
        probs.append("section 1 cuts an open item inside a word: %r" % cut_lines[0][-30:])
    return not probs, "; ".join(probs[:4]) or "lines of text: %s (cap 25); counts, pairs, assumptions and open " \
        "items agree with the model, the preview and the report; rules and classes stay in the report" % ", ".join(sizes)


def t_handoff_cli():
    probs = []
    src = _chain("kavruk")["out"]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        def run(*extra):
            return subprocess.run([sys.executable, str(SCRIPTS_DIR / "cw_report.py"), str(src / "model.json"),
                                   str(src / "figma-model.json"), "--out", str(tmp / "r" / "REPORT.md")] + list(extra),
                                  capture_output=True, text=True, timeout=300)
        p = run("--no-handoff")
        if p.returncode != 0 or (tmp / "r" / R.HANDOFF_NAME).exists() or "hand-off: not written" not in p.stdout:
            probs.append("--no-handoff: exit %d, %s" % (p.returncode, p.stdout[-80:]))
        p = run()
        if p.returncode != 0 or not (tmp / "r" / R.HANDOFF_NAME).exists() or "hand-off: handoff.md (" not in p.stdout:
            probs.append("default: exit %d, %s" % (p.returncode, p.stdout[-80:]))
        p = run("--handoff", str(tmp / "h" / "mesaj.md"))
        if p.returncode != 0 or not (tmp / "h" / "mesaj.md").exists():
            probs.append("--handoff: exit %d" % p.returncode)
    # not built yet, or a failing check: the title must not say "hazır"
    spec = copy.deepcopy(_chain("kavruk")["model"])
    text, d = R.build_report(spec, answers=C.load_json(src / "answers.json"), date="2026-12-05")
    hand = R.build_handoff(d)
    if "temeli hazır" in hand or "henüz tamamlanmadı" not in hand or "birebir aynı" in hand:
        probs.append("a model Figma has not confirmed is handed off as ready")
    client01_text, client01 = R.build_report(C.load_json(CLIENT01 / "model.json"), answers=C.load_json(CLIENT01 / "answers.json"),
                                 date="2026-12-05")
    client01_hand = R.build_handoff(client01)
    if "temeli hazır" in client01_hand or "**Dikkat:** 2 kontrol hata veriyor" not in client01_hand or \
            len(R.handoff_text_lines(client01_hand)) > R.HANDOFF_MAX_LINES or C.internal_codes(client01_hand):
        probs.append("a hand-off with failing checks: %s" % client01_hand[:120])
    return not probs, "; ".join(probs) or "cw_report.py writes handoff.md (--handoff, --no-handoff); an unverified " \
        "model or a failing check is never handed off as ready"


def t_no_local_paths():
    """The report goes on to the developer: no line of it, of the preview or of the hand-off carries an absolute
    path of the designer's machine. The check that compares the CSS on disk names the file by its place in the
    output folder."""
    probs = []
    for name in CHAINS:
        r = _chain(name)
        out_dir, home = str(r["out"]), str(Path.home())
        for doc, text in (("preview", r["texts"]["preview.md"]), ("report", r["report"]),
                          ("hand-off", r["texts"]["handoff.md"])):
            if out_dir in text or home in text or re.search(r"`(/|[A-Za-z]:\\)[^`\n]*`", text):
                probs.append("%s %s: an absolute path" % (name, doc))
        row = next((ln for ln in r["appendix"].splitlines() if ln.startswith("| TW-C |")), "")
        if "`%s`" % r["figma"]["codegen"]["outFile"] not in row:
            probs.append("%s: the CSS check does not name the file by its place: %s" % (name, row[:90]))
    # the command line the skill runs (SKILL.md step 8) finds the CSS by its absolute path
    src = _chain("kavruk")["out"]
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.run([sys.executable, str(SCRIPTS_DIR / "cw_report.py"), str(src / "model.json"),
                            str(src / "figma-model.json"), "--out", str(Path(tmp) / "REPORT.md")],
                           capture_output=True, text=True, timeout=300)
        text = (Path(tmp) / "REPORT.md").read_text(encoding="utf-8") if p.returncode == 0 else ""
        row = next((ln for ln in text.splitlines() if ln.startswith("| TW-C |")), "")
        if not text or str(src) in text or str(Path.home()) in text or "`tokens/kavruk-theme.css`" not in row:
            probs.append("cw_report.py: exit %d, the CSS check's row: %s" % (p.returncode, row[:110]))

    class D:
        out_file = "tokens/kavruk-theme.css"
    shown = [R._item(D, x) for x in ("/Users/a/b/tokens/kavruk-theme.css", "/x/kavruk-theme.css.meta.json",
                                     "C:\\Users\\a\\other.css", "color/black", "font Kavruk Sans")]
    if shown != ["tokens/kavruk-theme.css", "tokens/kavruk-theme.css.meta.json", "other.css", "color/black",
                 "font Kavruk Sans"]:
        probs.append("_item: %s" % shown)
    return not probs, "; ".join(probs[:3]) or "no absolute path in the four previews, reports and hand-offs; the " \
        "CSS check names tokens/<slug>-theme.css"


def t_existing_file_name():
    """An existing file keeps its own name, and Figma does not give that name to the build (through the connector the
    document root reads "Document"): no name is derived for it. The preview, the report and the hand-off show a name
    only when the answers hold one, and the hand-off points at the file by its key. A new file still gets
    '<name> — Foundations'. No chunk reads figma.root.name."""
    probs = []
    key = "AbCdEfGh12345678"
    for tag, fig, name in (("no name", {"mode": "existing", "fileKey": key}, None),
                           ("named", {"mode": "existing", "fileKey": key, "fileName": "Atlas Kargo Web"}, "Atlas Kargo Web"),
                           ("new", {"mode": "new"}, "Atlas — Foundations")):
        a = _answers(project={"name": "Atlas", "figma": fig})
        full, used = C.apply_defaults(a)
        if full["project"]["figma"]["fileName"] != name or (("project.figma.fileName" in used) != (tag == "new")):
            probs.append("%s: fileName %r, listed as a default %s" % (tag, full["project"]["figma"]["fileName"],
                                                                     "project.figma.fileName" in used))
        res = M.build(a)
        prev = M.preview_markdown(res)
        text, data = R.build_report(res["model"], answers=a, sidecar=res["sidecar"], date="2026-12-07")
        hand = R.build_handoff(data)
        row = next((ln for ln in text.splitlines() if ln.startswith("| Figma dosyası |")), "")
        want = "| Figma dosyası | %s |" % (name or "var olan dosya (adı kaydedilmedi)")
        if row != want:
            probs.append("%s: the report's row is %r" % (tag, row))
        if tag != "new" and ("Foundations" in prev + text + hand or "Document" in prev + text + hand):
            probs.append("%s: a name nobody gave is shown for the existing file" % tag)
        if tag != "new" and "Figma: https://www.figma.com/design/%s" % key not in hand:
            probs.append("%s: the hand-off does not point at the file by its key" % tag)
    reads = [p.name for p in sorted((SCRIPTS_DIR / "figma").glob("*.js"))
             if "figma.root.name" in p.read_text(encoding="utf-8")]
    if reads:
        probs.append("chunks that read figma.root.name: %s" % reads)
    return not probs, "; ".join(probs[:3]) or "an existing file gets no derived name in the preview, the report or " \
        "the hand-off; a given name is shown; a new file gets '<name> — Foundations'; no chunk reads figma.root.name"


def t_preview_checks_line():
    """The preview's line about the model checks counts what ran and says in words what is still to come; it never
    prints "0 atlandı" next to a note about checks that run later."""
    probs = []
    for name in CHAINS:
        r = _chain(name)
        s = r["build"]["checks"]["summary"]
        line = next((ln for ln in r["texts"]["preview.md"].splitlines() if re.match(r"^\d+ kontrol: ", ln)), "")
        want = "%d kontrol: %d geçti, %d hata, %d uyarı, %d bilgi. Bu aşamada yalnız model denetlendi; Figma ile " \
            "karşılaştırma ve CSS kontrolü kurulumdan sonra yapılır." % (
                s["checks"], s["byStatus"]["pass"], s["byStatus"]["error"], s["byStatus"]["warn"], s["byStatus"]["info"])
        if s["byStatus"]["skipped"] or line != want:
            probs.append("%s: %r" % (name, line[:90]))
    return not probs, "; ".join(probs[:2]) or "the four previews count the checks that ran and name what follows the build"


def t_handoff_pending_rule():
    """A placement rule that still waits for the designer's yes is the one open item that needs an answer: the
    hand-off shows it first (never behind the cap of three) and says so in its contrast clause; the item speaks to
    the designer (no file or field name), and the key to record goes to the tool's own "confirm:" line."""
    probs = []
    r = _chain("kavruk")
    hand, prev, rep = r["texts"]["handoff.md"], r["texts"]["preview.md"], r["texts"]["report"]
    pending = [s for s in r["build"]["sidecar"]["openItems"] if s.startswith(M.PENDING_RULE)]
    if len(pending) != 1 or len(r["build"]["confirm"]) != 1:
        return False, "the kavruk fixture no longer has one pending rule: %s" % pending
    sec10 = rep.split("## 10. Açık konular", 1)[1].split("\n## ", 1)[0]
    listed = [ln for ln in sec10.splitlines() if ln.startswith("- ")]
    shown = hand.split("**Açık konular**", 1)[1].split("\n\n", 1)[0].splitlines()[1:]
    if len(listed) <= R.HANDOFF_OPEN_MAX or listed[0].startswith("- " + M.PENDING_RULE):
        probs.append("the fixture does not test the cap: %d open items, the rule is first in section 10" % len(listed))
    if not shown or not shown[0].startswith("- " + M.PENDING_RULE) or len(shown) > R.HANDOFF_OPEN_MAX:
        probs.append("the hand-off does not show the pending rule first: %s" % [s[:40] for s in shown])
    if "her biri bir yerleşim kuralına bağlı, 1 kural onayınızı bekliyor (raporun 4. bölümü)" not in hand:
        probs.append("the contrast clause hides the pending rule")
    if len(R.handoff_text_lines(hand)) > R.HANDOFF_MAX_LINES:
        probs.append("the hand-off is over the cap")
    for name, text in (("preview", prev), ("report", rep), ("hand-off", hand), ("open item", pending[0])):
        if "contrast.accepted" in text or "answers.json" in text.split("## 8.", 1)[0].split("Model:", 1)[0]:
            probs.append("%s: the pending rule names the file or the field it is recorded in" % name)
    if "- " + pending[0] not in sec10 or "- **Onay gerekiyor:** " + pending[0][len(M.PENDING_RULE):] not in prev:
        probs.append("the pending rule is not whole in section 10 and in the preview")
    key = r["build"]["confirm"][0]["key"]
    summary = M._summary(r["build"], [])
    line = [ln for ln in summary.splitlines() if ln.startswith("confirm: ")]
    if len(line) != 1 or 'add "%s" to contrast.accepted in answers.json' % key not in line[0]:
        probs.append("the summary's confirm line does not give the key to record: %s" % line[:1])
    done = _chain("kavruk-preapproved")["texts"]["handoff.md"]     # its rule was accepted under pre-approval
    if "kural onayınızı bekliyor" in done or M.PENDING_RULE in done:
        probs.append("an accepted rule is shown as pending")
    return not probs, "; ".join(probs[:3]) or "the pending rule heads the %d shown of %d open items and is counted in " \
        "the contrast clause; its text names no file or field; the confirm line gives the key %r" % (
            len(shown), len(listed), key)


# ---------------------------------------------------------------------------------------------------------------
# Items 5, 6, 9 and 11: the instructions
# ---------------------------------------------------------------------------------------------------------------

def t_docs():
    iv, sk = _doc("interview.md"), _doc("SKILL.md")
    probs = []
    need_iv = [
        # 5: one queue, the identity follow-ups first, the proceed option on the first question
        "The open questions form **one queue**",
        "the identity follow-ups of section 6 that apply, in the order of its table: Renk rolleri, Marka payı, Ekran "
        "rengi (one per colour that needs it), Renk eşleme (one per described colour)",
        "The first question of the first call, whichever question that is, gets one more option",
        "They head the question queue of section 2",
        "A single typed colour is the brand colour",
        "call 1 = Marka payı (with the proceed option), Ton, Köşeler, Yoğunluk",
        # 6: the tone ranking
        "Rank them by the evidence, not by the table",
        "A tone the evidence supports is never left behind \"Diğer\"",
        "The options are Editoryal (Önerilen), Sıcak, Minimal, Teknik",
        # 7
        "**A print-only colour has no screen value.**", "| {ad} | CMYK {c/m/y/k} | — | Kılavuzda ekran değeri yok | "
        "Yalnız baskı |",
        # 9: reply first, the budget
        "Reply first, then read.", "Referans sitelerinize bakıyorum; birkaç dakika sürebilir.",
        "one fetch of the page, and at most one more request for its main stylesheet", "no retry",
        # 4
        "48 / 32 / 16 is the placeholder for \"not answered\"",
        # 10, 11
        "**No internal codes.**", "**At most 25 lines of text**", "`handoff.md`",
    ]
    probs += ["interview.md lacks %r" % w[:60] for w in need_iv if w not in iv]
    # 5: no section may still describe its questions as a call of their own (the queue of section 2 decides)
    stale_iv = ["One question-tool call with up to four questions", "send it in two calls", "Call 2a", "Call 2b",
                "if a whole call is answered, skip the call", "takes the slot of a question"]
    probs += ["interview.md still says %r" % w for w in stale_iv if w in iv]
    if "They continue the queue of section 2 after round 1" not in iv or "they are not a call of their own" not in iv:
        probs.append("sections 7 and 8 of interview.md do not point at the one queue")
    # 3: the way back to the real font is the probe, in the decision table too
    if "Swapping later means changing one STRING variable value" in _doc("house-rules.md"):
        probs.append("house-rules.md D17 still says swapping a font is one variable change")
    if iv.count("Referans sitelerinize bakıyorum; birkaç dakika sürebilir.") < 2:
        probs.append("the progress line belongs in section 5.1 and in the short messages of section 14")
    need_sk = ["Referans sitelerinize bakıyorum; birkaç", "**Budget per site:** one fetch of the page and at most one "
               "more for its main stylesheet", "The open questions form one queue",
               "the identity follow-ups of step 2 first", "whichever question that is", "`handoff.md`",
               "at most 25 lines of text", "Turkish text carries no internal code", "`hex` stays `null`",
               "The tone options are ranked by the evidence"]
    probs += ["SKILL.md lacks %r" % w[:60] for w in need_sk if w not in sk]
    # Review of iteration 2. A collection of the designer's under a house name is never built over: no document
    # offers it, the Turkish line says so, and ground rule 3 names collections and modes.
    fb = _doc("figma-build.md")
    if "Üzerine mi kurayım" in iv or "Koleksiyonunuzun üzerine kurmuyorum ve ona dokunmuyorum" not in iv:
        probs.append("interview.md section 14 still offers to build over the designer's collection")
    if "Ask the designer to fix the modes" in fb or "sistemin beklediğinden farklı" in fb:
        probs.append("figma-build.md still tells the designer to fix the modes of their own collection")
    if "the designer's own pages, collections, modes, variables or styles" not in sk:
        probs.append("ground rule 3 does not name collections and modes")
    if "Ask before going on if a house collection exists with other modes" in sk or "--model model.json" not in sk:
        probs.append("SKILL.md: a type clash cannot be seen at step 0; the probe with the model belongs in step 5")
    thrown = sorted(set(re.findall(r"throw new Error\('([A-Z_]+):", "".join(
        f.read_text(encoding="utf-8") for f in (SCRIPTS_DIR / "figma").glob("*.js")))))
    probs += ["figma-build.md has no row for %s" % c for c in thrown if "| `%s` |" % c not in fb]
    # The proceed phrase: both registers are recognised, and what the skill itself writes is the formal form.
    said = [ln for ln in (REFS / "interview.md").read_text(encoding="utf-8").splitlines()
            if ln.lstrip().startswith(">") and re.search(r"önerilerinle ilerle|sormadan ilerle\b(?!yin)", ln)]
    if said:
        probs.append("interview.md addresses the designer informally in its own line: %s" % said[0][:70])
    for name, text in (("interview.md", iv), ("SKILL.md", sk)):
        if '"önerilerinle ilerle"' not in text or "önerilerinizle ilerleyin" not in text or "either register" not in text:
            probs.append("%s does not say that both registers of the proceed phrase count" % name)
    # An explicit statement in the identity document is an answer with its source; a vague one ranks the options.
    for w in ("**An explicit statement is an answer.**", "**A vague or indirect statement only ranks the options.**",
              "**Kılavuzdan aldıklarım** ({n})", "- {alan}: {değer} ({belge}, s. {sayfa}: \"{kılavuzdaki ifade}\")"):
        if w not in iv:
            probs.append("interview.md lacks %r" % w[:50])
    # The cap counts handoff.md; the chat message may add three things. One place in each file.
    if iv.count("The cap below counts the lines of `handoff.md`") != 1 or sk.count("the cap counts that file") != 1:
        probs.append("the cap of handoff.md and the three additions of the chat message are not said once each")
    if "ajans adı taşımayan koleksiyonlarınıza, değişkenlerinize ve stillerinize dokunulmadı" not in iv:
        probs.append("interview.md: the kept line does not cover the designer's collections, variables and styles")
    if "olur; ekranda da kullanmak isterseniz" in iv.split("## 11. The hand-off message", 1)[1].split("## 12.", 1)[0]:
        probs.append("interview.md: the hand-off template repeats the conversion of a print-only colour")
    # The file's name is never read from Figma.
    if "never read it from Figma" not in iv or "**The file is known by its key, never by its name.**" not in fb:
        probs.append("the documents do not say where the Figma file's name comes from")
    n = len((SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines())
    if n >= 500:
        probs.append("SKILL.md has %d lines" % n)
    for name in ("interview.md", "typography.md", "layout.md", "color.md"):
        quoted = [ln for ln in (REFS / name).read_text(encoding="utf-8").splitlines()
                  if ln.lstrip().startswith(">") and (C.internal_codes(ln) or EV_WORDS.search(ln))]
        if quoted:
            probs.append("%s: a Turkish template line carries a code or 'ev': %s" % (name, quoted[0][:70]))
    lay = _doc("layout.md")
    if "48 / 32 / 16 is the placeholder" not in lay or "A margin that equals the default counts as no answer" in lay:
        probs.append("layout.md still describes 48/32/16 as an answer that is silently ignored")
    return not probs, "; ".join(probs[:4]) or "interview.md and SKILL.md place the follow-ups, rank the tones, set " \
        "the site budget and the progress line, cap the hand-off; SKILL.md %d lines" % n


TESTS = [
    ("DT-margin-placeholder", "48/32/16 is never written: refused in answers.json, absent from the defaults",
     t_margin_placeholder),
    ("DT-margin-default", "the density's page margin is the recorded default; one margin in preview and report",
     t_margin_default),
    ("DT-defaults-rows", "empty defaults get no row in the designer's tables", t_defaults_rows),
    ("DT-print-only-answers", "a print-only colour keeps hex null; the conversion is computed, never stored",
     t_print_only_answers),
    ("DT-print-only-outputs", "the naive conversion appears only in section 10 of the report, marked yaklaşık",
     t_print_only_outputs),
    ("DT-uppercase", "Turkish uppercase: the lang=tr note in preview, report, hand-off and CSS header", t_uppercase),
    ("DT-code-helpers", "internal codes are found and stripped; Turkish titles carry none", t_code_helpers),
    ("DT-no-codes", "no internal code and no 'ev' wording in preview, report body and hand-off", t_no_codes_in_outputs),
    ("DT-no-codes-failing", "failing checks: Turkish titles in the body, ids and findings in the appendix",
     t_no_codes_failing_checks),
    ("DT-contrast-line", "the preview's contrast numbers add up; the hand-off gives the same total", t_contrast_line),
    ("DT-target-line", "a control below 24px: the token's value and the size it shrinks to", t_target_line),
    ("DT-warnings", "the preview's warnings and the decision for a failing check name things in words",
     t_warnings_and_decisions),
    ("DT-script-strings", "the scripts' Turkish strings: no code, no 'ev', the designer addressed as 'siz'",
     t_script_strings),
    ("DT-handoff", "the hand-off: at most 25 lines, in step with the model, the preview and the report", t_handoff),
    ("DT-handoff-cli", "cw_report.py writes handoff.md; never 'hazır' before Figma confirms", t_handoff_cli),
    ("DT-handoff-pending", "a rule that waits for approval heads the hand-off's open items, in the designer's words",
     t_handoff_pending_rule),
    ("DT-preview-checks", "the preview's checks line: what ran, and what follows the build, without '0 atlandı'",
     t_preview_checks_line),
    ("DT-no-local-paths", "no absolute path of the designer's machine in the preview, the report or the hand-off",
     t_no_local_paths),
    ("DT-existing-file-name", "an existing file gets no derived name; no chunk reads the file's name from Figma",
     t_existing_file_name),
    ("DT-docs", "interview.md and SKILL.md: question queue, tone ranking, site budget, hand-off cap", t_docs),
]


def main():
    ok_all = True
    for tid, title, fn in TESTS:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001  a crash is a failed test
            ok, detail = False, "%s: %s" % (type(e).__name__, e)
        ok_all &= bool(ok)
        print("%-24s %-4s %s" % (tid, "PASS" if ok else "FAIL", detail[:260]))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
