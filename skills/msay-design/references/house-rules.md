# House rules: the "same hand"

Every project the skill builds follows these conventions, so all foundations look as if one hand made them. The
values change per project (colours, fonts, sizes); the method, the names, the order and the wording do not.

- Read the summary below before deriving, building or checking anything; open a section when you need its detail.
- The code implements every rule here in `scripts/cw_common.py`. Section 13 lists the function for each rule. Call
  that function; never re-type a rule in another script.
- Rule IDs in brackets point to the extraction specs: `figma.md`, `color.md`, `type.md`, `layout.md`,
  `tailwind.md`, `principles.md` and `critique.md`. `L1`–`L15` are the lessons in `figma.md` §4. `D1`–`D31`
  are the agency defaults in section 12.
- All Figma content is English, with British spelling. The skill talks to the designer in Turkish (D2).

## Contents and summary

The scripts implement every rule below; this page is what to keep in mind. Open a section when a step, a check or
the designer's question needs it, and section 12 for any D-number.

1. **Architecture (D3).** Four collections in fixed order: Primitives [Value], Theme [Light] or [Light, Dark],
   Responsive [Desktop, Tablet, Mobile], Component [Value]. Aliases are written `Collection:name`; only Primitives
   and the Responsive `scale/*`, `grid/*` and `col-span/*` groups hold raw numbers; only used steps exist.
2. **Naming.** Lower-case kebab-case slash paths, no dots (1.5px is `1-5`); raw primitives are named by px value,
   colour primitives by hue, Theme tokens by role; every collection keeps the house order.
3. **Scopes.** The narrowest scopes that cover the real bindings; primitives get `[]` (D31).
4. **WEB code syntax.** Each variable's CSS custom property, `var(--name)`, with the listed exceptions; a raw
   primitive carries its CSS value.
5. **Units, rem and scaling (D4–D6, D10, D30).** 1rem = 16 design px at each band's reference width, exact to five
   decimals; strokes, shadows and breakpoints stay px; three bands; the 15-step spacing scale; the 11px floor.
6. **Type (D7–D9, D17, D28).** Six roles and 21 style names with a monospace family, five and 19 without one, Display and Overline uppercase, styles bound to Responsive
   variables; a stand-in for a font Figma lacks.
7. **Descriptions.** Every variable and style has one, built from the house templates; never `< > & " '`; British
   English; every value a description states matches the value.
8. **Contrast (D11, D25, D26).** WCAG 2.2: 4.5:1 for text, 3:1 for large text, non-text and the focus ring; every
   Theme pair in every mode; a failing pair blocks the build unless the designer accepts a documented rule.
9. **Pages (D1, D19).** The 16 pages in fixed order and names, canvas `#111111` on all 16 of them, the three `---`
   dividers included; the designer's own pages are never renamed, deleted or recoloured.
10. **Styles.** Text styles bound to the role tokens, drop-shadow effect styles, one `Grid/Responsive`.
11. **CSS (D18).** Generated only from a model Figma has confirmed; one file per project, never edited by hand.
12. **Agency defaults D1–D31.** The table every D-number in the skill points to.
13. **Where each rule lives in code.** For maintainers changing the scripts; not needed at run time.

---

## 1. Architecture: four collections (D3) [figma.md §1.2]

| Order | Collection | Modes | Holds | May alias |
|---|---|---|---|---|
| 1 | Primitives | `Value` | Raw values: the colour ramps, spacing, radius, border width, font family, weight, size, line height, letter spacing and breakpoints | nothing |
| 2 | Theme | `Light`, or `Light` and `Dark` (D15) | Colour roles: surface, text, border, icon, action, field, focus, overlay, selection | Primitives |
| 3 | Responsive | `Desktop`, `Tablet`, `Mobile` (in this order; Desktop is the default) | scale, grid, col-span, max-width, padding, gap and the type roles (family, weight, size, line height) | Primitives; inside Responsive only `grid/*` and `col-span/*` |
| 4 | Component | `Value` | The generic core of D13: control, icon, card, media, focus-ring, divider, link, field | Primitives |

- **Qualified aliases.** Every alias in a model is written `Collection:name`, for example
  `Primitives:color/neutral/900`. A name can exist in two collections (`font-family/mono`, L10).
