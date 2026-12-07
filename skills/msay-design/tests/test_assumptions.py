"""Assumptions recorded as assumptions (self-review iteration 1, section 4, item 2).

answers.json carries a top-level "assumptions" list: every value the skill wrote without the designer deciding it
(pre-approved mode, a role proposed from the identity document, a stand-in, a placement rule accepted under
pre-approval). These tests prove that
  - the schema and the hard rules keep the list in step with the answers, and "confirmed" false for an assumed role;
  - cw_model carries the list into the model, the sidecar, the preview and its summary;
  - the preview and the report show the assumptions and never say that every value came from the designer;
  - an accepted placement rule is worded by who accepted it, as a statement, never with its "onaylayın" request;
  - recording assumptions changes no token.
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
import cw_model as M  # noqa: E402
import cw_report as R  # noqa: E402

SYN = TESTS_DIR / "fixtures" / "synthetic"
RULE = "focus/ring on surface/inverse"
FALSE_CLAIMS = ("tasarımcının cevabından geldi", "Her alan cevaplardan geldi", "tasarımcının seçimi",
                "yapmak yeterli", "tasarımcı kararı")
_cache = {}


def _pre():
    """The Kavruk answers of a pre-approved run: 19 assumptions, every colour role unconfirmed."""
    if "pre" not in _cache:
        _cache["pre"] = C.load_json(SYN / "kavruk-preapproved.json")
    return copy.deepcopy(_cache["pre"])


def _plain():
    """The same brand answered by the designer: no assumptions."""
    if "plain" not in _cache:
        _cache["plain"] = C.load_json(SYN / "kavruk.json")
    return copy.deepcopy(_cache["plain"])


def _build(key, answers=None):
    """The cw_model build of a fixture ('pre', 'plain') or of the given answers, cached under the key."""
    slot = "build:" + key
    if slot not in _cache:
        _cache[slot] = M.build(answers if answers is not None else {"pre": _pre, "plain": _plain}[key]())
    return _cache[slot]


def _minimal(**extra):
    a = {"format": "msay-answers/1", "project": {"name": "T"}, "density": "airy",
         "brand": {"colors": [{"name": "Turuncu", "hex": "#C8552D", "from": "HEX", "role": "brand",
                               "confirmed": False}]},
         "contrast": {"accepted": [RULE]},
         "assumptions": [{"path": "density", "value": "airy", "reason": "Kılavuz bol beyaz alan istiyor."},
                         {"path": "brand.colors[0].role", "value": "brand", "reason": "Kılavuzdaki kullanım notu."},
                         {"path": "contrast.accepted", "value": RULE, "reason": "Ön onayınıza dayanarak."}]}
    a.update(extra)
    return a


def _section(text, head):
    """The body of the Markdown section whose '## N. head' title contains `head`."""
    m = re.search(r"^## \d+\. %s.*?$" % re.escape(head), text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    nxt = re.search(r"^## \d+\. ", rest, re.M)
    return rest[:nxt.start()] if nxt else rest


def t_validate():
    """The schema and the hard rules of answers.assumptions."""
    problems = []
    ok = _minimal()
    if C.validate_answers(ok):
        problems.append("a valid list is refused: %s" % C.validate_answers(ok)[:1])

    def expect(change, needle, label):
        a = _minimal()
        change(a)
        errs = C.validate_answers(a)
        if not any(needle in e for e in errs):
            problems.append("%s: no error with %r (%s)" % (label, needle, errs[:1]))

    expect(lambda a: a["assumptions"][0].pop("reason"), "missing required field reason", "no reason")
    expect(lambda a: a["assumptions"][0].pop("value"), "missing required field value", "no value")
    expect(lambda a: a["assumptions"][0].__setitem__("path", "$.density"), "does not match", "a JSON path")
    expect(lambda a: a["assumptions"][0].__setitem__("extra", 1), "extra", "an unknown key")
    expect(lambda a: a.pop("density"), "is not written in answers.json", "a path that is not in the file")
    expect(lambda a: a.__setitem__("density", "balanced"), "the assumption says", "a value that changed")
    expect(lambda a: a["assumptions"][2].__setitem__("value", "a on b"), "nor one of its items", "a missing item")
    expect(lambda a: a["assumptions"].append(dict(a["assumptions"][0])), "listed twice", "a duplicate")
    expect(lambda a: a["assumptions"][0].__setitem__("reason", "Ajans kuralı (D7) gereği."), "internal code D7",
           "a house code in the reason")
    # every kind of internal code is refused, not only the D-numbers (the schema says "no internal codes")
    for code in ("UD-3", "K-01", "T-C13", "CW-D18"):
        expect(lambda a, c=code: a["assumptions"][0].__setitem__("reason", "Kontrol %s böyle istiyor." % c),
               "internal code " + code, "the code %s in the reason" % code)
    plain = _minimal()
    plain["assumptions"][0]["reason"] = "Kılavuzdaki #D25A1E turuncusu ve color/D1 adı böyle; 2D çizimlere uygun."
    if C.validate_answers(plain):
        problems.append("a hex colour or a token name is read as a code: %s" % C.validate_answers(plain)[:1])
    expect(lambda a: a["assumptions"][0].__setitem__("path", "assumptions"), "cannot be an assumption", "itself")
    # confirmed stays false for a role or a screen value nobody confirmed
    for path, value in (("brand.colors[0].role", "brand"), ("brand.colors[0].hex", "#C8552D"),
                        ("brand.colors[0]", None), ("brand.colors", None)):
        a = _minimal()
        a["brand"]["colors"][0]["confirmed"] = True
        a["assumptions"][1] = {"path": path, "value": C.path_get(a, path) if value is None else value,
                               "reason": "Kılavuzdan."}
        if not any("confirmed stays false" in e for e in C.validate_answers(a)):
            problems.append("confirmed true passes with %s assumed" % path)
    named = _minimal()
    named["brand"]["colors"][0].update(confirmed=True, nameEn="Orange")
    named["assumptions"][1] = {"path": "brand.colors[0].nameEn", "value": "Orange", "reason": "Çeviri."}
    if C.validate_answers(named):
        problems.append("an assumed English name must not block confirmed: %s" % C.validate_answers(named)[:1])
    # the filled answers (upper-case hex) still validate; the list is never a default
    low = _minimal()
    low["brand"]["colors"][0]["hex"] = "#c8552d"
    low["assumptions"].append({"path": "brand.colors[0].hex", "value": "#c8552d", "reason": "Siteden okundu."})
    full, used = C.apply_defaults(low)
    if C.validate_answers(low) or C.validate_answers(full):
        problems.append("hex case: %s" % (C.validate_answers(low) + C.validate_answers(full))[:1])
    if "assumptions" in C.DEFAULT_ANSWERS or any(u.startswith("assumptions") for u in C.apply_defaults(
            {"format": "msay-answers/1", "project": {"name": "T"}})[1]):
        problems.append("assumptions must not be a default")
    # the command line the skill runs (SKILL.md step 1.8) stops on the same errors
    with tempfile.TemporaryDirectory() as d:
        bad = _minimal()
        bad["brand"]["colors"][0]["confirmed"] = True
        f = Path(d) / "answers.json"
        f.write_text(json.dumps(bad), encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPTS_DIR / "cw_common.py"), "validate", str(f)],
                           capture_output=True, text=True, timeout=60)
        if p.returncode == 0 or "confirmed stays false" not in p.stdout + p.stderr:
            problems.append("cw_common.py validate exit %d" % p.returncode)
    return not problems, "; ".join(problems[:3]) or "14 refusals (every kind of internal code in a reason), confirmed " \
        "false for an assumed role or value, hex in any case, never a default, CLI exit 1"


def t_helpers():
    """Paths: a parent covers its children, one item of a list is told from another."""
    a = _minimal()
    a["icons"] = {"library": "phosphor", "style": "regular"}
    a["assumptions"].append({"path": "icons.style", "value": "regular", "reason": "Önerilen."})
    a["shape"] = {"corner": "soft", "control": "rounded"}
    a["assumptions"].append({"path": "shape", "value": a["shape"], "reason": "Önerilen."})
    checks = [
        (C.path_tokens("brand.colors[0].role"), ("brand", "colors", 0, "role")),
        (C.path_tokens("a..b"), None),
        (C.path_get(a, "brand.colors[0].role"), "brand"),
        (C.path_get(a, "brand.colors[4].role", "none"), "none"),
        (C.is_assumed(a, "density"), True),
        (C.is_assumed(a, "weight"), False),
        (C.is_assumed(a, "shape.corner"), True),                      # the parent object was assumed
        (C.is_assumed(a, "icons"), False),                            # a child alone does not make the parent one
        (C.is_assumed(a, "icons.style"), True),
        (len(C.assumptions_within(a, "icons")), 1),
        (C.is_assumed(a, "contrast.accepted", RULE), True),
        (C.is_assumed(a, "contrast.accepted", "text/brand on surface/page"), False),
        (C.is_assumed(a, "brand.colors[0].role"), True),
        (C.is_assumed(a, "brand.colors[1].role"), False),
        (len(C.assumption_list({"assumptions": [{"path": 3}, {"path": "density", "value": 1, "reason": "x"}]})), 1),
        (C.is_assumed({}, "density"), False),
    ]
    bad = [i for i, (got, want) in enumerate(checks) if got != want]
    return not bad, "wrong: %s" % bad if bad else "%d path and coverage cases" % len(checks)


def t_model():
    """cw_model carries the list into the model, the sidecar and its summary; recording it changes no token."""
    res = _build("pre")
    recs = res["assumptions"]
    raw = _pre()
    problems = []
    if [r["path"] for r in recs] != [e["path"] for e in raw["assumptions"]] or len(recs) != 19:
        problems.append("records %d" % len(recs))
    if res["model"]["meta"]["report"]["assumptions"] != recs or res["sidecar"]["assumptions"] != recs:
        problems.append("the model and the sidecar do not carry the same records")
    by = {r["path"]: r for r in recs}
    want = {"brand.colors[0].role": ("Kavruk Turuncusu: rol", "marka"),
            "brand.accentShare": ("Marka renginin payı", "az"),
            "fonts.families[1].standIn": ("Kavruk Sans: yedek font", "Hanken Grotesk"),
            "shape.corner": ("Köşe karakteri", "yumuşak"), "density": ("Yoğunluk", "Ferah"),
            "links": ("Link rengi", "mürekkep rengi"), "icons.strokeWidth": ("İkon çizgi kalınlığı", "1.5"),
            "contrast.accepted": ("Kabul edilen yerleşim kuralı", "focus/ring, surface/inverse üzerinde"),
            "direction.references[1].signals": (
                "aesop.com: site izlenimi", "köşe: keskin · kontrol: köşeli · yoğunluk: ferah · nötr: sıcak gri")}
    for path, (label, value) in want.items():
        if (by[path]["label"], by[path]["valueTr"]) != (label, value):
            problems.append("%s -> %r, %r" % (path, by[path]["label"], by[path]["valueTr"]))
    if any(not r["reason"] for r in recs):
        problems.append("a record lost its reason")
    summary = M._summary(res, ["model.json"])
    if "assumptions (19, shown as such in the preview and the report)" not in summary:
        problems.append("the summary does not count the assumptions")
    plain = _build("plain")
    if plain["assumptions"] or plain["sidecar"]["assumptions"] != [] or \
            "assumptions: none recorded" not in M._summary(plain, ["model.json"]):
        problems.append("no assumptions: the summary must say none is recorded and how to add one")
    # the same answers with the list removed and the roles confirmed give the same tokens and styles
    bare = _pre()
    bare.pop("assumptions")
    for c in bare["brand"]["colors"]:
        c["confirmed"] = True
    other = _build("bare", bare)["model"]
    for key in ("collections", "textStyles", "effectStyles", "gridStyles", "fonts", "codegen"):
        if other.get(key) != res["model"].get(key):
            problems.append("recording assumptions changed model.%s" % key)
    return not problems, "; ".join(problems[:3]) or "19 records with Turkish labels and values in the model, the " \
        "sidecar and the summary; tokens unchanged"


def t_preview():
    """The preview shows the assumptions as assumptions and labels each assumed value where it prints it."""
    text = M.preview_markdown(_build("pre"))
    raw = _pre()
    sec = _section(text, "Varsayımlar ve varsayılanlar")
    problems = []
    head = text.split("## ", 1)[0]
    if "19 değer size sorulmadan seçildi; listesi ve nedenleri \"Varsayımlar ve varsayılanlar\" bölümünde. " \
            "Lütfen gözden geçirin." not in head:
        problems.append("the head of the preview does not announce the assumptions")
    if "Onaylamadan önce" in head:   # under pre-approval the designer reads the file after the build
        problems.append("the head asks for a review before an approval that pre-approved mode never asks for")
    if "### Varsayımlar" not in sec or "### Ajans varsayılanları" not in sec or \
            "Bu 19 değer size sorulmadan seçildi" not in sec:
        problems.append("section parts missing")
    for e in raw["assumptions"]:
        if "`%s`" % e["path"] not in sec or e["reason"] not in sec:
            problems.append("not listed: %s" % e["path"])
    wants = ["- Köşeler: yumuşak (varsayım)", "yuvarlatılmış (varsayım)", "- Yoğunluk: Ferah (varsayım)",
             "- İkonlar: Phosphor regular (cevap; stil ve çizgi kalınlığı varsayım)",
             "| `focus/ring` | `surface/inverse` | Light 2.77:1 | odaklanabilir öğeleri surface/inverse üzerine "
             "koymayın | ön onayınızla kabul edildi |",
             "- Yedek font: Kavruk Sans Figma'da Hanken Grotesk olarak görünecek (size sorulmadan seçildi; nedeni "
             "varsayımlar listesinde); kodda önce Kavruk Sans gelir.",
             "- Renk rolleri size sorulmadan belirlendi ve onayınızı bekliyor. Kavruk Turuncusu: marka; Kavruk "
             "Kahvesi: mürekkep (metin); Krem: kâğıt (sayfa); Yaprak Yeşili: yalnız baskı.",
             "- Sayfalar: ajansın 16 sayfası; hepsinin kanvası #111111 (3 ayraç dahil)."]
    problems += ["missing %r" % w[:44] for w in wants if w not in text]
    for bad in FALSE_CLAIMS + ("onayladınız", "henüz onaylanmadı", "(cevap) ·"):
        if bad in text:
            problems.append("the preview says %r" % bad)
    # answered by the designer: nothing is called an assumption, and nothing claims more than the file shows
    plain = M.preview_markdown(_build("plain"))
    psec = _section(plain, "Varsayımlar ve varsayılanlar")
    if "### Varsayımlar\n\nKayıtlı varsayım yok." not in psec or "varsayım)" in plain or \
            "size sorulmadan" in plain or "- Köşeler: yumuşak (cevap)" not in plain:
        problems.append("the plain preview: assumptions part or labels wrong")
    if any(b in plain for b in FALSE_CLAIMS):
        problems.append("the plain preview claims who chose every value")
    return not problems, "; ".join(problems[:3]) or "19 rows with reasons, 4 labelled lines, the rule, the " \
        "stand-in and the roles; no claim that every value was answered"


def t_rule_wording():
    """An accepted placement rule is the designer's own yes only when nobody recorded it as an assumption, and it
    is printed as a statement. A rule nobody accepted still asks."""
    problems = []
    pre = _build("pre")
    items = pre["sidecar"]["openItems"]
    want = ("Ön onayınızla kabul edilen yerleşim kuralı (uygun bulmazsanız Claude'a söyleyin): Odak halkası "
            "surface/inverse üzerinde 2.77:1 ile 3:1 eşiğinin altında kalıyor; bu yüzeyde odaklanabilir öğe "
            "kullanılmaz.")
    mine = [x for x in items if "yerleşim kuralı" in x]
    if len(mine) != 1 or not mine[0].startswith(want) or "onaylayın" in mine[0] or "Önerilen" in mine[0]:
        problems.append("pre-approved: %s" % (mine[:1] or items[:1]))
    if pre["confirm"] or not pre["approved"] or pre["approved"][0]["preApproved"] is not True:
        problems.append("pre-approved: the rule must be accepted, not pending")
    # the designer said yes: the entry is gone, the rule stays accepted
    yes = _pre()
    yes["assumptions"] = [e for e in yes["assumptions"] if e["path"] != "contrast.accepted"]
    r = _build("yes", yes)
    mine = [x for x in r["sidecar"]["openItems"] if "yerleşim kuralı" in x]
    if len(mine) != 1 or not mine[0].startswith("Onayladığınız yerleşim kuralı: Odak halkası") or \
            "onaylayın" in mine[0] or "Ön onayınızla" in mine[0]:
        problems.append("approved: %s" % mine[:1])
    prev = M.preview_markdown(r)
    if "koymayın | onayladınız |" not in prev or "ön onayınızla" in prev:
        problems.append("approved: the preview table")
    # nobody accepted it: it waits, and asks
    ask = copy.deepcopy(yes)
    ask["contrast"].pop("accepted")
    r = _build("ask", ask)
    mine = [x for x in r["sidecar"]["openItems"] if "kural" in x]
    prev = M.preview_markdown(r)
    if len(r["confirm"]) != 1 or r["approved"] or not mine or not mine[0].startswith("Onayınızı bekleyen kural: ") \
            or "onaylayın" not in mine[0]:
        problems.append("pending: %s" % mine[:1])
    if "**Durum: hazır; 1 yerleşim kuralı onayınızı bekliyor.**" not in prev or "| onayınız gerekiyor |" not in prev:
        problems.append("pending: the preview")
    # every rule cw_color can ask about has a statement form with no request in it
    conf = r["parts"]["color"]["report"]["confirm"]
    if not conf or any(not c.get("trAccepted") or "onayla" in c["trAccepted"].lower() or "Önerilen" in
                       c["trAccepted"] for c in conf):
        problems.append("a confirm item has no statement form")
    return not problems, "; ".join(problems[:3]) or "pre-approved, approved and pending rules worded apart; the " \
        "accepted text is a statement"


def t_report():
    """The report lists the assumptions in 8.1 and up front, follows answers.json, and makes no claim about who
    chose the rest."""
    res = _build("pre")
    raw = _pre()
    text, _ = R.build_report(res["model"], answers=raw, sidecar=res["sidecar"], date="2026-12-05")
    sec = _section(text, "Varsayımlar ve varsayılanlar")
    problems = []
    if "### 8.1 Varsayımlar" not in sec or "### 8.2 Ajans varsayılanları" not in sec or \
            "Bu 19 değer size sorulmadan seçildi; nedeni yanında yazıyor." not in sec:
        problems.append("section 8 parts missing")
    rows = [ln for ln in sec.split("### 8.2")[0].splitlines() if ln.startswith("| ") and "`" in ln]
    if len(rows) != 19:
        problems.append("8.1 has %d rows" % len(rows))
    for e in raw["assumptions"]:
        if "`%s`" % e["path"] not in sec or e["reason"] not in sec:
            problems.append("not listed: %s" % e["path"])
    summary = _section(text, "Proje özeti")
    wants = [(summary, "- 19 değer size sorulmadan seçildi; listesi ve nedenleri 8. bölümde (8.1 Varsayımlar)."),
             (summary, "- Renk rolleri size sorulmadan belirlendi ve onayınızı bekliyor. Kavruk Turuncusu: marka;"),
             (summary, "- Ön onayınızla kabul edilen yerleşim kuralı (uygun bulmazsanız Claude'a söyleyin): Odak"),
             (sec, "| Kavruk Sans: yedek font | `fonts.families[1].standIn` | Hanken Grotesk |"),
             (sec, "| Kavruk Turuncusu: rol | `brand.colors[0].role` | marka |"),
             (text, "Hanken Grotesk kullanılıyor (size sorulmadan seçildi; nedeni varsayımlar listesinde). Font "
                    "Figma'ya yüklenince Claude'a haber verin; fontları yeniden yoklayıp temeli günceller."),
             (text, "16 sayfa, bu sırayla; hepsinin kanvası #111111 (3 ayraç dahil):")]
    problems += ["missing %r" % w[:44] for where, w in wants if w not in where]
    for bad in FALSE_CLAIMS + ("Onayladığınız yerleşim kuralı", "henüz onaylanmadı", "Her alan"):
        if bad in text:
            problems.append("the report says %r" % bad)
    # answers.json is the record: an entry removed there is gone from the report, whatever the sidecar still holds
    fewer = copy.deepcopy(raw)
    fewer["assumptions"] = [e for e in fewer["assumptions"] if e["path"] != "weight"]
    t2, _ = R.build_report(res["model"], answers=fewer, sidecar=res["sidecar"], date="2026-12-05")
    if "Bu 18 değer size sorulmadan seçildi" not in t2 or "`weight`" in _section(t2, "Varsayımlar ve").split(
            "### 8.2")[0]:
        problems.append("the report does not follow answers.json")
    # no sidecar copy: the labels come from the answers; no answers: the model's own copy is used
    model = copy.deepcopy(res["model"])
    model["meta"]["report"].pop("assumptions")
    t3, _ = R.build_report(model, answers=raw, date="2026-12-05")
    if "| Kavruk Turuncusu: rol | `brand.colors[0].role` | marka |" not in t3:
        problems.append("without the sidecar copy the rows are not built from the answers")
    t4, _ = R.build_report(res["model"], date="2026-12-05")
    if "Bu 19 değer size sorulmadan seçildi" not in t4:
        problems.append("without answers the model's own copy is not used")
    t5, _ = R.build_report(model, date="2026-12-05")
    if "Cevap dosyası (answers.json) verilmedi; varsayım listesi çıkarılamadı." not in t5:
        problems.append("without answers and records the report must say the list is unknown")
    # answered by the designer: nothing listed, and still no claim about every value
    plain = _build("plain")
    t6, _ = R.build_report(plain["model"], answers=_plain(), sidecar=plain["sidecar"], date="2026-12-05")
    if "### 8.1 Varsayımlar\n\nKayıtlı varsayım yok." not in t6 or "size sorulmadan" in t6 or \
            any(b in t6 for b in FALSE_CLAIMS):
        problems.append("the plain report: 8.1 or a claim")
    return not problems, "; ".join(problems[:3]) or "8.1 with 19 rows and reasons, 3 summary lines, the stand-in " \
        "note; follows answers.json; 4 fallbacks; no false claim"


def t_examples():
    """The example answers the skill reads for the format validate, and the pre-approved one shows the rules: every
    entry points at a stored value, no colour with an assumed role is confirmed, the reasons carry no house code."""
    files = sorted((SKILL_DIR / "assets" / "example-answers").glob("*.json"))
    problems = ["%s: %s" % (f.name, C.validate_answers(C.load_json(f))[:1]) for f in files
                if C.validate_answers(C.load_json(f))]
    pre = C.load_json(SKILL_DIR / "assets" / "example-answers" / "kavruk-preapproved.json")
    entries = C.assumption_list(pre)
    if len(entries) < 10 or any(C.path_get(pre, e["path"], None) is None for e in entries):
        problems.append("the pre-approved example has %d usable entries" % len(entries))
    if any(c.get("confirmed") for c in pre["brand"]["colors"]):
        problems.append("the pre-approved example marks a proposed role as confirmed")
    if pre != C.load_json(SYN / "kavruk-preapproved.json"):
        problems.append("the example differs from the test fixture of the same name")
    return not problems, "; ".join(problems[:3]) or "%d example files validate; the pre-approved one has %d " \
        "entries and no confirmed role" % (len(files), len(entries))


def t_exceptions_heading():
    """The heading of the accepted check exceptions does not say who accepted them (it is not recorded)."""
    src = (SCRIPTS_DIR / "cw_report.py").read_text(encoding="utf-8")
    ok = "Kabul edilen istisnalar (nedeni yanında; kontroller bunları bilgi olarak raporlar):" in src and \
        "tasarımcı kararı" not in src
    return ok, "neutral heading" if ok else "the heading still names the designer"


def t_chain():
    """The pre-approved fixture through the whole chain on the Figma mock: every step exits 0, and the preview, the
    report and the CSS agree with each other and with the answers."""
    import test_t3_synthetic as T3  # noqa: WPS433
    r = T3.pipeline("kavruk-preapproved")
    if not r.get("ok"):
        return False, "the chain stopped at: %s" % T3._failed_step(r)
    preview = (r["out"] / "preview.md").read_text(encoding="utf-8")
    report, css = r["report"], r["css"]
    problems = []
    for name, text in (("preview", preview), ("report", report)):
        if "19 değer size sorulmadan seçildi" not in text or "(3 ayraç dahil)" not in text:
            problems.append("%s: assumptions or canvas line missing" % name)
        for bad in FALSE_CLAIMS + ("ayraç hariç", "tüm kanvaslar", "tuvali"):
            if bad in text:
                problems.append("%s says %r" % (name, bad))
    if r["figma"].get("source") != "figma-verified":
        problems.append("the model is not figma-verified")
    m = re.search(r"--font-sans:\s*([^;]+);", css)
    if not m or not re.match(r"[\"']?Kavruk Sans[\"']?,\s*[\"']?Hanken Grotesk", m.group(1)):
        problems.append("--font-sans does not call Kavruk Sans first: %s" % (m.group(1)[:60] if m else None))
    side = C.load_json(r["out"] / "report-data.json")
    if len(side.get("assumptions") or []) != 19 or len(r["model"]["meta"]["report"]["assumptions"]) != 19:
        problems.append("the sidecar or model.meta.report lost the assumptions")
    return not problems, "; ".join(problems[:3]) or "%d steps, exit 0; preview, report and CSS agree (19 " \
        "assumptions, 16 canvases, Kavruk Sans first)" % len(r["rows"])


TESTS = [
    ("AS-validate", "assumptions: schema and hard rules; confirmed stays false for an assumed role", t_validate),
    ("AS-helpers", "assumptions: paths, parents and list items", t_helpers),
    ("AS-model", "assumptions: in the model, the sidecar and the summary; tokens unchanged", t_model),
    ("AS-preview", "assumptions: the preview lists and labels them; no claim that all was answered", t_preview),
    ("AS-rule", "assumptions: an accepted placement rule is worded by who accepted it", t_rule_wording),
    ("AS-report", "assumptions: report 8.1 and summary; follows answers.json; no false claim", t_report),
    ("AS-exceptions", "report: accepted check exceptions are not called the designer's decision",
     t_exceptions_heading),
    ("AS-examples", "assumptions: the example answers validate and show the pre-approved format", t_examples),
    ("AS-chain", "assumptions: the pre-approved fixture through the whole chain on the mock", t_chain),
]

if __name__ == "__main__":
    fails = 0
    for tid, title, fn in TESTS:
        try:
            ok, detail = fn()
        except Exception as e:          # report and go on, as run_tests.py does
            ok, detail = False, "raised %s: %s" % (type(e).__name__, e)
        fails += not ok
        print("%s %-13s %s: %s" % ("PASS" if ok else "FAIL", tid, title, str(detail)[:300]))
    sys.exit(1 if fails else 0)
