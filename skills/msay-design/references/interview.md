# Interview: the Turkish question bank

How the skill talks to the designer: the order of the conversation, the exact Turkish wording, the skip logic, how
reference sites become signals, the message formats, and how every answer lands in `answers.json`.

The instructions are English; every text in quotes or in a template is what the designer reads, in Turkish.

## Contents

1. Principles
2. Order of the conversation
3. Round 0: one chat message
4. Skip logic
5. Reference sites → signals
6. Identity colours: the confirmation table
7. Round 1: tone, corners, density, weight
8. Round 2: icons, dark mode, status, contrast, action and link colour
9. Without a question tool: one numbered message
10. The preview message
11. The hand-off message
12. Answer → `answers.json` mapping
13. Fonts: files, availability and stand-ins
14. Short messages during the run

---

## 1. Principles

- **Turkish, formal and short.** Use "siz", plain professional Turkish and correct characters (ç ğ ı İ ö ş ü). Keep
  English design terms the designer uses anyway (variables, token, dark mode, Tailwind) and keep token names, file
  names and CSS as they are. Numbers keep the dot decimal of Figma and CSS (1.5px, 4.5:1).
- **Ask only what is missing.** Never ask what the prompt, an earlier answer or the identity document already settled
  (section 4). Asking again reads as not listening.
- **Recommend.** In every question, the recommended option comes first and its label ends with "(Önerilen)". The
  recommendation comes from, in this order:
  1. the prompt or the identity document;
  2. the reference-site signals (section 5);
  3. the tone defaults (section 5.4);
  4. the agency default: Client-01's answer, the anchor of every option scale (`cw_common.ANCHOR`), except for the
     three fields the owner set on 2026-12-07: the greys are tinted toward the brand colour (`neutral: brand`), and
     the primary button and the links take the brand colour (`actions.primary: brand`, `links: brand`).

  Say where a recommendation comes from when it is not the agency default, for example "referans sitelerinize göre".
- **Never name another project to the designer.** Client-01 is the agency's own reference project and appears in these
  instructions only. No question, option label, option description, preview or message names it (or any other
  client project): the designer is offered the choice itself, not a comparison with someone else's work.
- **Never invent identity.** Brand colours and fonts come from the designer or the document. If the designer is unsure
  about fonts, offer two or three pairs that suit the tone and let them choose.
- **Pre-approved mode.** When the designer says "soru sorma", "sormadan ilerle", "önerilerinle ilerle",
  "önerilenlerle ilerle" or "önizlemeyi onaylıyorum", ask nothing that has a recommended option. The designer may
  write to you in either register: "sormadan ilerleyin" and "önerilerinizle ilerleyin" count the same. What you
  write yourself is the formal form, also when you quote the phrase to them (section 3). Write the recommended
  value into `answers.json` and add an `assumptions` entry for it (section 12): the preview, the report and the
  hand-off list those entries, and a value without one is shown as the designer's own answer. A colour role nobody
  confirmed keeps `confirmed: false`. The blockers in SKILL.md still stop you.
- **Two tones.** When the designer names two tones ("editoryal ve sıcak"), take the first as `direction.tone` and add
  the other to `direction.keywords`. The second tone may still tip a signal, for example a warm neutral.

## 2. Order of the conversation

1. Round 0, one chat message (section 3), only if something there is missing.
2. Reference sites are read (section 5). The identity document is read, and its colours are confirmed (section 6).
3. The questions, question tool (sections 6 to 8). The open questions form **one queue**, in this order:
   1. the identity follow-ups of section 6 that apply, in the order of its table: Renk rolleri, Marka payı, Ekran
      rengi (one per colour that needs it), Renk eşleme (one per described colour);
   2. section 7: Ton, Köşeler, Yoğunluk, Ağırlık;
   3. section 8.1: İkonlar, Koyu tema, Durumlar, Kontrast;
   4. section 8.2: Ana buton, Linkler, Nötrler, Font çifti, Yedek font.

   Drop every question that is already answered and pack the rest into calls of up to four each, whatever their
   section: five open questions take two calls, not three, and an identity follow-up shares its call with the
   questions of section 7. Never move a question to another place in the queue, and never give the follow-ups a
   call of their own while the first call has room.

   The first question of the first call, whichever question that is, gets one more option, last: "Kalan her şeyde
   önerilerinizle ilerleyin" ("Her açık soruda önerilen seçenek kullanılır; varsayımları sonda listelerim"). When
   the designer picks it, switch to pre-approved mode (section 1) for every question left, that first question
   included: it takes its recommended option too. The tool shows four options at most: on a question that already
   has four, the proceed option takes the fourth place and the question's last option stays reachable through
   "Diğer" (for Ton, section 7 says which tones are shown).

   Example: one typed brand colour, one font, two reference sites, nothing else decided. "Renk rolleri" is skipped
   (section 6), so the queue is Marka payı, Ton, Köşeler, Yoğunluk, Ağırlık, İkonlar, Koyu tema, Durumlar, Kontrast,
   Ana buton, Linkler: call 1 = Marka payı (with the proceed option), Ton, Köşeler, Yoğunluk; call 2 = Ağırlık,
   İkonlar, Koyu tema, Durumlar; call 3 = Kontrast, Ana buton, Linkler.
4. `answers.json` is written, the model is derived, the preview is shown (section 10) and approved.
5. Build, verify, export, hand-off (section 11).

Without a question tool, the same queue goes into one numbered message (section 9).

## 3. Round 0: one chat message

Send it when any of the five items is missing. Drop the items that are already answered and number the rest from 1.

**Opening line**

- Nothing is known yet:
  > Merhaba! Projeniz için MSAY tasarım sistemi temelini kuracağım: Figma'da değişkenler (variables), metin,
  > efekt ve grid stilleri ile ajansın sayfa yapısı. Başlamadan önce birkaç bilgiye ihtiyacım var:
- Some items are known: summarise them in one line first.
  > {Proje} için şunları not aldım: {kısa özet}. Eksik kalan birkaç bilgi var:

**The items**

> 1. **Proje adı:** Figma dosyasının ve CSS dosyasının adında kullanılacak.
> 2. **Figma dosyası:** Ajans organizasyonunda yeni bir dosya mı açayım, yoksa mevcut bir dosyaya mı kurayım?
>    Mevcutsa linkini paylaşın.
> 3. **Kurumsal kimlik:** Kurumsal kimlik kılavuzu (PDF ya da görsel) varsa ekleyin veya dosya yolunu yazın. Yoksa
>    marka renklerini HEX, RGB, CMYK ya da Pantone olarak yazmanız yeterli.
> 4. **Fontlar:** Başlıklarda, metinlerde ve varsa rakam ya da kod alanlarında hangi fontlar kullanılacak? Font adı
>    yeterli; kurumsal bir font ise dosyasını da ekleyebilirsiniz.
> 5. **Referans siteler:** Tasarım yönünü gösteren 2–3 web sitesi.

**Closing line**

- When the colours are missing (item 3 is asked):
  > Renkler olmadan kuruluma başlayamam; fontlarda kararsızsanız tona uygun birkaç seçenek önerebilirim. Diğer
  > konularda size önerilerle döneceğim. Kalan her şeyde önerilerimle ilerlememi isterseniz "önerilerinizle
  > ilerleyin" yazmanız yeterli.
- When the colours are known:
  > Fontlarda kararsızsanız tona uygun birkaç seçenek önerebilirim. Diğer konularda size önerilerle döneceğim. Kalan
  > her şeyde önerilerimle ilerlememi isterseniz "önerilerinizle ilerleyin" yazmanız yeterli.

When the Figma connector or Python is missing (SKILL.md step 0), add one line at the end:

