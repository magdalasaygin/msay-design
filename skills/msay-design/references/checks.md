# Checks: the catalogue

`scripts/cw_check.py` checks one model (`msay-tokens/1`), compares the spec with the model Figma confirmed (the round trip), recomputes the contrast matrix per Theme mode, and passes the generator's self-check through. `scripts/cw_report.py` turns the same results into the designer's Turkish report, `FOUNDATION-REPORT.md`.

Every check reuses the ID of the spec rule it enforces (principles `K-*`, figma `FIG-L*`, colour `COL-*`, type `T-C*`, tailwind `TW-*`, layout `LAY-*`, decisions `CW-D*`), so a finding points straight back to the rule and its reason.

## Contents

1. Where the checks run
2. Severity
3. Command line
4. Shared derivations
5. The catalogue
6. Client-01: the documented exceptions
7. The report

---

## 1. Where the checks run

```
cw_figma compare  ->  cw_check.py model.json figma-model.json  ->  cw_tailwind.py figma-model.json  ->  cw_report.py model.json figma-model.json
```

- Before the build, `cw_check.py model.json` checks the spec on its own. CW-D18 says so as info: these are pre-build checks, and the CSS needs a model that Figma has confirmed (D18).
- After the build, `cw_check.py model.json figma-model.json` runs the round trip (K-01) and then checks the Figma model.
- After the designer edits in Figma, `--sync` turns every round-trip difference into a warning, so the edits can be copied back into the spec.

## 2. Severity

| Severity | Meaning | Effect |
|---|---|---|
| error | A rule is broken. | Exit 1. The build step stops; the CSS is not delivered until the finding is fixed or accepted. |
| warn | A designer decision is needed: fix it, or accept it with a reason. | Exit 0, or exit 1 with `--fail-on warn`. |
| info | A note: the state of the model, or an accepted exception. | Never fails. |

A check's status is its worst finding: `error`, `warn`, `info` or `pass`. When the schema fails, K-02 reports it and every other check is `skipped`. A check that crashes reports an error (`check crashed: …`) and the run goes on.

### Accepted exceptions

A documented exception becomes info. The finding keeps a record of its old severity and the reason: `accepted: {was, reason}`.

- On the command line: `--accept ID` or `--accept ID:TEXT`, repeatable. TEXT must appear in the finding's item or message.
- In the model: `meta.acceptedExceptions: [{"check": "LAY-13", "item": "Grid/Desktop 12", "reason": "…"}]`. The item works like TEXT; an empty item accepts every finding of the check.

The report lists every accepted exception with its reason.

## 3. Command line

```
cw_check.py MODEL [FIGMA_MODEL] [--answers F] [--target AA|AAA] [--meta F] [--css F]
            [--accept ID[:TEXT]] [--sync] [--only IDS] [--json] [--out F] [--verbose]
            [--fail-on error|warn] [--list] [--selftest]
```

- `MODEL` alone: check that model.
- `MODEL FIGMA_MODEL`: run the round trip (spec against Figma), print the diff table (SEV, ITEM, FIELD, SPEC, FIGMA), then check `FIGMA_MODEL`.
- `--answers`: `answers.json`. It supplies the contrast target and the font axes (K-30) and fills in the defaults.
- `--target`: overrides the target. Without it the target comes from the answers, then `meta.contrastTarget`, then AA.
- `--meta`: the `<css>.meta.json` that cw_tailwind wrote. TW-A passes its `selfCheck` (or `report`) through when present; TW-C compares the meta and the CSS on disk with a fresh generation.
- `--css`: the CSS on disk. Defaults to the `--meta` path without `.meta.json`.
- `--only`: a comma list of IDs or prefixes, e.g. `COL-,K-19`.
- `--json`: a compact JSON result. `--out F` writes the full result.
- `--verbose`: every finding and the full fix hints.
- `--list`: the catalogue, one line per check.

Exit codes: 0 when nothing fails, 1 when a check fails, 2 on an input error.

Output is a table under 4 KB:

- the header line;
- the round-trip table, when two models are given;
- one row per failing check: the first finding and the fix hint;
- the IDs of the info checks, then the IDs of the passing checks.

The full JSON (`--out`) has this shape:

