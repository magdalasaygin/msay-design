# Colour: identity colours, palette, Theme and contrast

`scripts/cw_color.py` derives every colour in a project:

- the colour primitives: base colours, paper and ink, the neutral ramp, the brand and accent ramps, the status ramps and the black alphas;
- every Theme token, in the Light mode and, when the project has dark mode, the Dark mode (D15);
- the colour part of the report: the identity colours with their provenance, the ramps, why each role took its step, the contrast pairs and matrix per mode, the placement rules, and what needs the designer's decision.

Client-01 is the anchor (BLUEPRINT 3.1). Its answers (`tests/fixtures/client01/answers.json`) reproduce its 19 colour primitives and 56 Theme tokens exactly. The only changes are four descriptions that D25 and D26 require (section 9).

- Read the summary at the top of `house-rules.md` first. This file adds the colour procedure, the derivation rules and the module interface.
- Rule IDs:
  - Dn is an agency default (BLUEPRINT section 4);
  - F-, PC-, UD- and L- IDs point to the colour extraction spec (`color.md` of the Client-01 extraction);
  - section numbers in brackets are that spec's sections.

## Contents

1. Interface
2. Runtime procedure
3. Palette (Primitives)
4. Theme roles
5. Contrast policy (D11, D26)
6. Description templates (Theme)
7. Overrides
8. Report (`part["report"]`)
9. Regression and synthetic brands (T2, T3)
10. Decisions made in this module

---

## 1. Interface

```python
part = cw_color.derive(answers, context=None)
```

`answers` is msay-answers/1, raw or completed. `apply_defaults` and `validate_answers` run inside the function; invalid answers raise `CwError`.

### 1.1 Answer fields read

The Turkish question wording for these fields is in `interview.md` (§6 for the colour table, §8 for round 2).

