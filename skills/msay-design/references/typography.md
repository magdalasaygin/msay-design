# Typography: fonts, stand-ins and the type scale

How the skill turns the designer's fonts into the type part of the system:
- the type primitives;
- the Responsive role tokens (Desktop, Tablet, Mobile);
- the text styles bound to those tokens (21 with a monospace family, 19 without);
- the report the preview shows.

The script is `scripts/cw_type.py`. It follows these rules:
- BLUEPRINT D7 (roles, styles, case, tracking), D8 (weights), D9 (optical sizing), D17 (stand-ins), D28 (font files)
  and D30 (small-text order);
- the type extraction spec (`type.md`, rule ids F-*, P-*, T-C*);
- `layout.md` §2.2 (bands and root scaling).

The instructions here are in English. Text in quotes or in a template is what the designer reads, in Turkish.

## Contents

1. What is fixed and what varies
2. The runtime procedure
3. Fonts and roles
4. Font files (D28)
5. The Figma font probe
6. Stand-ins (D17)
7. Weights (D8)
8. The scale per mode
9. Line heights and letter spacing
10. Text styles
11. The small-text floor (D30) and the large-text threshold (P-14)
12. Optical sizing (D9)
13. Display/XL fit (T-C14)
14. Overrides
15. Checks
16. What to tell the designer
17. Client-01 regression
18. Command reference

---

## 1. What is fixed and what varies

### Fixed in every project (the "same hand", D7)

**Roles and styles**
- Six roles, in this order: display, heading, body, label, overline, mono (F-7). The mono role exists only when the
  project names a monospace family.
- 21 text styles named `Role/SIZE`, largest first (F-8); 19 without the mono role:
  - Display XL, LG, MD;
  - Heading 2XL, XL, LG, MD, SM, XS;
  - Body XL, LG, MD, SM, XS;
  - Label LG, MD, SM;
  - Overline MD, SM;
  - Mono MD, SM.
- Display and Overline are uppercase; every other role is as typed.
- **Turkish uppercase.** CSS `text-transform: uppercase` follows the page language: with `lang="tr"` i becomes İ,
  without it "istanbul" renders as "ISTANBUL". Figma's Upper case setting is not language-aware and gives I as well.
  Wherever you tell the designer that a role is uppercase, add this sentence, word for word
  (`cw_common.UPPERCASE_NOTE_TR`; the preview, the report and the hand-off print it):
  > Türkçe metinde büyük harf için sayfada `lang="tr"` gerekir; yoksa "istanbul" yazısı "ISTANBUL" olur. Figma'nın
  > Upper dönüşümü de i'yi I yapar; Figma'da Türkçe metni doğrudan büyük harfle yazın.

  The theme CSS says the same in its header, in English (`cw_common.UPPERCASE_NOTE_CSS`).
- Every style binds exactly its own four Responsive tokens: family, weight, size and line height.

**Primitives** (Primitives collection, mode `Value`, scopes `[]`)
- Groups: `font-family/*`, `font-weight/*`, `font-size/<px>`, `line-height/<px>` and `letter-spacing/<step>`.
- Only the values the roles use become primitives (F-13).

**Responsive role tokens** (54)
- `font-family/<role>`, `font-weight/<role>`, `font-size/<role>/<size>` and `line-height/<role>/<size>`: 6 + 6 + 21 + 21 tokens.
- Each aliases a primitive in Desktop, Tablet and Mobile.
- Scopes are FONT_FAMILY, FONT_WEIGHT, FONT_SIZE and LINE_HEIGHT.

**Rules and wording**
- The line-height rules (§9).
- The six tracking step names, each with its fixed value (§9).
- The 4px grid.
- WEB code syntax (F-10, F-15).
- The description templates (F-16, F-19, F-21): `cw_type.py` writes every description; never edit them by hand.
- The house order (`cw_common.HOUSE_ORDER`, D31).

### Per project

| What | Comes from | Default |
|---|---|---|
| Families, classes, role map | `fonts` | Client-01's pair when nothing is answered |
| Stand-ins for faces Figma lacks | `fonts.families[].standIn`, else the table (§6) | proposed by `cw_type.py` |
| Weight option | `weight` | `lighter` (Client-01) |
| Display scale and tracking assignment | `direction.tone` (§8, §9) | `minimal` = Client-01 |
| Small-text floor | house rule D30 | below 16px never under 11px |
| Optical sizing | D9 | `font-optical-sizing: none` when a web family has opsz |
| Single values | `overrides` (§14) | none |

`density` does not touch type. BLUEPRINT §3.1 gives density to the layout module only.

---

## 2. The runtime procedure

Fonts, then the Figma probe, then stand-ins, then the scale, then the styles. `SKILL.md` places these steps in the
whole run. The interview wording is in `interview.md` §7, §8 and §13.

1. **Collect the fonts** in round 0. Ask for:
   - the family names, or the font files;
   - which face sets display and headings;
   - whether there is a companion mono face;
   - whether eyebrows use it (type.md §5.1, P-3, P-4).

   Write `fonts.families[]` and `fonts.roles`. A role left empty takes the defaults in §3.