> Not: {Figma bağlantısı / Python} henüz hazır görünmüyor. Kuruluma geçmeden önce {kısa talimat}.

## 4. Skip logic

An answer counts as given when the prompt, an earlier reply or the identity document says it. Typical cues:

| Field | Counts as answered when | Examples |
|---|---|---|
| `project.name` | The prompt names the project or the brand | "Kavruk için…", "Paralel adında…" |
| `project.figma.mode` | "yeni dosya", "taslaklarda yeni dosya aç" → new; a figma.com link → existing | "Ajans taslaklarında yeni dosya aç" |
| `brand.colors` | A document is attached, or colour values are given | "ana renk #2E5BFF, ikincil #00C2A8" |
| `fonts` | Families are named per role | "başlıklarda Fraunces, metinlerde Kavruk Sans" |
| `direction.references` | URLs or site names are given | "referans linear.app ve vercel.com" |
| `direction.tone` | A tone word: minimal, sade, editoryal, dergi, teknik, veri, sıcak, samimi, eğlenceli, oyunbaz | "ton editoryal ve sıcak" |
| `shape` | köşeli, keskin, yumuşak köşe, yuvarlak, hap buton | "butonlar hap şeklinde" |
| `density` | yoğun, sıkı, tablo, panel, dashboard → compact; ferah, nefes alan → airy | "teknik ve yoğun bir arayüz" |
| `weight` | ince, hafif → lighter; kalın, güçlü → bolder | "yazılar ince olsun" |
| `icons.library` | A library name | "ikonlar Lucide" |
| `theme.dark` | "koyu tema (da) lazım" → true; "koyu tema yok" → false | "Koyu tema da lazım" |
| `status.set` | başarı, uyarı, bilgi, durum renkleri → full | "başarı, uyarı ve bilgi renkleri de olsun" |
| `contrast.target` | "AAA" | "AAA hedefliyoruz" |
| `actions.primary`, `links` | "butonlar marka renginde", "linkler mavi" | |

The identity document often answers the fonts (its corporate typeface), the colours with their roles (paper and ink
included), the tone ("marka kişiliği") and how much of a view the brand colour may cover. Read those parts before
asking.

**What a statement in the identity document counts for.** This is about the fields of the table above; the colours
and their roles follow section 6, the fonts section 13.

- **An explicit statement is an answer.** The document names the thing the question asks about, and its words map
  to one option without interpretation: "keskin köşeler yerine hafif yumuşak köşeler" → Köşeler: Yumuşak köşeler;
  "marka rengi yüzeylerin en fazla %10'unu kaplar" → Marka payı: Az, vurgu olarak; "koyu tema kullanılmaz" → Koyu
  tema: Hayır, yalnız açık. Write the value into `answers.json`, do not ask the question, and keep its source: the
  document, the page and the words. The preview message lists it with that source under "Kılavuzdan aldıklarım"
  (section 10), where the designer can change it before approving. It gets no `assumptions` entry: the designer
  approves it in the preview, with its source in front of them.
- **A vague or indirect statement only ranks the options.** A mood, an adjective or an image that fits more than
  one option ("sıcak, sakin ve özenli", "zanaat markaları hissi", a photo of rounded packaging) moves an option to
  the recommended place, as a reference-site signal does (section 1), and the question is still asked. When you
  cannot tell which of the two a sentence is, it is vague.
- **Pre-approved mode shows no preview for approval,** so there a value taken from the document, explicit or vague,
  is an assumption like every other value the designer did not decide: write it with an `assumptions` entry whose
  reason names the document and the page ("Kılavuz, s. 3: hafif yumuşak köşeler").
- If the page is no longer known when you write the preview, read the document again. Never guess a page.

## 5. Reference sites → signals

Reference sites give **signals**. A signal pre-selects an option in rounds 1 and 2. It never becomes a token by itself
(BLUEPRINT 3.1).

### 5.1 Reading a site

Reply first, then read. Before the first fetch, tell the designer what you are doing (section 14): "Referans
sitelerinize bakıyorum; birkaç dakika sürebilir." When round 0 is still open, send round 0 first and read the sites
while you wait for the answer.

**Budget, per site:** one fetch of the page, and at most one more request for its main stylesheet when the page alone
does not show the type and the colours. That is all: no retry, no second page of the site, no other service (a search
engine, an archive, a reader or screenshot proxy). A site that gives nothing within the budget is handled by step 2.

1. Fetch the page (WebFetch, or the web tool you have). Look at what it shows:
   - the type: serif or sans, size contrast, weight;
   - the corners of cards, images and buttons;
   - the spacing and how much sits in one view;
   - the greys and backgrounds;
   - the imagery;
   - whether it is a product UI or a reading site.
2. If the fetch fails or shows only text, use only what you reliably know about the site and record those signals as
   an assumption (`direction.references[<i>].signals`, with the reason "site ölçülemedi"). If you know nothing,
   record no signals for it and say so. Never present a guess as a measurement.
3. Record each signal as one of its option values, or `null` when unclear:

   ```json
   {"url": "https://…", "signals": {"tone": "editorial", "corner": "sharp", "control": "square",
     "density": "airy", "weight": "standard", "neutral": "warm"}}
   ```

### 5.2 Cues for each signal

| Signal | Value | Cues on the site |
|---|---|---|
| tone | `minimal` | Few colours, lots of white space, product imagery, a plain sans, little ornament |
| tone | `editorial` | Magazine layout, large (often serif) headlines, long reading, photography, captions and rules |
| tone | `technical` | Product UI, dashboards, tables, code samples, monospaced figures, dense navigation |
| tone | `warm` | Cream or earthy backgrounds, friendly photography, soft type; food, hospitality, lifestyle |
| tone | `playful` | Bright multi-colour palettes, illustration, bouncy shapes, bold rounded type |
| corner | `sharp` | Square images and cards; corners about 0–4px |
| corner | `soft` | Small rounding, about 6–12px on cards |
| corner | `round` | Clearly rounded cards and media, about 16px and more |
| control | `square` | Rectangular buttons and inputs |
| control | `rounded` | Buttons with small or medium rounding |
| control | `pill` | Fully rounded buttons |
| density | `airy` | Large section gaps, few items per view, generous margins |
| density | `balanced` | An ordinary marketing-site rhythm |
| density | `compact` | Many items per view, small type, tight rows, tables |
| weight | `lighter` | Light body text, delicate headlines |
| weight | `standard` | Regular body text, medium or semi-bold headings |
| weight | `bolder` | Heavy headlines, bold labels |
| neutral | `pure` | True greys on white |
| neutral | `warm` | Cream, beige, stone greys |
| neutral | `cool` | Bluish or slate greys, cool whites |

### 5.3 Combining sites

- For each signal, take the value most sites share. On a tie, take the tone default (5.4); if that does not break the
  tie, take Client-01's value.
- What the designer says always wins over a signal.
- `neutral`: when the identity defines paper or ink colours, recommend `auto`, so the greys follow the identity
  (D22). Otherwise recommend `brand`: the greys carry the hue of the brand colour (the owner's decision of
  2026-12-07). `warm`, `cool` and `pure` stay as options and are recommended only when the designer or the identity
  document asks for them.

### 5.4 Tone defaults (used when neither the designer nor the sites settle a field)

| Tone | corner | control | density | weight | neutral |
|---|---|---|---|---|---|
| minimal (Client-01) | round | pill | balanced | lighter | brand |
| editorial | sharp | square | airy | standard | brand |
| technical | soft | rounded | compact | standard | brand |
| warm | soft | rounded | balanced | standard | brand |
| playful | round | pill | balanced | bolder | brand |

