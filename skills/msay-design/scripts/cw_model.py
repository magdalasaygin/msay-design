#!/usr/bin/env python3
"""msay-design: answers.json -> model.json (msay-tokens/1) + preview.md (Turkish) + report-data.json.

BLUEPRINT 3.3 and section 5 step 3. In order:
  1. Read and validate answers.json (msay-answers/1); fill every default and list it. An unanswered weight
     and neutral take the tone's recommendation (references/interview.md 5.3 and 5.4), as cw_layout does for corner,
     control and density, so the script and the interview recommend the same thing.
  2. Derive the three parts:
       type    cw_type.derive    (with a saved font probe, Figma's own style names; see --probe)
       colour  cw_color.derive   (the type part gives the large-text threshold; cw_layout's focus ring and the
                                  resolved control shape give the description wording)
       layout  cw_layout.derive  (the colour part gives the grid tint, D27; the type sizes sharpen the a11y numbers)
     then the type part once more with the layout's grid containers (Display/XL fit data, type.md F-55).
  3. Assemble (assemble()): the four house collections, each in house order (cw_common.HOUSE_ORDER, LESSON L1), the
     text, effect and grid styles, model.fonts (cw_type report.modelFonts), the codegen block of this project
     (tailwind.md 14.3: bands, the small-text floor D30, base with font-optical-sizing D9, dark mode D15, deferred
     D16; no docs boards, D19) and meta (contrast target, defaults, open items for cw_report).
  4. Validate the model (schema and integrity, strict) and run the cw_check model checks.
  5. Write model.json (source spec), preview.md (Turkish, for the designer) and report-data.json (the parts' reports,
     the sidecar cw_report reads, format msay-report-data/1).

CLI:
  cw_model.py ANSWERS [--out model.json] [--preview preview.md] [--report report-data.json] [--probe F | --no-probe]
              [--context F] [--no-checks] [--json] [--verbose]
      --out      default: model.json next to ANSWERS; --preview and --report default next to --out
      --probe    a saved font probe result (cw_type.py probe-js, saved by the agent); default: build/font-probe.out.json
                 next to ANSWERS when it exists. It gives Figma's own style names (SemiBold or Semi Bold).
      --context  JSON {"type": {...}, "color": {...}, "layout": {...}}: extra derive() context per module
  cw_model.py selftest
Exit codes: 0 written, nothing to decide; 1 written, but the designer must decide first (a failing contrast pair, a
rejected override, a failing check; listed in preview.md and on stdout); 2 input error, nothing written.

Python 3 standard library only (3.9 or newer).
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_common as C  # noqa: E402
from cw_common import CwError  # noqa: E402

MODULES = ("type", "color", "layout")
SIDECAR_FORMAT = "msay-report-data/1"
PROBE_DEFAULT = Path("build") / "font-probe.out.json"
OUTPUT_LIMIT = 3900

# references/interview.md 5.4: the tone's weight and neutral. cw_layout.TONE_DEFAULTS holds corner, control and density
# of the same table; an answered field always wins, and 5.3 recommends neutral auto when the identity has paper or ink.
# Since 2026-12-07 (the owner's decision) the neutral no longer follows the tone: without an identity paper or ink it
# is "brand" for every tone, the greys tinted toward the brand colour.
TONE_FILL = {
    "minimal": {"weight": "lighter", "neutral": "brand"},
    "editorial": {"weight": "standard", "neutral": "brand"},
    "technical": {"weight": "standard", "neutral": "brand"},
    "warm": {"weight": "standard", "neutral": "brand"},
    "playful": {"weight": "bolder", "neutral": "brand"},
}

# Turkish words for the preview (the option labels of references/interview.md 7 and 8). TR_TONE equals
# cw_report.TR_TONE (selftest), so the preview and the report name the tones alike.
TR_TONE = {"minimal": "Minimal", "editorial": "Editoryal", "technical": "Teknik", "warm": "Sıcak",
           "playful": "Eğlenceli"}
TR_CORNER = {"round": "yuvarlak", "soft": "yumuşak", "sharp": "keskin"}
TR_CONTROL = {"pill": "hap (tam yuvarlak)", "rounded": "yuvarlatılmış", "square": "köşeli"}
TR_DENSITY = {"balanced": "Dengeli", "airy": "Ferah", "compact": "Yoğun"}
TR_WEIGHT = {"lighter": "Bir kademe ince", "standard": "Standart", "bolder": "Bir kademe kalın"}
TR_NEUTRAL = {"brand": "Marka tonlu gri", "auto": "Otomatik (kimliğe göre)", "pure": "Saf gri", "warm": "Sıcak gri",
              "cool": "Soğuk gri"}
TR_INK_BRAND = {"ink": "mürekkep rengi", "brand": "marka rengi"}
TR_STATUS = {"danger": "yalnız hata", "full": "tam set (hata, başarı, uyarı, bilgi)"}
TR_SHARE = {"rare": "az", "moderate": "orta", "dominant": "baskın"}
# The Turkish word of an assumed option value, by answers path (the assumptions table of the preview and the report).
ASSUMED_VALUE_TR = {"direction.tone": TR_TONE, "shape.corner": TR_CORNER, "shape.control": TR_CONTROL,
                    "density": TR_DENSITY, "weight": TR_WEIGHT, "neutral": TR_NEUTRAL, "links": TR_INK_BRAND,
                    "actions.primary": TR_INK_BRAND, "status.set": TR_STATUS, "brand.accentShare": TR_SHARE}
TR_VERDICT = {"pass": "geçti", "large text only": "yalnız büyük metin", "exempt": "muaf", "fail": "başarısız",
              "info": "bilgi"}
TR_MODE = {"Light": "Light", "Dark": "Dark", "Desktop": "Masaüstü", "Tablet": "Tablet", "Mobile": "Mobil"}
TR_SOURCE = {"answer": "cevap", "default": "ajans varsayılanı", "anchor": "ajans varsayılanı", "derived": "türetildi"}
TR_RESOLUTION = {
    "keep-off": "odaklanabilir öğeleri %s üzerine koymayın",
    "large-only": "%s üzerinde yalnız büyük metin",
    "large-only-there": "%s üzerinde yalnız büyük metin",
    "do-not-place": "%s üzerine koymayın",
    "use-instead": "%s üzerinde text/secondary kullanın",
    "offset": "halka %s dolgusuna değmez: araya offset boşluğu girer",
    "ghost-off-muted": "ghost butonlar %s üzerinde kullanılmaz",
}


# ---------------------------------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------------------------------

def _modules():
    """The derivation modules, imported on first use (cw_type imports cw_tailwind)."""
    import cw_color  # noqa: WPS433
    import cw_layout  # noqa: WPS433
    import cw_type  # noqa: WPS433
    return cw_type, cw_color, cw_layout


def _code(s):
    return "`%s`" % s


def _tbl(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "\\|").replace("\n", " ") for x in r) + " |")
    return out


def _ratio2(x):
    """A contrast ratio with exactly 2 decimals, as the report writes it (D26): 3.8 -> '3.80:1'."""
    return C.ratio_text(x, 2)


def _per_mode(values, render=lambda v: C.fmt(v) + "px"):
    """'48 / 32 / 16px' style: Desktop / Tablet / Mobile, one unit at the end."""
    vals = [values[m] for m in C.BAND_MODES]
    if all(isinstance(v, (int, float)) for v in vals):
        return " / ".join(C.fmt(v) for v in vals) + "px"
    return " / ".join(render(v) for v in vals)


def type_sizes(type_part):
    """The project's font sizes in design px (the type part's raw font-size primitives), sorted."""
    out = set()
    for v in type_part["variables"]["primitives"]:
        val = v["values"].get("Value")
        if v["name"].startswith("font-size/") and isinstance(val, (int, float)) and not isinstance(val, bool):
            out.add(float(val))
    return sorted(out)


def _read_probe(path):
    """A saved font-probe return: the list itself, {"result": [...]}, or the tool's text blocks."""
    try:
        return C.load_json(path)
    except CwError:
        import cw_figma  # noqa: WPS433  tolerant reading of saved use_figma returns
        return cw_figma.unwrap(cw_figma.tolerant_json(Path(path).read_text(encoding="utf-8"), str(path)))


# ---------------------------------------------------------------------------------------------------------------
# 1. Answers: validation, defaults, tone fills
# ---------------------------------------------------------------------------------------------------------------