2. **Read uploaded files** (§4):

   ```
   python3 "$SKILL/scripts/cw_type.py" inspect --json "<file or folder>"
   ```

   Copy `answersFamily` into `fonts.families[]`.
   - Confirm the class with the designer when `classGuess` is null.
   - Confirm the character when it matters for a stand-in.
   - Ask about the web licence (`webLicense`).
3. **Probe Figma** (§5):
   1. Run `probe-js --answers answers.json` and run the code as one read-only `use_figma` call.
   2. Save the returned list.
   3. Run `apply-probe answers.json <saved list>`.

   It sets `availableInFigma`, fills static weights, reports spelling near-misses, and names the closest stand-in that Figma has.
4. **Settle the stand-ins** (§6) for every family with `availableInFigma: false`.
   - Interactive: ask the `Yedek font` question (`interview.md` §8) with the candidates from
     `standins --character <character>`, closest first.
   - Pre-approved: take the closest one and list it as an assumption.

   Write the choice into `fonts.families[].standIn`.
5. **Weight and tone** come from round 1 (`interview.md` §7). `weight` is `standard`, `lighter` or `bolder`. The
   tone pre-selects the display scale and the tracking assignment (§8, §9).
6. **Derive and preview:**

   ```
   python3 "$SKILL/scripts/cw_type.py" derive answers.json --probe build/font-probe.out.json
   python3 "$SKILL/scripts/cw_type.py" table answers.json --probe build/font-probe.out.json
   ```

   - `--probe` passes the saved probe list as the context key `figmaStyles`, so the styles use Figma's own style
     names. Other context keys go in a `--context` file (§18).
   - `derive` must print `checks ok`.
   - Put the Turkish table into the preview, with the notes from §16 (`report.notesTr`).
   - The assembler calls `cw_type.derive(answers, context)`. Give it the same context. Without one, the styles
     use the standard style names, and `derive` warns wherever the spelling is uncertain.
7. **Build.** This is the Figma build step, not this module. It:
   - loads every family and style the text styles use, the stand-ins included, with `figma.loadFontAsync`, before it creates or edits a text style;
   - binds each style to its four Responsive tokens.
8. **Fit check** (§13), when the hero headline is known:
   1. `fit-js`, run as one `use_figma` call;
   2. `fit-check`;
   3. apply the advice as an override, then re-derive.

---

## 3. Fonts and roles

**A family entry** in `answers.json`:
- `family`, `class` (sans, serif or mono), `source` (figma, file or system), `file`;
- `axes` {tag: {min, max, default, inFigma}};
- `weights` (static faces);
- `availableInFigma`, `standIn`, `webLicense`.

**Role defaults** (`cw_common.apply_defaults`):
- display, heading, body and label take the first non-mono family;
- mono takes the first mono family, unless `roles.mono` is given as null;
- overline follows the mono family when there is one, else body (type.md Q-2 and P-4: the companion face, as in Client-01).

