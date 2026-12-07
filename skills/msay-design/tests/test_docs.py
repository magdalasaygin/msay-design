"""Documentation tests: every command the docs and the report print parses with its script's argparse, the Turkish
quotes use the formal 'siz', and the version fields agree.

Review defects 10 (report commands), 13 (formal Turkish), 14 (documented commands, '#' in a shell line) and 25
(version fields). Python 3 standard library only.
"""
import argparse
import contextlib
import importlib
import io
import json
import re
import shlex
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
REPO_DIR = SKILL_DIR.parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))
import cw_common as C  # noqa: E402

DOCS = [SKILL_DIR / "SKILL.md", REPO_DIR / "README.md"] + sorted((SKILL_DIR / "references").glob("*.md"))
SCRIPT_RE = re.compile(r"cw_[a-z]+\.py")


class _Parsed(Exception):
    pass


def _bash_words(line):
    """The words bash would pass, for a documentation line: a '#' that starts a word starts a comment (so an
    unquoted hex colour is lost, defect 14), a '> file' redirection and the 'cd ... &&' prefix are dropped, and
    optional '[...]' groups of a usage line are left out."""
    out, quote = [], None
    for i, ch in enumerate(line):
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1].isspace()):
            break
        out.append(ch)
    text = "".join(out)
    text = text.split("&&")[-1] if "&&" in text else text
    text = re.sub(r"\s>\s*\S+\s*$", "", text)
    while re.search(r"\[[^\[\]]*\]", text):
        text = re.sub(r"\s*\[[^\[\]]*\]", "", text)
    return shlex.split(text)


def _parses(argv):
    """(ok, message): argv (script name first) through the script's own argparse, without running the command."""
    script = next((a for a in argv if SCRIPT_RE.search(a)), None)
    if not script:
        return False, "no script"
    name = SCRIPT_RE.search(script).group(0)[:-3]
    mod = importlib.import_module(name)
    entry = getattr(mod, "main", None) or getattr(mod, "_main")
    args = argv[argv.index(script) + 1:]
    orig = argparse.ArgumentParser.parse_args

    def patched(self, a=None, namespace=None):
        orig(self, a, namespace)
        raise _Parsed()
    argparse.ArgumentParser.parse_args = patched
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            entry(args)
    except _Parsed:
        return True, ""
    except SystemExit as e:
        return False, (err.getvalue().strip().split("\n")[-1] or "exit %s" % e.code)[:140]
    finally:
        argparse.ArgumentParser.parse_args = orig
    return False, "the command ran without parsing its arguments"


def _commands(text):
    """Command lines in a Markdown text: lines of fenced blocks and inline code spans that run python3 on a
    cw_*.py script."""
    found = []
    for blk in re.findall(r"```[a-z]*\n(.*?)```", text, re.S):
        found += [ln.strip() for ln in blk.split("\n") if "python3" in ln and SCRIPT_RE.search(ln)]
    found += [c.strip() for c in re.findall(r"`([^`\n]*python3[^`\n]*cw_[a-z]+\.py[^`\n]*)`", text)]
    return found


def _check_commands(sources):
    bad, n = [], 0
    for label, text in sources:
        for cmd in _commands(text):
            n += 1
            try:
                ok, msg = _parses(_bash_words(cmd))
            except ValueError as e:                       # shlex: an open quote
                ok, msg = False, str(e)
            if not ok and re.search(r"invalid choice: '<[^>]+>'", msg):
                ok = True                                 # an <angle-bracket> placeholder stands for a choice
            if not ok:
                bad.append("%s: %s -> %s" % (label, cmd[:70], msg))
    return bad, n


def t_doc_commands():
    bad, n = _check_commands([(p.name, p.read_text(encoding="utf-8")) for p in DOCS])
    if n < 40:
        return False, "only %d commands found" % n
    return not bad, "; ".join(bad[:3]) or "%d documented commands parse with their argparse" % n