```
{"format": "msay-checks/1", "model", "slug", "source", "target", "themeModes",
 "summary": {"checks", "byStatus": {error, warn, info, pass, skipped}, "findings": {error, warn, info}, "ok"},
 "checks": [{"id", "group", "title", "refs", "fix", "status",
             "findings": [{"check", "severity", "item", "message", "fix"?, "data"?, "accepted"?}]}],
 "roundTrip": [{"severity", "kind", "item", "field", "spec", "figma"}] or null}
```

In Python: `run_checks(model, answers=None, target=None, spec=None, meta_path=None, css_path=None, accept=None, sync=False, only=None)` returns the same result.

`cw_report.py` reuses these functions:

- `contrast_matrix(ctx)`
- `type_rows(ctx)`
- `large_text_threshold(ctx)`
- `d30_violations(ctx)`
- `span_hint(n, rows)`
- `diff_models(spec, fig)`
- `client01_exceptions()`

## 4. Shared derivations

- **Contrast.**
  - Colours are quantised to hex before the WCAG 2.2 ratio is computed.
  - A translucent background is composited over `surface/page` first.
  - A translucent foreground is composited over its background.
  - Verdicts come from the unrounded ratio. Descriptions show 1 decimal, the report shows 2 (D26).
  - Thresholds:

    | Target | Text | Large text | Non-text |
    |---|---|---|---|
    | AA | 4.5 | 3 | 3 |
    | AAA | 7 | 4.5 | 3 |

  - Exempt pairs, which are listed in the matrix: disabled content (`*/disabled*`), and decorative borders and hairlines (`border/subtle`, `border/default`, the secondary button borders, `overlay/hairline`).
- **Large-text threshold.**
  - It is the smallest font-size primitive that still renders at 24px or more at the narrow end of every band: `24 ÷ min(min width ÷ reference)`, rounded up to the next size on the scale.
  - On Desktop the ultrawide guard adds a height condition: `ceil(24 × safe height ÷ size)`.
  - Client-01: 24 ÷ 0.8205 = 29.25, so 32px and up, while the viewport is at least 480px tall.
- **Rules in descriptions (D25, D26).**
  - A large-only rule must name the surfaces it covers ("32px and up … on surface/page").
  - A placement rule names the surface to avoid ("not on surface/muted"). Placement words: do not, don't, never, avoid, instead, not on, not for, off.
  - A clause that mentions "dark" is checked in the Dark mode.
- **Rendered size (D30).**
  - The root is `clamp(W, min, max) ÷ (reference ÷ 16)`.
  - On Desktop it is also capped by `H ÷ (safe height ÷ 16)`, with no floor.
  - A floored size renders `max(px, floor)`.
  - The viewport grid: widths from 320 to 6016; on Desktop, heights from 480 to 2160.
- **Span hints (tailwind E2).** For a span of n columns:

  | Condition | Hint |
  |---|---|
  | n ≤ Mobile columns | `col-span-n` |
  | n ≤ Tablet columns | `col-span-full tablet:col-span-n` |
  | n < Desktop columns | `col-span-full desktop:col-span-n` |
  | otherwise | `col-span-full` |

## 5. The catalogue

Each entry gives what the check tests, why the rule exists, and how to fix a finding. The severity is the check's usual one. "error / warn" means that Figma models get a warning where a spec gets an error: the Plugin API cannot reorder variables, so the designer drags them instead.

### Structure

**K-02 · Model integrity** (error) · principles K-02, K-11; figma L10; tailwind 14.4
- What: The model matches `assets/model.schema.json` and passes `validate_model(strict=True)`. That covers:
  - the collections and modes (D3);
  - alias direction and unknown aliases;
  - no `ALL_SCOPES`;
  - `codegen.darkMode` set exactly when Theme has a Dark mode (D15).

  Description lint is left to K-10.
- Why: Every other check reads the model. If the schema fails, the other checks are skipped, because nothing else can be trusted.
- Fix: Fix the named item, or re-run cw_model.py.

**CW-D18 · Model source** (info; error in a round trip) · D18; tailwind 14.1
- What: `source` is `spec`, `figma` or `figma-verified`.
  - A spec checked alone gets an info note.
  - In a round trip, the second model must be `figma` or `figma-verified`.