def effective_answers(raw, base_dir=None):
    """(work, full, defaults) for answers as written.
      work      what the modules read: the raw answers plus the tone fills of weight and neutral; everything else as
                written, so each module still sees what was answered (cw_layout fills corner, control and density
                from the tone itself). Relative font file paths are resolved against base_dir (the answers folder).
      full      work with every default filled in, plus the corner, control and density cw_layout will use.
      defaults  [{"path", "value", "source"}] for every answers path that took a default; source is answer-free:
                "tone:<tone>" (interview.md 5.4), "identity" (neutral auto: the identity has paper or ink, 5.3),
                "anchor" (Client-01, BLUEPRINT 3.1), "derived" (slug, file name, font roles) or "density:<density>"
                (layout.pageMargin without an answer: the margins cw_layout.parameters really uses, never the
                48 / 32 / 16 placeholder).
    Raises CwError when the answers do not validate."""
    _, _, L = _modules()
    errs = C.validate_answers(raw)
    if errs:
        raise CwError("answers.json does not validate (%d problem(s)):\n  " % len(errs) + "\n  ".join(errs[:12]))
    full0, used = C.apply_defaults(raw)
    work = copy.deepcopy(raw)
    tone = full0["direction"]["tone"]
    tone_answered = "direction" not in used and "direction.tone" not in used
    fills = {}
    if "weight" in used:
        fills["weight"] = (TONE_FILL[tone]["weight"], "tone:" + tone if tone_answered else "anchor")
    if "neutral" in used:
        roles = C.colors_by_role(full0)
        if roles["paper"] or roles["ink"]:
            fills["neutral"] = ("auto", "identity")
        else:
            fills["neutral"] = (TONE_FILL[tone]["neutral"], "anchor")   # the agency default, whatever the tone
    for k, (v, _) in fills.items():
        work[k] = v
    if base_dir is not None:
        for i, f in enumerate((work.get("fonts") or {}).get("families") or []):
            p = f.get("file")
            if p and not Path(p).is_absolute() and (Path(base_dir) / p).exists():
                f["file"] = str((Path(base_dir) / p).resolve())
                for e in work.get("assumptions") or []:      # an entry on the path repeats the value stored there
                    if e.get("path") == "fonts.families[%d].file" % i and e.get("value") == p:
                        e["value"] = f["file"]
    full, _ = C.apply_defaults(work)
    opts, _ = L.resolve_options(full, used)
    full["shape"]["corner"] = opts["corner"]["value"]
    full["shape"]["control"] = opts["control"]["value"]
    full["density"] = opts["density"]["value"]
    layout_src = {"shape.corner": opts["corner"]["source"], "shape.control": opts["control"]["source"],
                  "density": opts["density"]["source"]}
    defaults = []
    for u in used:
        if u in fills:
            defaults.append({"path": u, "value": fills[u][0], "source": fills[u][1]})
            continue
        if u == "shape":
            for p in ("shape.corner", "shape.control"):
                defaults.append({"path": p, "value": _get(full, p), "source": _src(layout_src[p])})
            continue
        if u in layout_src:
            defaults.append({"path": u, "value": _get(full, u), "source": _src(layout_src[u])})
            continue
        derived = u in ("project.slug", "project.figma.fileName") or u.startswith("fonts.roles")
        defaults.append({"path": u, "value": _get(full, u), "source": "derived" if derived else "anchor"})
    # The page margins nobody answered come from the density (self-review item 4): record the values really used.
    changes, _ = L.collect_overrides(full)
    prm = L.parameters(full, opts, changes, used)
    if prm["marginSource"] == "density":
        rec = {"path": "layout.pageMargin", "value": {m: prm["margin"][m] for m in C.BAND_MODES},
               "source": "density:" + full["density"]}
        at = next((i + 1 for i, d in enumerate(defaults) if d["path"] == "layout.referenceWidths"), len(defaults))
        defaults.insert(at, rec)
    return work, full, defaults


def _src(layout_source):
    return "anchor" if layout_source == "default" else layout_source


def _get(obj, path):
    cur = obj
    for part in path.split("."):
        if "[" in part:
            name, idx = part[:-1].split("[")
            cur = (cur or {}).get(name) or []
            cur = cur[int(idx)] if int(idx) < len(cur) else None
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


# ---------------------------------------------------------------------------------------------------------------
# 2. The three parts
# ---------------------------------------------------------------------------------------------------------------

def derive_parts(work, used=None, context=None):
    """{"type", "color", "layout"}: each module's Part (BLUEPRINT 3.3), derived in dependency order.
    context = {"type": {...}, "color": {...}, "layout": {...}}: extra keys for each module's derive() context."""
    T, K, L = _modules()
    ctx = context or {}
    unknown = sorted(set(ctx) - set(MODULES))
    if unknown:
        raise CwError("unknown context section(s) %s; use type, color and layout" % ", ".join(unknown))
    full, used0 = C.apply_defaults(work)
    used = list(used if used is not None else used0)
    opts, _ = L.resolve_options(full, used)
    tctx = dict(ctx.get("type") or {})
    t0 = T.derive(work, tctx)
    sizes = type_sizes(t0)
    cctx = {"type": t0, "focusRing": {"widthPx": L.FIXED_WIDTHS["focus-ring/width"],
                                      "offsetPx": L.FIXED_WIDTHS["focus-ring/offset"]},
            "shadowStyles": len(L.SHADOWS), "controlShape": opts["control"]["value"]}
    cctx.update(ctx.get("color") or {})
    col = K.derive(work, cctx)
    lctx = {"color": col, "defaultsUsed": used, "typeSizes": sizes}
    lctx.update(ctx.get("layout") or {})
    lay = L.derive(work, lctx)
    typ = t0
    if "containers" not in tctx:   # Display/XL fit data from the real grid (density moves the margins)
        containers = {r["mode"]: r["container"] for r in lay["report"]["rem"]["grid"]}
        typ = T.derive(work, dict(tctx, containers=containers))
    return {"type": typ, "color": col, "layout": lay}


# ---------------------------------------------------------------------------------------------------------------
# 3. Assembly
# ---------------------------------------------------------------------------------------------------------------

def assemble(parts, answers, meta=None):
    """BLUEPRINT 3.3: merge the parts, apply the house order, add codegen and validate (strict).
    parts = {"type", "color", "layout"} (or a list of Parts); answers = the answers the parts came from (raw or
    complete). Raises CwError when two parts define the same item or the merged model breaks a house rule."""
    full, _ = C.apply_defaults(answers)
    named = parts if isinstance(parts, dict) else {}
    plist = list(parts.values()) if isinstance(parts, dict) else list(parts)
    proj = full["project"]
    dark = bool(full["theme"]["dark"])
    m = C.empty_model(proj["name"], proj["slug"], dark=dark)
    if proj["figma"].get("fileKey"):
        m["project"]["figmaFileKey"] = proj["figma"]["fileKey"]
    owner = {}
    for pname, p in (named.items() if named else ((str(i), p) for i, p in enumerate(plist))):
        for role in C.ROLES:
            coll = C.collection_by_role(m, role)
            for v in (p.get("variables") or {}).get(role) or []:
                key = (role, v["name"])
                if key in owner:
                    raise CwError("%s:%s comes from two parts (%s and %s)" % (C.COLLECTION_NAME[role], v["name"],
                                                                            owner[key], pname))
                owner[key] = pname
                coll["variables"].append(copy.deepcopy(v))
        for kind in ("textStyles", "effectStyles", "gridStyles"):
            for s in p.get(kind) or []:
                key = (kind, s["name"])
                if key in owner:
                    raise CwError("style %s comes from two parts (%s and %s)" % (s["name"], owner[key], pname))
                owner[key] = pname
                m[kind].append(copy.deepcopy(s))
    for c in m["collections"]:
        c["variables"] = C.house_sort(c["role"], c["variables"])
    m["textStyles"] = C.house_sort_styles("text", m["textStyles"])
    m["effectStyles"] = C.house_sort_styles("effect", m["effectStyles"])
    m["gridStyles"] = C.house_sort_styles("grid", m["gridStyles"])
    trep = (named.get("type") or {}).get("report") or {}
    m["fonts"] = copy.deepcopy(trep.get("modelFonts") or [])
    floor = (trep.get("floor") or {}).get("policy", C.HOUSE_SMALL_TEXT_FLOOR)
    cssnone = bool((trep.get("opticalSizing") or {}).get("cssNone"))
    m["codegen"] = C.house_codegen(proj["slug"], dark=dark, optical_sizing_none=cssnone,
                                   deferred=full.get("deferred") or [], small_text_floor=floor)
    if floor is None:
        m["codegen"]["smallTextFloor"] = None
    if meta:
        m["meta"] = copy.deepcopy(meta)
    errs = C.validate_model(m, strict=True)
    if errs:
        raise CwError("the assembled model is not valid (%d problem(s)); this is a bug in a derivation module:\n  "
                      % len(errs) + "\n  ".join(errs[:12]))
    return m


# ---------------------------------------------------------------------------------------------------------------
# Overrides: each module applies or rejects its own; tokens no module owns are rejected here
# ---------------------------------------------------------------------------------------------------------------

def override_records(full, parts):
    """[{token, mode, value, note, module, status, reason}] for every answers.overrides entry, in answer order."""
    T, K, L = _modules()
    trep = parts["type"]["report"].get("overrides") or {}
    t_applied = {o["index"]: o for o in trep.get("applied") or []}
    t_rejected = {o["index"]: o for o in trep.get("rejected") or []}
    queues = {"color": list(parts["color"]["report"].get("overrides") or []),
              "layout": list(parts["layout"]["report"].get("overrides") or [])}
    out = []
    for i, o in enumerate(full.get("overrides") or []):
        rec = {"token": o.get("token"), "mode": o.get("mode"), "value": o.get("value"), "note": o.get("note"),
               "module": None, "status": "rejected", "reason": None}
        try:
            coll, name = C.parse_ref(o.get("token") or "")
        except CwError as e:
            rec["reason"] = str(e)
            out.append(rec)
            continue
        if T.owns_override(o["token"]):
            rec["module"] = "type"
            if i in t_applied:
                rec["status"] = "applied"
            else:
                rec["reason"] = (t_rejected.get(i) or {}).get("reason") or "not applied by cw_type"
        elif (coll == "Primitives" and name.startswith("color/")) or coll == "Theme":
            rec["module"] = "color"
            _take(queues["color"], o, rec)
        elif L.is_layout_token(o["token"]):
            rec["module"] = "layout"
            _take(queues["layout"], o, rec)
        else:
            rec["reason"] = "no derivation module owns %s: only existing house tokens can be overridden" % o["token"]
        out.append(rec)
    return out


