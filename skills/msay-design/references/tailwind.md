# Tailwind CSS v4 theme

What the skill writes for code, how the file is built, and how developers use it.

- **Generator:** `scripts/cw_tailwind.py`.
- **Sources:** the extraction spec `tailwind.md` (§2–§9, §14) and the Client-01 theme file. The Client-01 file is
  reproduced byte for byte by test T1.

## Contents

1. The deliverable
2. Anatomy, in file order
3. Token → CSS name → utility
4. Units in the CSS
5. Dark mode (D15)
6. Utility rules for developers
7. How to regenerate
8. What the generator checks before it writes

---

## 1. The deliverable

- **Files.** `tokens/<slug>-theme.css` and `tokens/<slug>-theme.css.meta.json`, written next to the model file by
  default.
- **Generated, never hand-edited.** The header says so. Change the value in Figma, then regenerate (section 7).
- **Confirmed models only (D18).**
  - The CSS is written only from a model Figma has confirmed: `figma-verified` (from `cw_figma.py compare`) or
    `figma` (from a full dump).
  - A `spec` model is refused with exit code 2.
- **Use it in a project** (Tailwind CSS v4, CSS-first):

  ```css
  @import "tailwindcss";
  @import "./tokens/kavruk-theme.css";
  ```

## 2. Anatomy, in file order

| # | Block | Holds |
|---|---|---|
| 1 | Header comment | Project name, reference widths (largest first), "code uses rem (px / 16)", the px exceptions, the small-text floor sentence, the dark-mode line (dark projects), the deferred note (motion) |
| 2 | `@custom-variant dark (&:where(.dark, .dark *));` | Dark projects only (D15) |
| 3 | `@theme static { … }` | The 9 namespace clears and `--spacing: 0.25rem`. Then, in collection order: Primitives that have a CSS variable; Theme colours (Light); Responsive tokens in theme namespaces, at the base band. Then the text-style companions and the shadows |
| 4 | `.dark { … }` | Dark projects only: the Theme colours whose Dark value differs, nothing else |
| 5 | `:root { … }` | The other Responsive tokens and every Component token, at the base band (Mobile) |
| 6 | `@media (min-width: 768px) { :root { … } }`, then `(min-width: 1200px)` | Only the values that change from the band before (mobile first). This includes the theme-namespace type and max-width tokens declared in @theme |
| 7 | `@layer base { … }` | Root scaling and `scrollbar-gutter: stable`; the ultrawide guard (Desktop); body defaults from `Body/MD`; one global `:focus-visible` ring; `::selection` |

### 2.1 Inside the blocks

- **Group comments.** Inside each block, variables are grouped as in the Figma panel, with a
  `/* Collection / group */` comment per group.
- **Values that alias** a token with its own CSS variable are written `var(--that-token)`.
- **Values that alias a raw primitive** are written as the literal, with a px comment:
  `--padding-48: 2.5rem; /* 40px */`.

### 2.2 Why `@theme static`

- **Every variable stays.** Tailwind normally drops theme variables that no utility uses; `static` keeps them all.
  Components can then read any token with `var()`.
- **The clears.** `--breakpoint-*`, `--color-*`, `--font-*`, `--font-weight-*`, `--tracking-*`, `--text-*`,
  `--container-*`, `--shadow-*` and `--radius-*` are set to `initial`.
  - Only the project's own scales exist.
  - The Component radius tokens replace Tailwind's radius scale.
- **Not cleared.** Namespaces the project does not define keep Tailwind's defaults: `--ease-*`, `--animate-*`,
  `--blur-*`, `--leading-*`, `--inset-shadow-*`, `--drop-shadow-*` …
  - Motion and z-index are deferred (D16), so their defaults stay on purpose.
- **`--spacing: 0.25rem`** is stated, not cleared. The spacing primitives are `calc(var(--spacing) * n)`.

## 3. Token → CSS name → utility

