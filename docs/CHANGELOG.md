# Changelog

What changed in the skill, one line per change. The reasons are in `DECISIONS.md`; the deviation number is in
brackets.

## Iteration 4 (0.2.1)

From the owner's decision of 2026-12-08.

- **Small-text floor per project.** `answers.json` takes `layout.smallTextFloor` (10, 10.5 or 11). The type
  derivation, the CSS floor (`max(<rem>, 10px)`), the accessibility numbers, the checks and the report use it;
  without it the floor is the house 11px. `cw_common.project_small_text_floor` holds the rule.
- **A size under the floor is named.** The rendered-size check now says that a design size below the floor would
  show at the floor in code, and gives both ways out. Before, only the generator's value mismatch reported it.
- **TW-N.** A floor the designer set is a note, not a warning.

## Iteration 3

From the first real project (smagdala) and the owner's decisions of 2026-12-07.

- **Default font.** A skipped font answer takes Google Sans Flex alone, for every role. No monospace family is added
  by default or proposed: it joins only when the designer names one. Client-01's own pair moved to
  `cw_common.CLIENT01_FONTS` and the anchor self-tests name it.
- **Mono role.** A project that names no monospace family has no mono role: five roles and 19 text styles, no
  `font-*/mono` token, no Mono/MD or Mono/SM style and no `font-mono` or `text-mono-*` utility. With a monospace
  family nothing changes (six roles, 21 styles). `cw_type.project_roles` and `project_styles` hold the rule; the
  checks, the preview and the report follow it.
- **Leftovers.** `cw_figma.py prune` writes a chunk that removes named house leftovers of an earlier build: only
  names from the `extra` list of the last compare, only with the designer's yes, never while an item that stays
  still uses them (`IN_USE`). Nothing else in the skill deletes (`figma-build.md` §7).
- **Font options.** The sans pairs start from Google Sans Flex and include Inter Tight and Urbanist; the mono
  companions left the table (`typography.md` §6).
- **Numeric style names.** `weight_of_style` reads "400" and "600 Italic" as weights. Before, every numeric name
  read as Regular, so a family such as TWK Lausanne Pan got SemiBold and Medium, styles it does not have. T-C03
  accepts a style named by its role weight.
- **Font probe.** `probe-js` returns up to 40 upright styles instead of 16, so a family with twenty weights is not
  cut and treated as unknown.
- **Fonts and the connector.** The prose says that Claude's Figma connection sees uploaded and shared fonts, never
  a font that is only installed on the computer, and gives the account-upload path (`interview.md` §13, SKILL.md,
  README).
- **Style names after a font swap.** `cw_model.py --probe` reads the `--fonts-out` file of `probe-read`, and the
  swap steps pass it, so the model takes Figma's own style names when the real font arrives (`figma-build.md` §6).
- **Python 3.15.** `cw_report.py` passes `maxsplit` by keyword.
- **Tests.** TY-20 covers the new cap and a 20-weight numeric family; the self-tests cover the default family and
  Client-01's pair; CK-T-C03-numeric and CK-T-C01-no-mono cover the checks, and F26 covers `prune`. 227 tests pass.

## Iteration 2

From the self-review of the first evaluation round (section 4; the number is the review item).

- **1 · Divider canvases.** The canvas `#111111` goes on all 16 house pages, the three `---` dividers included, and
  `compare` reads all 16; the code, the checks, the prose, the hand-off template, the preview and the report say
  "hepsinin kanvası #111111 (3 ayraç dahil)". A file built before this needs `01-pages.js` once more [45].
- **2 · Assumptions.** A value the skill writes without asking is recorded in `answers.json` under `assumptions`
  (`path`, `value`, `reason`) and `confirmed` stays `false` for it; the preview and the report list the assumptions
  with their reasons, apart from the agency defaults (report section 8 is now "Varsayımlar ve varsayılanlar", 8.1 and
  8.2), and no text says that every field came from the designer [46].
- **2 · Rules accepted under pre-approval.** Such a placement rule reads "Ön onayınızla kabul edilen yerleşim kuralı"
  and "ön onayınızla kabul edildi"; "Onayladığınız" is kept for a rule the designer approved [46].
- **3 · Stand-in font.** A stand-in is labelled by its real source (the designer, an assumption, or the closest match
  for the character), and its note gives the probe-again path instead of telling the designer to change the variable
  by hand [47].
- **Tests.** 15 new tests (184 to 199): the dividers in the build, in `verify` and in `compare`; the assumptions in
  validation, the model, the preview and the report; the stand-in labels; two tests that keep the wording the same in
  every file.
- **4 · Page margins.** The density's margin is the recorded default `layout.pageMargin` ("yoğunluğa göre (Ferah)"),
  so the preview and the report give one margin; 48 / 32 / 16 is the placeholder for "not answered", is no agency
  default any more and is refused in `answers.json`. Empty defaults (file key, overrides) get no row [48].