def _take(queue, o, rec):
    for j, r in enumerate(queue):
        if r.get("token") == o.get("token") and r.get("mode") == o.get("mode"):
            queue.pop(j)
            rec["status"] = r.get("status") or "rejected"
            rec["reason"] = r.get("reason")
            return
    rec["reason"] = "the %s module did not report this override" % rec["module"]


# ---------------------------------------------------------------------------------------------------------------
# Turkish text for module warnings written in English (the preview is read by the designer, D2)
# ---------------------------------------------------------------------------------------------------------------

_TR_PATTERNS = [
    (r"^font file (.+) of (.+) not found; nothing was inspected$",
     lambda m: "%s ailesinin font dosyası (%s) bulunamadı; dosya incelenmedi." % (m[2], m[1])),
    (r"^font file of (.+?): (.+)$", lambda m: "%s ailesinin font dosyası okunamadı: %s" % (m[1], m[2])),
    (r"^listed but used by no role: (.+)$", lambda m: "Listede olup hiçbir rolde kullanılmayan font: %s." % m[1]),
    (r"^(.+) is available in Figma, so its stand-in (.+) is not used$",
     lambda m: "%s Figma'da var; yedek font %s kullanılmıyor." % (m[1], m[2])),
    (r"^(.+) has no (\d+); the (\w+) weight override keeps it$",
     lambda m: "%s ailesinde %s ağırlığı yok; %s rolü için verilen elle düzeltme yine de korunuyor." % (
         m[1], m[2], m[3])),
    (r"^the web family (.+) has no (\d+) \((\w+) role\): the browser would synthesise it$",
     lambda m: "Web ailesi %s içinde %s ağırlığı yok (%s rolü); tarayıcı bu ağırlığı yapay olarak üretir." % (
         m[1], m[2], m[3])),
    (r"^(.+): the style name for (\d+) is not confirmed \((.+) or (.+)\); pass the font probe result as context "
     r"figmaStyles$",
     lambda m: "%s: %s ağırlığının Figma'daki stil adı henüz doğrulanmadı (%s ya da %s). Kurulumdan önce fontlar "
               "Figma'da yoklanınca belli olur; model ardından yeniden türetilir." % (m[1], m[2], m[3], m[4])),
    (r"^(.+): Figma availability not checked yet \(run the font probe\)$",
     lambda m: "%s: Figma'da olup olmadığı henüz kontrol edilmedi; kurulumdan önce fontlar Figma'da yoklanır."
               % m[1]),
    (r"^icons: (.+) has no style '?(.+?)'?; using (.+) \(styles: (.+)\)$",
     lambda m: "İkonlar: %s içinde %s stili yok; %s kullanılıyor (stiller: %s)." % (m[1], m[2], m[3], m[4])),
    (r"^icons: custom outline icons need a stroke width at 24px; ask the designer \(no icon/stroke-width token until "
     r"then\)$",
     lambda m: "İkonlar: projeye özel çizgi ikonlar için 24px'teki çizgi kalınlığı gerekiyor; o gelene kadar "
               "icon/stroke-width oluşturulmuyor."),
    (r"^icons: the (.+) (\S+) style is filled, so strokeWidth (.+) is ignored$",
     lambda m: "İkonlar: %s %s stili dolu çizildiği için verilen %spx çizgi kalınlığı kullanılmıyor." % (
         m[1], m[2], m[3])),
    (r"^icons: (.+) (\S+) is drawn at (.+)px; the answered (.+)px is ignored$",
     lambda m: "İkonlar: %s %s stili %spx çizgiyle çiziliyor; verilen %spx kullanılmıyor." % (m[1], m[2], m[3], m[4])),
    (r"^grid: (\d+) width\(s\) are not multiples of 0\.5px.*$",
     lambda m: "Grid: %s genişlik 0,5px'in katı değil; rem değerleri 5 basamakta yuvarlanıyor. Referans genişlik, "
               "kenar boşluğu ve oluğu tam bölünecek şekilde seçin." % m[1]),
    (r"^(\S+) should not grow from Desktop to Mobile: (.+)$",
     lambda m: "%s masaüstünden mobile doğru büyümemeli: %s." % (m[1], m[2])),
    (r"^override (\S+)(?: \((\w+)\))? rejected: (.+)$",
     lambda m: "Elle düzeltme %s%s uygulanmadı: %s" % (m[1], " (%s)" % m[2] if m[2] else "", m[3])),
]


def tr_warning(text):
    """A module warning in Turkish: the known English patterns of cw_type and cw_layout are translated; any other
    text keeps its English wording, marked as such."""
    import re  # noqa: WPS433
    for pat, fn in _TR_PATTERNS:
        mt = re.match(pat, text)
        if mt:
            return fn(mt)
    return "(İngilizce) " + text


def answers_warnings_tr(full):
    """cw_common.answers_warnings, in Turkish (colour provenance is reported by cw_color itself)."""
    import cw_report as R  # noqa: WPS433  the role names in Turkish
    out = []
    cols = full["brand"]["colors"]
    if not cols:
        out.append("Kimlik rengi verilmedi; renk listesi boşken marka skalası oluşmaz.")
    proposed = []
    for i, c in enumerate(cols):
        label = c.get("name") or c.get("hex") or c.get("role")
        if not c.get("confirmed"):
            if C.is_assumed(full, "brand.colors[%d].role" % i):   # one line for the roles nobody was asked about
                proposed.append((label, c.get("role")))
            else:
                out.append("%s renginin rolü (%s) henüz onaylanmadı." % (
                    label, R.TR_ROLE.get(c.get("role"), c.get("role"))))
    if proposed:
        out.append(R.assumed_roles_line(proposed))
    for f in full["fonts"]["families"]:
        if f.get("availableInFigma") is False and not f.get("standIn"):
            out.append("%s Figma'da yok ve yedek font seçilmedi." % f["family"])
        if f.get("webLicense") == "no":
            out.append("%s için web lisansı yok: sitede kullanılamaz." % f["family"])
    roles = full["fonts"]["roles"]
    fam_class = {f["family"]: f.get("class") for f in full["fonts"]["families"]}
    if roles.get("mono") and fam_class.get(roles["mono"]) not in (None, "mono"):
        out.append("Mono rolü %s ailesini kullanıyor; bu aile monospace olarak işaretli değil." % roles["mono"])
    return out


# ---------------------------------------------------------------------------------------------------------------
# The whole run
# ---------------------------------------------------------------------------------------------------------------