| Field | Used for |
|---|---|
| `brand.colors[]` | `name`, `hex`, `from`, `original`, `exact`, `role`, `confirmed`: the identity colours and their provenance (D20) |
| `brand.accentShare` | The `surface/brand` description: rare ≈ 10%, moderate ≈ 30%, dominant ≈ 60% of a view |
| `neutral` | The neutral ramp: `brand` (the agency default), `auto`, `pure`, `warm` or `cool` (D22) |
| `actions.primary` | `brand` (the agency default) or `ink` (Client-01's black pill) |
| `links` | `brand` (the agency default) or `ink` (underlined, Client-01) |
| `theme.dark` | Adds the Dark mode to Theme (D15) |
| `contrast.target` | `AA` (default) or `AAA` (D11) |
| `status.set` | `danger` (Client-01) or `full` (D24) |
| `shape.control` | The word "pill" in the action background descriptions |
| `layout.referenceWidths` | The large-text threshold (section 5.2) |
| `overrides[]` | Token edits for `Primitives:color/*` and `Theme:*` (section 7) |

`brand.document` is not read by the module. It records where the colours came from (section 2.1).

### 1.2 Context keys (all optional)

| Key | Meaning |
|---|---|
| `typeSizes` or `fontSizes` | The project's type sizes in design px, for the large-text threshold. |
| `type` | A type Part; its `font-size/*` primitives give the sizes. Without either key, the module asks `cw_type.derive(answers)`. If that is not possible, it falls back to the Client-01 ladder and flags `largeText.assumedLadder`. |
| `focusRing` | `{"widthPx": 2, "offsetPx": 2}`. Feeds the ring sentence and the offset rule (section 5.4). |
| `shadowStyles` | How many shadow styles bind `color/black-alpha/10`. The default is 2 (layout's Shadow/SM and Shadow/LG). |
| `controlShape` | Replaces `shape.control` for the action descriptions. |

### 1.3 The Part

```
{"variables": {"primitives": [colour primitives], "theme": [every Theme token], "responsive": [], "component": []},
 "textStyles": [], "effectStyles": [], "gridStyles": [], "report": {...}}
```

- Every variable carries `name`, `type` (`COLOR`), `web`, `scopes`, `description` and `values`.
- Theme values are qualified aliases, `{"alias": "Primitives:color/orange/600"}`, one per Theme mode.
- Both lists are in house order (`cw_common.house_sort`).
- The effect and grid styles belong to the layout module. It binds the shadows to `color/black-alpha/10` and takes the grid tint from `grid_tint()`.

### 1.4 Helpers for other modules

| Function | Returns |
|---|---|
| `accent_hex(part_or_model)` | `#RRGGBB` of the primitive that `surface/brand` aliases in Light (Client-01 `#FF6900`) |
| `grid_tint(part_or_model, alpha=0.1, decimals=2)` | The grid colour, `{"r": 1, "g": 0.41, "b": 0, "a": 0.1}` for Client-01 (D27) |
| `check_model(model, target="AA")` | Every checked pair in every Theme mode of any model, the pairs below their minimum, and those whose description names no rule |
| `contrast(a, b)`, `luminance(rgb)`, `composite(fg, alpha, bg)` | WCAG 2.x maths (unrounded) |
| `parse_hex`, `to_hex`, `hex_to_oklch`, `oklch_to_hex`, `cmyk_to_hex`, `nearest_tailwind`, `family_ranking` | Colour science |
| `large_text(answers, context)` | The large-text threshold (section 5.2) |
| `theme_names(has_accent, full_status)`, `intended_pairs(names)` | The Theme token set and the pair set |

### 1.5 CLI

```
python3 "$SKILL/scripts/cw_color.py" extract-help                       # the identity-document checklist (section 2.1)
python3 "$SKILL/scripts/cw_color.py" convert --hex '#C8552D'            # or --rgb 200,85,45 or --cmyk 0,72,90,12
python3 "$SKILL/scripts/cw_color.py" ramp --hex '#C8552D' [--snap]      # the 50–950 ramp and the step the colour sits on
python3 "$SKILL/scripts/cw_color.py" derive answers.json [--context F] [--out part.json] [--json] [--verbose]
python3 "$SKILL/scripts/cw_color.py" selftest
```

- `convert` prints the hex value, OKLCH, the contrast on white and on black, the family name and the nearest Tailwind v4 colour. A CMYK input is always marked APPROXIMATE.
- `derive` prints a compact summary: the ramps and the steps kept, the pair count, the placement rules, the warnings, the confirmations and the failures.
- Exit codes:
  - 0: done;
  - 1: the derivation has failures that need the designer's decision;
  - 2: input error.

---

## 2. Runtime procedure

### 2.1 Identity document → colour table (SKILL step 2)

Run `cw_color.py extract-help` for the checklist. In short:

1. **Find the colour pages.** Copy what the document states for each colour, value by value: name, Pantone, CMYK, RGB, HEX, other systems, usage notes.
2. **Pick the screen value (D20):**
   - The document's HEX comes first. Its RGB is next: run `convert --rgb R,G,B` to get the hex.
   - **Pantone only:** use the digital equivalent the document states. If it states none, propose an approximation, with `from: "Pantone"` and `confirmed: false`.
   - **CMYK only:** never convert silently. Run `convert --cmyk C,M,Y,K` and show the hex as approximate ("yaklaşık"). The brand owner must supply the official value. The module repeats the warning in the report and in the primitive's description.
   - **A colour given as a word or picked from a site** (`from: "described"` or `"picked"`, `exact: false`): the module snaps it to the nearest Tailwind v4 colour, as Client-01's orange was. Offer that in the dialogue (`interview.md` §6, "Renk eşleme"). Typed and documented values are never snapped.
3. **Propose roles from the usage notes:**
   - `brand`: exactly one;
   - `accent`: optional;
   - `paper`: the page colour;
   - `ink`: text and dark surfaces;
   - `print-only`: kept off the screen palette and listed in the report.
4. **Confirm the table with the designer** (`interview.md` §6), then record each colour:

   ```json
   {"name": "Kavruk Turuncusu", "nameEn": "Kavruk Orange", "hex": "#C8552D", "from": "HEX", "original": "#C8552D", "exact": true,
    "role": "brand", "confirmed": true}
   ```

   - `name` is the name the document uses. The report quotes it; Figma descriptions never do. `nameEn` is an
     optional English name for English text only.
   - **A colour given as a word** ("koyu yeşil", "turuncu"; defect 24): propose one representative hex, run
     `python3 "$SKILL/scripts/cw_color.py" convert --hex '#RRGGBB'` for the nearest Tailwind colour, and record it as
     `{"from": "described", "original": "<the word>", "exact": false, "confirmed": false}` until the designer approves
     the shade. Show both hexes and let the designer pick; never record a word as an exact colour.
   - `original` keeps the value as written, for example "CMYK 70/20/95/10" or "Pantone 1665 C".
   - Record the document itself under `brand.document` (path and pages).

### 2.2 Derive and read the result (SKILL steps 3 and 4)

`cw_model.py` (SKILL step 3) calls `derive()`. To look at the colour part alone, run `cw_color.py derive answers.json`. The report gives the preview its numbers:

- the palette;
- the pair count per mode;
- the placement rules;
- the warnings.

Never compute or type a ratio by hand. Three kinds of item need attention:

- **`report.failures`**: blocking. Ask before building (section 2.3).
- **`report.confirm`**: the module wrote a placement rule into a description, and the designer must accept it or change the colour (D11). Record an accepted rule in `answers.json` as `contrast.accepted: ["focus/ring on surface/inverse"]` ("token on surface"); later runs show it as approved, not pending. A `focus/ring` keep-off rule exists only when no palette step clears 3:1 on every surface (the ring pick tries them all), so never offer "another ring colour" then: offer the rule, or a two-tone ring (an inner page-coloured ring inside the ring colour) when the components are built.
- **`report.warningItems`**: information. Show the relevant ones in the preview.

`report.warnings` holds the Turkish text of all three kinds. `cw_report` lists it under the open items.

### 2.3 What to ask, and how to record the answer

- **What to say.** Every item carries a Turkish `tr` text with the ratio. Say that text, then ask the question in the table below, with the recommended option first. Never retype a ratio.
- **Where the answer goes.** Record it in `answers.json`, either as a changed answer or as an `overrides` entry (section 7).
- **Afterwards.** Derive again and show what changed.

| Report item (`code`) | Question after the `tr` text | Options (recommended first) | Record |
|---|---|---|---|
| confirm `placement`, token `focus/ring` | "Bu yüzeyde odaklanabilir öğe (buton, bağlantı, alan) kullanmayalım mı?" | **Kuralı kabul et**: Açıklamadaki kural kalır · **Halka rengini değiştir**: Başka bir adım seçip kontrastı yeniden hesaplarım | Nothing, or `{"token": "Theme:focus/ring", "value": {"alias": "Primitives:color/…"}}` |
| confirm `placement`, an on-brand or on-accent token (AAA only) | "Marka zemininde yalnız büyük metin kullanalım mı?" | **Yalnız büyük metin** · **Hedefi AA yap** | Nothing, or `contrast.target: "AA"` |
| confirm `primary-fill` | "Birincil buton bu adımla kalsın mı?" | **Evet, bu adım** · **Birincil buton mürekkep renginde olsun** | Nothing, or `actions.primary: "ink"` |
| failure `contrast` | "Bunu nasıl çözelim?" | **Daha koyu mürekkep (ink)** · **Hedefi AA yap** (only when the target is AAA) · **Rengi elle seç** | `brand.colors` ink, `contrast.target`, or an override |
| failure `selection-brand` | "Seçim rengini elle seçelim mi?" | **Önerdiğim adım** · **Rengi elle seç** | A `Theme:selection/bg` override |
| failure `neutral-step`, `neutral-text` | "Kâğıt rengi çok koyu; nötr adımlar metin kontrastını sağlayamıyor. Ne yapalım?" | **Daha açık kâğıt** · **Kâğıt beyaz olsun** | `brand.colors` paper |
| failure `brand-step`, `status-step` | "Bu rengin rampasında eşiği sağlayan adım yok. Ne yapalım?" | **Rengi değiştir** · **Hedefi AA yap** (only when the target is AAA) | `brand.colors`, `contrast.target` |
| failure `action-states` | "Birincil butonun hover ve pressed renkleri etiket kontrastını korumuyor. Ne yapalım?" | **Birincil buton mürekkep renginde olsun** · **Rengi elle seç** | `actions.primary`, or an override |
| warning `brand-inverse`, `brand-page` | "Marka bölümleri diğer bölümlerden ayrışmıyor. Ne yapalım?" | **Böyle kalsın** · **Vurgu rengi ekleyelim** | Nothing, or `brand.colors` accent |
| warning `hierarchy` | "Ana metin ikincil metinden açık kalıyor. Ne yapalım?" | **Daha koyu mürekkep** · **Böyle kalsın** | `brand.colors` ink |
| warning `no-brand` | "Marka rengi eklemek ister misiniz?" | **Marka rengi ekle** · **Mürekkep rengiyle devam et** | `brand.colors` brand |

Some warnings get no question:

- `cmyk`, `pantone`, `snapped` and `print-only` are settled in the colour table (`interview.md` §6).
- `brand-danger`, `link-hover` and `monotonic` are only shown in the preview.

House rules need no question. They were decided for every project and are written into the descriptions:

- the D25 rules: no focusable content on `surface/brand`, `selection:bg-inverse` in brand sections, ghost buttons off muted;
- the large-only and do-not-place rules of section 5.4.

---

## 3. Palette (Primitives)

### 3.1 Names, values, order [F-PRIM, F-CODE, F-SCOPE-1, F-SCOPE-2]

- **Base group:**
  - `color/white` and `color/black`;
  - `color/paper` and `color/ink`, only when the identity has a page or ink colour other than pure white or black (D22);
  - `color/transparent` (#FFFFFF at 0%, `transparent` in code).
- **Ramps:**
  - `color/neutral/*` (always);
  - the brand family, then the accent family;
  - the status families: `danger`, then `success`, `warning`, `info` for the full set.
- **Alphas (D27):**
  - `color/black-alpha/10`, the only colour primitive with a scope (`EFFECT_COLOR`), because the shadow styles bind it;
  - `color/black-alpha/40` for the scrim.
- **WEB code syntax** comes from `cw_common.web_syntax`:
  - `var(--color-orange-500)` for a ramp step;
  - `transparent`;
  - `color-mix(in oklab, var(--color-black) 10%, transparent)` for an alpha.
- **Scopes:** every other primitive has an empty scope, so it never shows in a picker.

### 3.2 Ramps (D20, D21)

Each identity colour gets a 50–950 ramp named after a Tailwind family:

1. **An exact Tailwind v4 colour** takes that family's Tailwind ramp. `neutral` is never used for a brand colour.
2. **Snapping.** A colour given as a word or picked from a site, with `exact: false`, snaps to the nearest Tailwind v4 colour by ΔE in OKLab (Client-01: "orange" → `orange-500` #FF6900).
3. **A generated ramp** is used for every other colour:
   - The exact hex sits unchanged on the step of the nearest family whose Tailwind lightness is closest.
   - Every other step takes:
     - that family's Tailwind lightness;
     - the colour's own hue (constant along the ramp, D21);
     - a chroma scaled from Tailwind's chroma curve by the colour's chroma (C = C₀ × C_tw(step) ÷ C_tw(anchor)).
   - A step outside sRGB keeps its lightness and hue and loses chroma until it fits. The report lists such steps under `clipped`.
4. **Names** come from the nearest Tailwind family:
   - A chromatic colour (OKLCH chroma ≥ 0.03) is matched by hue, against each family's hue at the step nearest in lightness.
   - An achromatic colour is matched among `slate`, `gray`, `zinc` and `stone` by OKLab distance.
   - A generated ramp never shares a name. If the nearest family is already taken by an earlier ramp, it takes the next nearest free name.
   - Two exact Tailwind colours of one family share that family's Tailwind ramp.
5. **Status families** are Tailwind ramps: danger `red`, success `green`, warning `amber`, info `sky` (D24). If a generated brand ramp holds that name, the status takes the next free Tailwind family by hue.

The Tailwind v4 palette is a data table in the module: 22 families × 11 steps, as OKLCH from Tailwind's `theme.css`. The published hex values come from it by clipping each linear channel. The test checks 45 published values and every Client-01 Tailwind colour.

### 3.3 Neutral (D22)

The ramp is always named `neutral`.

| Case | Ramp |
|---|---|
| `brand` (the agency default since 2026-12-07) | The lightness of Tailwind v4 `neutral` and the chroma of Tailwind `gray` per step (0.002 to 0.034), at the hue of the brand colour: greys that belong to the brand. A brand colour with a chroma under 0.02 (black, white, a grey) has no hue to give, and the ramp is built as `auto`. |
| `pure` or `auto`, white page, black ink (Client-01) | Tailwind v4 `neutral`, chroma 0 |
| `warm` / `cool` | Tailwind `stone` / `slate` chroma per step. The hue comes from the ink, else the paper, else the brand, when that colour has the asked temperature; otherwise from stone's or slate's own hue. |
| `pure` or `auto` with an identity paper or ink | Tinted from the paper at the light end to the ink at the dark end: an OKLab blend by lightness, chroma capped at 0.02 (pure) or 0.04 (auto). |

With a non-white paper, each step's lightness is Tailwind neutral's multiplied by the paper's lightness. That keeps Client-01's contrast steps against the page. Tinted primitives say how they were tinted in their description.

### 3.4 Pruning [F-ARCH-5]

Only primitives that a Theme token aliases, in any mode, are kept. The exceptions:

- **Always kept:** `color/black` and the two alphas. The alphas' CSS uses `var(--color-black)` once the theme clears Tailwind's colours. When no Theme token aliases black, its description says "Base of the black alphas; no Theme token uses it directly".
- **Always used:** `color/transparent`, which `action/ghost/bg` aliases.
- **Dropped when unused:** `color/white`, for example when a paper colour takes all its roles.

The report's ramp table still shows every step and marks which ones were kept.

### 3.5 Primitive descriptions [F-DESC-1..3]

- **Ramp step:** `#HEX. Used by a, b, c, d, e, f and N more.`
  - The list holds the Theme tokens that alias the step in any mode, in Theme order. This is the form `cw_check` K-07 restates.
  - The split per mode is in the report (`ramps[].steps[].usedBy` and `roles`).
- **Provenance sentence.** `color/paper`, `color/ink` and each identity anchor get one before Used by. An anchor gets it only when its value came from a document or is exact.
  - HEX or RGB: "Identity brand colour, kept exactly."
  - CMYK: "…, converted from CMYK 70/20/95/10 without a print profile, so approximate; ask the brand owner for the screen value".
  - Pantone: "…, a proposed screen value for Pantone 1665 C; the designer must confirm it". After the designer confirms it, this becomes "the confirmed screen value of …".
  - A colour described in words or picked from a site gets no such sentence (Client-01's orange).
  - The `original` text is cleaned first: no character Figma escapes and no non-ASCII outside the house set. Turkish letters are spelt in ASCII.
- **Tinted neutral steps** carry the tint sentence before Used by.
- **Transparent and the alphas** keep Client-01's sentences. `black-alpha/10` names the number of shadow styles that bind it.

---

## 4. Theme roles

### 4.1 Token set, scopes, code [D12, D23, D24; F-THEME, F-SCOPE-3, F-CODE-3]

- **The Client-01 set** has 56 tokens.
  - **Accent (D23):** an accent colour adds `surface/accent`, `text/accent`, `text/accent-strong`, `text/on-accent`, `border/accent`, `icon/accent` and `icon/on-accent`.
  - **Full status set (D24):** adds `surface/{status}-subtle`, `text/{status}`, `border/{status}` and `icon/{status}` for success, warning and info. Danger gains its subtle surface, border and icon.
- **Scopes** follow F-SCOPE-3. New tokens follow their group: a status border is `STROKE_COLOR`, a status surface `FRAME_FILL, SHAPE_FILL`.
- **WEB syntax:**
  - `surface/*`, `text/*` and `border/*` are emitted in Tailwind's own namespaces (`--background-color-*`, `--text-color-*`, `--border-color-*`);
  - every other group is emitted as `--color-{group}-…`, with the `bg` segment dropped (`action/primary/bg-hover` → `--color-action-primary-hover`, `field/bg` → `--color-field`).
- **The Tailwind hint** at the end of each description carries the state variant: `hover:`, `active:`, `focus:`, `focus-visible:`, `disabled:`, `aria-invalid:`, `placeholder:`, `selection:`.

### 4.2 Light mode

P is the page (paper or white), K the ink (ink or black), W the text on ink (paper or white).

- **Neutral roles** are picked by contrast against P. Each search starts after the previous step.
- **The minimums are calibrated** so that Tailwind neutral on white gives Client-01's map exactly.

| Role | Rule | Client-01 |
|---|---|---|
| surface/page, surface/raised, field/bg, action/secondary/bg | P | white |
| surface/subtle, field/bg-hover | First step with ≥ 1.03:1 against P | neutral/50 |
| surface/muted, border/subtle, secondary and ghost hover, action/disabled/bg, field/bg-disabled | Next step with ≥ 1.08:1 | neutral/100 |
| border/default, secondary and ghost pressed, action/disabled/border, field/border-disabled | Next step with ≥ 1.2:1 | neutral/200 |
| action/secondary/border | Next step with ≥ 1.4:1 (decorative) | neutral/300 |
| text/disabled, action/disabled/fg, action/secondary/border-hover | Next step with ≥ 2.2:1 | neutral/400 |
| text/tertiary, text/placeholder, icon/secondary, field/border | Next step with the text minimum on page and subtle | neutral/500 |
| text/secondary | Next step with the text minimum on page, subtle and muted | neutral/600 |
| surface/inverse, text/primary, border/contrast, icon/primary, field/border-hover and border-focus, secondary and ghost fg | K | black |
| text/inverse, action/primary/fg (ink action) | W | white |
| surface/brand | The identity colour (the ramp anchor) | orange/500 |
| text/brand | First step from the anchor, toward more contrast, with the large-text minimum on page, subtle and muted (AA 3:1, AAA 4.5:1) | orange/600 |
| border/brand, icon/brand | First such step with 3:1 | orange/600 |
| text/brand-strong | First such step with the text minimum | orange/700 |
| text/on-brand, icon/on-brand | Black or white, whichever contrasts more with the anchor | black |
| selection/bg, selection/fg | The anchor and its black or white, unless section 4.5 moves it | orange/500, black |
| text/link, text/link-hover | Ink links: K; the hover is brand-strong, or text/secondary when brand-strong is below 1.5:1 against the ink. Brand links: brand-strong; the hover is the next step with ≥ 1.2:1 against it and the text minimum on the page surfaces, else K. | black, orange/700 |
| action/primary/bg-hover, bg-pressed | Ink action: steps lighter than a dark rest with ≥ 1.3:1 and ≥ 1.8:1 against it (≥ 1.08 and ≥ 1.2 from a light rest), the label still at the text minimum. Brand action: the next two steps away from the label colour. | neutral/800, neutral/700 |
| text/danger | First danger step from 500, toward more contrast, with the text minimum on page and subtle | red/600 |
| field/border-error | First danger step from 500 with 3:1 on page, subtle and muted | red/500 |
| focus/ring | border/brand's step, if it clears 3:1 on every surface focusable content sits on; otherwise the nearest step that does (section 4.5) | orange/600 |
| overlay/scrim, overlay/hairline | The black alphas (D27) | black-alpha/40, black-alpha/10 |

**Brand primary action** (`actions.primary: brand`) uses the anchor with the on-brand label. If no label colour reaches the text minimum on the anchor (possible only at AAA), the button takes the nearest brand step that carries one. The report lists this under `confirm`.

### 4.3 Dark mode (D15)

The Dark mode uses the same primitives, mirrored. The page is the dark end of the neutral ramp, and every search runs from the dark side. The last column is Client-01's answers with `theme.dark: true`.

| Role | Dark rule | Client-01 with Dark |
|---|---|---|
| surface/page, surface/raised, field/bg, action/secondary/bg | neutral/950 | neutral/950 |
| surface/subtle … text/secondary | The Light searches, run from neutral/900 toward the light end with the same minimums | 900, 800, 700, 600, 500, 400, 300 |
| surface/inverse, text/primary, border/contrast, icon/primary, field borders (hover, focus), ink links | Paper (or white) | white |
| text/inverse, ink-action fg | Ink (or black) | black |
| Ink primary action | The light pill: rest = paper or white, hover and pressed are darker steps (light-rest minimums) | white, neutral/100, neutral/200 |
| surface/brand, text/on-brand, selection | Unchanged from Light (the identity colour stays the identity colour) | orange/500, black |
| text/brand, border/brand, text/brand-strong, links | The same rules, searched from the anchor toward lighter steps | orange/500 |
| Status text and borders | The same rules, from 500 toward lighter steps. Status-subtle surfaces start from the dark end (950). | red/500 |
| focus/ring | Must also clear 3:1 on the light inverse | orange/600 |
| Overlays | The same black alphas | — |

Every pair is checked in every mode. A description gives both values when they differ ("Light 7.8:1 · Dark 13.3:1 on surface/page"), one value when they are equal ("5.2:1 on surface/brand in both modes"), and names the mode in a rule that holds in one mode only ("in Dark, on surface/muted it is 4.0:1, so large text only there").

### 4.4 Accent and status (D23, D24)

- **The accent ramp** follows the brand rules:
  - `surface/accent` is the anchor;
  - text, border and icon steps come from the same minimums;
  - on-accent is black or white.
- **The accent surface** is a second brand surface:
  - focusable content stays off it, as on `surface/brand` (D25, extended);
  - its selection rule is the brand one.
- **The full status set:**
  - `surface/{s}-subtle` is the first step from 50 with ≥ 1.03:1 against the page;
  - `text/{s}` meets the text minimum on page, subtle and its subtle surface;
  - `border/{s}` and `icon/{s}` meet 3:1 on page, subtle, muted and the subtle surface.
  - `field/border-error` takes `border/danger`'s step in the full set.

### 4.5 Focus ring, selection, ghost (D25)

- **Focus ring.** The candidates are tried in this order: the 3:1 brand step, then the brand ramp by distance, the accent ramp, the neutral ramp. The first that clears 3:1 is taken. The surfaces it must clear are:
  - page, subtle and muted;
  - inverse;
  - every status-subtle surface.

  If none clears them all, the module keeps the candidate that clears the page surfaces and misses the fewest others. It then writes a keep-off rule for each surface it misses (to confirm). Exempt from the search:
  - `surface/brand` and `surface/accent`: house rule, D25 option A;
  - `action/primary/bg`: the 2px offset keeps the ring off the fill (section 5.4).
- **Selection.**
  - The brand anchor is used, with black or white text, when two tests pass:
    - it stands off page, subtle, muted and inverse by 1.5:1 or more;
    - its text reaches the text minimum.
  - Otherwise the module takes the nearest brand step that passes, then a neutral step.
  - When the selection sits below 1.5:1 on `surface/brand`, the description gives D25 option A: "brand sections use selection:bg-inverse selection:text-inverse". If the inverse does not work there, it uses `selection:bg-page selection:text-primary`. If neither works, it is a `selection-brand` failure.
- **Ghost hover** equals `surface/muted`, as in Client-01. The description states option A: ghost buttons sit on page, subtle or raised surfaces, not muted.

---

## 5. Contrast policy (D11, D26)

### 5.1 Thresholds and verdicts

| Target | Text | Large text | Non-text, UI, focus |
|---|---|---|---|
| AA (default) | 4.5:1 | 3:1 | 3:1 |
| AAA | 7:1 | 4.5:1 | 3:1 |

- **Luminance and contrast follow WCAG 2.x**, with the 0.04045 linearisation. A translucent colour is composited over its background first.
- **Verdicts** come from the unrounded ratio: `pass`, `large text only`, `exempt` (disabled or decorative) or `fail`.
- **Ratio precision:** 1 decimal in descriptions and 2 in the report, rounded half up (D26).

### 5.2 Large text in Figma px [§3.3]

- **Why:** the root scales down at the narrow end of each band, so a "large" size in Figma must still render at 24px.
- **The threshold `S_L`** is the smallest type size with S_L × min_scale ≥ 24. Here min_scale is the smallest band min-width ÷ reference-width (320 ÷ 390 = 0.8205 by default).
- **The Desktop condition** is a viewport at least 24 × safe-height ÷ S_L tall.
- **Client-01:** 32px and up, the viewport at least 480px tall.
- **Source of the sizes:** the project's own type sizes (section 1.2). `cw_check` COL-11 recomputes the threshold from the model's font-size primitives.

### 5.3 Pairs checked [§3.4]

The same set as `cw_check.contrast_pairs`, plus the ring on `surface/brand`:

| Token | Checked on |
|---|---|
| Every text token | page, subtle, muted, raised |
| Brand and accent text | inverse |
| Status text | Its subtle surface |
| text/primary | field/bg and field/bg-hover |
| text/placeholder | field/bg and field/bg-hover |
| text/inverse | inverse |
| text/on-X | surface/X |
| Every icon and non-decorative border (3:1) | page, subtle, muted, raised |
| Brand and accent icons | inverse |
| Status icons and borders | Their subtle surface |
| Every action fg | Its bg, bg-hover and bg-pressed |
| Field borders, except disabled | The page surfaces and field/bg |
| focus/ring | Every surface, field/bg and action/primary/bg |
| selection/fg | selection/bg |

The report also lists, as exempt:

- disabled content (WCAG 1.4.3);
- the decorative borders (`border/subtle`, `border/default`, the secondary button borders, the hairline).

### 5.4 Placement rules and their class

A pair below its minimum is settled in one of three ways (`report.placements[].class`):

| Class | Resolution | Description wording (examples) |
|---|---|---|
| house | Large-only rule (text/brand, text/accent) | "Orange accent text for large sizes only on surface/page, subtle, muted and raised: 32px and up, …" |
| house | Large text only on one surface (strong steps) | "On surface/inverse it is 4.0:1, so large text only there." |
| house | Use another token there (text/tertiary) | "on surface/muted use text/secondary instead" |
| house | Do not place: any other token that passes on surface/page, such as status text on muted or brand text on inverse | "do not place it on surface/muted (4.4:1)" |
| house | D25: focus ring off the brand and accent surfaces | "Keep focusable elements off surface/brand (1.2:1)." |
| house | Ring offset (the offset is above 0) | "The 2px offset keeps the ring off action/primary/bg (1.0:1)." |
| house | D25: the selection on brand sections (`brand-sections-use`) | "It equals surface/brand, so brand sections use selection:bg-inverse selection:text-inverse." |
| house | D25: ghost buttons off muted (`ghost-off-muted`) | "It equals surface/muted, so ghost buttons sit on page, subtle or raised surfaces, not muted." |
| confirm | The ring off any other surface; on-brand or on-accent text that is large-only (AAA only) | Written like the house rules; the designer accepts it (section 2.3) |
| fail | Action labels, text/inverse, placeholder, selection text, text/primary on the fields, on-colours below the large-text minimum, any pair on a status-subtle surface, the ring on the primary fill with no offset, and any token that fails on surface/page itself | Nothing is written. The build waits for a decision. |

`primary-fill` is a confirmation as well, but it is not a placement: the brand button moved to another step (section 4.2).

Every rule names its surfaces (D26). That is the form `cw_check` COL-10 reads: a clause with "large" or a placement word, plus the surface names. Descriptions say "on white" only when the project has one mode and a white page. Otherwise they say "on surface/page" (D22, K-19).

---

## 6. Description templates (Theme) [§2.5; house-rules 7]

The Client-01 sentences are kept word for word where they apply. In general:

- **The role sentence comes first.** Then the ratio claim with its rules, then the hint: "Tailwind: …".
- **Colour words:**
  - a chromatic colour is named by its family ("orange", "blue");
  - an achromatic colour by "near-black", "dark grey", "grey" or "light grey";
  - the neutral is called "grey" when it is Tailwind's neutral, otherwise "neutral".
- **Dual-mode projects** use mode-neutral role sentences:
  - "Section background, one step from surface/page.";
  - "Inverse sections and tooltips: black in Light, white in Dark.".
- **Status tokens:**
  - "Error message text."
  - "Background of warning messages and banners."
  - "Border of success messages and fields."
  - "Icons in information messages."
- **The decorative borders** keep Client-01's exemption sentences. Disabled tokens state no ratio.

---

## 7. Overrides

`overrides[]` entries for `Primitives:color/*` and `Theme:*` are applied here. Entries for other modules' tokens are left alone.

| Override | Effect |
|---|---|
| `Theme:{token}` with `{"alias": "Primitives:color/…"}` | Aliases that primitive, in the given mode or in every mode. Any step of the palette may be used, including a pruned one. |
| `Theme:{token}` with `"#RRGGBB"` | Aliases the palette primitive with exactly that colour. A colour outside the palette is rejected: add it as an identity colour instead. |
| `Primitives:color/{family}/{step}` with `"#RRGGBB"` | Sets that step by hand; the ramp around it is not regenerated |
| `color/white`, `black`, `transparent`, the alphas | Rejected: house constants (D27) |
| `color/paper`, `color/ink`, an identity anchor | Rejected: change `brand.colors` instead (D20) |

- The contrast checks run after the overrides. An override that breaks a pair is reported like any other failure.
- `report.overrides` lists each entry: `{token, mode, value, status: applied | rejected, reason}`.

---

## 8. Report (`part["report"]`)

| Key | Content |
|---|---|
| `target`, `thresholds`, `modes` | The target, its minimums and the Theme modes |
| `largeText` | `sizePx`, `minScale`, `desktopMinHeightPx`, `renderedAtFloorPx`, `boldSizePx`, `ladder`, `ladderSource`, `assumedLadder` |
| `identity` | One row per identity colour: name, role, from, original, hex, exact, confirmed, approximate, primitive, snapped, onWhite, onBlack |
| `ramps` | Per family: kind (tailwind, generated, tinted), anchor, exactHex, note, tint, clipped, and 11 steps with hex, OKLCH, onWhite, onBlack, kept and usedBy |
| `roles` | One row per mode and role: mode, role, primitive, hex and why (the rule and the deciding ratio) |
| `contrast` | Per mode: every checked pair with fg, bg, kind, needs, ratio (4 decimals), verdict, fgHex, bgHex |
| `matrix` | Per mode: every foreground on every surface, 2 decimals |
| `placements` | token, surface, modes, ratios, resolution, class |
| `exemptions` | Disabled and decorative tokens with the reason |
| `checks` | monotonic (action label contrast per state), equal (brand vs inverse and page, link vs hover), selection (vs each surface) |
| `failures` | Blocking: code, English text, Turkish `tr`, token, surface, modes |
| `confirm` | Placement rules and fallbacks to accept, in the same shape |
| `warningItems` | code, text, tr: provenance (cmyk, pantone, snapped, print-only, no-brand) and design notes (brand-danger, brand-inverse, brand-page, link-hover, monotonic, hierarchy) |
| `warnings` | Turkish strings for the designer's report: the warnings, then "Onay gerekiyor: …", then "Karar gerekiyor: …" |
| `overrides`, `answersRead`, `defaultsUsed` | As named |

---

## 9. Regression and synthetic brands (T2, T3)

**T2.** With `tests/fixtures/client01/answers.json`, the module matches Client-01 exactly:

- the 19 colour primitives: names, order, scopes, WEB syntax, values and descriptions;
- the 56 Theme tokens: names, order, types, scopes, WEB syntax, aliases and descriptions.

It also produces no warning, no confirmation and no failure. The four description changes, for `docs/DECISIONS.md`:

| Token | Client-01 | Now | Reason |
|---|---|---|---|
| text/brand | "…for large sizes only: 32px and up, … 3.6:1 on white." | "…for large sizes only on surface/page, subtle, muted and raised: 32px and up, … 3.6:1 on white; any size on surface/inverse (5.8:1)." | D26: a large-only rule names its surfaces (Client-01's version is COL-10's "names no surface" warning) |
| focus/ring | "… 3.6:1 on white." | adds "Keep focusable elements off surface/brand (1.2:1)." | D25 option A, UD-3 |
| selection/bg | "Text selection highlight (::selection only)." | adds "It equals surface/brand, so brand sections use selection:bg-inverse selection:text-inverse." | D25 option A, UD-4 |
| action/ghost/bg-hover | "Ghost button background on hover." | adds "It equals surface/muted, so ghost buttons sit on page, subtle or raised surfaces, not muted." | D25 option A, UD-5 |

**T3.** With the synthetic answers, every Theme token is filled in every mode. Every pair passes or carries a documented rule, and there is no blocking failure.

| Brand | Result |
|---|---|
| kavruk | Brand #C8552D exact on `orange/700` (generated). Paper and ink are exact; the neutral is tinted from cream to brown; the CMYK green is print-only. One confirmation: the ring is 2.8:1 on the brown inverse. Warnings: print-only, and the brand hue is close to the error red. |
| paralel | Light and Dark. Blue #2E5BFF exact on `blue/600` and teal #00C2A8 exact on `teal/500` (both generated). Cool neutral, brand primary action and links, the full status set. |
| minimal-mono | #111111 exact on `stone/950` (generated, chroma 0), at AAA: text/secondary neutral/700, text/tertiary neutral/600, text/danger red/800. Warning: the brand is nearly the inverse surface. |

Assembled with the type and layout parts, all four models pass `cw_check`'s colour checks with no error or warning: COL-1, COL-2, COL-10 to COL-14, K-07 and K-19.

---

## 10. Decisions made in this module

These are refinements where the BLUEPRINT or the extraction spec left room. Each is listed so that `docs/DECISIONS.md` can record it.

1. **Neutral with both paper and ink:** the tint blends from paper to ink by lightness, and the lightness scales with the paper. D22 names a single hue source.
2. **Provenance sentence** on identity primitives (D20). F-DESC-1 has no slot for it; Client-01 is unaffected, because its orange was described.
3. **Calibrated step minimums** (section 4.2): they reproduce Client-01 and transfer to other neutrals and to Dark.
4. **Focus ring:** keep-off rules for surfaces other than brand go to the designer as confirmations. The accent surface is treated like the brand surface. The ring is not required to clear `action/primary/bg` when its offset is above 0.
5. **Brand text uses the large-text minimum** (AA 3:1, AAA 4.5:1). Borders and icons use 3:1. At AA they are the same step, as in Client-01.
6. **Hover and pressed fallbacks:**
   - past the end of a brand ramp, black or white;
   - when one direction cannot keep the label, hover one way and pressed the other. COL-14 then warns.
7. **Ink link hover:** a near-black brand cannot mark the hover, so text/secondary's step is used.
8. **`color/black` is always kept** for the alphas' CSS. `cw_check` COL-2 does not yet count `var(--color-black)` inside the alpha WEB syntax as a use. A project whose Theme never aliases black therefore gets a COL-2 error, which `cw_check` should learn to skip. An example is a brand with white on-brand text and an identity ink.
9. **Brand primary fill fallback:** when neither black nor white reaches the text minimum on the brand colour (AAA only), the button takes the nearest brand step that carries a label. The designer confirms it.
10. **One Used-by list** per primitive: the union over the modes, in Theme order, as `cw_check` K-07 restates it. The split per mode is in the report.
11. **Family names (D21):**
    - a family's hue is read at its step nearest in lightness, because Tailwind's hue drifts along a family;
    - achromatic colours are named among the grey families (#111111 → `stone`), never `neutral`.
12. **Warnings for the report:** `report.warnings` holds Turkish strings, which `cw_report` lists under the open items. The structured items, with English text, are in `report.warningItems`.
13. **The large-text threshold** comes from the project's own type sizes (context, or `cw_type`), so it matches `cw_check` COL-11.