If no tone is known either, recommend round, pill, balanced and lighter (Client-01's answers), with the neutral `brand`.

### 5.5 Telling the designer

One or two lines before round 1:

> Referans sitelerinize baktım: {site 1} {kısa izlenim}, {site 2} {kısa izlenim}. Bu yüzden önerilen seçenekleri
> {ton}, {köşe}, {yoğunluk} yönünde işaretledim; isterseniz değiştirebilirsiniz.

If a site could not be read:

> {site} sayfasını açamadım; önerileri diğer referanslara göre yaptım.

## 6. Identity colours: the confirmation table

Show this after reading the document, or after the designer types colour values. Values in braces are placeholders.

> Kurumsal kimlik kılavuzundan {N} renk çıkardım (s. {sayfalar}). Ekran değerlerini kılavuzdaki HEX ve RGB
> değerlerinden birebir aldım; rolleri kılavuzdaki kullanım notlarına göre önerdim:
>
> | Renk | Baskı değerleri | Ekran değeri | Kaynak | Önerilen rol |
> |---|---|---|---|---|
> | {ad} | Pantone {kod} · CMYK {c/m/y/k} | {#RRGGBB} | Kılavuzdaki HEX (s. {n}) | Ana marka rengi |
> | {ad} | CMYK {c/m/y/k} | {#RRGGBB} | Kılavuzdaki RGB (s. {n}) | Mürekkep (metin ve koyu zemin) |
> | {ad} | CMYK {c/m/y/k} | — | Kılavuzda ekran değeri yok | Yalnız baskı |

**Role labels** (the last column):

| Role | Label |
|---|---|
| `brand` | Ana marka rengi |
| `accent` | İkincil vurgu rengi |
| `paper` | Kâğıt (sayfa zemini) |
| `ink` | Mürekkep (metin ve koyu zemin) |
| `print-only` | Yalnız baskı (ekranda kullanılmaz) |

**Source labels** (the "Kaynak" column):

- Kılavuzdaki HEX (s. {n})
- Kılavuzdaki RGB (s. {n})
- Sizin yazdığınız değer
- Pantone'dan önerilen yaklaşık değer (onayınız gerekli)
- CMYK'den basit dönüşüm (yaklaşık)
- Kılavuzda ekran değeri yok (a print-only colour: no screen value is shown or stored)
- Siteden alındı
- Tarif edildi ("{kelime}")

**Notes under the table**, only those that apply:

> - {ad} ekranda kullanılacak, ama kılavuzda yalnız CMYK değeri var. Yaptığım dönüşüm yaklaşıktır; resmi HEX
>   değerini marka sahibinden isteyin. Raporda da bu not yer alacak.
> - Yalnız baskı renkleri ekran paletine girmez ve ekran değeri almaz; raporun açık konularında yaklaşık ekran
>   karşılığıyla birlikte listelenir.
> - Kılavuzdaki ekran değerleri birebir korunur; Tailwind renklerine yaklaştırılmaz.

**A print-only colour has no screen value.** In `answers.json` its `hex` stays `null`, whatever its CMYK or Pantone
value would convert to: do not run the conversion for it, and never show or store a converted value
(`cw_common.py validate` refuses one). `cw_report.py` computes the naive conversion from the CMYK numbers of
`original` and prints it in one place only, the report's open items, marked "yaklaşık". `confirmed` follows the rule
of every other colour: `true` only when the designer confirmed the role.

**Follow-up questions** (question tool; ask only those that apply). They head the question queue of section 2 in the
order of this table, right after the confirmation table, and share the first call with the first questions of
section 7; without a question tool they are the first numbered questions (section 9).

| Header | Question | Options (recommended first) | Field |
|---|---|---|---|
| `Renk rolleri` | "Renk rolleri tablodaki gibi doğru mu?" | **Evet, doğru (Önerilen)**: Tablodaki rollerle devam ederim · **Değiştireceğim**: Hangi rengin rolünü değiştireceğinizi yazın | `brand.colors[].role`, `confirmed` |
| `Marka payı` | "Marka rengi bir ekranın ne kadarında yer alsın?" | **Az, vurgu olarak**: Ekranın yaklaşık %10'u, küçük vurgular · **Orta**: Vurgu bölümlerinde ve öne çıkan alanlarda da · **Baskın**: Geniş alanlarda ana zemin rengi olarak | `brand.accentShare` |
| `Ekran rengi` | "{ad} için kılavuzda ekran değeri yok. Önerdiğim yaklaşık değer {#RRGGBB}. Ne yapalım?" | **Yaklaşık değerle başla**: {#RRGGBB} kullanılır, resmi değer rapora not edilir · **HEX değerini vereceğim**: Resmi ekran değerini yazın | `hex`, `exact: false` |
| `Renk eşleme` | "'{kelime}' için Tailwind v4'teki en yakın rengi ({aile}-{adım}, {#RRGGBB}) kullanayım mı?" | **Evet, Tailwind rengi**: Paletle birebir uyumlu · **Hayır, HEX vereceğim**: Kendi değerinizi yazın | `hex`, `from: described` |

In the call, the first option of every follow-up is the recommended one and its label ends with "(Önerilen)", as in
sections 7 and 8: "Az, vurgu olarak (Önerilen)", "Yaklaşık değerle başla (Önerilen)", "Evet, Tailwind rengi
(Önerilen)". For "Marka payı" the recommended share moves to the first place (see below).

`confirmed` turns `true` only with the designer's "Evet, doğru", or when they gave the colour with its role themselves
("marka rengimiz #FF6900"). When "Renk rolleri" is not asked (pre-approved mode), the roles you read from the
document stay `confirmed: false`, and each one is an `assumptions` entry (`brand.colors[<i>].role`).

**When to skip a follow-up.**
- "Renk rolleri": ask it only when you proposed at least one role (from a document's usage notes, from a site, from
  the order of the colours). Skip it when the designer gave every role themselves. A single typed colour is the brand
  colour: with one HEX and nothing else, record `role: brand`, `confirmed: true`, and ask nothing about roles.
- "Marka payı": skip it when the prompt or the document's usage notes already give the share.
- "Ekran rengi": only for a colour that is used on screen and has no HEX or RGB value; never for a print-only colour.
- "Renk eşleme": only for a colour given as a word or picked from a site.

Recommend the share from the document's usage notes ("geniş alanlarda", "yalnız vurgu"). Without them, recommend
"Az, vurgu olarak". Ask "Renk eşleme" only for colours given as words or picked from a site (D20); typed and
documented values are never snapped.

## 7. Round 1: tone, corners, density, weight

Four questions. They follow the identity follow-ups in the queue of section 2 and share their calls with whatever
is open before and after them; they are not a call of their own. For each question, the recommended option comes
first, its label ends with "(Önerilen)", and the others follow in the order listed. The tool adds "Diğer" (Other) by
itself.

**1. Ton**, header `Ton`, field `direction.tone`.
Question: "Arayüzün genel tonu hangisine daha yakın?"

| Label | Description | Value |
|---|---|---|
| Minimal | Az renk, bol boşluk, sade tipografi | `minimal` |
| Editoryal | Dergi düzeni, büyük başlıklar, okuma odaklı sayfalar | `editorial` |
| Teknik | Ürün arayüzü, tablo ve veriler, net hiyerarşi | `technical` |
| Sıcak | Samimi ve yumuşak; krem ve toprak tonları | `warm` |
| Eğlenceli | Canlı renkler, oyunbaz biçimler, güçlü yazı | `playful` |

The tool shows four options. Rank them by the evidence, not by the table:

1. the recommended tone (section 1), with "(Önerilen)";
2. the tones the evidence supports, strongest first: a second tone the designer named (`direction.keywords`), then
   each reference site's `tone` signal in the order the sites were given, then the tones single cues point to (the
   table below);
3. the remaining tones in table order.

The fifth tone stays reachable through "Diğer". A tone the evidence supports is never left behind "Diğer" while a
tone without support is shown. When Ton is the first question of the first call, the proceed option of section 2
takes the fourth place: show the first three tones of the ranking.

| Cue | Supports |
|---|---|
| A site's `neutral` signal is `warm`, or the identity has a cream or earth-toned paper colour | Sıcak |
| A site's `density` signal is `compact`, or the brief is a product UI, a dashboard or a tool | Teknik |
| Large serif headlines on a site, or the brief is a magazine, a portfolio or a studio site | Editoryal |
| The brief asks for few colours and a lot of white space ("sade", "yalın") | Minimal |
| Several saturated colours on a site, or the brief is for children, games or a festival | Eğlenceli |

Example: an architecture studio names aesop.com (editorial, warm neutral) and kinfolk.com (editorial). The options
are Editoryal (Önerilen), Sıcak, Minimal, Teknik; Eğlenceli stays behind "Diğer". As the first question of the first
call they are Editoryal (Önerilen), Sıcak, Minimal and the proceed option. In the numbered message of section 9
every tone is listed, in the same order.

**2. Köşeler**, header `Köşeler`, fields `shape.corner` and `shape.control`.
Question: "Kartlar ve butonlar ne kadar yuvarlak olsun?"

| Label | Description | corner | control |
|---|---|---|---|
| Yuvarlak kart, hap buton | Kartlar belirgin yuvarlak, butonlar tam yuvarlak | `round` | `pill` |
| Yumuşak köşeler | Kartlar ve butonlar hafif yuvarlatılmış | `soft` | `rounded` |
| Keskin köşeler | Kartlar ve butonlar köşeli, net hatlar | `sharp` | `square` |
| Yumuşak kart, hap buton | Kartlar hafif yuvarlak, butonlar tam yuvarlak | `soft` | `pill` |

If the recommended pair is not one of these four (for example sharp cards with pill buttons), put it first with a
label in the same style ("Keskin kart, hap buton") and drop the last option. Any other pair comes through "Diğer";
map the designer's words to the two fields.

**3. Yoğunluk**, header `Yoğunluk`, field `density`.
Question: "Boşluk ve yoğunluk nasıl olsun?"

| Label | Description | Value |
|---|---|---|
| Dengeli | Standart ritim | `balanced` |
| Ferah | Bölümler arasında geniş boşluk, ekranda daha az öğe | `airy` |
| Yoğun | Sık satırlar, küçük kontroller; tablo ve paneller için | `compact` |

**4. Ağırlık**, header `Ağırlık`, field `weight`.
Question: "Yazı ağırlığı nasıl olsun?"

| Label | Description | Value |
|---|---|---|
| Bir kademe ince | Her rolde standarttan bir kademe hafif; metinler 300 | `lighter` |
| Standart | Metinler 400, başlıklar 500 | `standard` |
| Bir kademe kalın | Her rolde standarttan bir kademe kalın; güçlü başlıklar | `bolder` |

## 8. Round 2: icons, dark mode, status, contrast, action and link colour

Round 2 has six standing questions (8.1 and the first two of 8.2) and three that join only when their condition
holds: Nötrler, Font çifti and Yedek font. They continue the queue of section 2 after round 1: skip the questions
already answered and pack the rest four to a call, together with whatever is left of round 1. The two halves below
are groups of questions, not calls.

### 8.1 Round 2a: icons, dark mode, status, contrast

**1. İkonlar**, header `İkonlar`, fields `icons.library`, `icons.style`, `icons.strokeWidth`.
Question: "Hangi ikon kütüphanesini kullanacaksınız?"

| Label | Description | library | style | strokeWidth |
|---|---|---|---|---|
| Lucide | Çizgi ikonlar; 24px ızgara, 2px çizgi, geniş set | `lucide` | `outline` | 2 |
| Phosphor | Altı ağırlık; regular 1.5px çizgi, yumuşak karakter | `phosphor` | `regular` | 1.5 |
| Heroicons | Tailwind ekibinin seti; outline 1.5px çizgi | `heroicons` | `outline` | 1.5 |
| Material Symbols | Google'ın değişken ikon fontu; dolgu ve ağırlık ayarı | `material-symbols` | `outlined` | null |
| Tabler | Çizgi ikonlar; 24px, 2px çizgi, çok geniş set | `tabler` | `outline` | 2 |
| Remix Icon | Çizgi ve dolu sürümler; 24px ızgara | `remix` | `line` | null |
| Özel çizim | Projeye özel çizilen ikonlar | `custom` | ask | ask |

- Recommend the library the designer or the references name; otherwise Lucide (`DEFAULT_ANSWERS`).
- The tool shows the recommended one plus three more from the top of the table. The rest stay reachable through
  "Diğer".
- For `custom`, ask the drawing style (çizgi ya da dolu) and the stroke width at 24px.
- The library itself is never installed or drawn; it only sets `icon/size/*` and `icon/stroke-width` (D14).

**2. Koyu tema**, header `Koyu tema`, field `theme.dark`.
Question: "Koyu tema (dark mode) olacak mı?"

| Label | Description | Value |
|---|---|---|
| Hayır, yalnız açık | Theme tek mod: Light | `false` |
| Evet, açık ve koyu | Theme iki mod: Light ve Dark; kontrast iki modda da ölçülür | `true` |

Recommend "Evet" only when the brief or the references are dark-first.

**3. Durumlar**, header `Durumlar`, field `status.set`.
Question: "Hangi durum renkleri gerekli?"

| Label | Description | Value |
|---|---|---|
| Yalnız hata | Hata metni ve hatalı alan çerçevesi | `danger` |
| Tam set | Hata, başarı, uyarı ve bilgi; form ve paneller için | `full` |

Recommend "Tam set" when the tone is technical or the brief mentions forms, panels, dashboards or an app.

**4. Kontrast**, header `Kontrast`, field `contrast.target`.
Question: "Erişilebilirlik hedefi hangisi olsun?"

| Label | Description | Value |
|---|---|---|
| WCAG AA | Metin 4.5:1, büyük metin ve arayüz öğeleri 3:1 (ajans standardı) | `AA` |
| WCAG AAA | Metin 7:1, büyük metin 4.5:1; renk seçeneklerini daraltır | `AAA` |

### 8.2 Round 2b: action and link colour, neutrals, fonts

**1. Ana buton**, header `Ana buton`, field `actions.primary`.
Question: "Ana butonlar (primary) hangi renkte olsun?"

| Label | Description | Value |
|---|---|---|
| Marka rengi | Butonlar marka renginde ({#RRGGBB}); yazı rengi kontrasta göre seçilir | `brand` |
| Mürekkep rengi | Koyu buton, açık yazı | `ink` |

"Marka rengi" is the recommended option (the owner's decision of 2026-12-07); recommend "Mürekkep rengi" only when
the designer or the identity document asks for dark buttons. Name the label colour that passes in the description,
with its ratio on the brand colour, for example
"Butonlar marka renginde (#C8552D); yazı siyah, 4.79:1". If neither black nor white text reaches 4.5:1 on the brand
colour, add "(bu renkte yazı okunurluğu düşük)" instead.

**2. Linkler**, header `Linkler`, field `links`.
Question: "Metin içindeki linkler hangi renkte olsun?"

| Label | Description | Value |
|---|---|---|
| Marka rengi | Okunur koyu marka tonu, altı çizili | `brand` |
| Metin rengi, altı çizili | Üzerine gelince marka rengi | `ink` |

"Marka rengi" is the recommended option (the owner's decision of 2026-12-07).

**3. Nötrler** (only when the sources disagree, see 5.3), header `Nötrler`, field `neutral`.
Question: "Gri tonlar hangi karakterde olsun?"

| Label | Description | Value |
|---|---|---|
| Marka tonlu | Griler marka renginin tonunu hafifçe taşır | `brand` |
| Otomatik | Kimlikteki zemin ve metin rengine göre tonlanır | `auto` |
| Saf gri | Renksiz griler | `pure` |
| Sıcak gri | Krem ve taş tonlarına yakın | `warm` |
| Soğuk gri | Mavimsi arduvaz tonları | `cool` |

**4. Font çifti** (only when no fonts are given and the designer wants options), header `Fontlar`, fields
`fonts.families` and `fonts.roles`.
Question: "Başlık ve metin için hangi font çifti olsun?"
Options: the tone's three pairs from `typography.md` §6 ("Font pairs per tone"), in that order, the first marked
"(Önerilen)"; the description names the character, for example "Fraunces / Hanken Grotesk: sıcak serif başlık, düz
grotesk metin". The tool's "Diğer" takes the designer's own fonts.

**5. Yedek font** (only when a family is not available in Figma), header `Yedek font`, field
`fonts.families[].standIn`.
Question: "{Font} Figma'da yok. Figma'da yerine hangisi görünsün? Kodda yine {Font} kullanılır."

Options: two or three families that Figma has (Google Fonts), close in class, proportions and x-height
(`typography.md`). Put the closest first, with a description such as "En yakın oranlar; nötr grotesk".
`cw_type.py standins --character <character>` lists the candidates for each character (`characterGuess` in the
`inspect` output); the font probe confirms that Figma has them.

## 9. Without a question tool: one numbered message

In claude.ai and Claude Desktop chat, put the whole queue of section 2 into one message: the identity follow-ups of
section 6 that apply come first, then the open questions of sections 7 and 8, with the neutral and stand-in
questions of 8.2 when they are open. List every option of a question (the four-option limit does not apply here).
The recommended option is a) and is marked; the others follow in table order, the tones in the ranking of section 7.

> Tasarım yönü ve birkaç ayrıntı için sorularım var. Her soruya harfle cevap verebilirsiniz (ör. "1a, 2c, 3a");
> "hepsi önerilen" yazarsanız önerilenlerle ilerlerim.
>
> 1. **Ton:** arayüzün genel tonu hangisine daha yakın?
>    - a) Minimal (Önerilen): az renk, bol boşluk, sade tipografi
>    - b) Editoryal: dergi düzeni, büyük başlıklar, okuma odaklı sayfalar
>    - c) Teknik: ürün arayüzü, tablo ve veriler, net hiyerarşi
>    - d) Sıcak: samimi ve yumuşak; krem ve toprak tonları
>    - e) Eğlenceli: canlı renkler, oyunbaz biçimler, güçlü yazı
> 2. **Köşeler:** kartlar ve butonlar ne kadar yuvarlak olsun?
>    - a) Yuvarlak kart, hap buton (Önerilen)
>    - b) Yumuşak köşeler
>    - c) Keskin köşeler
>    - d) Yumuşak kart, hap buton
> 3. **Yoğunluk:** a) Dengeli (Önerilen) · b) Ferah · c) Yoğun
> 4. **Yazı ağırlığı:** a) Bir kademe ince (Önerilen) · b) Standart · c) Bir kademe kalın
> 5. **İkonlar:** a) Lucide (Önerilen) · b) Phosphor · c) Heroicons · d) Material Symbols · e) Tabler · f) Remix Icon ·
>    g) Özel çizim
> 6. **Koyu tema:** a) Hayır, yalnız açık (Önerilen) · b) Evet, açık ve koyu
> 7. **Durum renkleri:** a) Yalnız hata (Önerilen) · b) Tam set: hata, başarı, uyarı, bilgi
> 8. **Kontrast hedefi:** a) WCAG AA (Önerilen) · b) WCAG AAA
> 9. **Ana buton rengi:** a) Marka rengi (Önerilen) · b) Mürekkep rengi
> 10. **Link rengi:** a) Marka rengi (Önerilen) · b) Metin rengi, altı çizili