def build(raw, base_dir=None, context=None, probe=None, checks=True):
    """The full derivation. Returns {model, parts, full, work, raw, defaults, assumptions, approved, overrides, checks,
    decisions, confirm, warnings, sidecar, contrast}. Raises CwError on invalid answers or an integration error."""
    work, full, defaults = effective_answers(raw, base_dir)
    _, used = C.apply_defaults(raw)
    ctx = copy.deepcopy(context or {})
    if probe is not None:
        ctx.setdefault("type", {})
        ctx["type"].setdefault("figmaStyles", probe)
    parts = derive_parts(work, used, ctx)
    ovr = override_records(full, parts)
    crep, trep, lrep = parts["color"]["report"], parts["type"]["report"], parts["layout"]["report"]
    target = full["contrast"]["target"]
    decisions, confirm = [], []
    for f in crep.get("failures") or []:
        decisions.append({"kind": "contrast", "code": f.get("code"), "tr": f.get("tr") or f.get("text"),
                          "text": f.get("text")})
    for r in ovr:
        if r["status"] != "applied":
            decisions.append({"kind": "override", "code": "override", "text": "override %s rejected: %s" % (
                r["token"], r["reason"]), "tr": "Elle düzeltme %s%s uygulanmadı: %s" % (
                r["token"], " (%s)" % r["mode"] if r["mode"] else "", r["reason"])})
    for p in (trep.get("checks") or {}).get("problems") or []:
        decisions.append({"kind": "type", "code": "type-check", "text": p, "tr": "Tip ölçeği kontrolü: " + p})
    # Defect 16: a placement rule the designer accepted (answers contrast.accepted, "token on surface") is approved
    # for good; the others wait for the designer's yes.
    # Self-review item 2: an accepted rule is the designer's own yes only when nobody recorded it as an assumption;
    # a rule accepted under pre-approval ("önizlemeyi onaylıyorum") is in answers.assumptions and is worded so.
    accepted_keys = set(((raw.get("contrast") or {}).get("accepted")) or [])
    approved = []
    for c in crep.get("confirm") or []:
        item = {"code": c.get("code"), "text": c.get("text"), "tr": c.get("tr") or c.get("text"),
                "key": "%s on %s" % (c.get("token"), c.get("surface")) if c.get("token") else None}
        if item["key"] in accepted_keys:
            item["trAccepted"] = c.get("trAccepted") or item["tr"]
            item["preApproved"] = C.is_assumed(raw, "contrast.accepted", item["key"])
            approved.append(item)
        else:
            confirm.append(item)
    # Turkish warnings per source. cw_report lists type and layout from the sidecar; it reads colour from the colour
    # report's warningItems and the answers itself. Rejected overrides are decisions and open items, not warnings.
    wtr = {"color": [w.get("tr") or w.get("text") for w in crep.get("warningItems") or []],
           "type": [tr_warning(w) for w in trep.get("warnings") or [] if not str(w).startswith("override ")],
           "layout": [tr_warning(w) for w in lrep.get("warnings") or [] if not str(w).startswith("override ")],
           "answers": answers_warnings_tr(full)}
    warnings = list(dict.fromkeys(wtr["color"] + wtr["type"] + wtr["layout"] + wtr["answers"]))
    meta = {
        "derivedFrom": "answers.json",
        "contrastTarget": target,
        "toneFills": [d for d in defaults if str(d["source"]).startswith("tone:") or d["source"] == "identity"],
        "report": {"format": SIDECAR_FORMAT, "defaultsUsed": [d["path"] for d in defaults], "defaults": defaults,
                   "assumptions": [], "openItems": [], "notes": []},
    }
    model = assemble(parts, work, meta=meta)
    res_checks = None
    import cw_report as R  # noqa: WPS433  the report's Turkish labels (defect 16)
    if checks:
        import cw_check  # noqa: WPS433
        res_checks = cw_check.run_checks(model, answers=work)
        for r in res_checks["checks"]:
            errs = [f for f in r["findings"] if f["severity"] == "error"]
            if errs:   # Turkish names the check by its title; the id and the English finding stay in "text"
                decisions.append({"kind": "check", "code": r["id"], "text": "%s: %s" % (r["id"], errs[0]["message"]),
                                  "tr": "\"%s\" kontrolü hata verdi (%d bulgu; ilki %s). Ne yapmalı: %s" % (
                                      R.check_title(r), len(errs), _code(errs[0]["item"]), R.check_fix(r))})
    # The designer reads the rule and its recommendation; where the yes is recorded (contrast.accepted and the key)
    # is tool talk and goes to the "confirm:" line of the summary instead.
    open_items = [PENDING_RULE + c["tr"].rstrip(".") + "." for c in confirm]
    # The accepted rule is printed as a statement (cw_color trAccepted), never with its "onaylayın" request.
    open_items += [(PRE_APPROVED_RULE if c["preApproved"] else APPROVED_RULE) % c["trAccepted"] for c in approved]
    open_items += ["Uygulanmayan elle düzeltme: %s (%s)" % (r["token"], r["reason"]) for r in ovr
                   if r["status"] != "applied"]
    assumptions = assumption_records(raw, full, R)
    model["meta"]["report"]["assumptions"] = assumptions
    notes = ["%s: tonun önerisi (%s), %s." % (R.default_label(d["path"], full), TR_TONE.get(
        str(d["source"])[5:], str(d["source"])[5:]), R.plain_value(d["value"]))
        for d in defaults if str(d["source"]).startswith("tone:")]
    model["meta"]["report"]["openItems"] = open_items
    model["meta"]["report"]["notes"] = notes
    sidecar = {"format": SIDECAR_FORMAT, "parts": {k: parts[k]["report"] for k in ("color", "type", "layout")},
               "defaultsUsed": [d["path"] for d in defaults], "defaults": defaults, "assumptions": assumptions,
               "overrides": ovr, "openItems": open_items, "notes": notes,
               "warningsTr": {"type": wtr["type"], "layout": wtr["layout"]}}
    return {"model": model, "parts": parts, "full": full, "work": work, "raw": raw, "defaults": defaults,
            "assumptions": assumptions, "approved": approved, "overrides": ovr,
            "checks": res_checks, "decisions": decisions, "confirm": confirm, "warnings": warnings,
            "sidecar": sidecar, "contrast": contrast_summary(parts["color"]["report"])}


PENDING_RULE = "Onayınızı bekleyen kural: "   # cw_report shows these first in the hand-off
APPROVED_RULE = "Onayladığınız yerleşim kuralı: %s"
# The way back comes first: the report's summary cuts a long line, and this part must survive the cut.
PRE_APPROVED_RULE = "Ön onayınızla kabul edilen yerleşim kuralı (uygun bulmazsanız Claude'a söyleyin): %s"


def assumption_records(raw, full, R):
    """answers.assumptions for the preview, the report sidecar and model.meta.report: [{path, value, reason, label,
    valueTr}]. label is the field in Turkish (the colour's or the family's own name where the path names one), valueTr
    the value as the designer knows it (the option's Turkish word, a role's name, else the plain value)."""
    out = []
    for e in C.assumption_list(raw):
        path, v = e["path"], e.get("value")
        tr = None
        if isinstance(v, str):
            if path in ASSUMED_VALUE_TR:
                tr = ASSUMED_VALUE_TR[path].get(v)
            elif re.match(r"^brand\.colors\[\d+\]\.role$", path):
                tr = R.TR_ROLE.get(v)
            elif path == "contrast.accepted" and " on " in v:        # "token on surface", the key of a placement rule
                tr = "%s, %s üzerinde" % tuple(v.split(" on ", 1))
        elif isinstance(v, dict) and re.match(r"^direction\.references\[\d+\]\.signals$", path):
            tr = _signals_tr(v)
        out.append({"path": path, "value": v, "reason": str(e.get("reason") or ""),
                    "label": R.assumption_label(path, full), "valueTr": tr or R.plain_value(v)})
    return out


SIGNAL_TR = {"tone": ("ton", TR_TONE), "corner": ("köşe", TR_CORNER), "control": ("kontrol", TR_CONTROL),
             "density": ("yoğunluk", TR_DENSITY), "weight": ("ağırlık", TR_WEIGHT), "neutral": ("nötr", TR_NEUTRAL)}


def _signals_tr(signals):
    """A reference site's signals in Turkish, without the empty ones: 'köşe: keskin · yoğunluk: ferah'."""
    bits = []
    for k, v in signals.items():
        if v is None:
            continue
        name, words = SIGNAL_TR.get(k, (k, {}))
        word = str(words.get(v, v))
        bits.append("%s: %s" % (name, word.replace("I", "ı").replace("İ", "i").lower()))
    return " · ".join(bits) or "—"


def contrast_summary(crep):
    """{mode: {pairs, pass, large, exempt, fail, covered, uncovered, uncoveredTr}}: a pair below its minimum is
    covered when a placement rule documents it (class house or confirm, D25, D26); uncovered pairs block the build
    (D11). uncoveredTr names the same pairs for the designer's preview."""
    plc = {}
    for p in crep.get("placements") or []:
        for m in p.get("modes") or []:
            plc[(m, p["token"], p["surface"])] = p["class"]
    out = {}
    for m, rows in (crep.get("contrast") or {}).items():
        s = {"pairs": len(rows), "pass": 0, "large": 0, "exempt": 0, "fail": 0, "covered": 0, "uncovered": [],
             "uncoveredTr": []}
        for r in rows:
            v = r["verdict"]
            key = {"pass": "pass", "large text only": "large", "exempt": "exempt", "info": "exempt"}.get(v, "fail")
            s[key] += 1
            if v in ("pass", "exempt", "info"):
                continue
            if plc.get((m, r["fg"], r["bg"])) in ("house", "confirm"):
                s["covered"] += 1
            else:
                s["uncovered"].append("%s on %s %s (%s)" % (r["fg"], r["bg"], _ratio2(r["ratio"]), v))
                s["uncoveredTr"].append("%s, %s üzerinde %s" % (_code(r["fg"]), _code(r["bg"]), _ratio2(r["ratio"])))
        out[m] = s
    return out


def contrast_line(mode, s):
    """One mode of contrast_summary as a Turkish line whose numbers add up: pairs = passed + exempt + below the
    threshold. The pairs that pass as large text only are part of "below" and are named inside it, never beside it."""
    below = s["fail"] + s["large"]
    line = "- **%s:** %d çift · %d geçti · %d muaf (devre dışı ya da dekoratif) · " % (
        mode, s["pairs"], s["pass"], s["exempt"])
    if not below:
        return line + "eşiğin altında çift yok."
    line += "%d eşiğin altında%s. " % (
        below, " (%d tanesi yalnız büyük metinde geçiyor)" % s["large"] if s["large"] else "")
    if not s["uncovered"]:
        return line + "Eşiğin altındaki her çift, açıklamaya yazılmış bir yerleşim kuralına bağlı."
    return line + "Bunlardan %d tanesi açıklamaya yazılmış bir yerleşim kuralına bağlı; **kuralsız kalan: %s**." % (
        s["covered"], "; ".join((s.get("uncoveredTr") or s["uncovered"])[:6]))


# ---------------------------------------------------------------------------------------------------------------
# preview.md (Turkish)
# ---------------------------------------------------------------------------------------------------------------

