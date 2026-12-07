# Layout: scaling, spacing, grid, shapes, the Component core and the styles

`scripts/cw_layout.py` derives everything in a project that is not colour or type:

- the layout primitives;
- the Responsive layout groups;
- the Component core;
- the two shadow styles and the grid style;
- the layout part of the report, including what root scaling means for accessibility.

Client-01 is the anchor (BLUEPRINT 3.1). Its answers (`round`, `pill`, `balanced`) reproduce its values exactly. Every other option is a whole number of steps away on the same scales.

- Read the summary at the top of `house-rules.md` first. This file adds the layout numbers, the option tables and the module interface.
- Rule IDs:
  - L2.x is the layout extraction spec, section 2.x;
  - F1.x is `figma.md` section 1.x;
  - Dn is an agency default (BLUEPRINT section 4).

## Contents

1. Interface
2. Units, bands and root scaling (D4, D10)
3. Primitives
4. Responsive layout variables
5. The Component core (D13)
6. Option tables
7. Styles
8. Overrides
9. Report (`part["report"]`)
10. Accessibility consequences of root scaling
11. Client-01 regression (T2)

---

## 1. Interface

```python
part = cw_layout.derive(answers, context=None)
```

**`answers`** is msay-answers/1. `apply_defaults` runs inside the function.

- Pass the raw answers, as loaded. The tone only fills a field that was not answered (section 6.1), and only the raw answers show which fields those are.
- A caller that has only completed answers passes `context["defaultsUsed"]` instead (the `used` list from `cw_common.apply_defaults`).

**`context`** is optional. Its keys:

| Key | Meaning |
|---|---|
| `color` | The grid tint source (section 7.2): the colour Part from `cw_color.derive()` (or a model), `{"hex": "#RRGGBB", "primitive": "Primitives:color/<family>/<step>"}`, or `"#RRGGBB"`. |
| `defaultsUsed` | Dotted answer paths that took a default. They are merged with the ones `apply_defaults` finds. |
| `typeSizes` | The project's type sizes in design px. They sharpen the large-text and small-text numbers of the report. Without them the spacing scale stands in. |

**The Part** follows BLUEPRINT 3.3:

```
{"variables": {"primitives": [...], "theme": [], "responsive": [...], "component": [...]},
 "textStyles": [], "effectStyles": [Shadow/SM, Shadow/LG], "gridStyles": [Grid/Responsive],
 "report": {...}}
```

**Variable shape.** Each variable has the keys `name, type, web, scopes, description, values`, in that order. The WEB syntax comes from `cw_common.web_syntax`. Aliases are qualified, as in `{"alias": "Primitives:spacing/24"}`.

**Order.** Each collection is emitted in house order (`cw_common.house_sort`).

**Errors.** `derive` raises `CwError` in three cases:

- the answers are invalid;
- the context colour is not `#RRGGBB`;
- a grid leaves no column width.

Anything that can still be built but deserves a look goes to `report.warnings` (section 9).

**Other public helpers:**

- `bands()`
- `root_at(width, height)`
- `target_sentence(height_px, bands)`
- `grid_tint(answers, context)`
- `ladder(px)`
- `step(px, n)`
- `option_tables()`

**CLI.** Every command takes `--help`. The exit code is 2 on a `CwError` and 1 when the selftest fails. Output stays under 4 KB unless `--verbose` is given.

```
cw_layout.py derive ANSWERS [--color PART_JSON_OR_#RRGGBB] [--out PART.json] [--verbose]
cw_layout.py options
cw_layout.py selftest
```

---

## 2. Units, bands and root scaling (D4, D10) [L2.1–L2.3]

**1rem = 16 design px** at the reference width of each band.

- rem = px ÷ 16, exact, with up to 5 decimals. Every multiple of 0.5px is exact.
- Grid values that are not multiples of 0.5px raise a warning (section 9).

**The bands.** The Responsive modes are Desktop, Tablet and Mobile, in that order.