def t_report_commands():
    import cw_report as R
    model = C.load_json(TESTS_DIR / "fixtures" / "client01" / "model.json")
    answers = C.load_json(TESTS_DIR / "fixtures" / "client01" / "answers.json")
    text, _ = R.build_report(model, answers=answers, date="2026-12-05")
    bad, n = _check_commands([("FOUNDATION-REPORT.md", text)])
    if "Figma'yı güncelledim, CSS'i yenile" not in text:
        bad.append("§11 item 3 lacks the designer sentence")
    if "cw_figma.py dump" in text:
        bad.append("§11 still prints the old dump recipe")
    return not bad, "; ".join(bad[:3]) or "%d report command(s) parse; §11 speaks to the designer" % n


INFORMAL_RE = re.compile(r"\w*(?:mı|mi|mu|mü)s[ıiuü]n\b")


def t_formal_turkish():
    """Ground rule 1: the designer is addressed as 'siz'. The model copies the quotes word for word (defect 13)."""
    bad = []
    files = [SKILL_DIR / "SKILL.md"] + sorted((SKILL_DIR / "references").glob("*.md")) + \
        sorted(SCRIPTS_DIR.glob("cw_*.py"))
    for p in files:
        for i, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
            for m in INFORMAL_RE.finditer(line):
                bad.append("%s:%d %s" % (p.name, i, m.group(0)))
    return not bad, "; ".join(bad[:4]) or "no informal question endings in %d files" % len(files)