def preview_markdown(res):
    """The designer's preview, in Turkish (BLUEPRINT 5 step 4; references/interview.md 10)."""
    import cw_report as R  # noqa: WPS433  shared Turkish labels, so the preview and the report use the same words
    m, full, parts = res["model"], res["full"], res["parts"]
    crep, trep, lrep = parts["color"]["report"], parts["type"]["report"], parts["layout"]["report"]
    name = m["project"]["name"]
    theme_modes = C.collection_by_role(m, "theme")["modes"]
    lines = ["# %s · Önizleme" % name, "",
             "Figma'ya kurmadan önce bu özeti onaylayın. Bütün sayıları `cw_model.py` hesapladı; hiçbiri elle "
             "yazılmadı. Figma'ya yazılacak adlar ve açıklamalar İngilizce, bu özet Türkçedir.", "",
             "Model: `model.json` (kaynak: spec, %s) · Theme modları: %s" % (C.GENERATOR, " ve ".join(theme_modes)),
             ""]
    dec, conf = res["decisions"], res["confirm"]
    if dec:
        lines.append("**Durum: karar gerekiyor (%d konu).** Bunlar çözülmeden Figma'ya kurulum yapılmaz." %
                     len(dec))
    elif conf:
        lines.append("**Durum: hazır; %d yerleşim kuralı onayınızı bekliyor.**" % len(conf))
    else:
        lines.append("**Durum: hazır.** Karar gerektiren bir sorun yok.")
    if res.get("assumptions"):   # said at the top: what was chosen without asking is the designer's to review.
        # No word about approving: under pre-approval the designer reads this after the build.
        lines += ["", "%d değer size sorulmadan seçildi; listesi ve nedenleri \"Varsayımlar ve varsayılanlar\" "
                      "bölümünde. Lütfen gözden geçirin." % len(res["assumptions"])]
    lines.append("")
    if dec or conf:
        lines += ["## 1. Kararlar ve onaylar", ""]
        lines += ["- **Karar gerekiyor:** " + d["tr"] for d in dec]
        lines += ["- **Onay gerekiyor:** " + c["tr"] for c in conf]
        lines.append("")
    lines += _preview_colours(res, crep, theme_modes, R)
    lines += _preview_type(trep)
    lines += _preview_layout(lrep, res.get("raw") or full)
    lines += _preview_defaults(res, R)
    lines += _preview_warnings(res)
    lines += _preview_checks(res, R)
    lines += _preview_counts(m)
    # Number the sections from 1 in the order they appear (defect 15): section 1 exists only with decisions.
    n = 0
    for i, ln in enumerate(lines):
        mm = re.match(r"^## \d+\. (.*)$", ln)
        if mm:
            n += 1
            lines[i] = "## %d. %s" % (n, mm.group(1))
    return "\n".join(lines).rstrip() + "\n"


def _preview_colours(res, crep, modes, R):
    full = res["full"]
    out = ["## 2. Renkler ve kontrast", "", "### Kimlik renkleri", ""]
    rows = []
    for c in crep.get("identity") or []:
        ratios = "—"
        if c.get("onWhite") is not None:
            ratios = "%s / %s" % (_ratio2(c["onWhite"]), _ratio2(c["onBlack"]))
        orig = c.get("original") if c.get("original") and c.get("original") != c.get("hex") else None
        if c.get("hex"):
            src = R.TR_FROM.get(c.get("from"), c.get("from")) + (" · %s" % orig if orig else "")
        elif orig and str(orig).upper().startswith(str(c.get("from") or "").upper()):
            src = orig       # no screen value, so nothing was converted: the source as the document writes it
        else:
            src = " · ".join(x for x in (c.get("from"), orig) if x) or "—"
        rows.append((c.get("name") or "—", R.TR_ROLE.get(c.get("role"), c.get("role")), src,
                     c.get("hex") or "—", _code(c["primitive"]) if c.get("primitive") else "—", ratios))
    if rows:
        out += _tbl(["Renk", "Rol", "Kaynak", "Ekran değeri", "Primitive", "Beyaz / siyah üzerinde"], rows)
    else:
        out.append("Kimlik rengi verilmedi.")
    out += ["", "### Temel roller", ""]
    by = {}
    for r in crep.get("roles") or []:
        by.setdefault(r["mode"], {})[r["role"]] = r
    for mode in modes:
        rr = by.get(mode, {})

        def one(role, label):
            x = rr.get(role)
            return "%s %s (%s)" % (label, x["hex"], _code(x["primitive"])) if x else None

        page = _theme_value(res["model"], "surface/page", mode)
        ink = _theme_value(res["model"], "text/primary", mode)
        bits = ["sayfa zemini %s (%s)" % page, "ana metin %s (%s)" % ink]
        bits += [b for b in (one("brand", "marka"), one("secondary", "ikincil metin"),
                             one("primary-action", "birincil buton"), one("link", "link"),
                             one("focus-ring", "odak halkası"), one("selection", "seçim")) if b]
        out.append("- **%s:** %s." % (mode, "; ".join(bits)))
    neutral = next((r for r in crep.get("ramps") or [] if r["family"] == "neutral"), None)
    out.append("- Nötr skala: %s (%s)%s." % (
        TR_NEUTRAL.get(full["neutral"], full["neutral"]), _code("color/neutral/*"),
        "; Tailwind neutral" if neutral and neutral["kind"] == "tailwind" else
        "; tonlu rampa" if neutral else ""))
    out.append("- Birincil buton: %s · linkler: %s · durum renkleri: %s · marka payı: %s." % (
        TR_INK_BRAND[full["actions"]["primary"]], TR_INK_BRAND[full["links"]], TR_STATUS[full["status"]["set"]],
        TR_SHARE.get(full["brand"]["accentShare"], full["brand"]["accentShare"])))
    t = crep.get("thresholds") or {}
    out += ["", "### Kontrast", "",
            "Hedef WCAG 2.2 %s: metin %s:1, büyük metin %s:1, arayüz öğeleri ve odak halkası %s:1. Her Theme çifti "
            "her modda ölçüldü; oranlar açıklamalarda 1, raporda 2 ondalıkla yazılır." % (
                crep.get("target"), C.fmt(t.get("text", 4.5)), C.fmt(t.get("large", 3)), C.fmt(t.get("ui", 3))), ""]
    for mode, s in res["contrast"].items():
        out.append(contrast_line(mode, s))
    rows = placement_rows(crep, res.get("raw") or full)
    if rows:
        out += ["", "Yerleşim kuralları (Figma açıklamalarına yazıldı):", ""]
        out += _tbl(PLACEMENT_HEAD, rows)
    out.append("")
    return out


PLACEMENT_HEAD = ["Token", "Yüzey", "Oran", "Kural", "Durum"]


def placement_rows(crep, answers):
    """The placement rules of a colour report as table rows (PLACEMENT_HEAD), for the preview and the report's
    section 4: token, surface, the ratio per mode, the rule in Turkish and who decided it. answers = the answers as
    written (or with defaults): contrast.accepted and the assumptions list say whether a project rule was accepted
    by the designer ("onayladınız"), under pre-approval ("ön onayınızla kabul edildi") or still waits."""
    accepted = set(((answers.get("contrast") or {}).get("accepted")) or [])
    rows = {}    # (token, surface, rule, status) -> ratios: a rule the module records once per mode is one row here
    for p in crep.get("placements") or []:
        how = TR_RESOLUTION.get(p["resolution"])
        if how:
            how = how % p["surface"]
        elif p["resolution"].startswith("brand-sections-use"):
            how = "marka bölümlerinde %s kullanılır" % _code(p["resolution"][len("brand-sections-use "):])
        else:
            how = p["resolution"]
        ratios = ", ".join("%s %s" % (mm, _ratio2(v)) for mm, v in p["ratios"].items())
        key = "%s on %s" % (p["token"], p["surface"])
        ok = key in accepted
        # an accepted rule is the designer's own yes unless it is recorded as an assumption
        status = (("ön onayınızla kabul edildi" if C.is_assumed(answers, "contrast.accepted", key) else "onayladınız")
                  if p["class"] == "confirm" and ok else
                  {"house": "ajans kuralı", "confirm": "onayınız gerekiyor", "fail": "karar gerekiyor"}.get(
                      p["class"], p["class"]))
        rows.setdefault((_code(p["token"]), _code(p["surface"]), how, status), []).append(ratios)
    return [(token, surface, ", ".join(ratios), how, status) for (token, surface, how, status), ratios in rows.items()]


def _theme_value(model, token, mode):
    """(hex, primitive) a Theme token resolves to in a mode."""
    v = C.find_var(model, C.ref("Theme", token))
    if v is None:
        return ("—", "—")
    val = v["values"].get(mode)
    prim = C.parse_ref(val["alias"])[1] if C.is_alias(val) else "—"
    _, raw = C.resolve(model, C.ref("Theme", token), (mode,))
    return (C.rgba_to_hex(raw) if isinstance(raw, dict) else "—", _code(prim))