| Figma | CSS name | Placement | Utility |
|---|---|---|---|
| Primitives color/<hue>/<step>, white, black, paper, ink | `--color-*` | @theme | aliased by Theme; never used in components |
| Primitives transparent, *-alpha/N | `transparent`, `color-mix(in oklab, var(--color-<base>) N%, transparent)` | value only | aliased by Theme |
| Primitives spacing, radius, border-width, font-size, line-height | no variable: the value | value only | aliased by Responsive and Component |
| Primitives font-family/* | `--font-*` | @theme | aliased by the role families |
| Primitives font-weight/* | `--font-weight-*` (regular → normal) | @theme | `font-light`, `font-normal` … (prefer the role weights) |
| Primitives letter-spacing/* | `--tracking-*` | @theme | set by `text-<role>-<size>` |
| Primitives breakpoint/* | `--breakpoint-*` | @theme | `tablet:`, `desktop:`, `max-tablet:`, `max-desktop:` |
| Theme surface/* | `--background-color-*` | @theme | `bg-page`, `bg-subtle` … |
| Theme text/* | `--text-color-*` | @theme | `text-primary`, `text-secondary` … |
| Theme border/* | `--border-color-*` | @theme | `border-default` … |
| Theme icon, action, field, focus, overlay, selection | `--color-<group>-*` (bg step dropped) | @theme | any colour utility: `bg-action-primary`, `text-icon-brand`, `outline-focus-ring` |
| Responsive scale/* | `--size-*` | :root | none: the root font-size formula |
| Responsive grid/* | `--grid-*` | :root | page grid CSS (section 6) |
| Responsive col-span/* | `--col-span-*` | :root | `max-w-(--col-span-6)` as a cap |
| Responsive max-width/* | `--container-*` | @theme | `max-w-title` |
| Responsive padding/*, gap/* | `--padding-*`, `--gap-*` | :root | `px-(--padding-page-x)`, `gap-(--gap-gutter)` |
| Responsive font-family/<role> | `--font-<role>` | @theme | `font-display`, `font-body` … |
| Responsive font-weight/<role> | `--font-weight-<role>` | @theme | none of its own: set by `text-<role>-<size>` |
| Responsive font-size/<role>/<size> | `--text-<role>-<size>` | @theme | `text-display-xl` … |
| Responsive line-height/<role>/<size> | `--text-<role>-<size>--line-height` | @theme | set by `text-<role>-<size>` |
| Text style Role/SIZE | `--text-<key>--letter-spacing`, `--text-<key>--font-weight` | @theme | set by `text-<key>` |
| Effect style Shadow/KEY | `--shadow-<key>` | @theme | `shadow-sm` … |
| Component (all) | `--<group>-…` | :root | custom-property shorthand: `h-(--control-height-md)` |

- **Placement.** Names in the theme namespaces (`--color-`, `--background-color-`, `--text-color-`,
  `--border-color-`, `--font-`, `--tracking-`, `--text-`, `--container-`, `--shadow-`, `--breakpoint-`) go in
  @theme.
  - Everything else goes in :root.
  - `--padding-*`, `--gap-*`, `--spacing-*` and `--radius-*` never go in @theme.
- **Shared name.** The Responsive role `font-family/mono` and the primitive share `--font-mono`, declared once.

## 4. Units in the CSS

| Kind | Written as | Tokens |
|---|---|---|
| rem | px ÷ 16, up to 5 decimals, `/* Npx */` comment; `0` has no unit | sizes, spacing, radii, line heights, type sizes, widths |
| px | `Npx` | strokes and everything aliasing a border-width primitive (focus-ring offset too), shadows, breakpoints, `--size-min-width`, `--size-max-width` |
| unitless | bare number | `--size-unit`, `--size-reference-width`, `--size-reference-height`, `--size-safe-height`, `--grid-columns` |
| em | percent ÷ 100 | `--tracking-*` |
| number | bare number | font weights |
| pill | `calc(infinity * 1px)`, comment `pill` | radius/full and its aliases |
| floor | `max(<rem>, 11px)`, comment `Npx, never below 11px` | type sizes the floor covers (Client-01: 12px; new projects: below 16px, D30) |

**Root scaling.** The root font size is `clamp(min, 100vw, max) / (reference ÷ 16)` per band, so every rem value
follows the viewport inside its band.

- 1rem = 16px exactly at the reference widths (1440 / 768 / 390).
- On Desktop the ultrawide guard also caps the root at `100vh / (safe-height ÷ 16)`.

## 5. Dark mode (D15)

**How it is built.**

- Theme gets a second mode, `Dark`, whose values alias the same primitives as Light.
- The generator writes the Light values in @theme. It writes only the Theme variables whose Dark value differs
  into one unlayered block:

  ```css
  @custom-variant dark (&:where(.dark, .dark *));
  …
  .dark {
    /* Theme / surface */
    --background-color-page: var(--color-neutral-950);
    …
  }
  ```

- Tailwind places @theme variables in `@layer theme`. The unlayered `.dark` block therefore wins over them
  without any extra specificity.
- Utilities such as `bg-page` read `var(--background-color-page)`, so they switch with no `dark:` prefix.
  Verified with the Tailwind CLI.

**How to use it.**

- Put `class="dark"` on `<html>` to switch the whole page. It also works on a container, for a dark section.
- `dark:` utilities follow the class, not the operating system, because of the custom variant. To follow the
  system preference, set the class from `matchMedia('(prefers-color-scheme: dark)')` in a small inline script,
  before the first paint.
- **Native controls.** The theme file holds tokens only. For dark native scrollbars and form controls, add
  `.dark { color-scheme: dark; }` to the project's own CSS.
- **No `dark:` for Theme colours.** Use the Theme tokens and let them switch. Reserve `dark:` for things that
  are not tokens, for example swapping an image.

**Checks.**

- The self-check runs every token in every band and in both Theme modes, through the cascade including `.dark`.
- Contrast is checked per mode before the build (D11).

## 6. Utility rules for developers

1. **Colours.**
   - Surface, text and border tokens have short utilities: `bg-page`, `text-primary`, `border-default`.
   - Every other colour token works with any colour utility: `bg-action-primary`, `text-action-primary-fg`,
     `text-icon-brand`, `outline-focus-ring`.
   - `ring-*` and `outline-*` do not read `--border-color-*`.
   - Never write a hex value or a primitive (`--color-orange-500`) in a component.
2. **Text: one utility per style.** `font-<role>` sets the family. `text-<role>-<size>` sets size, line height,
   letter spacing and weight. Add `uppercase` where the style is uppercase (Display, Overline). For Turkish text the
   page needs `lang="tr"`; the CSS header says so when `codegen.uppercaseLangNote` is true (every new project).
3. **Responsive spacing.**
   - Use `p-(--padding-48)`, `px-(--padding-page-x)`, `py-(--padding-section-y)` and `gap-(--gap-gutter)`.
   - Never use static `p-12` and the like: they skip the Mobile step-down.
   - Spacing and type tokens need no `tablet:` or `desktop:` prefix. They are already responsive.
4. **Component tokens** use the custom-property shorthand: `h-(--control-height-md)`, `size-(--icon-size-md)`,
   `rounded-(--card-radius)`, `px-(--control-padding-x-md)`.
5. **Width tokens need a `length:` hint** with border-, outline-, ring- and decoration-. Without it, Tailwind
   writes a colour.
   - `border-(length:--control-border-width)`
   - `outline-(length:--focus-ring-width)`
   - `decoration-(length:--link-underline-width)`
   - `border-b-(length:--divider-width)`
6. **Grid.** `grid-cols-(--grid-columns)` does not work for a column count. Use
   `grid-cols-[repeat(var(--grid-columns),minmax(0,1fr))]`. The page shell is:

   ```css
   .page-container { max-width: 90rem; margin-inline: auto; padding-inline: var(--padding-page-x); }
   .page-grid { display: grid; grid-template-columns: repeat(var(--grid-columns), minmax(0, 1fr)); column-gap: var(--gap-gutter); }
   ```

   90rem = the Desktop reference width ÷ 16.
7. **Spans.**
   - Place blocks with grid columns (`col-span-4`), not a fixed `--col-span-*` width.
   - A span wider than a band's grid starts full: `col-span-full tablet:col-span-6`,
     `col-span-full desktop:col-span-10`.
   - `--col-span-*` serves as a cap: `max-w-(--col-span-6)`.
8. **Max widths.** `max-w-title`, `max-w-description` … come from `--container-*`. That namespace is cleared, so
   container-query variants need arbitrary values: `@min-[28rem]:block`.
9. **Full-screen sections.** Use `min-h-svh`, never a fixed height.
10. **Borders.** A bare `border` is currentColor in Tailwind v4. Always add the colour class:
    `border border-default`.
11. **Breakpoints.** The only variants are `tablet:` (768px) and `desktop:` (1200px), plus `max-tablet:` and
    `max-desktop:`. Unprefixed utilities are the mobile styles.
12. **Base styles.**
    - Focus, selection and body text already come from the base layer.
    - Add `focus-visible:outline-focus-ring` only where a component draws its own outline.
    - Use `selection:bg-inverse selection:text-inverse` on brand sections (D25).

## 7. How to regenerate

After the designer changes the Figma file, run these steps, with the skill folder resolved first:

1. **Bring Figma back into a model.** Use one of:
   - `python3 "$SKILL/scripts/cw_figma.py" verify model.json --out build/`, run the chunks, then
     `python3 "$SKILL/scripts/cw_figma.py" compare model.json build/verify-*.out.json --out figma-model.json`;
   - for a full sync, `cw_figma.py dump --all`, then `cw_figma.py ingest` (source `figma`).
2. **Generate.**
   - `python3 "$SKILL/scripts/cw_tailwind.py" figma-model.json` writes `tokens/<slug>-theme.css` and its meta next to the
     model.
   - Options: `--root DIR` or `--out FILE` to place them elsewhere; `--dry-run` to check without writing.
3. **Read the report**, one JSON line.
   - `checks`: every token × band × Theme mode.
   - `mismatches` and `issues` must both be 0. With any issue, nothing is written; the exit code is 1.
   - `--force` writes anyway, for inspection only. Never ship that file.

Exit codes:

| Code | Meaning |
|---|---|
| 0 | Clean; files written |
| 1 | Issues or self-check mismatches |
| 2 | Invalid input, usage error, or the D18 refusal |

**Other options.**

- `--codegen FILE` overrides the model's codegen block.
- `--from-v4-tsv --codegen FILE --name NAME` reads an Client-01 `#DUMP-V4` TSV.
- `--selftest` runs the module checks.