The example shows the agency defaults as recommendations, with no identity follow-up open. An open follow-up takes the first
numbers and the rest moves down, for example "1. **Marka payı:** a) Az, vurgu olarak (Önerilen) · b) Orta ·
c) Baskın", then "2. **Ton:** …". Reorder each list so that the option section 1 recommends is a), keep the
one-line descriptions where the choice is not obvious, and renumber after dropping answered questions. Read
"hepsi önerilen" as accepting every recommended option.

## 10. The preview message

Show it after step 3. Take the numbers from `preview.md`; never compute or type them yourself.

> **{Proje}: önizleme**
>
> Figma'ya kurmadan önce onayınızı rica ediyorum. Ayrıntıların tamamı `preview.md` dosyasında.
>
> **Renkler ve kontrast**
> - Marka: {#RRGGBB} ({aile}/{adım}){; ikincil vurgu: …}
> - Sayfa zemini {#RRGGBB}, ana metin {#RRGGBB}, nötrler: {saf gri / {renk} tonlu}
> - Kontrol: {N} renk çifti, hedef {AA}; {geçen}/{N} geçti{, Light ve Dark modlarında ayrı ayrı}
> - Dikkat: {yalnız büyük metin kuralları, başarısız çiftler ve önerilen çözüm}
>
> **Tipografi** (px · rem; Desktop / Tablet / Mobile)
>
> | Stil | Desktop | Tablet | Mobile |
> |---|---|---|---|
> | Display/XL | {px · rem} | {px · rem} | {px · rem} |
> | Heading/XL | … | … | … |
> | Body/MD | … | … | … |
> | Label/SM | … | … | … |
>
> - Fontlar: başlık {aile}, metin {aile}{, mono {aile}}
> - Yedek font: {Font} Figma'da {yedek} olarak görünecek ({kaynak}); kodda önce {Font} gelir
> - Display ve Overline büyük harfle yazılır (ajans kuralı).
> - Türkçe metinde büyük harf için sayfada `lang="tr"` gerekir; yoksa "istanbul" yazısı "ISTANBUL" olur. Figma'nın
>   Upper dönüşümü de i'yi I yapar; Figma'da Türkçe metni doğrudan büyük harfle yazın.
> - 16px altındaki boyutlar kodda 11px'in altına inmez.
>
> **Şekil, yoğunluk, ikonlar**
> - Köşeler: {kart … · buton …}; yoğunluk: {…}; ikonlar: {kütüphane}, {16/20/24px}{, {n}px çizgi}
>
> **Kılavuzdan aldıklarım** ({n})
> - {alan}: {değer} ({belge}, s. {sayfa}: "{kılavuzdaki ifade}")
>
> **Size sormadan seçtiklerim** ({n})
> - {alan}: {değer} ({neden})
>
> **Ajans varsayılanları** (karar verilmeyen alanlar)
> - {alan}: {değer}
>
> Onaylıyor musunuz? Değiştirmek istediğiniz bir şey varsa yazmanız yeterli (ör. "ana buton marka renginde olsun").

- Show 4–6 representative type rows; the full table stays in `preview.md`.
- Leave out empty sections.
- The contrast numbers of `preview.md` add up in every mode: passed + exempt + below the threshold = pairs. The
  pairs that pass as large text only are part of "below the threshold" (the line names them in brackets): never
  count them a second time.
- **No internal codes.** Turkish text never carries a decision number or a check id (D7, UD-3, K-01, T-C13): name
  the rule in words ("ajans kuralı", "küçük metin tabanı"). The numbers live in the English Figma descriptions and in
  the report's appendix ("Ek: Kural ve kontrol kodları"). The same holds for every message, the hand-off included.
- The uppercase line and the Turkish note go together, in the wording above (`cw_common.UPPERCASE_NOTE_TR`; the
  preview, the report and the hand-off print the same sentence).
- "Kılavuzdan aldıklarım" is every answer you took from an explicit statement of the identity document without
  asking (section 4), each with the document, the page and the words, so that the designer can change it before
  approving. `preview.md` does not hold these sources: add the block yourself. They are answers, not assumptions,
  and are not repeated under "Size sormadan seçtiklerim". In pre-approved mode there is no such block.
- "Size sormadan seçtiklerim" is every `assumptions` entry of `answers.json` (the "Varsayımlar" table of
  `preview.md`); "Ajans varsayılanları" is the fields nobody decided ("Ajans varsayılanları" there). Never merge
  the two, and never write that every value came from the designer's answers.
- `{kaynak}` is the stand-in's real source, as `preview.md` gives it: "sizin seçiminiz", "size sorulmadan seçildi" or
  "{karakter} karakterine en yakın Google Fonts ailesi; önerildi, onaylayın" (`typography.md` §16).
- **Pre-approved:** replace the whole message with two or three lines:

  > Önizleme hazır ({N} renk çifti kontrol edildi, {sonuç}). Ön onayınıza dayanarak kuruluma geçiyorum.
  > Size sormadan {n} değer seçtim; hepsini nedenleriyle sonda listeleyeceğim.

## 11. The hand-off message

Show it at the end (SKILL.md step 8). `cw_report.py` writes it as `handoff.md`, next to the report and from the same
data: show that text. The cap below counts the lines of `handoff.md`. The chat message may add three things to it,
which the cap does not count, and nothing else: the Figma link when `handoff.md` has none, in an existing file the
line about what was kept (below), and in claude.ai the download paths of the files.

**At most 25 lines of text**, in five blocks: what was built, the decisions, the assumptions, the open items, the
files. Placement rules, Tailwind class names, the type scale and the list of checks are not repeated: they are in
the report (sections 4, 5, 7 and 10), and the message points there.

> **{Proje} tasarım sistemi temeli hazır**
> Figma: https://www.figma.com/design/{fileKey}
>
> **Kurulanlar**
> - 16 sayfa, ajans sırasıyla; hepsinin kanvası #111111 (3 ayraç dahil)
> - Değişkenler: Primitives {n} · Theme {n} ({Light}{ / Dark}) · Responsive {n} · Component {n}; toplam {n}
> - Stiller: {n} metin · {n} efekt · 1 grid; Figma'daki {N} öğe modelle birebir aynı
>
> **Kararlar**
> - Fontlar: başlık {aile}, metin {aile}{; Figma'da {Font} yerine {yedek} ({kaynak})}
> - Renkler: marka {#RRGGBB}, sayfa zemini {#RRGGBB} ve ana metin {#RRGGBB}; kontrast hedefi {AA}: {N} çift ölçüldü
>   ({Light}{ ve Dark}); eşiğin altındaki {n} çiftin her biri bir yerleşim kuralına bağlı{, {n} kural onayınızı
>   bekliyor} (raporun 4. bölümü)
> - Biçim: köşeler {…}, kontroller {…}; yoğunluk {…}; ikonlar {kütüphane} {stil}
> - Display ve Overline büyük harfle yazılır (ajans kuralı). Türkçe metinde büyük harf için sayfada `lang="tr"`
>   gerekir; yoksa "istanbul" yazısı "ISTANBUL" olur. Figma'nın Upper dönüşümü de i'yi I yapar; Figma'da Türkçe metni
>   doğrudan büyük harfle yazın.
>
> **Varsayımlarım** ({n}; size sormadan seçtiklerim, nedenleri raporun 8.1 bölümünde)
> - Renk rolleri: {renk} {rol}; {renk} {rol}
> - Renkler ve kontrast: {alan}: {değer}; {alan}: {değer}
> - Biçim, yoğunluk, ikonlar: {alan}: {değer}; {alan}: {değer}
>
> **Açık konular** ({n}; tümü raporun 10. bölümünde)
> - {Font} Figma'da yok; yerine {yedek} kullanılıyor. Font Figma'ya yüklenince Claude'a haber verin; fontları
>   yoklayıp temeli günceller.
> - {renk} ({CMYK}) yalnız baskı rengidir; ekranda kullanılmıyor (ayrıntı raporun 10. bölümünde).
>
> **Dosyalar**
> - Tailwind CSS: `{yol}/tokens/{slug}-theme.css`
> - Rapor: `{yol}/FOUNDATION-REPORT.md` (yerleşim kuralları 4., tip ölçeği 5., örnek Tailwind sınıfları 7. bölümde)
>
> Bileşenleri, header'ı ve footer'ı bu temelin üzerine siz tasarlayacaksınız. Figma'da bir değeri değiştirirseniz
> "Figma'yı güncelledim, CSS'i yenile" demeniz yeterli.

- **The cap is 25 lines of text**, blank lines aside (`cw_report.HANDOFF_MAX_LINES`). The assumptions take one line
  per group, every entry named with its value, and the reasons stay in section 8.1 of the report. At most three open
  items are shown, a rule that still waits for the designer's approval first; the heading gives the total and points
  to section 10.
- Without the script (a hand-written hand-off after a partial run), keep the same blocks, the same cap and the same
  wording.
- "Varsayımlarım" names every entry of `answers.json` `assumptions` with its value, grouped onto a few lines (the
  colour roles; colours and contrast; shape, density and icons; fonts; the rest). The reasons are in section 8.1 of
  the report, and the heading says so. Leave the block out only when the list is empty, and "Açık konular" when
  nothing else is open: the report's open item about the assumptions is this block, so it is counted in the heading
  of "Açık konular" and not repeated under it.
- Say nothing the files do not back. With an entry in `assumptions`, never write that every value came from the
  designer; a rule accepted under pre-approval is "ön onayınızla kabul edildi", never "onayladınız"; a
  stand-in is "seçiminiz" only when the designer named it (`{kaynak}` as in section 10).
- The approximate screen value of a print-only colour is shown in one place, section 10 of the report: the hand-off
  names the colour and points there.
- The canvas line is literal: the build colours all 16 house pages and `compare` reads all 16, the three `---`
  dividers included. A page that already had a house name, or a `---` that already sat between house pages, is a
  house page and has the canvas now. In a file that had no house page, all of the designer's pages are in `kept`,
  their own `---` dividers included.
- **What was kept, in an existing file.** Add one line to the chat message, with the `kept` count of the pages
  chunk: "Ajans sayfaları dışındaki {n} sayfanıza dokunulmadı." When the step-0 inspection showed collections or
  styles of the designer's own, the line covers them too: "Ajans sayfaları dışındaki {n} sayfanıza ve ajans adı
  taşımayan koleksiyonlarınıza, değişkenlerinize ve stillerinize dokunulmadı." Both halves are true by
  construction: the chunks find items by their house names, update only those and never delete anything. A style
  or a variable of the designer's that carries a house name was updated, so it is not part of that line.
- The font line under "Açık konular" is the only way back to the real font: never tell the designer to change the
  font-family variable themselves (`typography.md` §6, "Swapping later").
- In claude.ai, name the files as downloadable outputs.

**A wider desktop reference.** When the designer designs on a frame wider than 1744px, keep the reference width at
1744 or less and say why:
> Masaüstü referans genişliği en fazla 1744px olabilir. Daha geniş bir referansta 16px metin 1200px genişliğindeki
> ekranda 11px'in altına iner ve küçük metin tabanı boyut sırasını bozar. Tasarımı 1440px çerçevede yapıp geniş
> ekranlarda ölçeklenmesini öneririm.

**Questions the designer may ask about the house rules.** The fixed parts of the system (BLUEPRINT D1–D31,
`house-rules.md`) are the same in every MSAY project and have no per-project switch. Answer, never change them:
- "Başlıklar neden büyük harf?" / "Büyük harf olmasın": Display and Overline are uppercase by D7, with no override.
  > Display ve Overline ajans kuralı gereği büyük harfle yazılır; bu, her MSAY projesinde aynıdır ve projeye
  > göre değişmez. Büyük harf istemediğiniz başlıklarda Heading stillerini kullanabilirsiniz; onlar yazıldığı gibi
  > görünür.
- "Büyük harfte i neden I oluyor?" / Turkish content in uppercase styles: answer with the note of section 10.
  > Türkçe metinde büyük harf için sayfada `lang="tr"` gerekir; yoksa "istanbul" yazısı "ISTANBUL" olur. Figma'nın
  > Upper dönüşümü de i'yi I yapar; Figma'da Türkçe metni doğrudan büyük harfle yazın.

## 12. Answer → `answers.json` mapping

The format is `msay-answers/1` (`assets/answers.schema.json`). Complete examples are in
`assets/example-answers/`; they show the format only, never copy their values. `kavruk-preapproved.json` is a
pre-approved run: its `assumptions` list and its `confirmed: false` roles show how unasked values are recorded.

| Source | Answer | Field | Stored value |
|---|---|---|---|
| Round 0, item 1 | Project name | `project.name` | As written ("Kavruk"). `project.slug` is derived when left out. `project.figma.fileName` is derived for a new file only ("Kavruk — Foundations": the name `create_new_file` is called with). For an existing file write the name the designer used or the one in the link (`figma.com/design/<key>/<name>`), or leave it out: never read it from Figma, where the document root is named "Document" whatever the file is called. The file is identified by its key |
| Round 0, item 2 | Yeni / mevcut + link | `project.figma.mode`, `fileKey` | `new`, or `existing` with the key from the URL |
| Step 0 | The chosen plan | `project.figma.planKey` | The plan key from `whoami` |
| Step 5 | The new file's key | `project.figma.fileKey` | Written after `create_new_file` |
| Round 0, item 3 | Document | `brand.document` | `{"path": "…", "pages": "12-13"}` or `null` |
| Section 6 | Each colour | `brand.colors[]` | `name` (as the document writes it, e.g. "Kavruk Turuncusu"), optional `nameEn` (English, for English text only), `hex` (upper case), `from` (`HEX`, `RGB`, `CMYK`, `Pantone`, `picked`, `described`), `original` (as given, e.g. "CMYK 0/70/85/10"), `exact` (true for documented or typed HEX and RGB), `role`, `confirmed`. A `print-only` colour from CMYK or Pantone keeps `hex: null` (section 6) |
| Section 6 | Marka payı: Az / Orta / Baskın | `brand.accentShare` | `rare` / `moderate` / `dominant` |
| Round 0, item 4 | Fonts | `fonts.families[]` | `family`, `class` (`sans`, `serif`, `mono`), `source` (`figma`, `file`, `system`), `file`, `axes`, `weights`, `availableInFigma`, `standIn`, `webLicense` (`yes` for Google Fonts and other open licences, else `unknown` until the designer confirms) |
| Round 0, item 4 | Role map | `fonts.roles` | Başlık → `display`, `heading`; metin → `body`, `label`; rakam/kod → `mono`; `overline` is `mono` when a mono family exists, else `body`; `mono: null` when there is none (the project then has no mono role: five roles, 19 styles) |
| Round 0, item 5 | Sites | `direction.references[]` | `{"url": …, "signals": {…}}` (section 5); add `https://` to a bare domain ("linear.app") |
| Brief, prompt | Keywords | `direction.keywords` | Short English words ("warm", "crafted") |
| Round 1 | Ton | `direction.tone` | `minimal`, `editorial`, `technical`, `warm`, `playful` |
| Round 1 | Köşeler | `shape.corner`, `shape.control` | See section 7 |
| Round 1 | Yoğunluk | `density` | `airy`, `balanced`, `compact` |
| Round 1 | Ağırlık | `weight` | `lighter`, `standard`, `bolder` |
| Round 2a | İkonlar | `icons` | See section 8.1 |
| Round 2a | Koyu tema | `theme.dark` | `false` / `true` |
| Round 2a | Durumlar | `status.set` | `danger` / `full` |
| Round 2a | Kontrast | `contrast.target` | `AA` / `AAA` |
| Round 2b | Ana buton | `actions.primary` | `ink` / `brand` |
| Round 2b | Linkler | `links` | `ink` / `brand` |
| Round 2b | Nötrler | `neutral` | `auto`, `pure`, `warm`, `cool` |
| Round 2b | Yedek font | `fonts.families[].standIn` | The family Figma will show |
| Font probe | Figma availability | `fonts.families[].availableInFigma`, `weights` | Written by `cw_type.py apply-probe` (`SKILL.md` step 5); `inspect --json` gives a ready family entry (`answersFamily`) |
| Never asked in v1 | Artboards | `layout.referenceWidths` | Default 1440 / 768 / 390; leave `layout` out unless the designer brings other widths |
| Never asked in v1 | Page margins | `layout.pageMargin` | **Never written without an answer.** The density sets the margins (Yoğun 24 / 24 / 16, Dengeli 48 / 32 / 16, Ferah 120 / 40 / 20). 48 / 32 / 16 is the placeholder for "not answered": `validate` refuses it in `answers.json`. Write `pageMargin` only when the designer brings their own margins (spacing-scale values; a mode left out keeps the density's margin). The preview and the report show the margins really used, with the reason "yoğunluğa göre" |
| Never asked in v1 | Small-text floor | `layout.smallTextFloor` | **Only on the designer's own request.** Left out, the floor is 11px (the house rule). When the designer wants a text size below 11px, write 10 (or 10.5) here; it is never below 10. A size under the floor without this answer fails the checks: explain it in Turkish and ask whether the size moves up to the floor or the floor comes down. |
| Never asked | Motion, z-index | `deferred` | `["motion", "z-index"]` (D16) |
| Preview changes | Token-level edits | `overrides[]` | `{"token": "Collection:name", "mode": null or a mode name, "value": raw value or {"alias": "Primitives:…"}, "note": "…"}` |
| Step 4, a failing pair | The designer accepts a placement rule | `contrast.accepted[]` | `"<token> on <surface>"`, e.g. `"focus/ring on surface/inverse"`; under pre-approval also an `assumptions` entry |
| Any step | A value written without the designer deciding it | `assumptions[]` | `{"path": "shape.corner", "value": "soft", "reason": "Kılavuz hafif yumuşak köşeler istiyor."}` |

Write every value you decided, asked or recommended explicitly. Leave a field out only when nobody decided it; the
preview then lists it under the agency defaults.

**The `assumptions` list.** One entry for every value in the file that the designer did not decide: a recommended
option taken without asking, a colour role read from the document, a stand-in, a placement rule accepted under
pre-approval, the signals of a site you could not fetch.
- `path` is the field's dotted path (`density`, `brand.colors[0].role`, `fonts.families[1].standIn`,
  `contrast.accepted`, `direction.references[1].signals`), and the value is written at that path too.
- `value` repeats what is stored there; for a list it is the whole list or the one item you assumed.
- `reason` is one plain, formal Turkish sentence. The designer reads it as written in the preview, the report and the
  hand-off: no D-codes, no English, and say what it rests on ("Kılavuz turuncuyu yüzeylerin en fazla %10'u ile
  sınırlıyor.", "Önerilen seçenek.", "Site erişimi engelledi; genel bilgiye dayanıyor.").
- `cw_common.py validate` refuses an entry that points at nothing, repeats another value, or sits next to
  `confirmed: true` on the same colour. When the designer decides the value, change the field and remove the entry.
- What the designer said in the brief is not an assumption, and neither is a field you left out.

## 13. Fonts: files, availability and stand-ins

- **Available in Figma.** `availableInFigma: true` for Google Fonts families and for families the designer says are
  uploaded to their Figma account or shared in the organisation. Otherwise it is `false`, and the family needs a
  stand-in (`fonts.families[].standIn`, D17). This is provisional: the font probe (`SKILL.md` step 5) checks the
  target file and corrects it.
- **Installed on the computer is not enough.** Claude's Figma connector runs on Figma's servers. The designer's
  Figma desktop app shows a locally installed font, but the connector does not: the probe returns no styles for it
  and the build cannot use it. Before telling the designer a font is missing, look in the system font folders; when
  the files are there, inspect them (`cw_type.py inspect`) for the real family name and its weights, and say:

  > {Font} bilgisayarınızda yüklü, ama Figma'ya Figma'nın sunucuları üzerinden bağlandığım için yalnız bilgisayarda
  > kurulu fontu göremiyorum. Fontu kendi Figma hesabınıza yüklerseniz kurulumda kullanabilirim: Figma dosya
  > tarayıcısında avatarınız > Settings > Account > Your uploaded fonts > Upload fonts. Yükleme hakkınız olduğunu
  > onaylamanız gerekir; lisansınızın buna izin verdiğini kontrol edin. Yükleyince bana haber verin; yoklayıp temeli
  > güncellerim.

  Never upload the files yourself: only the designer can confirm the rights.
- **No monospace family unless asked.** Add a mono family only when the designer names one or asks for one (code,
  tabular figures). Without it the mono and overline roles use the primary typeface; never propose a mono
  companion yourself.
- **When the probe disagrees.** A family that is missing: ask the `Yedek font` question (section 8) in interactive
  mode; in pre-approved mode take the closest stand-in, write it as `standIn` with an `assumptions` entry
  (`fonts.families[<i>].standIn`) and say:

  > {Font} bu Figma dosyasında görünmüyor. Figma'da şimdilik {yedek} kullanacağım; kodda yine önce {Font} gelir.

  A family that turns out to be available:

  > İyi haber: {Font} bu dosyada Figma'da kullanılabiliyor, yedek fonta gerek yok.

  A near match only, probably a different spelling:

  > Figma'da "{Font}" adında bir font bulamadım ama "{yakın}" var. Aynı font mu? Öyleyse Figma'daki yazılışı
  > kullanırım.
- **A font file** is inspected with `cw_type.py inspect`. Then tell the designer:

  > {Dosya} dosyasını inceledim: {aile}, {stiller}, ağırlıklar {…}{, değişken eksenler {…}}. Figma eklentileri font
  > yükleyemediği için Figma'da şimdilik {yedek} görünecek. Fontu kurulumda kullanabilmem için iki yol var: fontu kendi
  > Figma hesabınıza yükleyin (avatarınız > Settings > Account > Your uploaded fonts) ya da ajansınızın Figma
  > yöneticisinden fontu organizasyona paylaşılan font olarak yüklemesini isteyin. Yalnız bilgisayarınıza kurmak
  > yetmez: Figma masaüstü uygulamanız fontu görür, ben göremem. Font Figma'ya yüklenince bana haber verin;
  > yoklayıp temeli güncellerim.

- **A family not in Figma, without a file:**

  > {Font} Figma'da yüklü olmadığı için Figma'da {yedek} kullanacağım; kodda önce {Font}, sonra {yedek} gelir. Font
  > Figma'ya yüklenince bana haber verin; yoklayıp temeli güncellerim.

- **Licence.** Never copy, embed or upload font files. When `webLicense` is not `yes`:

  > Web'de kullanmak için {Font} fontunun web lisansı olmalı. Rapordaki @font-face şablonu lisans kontrolünden sonra
  > doldurulmak üzere hazır olacak.

## 14. Short messages during the run

| Moment | Message |
|---|---|
| Preflight | Figma bağlantısını ve planı kontrol ediyorum. |
| Starter plan only | Bu kurulum Responsive koleksiyonu için üç mod ister; Starter planı buna izin vermiyor. Dosyayı ajans organizasyonunda açmamız gerekiyor. |
| Reading the document | Kurumsal kimlik kılavuzunu okuyorum. |
| Reading the reference sites (before the first fetch) | Referans sitelerinize bakıyorum; birkaç dakika sürebilir. |
| Derivation | Token'ları türetiyorum ve kontrast kontrollerini çalıştırıyorum. |
| Each build chunk | Figma'ya kuruyorum ({i}/{n}): {bölüm}, {sayı} {değişken / stil / sayfa}. |
| Verify | Figma'daki değerleri modelle karşılaştırıyorum. |
| Verify mismatch | {n} öğe farklı çıktı; düzeltip yeniden kontrol ediyorum. |
| Export | Tailwind CSS dosyasını ve raporu yazıyorum. |
| Mode-limit error | Figma bu dosyaya mod eklememe izin vermedi; dosya Starter planında görünüyor. Dosyayı ajans organizasyonuna taşıyabilir misiniz? |
| A collection of the designer's under a house name | Dosyanızda {Theme} adında bir koleksiyon var (modları: {Default, Campaign}; {n} değişken). Kurulum da aynı adı kullanıyor. Koleksiyonunuzun üzerine kurmuyorum ve ona dokunmuyorum. Adını değiştirir ya da koleksiyonu kaldırırsanız, ya da başka bir dosya gösterirseniz devam ederim. Hangisini tercih edersiniz? |
| A variable of the designer's under a house name, with another type | {Primitives} koleksiyonundaki {color/white} değişkeni kurulumun kullandığı adı taşıyor ama türü farklı ({STRING}). Ona dokunmuyorum. Adını değiştirir ya da değişkeni kaldırırsanız, ya da başka bir dosya gösterirseniz devam ederim. Hangisini tercih edersiniz? |
| Leftovers of an earlier build, before `prune` (`figma-build.md` §7) | Figma'da bu temelin artık kullanmadığı {n} öğe kaldı: {liste}. Bunları silmemi ister misiniz? Bu öğeleri kullanan katmanlar görünümünü korur, ama bağlantısını kaybeder. |
| An earlier build of this foundation is in the file | Dosyada bu temelin önceki bir kurulumu var ({Theme}: {n} değişken). Ajans adı taşıyan değişkenleri güncelleyeceğim; sizin eklediklerinize dokunmayacağım. |

**A collision in an existing file** (the last three rows). A collection that carries a house name (Primitives, Theme,
Responsive, Component) but is not an earlier build of this foundation is the designer's own: it has other modes
than the house ones, or it holds variables and none of them under a house name. `probe-read` prints it as a
`problem:` line; the variables chunk would stop on it (`MODES`, `FOREIGN_COLLECTION`) and write nothing.

- Never build over it, and never rename, re-mode, empty or delete it yourself. Do not offer to either.
- Name the collection with its modes, say that the build uses the same name, and wait. The designer renames or
  removes it, or names another file. Then run the probe again and go on.
- Pre-approval does not cover a collision: ask in pre-approved mode too.
- The same holds for a variable under a house name with another type (`TYPE_CLASH`) and for two collections with
  one house name (`DUPLICATE_COLLECTION`): the designer changes their item, never you.
- A collection with a house name, fitting modes and house-named variables is an earlier build: say so (the third
  row) before you build. The build updates the house-named variables and keeps everything else in it.
