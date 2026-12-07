#!/usr/bin/env python3
"""msay-design: FOUNDATION-REPORT.md, the designer's report, in Turkish (D2).

The report is written from data, never by hand:
  - the model (and the Figma-confirmed model when given: counts, tables and checks then come from it);
  - answers.json (identity colours and their provenance, fonts, icons, the assumptions, the defaults used);
  - an optional report sidecar holding the derivation modules' report data (shape below);
  - the check results (cw_check.run_checks in process, or a cw_check --out JSON file);
  - the generator (cw_tailwind.generate in memory: self-check counts and the CSS values of Component tokens).

Sections: 1 project summary · 2 what was built · 3 colours with provenance · 4 contrast per Theme mode and the
placement rules · 5 type scale · 6 spacing, radius, grid and scaling · 7 the Tailwind file · 8 assumptions and
defaults · 9 stand-ins and licences · 10 open items · 11 next steps · appendix: the internal codes.

No internal code (D7, UD-3, K-01 …) appears in sections 1 to 11: a rule is named in words and a check by its Turkish
title. The appendix lists the agency decisions by number and every check by id, with its first finding as the tool
printed it (English).

The hand-off message (handoff.md, references/interview.md 11) is written from the same data: what was built, the
decisions, the assumptions, the open items and the files, in at most 25 lines of text. It points to the report for
the placement rules (section 4), the type scale (5) and the class names (7).

Section 8 never says that every value came from the designer: 8.1 lists answers.assumptions (what the skill wrote
without asking), 8.2 the fields nobody decided, and with nothing to list each says only what the files show.

Sidecar (every key optional; the same keys are also read from model.meta.report, the file wins):
  {"format": "msay-report-data/1",
   "parts": {"color": {...}, "type": {...}, "layout": {...}},   # each module's derive()["report"], verbatim
   "defaultsUsed": ["density", ...],                             # dotted answer paths that took a default
   "openItems": ["Turkish text"], "notes": ["Turkish text"],
   "defaults": [{"path", "value", "source"}],                    # cw_model: the value used and why (section 8.2)
   "assumptions": [{"path", "value", "reason", "label", "valueTr"}],   # cw_model: answers.assumptions with the
                                                                 # Turkish label and value (section 8.1)
   "warningsTr": {"type": [...], "layout": [...]}}               # cw_model: the module warnings in Turkish
  Used from the parts: color.identity (identity colour -> primitive), color.warningItems[].tr, type.notesTr,
  type.standIns, type.warnings, layout.a11y.linesTr, layout.pageContainer, layout.warnings, every defaultsUsed.

CLI:
  cw_report.py MODEL [FIGMA_MODEL] [--answers F] [--sidecar F] [--checks F] [--css F] [--out F] [--date YYYY-MM-DD]
  Found next to MODEL when not given: answers.json, report-data.json, and the codegen outFile with its .meta.json.
  [--handoff F | --no-handoff]
  Writes the report and, next to it, handoff.md. Prints one summary line; exit 0 written, 1 written but a check
  reports an error (listed in section 10), 2 input error. --selftest runs the module selftest.

Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cw_common as C  # noqa: E402
import cw_check as K  # noqa: E402

REPORT_NAME = "FOUNDATION-REPORT.md"
SIDECAR_NAME = "report-data.json"
SIDECAR_FORMAT = "msay-report-data/1"
CHECKS_FORMAT = "msay-checks/1"

SECTION_TITLES = ["## 1. Proje özeti", "## 2. Neler kuruldu", "## 3. Renkler", "## 4. Kontrast",
                  "## 5. Tip ölçeği", "## 6. Boşluk, köşe, grid ve ölçekleme", "## 7. Tailwind dosyası",
                  "## 8. Varsayımlar ve varsayılanlar", "## 9. Yedek fontlar ve lisans notları", "## 10. Açık konular",
                  "## 11. Sonraki adımlar"]

# Turkish titles and fixes for the check catalogue (the catalogue itself is English: references/checks.md).
TR_CHECK = {
    "K-02": "Model bütünlüğü", "CW-D18": "Model kaynağı", "K-01": "Gidiş-dönüş: spec ve Figma",
    "K-03": "Ad = değer", "K-15": "WEB kod sözdizimi ve CSS adları", "TW-F": "Utility çakışmaları",
    "FIG-L1": "Grup bütünlüğü", "K-14": "Ajans sırası", "FIG-L2": "Token türüne göre kapsamlar",
    "CW-D31": "Yayınlanan değişkenler", "COL-1": "Theme tek bir Primitives rengine bağlı",
    "T-C04": "Takma ad disiplini", "COL-2": "Her primitive kullanılıyor", "K-10": "Açıklama temizliği",
    "K-07": "Açıklama şablonları", "K-06": "Değer ifadeleri", "K-09": "Primitive ipucu kuralı",
    "K-11": "Anılan adlar mevcut", "TW-E": "Tailwind ipuçları", "TW-E2": "Span, grid ve stil ipucu mantığı",
    "K-04": "Boşluk ölçeği ve merdiveni", "K-24": "Grid hesabı", "LAY-13": "Statik grid kopyaları",
    "TW-M": "Bantlar ve kök iddiaları", "T-C01": "Tip rolleri ve stiller tam", "T-C02": "Metin stili bağları",
    "T-C03": "Metin stili değerleri", "T-C05": "Satır yükseklikleri ve boyut sırası", "T-C06": "Harf aralığı",
    "TW-N": "Küçük metin tabanı yazılı", "T-C13": "Ekrandaki boyut sırası", "K-30": "Optik boyut",
    "K-29": "Font kayıtları, yedekler ve lisanslar", "COL-10": "Kontrast matrisi",
    "K-19": "Oran iddiaları", "COL-11": "Büyük metin eşiği", "COL-12": "Marka yüzeyi ve eş renk durumları",
    "COL-13": "Mutlak iddialar", "COL-14": "Tek yönlü durumlar", "COL-20": "Efekt stilleri",
    "TW-A": "Üretici self-check", "TW-B": "Üretici sorunları", "TW-C": "Diskteki CSS taze üretimle aynı",
}
TR_FIX = {
    "K-02": "Adı geçen öğeyi modelde düzeltin ya da cw_model.py'yi yeniden çalıştırın; model doğrulanmadan başka hiçbir "
            "sonuca güvenilmez.",
    "CW-D18": "Figma'da kurun, cw_figma.py verify ve compare çalıştırın, sonra figma-model.json'u kontrol edin.",
    "K-01": "Başarısız kurulum parçasını yeniden çalıştırıp tekrar doğrulayın; Figma'da elle yaptığınız düzenlemeleri "
            "--sync ile spec'e geri kopyalayın.",
    "K-03": "Primitive'i değerine göre yeniden adlandırın ya da değeri düzeltin; adlı adımlar ajans değerlerini korur.",
    "K-15": "WEB kod sözdizimini cw_common.web_syntax(role, name) ile verin: ham primitive'ler CSS değerini, diğer bütün "
            "token'lar var(--ad) taşır.",
    "TW-F": "İki token'dan birini yeniden adlandırın; her utility anahtarı baktığı namespace'lerde tek olmalı.",
    "FIG-L1": "Değişkenleri planlanan sırayla oluşturun (Plugin API sıralayamaz); Figma'da bölünmüş grubu değişkenler "
              "panelinde sürükleyerek birleştirin.",
    "K-14": "Oluşturmadan önce tam sıralı listeyi planlayın (cw_common.house_sort); Figma'da sürükleyerek sıralayın.",
    "FIG-L2": "Tam olarak ajans kapsamlarını verin: gerçek bağları karşılayan en dar küme; yalnız referans olan token'lar "
              "[] alır.",
    "CW-D31": "hiddenFromPublishing değerini false yapın; primitive'leri seçicilerden scopes [] ile uzak tutun.",
    "COL-1": "Theme token'ını her modda bir Primitives rengine bağlayın; renkler yalnız Primitives ve Theme'de durur.",
    "T-C04": "Rol token'ını kendi grubundan bir primitive'e bağlayın (font-size/*, line-height/*, spacing/* …); "
             "Component token'ı ham sayı taşımaz.",
    "COL-2": "Kullanılmayan primitive'i silin ya da ona ihtiyaç duyan rol token'ını ona bağlayın.",
    "K-10": "Açıklamayı baştan yazın (yamamayın): `< > & \" '` karakterleri yok, İngiliz yazımı, Tailwind ipucu en sonda "
            "ve noktasız, kontrast oranlarında bir ondalık.",
    "K-07": "Açıklamayı ajans şablonundan yeniden üretin (cw_common.FRAGMENTS, per_mode_text, used_by); değeri elle "
            "yazmayın.",
    "K-06": "İfadeyi token değerlerinden yeniden yazın: önce px, sonra tam rem (px ÷ 16), modlar Desktop · Tablet · "
            "Mobile sırasıyla; kontrast oranları renklerden ölçülen değerle. Figma'dan sonra cw_figma.py refresh bunu "
            "yapar.",
    "K-09": "Primitive açıklamaları rol ya da Component token'larını gösterir; ipucunu yalnız breakpoint/* taşır "
            "('<ad>: varyant').",
    "K-11": "Eski adı bugün var olan token ile değiştirin ya da eksik token'ı oluşturun.",
    "TW-E": "İpucunu token'ın kendi değişkeniyle ve kapsamlarının izin verdiği utility ailesiyle yazın; border-, "
            "outline-, ring- ve decoration- genişliklerinde length: kullanın.",
    "TW-E2": "span_hint(n) kullanın: sayısal col-span sınıfı yalnız en az n kolonu olan bantta; metin stillerinde "
             "'font-<rol> text-<rol>-<boyut>', Display ve Overline'da ayrıca uppercase.",
    "K-04": "Yalnız 15 boşluk değerini kullanın; padding/N ve gap/N Desktop ve Tablet'te N kalır, Mobile'da 20'den "
            "itibaren bir adım iner.",
    "K-24": "Grid'i yeniden hesaplayın: içerik = referans − 2 × kenar; kolon = (içerik − (kolon sayısı − 1) × oluk) ÷ "
            "kolon sayısı; n kolonluk alan n × kolon + (n − 1) × oluk, içerikle sınırlı.",
    "LAY-13": "Statik kopyaları silin (yalnız Grid/Responsive kurulur) ya da her modda grid/* değerlerine eşit tutun.",
    "TW-M": "Ajans bantlarını koruyun (referans genişlikler, aralıklar, breakpoint'ler, güvenli yükseklikler) ve her kök "
            "iddiasını clamp(min, 100vw, max) ÷ (referans ÷ 16) formülünden yeniden yazın.",
    "T-C01": "Her rolün aile ve ağırlık token'ı, ajans stillerinin (mono fontla 21, mono font yoksa 19) her birinin boyut "
             "ve satır yüksekliği token'ı ve metin stili olmalı.",
    "T-C02": "Tam olarak font-family/<rol>, font-weight/<rol>, font-size/<rol>/<boyut> ve line-height/<rol>/<boyut> "
             "bağlayın.",
    "T-C03": "Stilin sabit değerlerini token'larının Desktop değerlerine eşitleyin; harf aralığı bir tracking "
             "primitive'ine eşit PERCENT, UPPER yalnız Display ve Overline'da.",
    "T-C05": "Satır yüksekliklerini 4px ızgarasında tutun; bir rolde XL'den XS'e boyut ve satır yüksekliği büyümesin.",
    "T-C06": "Her stile bir tracking primitive'ine eşit harf aralığı verin; her adımın açıklaması onu kullanan stilleri "
             "tam olarak listelesin.",
    "TW-N": "codegen.smallTextFloor'u ayarlayın ve taban cümlesini yalnız uygulandığı yerlere yazın: 'In code it never "
            "renders below 11px: max(<rem>, 11px).'",
    "T-C13": "Küçük metin tabanını 16px altındaki her boyuta uygulayın (codegen smallTextFloor {belowPx: 16, "
             "floorPx: 11}). Tabanın altında bir boyut istiyorsanız o boyutu tabana çekin ya da tabanı answers "
             "layout.smallTextFloor ile en çok 10px'e indirin.",
    "K-30": "codegen.base.fontOpticalSizing değerini none yapın; kod Figma'daki optik boyutu göstersin.",
    "K-29": "Figma'da olmayan her aileye bir yedek (stand-in) kaydedin: Figma değeri yedek, css.family gerçek aile; "
            "web lisansını yayından önce kontrol edin.",
    "COL-10": "Daha koyu ya da açık bir primitive adımı seçin ya da kuralı açıklamaya yazın: yalnız büyük metin kuralı "
              "yüzeylerini, yerleşim kuralı kaçınılacak yüzeyi adlandırır.",
    "K-19": "Oranı renklerden yeniden yazın (bir ondalık, karar yuvarlanmamış orandan); sayfa beyaz değilse 'on "
            "surface/page' yazın.",
    "COL-11": "Eşiği tip ölçeğinden ve en dar banttan yeniden yazın: render'da 24px'te kalan en küçük boyut ve bunu "
              "koruyan masaüstü yüksekliği.",
    "COL-12": "Ajans kuralını açıklamalara yazın ('no focusable content on surface/brand', 'brand sections use "
              "selection:bg-inverse selection:text-inverse', 'ghost buttons sit on page, subtle or raised surfaces, "
              "not muted') ya da renkleri değiştirin.",
    "COL-13": "İddiayı geçerli olduğu yüzeylere daraltın ya da rengi değiştirin.",
    "COL-14": "Durum adımlarını tek yönde sıralayın: varsayılan, hover, pressed her biri varsayılan renkten daha uzak; "
              "hover kenarlığı varsayılandakinden daha görünür.",
    "COL-20": "Yalnız drop shadow, adı Shadow/<ANAHTAR>; her katmanın rengi color/black-alpha/10'a bağlı, geometri "
              "açıklamada yazılı.",
    "TW-A": "Uyuşmazlığın adını verdiği token'ı düzeltin: CSS her bant ve modda Figma değerini vermeli.",
    "TW-B": "Üreticinin listelediği her sorunu düzeltin; CSS yalnız liste boşken yazılır.",
    "TW-C": "figma-model.json'dan cw_tailwind.py ile yeniden üretin; tema CSS'ini elle düzenlemeyin.",
}
TR_SEV = {"error": "hata", "warn": "uyarı", "info": "bilgi"}
TR_KIND = {"text": "metin", "nontext": "metin dışı", "exempt-disabled": "muaf (devre dışı)",
           "exempt-decorative": "muaf (dekoratif)"}
TR_FROM = {"HEX": "HEX (birebir)", "RGB": "RGB (birebir)", "CMYK": "CMYK (yaklaşık, basit dönüşüm)",
           "Pantone": "Pantone (yaklaşık)", "described": "tarif (en yakın Tailwind rengi)",
           "picked": "siteden seçildi"}
TR_ROLE = {"brand": "marka", "accent": "ikincil vurgu rengi", "paper": "kâğıt (sayfa)", "ink": "mürekkep (metin)",
           "print-only": "yalnız baskı"}
TR_TONE = {"minimal": "Minimal", "editorial": "Editoryal", "technical": "Teknik", "warm": "Sıcak",
           "playful": "Eğlenceli"}                                  # the same words as cw_model.TR_TONE
TR_DENSITY = {"balanced": "Dengeli", "airy": "Ferah", "compact": "Yoğun"}   # the same words as cw_model.TR_DENSITY
TR_SOURCE = {"spec": "spec (cevaplardan türetildi; Figma'da henüz doğrulanmadı, bu yüzden CSS üretilemez)",
             "figma": "figma (Figma'nın tam dökümünden okundu)",
             "figma-verified": "figma-verified (her öğe Figma ile karşılaştırıldı)"}
TR_DEFAULTS = {
    "format": "Cevap dosyası biçimi", "project": "Proje bilgileri", "project.name": "Proje adı",
    "project.slug": "Proje kısa adı", "project.figma": "Figma dosyası",
    "project.figma.mode": "Figma dosyası (yeni ya da var olan)", "project.figma.fileKey": "Figma dosya anahtarı",
    "project.figma.planKey": "Figma planı", "project.figma.fileName": "Figma dosya adı",
    "fonts": "Fontlar", "fonts.families": "Font aileleri", "fonts.roles": "Rollerin fontları",
    "fonts.roles.*": "Rollerin fontları",
    "fonts.roles.display": "Display rolünün fontu", "fonts.roles.heading": "Heading rolünün fontu",
    "fonts.roles.body": "Body rolünün fontu", "fonts.roles.label": "Label rolünün fontu",
    "fonts.roles.overline": "Overline rolünün fontu", "fonts.roles.mono": "Mono rolünün fontu",
    "brand": "Kurumsal kimlik", "brand.document": "Kurumsal kimlik belgesi", "brand.colors": "Kimlik renkleri",
    "brand.accentShare": "Marka renginin payı", "neutral": "Nötr skala",
    "actions": "Buton renkleri", "actions.primary": "Birincil buton rengi", "links": "Link rengi",
    "direction": "Yön soruları", "direction.tone": "Ton", "direction.references": "Referans siteler",
    "direction.keywords": "Anahtar kelimeler", "shape": "Biçim", "shape.corner": "Köşe karakteri",
    "shape.control": "Kontrol biçimi", "density": "Yoğunluk", "weight": "Ağırlık",
    "icons": "İkon kütüphanesi ve stili", "icons.library": "İkon kütüphanesi", "icons.style": "İkon stili",
    "icons.strokeWidth": "İkon çizgi kalınlığı", "theme": "Tema", "theme.dark": "Koyu mod",
    "contrast": "Kontrast", "contrast.target": "Kontrast hedefi",
    "contrast.accepted": "Kabul edilen yerleşim kuralı", "status": "Durum renkleri",
    "status.set": "Durum renkleri", "layout": "Yerleşim",
    "layout.referenceWidths": "Referans genişlikler", "layout.pageMargin": "Sayfa kenar boşlukları",
    "deferred": "Ertelenen konular", "overrides": "Elle düzeltmeler",
}
TR_FAMILY_KEY = {"class": "font sınıfı", "source": "kaynak", "availableInFigma": "Figma'da var mı",
                 "webLicense": "web lisansı", "standIn": "yedek font", "weights": "ağırlıklar"}
TR_COLOUR_KEY = {"role": "rol", "hex": "ekran değeri", "name": "ad", "nameEn": "İngilizce ad", "from": "kaynak",
                 "original": "özgün değer", "exact": "birebir korunur"}
TR_REFERENCE_KEY = {"signals": "site izlenimi", "url": "adres"}
_FAMILY_PATH = re.compile(r"^fonts\.families\[(\d+)\]\.(\w+)$")
_COLOUR_PATH = re.compile(r"^brand\.colors\[(\d+)\](?:\.(\w+))?$")
_REFERENCE_PATH = re.compile(r"^direction\.references\[(\d+)\](?:\.(.+))?$")
ICON_LICENCES = {"lucide": ("Lucide", "lucide-react", "ISC"), "heroicons": ("Heroicons", "@heroicons/react", "MIT"),
                 "phosphor": ("Phosphor", "@phosphor-icons/react", "MIT"),
                 "tabler": ("Tabler Icons", "@tabler/icons-react", "MIT"),
                 "material": ("Material Symbols", "material-symbols", "Apache-2.0")}
D13_NOTE = "Genel bileşen çekirdeği: kontrol, ikon, kart, medya, odak halkası, ayırıcı, link, alan."


# ---------------------------------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------------------------------

def _tbl(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "\\|").replace("\n", " ") for x in r) + " |")
    return out


def _px(x):
    return "—" if x is None else C.fmt(x) + "px"


def _rem(x):
    return "—" if x is None else C.desc_rem(x)


def _pxrem(x):
    return "—" if x is None else "%s · %s" % (_px(x), _rem(x))


def _code(s):
    return "`%s`" % s


def _item(d, item):
    """A finding's item as the report prints it. A file is named by its place in the output folder, never by its
    absolute path on the designer's machine: the report goes on to the developer."""
    s = str(item)
    if not (s.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:[\\/]", s)):
        return s
    name = re.split(r"[\\/]", s)[-1]
    for known in (d.out_file, d.out_file + ".meta.json"):
        if known.split("/")[-1] == name:
            return known
    return name


def _load_optional(path):
    p = Path(path) if path else None
    return C.load_json(p) if p and p.exists() else None


def _style_hint(style):
    """The classes a text style's description gives after 'Tailwind: ' (the sentence ends at '. ')."""
    m = re.search(r"Tailwind: (.+?)\.(?:\s|$)", (style or {}).get("description") or "")
    return m.group(1).strip() if m else None


def _css_values(css):
    """{--name: first declared value} from the generated CSS."""
    out = {}
    for name, val in re.findall(r"(?m)^\s*(--[a-z0-9-]+)\s*:\s*([^;]+);", css or ""):
        out.setdefault(name, val.strip())
    return out


_D30_BELOW = re.compile(r"^(\S+) renders ([\d.]+)px, below ([\d.]+)px$")
_D30_ORDER = re.compile(r"^(\S+) \(([\d.]+)px\) renders ([\d.]+)px, larger than (\S+) \(([\d.]+)px\) at ([\d.]+)px$")


def _d30_tr(detail):
    """cw_check.d30_violations detail (English) -> Turkish."""
    m = _D30_BELOW.match(detail)
    if m:
        return "%s %spx görünüyor, %spx tabanının altında" % m.groups()
    m = _D30_ORDER.match(detail)
    if m:
        return "%s (%spx) %spx görünüyor; daha büyük %s (%spx) ise %spx" % m.groups()
    return detail


# ---------------------------------------------------------------------------------------------------------------
# Data gathering
# ---------------------------------------------------------------------------------------------------------------

class Data:
    def __init__(self, spec, built=None, answers=None, sidecar=None, checks=None, date=None, css_path=None,
                 meta_path=None):
        self.spec = spec
        self.model = built if built is not None else spec
        self.answers, self.defaults_used = C.apply_defaults(answers) if answers else (None, [])
        sc = dict(((spec.get("meta") or {}).get("report")) or {})
        sc.update(sidecar or {})
        self.sidecar = sc
        self.parts = {k: v for k, v in (sc.get("parts") or {}).items() if isinstance(v, dict)}
        self.checks = checks or K.run_checks(self.model, answers=answers, spec=spec if built is not None else None,
                                             css_path=css_path, meta_path=meta_path)
        self.ctx = K.Ctx(self.model, answers=answers)
        self.date = date or datetime.date.today().isoformat()
        proj = self.model.get("project") or {}
        self.name, self.slug = proj.get("name") or "?", proj.get("slug") or "?"
        self.out_file = (self.model.get("codegen") or {}).get("outFile") or "tokens/%s-theme.css" % self.slug
        try:
            import cw_tailwind as T
            self.gen = T.generate(json.loads(json.dumps(self.model)), allow_unverified=True)
        except Exception as e:                                   # the report still writes; TW-A/TW-B list the cause
            self.gen = {"error": "%s: %s" % (type(e).__name__, e)}
        self.css = _css_values(self.gen.get("css"))
        self.lt = K.large_text_threshold(self.ctx) if self.ctx.ok else None

    def part(self, name):
        return self.parts.get(name) or {}

    def finding_rows(self, levels=("error", "warn")):
        rows = []
        for r in self.checks.get("checks", []):
            fs = [f for f in r.get("findings", []) if f["severity"] in levels and not f.get("accepted")]
            if fs:
                rows.append((r, fs))
        return rows

    def accepted(self):
        return [(r, f) for r in self.checks.get("checks", []) for f in r.get("findings", []) if f.get("accepted")]

    def identity(self):
        return list(((self.answers or {}).get("brand") or {}).get("colors") or [])

    def hint(self, coll, name):
        v = self.ctx.var(coll, name)
        return K.hint_of((v or {}).get("description")) if v else None


# ---------------------------------------------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------------------------------------------

def sec_summary(d):
    m, s = d.model, d.checks["summary"]
    st = s["byStatus"]
    fig = ((d.answers or {}).get("project") or {}).get("figma") or {}
    rows = [
        ("Proje", "%s (%s)" % (d.name, _code(d.slug))),
        # an existing file's name is shown only when the designer or the link gave it: Figma does not return it
        ("Figma dosyası", fig.get("fileName")
         or ("var olan dosya (adı kaydedilmedi)" if fig.get("mode") == "existing" else "—")),
        ("Figma dosya anahtarı", fig.get("fileKey") or (m.get("project") or {}).get("figmaFileKey") or "—"),
        ("Model kaynağı", TR_SOURCE.get(m.get("source"), m.get("source"))),
        ("Theme modları", " · ".join(d.ctx.theme_modes) if d.ctx.ok else "—"),
        ("Kontrast hedefi", "%s (WCAG 2.2)" % d.checks.get("target", "AA")),
        ("Kontroller", "%d kontrol: %d geçti, %d hata, %d uyarı, %d bilgi%s" % (
            s["checks"], st["pass"], st["error"], st["warn"], st["info"],
            (", %d atlandı" % st["skipped"]) if st.get("skipped") else "")),
        ("Tailwind dosyası", _code(d.out_file)),
        ("Üretici", (m.get("project") or {}).get("generator") or C.GENERATOR),
        ("Tarih", d.date),
    ]
    rt = d.checks.get("roundTrip")
    if rt is not None:
        rows.insert(4, ("Gidiş-dönüş (spec ↔ Figma)", "fark yok" if not rt else "%d fark (10. bölüm)" % len(rt)))
    lines = ["## 1. Proje özeti", ""] + _tbl(["Konu", "Durum"], rows)
    if st["error"]:
        lines += ["", "**Dikkat:** %d kontrol hata veriyor; ayrıntılar 10. bölümde. Hatalar kapanmadan CSS teslim "
                      "edilmemeli." % st["error"]]
    # Defect 16: what the designer must do, first; the details stay in section 10.
    items = open_items(d)
    lines += ["", "**Sizden beklenenler (%d)**%s" % (len(items), "" if items else ": yok."), ""]
    lines += [_cut(x, 240) for x in items]      # the whole text is in section 10; never cut inside a word
    return lines


def sec_built(d):
    m = d.model
    notes = {"primitives": "Ham değerler; seçicilerde görünmez (scopes boş), rol token'ları bunlara bağlanır.",
             "theme": "Rol renkleri; her biri her modda bir Primitives rengine bağlı.",
             "responsive": "Bant başına değerler: ölçek, grid, boşluk, tip rolleri.",
             "component": D13_NOTE}
    rows, total = [], 0
    for c in m["collections"]:
        n = len(c["variables"])
        total += n
        rows.append((c["name"], " · ".join(c["modes"]), n, notes.get(c["role"], "")))
    rows.append(("**Toplam**", "", total, ""))
    lines = ["## 2. Neler kuruldu", "", "### 2.1 Değişkenler", ""]
    lines += _tbl(["Koleksiyon", "Modlar", "Değişken", "Not"], rows)
    ts, es, gs = m.get("textStyles", []), m.get("effectStyles", []), m.get("gridStyles", [])
    per_role = {}
    for s in ts:
        role = s["name"].split("/")[0]
        per_role[role] = per_role.get(role, 0) + 1
    lines += ["", "### 2.2 Stiller", "",
              "- Metin stilleri: %d (%s)." % (len(ts), ", ".join("%s %d" % kv for kv in per_role.items()) or "—"),
              "- Efekt stilleri: %d (%s)." % (len(es), ", ".join(e["name"] for e in es) or "—"),
              "- Grid stilleri: %d (%s)." % (len(gs), ", ".join(g["name"] for g in gs) or "—")]
    try:
        pages_doc = C.load_json(C.PAGES_FILE)
        pages = pages_doc["pages"]
        seps = sum(1 for p in pages if p.get("separator"))
        # The build colours all the house pages and compare reads all of them, the --- dividers included.
        lines += ["", "### 2.3 Sayfalar", "",
                  "%d sayfa, bu sırayla; hepsinin kanvası %s (%d ayraç dahil):"
                  % (len(pages), str(pages_doc.get("canvas", "#111111")).upper(), seps), "",
                  " · ".join(p["name"] for p in pages)]
    except (C.CwError, OSError, KeyError, TypeError):
        pass
    lines += ["", "Header, footer ve bileşenler kurulmadı; onları siz tasarlayacaksınız. Overview sayfası boş kaldı: "
                  "bu sürümde dokümantasyon panosu kurulmuyor, ayrıntılar değişken açıklamalarında."]
    return lines


def _identity_primitive(d, c):
    for row in d.part("color").get("identity") or []:
        if row.get("name") == c.get("name") and (row.get("hex") or "").upper() == (c.get("hex") or "").upper():
            return row.get("primitive")
    if not c.get("hex") or c.get("role") == "print-only":
        return None
    for v in d.ctx.vars("primitives"):
        val = v["values"].get("Value")
        if K._is_rgba(val) and val.get("a", 1) == 1 and C.rgba_to_hex(val) == c["hex"].upper():
            return v["name"]
    return None


def _provenance(name, ident_prims):
    p = name.split("/")
    if name in ("color/white", "color/black", "color/transparent"):
        return "temel renk"
    if len(p) == 3 and p[1].endswith("-alpha"):
        return "alfa, ajans sabiti"
    if name in ident_prims:
        c = ident_prims[name]
        return "kimlik: %s, %s" % (c.get("name") or c.get("hex"), TR_FROM.get(c.get("from"), c.get("from") or "?"))
    if len(p) == 2 and p[1] in ("paper", "ink"):
        return "kimlik: %s" % TR_ROLE[p[1]]
    if len(p) == 3 and p[1] == "neutral":
        return "nötr skala"
    if len(p) == 3:
        for prim, c in ident_prims.items():
            if prim.split("/")[1:2] == [p[1]]:
                return "%s skalası" % (c.get("name") or TR_ROLE.get(c.get("role"), "marka"))
        if p[1] in ("red", "green", "amber", "sky", "emerald", "yellow", "blue"):
            return "durum rengi, Tailwind v4 %s" % p[1]
    return "türetildi"


def sec_colours(d):
    lines = ["## 3. Renkler", ""]
    ident = d.identity()
    ident_prims = {}
    n = 1
    if ident:
        lines += ["### 3.%d Kurumsal kimlik renkleri" % n, "",
                  "HEX ve RGB ile verilen kimlik renkleri birebir kullanılır; CMYK ve Pantone değerleri yaklaşık "
                  "olarak işaretlenir, tarif edilen ya da siteden seçilen renkler en yakın Tailwind rengine "
                  "yuvarlanır. Yalnız baskıda kullanılan bir rengin ekran değeri yoktur.", ""]
        n += 1
        rows = []
        for c in ident:
            prim = _identity_primitive(d, c)
            if prim:
                ident_prims.setdefault(prim, c)
            if c.get("role") == "print-only":
                note = "Yalnız baskı; ekranda kullanılmıyor."
            elif c.get("from") == "CMYK":
                note = "Yaklaşık: resmi ekran değerini (HEX/RGB) marka sahibinden isteyin."
            elif c.get("from") == "Pantone" and not c.get("confirmed"):
                note = "Yaklaşık: önerilen hex onay bekliyor."
            elif c.get("from") == "Pantone":
                note = "Yaklaşık; onayınızla kullanılıyor."
            elif c.get("exact") is False:
                note = "Birebir değil: en yakın Tailwind rengi kullanıldı."
            else:
                note = "—"
            # A HEX or RGB colour written without its original text was given as the hex itself (D20).
            orig = c.get("original") or (c.get("hex") if c.get("from") in ("HEX", "RGB") else None)
            # Without a screen value nothing was converted, so the source is named plainly (a print-only colour).
            src = TR_FROM.get(c.get("from"), c.get("from") or "—") if c.get("hex") else (c.get("from") or "—")
            rows.append((c.get("name") or "—", TR_ROLE.get(c.get("role"), c.get("role") or "—"), src, orig or "—",
                         c.get("hex") or "—", _code(prim) if prim else "—", note))
        lines += _tbl(["Renk", "Rol", "Kaynak", "Belgedeki değer", "Ekran (hex)", "Primitive", "Not"], rows)
        lines.append("")
    users = K._theme_users(d.ctx)
    lines += ["### 3.%d Primitive renkler" % n, ""]
    rows = []
    for v in d.ctx.vars("primitives"):
        val = v["values"].get("Value")
        if not v["name"].startswith("color/") or not K._is_rgba(val):
            continue
        u = users.get(v["name"], [])
        rows.append((_code(v["name"]), K.hexa(val), _provenance(v["name"], ident_prims),
                     (", ".join(u[:6]) + (" +%d" % (len(u) - 6) if len(u) > 6 else "")) or "—"))
    lines += _tbl(["Primitive", "Hex", "Köken", "Kullanan Theme token'ları"], rows)
    lines += ["", "Kullanılmayan skala adımları kurulmadı; her Theme rengi her modda tek bir "
                  "primitive'e bağlı."]
    return lines


def sec_contrast(d):
    ctx = d.ctx
    lt, th = d.lt, K.TARGETS[d.checks.get("target", "AA")]
    intro = ("Oranlar WCAG 2.2 formülüyle canlı değerlerden hesaplandı; tabloda iki ondalık var, karar yuvarlanmamış "
             "orandan verilir. Eşikler: metin %s:1, büyük metin %s:1, metin dışı (ikon, alan kenarı, durum "
             "kenarlığı, odak halkası) 3:1. Yarı saydam renkler önce zemine karıştırılır." % (
                 C.fmt(th["text"]), C.fmt(th["large"])))
    if lt and lt.get("sizePx"):
        intro += (" Büyük metin Figma'da %spx ve üstü: kök en dar bantta %%%s'e küçülebilir (24 ÷ %s = %s; ölçekte "
                  "bunun üstündeki ilk boyut %spx)" % (C.fmt(lt["sizePx"]), C.fmt(lt["factor"] * 100, 1),
                                                       C.fmt(lt["factor"], 4), C.fmt(lt["exactPx"], 2),
                                                       C.fmt(lt["sizePx"])))
        intro += ("; masaüstünde pencere en az %dpx yüksekken geçerli." % lt["minHeightPx"]
                  if lt.get("minHeightPx") else ".")
    intro += " Devre dışı içerik ve dekoratif kenarlıklar muaftır ve açıklamalarında yazılıdır."
    large = ("yalnız büyük metin (%spx ve üstü)" % C.fmt(lt["sizePx"])) if lt and lt.get("sizePx") else \
        "yalnız büyük metin"
    verdict_tr = {"pass": "geçer", "large": large + "; kural yüzeyi adlandırıyor",
                  "placement": "yerleşim kuralı: bu yüzeyde kullanılmaz", "exempt": "muaf",
                  "warn": large + "; kural yüzey adı vermiyor", "fail": "**geçmez**"}
    lines = ["## 4. Kontrast", "", intro, "", "Sayılarda ondalık ayırıcı nokta (Figma ve kodla aynı).", ""]
    matrix = K.contrast_matrix(ctx)
    for i, mode in enumerate(ctx.theme_modes, 1):
        rows = [(_code(r["fg"]), _code(r["bg"]), TR_KIND.get(r["kind"], r["kind"]), C.ratio_text(r["ratio"], 2),
                 verdict_tr.get(r["verdict"], r["verdict"])) for r in matrix if r["mode"] == mode]
        lines += ["### 4.%d %s" % (i, mode), ""] + _tbl(["Ön plan", "Arka plan", "Tür", "Oran", "Sonuç"], rows)
        lines.append("")
        lines += _d25_lines(d, mode)
    return lines + _placement_lines(d, len(ctx.theme_modes) + 1)


def _placement_lines(d, number):
    """The placement rules as one short table (the hand-off points here instead of listing them): the pairs below
    their threshold and the rule written into the Figma descriptions, with who decided it."""
    col = d.part("color")
    if not col.get("placements"):
        return []
    import cw_model as M  # noqa: WPS433  one wording for the preview and the report
    rows = M.placement_rows(col, d.answers or {})
    return ["### 4.%d Yerleşim kuralları" % number, "",
            "Eşiğin altında kalan çiftlerin kuralları; Figma açıklamalarında da yazılı. \"Ajans kuralı\" her MSAY "
            "projesinde aynıdır, diğerleri bu projeye özgüdür.", ""] + _tbl(M.PLACEMENT_HEAD, rows) + [""]


def _d25_lines(d, mode):
    ctx = d.ctx
    page = ctx.page(mode)
    brand = ctx.color("surface/brand", mode)
    rows = []
    ring = ctx.color("focus/ring", mode)
    if ring and brand:
        r = K.contrast(ring, brand, page)
        rows.append(("Odak halkası surface/brand üzerinde", C.ratio_text(r, 2),
                     "geçer" if r >= 3 else "3:1'in altında: surface/brand üzerine odaklanabilir öğe konmaz "
                                            "(ajans kuralı)"))
    sel = ctx.color("selection/bg", mode)
    if sel and brand:
        same = K.same_colour(sel, brand, page)
        rows.append(("Seçim rengi ve surface/brand", C.ratio_text(K.contrast(sel, brand, page), 2),
                     "aynı renk: marka bölümlerinde selection:bg-inverse selection:text-inverse kullanılır "
                     "(ajans kuralı)" if same else "ayırt ediliyor"))
    gh, muted = ctx.color("action/ghost/bg-hover", mode), ctx.color("surface/muted", mode)
    if gh and muted:
        same = K.same_colour(gh, muted, page)
        rows.append(("Ghost buton hover ve surface/muted", C.ratio_text(K.contrast(gh, muted, page), 2),
                     "aynı renk: ghost butonlar page, subtle veya raised üzerinde durur (ajans kuralı)" if same else
                     "ayırt ediliyor"))
    if not rows:
        return []
    return ["Marka yüzeyi ve eş renk durumları, %s:" % mode, ""] + _tbl(["Durum", "Oran", "Kural"], rows) + [""]


def sec_type(d):
    ctx = d.ctx
    fl, lt = ctx.floor, d.lt
    lines = ["## 5. Tip ölçeği", ""]
    if fl:
        rule = ("%spx altındaki her boyut" % C.fmt(fl["belowPx"]) if "belowPx" in fl else
                "%spx boyutu" % C.fmt(fl.get("sizePx")))
        lines.append("- Küçük metin tabanı: kodda %s hiçbir zaman %spx'in altına inmez: `max(<rem>, %spx)`." % (
            rule, C.fmt(fl["floorPx"]), C.fmt(fl["floorPx"])))
    else:
        lines.append("- Küçük metin tabanı: **tanımlı değil**.")
    v = K.d30_violations(ctx)
    if v:
        w, h, _, detail = v[0]
        lines.append("- Küçük metin kontrolü: %d görünüm boyutunda sorun var. İlki %d×%d: %s. Çözüm: tabanı 16px "
                     "altındaki her boyuta uygulamak." % (len({(x[0], x[1]) for x in v}), w, h, _d30_tr(detail)))
    else:
        lines.append("- Küçük metin kontrolü: 320 genişlik ve 480 yükseklikten itibaren hiçbir stil %spx'in altına "
                     "inmiyor ve küçük bir stil büyüğünden büyük görünmüyor." % C.fmt((fl or {}).get("floorPx", 11)))
    if lt and lt.get("sizePx"):
        lines.append("- Büyük metin eşiği: Figma'da %spx ve üstü (ekranda en az 24px)%s." % (
            C.fmt(lt["sizePx"]), "; masaüstünde pencere en az %dpx yüksekken" % lt["minHeightPx"]
            if lt.get("minHeightPx") else ""))
    for note in d.part("type").get("notesTr") or []:
        if isinstance(note, str):
            lines.append("- " + note)
    type_rows = K.type_rows(ctx)
    upper = list(dict.fromkeys(r["style"].split("/")[0] for r in type_rows if r["upper"]))
    lines.append("- Hücreler: boyut/satır yüksekliği px · boyutun rem karşılığı, bant başına.")
    if upper:
        lines += ["- %s büyük harfle yazılır (ajans kuralı)." % " ve ".join(upper), "- " + C.UPPERCASE_NOTE_TR]
    lines.append("")
    rows = []
    for r in type_rows:
        def cell(mode, r=r):
            fs, lh = r["fontSize"].get(mode), r["lineHeight"].get(mode)
            if fs is None:
                return "—"
            return "%s/%s · %s" % (C.fmt(fs), C.fmt(lh) if lh is not None else "?", C.desc_rem(fs))
        floor = "—"
        if fl and any(r["floor"].values()):
            sizes = sorted({r["fontSize"][m] for m, on in r["floor"].items() if on})
            floor = ", ".join("max(%s, %spx)" % (C.css_rem(s), C.fmt(fl["floorPx"])) for s in sizes)
        trk = r["tracking"]
        rows.append((r["style"], r["family"] or "—", C.fmt(r["weight"]) if r["weight"] is not None else "—",
                     cell("Desktop"), cell("Tablet"), cell("Mobile"),
                     "%s (%s)" % (C.percent_text(trk), C.em_from_percent(trk)) if K._num(trk) else "—",
                     "büyük harf" if r["upper"] else "—", floor))
    lines += _tbl(["Stil", "Font", "Ağırlık", "Desktop", "Tablet", "Mobile", "Harf aralığı", "Harf", "Taban"], rows)
    return lines


def sec_layout(d):
    ctx = d.ctx
    R = "Responsive:"
    lines = ["## 6. Boşluk, köşe, grid ve ölçekleme", "",
             "1rem, her bandın referans genişliğinde 16 tasarım px'idir; rem = px ÷ 16, tam değer (en çok 5 ondalık).",
             "", "### 6.1 Boşluk ölçeği", ""]
    rows = [(_code(v["name"]), _px(v["values"]["Value"]), _rem(v["values"]["Value"]))
            for v in ctx.vars("primitives") if v["name"].startswith("spacing/") and K._num(v["values"].get("Value"))]
    lines += _tbl(["Primitive", "px", "rem"], rows)
    lines += ["", "On beş değer (0…80, 120, 160); 2 ve 6 yok. Merdiven: Tablet = Desktop, Mobile 20'den itibaren bir "
                  "adım aşağı.", "", "### 6.2 Padding, gap ve yerleşim", ""]
    rows = []
    for v in ctx.vars("responsive"):
        if v["name"].split("/")[0] in ("padding", "gap", "layout"):
            vals = ctx.per_band(R + v["name"])
            rows.append([_code(v["name"])] + [_pxrem(vals.get(m)) for m in C.BAND_MODES])
    lines += _tbl(["Token", "Desktop", "Tablet", "Mobile"], rows)
    lines += ["", "### 6.3 Köşe yarıçapları ve çizgiler", ""]
    rows = []
    for v in ctx.vars("primitives"):
        g, val = v["name"].split("/")[0], v["values"].get("Value")
        if g in ("radius", "border-width") and K._num(val):
            web = v.get("web") or ""
            code = web if web and not web.startswith("var(") else (_rem(val) if g == "radius" else _px(val))
            rows.append((_code(v["name"]), _px(val), _code(code),
                         "px kalır, kökle ölçeklenmez" if g == "border-width" else "kökle ölçeklenir"))
    lines += _tbl(["Primitive", "Figma", "Kod", "Not"], rows)
    lines += ["", "### 6.4 Grid", ""]
    rows = []
    for m in C.BAND_MODES:
        if m not in ctx.bands:
            continue
        cols = ctx.number(R + "grid/columns", m)
        rows.append((m, C.fmt(cols) if cols else "—", _pxrem(ctx.number(R + "grid/margin", m)),
                     _pxrem(ctx.number(R + "grid/gutter", m)), _pxrem(ctx.number(R + "grid/column-width", m)),
                     _pxrem(ctx.number(R + "grid/container", m))))
    lines += _tbl(["Bant", "Kolon", "Kenar boşluğu", "Oluk", "Kolon genişliği", "İçerik genişliği"], rows)
    lines += ["", "Grid/Responsive stili grid/columns, grid/margin ve grid/gutter'a bağlı; çerçevenin moduna göre "
                  "değişir. Kodda kolonlar 1fr; içerik genişliği = referans − 2 × kenar.", "",
              "### 6.5 Ölçekleme bantları", ""]
    rows = []
    order = {m: i for i, m in enumerate(C.BAND_MODES)}
    for r in sorted(ctx.band_rows(), key=lambda r: order.get(r["mode"], 9)):
        if not (r["ref"] and r["lo"] and r["hi"]):
            continue
        unit = r["unit"] or 16
        bp = "taban" if r["bp"] is None else "%s (%s)" % (_px(r["bp"]), _code(r["variant"] + ":")
                                                         if r["variant"] else "—")
        rows.append((r["mode"], _px(r["ref"]), bp, "%s–%s" % (_px(r["lo"]), _px(r["hi"])),
                     "%spx – %spx" % (C.fmt2(r["lo"] * unit / r["ref"]), C.fmt2(r["hi"] * unit / r["ref"])),
                     _px(r["safe"]), "var" if r["guard"] else "—"))
    lines += _tbl(["Bant", "Referans", "Breakpoint", "Ölçek aralığı", "1rem", "Güvenli yükseklik",
                   "Ultrawide koruma"], rows)
    lines += ["", "Kök: `clamp(min, 100vw, max) ÷ (referans ÷ 16)`. Masaüstünde ayrıca `100vh ÷ (güvenli yükseklik "
                  "÷ 16)` ile sınırlı; bu korumanın alt sınırı yok. Medya sorguları px kalır."]
    a11y = (d.part("layout").get("a11y") or {}).get("linesTr") or []
    if a11y:
        lines += ["", "Ölçekleme ve erişilebilirlik notları:", ""] + ["- " + s for s in a11y if isinstance(s, str)]
    lines += ["", "### 6.6 Bileşen token'ları", ""]
    rows = []
    for v in ctx.vars("component"):
        _, raw = ctx.resolve("Component:" + v["name"], ("Value",))
        if not K._num(raw):
            continue
        css_name = C.css_name_from_web(v.get("web"))
        code = d.css.get(css_name) if css_name else None
        rows.append((_code(v["name"]), _px(raw), _code(code) if code else "—",
                     ", ".join(v.get("scopes") or []) or "[]"))
    lines += _tbl(["Token", "Figma", "CSS", "Kapsam"], rows)
    return lines


def sec_tailwind(d):
    ctx, cg = d.ctx, d.model.get("codegen") or {}
    lines = ["## 7. Tailwind dosyası", "",
             "- Dosya: %s ve yanında %s. Elle düzenlenmez; Figma'da bir şey değişince yeniden üretilir." % (
                 _code(d.out_file), _code(d.out_file + ".meta.json")),
             "- Kaynak: yalnız Figma'nın doğruladığı model (figma veya figma-verified). Tailwind CSS v4, "
             "`@theme` ile."]
    if "error" in d.gen:
        lines.append("- Üretici bu modeli kabul etmedi: %s" % d.gen["error"][:240])
    else:
        r = d.gen["report"]
        lines.append("- Self-check: %d kontrol, %d uyuşmazlık, %d sorun; %d satır, %d bildirim." % (
            r["checks"], r["mismatches"], r["issueCount"], r["lines"], r["declared"]))
    lines += ["", "Geliştirici kullanımı:", "", "```css", '@import "tailwindcss";', '@import "./%s";' % d.out_file,
              "```", ""]

    def join(*hints):
        return " ".join(hints) if all(hints) else None
    styles = {s["name"]: s for s in d.model.get("textStyles", [])}
    body_style = ((cg.get("base") or {}).get("body") or {}).get("textStyle") or "Body/MD"
    rows_bp = list(ctx.band_rows())
    cols = ctx.columns()
    span_rows = [(r["variant"], int(cols[r["mode"]])) for r in rows_bp if cols.get(r["mode"])]
    grid_hint = d.hint("Responsive", "grid/columns")
    examples = [
        ("Sayfa ve metin", join(d.hint("Theme", "surface/page"), d.hint("Theme", "text/primary"))),
        ("Gövde metni (%s)" % body_style, _style_hint(styles.get(body_style))),
        ("Başlık (Heading/LG)", _style_hint(styles.get("Heading/LG"))),
        ("Bölüm boşluğu", d.hint("Responsive", "padding/section-y")),
        ("İç boşluk ve aralık", join(d.hint("Responsive", "padding/24"), d.hint("Responsive", "gap/16"))),
        ("Grid", ("grid " + grid_hint) if grid_hint else None),
        ("6 kolonluk alan", K.span_hint(6, span_rows) if span_rows and len(span_rows) == len(rows_bp) else None),
        ("Birincil buton", join(d.hint("Component", "control/height/md"), d.hint("Component", "control/padding-x/md"),
                                d.hint("Component", "control/radius"), d.hint("Theme", "action/primary/bg"),
                                d.hint("Theme", "action/primary/fg"))),
        ("Kart", join(d.hint("Theme", "surface/raised"), d.hint("Component", "card/radius"))),
    ]
    rows = [(a, _code(b)) for a, b in examples if b]
    if rows:
        lines += ["Örnek sınıflar (Figma açıklamalarındaki ipuçlarından):", ""] + _tbl(["Ne için", "Sınıflar"], rows)
        lines.append("")
    bps = ["%s (%s)" % (_code(r["variant"] + ":"), _px(r["bp"])) for r in rows_bp if r["variant"] and r["bp"]]
    if bps:
        lines.append("- Breakpoint'ler: %s; önce mobil yazılır, medya sorguları px kalır." % " ve ".join(bps))
    lines += ["- Her Figma değişkeninin açıklaması kendi Tailwind ipucuyla biter; Dev Mode'da kod sözdizimi "
              "`var(--…)` olarak görünür.",
              "- Metin stilleri tek sınıf: %s boyutu, satır yüksekliğini, harf aralığını ve ağırlığı birlikte verir; "
              "font ailesi için ayrıca %s." % (_code("text-body-md"), _code("font-body")),
              "- Hareket (motion) ve z-index ertelendi: Tailwind varsayılanları geçerli."]
    dark = cg.get("darkMode")
    if dark:
        sel = dark.get("selector") or ".dark"
        lines.append("- Koyu mod: kök öğeye %s sınıfı; Theme değişkenleri onun altında yeniden tanımlı, %s varyantı "
                     "da çalışır." % (_code(sel.lstrip(".")), _code("dark:")))
    pc = d.part("layout").get("pageContainer") or {}
    if pc.get("css"):
        lines += ["- Sayfa kabı ve grid için önerilen kalıp:", "", "```css", pc["css"]] + \
                 ([pc["grid"]] if pc.get("grid") else []) + ["```", ""]
    # Defect 10: the path is the skill's, run from the project folder ($SKILL = the msay-design skill folder).
    lines.append("- Yeniden üretmek için proje klasöründe: %s (%s: msay-design beceri klasörü). CSS yalnız "
                 "Figma'yla doğrulanmış modelden üretilir." % (
                     _code('python3 "$SKILL/scripts/cw_tailwind.py" figma-model.json'), _code("$SKILL")))
    return lines


def _get_path(obj, path):
    cur = obj
    for part in path.split("."):
        m = re.match(r"^([\w-]+)\[(\d+)\]$", part)
        if m:
            cur = cur.get(m.group(1)) if isinstance(cur, dict) else None
            i = int(m.group(2))
            cur = cur[i] if isinstance(cur, list) and i < len(cur) else None
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def _short_val(v):
    s = plain_value(v)
    return s if len(s) <= 60 else s[:59] + "…"


def plain_value(v):
    """A value in plain Turkish text, never JSON (defect 15): an alias by its token name, a colour as hex, a
    per-mode map as 'Desktop 1440 · Tablet 768', a list joined with commas, true/false as evet/hayır."""
    if isinstance(v, bool):
        return "evet" if v else "hayır"
    if v is None:
        return "—"
    if isinstance(v, dict):
        if "alias" in v:
            return str(v["alias"]).split(":", 1)[-1]
        if set(v) >= {"r", "g", "b"}:
            return C.rgba_to_hex(v)
        return " · ".join("%s %s" % (k, plain_value(x)) for k, x in v.items())
    if isinstance(v, list):
        return ", ".join(plain_value(x) for x in v) or "—"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def assumption_records(d):
    """What section 8.1 lists: [{path, value, reason, label, valueTr}]. answers.json is the record (the skill writes
    its assumptions there), so an entry removed there is gone from the report; cw_model's copy in the sidecar or in
    model.meta.report stands in only when no answers file was given."""
    if d.answers is None:
        return [r for r in d.sidecar.get("assumptions") or [] if isinstance(r, dict) and r.get("path")]
    # One wording for the preview and the report (cw_model imports this module lazily too).
    import cw_model as M  # noqa: WPS433
    return M.assumption_records(d.answers, d.answers, sys.modules[__name__])


def assumption_rows(recs):
    """The table rows of assumption records: field, path, value, reason."""
    return [(r.get("label") or r["path"], _code(r["path"]), r.get("valueTr") or _short_val(r.get("value")),
             r.get("reason") or "—") for r in recs]


def sec_defaults(d):
    """Section 8. Two lists that never mix: 8.1 the assumptions (values the skill wrote without asking the designer,
    from answers.assumptions) and 8.2 the agency defaults (fields nobody decided). Neither part claims that the rest
    came from the designer: with nothing to list it says only what the files show."""
    lines = ["## 8. Varsayımlar ve varsayılanlar", "", "### 8.1 Varsayımlar", ""]
    recs = assumption_records(d)
    if recs:
        lines += ["Bu %d değer size sorulmadan seçildi; nedeni yanında yazıyor. Değiştirmek istediğiniz olursa "
                  "Claude'a söyleyin; cevabınızı yazıp temeli yeniden kurar." % len(recs), ""]
        lines += _tbl(["Alan", "Yol", "Değer", "Neden"], assumption_rows(recs))
    elif d.answers is None and "assumptions" not in d.sidecar:
        lines.append("Cevap dosyası (answers.json) verilmedi; varsayım listesi çıkarılamadı.")
    else:
        lines.append("Kayıtlı varsayım yok.")
    lines += ["", "### 8.2 Ajans varsayılanları", ""]
    recs = shown_defaults(d.sidecar.get("defaults"))
    if recs:   # cw_model's records: the value the derivation really used (a tone fill is not the Client-01 anchor)
        lines += [DEFAULTS_INTRO + " " + DEFAULTS_CHANGE, ""]
        rows = [(default_label(r["path"], d.answers), _code(r["path"]),
                 default_value(r["path"], r.get("value"), d.answers), default_source_label(r.get("source")))
                for r in recs]
        return lines + _tbl(["Alan", "Yol", "Değer", "Neden"], rows) + _notes(d)
    used = list(d.defaults_used) + [u for u in d.sidecar.get("defaultsUsed") or [] if isinstance(u, str)]
    for part in d.parts.values():
        used += [u for u in part.get("defaultsUsed") or [] if isinstance(u, str)]
    used = list(dict.fromkeys(used))
    if not d.answers and not used:
        return lines + ["Cevap dosyası (answers.json) verilmedi; varsayılan listesi çıkarılamadı."]
    # Without cw_model's records the values come from the answers themselves; an empty one says nothing, as above.
    used = [u for u in used if not d.answers or not _empty(_get_path(d.answers, u))]
    if not used:
        return lines + ["Hiçbir alan ajans varsayılanıyla doldurulmadı."]
    lines += ["Bu alanlar cevapsız kaldı; ajans varsayılanı kullanıldı. " + DEFAULTS_CHANGE, ""]
    rows = [(default_label(u, d.answers), _code(u),
             default_value(u, _get_path(d.answers, u) if d.answers else None, d.answers)) for u in used]
    return lines + _tbl(["Alan", "Yol", "Değer"], rows) + _notes(d)


DEFAULTS_INTRO = "Bu alanlar cevapsız kaldı; her birinin değeri yanında yazan nedenle seçildi."
DEFAULTS_CHANGE = "Değiştirmek isterseniz Claude'a söyleyin; cevabı ekleyip temeli yeniden kurar."


def _empty(v):
    return v is None or v == [] or v == {} or v == ""


def shown_defaults(recs):
    """The default records worth a row in the designer's tables (the preview and section 8.2): a field its default
    leaves empty says nothing (no Figma file key yet, no manual overrides, no mono family), so it is left out; the
    sidecar keeps every record."""
    return [r for r in recs or [] if isinstance(r, dict) and r.get("path") and not _empty(r.get("value"))]


TR_DEFERRED = {"motion": "hareket (motion)"}


def default_value(path, value, answers=None):
    """The value of a defaulted field as the designer reads it: plain_value, except for the two fields whose stored
    value is a word of the format. fonts.roles.overline names the role whose family it takes ("body" reads "Body
    rolüyle aynı (Kavruk Sans)"), and deferred lists subjects ("motion" reads "hareket (motion)")."""
    if path == "fonts.roles.overline" and value in ("body", "mono"):
        fam = (((answers or {}).get("fonts") or {}).get("roles") or {}).get(value)
        return "%s rolüyle aynı%s" % (value.capitalize(), " (%s)" % fam if isinstance(fam, str) and fam else "")
    if path == "deferred" and isinstance(value, list) and value:
        return ", ".join(TR_DEFERRED.get(x, str(x)) for x in value)
    return _short_val(value)


def default_source_label(source):
    """Why a default took its value, in Turkish: the source of a cw_model default record (cw_model.effective_answers:
    tone:<tone> is the tone's recommendation, interview.md 5.4; density:<density> is the page margin the density sets;
    identity is neutral auto because the identity has paper or ink, 5.3; derived comes from other answers; anything
    else is the Client-01 anchor, BLUEPRINT 3.1)."""
    s = str(source or "")
    if s.startswith("tone:"):
        return "tonun önerisi (%s)" % TR_TONE.get(s[5:], s[5:])
    if s.startswith("density:"):   # the page margins nobody answered: the density's own margins
        return "yoğunluğa göre (%s)" % TR_DENSITY.get(s[8:], s[8:])
    return {"identity": "kimlikte zemin ya da metin rengi var", "derived": "cevaplardan türetildi"}.get(
        s, "ajans varsayılanı")


def default_label(path, answers=None):
    """The Turkish label of a defaulted answers path: an exact label; for fonts.families[i].key the family name and
    the key; else the label of the longest known prefix plus the rest; else the path itself."""
    if path in TR_DEFAULTS:
        return TR_DEFAULTS[path]
    m = _FAMILY_PATH.match(path)
    if m:
        fams = ((answers or {}).get("fonts") or {}).get("families") or []
        i = int(m.group(1))
        fam = fams[i].get("family") if i < len(fams) and isinstance(fams[i], dict) else None
        return "%s: %s" % (fam or "Font ailesi %d" % (i + 1), TR_FAMILY_KEY.get(m.group(2), m.group(2)))
    parts = path.split(".")
    for n in range(len(parts) - 1, 0, -1):
        pre = ".".join(parts[:n])
        if pre in TR_DEFAULTS:
            return "%s: %s" % (TR_DEFAULTS[pre], ".".join(parts[n:]))
    return path


def assumed_roles_line(pairs):
    """One sentence for the colour roles that were proposed without asking and are not confirmed yet: pairs of
    (colour label, role). The preview's warnings and the report's open items share it."""
    return "Renk rolleri size sorulmadan belirlendi ve onayınızı bekliyor. %s." % "; ".join(
        "%s: %s" % (label, TR_ROLE.get(role, role)) for label, role in pairs)


def assumption_label(path, answers=None):
    """The Turkish label of an assumed answers path. A colour and a reference site are named by what the designer
    knows them as (the colour's name, the site's host), a family key by the family; else default_label."""
    m = _COLOUR_PATH.match(path)
    if m:
        cols = ((answers or {}).get("brand") or {}).get("colors") or []
        i = int(m.group(1))
        c = cols[i] if i < len(cols) and isinstance(cols[i], dict) else {}
        name = c.get("name") or c.get("hex") or "Kimlik rengi %d" % (i + 1)
        return "%s: %s" % (name, TR_COLOUR_KEY.get(m.group(2), m.group(2))) if m.group(2) else name
    m = _REFERENCE_PATH.match(path)
    if m:
        refs = ((answers or {}).get("direction") or {}).get("references") or []
        i = int(m.group(1))
        url = refs[i].get("url") if i < len(refs) and isinstance(refs[i], dict) else None
        host = re.sub(r"^(?:[a-z]+://)?(?:www\.)?([^/?#]+).*$", r"\1", str(url)) if url else \
            "Referans site %d" % (i + 1)
        return "%s: %s" % (host, TR_REFERENCE_KEY.get(m.group(2), m.group(2))) if m.group(2) else host
    return default_label(path, answers)


def _font_face(fam, f, used):
    """The @font-face template for one family (D28): the developer fills in the file the licence allows. A variable
    family (a wght axis) gets one rule with the weight range; a static one gets a rule per weight the styles use."""
    axes = f.get("axes") or {}
    w = axes.get("wght")
    if isinstance(w, dict) and "min" in w and "max" in w:
        weights = ["%s %s" % (C.fmt(w["min"]), C.fmt(w["max"]))]
    elif w is not None:
        weights = ["%s %s" % (C.fmt(used[0]), C.fmt(used[-1]))] if len(used) > 1 else \
            [C.fmt(used[0]) if used else "100 900"]
    else:
        weights = [C.fmt(x) for x in used] or ["400"]
    lic = {"yes": "web lisansı var", "no": "web lisansı YOK: sitede kullanılamaz"}.get(
        f.get("webLicense"), "web lisansı bilinmiyor: yayından önce kontrol edin")
    lines = ["", "%s (%s; stillerin kullandığı ağırlıklar: %s):" % (
        fam, lic, ", ".join(C.fmt(x) for x in used) or "—"), "", "```css"]
    for i, weight in enumerate(weights):
        suffix = "" if len(weights) == 1 else "-" + weight
        lines += ([""] if i else []) + [
            "@font-face {", '  font-family: "%s";' % fam,
            '  src: url("/fonts/DOSYA-ADI%s.woff2") format("woff2");' % suffix, "  font-weight: %s;" % weight,
            "  font-style: normal;", "  font-display: swap;", "}"]
    return lines + ["```"]


def font_records(d):
    """{family: record} merged from answers.json, the type module's families and model.fonts (the model wins); roles
    fall back to the text styles that use the family or its stand-in."""
    by = {}
    for f in ((d.answers or {}).get("fonts") or {}).get("families") or []:
        by[f["family"]] = dict(f)
    for f in d.part("type").get("families") or []:
        if isinstance(f, dict) and f.get("family"):
            by.setdefault(f["family"], {}).update({k: f[k] for k in ("class", "roles", "standIn", "webLicense")
                                                    if f.get(k) is not None})
    for f in d.model.get("fonts") or []:
        by.setdefault(f["family"], {}).update({k: v for k, v in f.items() if v is not None})
    rows_t = K.type_rows(d.ctx) if d.ctx.ok else []
    for fam, f in by.items():
        names = (fam, f.get("standIn"))
        f["usedWeights"] = sorted({float(r["weight"]) for r in rows_t if K._num(r["weight"]) and r["family"] in names})
        if not f.get("roles"):
            f["roles"] = sorted({r["role"] for r in rows_t if r["family"] in names},
                                key=lambda x: C.TYPE_ROLES.index(x) if x in C.TYPE_ROLES else 99)
    return by


def sec_fonts(d):
    lines = ["## 9. Yedek fontlar ve lisans notları", ""]
    by = font_records(d)
    rows = []
    for fam, f in by.items():
        avail = {True: "var", False: "yok"}.get(f.get("availableInFigma"), "bilinmiyor")
        lic = {"yes": "var", "no": "yok"}.get(f.get("webLicense"), "bilinmiyor")
        note = []
        if f.get("availableInFigma") is False:
            note.append("Figma'da %s kullanılıyor" % (f.get("standIn") or "**yedek seçilmedi**"))
        if "opsz" in (f.get("axes") or {}):
            note.append("opsz ekseni var: kodda font-optical-sizing none")
        rows.append((fam, f.get("class") or "—", ", ".join(f.get("roles") or []) or "—", avail,
                     f.get("standIn") or "—", lic, "; ".join(note) or "—"))
    if rows:
        lines += _tbl(["Aile", "Sınıf", "Roller", "Figma'da", "Yedek (stand-in)", "Web lisansı", "Not"], rows)
    else:
        lines.append("Font kaydı yok.")
    lines += ["", "CSS'te `--font-*` önce gerçek aileyi, sonra yedeği, sonra genel aileleri listeler. Font dosyaları "
                  "incelenir ama kopyalanmaz ve kurulmaz; geliştirici dosyaları lisansına göre sunar. "
                  "@font-face şablonları:"]
    for fam, f in by.items():
        lines += _font_face(fam, f, f["usedWeights"])
    icons = (d.answers or {}).get("icons") or {}
    lib = icons.get("library")
    if lib:
        bits = [icons["style"]] if icons.get("style") else []
        if icons.get("strokeWidth"):
            bits.append("çizgi %spx" % C.fmt(icons["strokeWidth"]))
        detail = (" · " + " · ".join(bits)) if bits else ""
        if lib in ICON_LICENCES:
            name, pkg, licence = ICON_LICENCES[lib]
            lines += ["", "İkonlar: %s%s; paket %s, lisans %s. İkon boyutları ve çizgi kalınlığı kütüphaneden "
                          "gelir." % (name, detail, _code(pkg), licence)]
        else:
            lines += ["", "İkonlar: kendi çizimi (%s)%s; paket yok, haklar ajansta ya da müşteride. İkon boyutları ve "
                          "çizgi kalınlığı bu çizime göre." % (lib, detail)]
    return lines


def check_title(r):
    """A check's name for the designer: its Turkish title, never its id. A check without one keeps its English title,
    with the internal codes taken out."""
    return TR_CHECK.get(r.get("id")) or C.strip_internal_codes(r.get("title") or "") or "Adsız kontrol"


def check_fix(r):
    return TR_FIX.get(r.get("id")) or C.strip_internal_codes(r.get("fix") or "")


_CMYK_NUMBERS = re.compile(r"\d+(?:[.,]\d+)?")


def approximate_hex(c):
    """The naive screen value of a colour given in CMYK only, from the text the document wrote ('CMYK 70/20/95/10',
    'C70 M20 Y95 K10'), or None. It is never stored: a print-only colour keeps hex null in answers.json, and the
    conversion appears only in the open items, marked approximate (self-review item 7)."""
    if c.get("from") != "CMYK" or c.get("hex"):
        return None
    nums = [float(x.replace(",", ".")) for x in _CMYK_NUMBERS.findall(str(c.get("original") or ""))]
    if len(nums) != 4 or not all(0 <= x <= 100 for x in nums):
        return None
    import cw_color  # noqa: WPS433
    return cw_color.cmyk_to_hex(*nums)


def print_only_line(label, c, brief=False):
    """The open item of a print-only colour: not used on screen; with CMYK numbers, the naive conversion as a hint.
    brief: the hand-off's form, without the conversion: that value is shown in one place, section 10 of the report."""
    line = "- %s (%s) yalnız baskı rengidir; ekranda kullanılmıyor" % (label, c.get("original") or c.get("hex") or "?")
    if brief:
        return line + " (ayrıntı raporun 10. bölümünde)."
    line += "."
    approx = approximate_hex(c)
    if approx:
        line += (" Basit dönüşümle ekran karşılığı yaklaşık %s olur; ekranda da kullanmak isterseniz resmi HEX ya da "
                 "RGB değerini marka sahibinden isteyin." % approx)
    return line


def open_items(d):
    """The open items, one Markdown line each (sections 1 and 10; defect 16)."""
    if getattr(d, "_open_items", None) is not None:
        return list(d._open_items)
    items = []
    for r, fs in d.finding_rows():
        worst = "error" if any(f["severity"] == "error" for f in fs) else "warn"
        first = fs[0]   # by its Turkish title; the id and the English finding are in the appendix
        items.append("- **%s** (%s, %d bulgu; ilki %s). Ne yapmalı: %s Kontrolün çıktısı ekte." % (
            check_title(r), TR_SEV[worst], len(fs), _code(_item(d, first["item"])), check_fix(r)))
    assumed = len(assumption_records(d))
    if assumed:   # what the skill chose without asking is the designer's to review, so it is listed up front
        items.append("- %d değer size sorulmadan seçildi; listesi ve nedenleri 8. bölümde (8.1 Varsayımlar). Gözden "
                     "geçirin; değiştirmek istediğiniz olursa Claude'a söyleyin." % assumed)
    proposed = []
    for i, c in enumerate(d.identity()):
        label = c.get("name") or c.get("hex") or "?"
        if c.get("confirmed") is False and C.is_assumed(d.answers, "brand.colors[%d].role" % i):
            proposed.append((label, c.get("role")))
        if c.get("role") == "print-only":
            items.append(print_only_line(label, c))
        elif c.get("from") == "CMYK":
            items.append("- %s yalnız CMYK ile verildi (%s); ekran değeri %s yaklaşık. Resmi HEX ya da RGB değerini "
                         "marka sahibinden isteyin." % (label, c.get("original") or "?", c.get("hex") or "?"))
        elif c.get("from") == "Pantone" and not c.get("confirmed"):
            items.append("- %s Pantone ile verildi (%s); önerilen ekran değeri %s onayınızı bekliyor." % (
                label, c.get("original") or "?", c.get("hex") or "?"))
        elif c.get("confirmed") is False and (label, c.get("role")) not in proposed:
            items.append("- %s renginin rolü (%s) henüz onaylanmadı." % (
                label, TR_ROLE.get(c.get("role"), c.get("role"))))
    if proposed:   # the roles the skill proposed without asking, in one line (they are in section 8.1 too)
        items.append("- " + assumed_roles_line(proposed))
    for fam, f in font_records(d).items():
        if f.get("availableInFigma") is False and not f.get("standIn"):
            items.append("- %s Figma'da yok ve yedek font seçilmedi." % fam)
        elif f.get("availableInFigma") is False:
            items.append("- %s Figma'da yok; yerine %s kullanılıyor. Font Figma'ya yüklenince Claude'a haber verin; "
                         "fontları yoklayıp temeli günceller." % (fam, f["standIn"]))
        if f.get("webLicense") == "no":
            items.append("- %s için web lisansı yok: sitede kullanılamaz." % fam)
        elif f.get("webLicense") not in ("yes", "no"):
            items.append("- %s için web lisansı bilinmiyor: yayından önce kontrol edin." % fam)
    col = d.part("color")
    # cw_color: warningItems are {code, text, tr}; its warnings are the same in Turkish plus the confirm and failure
    # lines, which the sidecar's openItems and the checks already list. CMYK, Pantone and print-only are listed above.
    for w in col.get("warningItems") or [w for w in col.get("warnings") or [] if isinstance(w, dict)]:
        if isinstance(w, dict) and w.get("tr") and w.get("code") not in ("cmyk", "pantone", "print-only"):
            items.append("- " + w["tr"])
    wtr = d.sidecar.get("warningsTr") if isinstance(d.sidecar.get("warningsTr"), dict) else {}
    for name, label in (("type", "tip"), ("layout", "yerleşim")):
        if isinstance(wtr.get(name), list):   # cw_model's Turkish versions of the module's English warnings
            items += ["- (%s) %s" % (label, w) for w in wtr[name] if isinstance(w, str)]
            continue
        for w in d.part(name).get("warnings") or []:
            if isinstance(w, str):
                items.append("- (%s modülü, İngilizce) %s" % (name, C.strip_internal_codes(w)))
            elif isinstance(w, dict) and (w.get("tr") or w.get("text")):
                items.append("- (%s) %s" % (name, w.get("tr") or w.get("text")))
    for s in d.sidecar.get("openItems") or []:
        items.append("- " + str(s))
    d._open_items = list(items)
    return items


def sec_open(d):
    lines = ["## 10. Açık konular", ""]
    items = open_items(d)
    if not items:
        items = ["- Açık konu yok."]
    lines += items
    acc = d.accepted()
    if acc:
        # Who accepted an exception is not recorded with it, so the heading does not say it was the designer.
        lines += ["", "Kabul edilen istisnalar (nedeni yanında; kontroller bunları bilgi olarak raporlar):", ""]
        for r, f in acc:
            was = f["accepted"]["was"]
            lines.append("- **%s** %s: %s (önceki önem: %s)" % (check_title(r), _code(_item(d, f["item"])),
                                                                 f["accepted"]["reason"], TR_SEV.get(was, was)))
    return lines


def sec_next(d):
    lines = ["## 11. Sonraki adımlar", "",
             "1. Bileşenleri, header'ı ve footer'ı siz tasarlayacaksınız: kurulan değişkenleri ve stilleri kullanın; "
             "ham değer yerine her zaman rol token'larını bağlayın.",
             "2. Açık konuları kapatın (10. bölüm). Bir kural açıklamaya yazılacaksa açıklamayı baştan yazın.",
             # Defect 10: designer wording; the developer sequence is SKILL.md 'Later: sync'.
             "3. Figma'da bir değeri değiştirirseniz Claude'a \"Figma'yı güncelledim, CSS'i yenile\" deyin; "
             "değişiklikleri okuyup doğrular ve CSS'i yeniden üretir.",
             "4. Geliştiriciye %s dosyasını ve bu raporu verin; CSS elle düzenlenmez." % _code(d.out_file),
             "5. Font dosyalarını ve web lisanslarını yayından önce tamamlayın (9. bölüm)."]
    return lines


APPENDIX_TITLE = "## Ek: Kural ve kontrol kodları"
# The agency decisions in Turkish, for the appendix only (docs/DECISIONS.md and references/house-rules.md 12 hold the
# decisions themselves, in English).
TR_RULES = [
    ("D1", "16 sayfa, ajans sırası ve adlarıyla; 3 ayraç; kanvas #111111"),
    ("D2", "Tasarımcıyla Türkçe konuşulur; Figma'daki her şey İngilizce"),
    ("D3", "Dört koleksiyon: Primitives, Theme, Responsive, Component"),
    ("D4", "Üç bant (1440 / 768 / 390), breakpoint'ler ve ölçekleme aralıkları"),
    ("D5", "15 boşluk değeri; 2 ve 6 yok; Tablet = Desktop, Mobile bir adım aşağı"),
    ("D6", "Grid 12 / 8 / 4 kolon; yalnız Grid/Responsive stili"),
    ("D7", "Altı tip rolü, 21 stil (mono font yoksa beş rol, 19 stil); Display ve Overline büyük harf"),
    ("D8", "Ağırlık hissi projeye göre: bir kademe ince, standart ya da bir kademe kalın"),
    ("D9", "opsz ekseni olan web fontunda font-optical-sizing: none"),
    ("D10", "Ultrawide koruması; alt sınırı yok"),
    ("D11", "WCAG 2.2 kontrastı: metin 4.5:1, büyük metin ve arayüz 3:1; her Theme çifti ölçülür"),
    ("D12", "56 token'lık Theme seti; tam durum seti başarı, uyarı ve bilgi ekler"),
    ("D13", "Genel bileşen çekirdeği: kontrol, ikon, kart, medya, odak halkası, ayırıcı, link, alan"),
    ("D14", "İkon boyutları ve çizgi kalınlığı ikon kütüphanesinden gelir"),
    ("D15", "Koyu mod projeye göre: aynı primitive'lerden Dark modu, kodda .dark sınıfı"),
    ("D16", "Hareket ve z-index ertelendi: Tailwind varsayılanları"),
    ("D17", "Figma'da olmayan font için en yakın yedek font"),
    ("D18", "CSS yalnız Figma'nın doğruladığı modelden üretilir"),
    ("D19", "Bu sürümde dokümantasyon panosu yok; Overview boş kalır"),
    ("D20", "Kimlik renkleri birebir; CMYK ve Pantone yaklaşık sayılır; her rengin onaylı bir rolü olur"),
    ("D21", "Marka ve ikincil renk için 50–950 skalası; kullanılmayan adımlar kurulmaz"),
    ("D22", "Temel renkler ve tek nötr skala; Theme kontrasta göre eşlenir"),
    ("D23", "İkinci renk varsa accent grubu"),
    ("D24", "Durum renkleri: yalnız hata ya da tam set"),
    ("D25", "Marka yüzeyi ve eş renk durumları için yerleşim kuralları"),
    ("D26", "Kurallar yüzey adı verir; oranlar açıklamada 1, raporda 2 ondalık"),
    ("D27", "Siyah alfa sabitleri; grid rengi marka tonunun %10'u"),
    ("D28", "Font dosyaları incelenir, kurulmaz ve kopyalanmaz; @font-face şablonu raporda"),
    ("D29", "Starter planında kurulum yapılmaz"),
    ("D30", "11px'in altında metin olmaz; küçük stil büyüğünden büyük görünmez. İsterseniz proje bu sınırı 10px'e "
            "indirebilir"),
    ("D31", "Bütün değişkenler yayınlanır; primitive'ler kapsamla gizlenir"),
]
TR_STATUS = {"pass": "geçti", "error": "hata", "warn": "uyarı", "info": "bilgi", "skipped": "atlandı"}


def sec_codes(d):
    """The appendix: the only place of the internal codes in the report (self-review item 10). The agency decisions
    by number, and every check by id with its result and its first finding as the tool printed it (English)."""
    lines = [APPENDIX_TITLE, "",
             "Bu ek, raporu ajansın kural listesiyle ve kontrol çıktılarıyla eşleştirmek isteyenler içindir; raporun "
             "geri kalanında bu kodlar geçmez.", "", "### Ajans kuralları", ""]
    lines += _tbl(["Kod", "Kural"], TR_RULES)
    rows = []
    for r in d.checks.get("checks", []):
        fs = r.get("findings") or []
        first = "%s: %s" % (_code(_item(d, fs[0]["item"])), fs[0]["message"]) if fs else "—"
        rows.append((r["id"], check_title(r), TR_STATUS.get(r.get("status"), r.get("status") or "—") +
                     (" (%d bulgu)" % len(fs) if fs else ""), first if len(first) <= 200 else first[:199] + "…"))
    if rows:
        lines += ["", "### Kontroller", ""] + _tbl(["Kod", "Kontrol", "Sonuç", "Aracın ilk bulgusu (İngilizce çıktı)"], rows)
    return lines


# ---------------------------------------------------------------------------------------------------------------
# The hand-off message (references/interview.md 11)
# ---------------------------------------------------------------------------------------------------------------

HANDOFF_NAME = "handoff.md"
HANDOFF_MAX_LINES = 25        # lines of text; the blank lines between the blocks are not counted
HANDOFF_OPEN_MAX = 3          # open items shown; the heading gives the total and points to section 10
_HANDOFF_GROUPS = [   # (heading, answers path prefixes): the assumptions, a line per group
    ("Renk rolleri", ()),
    ("Renkler ve kontrast", ("brand", "neutral", "actions", "links", "status", "contrast", "theme")),
    ("Biçim, yoğunluk, ikonlar", ("shape", "density", "weight", "icons", "layout")),
    ("Fontlar", ("fonts",)),
    ("Diğer", ()),
]


def _cut(text, limit):
    """A text of at most limit characters, cut at a word boundary."""
    if len(text) <= limit:
        return text
    return text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + " …"


def _handoff_assumptions(recs):
    """Every assumption by field and value, grouped onto at most five lines; the reasons stay in section 8.1."""
    groups = {name: [] for name, _ in _HANDOFF_GROUPS}
    for r in recs:
        path = r["path"]
        value = r.get("valueTr") or _short_val(r.get("value"))
        label = r.get("label") or path
        m = _COLOUR_PATH.match(path)
        if m and m.group(2) == "role":
            groups["Renk rolleri"].append("%s %s" % (label.rsplit(":", 1)[0], value))
            continue
        head = re.split(r"[.\[]", path, maxsplit=1)[0]
        name = next((g for g, pre in _HANDOFF_GROUPS if head in pre), "Diğer")
        if ": " in label:                       # "Kavruk Sans: yedek font" -> "Kavruk Sans (yedek font)"
            label = "%s (%s)" % tuple(label.split(": ", 1))
        # a long value (a site's signals) stays in section 8.1; the field is still named
        groups[name].append(label if len(value) > 48 else "%s: %s" % (label, value))
    return ["- %s: %s" % (name, "; ".join(items)) for name, _ in _HANDOFF_GROUPS for items in [groups[name]] if items]


def _handoff_decisions(d):
    """What was decided, a line per subject, from the answers, the modules' report data and the model."""
    import cw_model as M  # noqa: WPS433  the option words of the preview
    lines = []
    roles = ((d.answers or {}).get("fonts") or {}).get("roles") or {}
    if roles.get("heading") or roles.get("body"):
        if roles.get("heading") and roles.get("heading") == roles.get("body"):
            bits = ["başlık ve metin %s" % roles["body"]]
        else:
            bits = ["başlık %s" % roles["heading"]] if roles.get("heading") else []
            bits += ["metin %s" % roles["body"]] if roles.get("body") else []
        bits += ["mono %s" % roles["mono"]] if roles.get("mono") else []
        line = "- Fontlar: " + ", ".join(bits)
        for st in d.part("type").get("standIns") or []:
            if not isinstance(st, dict) or not st.get("standIn"):
                continue
            src = st.get("standInSourceTr")
            line += "; Figma'da %s yerine %s%s" % (st["family"], st["standIn"], " (%s)" % src.split(";")[0] if src else "")
        lines.append(line)
    ctx = d.ctx
    mode = ctx.theme_modes[0]
    brand = next((c for c in d.identity() if c.get("role") == "brand" and c.get("hex")), None)
    page, text = ctx.color("surface/page", mode), ctx.color("text/primary", mode)
    bits = ["marka %s" % brand["hex"].upper()] if brand else []
    pair = " ve ".join(x for x in ("sayfa zemini %s" % K.hexa(page) if page else "",
                                  "ana metin %s" % K.hexa(text) if text else "") if x)
    bits += [pair + (" (%s)" % mode if len(ctx.theme_modes) > 1 else "")] if pair else []
    lines.append("- Renkler: %s; kontrast hedefi %s: %s" % (", ".join(bits) or "—", d.checks.get("target", "AA"),
                                                              _handoff_contrast(d, M)))
    o = d.part("layout").get("options") or {}
    if o.get("corner") and o.get("density"):
        ic = o.get("icons") or {}
        lines.append("- Biçim: köşeler %s, kontroller %s; yoğunluk %s%s" % (
            M.TR_CORNER.get(o["corner"]["value"], o["corner"]["value"]),
            M.TR_CONTROL.get(o["control"]["value"], o["control"]["value"]),
            M.TR_DENSITY.get(o["density"]["value"], o["density"]["value"]),
            "; ikonlar %s%s" % (ic["name"], " %s" % ic["style"] if ic.get("style") else "") if ic.get("name") else ""))
    upper = list(dict.fromkeys(r["style"].split("/")[0] for r in K.type_rows(ctx) if r["upper"]))
    if upper:
        lines.append("- %s büyük harfle yazılır (ajans kuralı). %s" % (" ve ".join(upper), C.UPPERCASE_NOTE_TR))
    return lines


def _is_pending_rule(item):
    """True for an open item that is a placement rule still waiting for the designer's approval (cw_model)."""
    import cw_model as M  # noqa: WPS433
    return str(item).lstrip("- ").startswith(M.PENDING_RULE)


def _handoff_contrast(d, M):
    """The contrast result in one clause, with the numbers of the preview (the colour module's pairs per mode) when
    the sidecar has them, else with the report's own matrix. A rule that still waits for the designer's approval is
    counted in the same clause, so "her biri bir yerleşim kuralına bağlı" never hides it."""
    modes = " ve ".join(d.ctx.theme_modes)
    col = d.part("color")
    if col.get("contrast"):
        summ = M.contrast_summary(col)
        pairs = sum(x["pairs"] for x in summ.values())
        below = sum(x["fail"] + x["large"] for x in summ.values())
        open_ = sum(len(x["uncovered"]) for x in summ.values())
    else:
        matrix = K.contrast_matrix(d.ctx)
        pairs = len(matrix)
        open_ = sum(1 for r in matrix if r["verdict"] in ("fail", "warn"))
        below = open_ + sum(1 for r in matrix if r["verdict"] in ("large", "placement"))
    out = "%d çift ölçüldü (%s)" % (pairs, modes)
    if open_:
        return out + "; **%d çift eşiğin altında ve kuralsız** (raporun 4. bölümü)" % open_
    if below:
        waiting = sum(1 for s in d.sidecar.get("openItems") or [] if _is_pending_rule(s))
        return out + "; eşiğin altındaki %d çiftin her biri bir yerleşim kuralına bağlı%s (raporun 4. bölümü)" % (
            below, ", %d kural onayınızı bekliyor" % waiting if waiting else "")
    return out + "; hepsi geçiyor"


def build_handoff(d):
    """The hand-off message in Turkish Markdown (interview.md 11), from the data of the report: what was built, the
    decisions, the assumptions, the open items and the files, in at most HANDOFF_MAX_LINES lines of text. Placement
    rules, class names and the type scale are not repeated: the message points to the report's sections."""
    m = d.model
    st = d.checks["summary"]["byStatus"]
    verified = m.get("source") in ("figma", "figma-verified")
    fig = ((d.answers or {}).get("project") or {}).get("figma") or {}
    key = fig.get("fileKey") or (m.get("project") or {}).get("figmaFileKey")
    lines = ["**%s tasarım sistemi temeli hazır**" % d.name if verified and not st["error"] else
             "**%s: temel henüz tamamlanmadı**" % d.name]
    if key:
        lines.append("Figma: https://www.figma.com/design/%s" % key)
    elif fig.get("fileName"):
        lines.append("Figma dosyası: %s" % fig["fileName"])
    if st["error"]:
        lines.append("**Dikkat:** %d kontrol hata veriyor; ayrıntılar raporun 10. bölümünde." % st["error"])
    lines += ["", "**Kurulanlar**" if verified else "**Model (Figma kurulumu henüz doğrulanmadı)**"]
    try:
        pages_doc = C.load_json(C.PAGES_FILE)
        pages = pages_doc["pages"]
        n_pages = len(pages)
        lines.append("- %d sayfa, ajans sırasıyla; hepsinin kanvası %s (%d ayraç dahil)" % (
            n_pages, str(pages_doc.get("canvas", "#111111")).upper(), sum(1 for p in pages if p.get("separator"))))
    except (C.CwError, OSError, KeyError, TypeError):
        n_pages = 0
    colls = m["collections"]
    total = sum(len(c["variables"]) for c in colls)
    lines.append("- Değişkenler: %s; toplam %d" % (" · ".join(
        "%s %d%s" % (c["name"], len(c["variables"]), " (%s)" % " / ".join(c["modes"]) if c["role"] == "theme" else "")
        for c in colls), total))
    ts, es, gs = m.get("textStyles", []), m.get("effectStyles", []), m.get("gridStyles", [])
    styles = "- Stiller: %d metin · %d efekt · %d grid" % (len(ts), len(es), len(gs))
    rt = d.checks.get("roundTrip")
    if m.get("source") == "figma-verified" and rt is not None and not rt:
        styles += "; Figma'daki %d öğe modelle birebir aynı" % (n_pages + total + len(ts) + len(es) + len(gs))
    elif rt:
        styles += "; **Figma ile model arasında %d fark var** (raporun 10. bölümü)" % len(rt)
    lines.append(styles)
    lines += ["", "**Kararlar**"] + _handoff_decisions(d)
    recs = assumption_records(d)
    if recs:
        lines += ["", "**Varsayımlarım** (%d; size sormadan seçtiklerim, nedenleri raporun 8.1 bölümünde)" % len(recs)]
        lines += _handoff_assumptions(recs)
    every = open_items(d)                # the heading counts what section 10 lists, so the two numbers agree
    items = [x for x in every if "8.1 Varsayımlar" not in x]             # the block above lists the assumptions
    roles_line = "- " + assumed_roles_line([]).split(".")[0] + "."
    items = [roles_line + " Roller yukarıdaki listede." if recs and x.startswith(roles_line) else x for x in items]
    # The naive conversion of a print-only colour is shown once, in section 10 of the report: here the colour only.
    brief = {print_only_line(c.get("name") or c.get("hex") or "?", c):
             print_only_line(c.get("name") or c.get("hex") or "?", c, brief=True)
             for c in d.identity() if c.get("role") == "print-only"}
    items = [brief.get(x, x) for x in items]
    room = HANDOFF_OPEN_MAX - (1 if st["error"] else 0)
    # A rule that waits for the designer's yes is the one item that needs an answer: it is never left behind the cap.
    items = sorted(items, key=lambda x: not _is_pending_rule(x))
    if items:
        lines += ["", "**Açık konular** (%d%s)" % (len(every), "; tümü raporun 10. bölümünde"
                                                   if len(every) > room else "")]
        lines += [_cut(x, 280) for x in items[:room]]
    lines += ["", "**Dosyalar**",
              "- Tailwind CSS: %s" % _code(d.out_file),
              "- Rapor: %s (yerleşim kuralları 4., tip ölçeği 5., örnek Tailwind sınıfları 7. bölümde)"
              % _code(REPORT_NAME),
              "", "Bileşenleri, header'ı ve footer'ı bu temelin üzerine siz tasarlayacaksınız. Figma'da bir değeri "
                  "değiştirirseniz \"Figma'yı güncelledim, CSS'i yenile\" demeniz yeterli."]
    return "\n".join(lines).rstrip() + "\n"


def handoff_text_lines(text):
    """The lines of a hand-off that hold text (what HANDOFF_MAX_LINES counts)."""
    return [ln for ln in text.splitlines() if ln.strip()]


def _notes(d):
    """The sidecar's notes (Turkish, from cw_model), inside section 8 (defect 16: never after the last section)."""
    notes = [str(s) for s in d.sidecar.get("notes") or []]
    return (["", "Notlar:", ""] + ["- " + s for s in notes]) if notes else []


def build_report(spec, built=None, answers=None, sidecar=None, checks=None, date=None, css_path=None,
                 meta_path=None):
    """(report text in Turkish Markdown, Data). spec = the model; built = the Figma-confirmed model or None."""
    d = Data(spec, built=built, answers=answers, sidecar=sidecar, checks=checks, date=date, css_path=css_path,
             meta_path=meta_path)
    lines = ["# %s · Temel katman raporu" % d.name, "",
             "Bu raporu msay-design modelden, cevaplardan ve kontrollerden üretti; hiçbir sayı elle yazılmadı. "
             "Figma'daki adlar ve açıklamalar İngilizce, rapor Türkçedir.", ""]
    if not d.ctx.ok:                                             # a broken model: say why, list the checks, stop
        lines += ["**Model şemaya uymuyor; tablolar üretilemedi.** İlk hata: %s" % (
            d.ctx.schema[0] if d.ctx.schema else "?"), ""]
        for sec in (sec_summary, sec_open, sec_codes):
            lines += sec(d) + [""]
        return "\n".join(lines).rstrip() + "\n", d
    for sec in (sec_summary, sec_built, sec_colours, sec_contrast, sec_type, sec_layout, sec_tailwind, sec_defaults,
                sec_fonts, sec_open, sec_next, sec_codes):
        lines += sec(d)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n", d


# ---------------------------------------------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------------------------------------------

def selftest():
    """(ok, detail): the Client-01 fixture report has the eleven sections, Turkish text, the known ratios with two
    decimals, the type scale, the D30 finding in Turkish and the grid hint; a dark example model reports too."""
    fails, n = [], [0]

    def ok(cond, what):
        n[0] += 1
        if not cond:
            fails.append(what)
    fx = C.SKILL_DIR / "tests" / "fixtures" / "client01"
    if (fx / "model.json").exists():
        model = C.load_json(fx / "model.json")
        answers = C.load_json(fx / "answers.json") if (fx / "answers.json").exists() else None
        text, _ = build_report(model, answers=answers, date="2026-12-04")
        for t in SECTION_TITLES:
            ok(t in text, "section %s" % t)
        ok("| `text/secondary` | `surface/page` | metin | 7.81:1 | geçer |" in text, "contrast row text/secondary")
        ok("| `text/tertiary` | `surface/muted` | metin | 4.35:1 | yerleşim kuralı: bu yüzeyde kullanılmaz |" in text,
           "placement row")
        ok("Büyük metin eşiği: Figma'da 32px ve üstü" in text, "large-text threshold")
        ok("| Display/XL | Google Sans Flex | 500 | 192/176 · 12rem |" in text, "type row")
        ok("1200×480: Body/SM 10.5px görünüyor, 11px tabanının altında" in text, "D30 finding in Turkish")
        ok(all(ch in text for ch in "ğşıüöç"), "Turkish characters")
        ok('@import "./tokens/client01-theme.css";' in text, "Tailwind import")
        ok("`grid grid-cols-4 tablet:grid-cols-8 desktop:grid-cols-12`" in text, "grid hint from the model")
        body, _, appendix = text.partition(APPENDIX_TITLE)
        ok(not [ln for ln in body.splitlines() if C.internal_codes(ln)], "an internal code before the appendix")
        ok(all("| %s | " % k in appendix for k, _ in TR_RULES) and "| T-C13 | Ekrandaki boyut sırası | hata" in appendix,
           "the appendix lists the rules and the checks")
        hand = build_handoff(Data(model, answers=answers, date="2026-12-04"))
        ok(len(handoff_text_lines(hand)) <= HANDOFF_MAX_LINES and "henüz tamamlanmadı" in hand
           and not C.internal_codes(hand), "the hand-off of a model with failing checks")
    ok(approximate_hex({"from": "CMYK", "hex": None, "original": "CMYK 70/20/95/10"}) == "#45B80B"
       and approximate_hex({"from": "CMYK", "hex": "#45B80B", "original": "CMYK 70/20/95/10"}) is None,
       "the naive conversion of a print-only colour")
    ok(default_source_label("density:airy") == "yoğunluğa göre (Ferah)" and
       shown_defaults([{"path": "overrides", "value": []}, {"path": "deferred", "value": ["motion"]}]) ==
       [{"path": "deferred", "value": ["motion"]}], "the defaults table")
    ok(_cut("bir iki üç dört beş", 14) == "bir iki üç …" and _cut("kısa", 14) == "kısa", "a long line is cut at a word")
    try:
        import cw_tailwind as T
        text, _ = build_report(T.example_model(dark=True), date="2026-12-04")
        ok("## 11. Sonraki adımlar" in text and "### 4.2 Dark" in text, "example dark model")
    except Exception as e:
        fails.append("example model: %s: %s" % (type(e).__name__, e))
    return not fails, "%d checks, %d failed%s" % (n[0], len(fails), (": " + "; ".join(fails[:4])) if fails else "")


# ---------------------------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(prog="cw_report.py", description="Write FOUNDATION-REPORT.md (Turkish) from the "
                                 "model, the Figma-confirmed model, answers.json, the report sidecar and the checks.")
    ap.add_argument("model", nargs="?", help="model.json (the spec)")
    ap.add_argument("figma_model", nargs="?", help="figma-model.json (tables and checks then come from it)")
    ap.add_argument("--answers", help="answers.json (default: next to MODEL, when present)")
    ap.add_argument("--sidecar", help="the modules' report data, format %s (default: %s next to MODEL)" % (
        SIDECAR_FORMAT, SIDECAR_NAME))
    ap.add_argument("--checks", help="a cw_check.py --out JSON file (default: run the checks now)")
    ap.add_argument("--css", help="the generated theme CSS for TW-C (default: the codegen outFile next to MODEL)")
    ap.add_argument("--out", help="report path (default: %s next to MODEL)" % REPORT_NAME)
    ap.add_argument("--date", help="report date, YYYY-MM-DD (default: today)")
    ap.add_argument("--handoff", help="hand-off message path (default: %s next to the report)" % HANDOFF_NAME)
    ap.add_argument("--no-handoff", action="store_true", help="write the report only")
    ap.add_argument("--selftest", action="store_true", help="run the module selftest")
    a = ap.parse_args(argv)
    if a.selftest:
        good, detail = selftest()
        print(("PASS " if good else "FAIL ") + detail)
        return 0 if good else 1
    if not a.model:
        ap.print_usage(sys.stderr)
        print("error: give a model file (or --selftest)", file=sys.stderr)
        return 2
    base = Path(a.model).resolve().parent
    try:
        spec = K._load(a.model, "model")
        built = K._load(a.figma_model, "Figma model") if a.figma_model else None
        answers = C.load_json(a.answers) if a.answers else _load_optional(base / "answers.json")
        sidecar = C.load_json(a.sidecar) if a.sidecar else _load_optional(base / SIDECAR_NAME)
        if sidecar is not None and (not isinstance(sidecar, dict) or
                                    sidecar.get("format", SIDECAR_FORMAT) != SIDECAR_FORMAT):
            raise C.CwError("sidecar: expected format %s" % SIDECAR_FORMAT)
        checks = C.load_json(a.checks) if a.checks else None
        if checks is not None and (not isinstance(checks, dict) or checks.get("format") != CHECKS_FORMAT):
            raise C.CwError("--checks: expected a cw_check.py --out file (format %s)" % CHECKS_FORMAT)
        if a.date and not re.match(r"^\d{4}-\d{2}-\d{2}$", a.date):
            raise C.CwError("--date must be YYYY-MM-DD")
    except (C.CwError, OSError, ValueError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    out_file = ((built or spec).get("codegen") or {}).get("outFile")
    css = Path(a.css) if a.css else (base / out_file if out_file else None)
    css_path = str(css) if css and css.exists() else None
    meta = Path(str(css) + ".meta.json") if css else None
    meta_path = str(meta) if meta and meta.exists() else None
    text, d = build_report(spec, built=built, answers=answers, sidecar=sidecar, checks=checks, date=a.date,
                           css_path=css_path, meta_path=meta_path)
    out = Path(a.out) if a.out else base / REPORT_NAME
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:   # Path.write_text(newline=) needs Python 3.10
        fh.write(text)
    handoff = "not written"
    if not a.no_handoff and d.ctx.ok:
        hand = build_handoff(d)
        hpath = Path(a.handoff) if a.handoff else out.parent / HANDOFF_NAME
        hpath.parent.mkdir(parents=True, exist_ok=True)
        with open(hpath, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(hand)
        handoff = "%s (%d lines of text)" % (hpath.name, len(handoff_text_lines(hand)))
    s = d.checks["summary"]["byStatus"]
    print("wrote %s (%d lines, %d bytes); checks: %d error, %d warn; answers: %s; sidecar: %s; css: %s; hand-off: %s"
          % (out, text.count("\n"), len(text.encode("utf-8")), s["error"], s["warn"], "yes" if answers else "no",
             "yes" if d.sidecar else "no", "yes" if css_path else "no", handoff))
    return 1 if s["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