- **Raw values.** Only Primitives and the Responsive `scale/*`, `grid/*` and `col-span/*` groups hold raw
  numbers. Every other Responsive and Component variable aliases a primitive [tailwind.md §14.2 #5].
- **Only used steps.** A primitive exists only when a Theme, Responsive or Component variable aliases it
  [color.md F-ARCH-5; D21].
- **Scopes.** Scopes are always explicit; `ALL_SCOPES` is never used. Primitives get `[]`, so they stay out of
  the pickers. The one exception is `color/black-alpha/10`: `[EFFECT_COLOR]`, because the shadow styles bind it
  [figma.md §1.4; L12].
- **Publishing.** `hiddenFromPublishing` is false on every collection and variable (D31).
- **Same-value aliases** may share a picker. Client-01 itself does this (`col-span/12` → `grid/container`), so it
  is not a check [critique.md §3; D31].

## 2. Naming [figma.md §1.3; principles.md K-03]

- **Variable names** are slash paths of lower-case kebab-case segments: `action/primary/bg-hover`.
- **No dots.** Figma rejects a dot in a variable name. A decimal px value is written with a hyphen: 1.5px is
  `border-width/1-5` (`px_segment()`, `segment_px()`). The name `border-width/1.5` in D14 is written this way.
- **Raw primitives are named by their px value**: `spacing/24`, `radius/16`, `font-size/14`, `line-height/20`,
  `border-width/1`.
- **Colour names.** Primitive colours are named by hue and step: `color/orange/500`, `color/neutral/100`. Theme
  colours are named by role: `surface/brand`, `text/primary` [color.md F-PRIM-1].
  - The hue family is the nearest Tailwind v4 family by OKLCH hue (D21).
  - The neutral family is always `neutral` (D22).
- **Sizes in a set** are their own segment: `control/height/sm`, `md`, `lg`. A single compact variant of a
  default token takes `-sm`: `padding/section-y-sm`, `card/radius-sm` [B08 60:10].
- **Style names:**
  - text styles: `Role/SIZE`, for example `Display/XL`, `Heading/2XL`, `Body/MD`;
  - effect styles: `Shadow/KEY`, for example `Shadow/SM`;
  - one grid style: `Grid/Responsive` (D6).
- **Group order inside each collection** is fixed (`cw_common.HOUSE_ORDER`). The Plugin API cannot reorder
  variables, so the whole ordered list is planned before anything is created [L1].
  - Client-01's own API order has split groups (`scale/*`, `focus-ring/*`, `link/*`, `tag/*`). The house order is
    the order of the Figma panel, with each group at its first appearance. Test FX-order proves that
    `HOUSE_ORDER` reproduces Client-01's panel order in all four collections.

| Collection | Groups, in order | Member order |
|---|---|---|
| Primitives | color, spacing, radius, border-width, font-family, font-weight, font-size, line-height, letter-spacing, breakpoint | See below. |
| Theme | surface, text, border, icon, action, field, focus, overlay, selection | See below. |
| Responsive | scale, grid, col-span, max-width, padding, gap, font-family, font-weight, font-size, line-height, layout | See below. |
| Component | control, icon, card, media, focus-ring, link, field, tag, indicator, divider, hotspot | See below. |

Member order by collection:

- **Primitives**
  - color: white, black, paper, ink, transparent, neutral, then the brand, accent and status families, then the
    alphas.
  - The numeric groups run in ascending order.
  - font-weight: thin to black.
  - letter-spacing: tightest, tighter, tight, snug, normal, wide.
- **Theme**
  - surface: page, subtle, muted, raised, inverse, brand, accent, then the status `-subtle` surfaces.
  - text: primary, secondary, tertiary, placeholder, disabled, inverse, brand, brand-strong, on-brand, accent,
    accent-strong, on-accent, link, link-hover, then danger, success, warning, info.
  - action: primary, secondary, ghost, disabled. Inside each: bg, bg-hover, bg-pressed, fg, border, border-hover.
- **Responsive**
  - scale: unit, reference-width, min-width, max-width, reference-height, safe-height.
  - The type groups run by role (display, heading, body, label, overline, mono), sizes largest first.
- **Component**
  - Sizes run smallest first.

## 3. Scopes by token kind [figma.md §1.4]

| Tokens | Scopes |
|---|---|
| Primitives (all) | `[]`; `color/black-alpha/10` is `[EFFECT_COLOR]` |
| surface/* | FRAME_FILL, SHAPE_FILL |
| text/* | TEXT_FILL |
| text/link, text/link-hover | SHAPE_FILL, TEXT_FILL, STROKE_COLOR |
| border/subtle, border/default, border/contrast | FRAME_FILL, SHAPE_FILL, STROKE_COLOR |
| border/brand and the other state borders | STROKE_COLOR |
| icon/* | SHAPE_FILL, STROKE_COLOR |
| action/*/bg, bg-hover, bg-pressed | FRAME_FILL, SHAPE_FILL |
| action/*/fg | SHAPE_FILL, TEXT_FILL, STROKE_COLOR |
| action/*/border, border-hover | STROKE_COLOR |
| field/bg* | FRAME_FILL, SHAPE_FILL |
| field/border* | STROKE_COLOR |
| focus/ring | STROKE_COLOR |
| overlay/scrim | FRAME_FILL, SHAPE_FILL |
| overlay/hairline | FRAME_FILL, SHAPE_FILL, STROKE_COLOR |
| selection/bg | FRAME_FILL, SHAPE_FILL |
| selection/fg | TEXT_FILL |
| scale/reference-width, scale/reference-height | WIDTH_HEIGHT |
| scale/unit, min-width, max-width, safe-height (D10) | `[]` |
| grid/columns, margin, gutter, column-width | `[]` |
| grid/container, col-span/*, max-width/*, layout/* | WIDTH_HEIGHT |
| padding/*, gap/* | GAP |
| font-family/*, font-weight/*, font-size/*, line-height/* (Responsive roles) | FONT_FAMILY, FONT_WEIGHT, FONT_SIZE, LINE_HEIGHT respectively |
| Component heights and sizes | WIDTH_HEIGHT |
| icon/size/* with an icon font (Material Symbols): the glyphs are text nodes (D14) | WIDTH_HEIGHT, FONT_SIZE |
| Component paddings, gaps and offsets (focus-ring/offset, link/underline-offset) | GAP |
| Component radii | CORNER_RADIUS |
| Component stroke widths (control/border-width, focus-ring/width, link/underline-width, icon/stroke-width) | STROKE_FLOAT |
| divider/width | WIDTH_HEIGHT, STROKE_FLOAT |

Scopes were too broad in Client-01's first passes, for example focus/ring with EFFECT_COLOR. Give the narrowest
scopes that cover the real bindings [L2].

## 4. WEB code syntax = the CSS name [figma.md §1.5; tailwind.md §4.1–4.2]

The WEB code syntax of every variable is its CSS custom property, `var(--name)`. A raw primitive instead carries
the CSS value it stands for. The rule: a slash becomes a hyphen, and the group decides the prefix.

| Collection / group | CSS name or value | Example |
|---|---|---|
| Primitives color/<hue>/<step>, white, black, paper, ink | `--color-*` | `var(--color-neutral-100)` |
| Primitives color/transparent | `transparent` | |
| Primitives color/<base>-alpha/N | `color-mix(in oklab, var(--color-<base>) N%, transparent)` | |
| Primitives spacing/N, line-height/N | `0`, or `calc(var(--spacing) * N/4)` | spacing/24 → `calc(var(--spacing) * 6)` |
| Primitives radius/N, font-size/N | `N/16 rem`; radius/full → `calc(infinity * 1px)` | font-size/14 → `0.875rem` |
| Primitives border-width/N | `Npx` | `2px` |
| Primitives font-family/* | `--font-*` | `var(--font-sans)` |
| Primitives font-weight/* | `--font-weight-*`; regular → `normal` | `var(--font-weight-normal)` |
| Primitives letter-spacing/* | `--tracking-*` | `var(--tracking-tight)` |
| Primitives breakpoint/* | `--breakpoint-*` | `var(--breakpoint-tablet)` |
| Theme surface/* | `--background-color-*` | `var(--background-color-page)` |
| Theme text/* | `--text-color-*` | `var(--text-color-primary)` |
| Theme border/* | `--border-color-*` | `var(--border-color-default)` |
| Theme icon, action, field, focus, overlay, selection | `--color-<group>-*`, without the bg step | action/primary/bg-hover → `var(--color-action-primary-hover)`; field/bg → `var(--color-field)` |
| Responsive scale/* | `--size-*` | `var(--size-reference-width)` |
| Responsive max-width/* | `--container-*` | `var(--container-title)` |
| Responsive font-family/* | `--font-*` (the mono role shares `--font-mono` with the primitive) | `var(--font-display)` |
| Responsive font-size/<role>/<size> | `--text-<role>-<size>` | `var(--text-body-md)` |
| Responsive line-height/<role>/<size> | `--text-<role>-<size>--line-height` | |
| Responsive grid, col-span, padding, gap, font-weight, layout | slash → hyphen | `var(--padding-page-x)` |
| Component (all) | slash → hyphen | `var(--control-height-md)` |

The documented exceptions to the mechanical rule are these [B08 60:10]:

- Theme drops the bg step;
- line-height becomes the `--line-height` companion;
- font-weight/regular becomes `--font-weight-normal`;
- `--font-mono` is shared by the primitive and the role.

`web_syntax(role, name)` produces every row of the table. Test FX-web reproduces all 290 Client-01 syntaxes.

## 5. Units, rem and scaling [layout.md §2.1–2.3; tailwind.md §9.6; D4–D6, D10, D30]

### 5.1 Writing values

- **1rem = 16 design px** at the reference width of each band. rem = px ÷ 16, exact, up to 5 decimals
  (`css_rem`): 77.5px = `4.84375rem`. Every multiple of 0.5px is exact.
- **Zero.** In CSS, 0 is written `0` with no unit. In descriptions it is written `0rem`.
- **px kinds stay px:** strokes and everything that aliases a border-width primitive (including the focus-ring
  offset), shadows, breakpoints, and the scaling min and max widths.
- **Unitless:** scale/unit, scale/reference-width, scale/reference-height, scale/safe-height, grid/columns.
- **Other kinds:**
  - letter spacing: Figma percent ÷ 100 = em (`-4%` = `-0.04em`);
  - weights: bare numbers;
  - pills: `calc(infinity * 1px)`, which is 9999 in Figma.

### 5.2 Bands (D4)

| Band | Reference (w × h) | Breakpoint | Scaling range | Root at the range ends | Safe height |
|---|---|---|---|---|---|
| Mobile | 390 × 844 | base | 320–480 | 13.13px – 19.69px | 560 |
| Tablet | 768 × 1024 | 768 | 768–960 | 16px – 20px | 544 |
| Desktop | 1440 × 800 | 1200 | 1200–5120 | 13.33px – 56.89px | 640 |

- **Root size.** `html { font-size: clamp(min, 100vw, max) / (reference ÷ 16) }`.
- **Ultrawide guard** (Desktop only). The root is also capped at `100vh / (safe-height ÷ 16)`. There is no floor
  (R1-01, D10).
- **Validity.** A band's maximum width must stay below the next band's breakpoint, and each reference width must
  lie inside its own range [tailwind.md §14.4].

### 5.3 Spacing, grid and type scale

- **Spacing scale (D5).** 0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56, 64, 80, 120, 160. Never 2 or 6.
  - Ladder: Tablet = Desktop, and Mobile is one step down.
  - padding/* and gap/* alias the spacing primitives per mode.
- **Grid (D6).**
  - 12 / 8 / 4 columns.
  - Page margins 48 / 32 / 16 by default. Density moves them only within the spacing scale.
  - Gutters as in Client-01.
  - Only `Grid/Responsive` is created, bound to grid/columns, grid/margin and grid/gutter. Its tint is the brand
    accent step at 10% (D27).
- **Small-text floor.** No text renders below 11px.
  - Client-01 floors only its 12px sizes: `max(0.75rem, 11px)`.
  - New projects floor every size below 16px (D30): codegen `smallTextFloor = {belowPx: 16, floorPx: 11}`.
  - The floor is 11px. When the designer asks for smaller text, the project lowers it with `answers.json`
    `layout.smallTextFloor` (10, 10.5 or 11; never below 10). It is the designer's decision, never an assumption:
    a size under the floor is a failing check until they choose that size or the lower floor.
  - The floor is stated wherever the size is documented: `In code it never renders below 11px: max(<rem>, 11px).`

## 6. Type (D7–D9, D17, D28) [type.md]

- **Six roles:** Display, Heading, Body, Label, Overline, Mono. Mono exists only when the project names a monospace
  family (the owner's decision of 2026-12-07): without one there are five roles, 19 styles and no mono token. Each role has its own font-family and
  font-weight token in Responsive.
- **The style names:** Display XL, LG, MD · Heading 2XL, XL, LG, MD, SM, XS · Body XL, LG, MD, SM, XS · Label LG,
  MD, SM · Overline MD, SM · Mono MD, SM.
- **Uppercase roles.** Display and Overline are uppercase. The case word appears in the style's Tailwind hint.
- **Bindings.** Each text style binds exactly the four tokens of its own role: font-family/<role>,
  font-weight/<role>, font-size/<role>/<size> and line-height/<role>/<size> [L11].
- **Tracking primitives.**
  - Names: tightest −4%, tighter −3%, tight −2%, snug −1%, normal 0%, wide +8%. These are Client-01's values;
    `wide` is not Tailwind's 0.025em [critique.md §4].
  - Text styles apply letter spacing as a percentage equal to a primitive. Figma binds letter-spacing variables
    in px only.
- **Line-height ratios** have 3 decimals, rounded half up (68/64 = 1.063).
- **Weights (D8).**
  - `lighter` is Client-01: display 500, heading 400, body 300, label 400, overline 400, mono 300.
  - `standard` is one notch heavier on every role, and `bolder` is heavier again (`type.md`).
- **Optical sizing (D9).** If a web family has an opsz axis, the body rule sets `font-optical-sizing: none`.
- **Fonts not in Figma (D17, D28).**
  - The Figma value is the stand-in.
  - The CSS stack lists the real family first, then the stand-in, then the generic fallbacks. In the model this
    is `css.family` (the real family) plus `css.fallback`.
  - The description's `CSS: ` line repeats the stack without quotes.

## 7. Descriptions [figma.md §1.6; principles.md H-02, K-10; color.md §2.5; layout.md §2.15]

### 7.1 Rules

Every variable and style has a description.

1. **Forbidden characters.** Never write `< > & " '`. The Plugin API reads descriptions back HTML-escaped. Always
   write the full text; never patch a description you have read.
2. **Allowed non-ASCII.** Only `·` (U+00B7), `÷`, `−` (U+2212) and `×`.
3. **English, British spelling** in prose: colour, grey, centre, organise. CSS names keep the CSS spelling
   (`--color-*`).
4. **Values.** px first, then rem, exact.
   - Primitives: `16px · 1rem`.
   - Responsive and Component: `16px = 1rem`.
5. **Per-mode values** always run Desktop · Tablet · Mobile:
   `Desktop 48px = 3rem · Tablet 32px = 2rem · Mobile 16px = 1rem`.
   - A constant value: `16px = 1rem on every breakpoint`.
6. **The Tailwind hint.** It is the last sentence, `Tailwind: <classes>`, with no full stop after it.
   - State variants belong in the hint (`hover:`, `focus-visible:`, `aria-invalid:`, `selection:` …).
   - Width tokens used with border-, outline-, ring- or decoration- need `length:`, for example
     `border-(length:--control-border-width)`.
   - A description without a hint ends with a full stop.
7. **Primitives** point to their role tokens instead of a utility. The breakpoints are the exception:
   `Tailwind: tablet: variant`.
8. **Say what differs between Figma and code:**
   - `9999px in Figma, calc(infinity * 1px) in code`;
   - `1px in Figma and in code: it does not scale with the root font size.`
9. **Give the Figma recipe** where a binding needs one, for example the max-width wrapper sentence.
10. **Contrast** is written as `N.N:1 on white`. Use "on surface/page" when the page is not #FFFFFF (D22).

### 7.2 Templates

Each item gives the pattern first, then an example.

- **Colour primitive.**
  - `#HEX. Used by <up to 6 Theme tokens>[ and N more].`
  - Example: `#FF6900. Used by surface/brand, selection/bg.`
- **Spacing primitive.**
  - `16px · 1rem · spacing step 4: calc(var(--spacing) * 4). Base unit: --spacing = 0.25rem (4px). Raw spacing value; use padding/16 and gap/16 in the Responsive collection or a Component token.`
- **Theme token.**
  - `<role purpose>.[ <contrast or placement fact>.] Tailwind: <utility>`
  - Example: `Supporting copy. 7.8:1 on white. Tailwind: text-secondary`
- **Responsive ladder step.**
  - Example: `Padding. Desktop 24px = 1.5rem · Tablet 24px = 1.5rem · Mobile 20px = 1.25rem. Tailwind: p-(--padding-24)`
- **Component token.**
  - `<px> = <rem>. <purpose>. Tailwind: <utility>`
  - Example: `16px = 1rem. Horizontal padding of medium controls. Tailwind: px-(--control-padding-x-md)`
- **Text style.**
  - `<purpose>.[ Uppercase.] Tailwind: font-<role> text-<role>-<size>[ uppercase]. text-<role>-<size> sets size, line height, letter spacing and weight. Size/line-height px: Desktop a/b · Tablet c/d · Mobile e/f. Weight N. Letter-spacing Xem.[ floor sentence]`
- **Effect style.**
  - Example: `Resting elevation for raised surfaces. Two drop shadows, 0 1px 3px 0 and 0 1px 2px -1px, in color/black-alpha/10; px in code, they do not scale with the root font size. Tailwind: shadow-sm`
- **Grid style.**
  - Example: `Bound to grid/columns, grid/margin and grid/gutter. Follows the frame mode: Desktop 12 columns, margin 48px, gutter 24px · Tablet 8 columns, margin 32px, gutter 24px · Mobile 4 columns, margin 16px, gutter 16px.`
- **Without documentation boards (D19).**
  - Scale tokens end: `In code it feeds the root font-size formula of the theme CSS; it has no utility.`
  - This replaces Client-01's "of board 07".

### 7.3 Tools

- **Shared wording.** `cw_common.FRAGMENTS` holds the shared sentences verbatim, and `fragment(name, **values)`
  fills them in.
- **Builders.** `compose()` joins sentences and the hint. `used_by()` writes the "Used by" list.
  `per_mode_text()` writes the Desktop · Tablet · Mobile values.
- **Checking.** `lint_description()` checks a text.
  - Its errors break a house rule. Its warnings flag non-ASCII outside the house set and American spellings.
  - All Client-01 descriptions lint with 0 errors and 0 warnings.

## 8. Contrast policy (D11, D25, D26) [color.md §3]

- **Method.**
  - WCAG 2.x relative luminance from the resolved hex values.
  - Translucent colours are composited over their background first.
  - Verdicts come from the unrounded ratio.
- **Thresholds (WCAG 2.2).**

  | Kind | Ratio |
  |---|---|
  | Text | 4.5:1 |
  | Large text | 3:1 |
  | Non-text: icons, field edges, state borders, the focus ring against its adjacent colours | 3:1 |
  | Disabled content and decorative borders | exempt (stated in the report's contrast table) |

  The target is AA by default; AAA on request.
- **Large text in Figma px.**
  - The large-text size is 24px regular *as rendered*. Root scaling shrinks text at the narrow end of a band.
  - The Figma threshold is 24 ÷ (smallest min-width ÷ reference-width), rounded up to the next size in the type
    scale. For Client-01 that is 24 ÷ 0.8205 = 29.25, so 32px.
  - On Desktop the guard adds a height condition. Client-01: 32px stays at 24px or more while the viewport is at
    least 480px tall.
  - A large-only rule names the surfaces it applies to.
- **Coverage.** Every pair is checked automatically, in every Theme mode. That covers:
  - every text, icon and border token on every light surface;
  - the named pairs: on-brand on brand, inverse on inverse, each action fg on each bg state, placeholder and text
    on field, selection fg on bg, the focus ring on every surface;
  - equal-colour checks;
  - monotonic action states.
- **Failures.**
  - A failing pair blocks the build unless the designer accepts a documented exception. The check runs first;
    the skill asks only on a failure.
  - The brand-surface cases default to option A (D25).
- **Rounding.** Ratios have 1 decimal in descriptions (`ratio_text(r)`) and 2 decimals in the report
  (`ratio_text(r, 2)`).

## 9. Pages (D1, D19) [figma.md §1.1; `assets/pages.json`]

The 16 pages, in this order, named exactly like this:

| # | Page | # | Page |
|---|---|---|---|
| 1 | 🖼️ Cover | 9 | --- |
| 2 | 👀 Overview | 10 | 🔨 Iterations |
| 3 | 📈 Metrics | 11 | ➡️ Flows |
| 4 | --- | 12 | 🔍 Research |
| 5 | ✅ Screens | 13 | --- |
| 6 | ✅ Components | 14 | 🏀 Playground |
| 7 | ✅ Prototype | 15 | 👀 Inspiration |
| 8 | ✅ Motion | 16 | ❌ Archived |

- **Canvas.** The canvas is `#111111` on every house page, and that includes the three `---` dividers: to the Plugin
  API a divider is an ordinary page that takes a background and keeps it, so the build colours all 16 and `compare`
  reads all 16. The hand-off says "all 16 pages, the 3 dividers included"; a hand-off that leaves the dividers out
  describes a file this skill no longer builds. In an existing file the designer's own pages keep their canvas
  (ground rule 3 of SKILL.md). A `---` that already sits where a house divider belongs (between the house pages
  around it, in a file that has at least one house page by name) is that house divider and gets the canvas; any
  other `---` of the designer's stays as it is. In a file with no house page yet, every `---` is the designer's: the
  16 house pages are created as one block at the start, and the designer's pages follow in their own order.
- **New file.** The default page is renamed to the first page. No empty extra page is left.
- **Existing file.** Only the missing pages are added; the designer's pages are never renamed or deleted.
- **Overview** stays empty in v1 (no documentation boards).
- **Exact names.** `pages.json` stores the names with their code points (🖼️ and ➡️ carry U+FE0F).

## 10. Styles

- **Text styles.** Bound to the four role tokens (section 6). In house order: roles in order, sizes largest first.
- **Effect styles.**
  - Drop shadows only, named `Shadow/<KEY>`.
  - The layer colour is bound to `color/black-alpha/10`.
  - Geometry in px, in Figma and in code.
- **Grid style.** One `Grid/Responsive`, as in section 5.3 (D6; UD-7 option A).

## 11. CSS generation (D18) [tailwind.md §9, §14]

- **Confirmed models only.**
  - The theme CSS comes only from a model that Figma has confirmed: source `figma-verified` (every item hash
    matches the live file) or `figma` (ingested from a full dump).
  - `cw_tailwind.py` refuses a `spec` model with exit code 2.
- **One generated file per project:** `tokens/<slug>-theme.css`, plus `<css>.meta.json`.
  - It is never edited by hand; it is regenerated after any change in Figma.
  - Anatomy, mapping, dark mode and the utility rules: see `references/tailwind.md`.
- **Self-check.** Every token is checked in every band and every Theme mode against the Figma value.
  - Any mismatch or issue blocks the write.
  - Client-01 reproduces byte for byte with 693 checks, 0 mismatches and 0 issues (test T1).
- **Deferred.** Motion and z-index have no tokens; Tailwind's defaults stay and the CSS header says so (D16).

## 12. Agency defaults: decisions for v1

The owner can change any of these in one place. `docs/DECISIONS.md` keeps the reasons and the open items.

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

## 13. Where each rule lives in code (`scripts/cw_common.py`)

| Rule | Function or constant |
|---|---|
| Collections, modes, bands, spacing scale, type roles (D3–D7) | `COLLECTIONS`, `BAND_MODES`, `REFERENCE_WIDTHS`, `BREAKPOINTS`, `SCALING_RANGES`, `SAFE_HEIGHTS`, `REFERENCE_HEIGHTS`, `PAGE_MARGINS`, `GRID_COLUMNS`, `SPACING_SCALE`, `TYPE_ROLES` |
| Qualified references | `ref()`, `alias()`, `parse_ref()`, `resolve()`, `find_var()` |
| CSS name and WEB syntax (section 4) | `css_var_name()`, `web_syntax()`, `css_name_from_web()`, `style_key()`, `px_segment()`, `segment_px()` |
| Numbers and rem (section 5) | `fmt()`, `css_rem()`, `desc_rem()`, `px_eq_rem()`, `px_dot_rem()`, `per_mode_text()`, `em_from_percent()`, `percent_text()`, `root_px()`, `fixed()`, `ratio_text()` |
| Descriptions (section 7) | `FRAGMENTS`, `fragment()`, `compose()`, `hint()`, `used_by()`, `split_hint()`, `lint_description()`, `description_errors()` |
| House order (section 2) | `HOUSE_ORDER`, `STYLE_ORDER`, `house_sort()`, `house_sort_styles()`, `grouped()`, `house_order_problems()`, `contiguity_problems()` |
| Small-text floor (D30) | `HOUSE_SMALL_TEXT_FLOOR`, `CLIENT01_SMALL_TEXT_FLOOR`, `floor_applies()`, `floor_sentence()` |
| Codegen block and model skeleton | `house_codegen()`, `empty_model()` |
| Defaults and the anchor rule | `DEFAULT_ANSWERS`, `ANCHOR`, `apply_defaults()` |
| Validation | `validate_answers()`, `answers_warnings()`, `validate_model()`, `schema_errors()` |
| Font stacks (D17, D28) | `FONT_FALLBACKS`; `cw_tailwind.font_stack()`, `cw_tailwind.font_stack_plain()` |