- Why: The CSS is built only from a model that Figma has confirmed. Figma is the designer's truth.
- Fix: Build in Figma, run `cw_figma.py verify` and `compare`, then check `figma-model.json`.

**K-01 · Round trip: spec vs Figma** (error; warn with `--sync`) · principles K-01; D18; BLUEPRINT 5 step 6
- What: The two models are compared item by item.
  - Collections: existence and modes.
  - Variables:
    - existence, type, WEB syntax, description, scopes and the hidden flag;
    - the value in every mode: colours within 0.002, numbers within 1e-4 relative, aliases equal.
  - Text, effect and grid styles: their statics, bindings, layers, grids and descriptions. Node ids are ignored.

  Something that is missing in Figma, or different there, is an error. Something that exists only in Figma is a warning.
- Why: The build must land exactly as planned. Anything the designer changed must be seen before the CSS is built.
- Fix: Re-run the failed build chunk and verify again. To keep the designer's Figma edits, run with `--sync` and copy them back into the spec.

### Naming and syntax

**K-03 · Name = value** (error) · principles K-03; D4, D7
- What: Each name matches its value:
  - Px segments: `spacing/N`, `radius/N`, `border-width/N` (`1-5` = 1.5), `font-size/N` and `line-height/N` equal N.
  - `radius/full` = 9999.
  - Alpha steps: `color/<base>-alpha/N` has alpha N% and the base colour.
  - `color/transparent` has alpha 0; `color/white` and `color/black` are exact.
  - Font weights match their standard names (thin 100 … black 900).
  - Tracking steps match their house values.
  - Breakpoints are 768 and 1200.
  - `padding/N` and `gap/N` are N on Desktop.
- Why: A name that states a value must stay true. Developers and designers pick tokens by name.
- Fix: Rename the primitive after its value, or fix the value. Named steps keep the house values.

**K-15 · WEB code syntax and CSS names** (error) · principles K-15; figma L4; tailwind G2; color F-CODE-1; layout lesson 7
- What: Each variable's WEB code syntax equals `cw_common.web_syntax(role, name)`.
  - Raw primitives carry their CSS value (`1rem`, `calc(var(--spacing) * 6)`, `#…`).
  - Every other token carries `var(--name)`, in the Tailwind v4 namespace its utility reads.
- Why: Dev Mode shows this syntax to developers, and the CSS names are generated from it. A wrong name breaks the utility.
- Fix: Set the syntax from `web_syntax`.

**TW-F · Utility collisions** (error) · tailwind 12.6 F; A2 L3-03
- What: No utility key resolves in two namespaces:
  - `text-*` as both a text colour (`--text-color-*`) and a font size (`--text-*`);
  - `bg-*`, `border-*` or `text-*` in both a specific and the generic `--color-*` namespace.

  Also, a weight token whose description says "no utility" must not compile to a `font-*` utility.
- Why: Tailwind picks one namespace silently, so the class does something other than the hint says.
- Fix: Rename one of the two tokens.

**FIG-L1 · Group contiguity** (error / warn) · figma L1; layout lesson 3; tailwind J
- What: The variables of each group, and the styles of each family, form one contiguous run in the panel.
- Why: Split groups show up twice in the variables panel, and the generated CSS follows the panel order.
- Fix: Create variables in the planned order. In Figma, drag the split group together.

**K-14 · House order** (error / warn) · principles K-14; figma 1.3; D31
- What: Each collection, and each style family, follows `cw_common.house_sort` / `house_sort_styles`. The first position that differs is reported.
- Why: Every project file reads the same way. The order is also the order in the CSS.
- Fix: Plan the whole ordered list before creating anything. In Figma, reorder by dragging.

### Scopes and publishing

**FIG-L2 · Scopes by token kind** (error) · figma L2, L3; layout lesson 6; principles K-12; house-rules 3
- What: Each variable has exactly the house scopes for its kind (house-rules §3):
  - primitives `[]`, except the effect-bound alpha, which gets `[EFFECT_COLOR]`;
  - Theme text, fill and stroke colours get their fill or stroke scopes;
  - sizes get `WIDTH_HEIGHT`, gaps `GAP`, radii `CORNER_RADIUS`, widths `STROKE_FLOAT`;
  - `divider/width` gets `[WIDTH_HEIGHT, STROKE_FLOAT]`;
  - with an icon font (Material Symbols, D14), `icon/size/*` gets `[WIDTH_HEIGHT, FONT_SIZE]`, because its glyphs
    are text nodes; the check reads the library from the `text-(length:--icon-size-*)` hint;
  - reference-only tokens (for example `hotspot/halo`, `grid/column-width`, `scale/safe-height`) get `[]`.

  A kind without a house rule is a warning: check its scopes by hand.
