# msay-design · build blueprint

This is the maintainers' design document for the agency skill **msay-design**. Build agents follow it exactly. If you must deviate, record the deviation and the reason in `docs/DECISIONS.md`.

## 0. What we are building

MSAY is a design agency. Its designers start every project with the same kind of design-system foundation that was built and audited for the Client-01 project.

The skill interviews the designer in Turkish, derives that project's tokens and builds the foundation in Figma:
- variables in four collections;
- text styles;
- effect styles;
- the agency's page structure, with names.

It also writes:
- a Tailwind CSS v4 theme file, generated from the built Figma file;
- a foundation report in Turkish, with the rem and contrast details.

It does not build:
- components (buttons and so on vary per project);
- header or footer;
- documentation boards. That is out of v1: the user asked for "variables, styles and page names", plus all the details such as rem information and contrast checks. Those details live in the variable descriptions, the CSS and the report.

The point is consistency. Anyone can make a variable table. Every MSAY file must look as if the same hand made it: the same architecture, names, scopes, code syntax, description wording, rem rules, scaling, checks and page structure. Only the project values differ: fonts, brand colours, weights, shape, density, icon library, dark mode.

## 1. Sources (read-only)

The skill was generalised from one finished project, called Client-01 here (a stand-in name). Its sources are not part of
this repository:

- the extraction specs: the ground truth of the Client-01 conventions, with rule IDs and citations;
- the Client-01 variable and style dumps, from before the last audit round was applied, and the wording edits applied
  after them;
- the Client-01 generated CSS (sha1 `f962cf0536ddd18f32db7ed799fc9defafb819b9`) and the generator that wrote it;
- the notes on Figma Plugin API quirks learned in that project.

What the tests need from them is in `skills/msay-design/tests/fixtures/client01/`. Never write to the Client-01 Figma file.

## 2. Repository layout (exact)

```
msay-design/
  README.md                      English: what it is, install (Claude Code plugin, Claude Desktop / claude.ai zip), usage, updating
  .claude-plugin/plugin.json     plugin "msay-design"
  .claude-plugin/marketplace.json  marketplace "msay" listing the plugin
  docs/BLUEPRINT.md              this file
  docs/DECISIONS.md              agency defaults and open items for the owner, each with the reason
  skills/msay-design/
    SKILL.md
    references/
      house-rules.md      the fixed "same hand" conventions in one place, plus the agency-defaults table
      interview.md        Turkish question bank: order, options, skip logic, answer → parameter mapping
      color.md            corporate-identity extraction, web conversion, ramps, neutrals, semantic map, contrast policy, description templates
      typography.md       roles, styles, scale per mode, fonts and stand-ins, weights, tracking, line heights, the 11px floor, optical sizing
      layout.md           rem base, scaling bands, breakpoints, grid, spacing, radius, borders, Component tokens, effects
      figma-build.md      build procedure, chunk order, idempotency, Plugin API rules, read-back, failure recovery
      tailwind.md         CSS anatomy, mapping, the dark-mode pattern, utility usage rules
      checks.md           the check catalogue: ID, what it verifies, how to fix a failure
    scripts/              Python 3 standard library only; fontTools is used if installed, never required
      cw_common.py        model I/O, schema validation, naming and WEB-syntax helpers, rem formatting, description helpers, house order
      cw_color.py         colour science, palette and semantic derivation, contrast
      cw_type.py          type scale, text styles, font inspection
      cw_layout.py        scaling, spacing, grid, radius, borders, Component tokens, effect styles
      cw_model.py         CLI: answers.json → model.json (msay-tokens/1) + preview.md (Turkish) + report-data.json
                          (the modules' report data for cw_report.py); exit 1 = written, a decision is needed
      cw_figma.py         CLI: model.json → build/NN-*.js chunks and dump scripts; dump pages → model.json (source "figma")
      cw_check.py         CLI: model checks, round-trip diff (spec vs Figma), contrast matrix
      cw_tailwind.py      CLI: model (source "figma") → tokens/<slug>-theme.css + meta, with self-check
      cw_report.py        CLI: → FOUNDATION-REPORT.md (Turkish)
      figma/              JS templates used by cw_figma.py
    assets/
      answers.schema.json  model.schema.json  pages.json  example-answers/*.json
    tests/
      fixtures/client01/…   Client-01 answers, Client-01 model converted from the dumps, expected CSS hash
      run_tests.py        runs every test and prints a pass/fail table; non-zero exit on failure
    evals/               added in the evaluation phase (skill-creator format)
```