**The meta file** feeds the pipeline checks (D–I in `checks.md`):

- `declared`: CSS name → `Collection:name`;
- `typeRows`;
- `bands`: per band the breakpoint, reference, min, max and safe height, as numbers;
- `placement`: `theme` or `root`;
- `unitKind`;
- `darkOverrides`.

**Regression.** `python3 tests/run_tests.py -k T1` proves that the generator still reproduces Client-01 byte for
byte (sha1 `f962cf0536ddd18f32db7ed799fc9defafb819b9`, 693 checks, 0 mismatches, 0 issues).

## 8. What the generator checks before it writes

- **Model and codegen.** Valid model and codegen, with qualified aliases and no cycles.
- **Bands.**
  - The band modes equal the Responsive modes.
  - Breakpoints increase strictly.
  - Each band's maximum width is below the next breakpoint.
  - Each reference width lies inside its band's range.
  - At most one band carries the height guard.
- **Dark mode.** Theme has one mode, or two with `codegen.darkMode` set.
- **Placement.** Primitives and Theme names stay inside the @theme namespaces. Raw FLOAT values outside
  Primitives occur only in `scale/*`, `grid/*` and `col-span/*`.
- **Primitive syntax.** Each raw primitive's own syntax agrees with its value: spacing ×4, rem ×16, px.
- **Text styles.**
  - Each has its font-size and line-height tokens, a letter spacing equal to a tracking primitive, a role weight,
    and the family of its bound variable.
  - An uppercase style has `uppercase` in its hint.
- **Effects.** Only visible drop shadows, named `Shadow/…`, with the colour of their bound variable.
- **Base rules.** Every token the base rules read is declared.
- **Font descriptions.** A font-family description's `CSS: ` line equals the emitted stack, without quotes.
- **Self-check (check A).** Every token in every band and Theme mode, read back through the CSS cascade, equals
  the Figma value.
  - px within 0.01.
  - Colour RGB exact, alpha within 0.001.
  - First font family exact; the real web family when `css.family` names one (D28).