def _preview_type(trep):
    import cw_type as T  # noqa: WPS433
    out = ["## 3. Tipografi", ""]
    roles = trep.get("roles") or {}

    def fam(r):
        x = roles.get(r) or {}
        if not x:
            return "—"
        return x["family"] + ("" if x.get("figmaFamily") in (None, x["family"]) else
                              " (Figma'da %s)" % x["figmaFamily"])

    shown = [r for r in C.TYPE_ROLES if r != "mono" or roles.get("mono")]     # no mono role without a mono family
    out.append("- Fontlar: %s%s." % (
        " · ".join("%s %s" % (r.capitalize(), fam(r)) for r in shown),
        " (projede monospace font yok; mono rolü kurulmaz)" if trep.get("noMonoFace") else ""))
    out.append("- Display ve Overline büyük harfle yazılır (ajans kuralı); projeye göre değişmez.")
    out.append("- " + C.UPPERCASE_NOTE_TR)
    for s in trep.get("standIns") or []:
        # Labelled by where the stand-in really came from (cw_type.stand_in_source_tr): the designer's own choice,
        # an assumption of the skill, or cw_type's proposal that still waits for a yes.
        src = s.get("standInSourceTr") or T.stand_in_source_tr(s.get("standInChoice"), s.get("character"))
        out.append("- Yedek font: %s Figma'da %s olarak görünecek (%s%s); kodda önce %s gelir." % (
            s["family"], s["standIn"], src, "; önerildi, onaylayın" if s.get("standInChoice") == "proposed" else "",
            s["family"]))
    w = trep.get("weights") or {}
    if w:
        out.append("- Ağırlık: %s · %s." % (TR_WEIGHT.get(w.get("option"), w.get("option")), " · ".join(
            "%s %s" % (r.capitalize(), w["roles"][r]) for r in C.TYPE_ROLES if r in w.get("roles", {}))))
    o = trep.get("options") or {}
    if o:
        out.append("- Ton: %s · display ölçeği %s." % (TR_TONE.get(o.get("tone"), o.get("tone")),
                                                     {"high": "yüksek", "medium": "orta", "low": "düşük"}.get(
                                                         o.get("displayScale"), o.get("displayScale"))))
    fl = trep.get("floor") or {}
    if fl.get("noteTr"):
        out.append("- Küçük metin: " + fl["noteTr"])
    inv = fl.get("invariant") or {}
    if inv and not inv.get("ok", True):
        out.append("- **Küçük metin sırası bozuluyor:** " + "; ".join(inv.get("problems", [])[:3]))
    lt = trep.get("largeText") or {}
    if lt.get("sentenceTr"):
        out.append("- " + lt["sentenceTr"])
    for n in trep.get("notesTr") or []:
        if n not in (fl.get("noteTr"),) and not any(n == s.get("noteTr") for s in trep.get("standIns") or []):
            out.append("- " + n)
    out += ["", "Tip ölçeği (boyut/satır yüksekliği; px · rem):", ""]
    out.append(T.scale_markdown(trep.get("scale") or []))
    out.append("")
    return out


def _preview_layout(lrep, answers=None):
    """answers: the answers as written; a value they list under assumptions is labelled 'varsayım', not 'cevap'."""
    o = lrep["options"]
    out = ["## 4. Şekil, yoğunluk, ikonlar", ""]
    cv = o["corner"]["values"]

    def src(source, path):
        return _src_tr(source, answers, path)

    out.append("- Köşeler: %s (%s) · kart %spx · küçük kart %spx · medya %spx · metin linklerinde odak halkası "
               "%spx." % (
        TR_CORNER.get(o["corner"]["value"], o["corner"]["value"]), src(o["corner"]["source"], "shape.corner"),
        C.fmt(cv["card/radius"]), C.fmt(cv["card/radius-sm"]), C.fmt(cv["media/radius"]),
        C.fmt(cv["focus-ring/radius"])))
    rad = o["control"]["radius"]
    out.append("- Kontroller (buton, alan, etiket): %s (%s) · köşe %s." % (
        TR_CONTROL.get(o["control"]["value"], o["control"]["value"]), src(o["control"]["source"], "shape.control"),
        "tam yuvarlak (radius/full)" if rad == "full" else "%spx" % C.fmt(rad)))
    named = {r["token"]: r for r in lrep["rem"]["named"]}
    comp = {r["token"]: r for r in lrep["rem"]["component"]}
    out.append("- Yoğunluk: %s (%s) · sayfa kenar boşluğu %s · bölüm boşluğu %s · küçük bölüm boşluğu %s." % (
        TR_DENSITY.get(o["density"]["value"], o["density"]["value"]), src(o["density"]["source"], "density"),
        _per_mode(named["padding/page-x"]["px"]), _per_mode(named["padding/section-y"]["px"]),
        _per_mode(named["padding/section-y-sm"]["px"])))
    hs = [comp[k] for k in ("control/height/sm", "control/height/md", "control/height/lg") if k in comp]
    if hs:
        out.append("- Kontrol yükseklikleri: %s (sm / md / lg; %s)." % (
            " / ".join(C.fmt(x["px"]) + "px" for x in hs), " / ".join(x["css"] for x in hs)))
    g = lrep["rem"]["grid"]
    out.append("- Grid: %s sütun · oluk %s · kap genişliği %s (Masaüstü / Tablet / Mobil)." % (
        " / ".join(str(r["columns"]) for r in g), " / ".join(C.fmt(r["gutter"]) + "px" for r in g),
        " / ".join("%spx" % C.fmt(r["container"]) for r in g)))
    ic = o["icons"]
    stroke = "%spx çizgi" % C.fmt(ic["stroke"]) if ic.get("stroke") is not None else "dolu çizim, çizgi token'ı yok"
    out.append("- İkonlar: %s%s (%s) · %s · %s%s%s." % (
        ic["name"], " %s" % ic["style"] if ic.get("style") else "", _icons_src_tr(ic.get("source", "answer"), answers),
        "/".join(str(s) for s in ic["sizes"]) + "px", stroke,
        " · paket %s" % ", ".join(_code(p) for p in ic["packages"]) if ic.get("packages") else "",
        " · lisans: %s" % _licence_tr(ic["licence"]) if ic.get("licence") else ""))
    tint = lrep.get("gridTint") or {}
    if tint.get("hex"):
        out.append("- Grid rengi: %s, %%%s saydam." % (tint["hex"], C.fmt(float(tint.get("alpha", 0.1)) * 100)))
    out += ["", "Kök ölçekleme ve erişilebilirlik:", ""]
    out += ["- " + x for x in (lrep.get("a11y") or {}).get("linesTr") or []]
    out.append("")
    return out


def _licence_tr(text):
    """'MIT licence' -> 'MIT'; the project's own icons -> 'projeye ait' (defect 15)."""
    t = str(text)
    if t == "owned by the project":
        return "projeye ait"
    return t[:-len(" licence")] if t.endswith(" licence") else t


def _short_val(v):
    import cw_report as R  # noqa: WPS433  one plain-value wording for the preview and the report (defect 15)
    s = R.plain_value(v)
    return s if len(s) <= 60 else s[:59] + "…"


def _src_tr(source, answers=None, path=None):
    """Where an option's value came from, in Turkish. A value that is in the answers counts as the designer's answer
    ('cevap') only when answers.assumptions does not list its path; else it is 'varsayım'."""
    s = str(source or "")
    if s.startswith("tone:"):
        return "tondan: %s" % TR_TONE.get(s[5:], s[5:])
    if s == "answer" and path and answers and C.is_assumed(answers, path):
        return "varsayım"
    return TR_SOURCE.get(s, s)


def _icons_src_tr(source, answers=None):
    """The icon line names the library and its style together: the whole line is an assumption when the library is;
    when only the style or the stroke width is, the line says which part."""
    if str(source or "") != "answer" or not answers:
        return _src_tr(source)
    if C.is_assumed(answers, "icons.library"):
        return "varsayım"
    parts = [w for k, w in (("icons.style", "stil"), ("icons.strokeWidth", "çizgi kalınlığı"))
             if C.is_assumed(answers, k)]
    return "cevap; %s varsayım" % " ve ".join(parts) if parts else "cevap"


def _preview_defaults(res, R):
    # Two lists that never mix (self-review item 2): what the skill chose without asking (answers.assumptions) and
    # the fields nobody decided. Neither claims that the rest came from the designer.
    out = ["## 5. Varsayımlar ve varsayılanlar", "", "### Varsayımlar", ""]
    recs = res.get("assumptions") or []
    if recs:
        out += ["Bu %d değer size sorulmadan seçildi; nedeni yanında yazıyor. Değiştirmek istediğiniz olursa "
                "söyleyin." % len(recs), ""]
        out += _tbl(["Alan", "Yol", "Değer", "Neden"], R.assumption_rows(recs))
    else:
        out.append("Kayıtlı varsayım yok.")
    out += ["", "### Ajans varsayılanları", ""]
    ds = R.shown_defaults(res["defaults"])
    if not ds:
        return out + ["Hiçbir alan ajans varsayılanıyla doldurulmadı.", ""]
    out += [R.DEFAULTS_INTRO + " Değiştirmek isterseniz söyleyin.", ""]
    rows = [(R.default_label(d["path"], res["full"]), _code(d["path"]),
             R.default_value(d["path"], d["value"], res["full"]),
             R.default_source_label(d["source"])) for d in ds]   # the report's section 8 uses the same words
    out += _tbl(["Alan", "Yol", "Değer", "Neden"], rows)
    out.append("")
    return out