Script paths in SKILL.md are written relative to the skill folder, the one holding SKILL.md. Tell the model to resolve that folder first:
- Claude Code: the plugin or skills folder.
- claude.ai: `/mnt/skills/...`.

## 3. Data contracts

### 3.1 `answers.json`, format `msay-answers/1`: the interview result

Every field has a default, so a partly answered interview still produces a model. Every default used is listed in the preview.

```jsonc
{
  "format": "msay-answers/1",
  "project": { "name": "Kavruk", "slug": "kavruk",
               "figma": { "mode": "new" | "existing", "fileKey": null, "planKey": null, "fileName": "Kavruk — Foundations" } },
  "fonts": {
    "families": [ { "family": "Fraunces", "class": "sans" | "serif" | "mono",
                    "source": "figma" | "file" | "system",
                    "file": null, "axes": {}, "availableInFigma": null, "standIn": null,
                    "webLicense": "unknown" | "yes" | "no" } ],
    "roles": { "display": "Fraunces", "heading": "Fraunces", "body": "Inter", "label": "Inter",
               "overline": "mono" | "body", "mono": "IBM Plex Mono" | null }
  },
  "brand": {
    "document": { "path": "…", "pages": "12-13" } | null,
    "colors": [ { "name": "Kavruk Orange", "hex": "#C8552D", "from": "HEX" | "RGB" | "CMYK" | "Pantone" | "picked" | "described",
                  "original": "CMYK 0/70/85/10", "exact": true,
                  "role": "brand" | "accent" | "paper" | "ink" | "print-only", "confirmed": true } ],
    "accentShare": "rare" | "moderate" | "dominant"
  },
  "neutral": "auto" | "pure" | "warm" | "cool",
  "actions": { "primary": "ink" | "brand" },
  "links": "ink" | "brand",
  "direction": { "tone": "minimal" | "editorial" | "technical" | "warm" | "playful",
                 "references": [ { "url": "…", "signals": {} } ], "keywords": [] },
  "shape":   { "corner": "sharp" | "soft" | "round",          // cards, panels, media
               "control": "square" | "rounded" | "pill" },     // buttons, inputs, tags
  "density": "airy" | "balanced" | "compact",
  "weight":  "standard" | "lighter" | "bolder",
  "icons":   { "library": "lucide" | "phosphor" | "material-symbols" | "heroicons" | "tabler" | "remix" | "custom",
               "style": null, "strokeWidth": null },
  "theme":   { "dark": false },
  "contrast": { "target": "AA" | "AAA" },
  "status":  { "set": "danger" | "full" },
  "layout":  { "referenceWidths": { "Desktop": 1440, "Tablet": 768, "Mobile": 390 },
               "pageMargin": { "Desktop": 48, "Tablet": 32, "Mobile": 16 } },
  "deferred": [ "motion", "z-index" ],
  "overrides": []
}
```

The last field, `overrides`, holds explicit token edits the designer asked for after the preview.

**Anchor rule.** Client-01 is the reference point of every option scale: its answers are `shape.corner: round`, `shape.control: pill`, `density: balanced`, `weight: lighter`, `direction.tone: minimal`, `neutral: pure`, `actions.primary: ink`, `links: ink`, `status.set: danger`, `contrast.target: AA`, `theme.dark: false`. Each area module defines its option tables so that these labels reproduce Client-01's values exactly (T2), and the other options are steps away from that anchor on the same scales (the 15 spacing values, the radius steps, the weight notches).

**Answer-to-token map** (one owner per answer; interview.md asks, the module derives):