| Band | Reference w × h | Breakpoint | Scaling range | 1rem at the range ends | Safe height |
|---|---|---|---|---|---|
| Desktop | 1440 × 800 | `breakpoint/desktop` 1200 | 1200–5120 | 13.33px – 56.89px | 640 |
| Tablet | 768 × 1024 | `breakpoint/tablet` 768 | 768–960 | 16px – 20px | 544 |
| Mobile | 390 × 844 | base | 320–480 | 13.13px – 19.69px | 560 |

**Root font size.** For each band:

```
html { font-size: clamp(min, 100vw, max) / (reference ÷ 16) }
```

Desktop adds the ultrawide guard `min(…, 100vh / (safe height ÷ 16))`, which takes over above 2.25:1. The guard has no floor (D10).

**Reference widths.** `answers.layout.referenceWidths` may move them inside the ranges:

- Desktop 1200–1744. The cap keeps body text legible: at the 1200px breakpoint the root is 16 × 1200 ÷ the reference
  width, so with a reference above 1744 a 16px size renders below 11px. The D30 floor only lifts sizes under 16px,
  and the type order would invert (review defect 4);
- Tablet 768–960;
- Mobile 320–480.

Every rem value, root number and claim below is then recomputed.

**Fixed limits.** Breakpoints, scaling limits, reference heights and safe heights are house constants.

**Units that are not rem:**

- **Breakpoints stay px.** Media queries ignore the scaled root.
- **Strokes stay px.** That covers every border width, the focus-ring offset and the icon stroke.
- **Shadows stay px.**

**Page container.** In code the page container is `max-width: <Desktop reference ÷ 16>rem`, which is 90rem at 1440. It is centred, with `padding/page-x` on each side. The report carries the CSS (`pageContainer`).

---

## 3. Primitives

All primitives have scopes `[]`. Designers bind the role tokens.

| Group | Values | Notes |
|---|---|---|
| `spacing/*` | 0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56, 64, 80, 120, 160 (D5) | Never 2 or 6. Description: `4px · 0.25rem · spacing step 1: calc(var(--spacing) * 1). Base unit: --spacing = 0.25rem (4px). Raw spacing value; use padding/4 and gap/4 in the Responsive collection or a Component token.` |
| `radius/*` | Only the steps a Component radius uses, plus `radius/full` (9999) for a pill | Client-01: 4, 16, 24, 32, full. `soft` adds 8, 12 and 16; `sharp` and `square` use `radius/0`. |
| `border-width/*` | 1 and 2, plus the icon stroke when it is neither | A dot becomes a dash: 1.5px is `border-width/1-5`, 2.25px is `border-width/2-25` (`cw_common.px_segment`). The description says who uses the width: `1px hairline border.`, `2px border, used for the focus ring width and offset.`, `1.5px stroke width of outline icons.` |
| `breakpoint/*` | tablet 768, desktop 1200 | The only primitives with a hint (`Tailwind: tablet: variant`), the stated exception (R2-05 a). |

---

## 4. Responsive layout variables

There are 61 variables in house order:

- `scale/*`: 6;
- `grid/*`: 5;
- `col-span/1`–`12`;
- `max-width/*`: 4;
- `padding/*`: 3 named and 15 ladder steps;
- `gap/*`: 1 named and 15 ladder steps.

### 4.1 Groups