- Why: Scopes decide which pickers offer a token. Too wide lets designers bind the wrong token; too narrow hides it.
- Fix: Set exactly the house scopes: the narrowest set that covers the real bindings.

**CW-D31 · Published variables** (error) · D31; type T-C10
- What: No collection and no variable is hidden from publishing.
- Why: Library publishing behaves the same in every project. Primitives are kept out of the pickers by `scopes []`, not by hiding them.
- Fix: Set `hiddenFromPublishing` to false.

### Aliases and usage

**COL-1 · Theme aliases one Primitives colour** (error) · color 10 #1; figma 1.2; F-ARCH
- What:
  - Theme holds colours only.
  - Every Theme mode aliases one raw Primitives colour: no raw values, no Theme-to-Theme aliases, no alias chains.
  - Responsive and Component hold no colours.
  - Primitives never alias.
- Why: The two-layer colour architecture. A dark mode or a rebrand changes one alias per role, never a value spread across the file.
- Fix: Point the Theme token at a Primitives colour in every mode.

**T-C04 · Alias discipline** (error) · type T-C04; layout 2.8, 2.12; D5, D13
- What:
  - The Responsive `font-size/*`, `line-height/*`, `font-weight/*` and `font-family/*` tokens alias their own primitive group.
  - `padding/*` and `gap/*` alias `spacing/*`, or a Responsive `grid/*` token.
  - Component tokens alias Primitives only, never a raw number.
- Why: Every value has one source. A raw number in a role token drifts away from the scale.
- Fix: Alias the role token to a primitive of its own group.

**COL-2 · Every primitive is used** (error) · color 10 #2; D21; type T-C04
- What: Every primitive is referenced by at least one of:
  - an alias;
  - a text-style binding;
  - an effect layer;
  - a codegen entry.

  A letter-spacing primitive also counts as used when a text style applies the same percentage, because Figma cannot bind tracking (F-ARCH-5).
- Why: Unused primitives clutter the panel and the CSS, and invite off-system choices.
- Fix: Delete the unused primitive, or alias it from the role token that needs it.

### Descriptions

**K-10 · Description hygiene** (error; stray non-ASCII characters are a warning) · principles K-10; figma L5, L6; color 10 #15; house-rules 7.1
- What: `cw_common.lint_description` on every description. It checks:
  - none of the characters `< > & " '`;
  - British spelling: American spelling is an error;
  - the Tailwind hint comes last, with no full stop.

  It also checks:
  - no "(AA)" or "(AAA)" labels: write the ratio and the surface;
  - Theme ratios with one decimal (D26).
- Why: Descriptions are the documentation (D19). Some characters break the description field, and a consistent voice makes every file read the same.
- Fix: Rewrite the whole description from its template. Never patch it.

**K-07 · Description templates** (error) · principles K-07; figma L5; house-rules 7.2; color F-DESC-1; layout lesson 8
- What: Each description follows its house template (`cw_common.FRAGMENTS`). For example:
  - a colour primitive starts with its hex and has a Used-by sentence that lists exactly the Theme tokens and shadow styles that use it;
  - a px token starts `Npx · Nrem`;
  - a fixed width starts with its px value, and border widths can be reference-only.
- Why: The same facts in the same words, in every project, generated from the values.
- Fix: Regenerate the description with `FRAGMENTS`, `per_mode_text` and `used_by`. Never type a value by hand.

**K-06 · Value statements** (error) · principles K-06; layout lessons 1, 5, 9; figma 1.6 rules 3-4
- What: Every value a description states matches the token:
  - px values, and rem as exactly px ÷ 16;
  - per-mode lists in the order Desktop · Tablet · Mobile;
  - hex values, opacity percentages, tracking em, and ratios to font size;
  - the contrast ratios a Theme description states ('4.7:1 on surface/page', 'Light 4.7:1 · Dark 7.6:1 on field/bg',
    'on surface/inverse (2.8:1)'): each must be within 0.06 of the ratio the colours give in that mode. A threshold
    such as 'the 3:1 non-text rule' is not a statement.