| Answer field | Module | Drives |
|---|---|---|
| `brand.colors` (roles brand, accent, paper, ink, print-only) | colour | brand and accent ramps, `color/paper`, `color/ink`, every Theme colour, the grid tint |
| `neutral` | colour | the `neutral` ramp (pure, warm, cool or tinted) |
| `accentShare` | colour | the surface/brand description ("keep to roughly N% of a view") |
| `actions.primary`, `links` | colour | `action/primary/*`, `text/link*` |
| `status.set`, `contrast.target`, `theme.dark` | colour | status tokens, the threshold, the Dark mode |
| `fonts`, `weight` | type | font-family variables, weights, text styles, stand-ins |
| `direction.tone` | type, layout | type-scale and tracking options (type), default corner and density when not answered (layout) |
| `shape.corner`, `shape.control`, `density` | layout | radius primitives, `card/*`, `media/radius`, `control/*`, margins, gaps |
| `icons` | layout | `icon/size/*`, `icon/stroke-width` |
| `direction.references` | interview only | pre-selects tone, corner, control, density, weight and neutral; never a token by itself |
| `layout.referenceWidths`, `layout.pageMargin` | layout | bands and margins (defaults D4, D6) |

### 3.2 `model.json`, format `msay-tokens/1`

The format is defined in `tailwind.md` §14.3 of the extraction specs. Use it verbatim, with these extensions:
- `collections[role=theme].modes` is `["Light"]` or `["Light","Dark"]`.
- `codegen.darkMode` is `null` or `{ "strategy": "class", "selector": ".dark" }`.
- `project.generator` is `"msay-design/<version>"`.
- `fonts`: the families with `standIn` and `availableInFigma`. The report and the descriptions need them.

Variable order inside each collection follows the house order (`figma.md` §1.2–1.3). It lives in `cw_common.HOUSE_ORDER`.

### 3.3 Python module interfaces

Each derivation module exposes `derive(answers: dict) -> Part`:

```python
Part = {
  "variables": {"primitives": [Variable], "theme": [Variable], "responsive": [Variable], "component": [Variable]},
  "textStyles": [TextStyle], "effectStyles": [EffectStyle], "gridStyles": [GridStyle],
  "report": { ... }   # data the preview and the report show, e.g. the contrast matrix
}
```

- `Variable`, `TextStyle`, `EffectStyle` and `GridStyle` are exactly the §3.2 shapes.
- Aliases are always qualified: `"Primitives:orange/500"`.
- Descriptions follow the house templates of each area spec, in English with British spelling. They never contain `< > & " '`, a house rule.
- `cw_model.assemble(parts, answers, meta=None) -> model` merges the parts, applies the house order, adds `codegen` and
  validates. `cw_model.build(answers, base_dir=None, context=None, probe=None, checks=True)` runs the whole step 3
  in process (tests and the CLI use it).
- Every module has a `selftest()` that `tests/run_tests.py` calls.

## 4. Agency defaults: decisions taken for v1

Write each of these into `references/house-rules.md` and `docs/DECISIONS.md`. Keep the owner-facing list short; the owner can change any of them later in one place.