| Group | Values | Scopes | Rule |
|---|---|---|---|
| `scale/unit` | 16 | `[]` | Feeds the root formula of the theme CSS. |
| `scale/reference-width` | 1440 / 768 / 390 | WIDTH_HEIGHT | Bind a screen frame width to it. |
| `scale/min-width` | Desktop aliases `Primitives:breakpoint/desktop`, Tablet aliases `breakpoint/tablet`, Mobile 320 | `[]` | The lower scaling limit. |
| `scale/max-width` | 5120 / 960 / 480 | `[]` | Past it the root stops growing. |
| `scale/reference-height` | 800 / 1024 / 844 | WIDTH_HEIGHT | Full-screen sections in Figma; `min-height: 100svh` in code. |
| `scale/safe-height` | 640 / 544 / 560 | `[]` (D10) | The ultrawide guard and the pinned-scene fallback. |
| `grid/columns` | 12 / 8 / 4 | `[]` | Bound by Grid/Responsive. |
| `grid/margin` | Aliases spacing; density sets it (section 6.4) | `[]` | Bound by Grid/Responsive. Use `padding/page-x` in designs. |
| `grid/gutter` | 24 / 24 / 16, aliases spacing (D6) | `[]` | Bound by Grid/Responsive. Use `gap/gutter` in designs. |
| `grid/column-width` | (container − (columns − 1) × gutter) ÷ columns | `[]` | Reference only: columns are 1fr in CSS. |
| `grid/container` | reference − 2 × margin | WIDTH_HEIGHT | |
| `col-span/n` | n × column + (n − 1) × gutter | WIDTH_HEIGHT | `col-span/1` aliases `grid/column-width`. A span as wide as the grid of a mode aliases `grid/container`. |
| `max-width/*` | Alias `col-span/*` per mode (section 4.2) | WIDTH_HEIGHT | The wrapper recipe for text layers. |
| `padding/page-x` | Aliases `grid/margin` | GAP | |
| `padding/section-y`, `-sm` | Density sets them (section 6.4) | GAP | |
| `padding/N`, `gap/N` | The ladder of section 4.3 | GAP | |
| `gap/gutter` | Aliases `grid/gutter` | GAP | |

**Not built:** `layout/header-height`. A header is the designer's decision (D13).

### 4.2 col-span hints and text measures

The col-span hint depends on n and the column counts: Mobile C_M = 4, Tablet C_T = 8, Desktop C_D = 12. An unprefixed span wider than a smaller grid would add implicit tracks there.

| Span n | Hint |
|---|---|
| n ≤ C_M | `col-span-n` |
| n ≥ C_D | `col-span-full` |
| n ≤ C_T | `col-span-full tablet:col-span-n` |
| otherwise | `col-span-full desktop:col-span-n` |

Descriptions of spans wider than the Mobile grid add: "A span wider than the grid is capped at grid/container."

Text measures (L2.7), in columns per mode:

| Measure | Desktop | Tablet | Mobile | Used for |
|---|---|---|---|---|
| display | 12 | 8 | 4 | full-width display lines |
| title | 6 | 6 | 4 | section titles and headings |
| description | 4 | 5 | 4 | body copy and descriptions |
| caption | 3 | 4 | 4 | captions, notes and short labels |

### 4.3 The spacing ladder (D5) [L2.8]

- Values of 16 and below are the same in every mode.
- From 20 up, Tablet = Desktop and Mobile is one step down the scale.

| Desktop and Tablet | 20 | 24 | 32 | 40 | 48 | 56 | 64 | 80 | 120 | 160 |
|---|---|---|---|---|---|---|---|---|---|---|
| Mobile | 16 | 20 | 24 | 32 | 40 | 48 | 56 | 64 | 80 | 120 |

---

## 5. The Component core (D13) [L2.11, L2.12]

Every size aliases one of the 15 spacing values. Every radius aliases a radius primitive. Every stroke aliases a border-width primitive.

Tokens set by density (section 6.4):

| Token | Scopes | compact | balanced (Client-01) | airy |
|---|---|---|---|---|
| control/height/sm, md, lg | WIDTH_HEIGHT | 24, 32, 40 | 32, 40, 48 | 40, 48, 56 |
| control/padding-x/sm, md, lg | GAP | 8, 12, 20 | 12, 16, 24 | 16, 20, 32 |
| control/gap | GAP | 4 | 8 | 12 |
| field/gap | GAP | 4 | 8 | 12 |
| link/gap | GAP | 4 | 4 | 8 |

Tokens set by the other options:

| Token | Scopes | Set by |
|---|---|---|
| control/radius | CORNER_RADIUS | `shape.control` |
| card/radius, card/radius-sm, media/radius, focus-ring/radius | CORNER_RADIUS | `shape.corner` |
| icon/size/sm, md, lg | WIDTH_HEIGHT; WIDTH_HEIGHT and FONT_SIZE for an icon font (Material Symbols), whose glyphs are text nodes | the icon library |
| icon/stroke-width | STROKE_FLOAT | the icon library; only for stroke styles (D14) |

Fixed tokens:

| Token | Value | Scopes |
|---|---|---|
| link/underline-offset | 4 | GAP |
| control/border-width | border-width/1 | STROKE_FLOAT |
| focus-ring/width | border-width/2 | STROKE_FLOAT |
| focus-ring/offset | border-width/2 | GAP (drawn as padding of the ring frame) |
| link/underline-width | border-width/1 | STROKE_FLOAT |
| divider/width | border-width/1 | WIDTH_HEIGHT, STROKE_FLOAT |

**Not built:** `tag/*`, `indicator/*`, `hotspot/*` (Client-01 only).

**Generic wording.** Descriptions keep Client-01's wording, except where it named Client-01 objects:

- `control/height/sm`: "small buttons and small icon buttons";
- `media/radius`: "media frames: images, video and embeds";
- `focus-ring/offset`: "bind it to the padding of the ring frame";
- `focus-ring/radius` ends "Pill controls use control/radius", or "Controls use …" when controls are not pills.

**The WCAG 2.5.5 sentence.** `control/height/lg` carries a target sentence computed from the bands and the height (`target_sentence`; section 10).

---

## 6. Option tables

### 6.1 Tone defaults (BLUEPRINT 3.1; same values as `interview.md` 5.4)

The tone fills `shape.corner`, `shape.control` and `density` only when the answers leave them out. The report names the source of each: `answer`, `tone:<tone>` or `default`.

| Tone | corner | control | density |
|---|---|---|---|
| minimal (Client-01) | round | pill | balanced |
| editorial | sharp | square | airy |
| technical | soft | rounded | compact |
| warm | soft | rounded | balanced |
| playful | round | pill | balanced |

### 6.2 Corners (`shape.corner`): cards, panels, media and the focus ring on text links

| Corner | card/radius | card/radius-sm | media/radius | focus-ring/radius |
|---|---|---|---|---|
| sharp | 0 | 0 | 0 | 0 |
| soft | 12 | 8 | 16 | 4 |
| round (Client-01) | 24 | 16 | 32 | 4 |

`soft` is half of `round`.

### 6.3 Controls (`shape.control`): buttons, inputs, tags, icon buttons

| Control | control/radius | Description opening |
|---|---|---|
| square | radius/0 | "Square corners for …" |
| rounded | radius/8 | "Rounded corners for …" |
| pill (Client-01) | radius/full | "9999px in Figma, calc(infinity * 1px) in code: fully rounded. Pill shape for …" |

`rounded` is 8px. That is at most a third of the smallest control height (24px when compact), so it never reads as a pill.

### 6.4 Density (D5, D6)

**Margins and section padding:**

| Token (Desktop / Tablet / Mobile) | compact | balanced (Client-01) | airy |
|---|---|---|---|
| grid/margin = padding/page-x | 24 / 24 / 16 | 48 / 32 / 16 | 120 / 40 / 20 |
| grid/gutter = gap/gutter | 24 / 24 / 16 | 24 / 24 / 16 | 24 / 24 / 16 |
| padding/section-y | 120 / 80 / 64 | 160 / 120 / 80 | 160 / 160 / 120 |
| padding/section-y-sm | 64 / 56 / 40 | 80 / 64 / 48 | 120 / 80 / 56 |

The Component values are in section 5.

**Steps.**

- Component sizes and section padding move one step of the 15-value scale.
- Section padding is capped at 160.
- Two floors apply: the Mobile margin stays 16, and link/gap stays 4.