def t_versions():
    plugin = json.loads((REPO_DIR / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((REPO_DIR / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    fields = {"plugin.json version": plugin.get("version"),
              "marketplace.json metadata.version": (market.get("metadata") or {}).get("version"),
              "marketplace.json plugins[0].version": (market.get("plugins") or [{}])[0].get("version"),
              "cw_common.VERSION": C.VERSION}
    if len(set(fields.values())) != 1:
        return False, "versions differ: %s" % fields
    readme = (REPO_DIR / "README.md").read_text(encoding="utf-8")
    if not all(k in readme for k in ("metadata.version", "plugins[0].version", "VERSION")):
        return False, "README does not name all four version fields"
    return True, "all four fields say %s" % C.VERSION


def t_description():
    """Defect 11: the description stays near 900 characters, triggers on compound phrases only (no bare 'MSAY',
    'token' or 'yeni proje'), and the trigger eval set for skill-creator (docs/trigger-eval.json) is complete."""
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    m = re.search(r"^description: (.+)$", text, re.M)
    if not m:
        return False, "no one-line description in the SKILL.md front matter"
    desc, bad = m.group(1), []
    if len(desc) > 950:
        bad.append("the description has %d characters (aim: about 900, limit 1024)" % len(desc))
    if ": " in desc:
        bad.append("': ' in the description breaks plain YAML")
    if "mentions MSAY" in desc:
        bad.append("the description still fires on any mention of MSAY")
    trig = re.search(r"Turkish triggers include (.+?)\.\s", desc)
    items = [s.strip() for s in trig.group(1).split(",")] if trig else []
    if len(items) < 5:
        bad.append("Turkish trigger list %s" % items)
    loose = [s for s in items if len(s.split()) < 2 or s.lower() in ("yeni proje", "msay", "token")]
    if loose:
        bad.append("bare trigger words %s" % loose)
    evs = json.loads((REPO_DIR / "docs" / "trigger-eval.json").read_text(encoding="utf-8"))
    pos = [e for e in evs if e.get("should_trigger") is True and e.get("query")]
    neg = [e for e in evs if e.get("should_trigger") is False and e.get("query")]
    if len(pos) < 8 or len(neg) < 8 or len(pos) + len(neg) != len(evs):
        bad.append("trigger eval set: %d should-trigger, %d should-not, %d entries" % (len(pos), len(neg), len(evs)))
    if len({e["query"] for e in evs}) != len(evs):
        bad.append("duplicate queries in the trigger eval set")
    return not bad, "; ".join(bad) or "%d characters, %d compound triggers; eval set %d + %d" % (
        len(desc), len(items), len(pos), len(neg))


def _everything():
    """Every text that states a house rule or is shown to the designer: SKILL.md, the README, the references, the
    scripts, the Figma chunk templates and pages.json."""
    files = DOCS + sorted(SCRIPTS_DIR.glob("cw_*.py")) + sorted((SCRIPTS_DIR / "figma").glob("*.js")) + \
        [SKILL_DIR / "assets" / "pages.json", SKILL_DIR / "assets" / "answers.schema.json"]
    return {p: p.read_text(encoding="utf-8") for p in files}


def t_canvas_rule():
    """Self-review item 1: one canvas rule everywhere. The code colours all 16 house pages and compare reads all 16,
    the three --- dividers included, so the prose, the hand-off template, the preview and the report say exactly
    that, and nothing says "every canvas" without the dividers or "except the dividers"."""
    texts = _everything()
    bad = []
    for p, text in texts.items():
        for phrase in ("tüm kanvaslar", "ayraç hariç", "except dividers", "except the dividers", "tuvali",
                       "isPageDivider"):
            if phrase in text:
                bad.append("%s still says %r" % (p.name, phrase))
    want = {"interview.md": "> - 16 sayfa, ajans sırasıyla; hepsinin kanvası #111111 (3 ayraç dahil)",
            "README.md": "all 16 canvases are #111111, the three `---` dividers included",
            "cw_report.py": "hepsinin kanvası %s (%d ayraç dahil)",
            "cw_model.py": "hepsinin kanvası %s (%d ayraç dahil)",
            "house-rules.md": "that includes the three `---` dividers",
            "figma-build.md": "the three `---` dividers included",
            "pages.json": "the three --- separators included",
            "pages.js": "separators included",
            "SKILL.md": "dividers included"}
    by_name = {p.name: t for p, t in texts.items()}
    bad += ["%s lacks %r" % (n, w) for n, w in want.items() if w not in by_name.get(n, "")]
    pages = json.loads(by_name["pages.json"])
    if sum(1 for q in pages["pages"] if q.get("separator")) != 3 or len(pages["pages"]) != 16:
        bad.append("pages.json no longer has 16 pages with 3 separators: the wording names these numbers")
    return not bad, "; ".join(bad[:4]) or "one canvas rule in %d files: all 16 pages, the 3 dividers included" % len(
        texts)


def t_assumption_rules():
    """Self-review items 2 and 3: the prose, the schema and the templates carry the rules the scripts enforce. The
    skill is told to write answers.assumptions and to keep confirmed false; no text presents an unasked value as the
    designer's, and none sends the designer to change the font variable by hand."""
    texts = {p.name: t for p, t in _everything().items()}
    bad = []
    for name, phrase in (("SKILL.md", "top-level `assumptions` list"), ("SKILL.md", "stays `false`"),
                         ("SKILL.md", "never tell the designer to"),
                         ("interview.md", "**The `assumptions` list.**"), ("interview.md", "`confirmed: false`"),
                         ("interview.md", "**Size sormadan seçtiklerim** ({n})"),   # the preview message
                         ("interview.md", "**Varsayımlarım**"),                     # the hand-off message
                         ("interview.md", "({kaynak})"),                            # the stand-in's real source
                         ("typography.md", "| `assumption` |"), ("typography.md", "Claude'a haber verin"),
                         ("answers.schema.json", '"assumptions"'), ("answers.schema.json", "It stays false")):
        if phrase not in texts[name]:
            bad.append("%s lacks %r" % (name, phrase))
    for name, text in texts.items():
        for phrase in ("tasarımcının cevabından geldi", "Her alan cevaplardan geldi", "tasarımcının seçimi",
                       "yapmak yeterli", "Kullanılan varsayılanlar", "Varsayılan olarak alınanlar",
                       "Varsayılan olarak aldıklarım"):
            if phrase in text:
                bad.append("%s still says %r" % (name, phrase))
    schema = json.loads(texts["answers.schema.json"])
    item = schema["$defs"]["assumption"]
    if schema["properties"]["assumptions"]["items"] != {"$ref": "#/$defs/assumption"} or \
            item["required"] != ["path", "value", "reason"] or item.get("additionalProperties") is not False:
        bad.append("the schema's assumption entry is not {path, value, reason}")
    return not bad, "; ".join(bad[:4]) or "the assumption and stand-in rules are stated in SKILL.md, interview.md, " \
        "typography.md and the schema; no old claim is left"


def t_owner_defaults():
    """The owner's decisions of 2026-12-07 hold: nothing shown to the designer names Client-01, and the agency defaults
    for the greys, the primary button and the links follow the brand colour."""
    import cw_color as K
    import cw_model as M
    probs = []
    # 1. interview.md: no option row and no quoted message names the reference project
    allowed = ("| minimal (Client-01) |",)          # the English tone table, for Claude only
    for i, line in enumerate((SKILL_DIR / "references" / "interview.md").read_text(encoding="utf-8").split("\n"), 1):
        st = line.lstrip()
        if "Client-01" in st and (st.startswith(">") or (st.startswith("|") and not st.startswith(allowed))):
            probs.append("interview.md:%d names Client-01 in designer text" % i)
    # 2. the defaults: a project that says nothing gets brand greys, a brand button and brand links
    a = {"format": C.ANSWERS_FORMAT, "project": {"name": "Defaults"},
         "brand": {"colors": [{"name": "Blue", "hex": "#2457D6", "from": "HEX", "role": "brand", "confirmed": True}]}}
    work, full, _ = M.effective_answers(a)
    got = (work.get("neutral"), full["actions"]["primary"], full["links"])
    if got != ("brand", "brand", "brand"):
        probs.append("defaults are %s, want brand for all three" % (got,))
    for tone in M.TONE_FILL:
        w, _, _ = M.effective_answers(dict(a, direction={"tone": tone}))
        if w.get("neutral") != "brand":
            probs.append("tone %s fills neutral %s" % (tone, w.get("neutral")))
    # 3. the brand ramp of greys: tinted at the brand's hue, and still a grey
    ramp = K.neutral_ramp("brand", None, None, "#2457D6")
    hue = K.hex_to_oklch("#2457D6")[2]
    for step in (200, 500, 800):
        L, c, h = K.hex_to_oklch(ramp["hex"][step])
        if not (0.003 <= c <= 0.04) or abs(((h - hue + 180) % 360) - 180) > 12:
            probs.append("neutral/%d is %s: chroma %.3f, hue %.0f (brand %.0f)" % (step, ramp["hex"][step], c, h, hue))
    if K.contrast(ramp["hex"][500], "#FFFFFF") < 4.5:
        probs.append("neutral/500 no longer reaches 4.5:1 on white")
    if K.neutral_ramp("brand", None, None, "#111111")["kind"] != "tailwind":
        probs.append("a brand colour without a hue must fall back to the plain greys")
    # 4. the derivation uses them: the button and the link alias brand steps, not the ink
    full2 = dict(full, neutral=work["neutral"])
    theme = {t["name"]: t for t in K.derive(full2)["variables"]["theme"]}
    for tok in ("action/primary/bg", "text/link"):
        alias = json.dumps(theme[tok], ensure_ascii=False)
        if "color/black" in alias or "color/neutral" in alias or "color/ink" in alias:
            probs.append("%s is not a brand step: %s" % (tok, alias[:80]))
    # 5. Client-01's own answers stay the anchor
    if (C.ANCHOR["neutral"], C.ANCHOR["actions.primary"], C.ANCHOR["links"]) != ("pure", "ink", "ink"):
        probs.append("the Client-01 anchor changed")
    return not probs, "; ".join(probs[:4]) or (
        "no Client-01 in designer text; defaults brand/brand/brand for every tone; greys tinted at the brand hue; "
        "the anchor is unchanged")


TESTS = [
    ("DOC-commands", "every documented command parses with its script's argparse", t_doc_commands),
    ("DOC-description", "compact description, compound triggers, trigger eval set (defect 11)", t_description),
    ("DOC-report-commands", "the report's commands parse; §11 speaks to the designer", t_report_commands),
    ("DOC-formal", "Turkish quotes use the formal 'siz' (no -mısın/-misin/-musun/-müsün)", t_formal_turkish),
    ("DOC-version", "plugin, marketplace and cw_common versions agree", t_versions),
    ("DOC-canvas", "one canvas rule in code, prose, template and report: all 16 pages, dividers included",
     t_canvas_rule),
    ("DOC-assumptions", "the assumption, confirmed and stand-in rules are stated; no old claim is left",
     t_assumption_rules),
    ("DOC-no-project-names", "the owner's defaults: brand greys, brand button and links; Client-01 is never named "
                             "to the designer", t_owner_defaults),
]