def _preview_warnings(res):
    out = ["## 6. Uyarılar ve açık konular", ""]
    items = list(res["warnings"])
    for r in res["overrides"]:
        if r["status"] == "applied":
            items.append("Elle düzeltme uygulandı: %s%s → %s%s." % (
                r["token"], " (%s)" % r["mode"] if r["mode"] else "", _short_val(r["value"]),
                " (%s)" % r["note"] if r.get("note") else ""))
    if not items:
        return out + ["Uyarı yok.", ""]
    return out + ["- " + x for x in items] + [""]


def _preview_checks(res, R):
    out = ["## 7. Model kontrolleri", ""]
    chk = res["checks"]
    if not chk:
        return out + ["Kontroller çalıştırılmadı (--no-checks).", ""]
    s = chk["summary"]["byStatus"]
    # "atlandı" only when a check really was skipped; what cannot be checked yet is said in words, not as a count.
    out.append("%d kontrol: %d geçti, %d hata, %d uyarı, %d bilgi%s. Bu aşamada yalnız model denetlendi; Figma ile "
               "karşılaştırma ve CSS kontrolü kurulumdan sonra yapılır." % (
                   chk["summary"]["checks"], s["pass"], s["error"], s["warn"], s["info"],
                   ", %d atlandı" % s["skipped"] if s.get("skipped") else ""))
    rows = []
    for r in chk["checks"]:
        fs = [f for f in r["findings"] if f["severity"] in ("error", "warn")]
        if fs:   # the check by its Turkish title; the id and the English finding are in the cw_check output
            rows.append((R.check_title(r), R.TR_SEV.get(r["status"], r["status"]), len(fs), _code(fs[0]["item"]),
                         R.check_fix(r)))
    if rows:
        out += ["", "Hata ve uyarılar:", ""]
        out += _tbl(["Kontrol", "Önem", "Bulgu", "İlk bulgu", "Ne yapmalı"], rows)
    out.append("")
    return out


def _preview_counts(m):
    n = {c["role"]: len(c["variables"]) for c in m["collections"]}
    pages_doc = C.load_json(C.PAGES_FILE)
    pages = len(pages_doc["pages"])
    seps = sum(1 for p in pages_doc["pages"] if p.get("separator"))
    return ["## 8. Kurulacaklar", "",
            "- Değişkenler: Primitives %d · Theme %d (%s) · Responsive %d (Masaüstü / Tablet / Mobil) · Component %d; "
            "toplam %d." % (n["primitives"], n["theme"], " / ".join(C.collection_by_role(m, "theme")["modes"]),
                            n["responsive"], n["component"], sum(n.values())),
            "- Stiller: %d metin · %d efekt · %d grid." % (len(m["textStyles"]), len(m["effectStyles"]),
                                                         len(m["gridStyles"])),
            "- Sayfalar: ajansın %d sayfası; hepsinin kanvası %s (%d ayraç dahil). Bileşen, header, footer ve ekran "
            "çizilmez." % (pages, str(pages_doc.get("canvas", "#111111")).upper(), seps),
            "- CSS (`%s`) ve rapor (`FOUNDATION-REPORT.md`), Figma kurulumu doğrulandıktan sonra üretilir." %
            m["codegen"]["outFile"], ""]


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

def _summary(res, paths, verbose=False):
    m = res["model"]
    n = {c["role"]: len(c["variables"]) for c in m["collections"]}
    tm = C.collection_by_role(m, "theme")["modes"]
    lines = ["cw_model: %s · Primitives %d · Theme %d (%s) · Responsive %d · Component %d · %d text, %d effect, %d "
             "grid styles" % (m["project"]["name"], n["primitives"], n["theme"], "/".join(tm), n["responsive"],
                              n["component"], len(m["textStyles"]), len(m["effectStyles"]), len(m["gridStyles"]))]
    for mode, s in res["contrast"].items():
        lines.append("contrast %s %s: %d pairs, %d pass, %d large-only, %d exempt, %d below with a placement rule, "
                     "%d uncovered" % (res["full"]["contrast"]["target"], mode, s["pairs"], s["pass"], s["large"],
                                       s["exempt"], s["covered"], len(s["uncovered"])))
    if res["checks"]:
        s = res["checks"]["summary"]["byStatus"]
        lines.append("checks: %d run: %d pass, %d error, %d warn, %d info, %d skipped" % (
            res["checks"]["summary"]["checks"], s["pass"], s["error"], s["warn"], s["info"], s["skipped"]))
    if res["defaults"]:
        def one(d):
            v = d["value"]
            shown = "" if isinstance(v, (dict, list)) else "=" + json.dumps(v, ensure_ascii=False)[:24]
            why = " (%s)" % d["source"] if str(d["source"]).startswith(("tone:", "identity")) else ""
            return d["path"] + shown + why
        lines.append("defaults used (%d): %s%s" % (len(res["defaults"]), ", ".join(
            one(d) for d in res["defaults"][: (999 if verbose else 12)]),
            " …" if len(res["defaults"]) > 12 and not verbose else ""))
    recs = res.get("assumptions") or []
    if recs:
        lines.append("assumptions (%d, shown as such in the preview and the report): %s%s" % (
            len(recs), ", ".join(r["path"] for r in recs[: (999 if verbose else 14)]),
            " …" if len(recs) > 14 and not verbose else ""))
    else:
        lines.append("assumptions: none recorded. If you wrote any value without the designer deciding it "
                     "(pre-approved mode, a proposed role, a stand-in), add it to answers.json assumptions and run "
                     "again")
    for c in res["confirm"]:
        lines.append("confirm: " + c["text"] + (
            " On the designer's yes, add \"%s\" to contrast.accepted in answers.json and run again" % c["key"]
            if c.get("key") else ""))
    for d in res["decisions"]:
        lines.append("DECISION: " + (d.get("text") or d["tr"]))
    lines.append("wrote: " + ", ".join(str(p) for p in paths))
    if res["decisions"]:
        lines.append("next: show the decisions in preview.md to the designer; change answers.json and run again")
    else:
        lines.append("next: show preview.md to the designer (SKILL.md step 4)")
    text = "\n".join(lines)
    if not verbose and len(text.encode("utf-8")) > OUTPUT_LIMIT:
        text = text.encode("utf-8")[:OUTPUT_LIMIT].decode("utf-8", "ignore") + "\n… (--verbose for all)"
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="cw_model.py", description="answers.json -> model.json (msay-tokens/1), preview.md (Turkish) and "
        "report-data.json. Exit 0 written; 1 written, but a decision is needed; 2 input error, nothing written.",
        epilog="Example: cd \"$OUT\" && python3 \"$SKILL/scripts/cw_model.py\" answers.json --out model.json "
               "--preview preview.md")
    ap.add_argument("answers", help="answers.json (msay-answers/1), or 'selftest'")
    ap.add_argument("--out", help="model file (default: model.json next to the answers)")
    ap.add_argument("--preview", help="Turkish preview (default: preview.md next to --out)")
    ap.add_argument("--report", help="report sidecar for cw_report.py (default: report-data.json next to --out)")
    ap.add_argument("--probe", help="saved font probe result (default: build/font-probe.out.json next to the answers, "
                                    "when it exists)")
    ap.add_argument("--no-probe", action="store_true", help="ignore any saved font probe result")
    ap.add_argument("--context", help="JSON {type, color, layout}: extra derive() context per module")
    ap.add_argument("--no-checks", action="store_true", help="skip the cw_check model checks")
    ap.add_argument("--json", action="store_true", help="print the summary as JSON")
    ap.add_argument("--verbose", action="store_true", help="full output")
    args = ap.parse_args(argv)
    if args.answers == "selftest":
        ok, detail = selftest()
        print(("PASS " if ok else "FAIL ") + detail)
        return 0 if ok else 1
    try:
        ans_path = Path(args.answers)
        raw = C.load_json(ans_path)
        if not isinstance(raw, dict) or raw.get("format") != C.ANSWERS_FORMAT:
            raise CwError("%s is not a %s file" % (ans_path, C.ANSWERS_FORMAT))
        out = Path(args.out) if args.out else ans_path.parent / "model.json"
        preview = Path(args.preview) if args.preview else out.parent / "preview.md"
        report = Path(args.report) if args.report else out.parent / "report-data.json"
        context = C.load_json(args.context) if args.context else None
        if context is not None and not isinstance(context, dict):
            raise CwError("--context must hold a JSON object {type, color, layout}")
        probe, probe_path = None, None
        if not args.no_probe:
            probe_path = Path(args.probe) if args.probe else ans_path.parent / PROBE_DEFAULT
            if args.probe and not probe_path.exists():
                raise CwError("font probe result not found: %s" % probe_path)
            probe = _read_probe(probe_path) if probe_path.exists() else None
        res = build(raw, base_dir=ans_path.parent, context=context, probe=probe, checks=not args.no_checks)
        C.save_model(out, res["model"], validate=True, strict=True)
        preview.parent.mkdir(parents=True, exist_ok=True)
        preview.write_text(preview_markdown(res), encoding="utf-8")
        C.save_json(report, res["sidecar"])
    except CwError as e:
        print("cw_model: error: %s" % e, file=sys.stderr)
        return 2
    except OSError as e:          # defect 6: a file problem is an input error (exit 2), never "a decision" (exit 1)
        print("cw_model: error: %s: %s" % (getattr(e, "filename", None) or "file", e.strerror or e), file=sys.stderr)
        return 2
    except Exception as e:        # noqa: BLE001  an internal error must not read as exit 1 ("decide something")
        print("cw_model: internal error: %s: %s; report it as a bug in cw_model.py" % (type(e).__name__, e),
              file=sys.stderr)
        return 2
    paths = [out, preview, report]
    if args.json:
        s = {"ok": not res["decisions"], "model": str(out), "preview": str(preview), "report": str(report),
             "probe": str(probe_path) if probe is not None else None,
             "counts": {c["role"]: len(c["variables"]) for c in res["model"]["collections"]},
             "contrast": res["contrast"], "decisions": res["decisions"], "confirm": res["confirm"],
             "defaults": res["defaults"], "assumptions": res["assumptions"],
             "checks": res["checks"]["summary"] if res["checks"] else None}
        text = json.dumps(s, ensure_ascii=False, indent=1)
        print(text if args.verbose or len(text.encode("utf-8")) <= OUTPUT_LIMIT else json.dumps(
            {k: s[k] for k in ("ok", "model", "preview", "report", "counts", "checks")}, ensure_ascii=False))
    else:
        if probe is not None:
            print("font probe: %s (Figma style names)" % probe_path)
        print(_summary(res, paths, args.verbose))
    return 1 if res["decisions"] else 0