**No mono face** (the owner's decision of 2026-12-07; before it the mono role used the body family):
- The project has no mono role: five roles and 19 styles. There is no `font-family/mono`, `font-weight/mono`,
  `font-size/mono/*` or `line-height/mono/*` token, no Mono/MD or Mono/SM style, and no `font-mono` or `text-mono-*`
  utility.
- The overline role keeps its name and uses the body family; `font-overline` stays.
- When the designer names a monospace family later, derive again: the role, its six tokens and its two styles are
  built by the ordinary chunks.

**Primitive names** (F-10, F-12):
- The family that holds the home role of its class is named after the class:
  - `font-family/sans` and `font-family/serif` (home role body);
  - `font-family/mono` (home role mono).
- With no home role, the first family of that class takes the class name.
- A second family of the same class is named after its first role, for example `font-family/display` for a separate display sans.
- A role and a primitive with the same name share one CSS variable (`--font-mono` in Client-01, `--font-display` in that example).
- Both descriptions state the sharing (T-C09). `cw_tailwind.py` handles any such pair.

**CSS stacks** (P-5):
- The order is the real family, then the stand-in when there is one, then the class fallbacks from `cw_common.FONT_FALLBACKS`.
- Sans and mono are Client-01's stacks; the serif stack is a house decision.
- The family description carries the same stack after `CSS:` (T-C11 compares them).

---

## 4. Font files (D28)

`cw_type.py inspect` is a small standard-library reader of the `name`, `OS/2`, `post` and `fvar` tables.
- **It reads** TTF, OTF, TTC/OTC collections and WOFF. A folder is expanded to the font files in it.
- **WOFF2** needs fontTools with brotli, which are not installed by default. Without them the reader stops and asks for the TTF or OTF files (WOFF works too).

**Output per family:**
- files and formats;
- static or variable, and the axes with min, default and max (opsz and wght ranges included);
- upright styles with their weight classes, and whether italics exist;
- a class and character guess from post.isFixedPitch, the OS/2 family class, PANOSE and the name, with its basis;
- the licence text and a hint (OFL, Apache, UFL);
- the embedding level from fsType;
- `answersFamily`, a schema-valid `fonts.families[]` entry: `source: file`, `availableInFigma: null`, `webLicense: unknown`.

**The guess is a hint.** Many files leave the OS/2 class at 0; then `classGuess` is null and the designer decides.

**When derive reads files.** `derive` reads the file named in `fonts.families[].file` whenever it exists. The file's
weights and axes fill only what the answers leave empty, and its class guess feeds the stand-in character. Set the
context key `inspect: false` to skip the reading.

**Never copy, embed or upload font files** into the repo, the Figma file or the report (`interview.md` §13). The CSS gets the
family name only; the @font-face template in the report waits for the licence check.

---

## 5. The Figma font probe

The Plugin API cannot install fonts. `availableInFigma` is a claim until the probe checks the target file.

```
python3 "$SKILL/scripts/cw_type.py" probe-js --answers answers.json > build/font-probe.js
# run build/font-probe.js as one read-only use_figma call; save the returned list as build/font-probe.out.json
python3 "$SKILL/scripts/cw_type.py" apply-probe answers.json build/font-probe.out.json
```

**What the probe checks** (at most 12 families per call):
- every family in the answers;
- the designer's stand-ins;
- for each family not yet confirmed in Figma, the whole stand-in row of its character. One round therefore covers whichever stand-in is picked.

**What it returns** for each family `{family, count, styles, near}`:
- `count`: how many styles Figma lists;
- `styles`: up to 40 upright, normal-width style names, so a family with twenty weights is read whole (a longer
  list is cut, carries `cut: true` and counts as unknown);
- `near`: families that differ only in case or spaces.

`probe-js "<family>" …` probes names directly, before `answers.json` exists.

**`apply-probe` changes and reports:**
- It sets `availableInFigma` for every probed family.
- It fills `weights` from the probed styles for a static family that has none.
- It prints near matches: "Kavruk Sans: not found; Figma has kavruk sans (check the spelling)". Confirm the spelling with the designer.
- It prints the closest stand-in Figma has for each missing family without a `standIn`: "Kavruk Sans: needs a stand-in; closest in Figma: Hanken Grotesk (grotesk); also Archivo. Confirm it, then set standIn."

`cw_figma.py probe` and `probe-read` run the same lookup inside the file probe and call `apply_probe` themselves.
Their `--fonts-out` file, `{"figmaStyles": …}`, is a ready `--context` file.

**Keep the saved list.** Pass it to `derive`, `table` and `fit-js` with `--probe` (the context key
`figmaStyles`; a plain list is fine). With it:
- text styles use Figma's own spelling (`Semi Bold` or `SemiBold`; F-20 named instances);
- weights snap to the styles Figma has;
- the stand-in pick skips families the probe did not find.

Without it, `derive` warns when a role uses 200, 600 or 800, the weights whose style names are spelt two ways.

---

## 6. Stand-ins (D17)

**When a stand-in is needed.** A family needs one when `availableInFigma` is `false`, or when it is `null` and the
family came from a file.
- The designer's `standIn` wins.
- Otherwise `cw_type.py` proposes one from the table below.
- A family that is available ignores its `standIn`, with a warning.

**The table.** These are widely available Google Fonts families; the probe confirms each in the target file.

| Character | Class | Brand faces it covers | Stand-ins, in order (weights; opsz) |
|---|---|---|---|
| neo-grotesk | sans | Helvetica, Neue Haas Grotesk, TWK Lausanne | Inter (100–900; opsz 14–32); Roboto (100–900); Arimo (400–700) |
| grotesk | sans | Akzidenz-Grotesk, Franklin Gothic, Founders Grotesk | Hanken Grotesk (100–900); Archivo (100–900); Libre Franklin (100–900) |
| geometric | sans | Futura, Avenir, Circular, Gilroy | Jost (100–900); DM Sans (100–900; opsz 9–40); Poppins (100–900) |
| humanist | sans | Frutiger, Myriad, Gill Sans, FF Meta | Source Sans 3 (200–900); Fira Sans (100–900); Open Sans (300–800) |
| text-serif | serif | Garamond, Caslon, Tiempos Text, Georgia | Source Serif 4 (200–900; opsz 8–60); Newsreader (200–800; opsz 6–72); Lora (400–700) |
| display-serif | serif | Didot, Bodoni, Canela, GT Super | Playfair Display (400–900); Fraunces (100–900; opsz 9–144); Bodoni Moda (400–900; opsz 6–96) |
| slab | serif | Rockwell, Clarendon, Archer | Roboto Slab (100–900); Zilla Slab (300–700); Arvo (400, 700) |
| mono | mono | SF Mono, Menlo, Courier | IBM Plex Mono (100–700); JetBrains Mono (100–800); Roboto Mono (100–700) |

**The character of a family.** The first source that gives an answer wins:
1. the designer, through the context key `characters` {family: character};
2. the font file's guess, when its class matches;
3. the family name: mono or code, slab, grotesk or grotesque, an explicit "serif";
4. the class and the role:
   - a serif used only for display and headings is a display serif; other serifs are text serifs;
   - mono is mono;
5. a sans takes the tone's character: minimal and technical → neo-grotesk, editorial → grotesk, warm → humanist, playful → geometric.

**The pick rule.** Take the first family in the character's row that meets every condition below:
- it is not already in the project;
- it is in Figma, when the probe saw that row;
- it offers every weight the family's roles need.

If no family meets all three, drop the weight condition, then the Figma condition.

**What the stand-in changes:**
- The Figma value of the family primitive is the stand-in.
- Its `css.family` is the real family, so the CSS asks for the real family first.
- The descriptions state the substitution (P-2: never label a stand-in with the brand name):
  - primitive: "Hanken Grotesk stands in for Kavruk Sans, which is not available in Figma yet; when it is, ask Claude to probe the fonts again and update the foundation. CSS: Kavruk Sans, Hanken Grotesk, ui-sans-serif, system-ui, sans-serif."
  - roles: "Paragraphs and descriptions. Hanken Grotesk on every breakpoint, standing in for Kavruk Sans. Tailwind: font-body"

**Swapping later.** When the real family is installed or shared in Figma, the designer tells Claude; never change the
primitive by hand, because the real family's weights may differ from the stand-in's. Run the probe again, `probe-read`
(or `cw_type.py apply-probe`), `cw_model.py`, `build` and `verify` (figma-build.md §6): `availableInFigma` turns true,
the weights snap to what the family has, and the descriptions and `css.family` lose the stand-in together. If the
designer did change the value by hand, a sync's `cw_figma.py refresh` drops the stand-in from `fonts[]` and the
descriptions; the probe then checks the weights.

**Without a font file** (defect 24): pick the stand-in by the tone's character (rule 5 above), or ask the designer
in one line what the font resembles ("{Font} hangi fonta benziyor: Helvetica gibi düz bir grotesk mi, Futura gibi
geometrik mi, Garamond gibi klasik bir serif mi?") and take that row. Never guess from the name alone.

**Font pairs per tone** (defect 18). When the designer has no fonts and asks for options, offer these pairs in this
order, so two designers with the same tone see the same choices. All are Google Fonts families that Figma offers; the
probe confirms them. The first pair is "(Önerilen)".

| Tone | Pair 1 (heading / body) | Pair 2 | Pair 3 |
|---|---|---|---|
| minimal | Google Sans Flex / Google Sans Flex | Inter Tight / Inter Tight | Urbanist / Urbanist |
| technical | Google Sans Flex / Google Sans Flex | Inter Tight / Inter Tight | IBM Plex Sans / IBM Plex Sans |
| editorial | Fraunces / Hanken Grotesk | Newsreader / Source Sans 3 | Playfair Display / Inter Tight |
| warm | Fraunces / Source Sans 3 | Lora / Open Sans | Urbanist / Urbanist |
| playful | Urbanist / Urbanist | Jost / Jost | Poppins / Poppins |

- The sans options start from the agency default family, Google Sans Flex (the owner's decision of 2026-12-07), and
  include Inter Tight and Urbanist. A designer who gives no font and asks for no options gets Google Sans Flex alone.
- Probe the pairs before offering them. On 2026-12-07 the connector listed Google Sans Flex and Urbanist and did not
  list Inter Tight: offer a pair whose family the probe misses only with its stand-in named (Inter for Inter Tight),
  or leave it out.
- No pair carries a monospace companion. Offer one (Google Sans Code, JetBrains Mono, IBM Plex Mono, Roboto Mono)
  only when the designer asks for a monospace face.

---

## 7. Weights (D8)

`weight` is a per-project option. `lighter` is Client-01's "one notch lighter" house look and the default; `bolder`
is one notch heavier than standard (P-7).

| Role | standard | lighter (Client-01, default) | bolder |
|---|---|---|---|
| display | 600 | 500 | 700 |
| heading | 500 | 400 | 600 |
| body | 400 | 300 | 500 |
| label | 500 | 400 | 600 |
| overline | 500 | 400 | 600 |
| mono | 400 | 300 | 500 |

**Snapping.** When a face lacks a weight, the role takes the nearest weight the face has.
- In Figma that is the stand-in or the probed styles; on the web it is the family's weights or its wght range, and both must have it.
- A tie goes lighter for `lighter` and heavier otherwise.
- Each snap is listed in `report.weights.snapped` and in the Turkish notes.
- An explicit weight override is never snapped. It is flagged when the face lacks it.

**Names.**
- Primitives: `font-weight/thin` … `black` (Figma); in CSS, `regular` becomes `normal`.
- Only the weights the roles use exist.
- A style's `fontStyle` is the face's named instance at the role weight: Light, Regular, Medium… or the probed spelling (T-C03).
- A family that names its styles by number keeps those names: TWK Lausanne Pan has `400`, `500` and `600`, never Regular or SemiBold.

---

## 8. The scale per mode

The sizes are px on the Client-01 ladder: 12, 14, 16, 18, 20, 24, 28, 32, 36, 40, 44, 48, 56, 64, 80, 96, 128, 192.
"One step" means the next ladder value. The band pattern (P-8; type.md §5.2 codifies it, Q-4):
- 16 and below: the same in every mode;
- 18 to 24: Tablet = Desktop, and Mobile is one step down;
- above 24: Tablet is one step down and Mobile two steps down.

**Display** is a scale option ("typographic contrast", type.md §5.1 item 8):
- Desktop moves k steps down from the anchor: high k = 0, medium 1, low 2.
- Tablet is two steps below Desktop, but never below Heading/2XL on Tablet.
- Mobile is 48 = Heading/2XL Mobile, as in Client-01 (Q-5).

| Option | Display/XL | Display/LG | Display/MD |
|---|---|---|---|
| high (Client-01) | 192/96/48 | 128/80/48 | 96/64/48 |
| medium | 128/80/48 | 96/64/48 | 80/56/48 |
| low | 96/64/48 | 80/56/48 | 64/56/48 |

**The tone pre-selects** (BLUEPRINT §3.1); every value can still be changed by an override:

| `direction.tone` | Display scale | Tracking shift | Sans stand-in character |
|---|---|---|---|
| minimal (Client-01) | high | 0 | neo-grotesk |
| technical | low | 0 | neo-grotesk |
| editorial | medium | 1 | grotesk |
| warm | medium | 1 | humanist |
| playful | high | 1 | geometric |

**The anchor scale** (minimal tone, lighter weight), as size/line height in px:

| Style | Desktop | Tablet | Mobile | Weight (lighter) | Tracking | Case |
|---|---|---|---|---|---|---|
| Display/XL | 192/176 | 96/88 | 48/44 | 500 Medium | tightest -4% | UPPER |
| Display/LG | 128/116 | 80/72 | 48/44 | 500 Medium | tightest -4% | UPPER |
| Display/MD | 96/88 | 64/60 | 48/44 | 500 Medium | tighter -3% | UPPER |
| Heading/2XL | 64/68 | 56/60 | 48/52 | 400 Regular | tighter -3% | as typed |
| Heading/XL | 48/52 | 44/48 | 40/44 | 400 Regular | tighter -3% | as typed |
| Heading/LG | 40/44 | 36/40 | 32/36 | 400 Regular | tight -2% | as typed |
| Heading/MD | 32/36 | 28/32 | 24/28 | 400 Regular | tight -2% | as typed |
| Heading/SM | 24/28 | 24/28 | 20/24 | 400 Regular | snug -1% | as typed |
| Heading/XS | 20/24 | 20/24 | 18/24 | 400 Regular | snug -1% | as typed |
| Body/XL | 24/32 | 24/32 | 20/28 | 300 Light | snug -1% | as typed |
| Body/LG | 20/28 | 20/28 | 18/28 | 300 Light | normal 0% | as typed |
| Body/MD | 16/24 | 16/24 | 16/24 | 300 Light | normal 0% | as typed |
| Body/SM | 14/20 | 14/20 | 14/20 | 300 Light | normal 0% | as typed |
| Body/XS | 12/16 | 12/16 | 12/16 | 300 Light | normal 0% | as typed |
| Label/LG | 16/24 | 16/24 | 16/24 | 400 Regular | normal 0% | as typed |
| Label/MD | 14/20 | 14/20 | 14/20 | 400 Regular | normal 0% | as typed |
| Label/SM | 12/16 | 12/16 | 12/16 | 400 Regular | normal 0% | as typed |
| Overline/MD | 14/20 | 14/20 | 14/20 | 400 Regular | wide +8% | UPPER |
| Overline/SM | 12/16 | 12/16 | 12/16 | 400 Regular | wide +8% | UPPER |
| Mono/MD | 14/20 | 14/20 | 14/20 | 300 Light | normal 0% | as typed |
| Mono/SM | 12/16 | 12/16 | 12/16 | 300 Light | normal 0% | as typed |

**Units.** In code every size is rem = px / 16 and scales with the root (layout.md §2.2). The table command prints px
and rem per mode.

**Never growing** (F-27). In each mode, size and line height never increase down a role.

---

## 9. Line heights and letter spacing

**Line heights** (F-23 to F-26), always on the 4px grid:
- display: ceil4(0.9 × size), a ratio of 0.90 to 0.94;
- heading: ceil4(size + 4);
- body, label, overline and mono: the fixed pairs 12:16, 14:20, 16:24, 18:28, 20:28 and 24:32. A size off that table (only reachable by an override) takes ceil4(1.4 × size).

Descriptions give the ratio to the size with three decimals, rounded half up (68/64 = 1.0625 → 1.063).

**Letter spacing: the names are fixed.** Six steps, each with a fixed value, so a name means the same in every
project (P-10):

| Step | tightest | tighter | tight | snug | normal | wide |
|---|---|---|---|---|---|---|
| Value | -4% | -3% | -2% | -1% | 0% | +8% |

**The base assignment** is Client-01's:
- Display/XL and LG: tightest;
- Display/MD, Heading/2XL and XL: tighter;
- Heading/LG and MD: tight;
- Heading/SM, XS and Body/XL: snug;
- every other style: normal;
- the overlines: wide.

**The shift.** The assignment moves toward normal by (tone shift + class shift of the role's face), capped at normal:
- the tone shift is in §8;
- the class shift is sans 0, serif 1, mono 4 (type.md §5.3: serif faces need less negative tracking, monospaced faces none).

Example: Kavruk (editorial, Fraunces) sets Display/XL at tight -2%.

**Where tracking lives:**
- Only the steps in use become primitives.
- Figma binds letter-spacing variables in px only (F-5), so text styles carry the percentage and the primitives are reference tokens.
- The CSS finds a style's step by its value, so every step keeps its own value.

---

## 10. Text styles

For each style (21, or 19 without the mono role):
- `fontFamily` is the Figma family of the role (the stand-in when there is one).
- `fontStyle` is the named instance at the role weight.
- `fontSize` and `lineHeight` (PIXELS) are the Desktop values.
- `letterSpacing` is the step in PERCENT.
- `textCase` is UPPER for display and overline, ORIGINAL otherwise. Figma's UPPER turns a Turkish i into I: Turkish
  text in these styles is typed in capitals in Figma, and the page needs `lang="tr"` in code (section 1, "Turkish
  uppercase").
- `textDecoration` is NONE, `paragraphSpacing` 0 and `leadingTrim` NONE (F-20).
- It is bound to `Responsive:font-size/<role>/<size>`, `font-family/<role>`, `line-height/<role>/<size>` and `font-weight/<role>`.

**The description** (F-21) is, in order:
1. the lead (P-12);
2. "Uppercase." where it applies;
3. the Tailwind classes;
4. what `text-<key>` sets;
5. size and line height in px per mode;
6. the weight;
7. the letter spacing in em;
8. the floor sentence where the floor applies.

Leads and role purposes are the house wording; Client-01's project words ("the project mark") are dropped. Projects
may pass their own through the context keys `leads` and `purposes`.

---

## 11. The small-text floor (D30) and the large-text threshold (P-14)

**The house floor** (D30): every font size below 16px renders at least 11px in code, `max(<rem>, 11px)`
(`cw_common.HOUSE_SMALL_TEXT_FLOOR`).
- Client-01 floors only 12px. That lets Body/SM (14px) render at 10.5px at 1200 × 480, below its own 11px floor and smaller than 12px text.
- Every floored size token and style carries the floor sentence, the size token before its Tailwind hint and the
  style at its end: "In code it never renders below 11px: max(0.875rem, 11px)." `cw_check.py` (TW-N) reads exactly
  this sentence.
- A per-mode override can floor some modes only, or several values. A second sentence then says where:
  - "The floor applies on Mobile.";
  - "Per breakpoint: max(0.875rem, 11px) on Desktop and Tablet, max(0.8125rem, 11px) on Mobile."

**Where the floor bites** (P-15): `report.floor.sizes`, computed from the bands.

| Size | Root below | Mobile width below | Tablet | Desktop width below | Desktop height below |
|---|---|---|---|---|---|
| 12px | 14.67px | 357.5px | never | 1320px | 586.7px |
| 14px | 12.57px | never | never | never | 502.9px |

**The invariant** is checked over widths from 320 to 5120 and desktop heights from 480, 135 viewports in all:
- no style renders below 11px;
- no smaller design size renders larger than a bigger one.

It holds for every house build, and a failure is a check problem. Client-01's own floor fails it; the report says so.

**Large text** (P-14, T-C18):
- The rule: the smallest ladder size that still renders at 24px or more at the narrow end of every band, here 32px, with a minimum scale of 0.8205 (320/390 on Mobile).
- On desktop it holds while the viewport is at least 480px tall.
- The colour module uses it for low-contrast text: `report.largeText` carries an English and a Turkish sentence.

---

## 12. Optical sizing (D9)

When a web family has an opsz axis, Figma renders at the default optical size, while browsers apply opsz
automatically. Automatic opsz made Client-01's test word 87.4% instead of 94.8% of the container.

**The house default (D9):**
- `font-optical-sizing: none` on body.
- The family description says so: "The web font has an optical-size axis (opsz 6 to 144); the theme CSS sets font-optical-sizing: none on body, so code matches Figma."
- `report.opticalSizing.cssNone` is true; the assembler then sets `codegen.base.fontOpticalSizing` to `none` (`cw_common.house_codegen(optical_sizing_none=True)`).

**Other values of the context key `opticalSizing`:**
- `auto`: the designer keeps automatic sizing, and the description warns that large text renders narrower.
- `open`: Client-01's undecided state; nothing is written.

---

## 13. Display/XL fit (T-C14)

The display scale option sets the size. The fit check proves it with the project's own hero headline (P-13, F-55),
using its longest word with punctuation, measured with the role weight, the style tracking and the uppercase setting.

```
python3 "$SKILL/scripts/cw_type.py" fit-js answers.json --probe build/font-probe.out.json --headline "<hero headline>" > build/fit.js
# run build/fit.js as one use_figma call: it makes one temporary text node per mode and removes it before returning
python3 "$SKILL/scripts/cw_type.py" fit-check answers.json build/fit.out.json --probe build/font-probe.out.json
```

**The rules:**
- Desktop: at most about 95% of the container (95.5% with tolerance).
- Every band: the spare must exceed the worst scrollbar loss, 17px at the narrow end. For Client-01's containers 1344 / 704 / 358 that is 1.52%, 2.41% and 5.79%.
- Client-01's REASSEMBLED. measures 94.87 / 90.55 / 89.04%.

**The advice** names the override:
- one ladder step down in a mode that is too wide;
- on the high scale, one step up on Desktop when the next size still fits, because the rule is "the largest size that fits".

Apply the advice through `overrides` and re-derive. The containers come from the layout module (context key
`containers`) or from the reference widths and margins.

---

## 14. Overrides

`cw_type.py` owns every override in the type groups: `owns_override(token)` is true, and the assembler must not
apply them again. Each one is applied or rejected with a reason (`report.overrides`).

| Token | Accepted | Notes |
|---|---|---|
| `Responsive:font-size/<role>/<size>` | 4 to 512px in 0.5px steps; one mode or all | the line height follows the rule for the new size |
| `Responsive:line-height/<role>/<size>` | on the 4px grid; one mode or all | exempt from the line-height rule, never from F-27 |
| `Responsive:font-weight/<role>` | 100 to 900 in steps of 100, no mode (F-4) | not snapped; flagged when the face lacks it |
| `Primitives:letter-spacing/<step>` | -20 to 40 (%), not equal to another step | renames nothing; the six names stay |
| `Responsive:font-family/<role>` | rejected | set `fonts.roles` or `standIn` instead |
| other `Primitives:` type tokens | rejected | primitives follow the role tokens |

An alias value (`{"alias": "Primitives:font-size/14"}`) is read as its value. An override that breaks F-27 is
applied and then fails the checks; tell the designer.

A size under the small-text floor (11px) is such a case: code would render it at the floor, so the checks fail.
Ask the designer: the size moves up to the floor, or the project lowers the floor with `layout.smallTextFloor`
(10 at the least; `interview.md` §12).

---

## 15. Checks

`report.checks` must be `ok` before the preview. The same checks run on an assembled model:
`check_part(model)`.

| Check | What it verifies |
|---|---|
| T-C01 | every role has its family and weight token; every style has its size and line-height token; no orphans; the 21 styles, or the 19 of a project without a monospace family |
| T-C02 | each style binds exactly its own four Responsive tokens |
| T-C03 | style statics: Desktop size and line height in PIXELS, resolved family, style name matching the weight, case, decoration, paragraph spacing, leading trim, letter spacing equal to exactly one step in PERCENT |
| T-C04 | every role value in every mode aliases a type primitive; every primitive is used; every tracking step matches a style |
| T-C05 | the line-height rules (overridden values exempt), the display ratio, the 4px grid, nothing grows down a role (F-27) |
| T-C06 | each tracking primitive lists exactly its styles ("Body/LG to Body/XS, all Label and Mono styles") |
| T-C07/08 | description lint (characters, spacing, hint, British spelling); the floor sentence exactly where the floor applies |
| T-C09 | WEB syntax; a shared CSS name is stated in both descriptions |
| T-C10 | scopes: primitives `[]`, roles FONT_FAMILY, FONT_WEIGHT, FONT_SIZE, LINE_HEIGHT |
| T-C16 | each usage word (eyebrows, tags, buttons, links, …) belongs to one role |
| T-C17 | no utility hint on a primitive; overline styles never say `font-mono` |
| D30 | the small-text invariant (house floor) |
| order | house order of primitives, role tokens and styles |

**Checked elsewhere:**
- T-C11 to T-C13 (the generator self-check, the compile, the render matrix) belong to `cw_tailwind.py`.
- T-C14 is §13.
- T-C18 is `report.largeText`.

---

## 16. What to tell the designer

The tone is short, formal and in Turkish ("siz"). Use these lines in the preview or at the moment they apply;
`report.notesTr` holds the generated ones.

**The scale.** Put `table answers.json` (Turkish headers) into the preview, then one line:

> Yazı ölçeği: Display/XL masaüstünde {D}px, tablette {T}px, mobilde {M}px. Gövde metni 16px; en küçük metin 12px.
> Tüm boyutlar kodda rem olarak ekranla birlikte ölçeklenir.

**The tone choice:**

> Seçtiğiniz {ton} yöne göre başlıklar {yüksek / orta / düşük} kontrastla kuruldu: Display/XL masaüstünde {D}px.
> İsterseniz bir adım büyütüp küçültebiliriz.

**A stand-in** (`report.families[].noteTr`):

> {Font} Figma'da bulunmuyor; tasarım dosyasında onun yerine {yedek} kullanılıyor ({kaynak}). Font Figma'ya
> yüklenince Claude'a haber verin; fontları yeniden yoklayıp temeli günceller. font-family/{ad} değişkenini elle
> değiştirmeyin: gerçek fontun ağırlıkları yedeğinkinden farklı olabilir. Kod zaten önce {Font} ailesini
> çağırıyor.

`{kaynak}` says where the stand-in really came from (`report.families[].standInChoice`, `standInSourceTr`):

| `standInChoice` | When | `{kaynak}` |
|---|---|---|
| `designer` | `standIn` is in the answers and the designer named it | sizin seçiminiz |
| `assumption` | `standIn` is in the answers and `assumptions` lists it (pre-approved mode, `probe-read`) | size sorulmadan seçildi; nedeni varsayımlar listesinde |
| `proposed` | `standIn` is not in the answers; `cw_type.py` picked it | {karakter} karakterine en yakın Google Fonts ailesi |

Never call a stand-in the designer's choice unless they named it, and never tell them to change the variable by
hand: the way back is "Swapping later" in §6.

**A snapped weight:**

> {Font} {istenen} ağırlığını içermiyor; {rol} rolü için en yakın ağırlık {kullanılan} kullanıldı.

**No mono face:**

> Projede monospace font yok; mono rolü, Mono stilleri ve mono token'ları kurulmaz. İleride bir mono font isterseniz
> söylemeniz yeterli; rol o zaman eklenir.

**The small-text floor:**

> Kodda 16px altındaki yazılar hiçbir ekranda 11px'in altına inmez: max(…, 11px). Böylece küçük bir stil hiçbir
> ekranda daha büyük bir stilden iri görünmez.

**Large text** (`report.largeText.sentenceTr`):

> Büyük metin eşiği Figma'da 32px: bandın dar ucunda kök yazı boyutu %82'ye indiği için bu boyut kodda en az 24px
> görünür; masaüstünde bu, pencere yüksekliği en az 480px olduğu sürece geçerlidir.

**Optical sizing** (`report.opticalSizing.noteTr`):

> {Font} optik boyut (opsz) ekseni olan değişken bir font. Figma bu ekseni boyuta göre otomatik uygulamadığı için
> tema CSS'i body'de font-optical-sizing: none kullanıyor; böylece kod Figma ile aynı görünür.

**Web licence:**

> {Font} için web lisansı doğrulanmadı; @font-face şablonu lisans kontrolünden sonra doldurulmalı.

**The fit check:**

> "{kelime}" Display/XL'de masaüstünde kapsayıcının %{oran} kadarını kaplıyor (sınır yaklaşık %95). {Uyuyor. / Bir
> adım küçültmeyi öneriyorum: {boyut}px.}

**Unchecked availability:**

> {Font} ailesinin Figma'da olup olmadığı henüz denetlenmedi; kurulumdan önce font denetimi çalıştırılacak.

---

## 17. Client-01 regression

`derive(client01 answers, CLIENT01_CONTEXT)` rebuilds Client-01's type part exactly:
- 45 primitives, 54 role tokens and 21 styles;
- names, types, scopes, WEB syntax, values per mode, aliases, bindings, descriptions and `model.fonts` (test TY-01);
- the derived tokens give the byte-identical `expected.css` (TY-13).

`CLIENT01_CONTEXT` keeps three things of Client-01's own:
- its floor (12px only);
- its open optical-sizing decision;
- two project wordings.

**Under the house policy** exactly 10 descriptions differ, each for a listed reason (TY-02):
- the 14px size tokens body/sm, label/md, overline/md and mono/md, and the styles Body/SM, Label/MD, Overline/MD and Mono/MD, gain the floor sentence (D30);
- `font-family/sans` gains the optical-sizing sentence (D9);
- `font-family/overline` and Overline/MD drop "the project mark" (P-12).

---

## 18. Command reference

| Command | What it does | Exit |
|---|---|---|
| `inspect FILE\|DIR… [--json] [--verbose]` | reads font files (§4) | 0 ok; 1 some files unreadable; 2 nothing read |
| `derive ANSWERS [--context F \| --client01] [--probe F] [--out F] [--verbose]` | the type part and a compact summary | 0 checks ok; 1 checks failed; 2 input error |
| `table ANSWERS [--lang tr\|en] [--context F \| --client01] [--probe F]` | the scale per mode as Markdown (px · rem, weight, tracking, case, classes) | 0; 2 |
| `standins [--character C] [--json]` | the stand-in table (§6) | 0 |
| `probe-js [FAMILY…] [--answers F]` | read-only `use_figma` code for the probe (§5) | 0; 2 |
| `apply-probe ANSWERS PROBE [--out F]` | writes the probe result into the answers | 0; 2 |
| `fit-js ANSWERS --headline TEXT [--probe F]` | `use_figma` code that measures the Display/XL test word (§13) | 0; 2 |
| `fit-check ANSWERS RESULT [--probe F]` | judges the measured widths | 0 fits; 1 too wide; 2 input error |
| `selftest` | the module selftest | 0; 1 |

Output stays under 4 KB unless `--verbose` is given.

**The context file** (JSON, every key optional):

| Key | Meaning |
|---|---|
| `figmaStyles` | the saved probe list, or {family: [styles]} |
| `characters` | {family: character} for stand-ins |
| `opticalSizing` | none, auto or open |
| `smallTextFloor` | a codegen floor; the default is the house floor |
| `purposes`, `leads` | project wording (P-12) |
| `containers` | {mode: px}, for the fit data |
| `headline` | the hero headline (P-13) |
| `inspect` | false skips reading font files |

**Python interface** (`import cw_type`):
- `derive(answers, context=None) -> Part`:
  - variables: primitives and responsive;
  - the 21 textStyles;
  - effectStyles and gridStyles empty;
  - `report`: options, families, roles, weights, tracking, scale, primitives, floor, largeText, opticalSizing, standIns, fit, overrides, warnings, notesTr, counts, checks and `modelFonts` (the `model.fonts` list).
- `model_fonts(answers, context=None)`.
- `owns_override(token)`.
- `check_part(part_or_model, exempt=())`.
- `inspect_files(paths)`, `read_font(path)`.
- `probe_js(families)`, `probe_families(answers)`, `apply_probe(answers, probe)`.
- `fit_js(part, headline)`, `fit_check(part, measured)`.
- `scale_markdown(rows, lang)`.
- `pick_stand_in(character, weights, avoid, figma_styles)`, `character_for(…)`.
- `CLIENT01_CONTEXT`.