- Why: A stale number in a description is worse than none.
- Fix: Rewrite the statement from the token values. After a sync, `cw_figma.py refresh` does it for every value
  statement (figma-build.md §8).

**K-09 · Primitive hint rule** (error) · principles K-09; layout lesson 14; color L-24; D10
- What: Primitives carry no Tailwind hint (UD-1 option A). The one exception is `breakpoint/*`, whose description ends `Tailwind: <name>: variant`.
- Why: Developers use the role tokens, not the raw primitives. Breakpoints are the one primitive used directly, as variants.
- Fix: Point the primitive's description to its role or Component tokens.

**K-11 · Cited names exist** (error) · principles K-05, K-11; figma L7
- What: Every token name a description cites exists in the model. A name is any `group/…` path of a group the model has.
- Why: Renames leave stale references, and those send designers to tokens that are gone.
- Fix: Replace the stale name, or create the missing token.

**TW-E · Tailwind hints** (error) · tailwind 12.6 E, E3; layout lesson 15; house-rules 7.1 rule 6
- What: Every class in a variable's hint must:
  - use a known variant;
  - be a house utility family;
  - resolve to a declared variable;
  - fit the token's scopes (E3).

  Widths on `border-`, `outline-`, `ring-` and `decoration-` need `length:`. The hint uses the token's own variable, unless the description names another token to use.
- Why: The hint is the developer's instruction, so it must compile and do what the token is for.
- Fix: Write the hint with the token's own variable and a utility family its scopes allow.

**TW-E2 · Span, grid and style hint logic** (error) · tailwind 12.6 E2; layout lesson 4; type T-C09
- What:
  - `col-span/N` hints follow `span_hint(N)` (section 4).
  - The grid hint lists the columns per band.
  - A text style's hint is `font-<role> text-<role>-<size>`, plus `uppercase` for Display and Overline.
  - An effect style's hint is `shadow-<key>`.
- Why: A numeric span on a band with fewer columns overflows the grid. A style hint without its family class renders in the wrong font.
- Fix: Use `span_hint(n)` and the style template.

### Layout

**K-04 · Spacing scale and ladder (D5)** (error) · principles K-04; D5; layout lesson 1
- What:
  - Spacing primitives use only the 15 values: 0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56, 64, 80, 120 and 160. There is no 2 or 6.
  - `padding/N` and `gap/N` equal N on Desktop and Tablet, and step one value down on Mobile from 20 up. Each mode aliases the right spacing primitive.
  - Named padding values stay on the scale.
- Why: One 4px rhythm with few choices gives consistent space. The ladder keeps the mobile density right.
- Fix: Use only the 15 values, and alias the ladder step.

**K-24 · Grid maths (D6)** (error) · principles K-24; D6, D27; layout 2.6
- What: Per band:
  - the columns are 12 / 8 / 4;
  - `container = reference − 2 × margin`;
  - `column = (container − (columns − 1) × gutter) ÷ columns`;
  - `col-span/N` = N × column + (N − 1) × gutter, capped at the container;
  - spans alias `grid/column-width` where they should.
- Why: The grid tokens document the artboard maths that the designer relies on.
- Fix: Recompute the grid from the reference width, margin and gutter.

**LAY-13 · Static grid copies (D6, UD-7)** (warn; error when a copy is wrong) · layout lesson 13; D6; UD-7 option A
- What: The house builds only `Grid/Responsive`, which is bound to `grid/columns`, `grid/margin` and `grid/gutter` and follows the frame's mode. Static per-band copies get a warning (UD-7 option A). A copy whose count, gutter or offset differs from `grid/*`, or whose name or description disagrees, is an error.
- Why: A static copy does not follow the mode, and drifts when the grid tokens change.
- Fix: Delete the static copies, or keep them equal to `grid/*` in each mode.