**Gutters are fixed (D6).** Density moves only the page margins.

**The Desktop margin.**

- With the fixed 24px gutter, the 12 columns of the 1440 artboard are rem-exact (multiples of 0.5px) only when 2 × margin is a multiple of 6. On the scale, that means 24, 48 or 120.
- So compact takes 24 and airy takes 120 (a 1200px content width), not the next step.
- Tablet and Mobile are exact for every margin on the scale.

**Answered margins.** The density sets the page margins, and `answers.json` holds no `layout.pageMargin` unless the designer brought their own. An answered `layout.pageMargin` wins over the density (a mode it leaves out keeps the density's margin), and the report says `answer`. 48 / 32 / 16 is the placeholder for "not answered": it is never a default in `answers.json`, `cw_common.py validate` refuses it, and `parameters` reads it as no answer. A designer who wants exactly 48 / 32 / 16 with another density gets it through `overrides` on `Responsive:grid/margin`, one per mode. Without an answer, the preview and the report list the margins really used under the agency defaults, with the reason "yoğunluğa göre ({yoğunluk})".

**Answered small-text floor.** `layout.smallTextFloor` (10, 10.5 or 11) is written only when the designer asks for text below 11px. It replaces the 11px of the house floor in the type derivation, the CSS (`max(<rem>, 10px)`), the accessibility numbers and the report; `cw_common.project_small_text_floor` holds the rule. Without it the floor is 11px.

**Resulting grids at 1440 / 768 / 390:**

| Density | Desktop: container, column | Tablet: container, column | Mobile: container, column |
|---|---|---|---|
| compact | 1392, 94 | 720, 69 | 358, 77.5 |
| balanced | 1344, 90 | 704, 67 | 358, 77.5 |
| airy | 1200, 78 | 688, 65 | 350, 75.5 |

### 6.5 Icon libraries (D14)

The library sets the icon sizes and the stroke. The library name, package and licence go into the `icon/size/md` description, for example "Icon library: Lucide (lucide-react), ISC licence.", and into `report.options.icons`.

| Library | Package | Licence | Sizes sm/md/lg | Style → stroke at 24px | Stroke token |
|---|---|---|---|---|---|
| lucide | lucide-react | ISC | 16/20/24 | outline 2 | yes; an answered stroke wins |
| tabler | @tabler/icons-react | MIT | 16/20/24 | outline 2; filled: none | outline only; an answered stroke wins |
| heroicons | @heroicons/react | MIT | 16/20/24 | outline 1.5; solid: none | outline only; fixed at 1.5 (an other answer is warned and ignored) |
| phosphor | @phosphor-icons/react | MIT | 16/20/24 | thin 0.75, light 1.125, regular 1.5, bold 2.25, duotone 1.5; fill: none | reference only in code (below) |
| material-symbols | material-symbols | Apache-2.0 | 20/24/32 | outlined, rounded, sharp: an icon font, no stroke | none; `icon/size/*` also gets the FONT_SIZE scope, and the size hints add `text-(length:--icon-size-*)` |
| remix | @remixicon/react | Remix Icon License | 16/20/24 | line, fill: filled outlines | none |
| custom | none | the project's | 16/20/24 | the answered `strokeWidth` | yes when given; an outline set without a stroke is warned (ask the designer) |

Library notes:

- **Phosphor.** The 256-unit grid strokes are 8, 12, 16 and 24 units, × 24/256 at 24px.
- **Material Symbols.** The default axes are FILL 0, wght 400, GRAD 0 and opsz = the icon size. opsz runs from 20 to 48, so the sizes start at 20.
- **Remix Icon** left Apache-2.0 for its own licence. The report asks to check its terms.

**Stroke token rules:**

- **Primitive.** `icon/stroke-width` aliases `border-width/<stroke>`. A 1.5px library adds `border-width/1-5`, a 2.25px weight adds `border-width/2-25`, and 1 and 2 reuse the existing widths.
- **Stroke-based SVG libraries (Lucide, Tabler, Heroicons, custom).** The token is px in Figma and in code, like every border (L2.11).
  - In Figma, the stroke weight of the icon vectors is bound to it.
  - In code, a CSS px stroke on an SVG is in viewBox units and would scale with the icon. So the description asks for `vector-effect: non-scaling-stroke`, so that 16px and 20px icons keep the Figma weight. Lucide's `absoluteStrokeWidth` does the same.
  - Hint: `stroke-(length:--icon-stroke-width)`.
- **Phosphor.**
  - It renders filled shapes in code; its `weight` prop sets the line weight, in proportion to the icon size. So in code the token is a reference only, and its description has no hint.
  - In Figma it is the weight to draw custom icons with, so they match the set.

---

## 7. Styles

### 7.1 Effect styles [F1.8; D27]

| Style | Layers (x, y, blur, spread) | Hint |
|---|---|---|
| Shadow/SM | (0, 1, 3, 0) and (0, 1, 2, −1) | `shadow-sm` |
| Shadow/LG | (0, 10, 15, −3) and (0, 4, 6, −4) | `shadow-lg` |

- Every layer is a visible DROP_SHADOW in `{r 0, g 0, b 0, a 0.1}`.
- The layer colour has `boundColor: "Primitives:color/black-alpha/10"`. `cw_color` makes that primitive with the EFFECT_COLOR scope.
- The geometry is Tailwind v4's, in px in Figma and in code.
- The descriptions are Client-01's, word for word.

### 7.2 Grid/Responsive and its tint (D6, D27) [F1.9]

**The grid.**

- One COLUMNS grid, STRETCH alignment.
- `offset`, `count` and `gutterSize` are bound to `Responsive:grid/margin`, `grid/columns` and `grid/gutter`, so the grid follows the frame mode.
- The raw numbers are the Desktop ones.
- No static grid copies are made (UD-7 option A).
- Description: "Bound to grid/columns, grid/margin and grid/gutter. Follows the frame mode: Desktop 12 columns, margin 48px, gutter 24px · …"

**The tint is the brand accent step at 10%.** "Brand accent step" means the primitive that Theme `surface/brand` aliases: Client-01 `color/orange/500`, #FF6900. `grid_tint(answers, context)` looks for it in this order:

1. **`context["color"]`.** It may be:
   - a colour Part from `cw_color.derive()`, or a model: the module takes the `surface/brand` primitive (its first mode), and the colour comes from `cw_color.grid_tint(part)`;
   - `{"hex": "#RRGGBB", "primitive": "Primitives:color/<family>/<step>" or null}`;
   - `"#RRGGBB"`.
2. **`cw_color.derive(answers)`,** when the context has no colour. The module then proceeds as in step 1. The raw answers are passed on.
3. **The answers,** when the colour module is missing or fails. The fallback order is the brand colour, then accent, then ink, then #000000. There is no primitive, and a failure of the colour module is a warning.

**The colour.** It has 2-decimal channels at alpha 0.1: `{r 1, g 0.41, b 0, a 0.1}`. That is Client-01's stored form and `cw_color.grid_tint`'s.

**`boundColor`.** Figma cannot bind a layout-grid colour; the bindable grid fields are only sectionSize, count, offset and gutterSize. So the colour is a copy.

- When the primitive is known, `boundColor` records it.
- It is a record only: `cw_figma` never writes it, and checks ignore it.

`report.gridTint` holds `{hex, alpha, color, primitive, source}`.

**Wiring in `cw_model`.** Pass `context={"color": colour_part}`, so that layout and colour share one derivation.

---

## 8. Overrides

`derive` applies the overrides that target layout parameters. Every layout override gets a record in `report.overrides`: `{token, mode, value, status: applied | rejected, reason}`.

- Rejected overrides are also warnings.
- Overrides of other modules' tokens (Theme, colour and type) are left alone and not listed.
- `cw_model` skips the records already handled here.

**Applied:**

| Token | Mode | Accepted values |
|---|---|---|
| `Responsive:grid/margin`, `Responsive:padding/page-x` | one mode or all modes | a spacing value: a number or `{"alias": "Primitives:spacing/N"}` |
| `Responsive:grid/gutter`, `Responsive:gap/gutter` | one mode or all modes | a spacing value |
| `Responsive:padding/section-y`, `padding/section-y-sm` | one mode or all modes | a spacing value |
| `Component:control/height/*`, `control/padding-x/*`, `control/gap`, `field/gap`, `link/gap`, `link/underline-offset`, `icon/size/*` | — | a non-zero spacing value |
| `Component:control/radius`, `card/radius`, `card/radius-sm`, `media/radius`, `focus-ring/radius` | — | a spacing value, 9999 or `"full"`, or a radius primitive alias |
| `Component:icon/stroke-width` | — | above 0 and at most 4px |

After an override:

- The grid is recomputed, and an inexact grid is warned.
- The radius and border-width primitives follow what is used.

**Rejected, as house rules:**

- `scale/*`;
- `grid/columns`, `grid/column-width` and `grid/container`;
- `col-span/*` and `max-width/*`;
- `padding/N` and `gap/N`;
- the fixed stroke widths: control/border-width, focus-ring/width and offset, link/underline-width, divider/width;
- every layout primitive: spacing, radius, border-width, breakpoint.

---

## 9. Report (`part["report"]`)

`preview` and `FOUNDATION-REPORT.md` render it in Turkish.

| Key | Content |
|---|---|
| `module` | `"layout"` |
| `options` | corner, control and density, each `{value, source}`, plus corner values, control radius, `pageMargin {source, values}` and `icons` (library, name, style, stroke, sizes, packages, licence, url, grid, notes, source) |
| `defaultsUsed` | The layout-related answer paths that took a default |
| `bands` | The band constants, plus 1rem at the range ends and the reference and safe heights in rem |
| `pageContainer` | The 90rem container and the `.page-grid` CSS |
| `rootTable` | 1rem and the scale at the device widths, from 320 to 5120 |
| `bandEdges` | The root jump at 768 and at 1200 |
| `breakpoints` | The two breakpoints and their variants |
| `rem` | rem tables: spacing, ladder, named padding and gaps, grid per mode, col-spans with hints, measures, Component values (alias, px, CSS, unit) |
| `gridTint` | Section 7.2 |
| `a11y` | Section 10, plus `linesTr`: the Turkish summary lines |
| `excluded` | `layout/header-height`; `tag/*`, `indicator/*`, `hotspot/*`; `Grid/Desktop 12`, `Grid/Tablet 8`, `Grid/Mobile 4` |
| `overrides` | Section 8 |
| `warnings` | See below |

`warnings` covers:

- grid widths that are not multiples of 0.5px;
- section padding that grows towards Mobile;
- rejected overrides;
- icon answers that were ignored;
- a custom outline set without a stroke;
- a tint fallback.

---

## 10. Accessibility consequences of root scaling [L2.19, L3]

Every number is computed from the bands, never typed. These are the Client-01 values.

| Topic | Rule | Client-01 numbers |
|---|---|---|
| Root range | `min-width ÷ reference × 16` to `max-width ÷ reference × 16` | Mobile 13.13–19.69, Tablet 16–20, Desktop 13.33–56.89px |
| Band edges | Sizes jump at the breakpoints | 768: 19.69 → 16px; 1200: 20 → 13.33px |
| Ultrawide guard | Above 2.25:1, 1rem = height ÷ 40, with no floor | The Desktop root falls below the smallest band root (13.13px) below 525px tall |
| Browser zoom | Factor = zoom × root(W ÷ zoom) ÷ root(W). Zoom has no effect while the CSS width stays in one scaling range, and enlarges where the root is fixed: below 320, 480–767, 960–1199, above 5120 | 200%: 1280 → 2.77×, 1440 → 2.46×, 1920 → 1.88×, 2400–5120 → 1×, 6000 → 1.17×. 400% at 1280 → 3.69× |
| Browser font size | Not followed: the root comes from the viewport (a trade-off) | — |
| Large text | 24px regular or 18.67px bold as rendered, ÷ the smallest scale (0.8205) | 29.25px, so 32px regular in Figma; 22.75px, so 24px bold. On desktop this holds while the window is at least 480px tall (bold 498px) |
| Small-text floor (D30) | `max(rem, 11px)` takes over when 1rem < 11 × 16 ÷ size | 12px: below 14.67px, i.e. mobile below 358 wide, desktop below 1320 wide or 587 tall. 14px: below 12.57px, i.e. desktop below 503 tall |
| Target size, WCAG 2.5.5 (44px) | Root needed = 44 × 16 ÷ height | control/height/lg 48: 1rem ≥ 14.67px, from 358 wide on mobile, always on tablet, from 1320 wide and 587 tall on desktop. Smaller elsewhere: 39.4px at 320, 40px at 1200 |
| Target size, WCAG 2.5.8 (24px) | The smallest root at 320 × 480 and up | 12px (desktop 1200 × 480): control/height/sm 32 renders at 24.0px. Compact `sm` (24) renders at 18px, which the report flags |
| Scrollbar | 100vw includes a classic 15–17px scrollbar. The fluid grid absorbs it as a loss of content width | 320: 5.11–5.79%; 390: 4.19–4.75%; 768: 2.13–2.41%; 1200: 1.34–1.52%; 1440: 1.12–1.26% |

**Target sentences for other heights:**

- **40px:** "from 429px wide on mobile, from 845px wide on tablet, and from 1584px wide and 704px tall on desktop".
- **56px:** "always on mobile and tablet, and on desktop while the viewport is at least 503px tall".

---

## 11. Client-01 regression (T2)

`tests/test_layout.py` checks the derived output against `tests/fixtures/client01/model.json`.

`tests/fixtures/client01/answers.json` reproduces the following exactly:

- the layout primitives;
- the Responsive layout variables;
- the Component variables;
- both effect styles;
- Grid/Responsive.

"Exactly" covers names, types, WEB syntax, scopes, values and descriptions. The grid colour (`g 0.41`) is included.

**Differences, all listed in the test:**

| Kind | What | Why |
|---|---|---|
| Excluded | `layout/header-height`, `tag/height`, `tag/padding-x`, `tag/gap`, `indicator/size/sm`, `indicator/size/md`, `hotspot/size`, `hotspot/halo`; the grid styles `Grid/Desktop 12`, `Grid/Tablet 8`, `Grid/Mobile 4` | D13, D6 |
| Added | `border-width/1-5`, `icon/stroke-width` | D14: Client-01's raw 1.5px icon stroke becomes a token |
| Description | scale/unit, scale/reference-width, scale/min-width, scale/max-width: "formula of board 07" becomes "formula of the theme CSS" | D19: no docs boards |
| Description | control/height/sm drops "and the hotspot label"; media/radius "media and 3D stage frames" becomes "media frames: images, video and embeds" | D13: generic core |
| Description | focus-ring/offset drops ", as the board 06 samples do; the UI kit ring layers still use a raw offset" | D19 |
| Description | icon/size/md adds "Icons: custom outline icons drawn for this project on a 24px grid." | D14 |
| Record | Grid/Responsive gains `boundColor: Primitives:color/orange/500` | D27, a record only |
| Order | The derived collections are in house order. The fixture keeps Figma's creation order. T2 compares by name | house rules section 2 |

**CSS check.** The Client-01 model with its layout replaced by the derived part generates with 0 issues and 0 mismatches. Its CSS equals `expected.css` minus the excluded tokens, plus `--icon-stroke-width: 1.5px;`.