| # | Topic | v1 decision | Source |
|---|---|---|---|
| D1 | Pages | The 16-page Client-01 list in order, emoji names and three `---` separators. Canvas `#111111` on every one of the 16 pages, the three `---` dividers included (the designer's own pages in an existing file keep theirs). In a new file, the default page is renamed to the first page; no empty extra page is left. | `pages.json`, `figma.md` §1.1 |
| D2 | Language | The skill talks to the designer in Turkish, always. All Figma content (names, descriptions) is English, with British spelling (colour, centre). Code names stay CSS (`--color-*`). | user decision; `principles.md` A-07 |
| D3 | Collections and modes | Primitives [Value], Theme [Light] or [Light, Dark], Responsive [Desktop, Tablet, Mobile], Component [Value]. Fixed order and names. | `figma.md` §1.2 |
| D4 | Bands | Three bands. Reference widths 1440 / 768 / 390, breakpoints 768 / 1200, scaling ranges 320–480 / 768–960 / 1200–5120. Safe heights 640 / 544 / 560 and reference heights 800 / 1024 / 844 are house constants. | `layout.md` §2, §3 |
| D5 | Spacing | The 15 values (0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56, 64, 80, 120, 160), never 2 or 6. The ladder: Tablet = Desktop, Mobile one step down. | user; memory |
| D6 | Grid | 12 / 8 / 4 columns, with gutters and margins as in Client-01. Page margins default to 48 / 32 / 16; density can change them, but only within the spacing scale. Only `Grid/Responsive` is created; no static grid copies (UD-7 option A). | `layout.md` §2.6 |
| D7 | Type | The six Client-01 roles: Display, Heading, Body, Label, Overline, Mono. The 21 style names, bound to Responsive variables. The Mono role only with a monospace family: without one, five roles and 19 styles (2026-12-07). Display and Overline are uppercase. The tracking steps. The 11px floor for 12px text. | `type.md` §1 |
| D8 | Weights | A per-project parameter: standard, lighter (Client-01, one notch lighter on every role) or bolder. | `type.md` P-*; `principles.md` A-04 |
| D9 | Optical sizing | If a web family has an opsz axis, the CSS sets `font-optical-sizing: none` on body, so code matches Figma (R3-V-01 option A). | `principles.md` §8 |
| D10 | Ultrawide guard | No floor (R1-01, as Client-01). Breakpoint hints are kept, with the stated exception (R2-05 a). `scale/safe-height` scopes are `[]` (R2-04). | `principles.md` §8 |
| D11 | Contrast | WCAG 2.2: text 4.5:1, large text 3:1, non-text and UI 3:1, focus indicator 3:1 against the adjacent colours. Target AA by default; AAA on request. Every Theme pair is checked automatically, and the ratio is written into the description, Client-01 style. A failing pair blocks the build unless the designer accepts a documented exception (UD-3, UD-4 and UD-5 style rules: check first, ask only on failure). | `color.md`; `principles.md` |
| D12 | Theme semantic set | The Client-01 set of 56 tokens: surface, text, border, icon, action (primary, secondary, ghost, disabled), field, focus, overlay, selection. `status.set = "full"` adds success, warning and info in text, border, surface and icon, named in the same pattern as danger. | `color.md`; this blueprint |
| D13 | Component collection | A generic core only:<br>- control: height sm/md/lg, padding-x sm/md/lg, gap, radius, border-width<br>- icon: size sm/md/lg, and stroke-width for stroke libraries<br>- card: radius, radius-sm<br>- media: radius<br>- focus-ring: width, offset, radius<br>- divider: width<br>- link: gap, underline-offset, underline-width<br>- field: gap<br>Values come from density, corner and icon library. Client-01-specific tokens are excluded: hotspot/*, indicator/*, tag/*, layout/header-height. | `layout.md` §2.12; `principles.md` Q-3 |
| D14 | Icon library | Interview choice. It sets icon sizes and stroke width. `icon/stroke-width` (Component, scopes STROKE_FLOAT) aliases a `border-width/*` primitive; `border-width/1.5` is added only when the library draws 1.5px strokes at 24px (Heroicons outline, Phosphor regular), because Client-01's raw 1.5px icon stroke was an undocumented exception (critique 1). The library name, package and licence go into the `icon/size/md` description and the report. | this blueprint; `critique.md` |
| D15 | Dark mode | Per project. Theme gets a Dark mode whose aliases come from the same primitives. Contrast is checked per mode. CSS: class strategy, overriding the Theme variables under `.dark`, with `@custom-variant dark (&:where(.dark, .dark *));`. | user decision |
| D16 | Deferred | motion and z-index: no tokens; Tailwind defaults are kept and stated in the CSS header. | memory: no premature design |
| D17 | Fonts not in Figma | Pick the closest available family as a stand-in and record it in the font-family description. Swapping later goes through the skill: the fonts are probed again and the foundation is rebuilt, which changes one STRING variable value and reads the real weights; the variable is never edited by hand. Client-01 needed no stand-in: its typeface, Google Sans Flex, is the designer's own choice and is in Figma. | `type.md` |
| D18 | CSS source of truth | The CSS is generated only from a model that Figma has confirmed: `figma-verified` (every item's hash matches the live file) or `figma` (ingested from a full dump). Never from an unverified spec. The round-trip comparison is a check. | `tailwind.md` §14.1 |
| D19 | Docs boards | Not built in v1. The Overview page exists and stays empty for the designer. | user scope |
| D20 | Identity colours | Kept exactly (`exact: true`) when they come from an identity document or the designer types a value. Snapping to the nearest Tailwind v4 colour is offered only for colours given as words or picked from a site (`from: described / picked`). Screen values: the document's HEX or RGB first; a Pantone with no stated screen value gets a proposed approximation that the designer must confirm; a CMYK-only colour is never converted silently: a naive conversion is shown as "approximate", and the report tells the designer to get the official screen value from the brand owner. Every identity colour gets a role the designer confirms: `brand` (exactly one), `accent` (optional second colour), `paper` (page colour), `ink` (text and dark-surface colour), `print-only` (not used on screen, listed in the report). | `color.md` §7, §11 Q1 |
| D21 | Ramps and names | `brand` and `accent` each get a 50–950 OKLCH ramp that contains the exact hex on the step with the nearest Tailwind v4 lightness. The other steps use Tailwind's lightness for their index, the colour's hue and a chroma curve scaled to the colour, clipped into sRGB. Family name = the nearest Tailwind v4 hue family by OKLCH hue (`orange`, `blue`, …); if two colours land on the same name, the second takes the next nearest free hue name. Only steps a Theme token aliases are kept (F-ARCH-5). Primitives are named by hue, Theme by role (F-PRIM-1). | `color.md` §2.2, §7 |
| D22 | Paper, ink and neutrals | The base group is `color/white`, `color/black`, `color/transparent`, plus `color/paper` and `color/ink` when the identity defines them (exact hex). Client-01 is the case paper = white, ink = black, so no extra primitives. The neutral family is always named `neutral`. It is Tailwind v4 `neutral` (chroma 0) when paper and ink are white and black and `neutral: pure/auto`; otherwise it is a tinted ramp (hue from ink, else paper, else brand; low chroma; `warm`/`cool` follow Tailwind stone/slate chroma) whose description says what it is tinted by. Theme maps by contrast, not by step number: surface/page = paper, text/primary and surface/inverse = ink, `actions.primary: ink` makes the primary action the ink pill (Client-01's black pill). Descriptions say "on white" when surface/page is #FFFFFF, else "on surface/page". | `color.md` §6 PC-4, PC-15, §11 Q9 |
| D23 | Second brand colour | Theme gets an `accent` group only when an accent colour exists: surface/accent, text/accent, text/accent-strong, text/on-accent, border/accent, icon/accent, icon/on-accent, built by the same contrast rules as brand (base, first step ≥ 3:1, first step ≥ 4.5:1, on-colour black or white). | `color.md` §11 Q2 |
| D24 | Status colours | `status.set: danger` (default) = Client-01 exactly: text/danger (red/600) and field/border-error (red/500). `status.set: full` adds success (green), warning (amber) and info (sky) and completes danger: text/{s}, border/{s}, icon/{s}, surface/{s}-subtle for each, with a ≥ 3:1 step for border and icon and a ≥ 4.5:1 step for text on surface/page and surface/{s}-subtle. | `color.md` §6 PC-14, §11 Q4 |
| D25 | Brand-surface cases (UD-3, UD-4, UD-5) | Option A is the house default in every project, written into the descriptions: no focusable content on surface/brand (the ring is checked on every other surface); brand sections use `selection:bg-inverse selection:text-inverse`; ghost buttons sit on page, subtle or raised surfaces, not muted. The skill checks each case; if the project's colours make option A fail, it asks the designer before building. | `principles.md` §8 |
| D26 | Contrast wording | A large-only rule names the surfaces it applies to ("Large text only on surface/page, subtle and muted; any size on surface/inverse"). Disabled tokens and decorative borders are exempt; the exemption is stated in the report's contrast table, and descriptions keep Client-01's wording. Ratios: 1 decimal in descriptions, 2 decimals in the report. | `color.md` §3, §11 Q10–11 |
| D27 | Alphas and grid tint | House constants: `color/black-alpha/10` (hairline, shadow colour, `[EFFECT_COLOR]`) and `color/black-alpha/40` (scrim); the layout grid is tinted with the brand accent step at 10%. | `color.md` §11 Q7 |
| D28 | Font files and the web | The Figma Plugin API cannot install fonts. An uploaded font file is inspected (family, styles, weights, axes) with `cw_type.py inspect`; the designer is told how to make it available in Figma (install it locally for Figma's font helper, or ask the org admin to upload it as a shared font); until then the stand-in rule D17 applies. The CSS never embeds or copies font files: `--font-*` lists the real family first, then the stand-in, then the generic family. The report gives an `@font-face` template with the designer's file names, marked "fill in after licence check" when `webLicense` is not `yes`. | `critique.md` 1; `tailwind.md` Q8 |
| D29 | Figma plan and modes | Responsive needs three modes and a dark Theme two, which a Starter plan does not allow. Preflight reads the plan tier from `whoami` and refuses to build in a Starter team: it tells the designer to pick the agency organisation (or another paid team). The build chunk that adds modes reports a mode-limit error in plain words if it still happens. | `critique.md` 1 |
| D30 | Small-text order | No text style renders below 11px, and no smaller style ever renders larger than a bigger one, at any viewport from 320 wide and 480 tall upwards. Client-01 floors only its 12px styles, so at a 480px-tall desktop window Body/SM (10.5px) falls below the floored Body/XS (11px) (critique 3). New projects apply the floor to every text size below 16px; the Client-01 codegen keeps its own floor so T1 stays byte-identical. A check tests the invariant over a grid of viewport sizes. | `critique.md` 3; `type.md` F-27 |
| D31 | Publishing and order | `hiddenFromPublishing` is false on every variable (Client-01: 290 of 290); primitives stay out of the pickers through scopes `[]`. Inside a collection, the live Client-01 order (`figma.md` §1.3) wins over the prose rule in `type.md` F-9. The figma/principles rule "an alias never shares a picker with its same-value source" is not a check: Client-01 itself breaks it (`col-span/12` → `grid/container`), see critique 3. | `critique.md` 2, 3 |

## 5. Runtime flow (SKILL.md implements this)

0. **Preflight**
   - Check that the Figma connector works (`whoami`), and pick the plan. Refuse a Starter plan (D29).
   - Settle the target file: new, created with `create_new_file`, or an existing URL that is inspected for conflicts.
   - Check that Python runs.
   - Settle the output folder:
     - Claude Code: `./design-system/<slug>/` in the current project.
     - claude.ai: `/mnt/user-data/outputs/<slug>/`.
1. **Interview, in Turkish.** Ask only what the prompt did not already answer.
   - **Round 0, one chat message with numbered items:**
     - project name;
     - new or existing Figma file;
     - the corporate identity document (path or upload) or brand colours;
     - font names or files per role;
     - 2–3 reference sites.
   - **Round 1, with the question tool if one exists:** tone, corner, density, weight.
   - **Round 2:** icon library, dark mode, contrast target, status set, primary action colour (ink or brand), link colour (ink or brand).
   - Pre-select options from the reference-site signals when the sites can be fetched.
2. **Corporate identity extraction.** Read the document (PDF or images).
   - List every colour with its print and screen values.
   - Prefer the document's own RGB or HEX for screen. Convert CMYK naively, with a warning. For Pantone, ask for the HEX, or propose an approximation for confirmation (D20).
   - Propose a role for each colour from the document's usage notes (brand, accent, paper, ink, print-only) and the document's type and tone notes as pre-filled interview answers.
   - Show a table and confirm the brand colours and their roles.
3. **Derive:**
   ```
   python3 scripts/cw_model.py answers.json --out model.json --preview preview.md
   ```
4. **Preview and confirm, in Turkish:**
   - the palette with contrast results;
   - the type scale in px and rem per mode;
   - shape, density and icon library;
   - stand-ins;
   - any failing checks.
   The designer approves or asks for changes. Changes go into `overrides`, then re-run step 3.
5. **Build in Figma:**
   ```
   python3 scripts/cw_figma.py build model.json --out build/
   ```
   Then run each chunk in order with `use_figma` (pages, then primitives, theme, responsive, component, text styles, effect styles, grid style).
   - Each chunk is idempotent: it updates by name and never deletes the designer's own items.
   - Each returns compact counts.
   - On error, read the chunk's `safeToRetry` hint and recover per `figma-build.md`.
6. **Verify against Figma (cheap read-back).** `use_figma` returns are cut at about 4 KB and every chunk the model sends costs output tokens, so the read-back is a hash comparison, not a full dump:
   ```
   python3 scripts/cw_figma.py verify model.json --out build/
   ```
   This writes small `verify-NN.js` chunks. Each reads the live variables and styles of one collection or style kind, builds a canonical string per item (name, type, scopes, WEB syntax, description, per-mode values with colours as 8-digit hex, floats rounded to 4 decimals, aliases as `alias:<Collection>:<name>`), hashes it (FNV-1a 32-bit over UTF-16 code units, implemented identically in JS and Python) and returns `{name: hash}` pages under 3.5 KB. Save each return as `build/verify-NN.out.json`, then:
   ```
   python3 scripts/cw_figma.py compare model.json build/verify-*.out.json --out figma-model.json
   python3 scripts/cw_check.py model.json figma-model.json
   ```
   `compare` lists every mismatch and every missing or extra item. With 0 mismatches it writes `figma-model.json` = the model with `source: "figma-verified"`. On mismatches, `cw_figma.py dump --names …` writes targeted dump chunks for just those items, the fix is applied, and verify runs again.
   For a later sync after the designer edited Figma, `cw_figma.py dump --all` writes paged full dumps and `cw_figma.py ingest` turns them into a model with `source: "figma"`.
7. **Export:**
   ```
   python3 scripts/cw_tailwind.py figma-model.json
   python3 scripts/cw_report.py model.json figma-model.json
   ```
   These write `tokens/<slug>-theme.css` and `FOUNDATION-REPORT.md`.
8. **Hand-off message, in Turkish:**
   - the Figma link;
   - what was built (counts);
   - decisions and stand-ins;
   - open items;
   - next steps (components are the designer's).

## 6. Acceptance tests

- **T1, Client-01 codegen regression.** Convert the Client-01 dumps into a model (source "figma"). Run `cw_tailwind.py` with the Client-01 codegen block from `tailwind.md` §14.3. The output must equal `tests/fixtures/client01/expected.css` byte for byte (sha1 above). If the pre-apply3 dumps differ only in descriptions, that is fine, because the CSS does not use descriptions. Otherwise, document why it is not equal.
- **T2, Client-01 derivation regression.**
  - Write `tests/fixtures/client01/answers.json`: Google Sans Flex plus Google Sans Code; brand #FF6900 as rare primary; neutral pure; weight lighter; corner and density as Client-01 used them; status danger; no dark mode.
  - `cw_model.py` must reproduce the Client-01 model:
    - same variable names, types, scopes, WEB syntax, values and aliases;
    - descriptions equal after apply3 wording, or a listed reason.
  - The exceptions are the documented exclusions of D6 and D13.
  - The test prints a diff table, and every remaining difference is listed with its reason in `docs/DECISIONS.md`.
- **T3, synthetic brands.** Run three answer files end to end, without Figma: spec, then a pretend round trip, then CSS, then the report.
  - `kavruk`: warm editorial, serif display; brand #C8552D, ink #4F2D1F, paper #FAF3E6, a CMYK-only green marked print-only; Fraunces plus a corporate sans with a stand-in; soft corners; Phosphor; light mode only.
  - `paralel`: technical; brand #2E5BFF and accent #00C2A8; IBM Plex Sans and Mono; compact; dark mode; Lucide; full status set.
  - `minimal-mono`: one near-black brand, pill corners, AAA target.
  - All checks must pass, and every Theme pair must meet the target in every mode.
- **T4, Figma end to end.** In the evaluation phase: temporary files `msay-test-…` in the drafts of the agency organisation.

## 7. Rules for build agents

- Own only the files assigned to you. Read the interfaces in §3 and code against them exactly. If an interface must change, change it in this blueprint and in `cw_common.py`, and say so in your return.
- Python 3 standard library only. Pure-Python colour maths. No network. At runtime the skill needs only Python 3 and the Figma connector; Node and the Tailwind CLI are optional (tests and the optional compile check), and nothing may depend on macOS-only tools (critique 1).
- Every script has `--help`, exits non-zero on failure and prints compact output (under 4 KB unless `--verbose`).
- Every generated `use_figma` chunk is under 45,000 characters.
- Every chunk follows the Plugin API rules in `figma-build.md` and the quirks memory:
  - `await setCurrentPageAsync` at most once per call;
  - load fonts before text-style edits;
  - `setBoundVariableForPaint` returns a new paint;
  - scopes are always explicit;
  - the WEB code syntax is set on every variable;
  - descriptions are escaped;
  - returns stay under 3.5 KB.
- Cite rule IDs from the extraction specs in comments where a rule is non-obvious.
- Run your selftests before you return. Report what passed and what did not, honestly.