**TW-M · Bands and root claims** (error; a non-house reference is a warning) · tailwind 12.6 M; D4, D10; layout lesson 5; principles K-20
- What: The scaling tokens resolve:
  - `scale/unit` = 16;
  - reference widths 1440 / 768 / 390;
  - scaling ranges 320–480 / 768–960 / 1200–5120;
  - the house safe and reference heights;
  - each reference lies inside its range.

  Every root claim in a description is recomputed from `clamp(min, 100vw, max) ÷ (reference ÷ 16)`:
  - "Npx at Wpx wide";
  - the guard ratio;
  - the page container in rem.
- Why: The whole rem system rests on these numbers (1rem = 16 design px at the reference width).
- Fix: Keep the house bands, and restate each claim from the formula.

### Type

**T-C01 · Type roles and styles complete (D7)** (error) · type T-C01; D7
- What:
  - Each role has its family and weight tokens: six roles with a monospace family, five without one.
  - Each house style (21, or 19 without the mono role) has its size and line-height tokens and its text style.
  - No size token is an orphan.
- Why: The same role and style names map one to one onto the Tailwind classes in every project.
- Fix: Add the missing token or style, or remove the orphan.

**T-C02 · Text-style bindings** (error) · type T-C02; LESSON L11; house-rules 6
- What: Each style binds exactly `font-family/<role>`, `font-weight/<role>`, `font-size/<role>/<size>` and `line-height/<role>/<size>`.
- Why: Bound styles follow the Responsive mode of the frame. An unbound or wrongly bound field stays at one size.
- Fix: Bind the four fields to the style's own tokens.

**T-C03 · Text-style values** (error; the font style name is a warning) · type T-C03; F-20, F-21
- What:
  - The style statics equal the Desktop values of its tokens.
  - Letter spacing is a PERCENT equal to a tracking primitive.
  - `textCase` is UPPER for Display and Overline only.
  - The `fontStyle` names the weight.
- Why: Statics are what Figma shows where bindings are not followed. Tracking cannot be bound, so the percentage must match.
- Fix: Set the statics from the tokens.

**T-C05 · Line heights and size order** (error) · type T-C05, F-26, F-27
- What: Line heights sit on the 4px grid. Within a role, sizes and line heights do not grow from XL to XS in any band.
- Why: The vertical rhythm, and a predictable scale.
- Fix: Keep line heights on the grid and keep each role's order.

**T-C06 · Tracking** (error) · type T-C06, F-28; D7
- What: Each style's letter spacing equals a letter-spacing primitive. Each tracking primitive's description lists exactly the styles that use it.
- Why: Tracking is the one style value that cannot be bound, so the primitive's description is its only link.
- Fix: Use a tracking primitive's value, and regenerate the list.