- **5 · Question order.** One queue: the identity follow-ups (Renk rolleri, Marka payı, Ekran rengi, Renk eşleme)
  first, then tone, corners, density, weight and the rest, packed four to a call. "Renk rolleri" is skipped when the
  skill proposed no role (one typed HEX is the brand colour). The proceed option sits on the first question of the
  first call, whichever question that is [49].
- **6 · Tone options.** Ranked by the evidence: the recommended tone, the designer's second tone, the sites' tone
  signals, the prompt's cues, then table order; a supported tone is never behind "Diğer" [50].
- **7 · Print-only colours.** `hex` stays `null` and validation refuses a converted value; the naive conversion
  appears only in the report's open items, marked "yaklaşık"; `confirmed` stays `false` unless confirmed [51].
- **8 · Turkish uppercase.** One sentence about `lang="tr"` and Figma's Upper case wherever uppercase is stated: the
  preview, the report, the hand-off, the templates; an English comment in the CSS header
  (`codegen.uppercaseLangNote`; Client-01's CSS is unchanged) [52].
- **9 · Reference sites.** The progress line "Referans sitelerinize bakıyorum; birkaç dakika sürebilir." before the
  first fetch, and a budget: one fetch per site plus at most one stylesheet request, no retry, no other service [53].
- **10 · No internal codes.** No D-number, UD-number or check id in the preview, in sections 1 to 11 of the report,
  in the hand-off or in any Turkish string of the scripts; checks are named by their Turkish titles. The codes are in
  the English Figma descriptions and in the report's new appendix "Ek: Kural ve kontrol kodları" [54].
- **11 · Hand-off.** `cw_report.py` writes `handoff.md`: at most 25 lines of text (built, decisions, assumptions, open
  items, files). The placement rules moved to section 4 of the report ("Yerleşim kuralları"); the class names stay
  in section 7 [55].
- **12 · "ajans kuralı".** Every "ev kuralı", "ev sabiti" and "ev …" wording is "ajans …" [56].
- **Read as the designer.** The preview's contrast numbers add up in every mode; a placement rule is one row with its
  modes side by side; the target-size warning names the token's value and the size it shrinks to; the defaults table
  says "Body rolüyle aynı (Kavruk Sans)" and "hareket (motion)" instead of the stored words; a long open item is cut
  at a word; no string speaks about the designer in the third person, and the font warnings no longer name a
  SKILL.md step or the probe command [54, 57].
- **Tests.** 16 new tests (199 to 215) in `tests/test_designer_text.py`: the margins, the print-only colours, the
  uppercase note, the code scan of every Turkish output and string, the hand-off and its CLI, the contrast line, the
  warnings, and the wording of interview.md and SKILL.md for items 5, 6 and 9. Five older tests follow the new
  wording (`RP-report`, `RP-sidecar`, `RP-round-trip`, `RP-defaults`, `LAY-density`), and the T2 registry lists one
  more known difference (`codegen.uppercaseLangNote`). The self-tests of `cw_common`, `cw_layout`, `cw_model`,
  `cw_report` and `cw_tailwind` cover the same behaviours.

## Iteration 2 · review

From an independent review of iteration 2: the offline chain run for both example projects, the outputs read as the
designer would, the twelve items checked against the code, and fourteen mutations of the new behaviour (all caught).

- **The designer's own dividers.** In a file with no house page yet, every `---` is the designer's: the 16 house
  pages are created as one block at the start and the designer's pages follow, untouched. Before, such a file had
  its own `---` dividers taken as house dividers and recoloured, with house pages inserted between the designer's
  pages. `pages.js` and `compare` share the rule; `figma-build.md`, `house-rules.md` and `interview.md` §11 say it
  [58].
- **A rule that waits for approval.** The hand-off shows it first among its open items and counts it in the contrast
  clause ("…, 1 kural onayınızı bekliyor"); it could fall behind the cap of three before. The item no longer names
  `answers.json` and `contrast.accepted`; the key to record is on the `confirm:` line of the summary [59].
- **The question queue, in every section.** `interview.md` §7 and §8 no longer speak of "one call" and "two calls"
  ("Call 2a", "Call 2b" are "Round 2a", "Round 2b"), and "Font çifti" has its place in the queue; SKILL.md says that
  the numbered message carries the whole queue, and where the proceed offer goes [60].
- **Assumption reasons.** Validation refuses every kind of internal code in a reason (UD-3, K-01, T-C13), not only
  D-numbers [60].
- **The preview's checks line.** "43 kontrol: 40 geçti, 0 hata, 0 uyarı, 3 bilgi. Bu aşamada yalnız model
  denetlendi; Figma ile karşılaştırma ve CSS kontrolü kurulumdan sonra yapılır." replaces "…, 0 atlandı (Figma ya da
  CSS gerektirenler kurulumdan sonra çalışır)" [60].
- **No local paths in the report.** The appendix names the CSS as `tokens/<slug>-theme.css`; it printed the
  absolute path, with the designer's home folder [60].
- **Prose.** D17 in `house-rules.md` and `BLUEPRINT.md` no longer says that swapping a font is one variable change;
  `figma-build.md` says which stand-in `probe-read` drops (an assumed one); the hand-off rules of `interview.md` §11
  are one list again, and the pre-approval wording there is the one the scripts print ("ön onayınızla kabul
  edildi") [60].
- **A collection of the designer's under a house name is never built over.** `interview.md` §14 no longer offers
  "Üzerine mi kurayım": the skill names the collection and its modes and waits; the designer renames or removes it,
  or names another file. SKILL.md (ground rule 3 now names collections and modes, step 0 item 4, the decision
  table, step 5), `figma-build.md` §3 and §5 and the README say the same. New pre-check `FOREIGN_COLLECTION`: a
  collection with a house name that holds variables and none under a house name (the designer's own "Theme" with
  Figma's default mode) stops the variables chunk; before, its mode was renamed and the house variables were added
  to it [61].
- **The probe sees a type clash and an earlier build.** `cw_figma.py probe answers.json --model model.json` also
  returns the variables that exist under a house name with another type and, per house-named collection, how many
  variables carry a house name; `probe-read` prints both as `problem:` lines (exit 1) before the first chunk. Step
  0 cannot see them (no model yet), so SKILL.md runs this probe in step 5, before the first chunk [61].
- **The file is known by its key.** Through the Figma connector `figma.root.name` is "Document" whatever the file is
  called. `probe.js` no longer returns a name; `probe-read` names the key and exits 1 when it differs from
  `project.figma.fileKey`. No name is derived for an existing file ("<name> — Foundations" is for a new file only):
  the preview and the report showed that derived name as the name of the designer's file [63].
- **Smaller points.** The kept line of the hand-off covers the designer's collections, variables and styles when
  the file had any. The proceed phrase is recognised in both registers and the skill writes the formal form
  ("önerilerinizle ilerleyin"). The naive conversion of a print-only colour is in section 10 of the report only:
  the hand-off names the colour and points there. `interview.md` §4 defines what a statement in the identity
  document counts for (explicit: an answer with its source, listed in the preview message under "Kılavuzdan
  aldıklarım"; vague: it only ranks the options; pre-approved: an assumption). The 25-line cap counts
  `handoff.md`; SKILL.md step 8 and `interview.md` §11 each say once what the chat message may add [62].
- **Tests.** 7 new tests (215 to 222): `F22` (a file with no house page), `F23` (collisions: other modes, default
  mode, another type, an earlier build), `F24` (the file key), `DT-handoff-pending`, `DT-preview-checks`,
  `DT-no-local-paths`, `DT-existing-file-name`. `AS-validate`, `DT-print-only-outputs` and `DT-docs` cover the
  code kinds in a reason, the hand-off's short print-only line and the wording of the points above.

## Iteration 2 · two runs in real Figma (2026-12-07)

Two with-skill runs of the iteration-2 evaluation cases, read back from the Figma files afterwards: a new file with a
dark theme (hex-only-dark-mode-tech) and an existing file that holds a designer's collection named Theme
(existing-file-conflicting-collection). The other six cases were not run.

- **Both built and verified.** 16 pages with the #111111 canvas, the three dividers included; four collections with
  their modes; 21 text, 2 effect and 1 grid style; no component. The counts in both hand-offs equal the files.
- **The collision is reported before any write.** In the existing file the skill named the designer's Theme
  collection and its modes, wrote nothing, and went on only after the designer had renamed it. The designer's pages,
  collections, variables and styles were the same after the run as before it, apart from that name.
- **Fixed: the style chunks failed once in a file that already holds styles.** Figma moves a local style only inside
  its own folder; the text-style chunk asked for a move across folders and reported "Target and reference node must
  live in the same folder" for 18 styles, although every style had been created. `text-styles.js` and `fx-styles.js`
  now move a style only next to one in the same folder, and a refused move is no longer an error. The test mock
  refuses such a move as Figma does; test `F25` (222 to 223).
- **Found, for the eval scripts:** through the Figma connector `figma.root.name` is "Document" whatever the file is
  called. The orchestrator's scripts of the existing-file case guard on the file key instead.
- **Not changed:** some chunk files hold single lines of up to 19 KB. A client that cuts long tool output (seen with
  a context plugin that cuts at about 4 KB) has to read them in parts. Shorter lines in the chunks would help.

## After delivery · the owner's decisions (2026-12-07)

- **Greys follow the brand colour.** New neutral option `brand`, now the agency default: the neutral ramp keeps
  Tailwind neutral's lightness per step and takes a low chroma at the hue of the brand colour. A brand colour
  without a hue falls back to `auto`. An identity with its own paper or ink colour still gets `auto`.
- **The primary button and the links take the brand colour by default** (`actions.primary: brand`, `links: brand`).
  The ink button and ink links stay as options. The contrast rules are unchanged: the button uses the brand step
  that carries its label, links the brand step that passes as text.
- **Client-01 is no longer named to the designer.** Twelve option descriptions lost the mention; a new ground rule in
  `interview.md` forbids naming another project in questions, options, previews and messages.
- Client-01's own fixture is unchanged (its answers are explicit), so its CSS and model are byte-identical.