# ---------------------------------------------------------------------------------------------------------------
# Selftest (no fixtures: the claude.ai zip has no tests/ folder)
# ---------------------------------------------------------------------------------------------------------------

def _anchor_answers(**kw):
    a = {"format": C.ANSWERS_FORMAT, "project": {"name": "Selftest"},
         "brand": {"colors": [{"name": "Orange", "hex": "#FF6900", "from": "described", "role": "brand",
                               "confirmed": True}]},
         "icons": {"library": "custom", "style": "outline", "strokeWidth": 1.5},
         # Client-01's own pair: the agency default is Google Sans Flex alone, without a monospace family
         "fonts": copy.deepcopy(C.CLIENT01_FONTS),
         # Client-01's own answers; the agency defaults differ on these three since 2026-12-07
         "neutral": "pure", "actions": {"primary": "ink"}, "links": "ink"}
    a.update(kw)
    return a


def selftest():
    """(ok, detail): an anchor project (Client-01 answers) assembles into a valid model with the house counts; tone fills;
    duplicate items are refused; unowned overrides are rejected; the preview is Turkish and complete."""
    fails, n = [], [0]

    def check(cond, what):
        n[0] += 1
        if not cond:
            fails.append(what)

    try:
        res = build(_anchor_answers(), checks=False)
        m = res["model"]
        cnt = {c["role"]: len(c["variables"]) for c in m["collections"]}
        check(cnt["theme"] == 56, "Theme has %d tokens, not 56 (D12)" % cnt["theme"])
        check(len(m["textStyles"]) == 21 and len(m["effectStyles"]) == 2 and len(m["gridStyles"]) == 1,
              "style counts %d/%d/%d" % (len(m["textStyles"]), len(m["effectStyles"]), len(m["gridStyles"])))
        check(not C.validate_model(m, strict=True), "model does not validate")
        for c in m["collections"]:
            check(not C.house_order_problems(c["role"], c["variables"]), "%s not in house order" % c["name"])
        check(m["codegen"]["outFile"] == "tokens/selftest-theme.css" and m["codegen"]["darkMode"] is None,
              "codegen %s" % m["codegen"]["outFile"])
        check(m["codegen"]["smallTextFloor"] == C.HOUSE_SMALL_TEXT_FLOOR, "floor %s" % m["codegen"]["smallTextFloor"])
        check([f["family"] for f in m["fonts"]] == ["Google Sans Flex", "Google Sans Code"], "model.fonts")
        check(m["source"] == "spec" and m["meta"]["contrastTarget"] == "AA", "source or meta")
        check(not res["decisions"], "anchor project needs decisions: %s" % res["decisions"][:2])
        pv = preview_markdown(res)
        for head in ("# Selftest · Önizleme", "## 1. Renkler ve kontrast", "## 2. Tipografi",
                     "## 3. Şekil, yoğunluk, ikonlar", "## 4. Varsayımlar ve varsayılanlar", "## 7. Kurulacaklar"):
            check(head in pv, "preview lacks %r" % head)
        check("büyük harfle" in pv and "{" not in pv.split("## 4. Varsayılan", 1)[-1].split("## 5.", 1)[0],
              "preview: no uppercase notice, or JSON among the defaults")
        check("Display/XL" in pv and "rem" in pv, "preview lacks the type scale")
        # fills (interview.md 5.3, 5.4): technical -> standard weight; an unanswered neutral -> brand, whatever the
        # tone; identity paper -> auto
        a_t = _anchor_answers(direction={"tone": "technical"})
        del a_t["neutral"]
        w, full, ds = effective_answers(a_t)
        check(w["weight"] == "standard" and w["neutral"] == "brand", "technical fills %s/%s" % (w["weight"],
                                                                                               w["neutral"]))
        check(full["shape"]["corner"] == "soft" and full["density"] == "compact", "layout tone fills")
        srcs = {d["path"]: d["source"] for d in ds}
        check(srcs.get("weight") == "tone:technical" and srcs.get("density") == "tone:technical",
              "default sources %s" % srcs)
        cols = _anchor_answers()["brand"]["colors"] + [{"name": "Cream", "hex": "#FAF3E6", "from": "HEX",
                                                        "role": "paper", "confirmed": True}]
        a_e = _anchor_answers(direction={"tone": "editorial"}, brand={"colors": cols})
        del a_e["neutral"]
        w2, _, _ = effective_answers(a_e)
        check(w2["neutral"] == "auto", "paper -> neutral %s" % w2["neutral"])
        w3, _, _ = effective_answers(_anchor_answers(weight="bolder", neutral="pure",
                                                     direction={"tone": "technical"}))
        check(w3["weight"] == "bolder" and w3["neutral"] == "pure", "answered fields must win")
        # duplicates are refused
        try:
            assemble({"type": res["parts"]["type"], "color": res["parts"]["color"],
                      "layout": res["parts"]["layout"], "again": {"variables": {
                          "primitives": res["parts"]["color"]["variables"]["primitives"][:1]}}}, _anchor_answers())
            check(False, "a duplicate variable was accepted")
        except CwError as e:
            check("two parts" in str(e), "duplicate message: %s" % e)
        # overrides: one per module plus one nobody owns
        ov = [{"token": "Component:control/height/lg", "value": {"alias": "Primitives:spacing/56"}},
              {"token": "Responsive:font-size/body/md", "mode": "Mobile", "value": 15},
              {"token": "Theme:text/secondary", "value": {"alias": "Primitives:color/neutral/700"}},
              {"token": "Responsive:layout/hero-height", "value": 640}]
        r2 = build(_anchor_answers(overrides=ov), checks=False)
        st = [(x["module"], x["status"]) for x in r2["overrides"]]
        check(st[:3] == [("layout", "applied"), ("type", "applied"), ("color", "applied")],
              "override statuses %s" % st)
        check(st[3] == (None, "rejected") or st[3][1] == "rejected", "unowned override %s" % (st[3],))
        check(any(d["kind"] == "override" for d in r2["decisions"]), "a rejected override must need a decision")
        lg = C.find_var(r2["model"], "Component:control/height/lg")
        check(lg and lg["values"]["Value"] == {"alias": "Primitives:spacing/56"}, "layout override not in the model")
        check(tr_warning("listed but used by no role: X").startswith("Listede"), "tr_warning")
        import cw_report as R  # noqa: WPS433
        check(TR_TONE == R.TR_TONE, "TR_TONE differs from cw_report.TR_TONE")
        check(TR_DENSITY == R.TR_DENSITY, "TR_DENSITY differs from cw_report.TR_DENSITY")
        margin = next((d for d in res["defaults"] if d["path"] == "layout.pageMargin"), None)
        check(margin and margin["source"] == "density:" + res["full"]["density"] and margin["value"] ==
              res["parts"]["layout"]["report"]["options"]["pageMargin"]["values"],
              "the page margin default is not the density's margin: %s" % (margin,))
        side = res["sidecar"]
        check(set(side["warningsTr"]) == {"type", "layout"} and side["defaults"] == res["defaults"],
              "sidecar warningsTr/defaults")
        for mode, sm in res["contrast"].items():      # the numbers of the preview's contrast line add up
            check(sm["pass"] + sm["exempt"] + sm["fail"] + sm["large"] == sm["pairs"] and
                  contrast_line(mode, sm) in pv, "the contrast line of %s" % mode)
        crep = res["parts"]["color"]["report"]
        rows = placement_rows(crep, res["full"])
        check(len(rows) == len({(p["token"], p["surface"], p["resolution"]) for p in crep.get("placements") or []})
              and len({r[:2] + r[3:] for r in rows}) == len(rows), "one placement row per token, surface and rule")
        check(not [ln for ln in pv.splitlines() if C.internal_codes(ln)], "an internal code in the preview")
    except Exception as e:  # noqa: BLE001  the selftest reports, never crashes the runner
        fails.append("raised %s: %s" % (type(e).__name__, e))
    return (not fails, "%d checks%s" % (n[0], ": " + "; ".join(fails[:6]) if fails else ""))


if __name__ == "__main__":
    sys.exit(main())