**TW-N · Small-text floor stated (D30)** (error; a non-11px floor is a warning, or a note when it is the designer's own `layout.smallTextFloor`) · tailwind 12.6 N; D30; house-rules 5.3
- What:
  - `codegen.smallTextFloor` exists, with an 11px floor, or with the floor the designer set (10 at the least).
  - The floor sentence `In code it never renders below 11px: max(<rem>, 11px).` appears on exactly the floored sizes, with the right rem value.
- Why: The floor exists only in code, so designers learn about it from the description.
- Fix: Set the floor, and state it where it applies.

**T-C13 · Rendered size order (D30)** (error) · type T-C13, F-27; D30; critique 3
- What: Over the viewport grid (section 4), no style renders below the floor, and no smaller style renders larger than a bigger one. Each finding gives the first viewport and how many viewports share it.
- Why: Text below 11px is unreadable, and an inverted scale breaks the hierarchy.
- Fix: Floor every size below 16px: `smallTextFloor {belowPx: 16, floorPx: 11}`. New projects get this by default. A design size under the floor also fails here, because code would show it at the floor: move the size up to the floor, or, when the designer asks for smaller text, set `layout.smallTextFloor` in `answers.json` (10 at the least).

**K-30 · Optical sizing (D9)** (error) · principles K-30; D9; figma L15; R3-V-01
- What: When a web family has an `opsz` axis (in `model.fonts` or the answers), `codegen.base.fontOpticalSizing` is `none`.
- Why: Figma renders one optical size. With `auto`, the browser would draw different letterforms from the ones the designer approved.
- Fix: Set `fontOpticalSizing` to `none`.

**K-29 · Font records, stand-ins and licences (D17, D28)** (error; licence notes warn or info) · principles K-29; D17, D28
- What:
  - A family that is not in Figma has a recorded stand-in (D17).
  - The `font-family` primitives carry the real family in `css.family`, and the stand-in as their Figma value.
  - The roles resolve to the recorded families.
  - Every family token has a font record.
  - Licences: no web licence is a warning; an unknown licence is info.
- Why: Designers start at once with the stand-in, and the CSS still names the real family. Licences decide what can ship.
- Fix: Record the stand-in, and check the web licence before launch.

### Contrast

**COL-10 · Contrast matrix (D11, D26)** (error; a large-only rule without surfaces is a warning) · color 10 #10; D11, D25, D26; principles K-19
- What: Every relevant Theme pair is checked in every Theme mode against the target:
  - text, icon, border and action states;
  - the focus ring on the surfaces it can meet;
  - the selection.

  The outcomes:
  - A pair between the large-text and the text threshold passes if the description's large-only rule names that surface. If the rule names no surface, it is a warning.
  - A pair under its threshold passes if a placement rule names that surface.
  - Exempt pairs are listed in the matrix.
  - Anything else is an error.
- Why: WCAG 2.2 1.4.3 and 1.4.11. Every Theme pair is checked, and a failure blocks the build (D11). Exact, named rules prevent misuse (D26).
- Fix: Pick a darker or lighter primitive step, or write the rule into the description.

**K-19 · Ratio claims** (error) · principles K-19; color 10 #17; D22, D26
- What: Every ratio a Theme description claims is recomputed and compared at one decimal:
  - "X:1 on Y";
  - "On Y it is X:1";
  - "on Y (X:1)".

  Also:
  - "on white" is allowed only when `surface/page` is white (otherwise write "on surface/page");
  - "Y (white)" must really be white;
  - the claimed surface must be a Theme colour.
- Why: A wrong ratio in Dev Mode misleads developers and auditors.
- Fix: Restate the ratio from the colours.

**COL-11 · Large-text threshold** (error) · color 10 #11, 3.3; D26
- What: "Npx and up" and "at least Npx tall" in Theme descriptions equal the computed threshold and Desktop height (section 4).
- Why: The threshold depends on the type scale and the narrowest band, so it changes with them.
- Fix: Restate the threshold.

**COL-12 · Brand-surface and equal-colour cases (D25)** (warn until stated; error otherwise) · color 10 #12; D25; UD-3, UD-4, UD-5
- What:
  - UD-3: the focus ring is below 3:1 on `surface/brand`.
  - UD-4: `selection/bg` equals a brand surface.
  - UD-5: a ghost hover or pressed state equals `surface/muted`.

  Each case is a warning until option A is written into the descriptions, and then info. A selection, or a ghost state, that equals any other surface is an error.
- Why: These cases are invisible in the contrast matrix but real in use. Option A is the cheapest safe rule, and it is recorded where people read it.
- Fix: Write option A into the descriptions:
  - "no focusable content on surface/brand";
  - "brand sections use selection:bg-inverse selection:text-inverse";
  - "ghost buttons sit on page, subtle or raised surfaces, not muted".

  Or change the colours.

**COL-13 · Absolute claims** (error) · color 10 #13; principles K-27
- What: "passes AA", "passes AAA" and "at any size" hold on every surface the clause names, or on every base surface when it names none.
- Why: Absolute claims are easy to write and hard to keep true.
- Fix: Narrow the claim, or change the colour.

**COL-14 · Monotonic states** (warn) · color 10 #14; 3.4 #6
- What: Action backgrounds move one way in luminance: rest, hover, pressed. A hover border is at least as visible as the resting border.
- Why: States that jump back and forth feel broken.
- Fix: Order the steps one way.

**COL-20 · Effect styles** (error) · color 10 #20; house-rules 10; D27
- What:
  - Effect styles are named `Shadow/<KEY>` (the schema rejects other names first, K-02) and are drop shadows only.
  - Each layer is bound to a colour primitive and has that colour.
  - The description names the bound colour and states each layer's geometry (`x y blur spread`).
- Why: The same elevation look everywhere. The geometry is documented because shadows stay in px.
- Fix: Rebuild the style from the house template.

### Generator

**TW-A · Generator self-check** (error; the count is info) · tailwind 12.6 A; principles K-16; house-rules 11
- What: The cw_tailwind self-check: the CSS cascade must equal the Figma value in every band and mode.
  - With `--meta`, a recorded `selfCheck` (or `report`) is passed through.
  - Otherwise the model is generated in memory.
  - A refused model is an error.
  - Mismatches are errors.
  - A clean run is info: "N self-checks, 0 mismatches".
- Why: The CSS is correct only if it reproduces Figma (house-rules 11).
- Fix: Fix the token the mismatch names.

**TW-B · Generator issues** (error) · tailwind 12.6 B; 14.4
- What: Every issue the generator lists, apart from mismatches, which TW-A reports. Examples:
  - a raw value where an alias is required;
  - a text style without a size token;
  - an effect style not named `Shadow/…`.
- Why: The generator writes the CSS only when its list is empty.
- Fix: Fix each listed issue.

**TW-C · CSS on disk matches a fresh generation** (error; a match is info) · tailwind 12.6 C; D18
- What: With `--css` or `--meta`, the theme CSS and its meta on disk are byte-identical to a fresh generation from the model.
- Why: The CSS is never edited by hand, and a stale file ships old values.
- Fix: Regenerate with `cw_tailwind.py figma-model.json`.

## 6. Client-01: the documented exceptions

The fixture `tests/fixtures/client01/model.json` is the live Client-01 file. Every check passes on it except the following, and `tests/test_checks.py` pins exactly this set (`cw_check.client01_exceptions()`).

| ID | Severity | Findings | Why it stays in Client-01 |
|---|---|---|---|
| FIG-L1 | warn | 5 | The live file was built in an older order. The Responsive `scale` and `font-family` groups, and the Component `focus-ring`, `link` and `tag` groups, are split. The live order wins (D31), and new projects are created in house order. |
| K-14 | warn | 2 | Same cause: Responsive position 4 (`grid/columns`) and Component position 17 (`link/gap`). |
| LAY-13 | warn | 3 | `Grid/Desktop 12`, `Grid/Tablet 8` and `Grid/Mobile 4` are kept beside `Grid/Responsive`. New projects build only `Grid/Responsive` (UD-7 option A). |
| T-C13 | error | 8 | The D30 edge case. Client-01 floors only 12px, so at 1200 × 480 Body/SM, Label/MD, Overline/MD and Mono/MD (14px) render at 10.5px: below 11px, and below the floored 12px styles (12 viewports each). New projects floor every size below 16px (D30). |
| COL-10 | warn | 1 | `text/brand` is large-only (3.30–3.60:1). Its rule says "32px and up" without naming the surfaces, which D26 now asks for. |
| COL-12 | warn | 3 | UD-3 (focus ring 1.25:1 on `surface/brand`), UD-4 (`selection/bg` = `surface/brand`) and UD-5 (`action/ghost/bg-hover` = `surface/muted`). Option A is not written into the Client-01 descriptions yet. |
| K-30 | error | 1 | Only with `answers.json`: Google Sans Flex has an `opsz` axis, and the Client-01 CSS keeps `font-optical-sizing: auto` while R3-V-01 is open. |

To accept them in a run of the live file:

```
cw_check.py model.json --accept FIG-L1 --accept K-14 --accept LAY-13 --accept T-C13 --accept COL-10 --accept COL-12
```

Or record them in `meta.acceptedExceptions` with the reasons above.

## 7. The report

`cw_report.py MODEL [FIGMA_MODEL]` writes `FOUNDATION-REPORT.md` in Turkish next to the model. It has eleven sections:

1. the project summary;
2. what was built: variables per collection, styles and pages;
3. colours: the identity colours with their provenance, and the primitives;
4. contrast per Theme mode, with 2 decimals and the D25 cases;
5. the type scale in px and rem per band, with the floor;
6. spacing, radius, grid and scaling, with rem;
7. the Tailwind file and how developers use it;
8. the assumptions (the values chosen without asking, with their reasons) and the agency defaults used;
9. stand-ins, licences and `@font-face` templates;
10. open items, with each failing check, its Turkish fix and the first finding;
11. next steps (components are the designer's).

Its inputs:

- `answers.json`, read from next to the model;
- the modules' report data in `report-data.json` (format `msay-report-data/1`) or `model.meta.report`;
- a `cw_check.py --out` file, or a fresh run of the checks.
