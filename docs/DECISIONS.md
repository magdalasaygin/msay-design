# msay-design · decisions

Agency defaults for v1, each with the reason it was chosen. They are proposals from the Client-01 build: the owner
confirms them, and can change any of them in one place (`references/house-rules.md` §12 holds the rule, this file the
reason, `scripts/cw_common.py` the code). The full wording and sources of each decision are in `docs/BLUEPRINT.md` §4.

Status of every row: **proposed for v1, waiting for the owner's confirmation.**

## Agency defaults

| # | Decision | Why |
|---|---|---|
| D1 | 16 pages in the Client-01 order and names, three `---` separators, canvas `#111111`; a new file's default page becomes the first page | The page panel is the most visible "same hand": everyone finds the same things in the same place. The dark canvas makes artwork read the same in every file |
| D2 | Turkish to the designer; English with British spelling in Figma; CSS names stay CSS | Designers work in Turkish; Figma names and descriptions feed code and the developer hand-off, so they need one language and one spelling |
| D3 | Collections Primitives [Value], Theme [Light] or [Light, Dark], Responsive [Desktop, Tablet, Mobile], Component [Value], in that order | One architecture for every project; aliases flow one way (raw values → roles), and modes give per-breakpoint values without duplicate variables |
| D4 | Bands 1440 / 768 / 390, breakpoints 768 / 1200, scaling 320–480 / 768–960 / 1200–5120; fixed safe and reference heights | Tested on Client-01 from phones to 5K; shared breakpoints let developers reuse layouts across projects |
| D5 | The 15 spacing values; never 2 or 6; Tablet = Desktop, Mobile one step down | One 4px rhythm that the user set; fewer choices give consistent spacing, and the ladder tightens mobile without new values |
| D6 | Grid 12 / 8 / 4, margins 48 / 32 / 16 by default; only `Grid/Responsive` | The columns match the reference widths; one bound grid style cannot drift, unlike Client-01's static copies (UD-7 A) |
| D7 | Six type roles, 21 style names bound to Responsive variables (five roles and 19 styles when the project names no monospace family, 2026-12-07), Display and Overline uppercase, the tracking steps | The same role names map one to one to Tailwind text utilities in every project; the uppercase roles are part of the house look |
| D8 | Weight feel per project: lighter (Client-01), standard or bolder, one notch per step on every role | Weight is brand-specific, but a three-step scale keeps it consistent across roles |
| D9 | `font-optical-sizing: none` when a web family has an opsz axis | Code must look like what the designer approved in Figma, which renders a fixed optical size |
| D10 | Ultrawide guard without a floor; breakpoint hints kept; `scale/safe-height` scopes `[]` | Same as Client-01; a floor changes the scaling formula and many texts, so it waits for a project that needs it |
| D11 | WCAG 2.2: text 4.5:1, large text 3:1, UI and focus 3:1; AA by default, AAA on request; every Theme pair checked; a failure blocks the build | Accessibility is not optional, and an automatic check means nobody skips it; ratios in descriptions make every file self-documenting |
| D12 | The Client-01 Theme set of 56 tokens; `status.set: full` adds success, warning and info | Components need these roles even though the skill builds no components; product UIs need the full status set |
| D13 | Generic Component core: control, icon, card, media, focus-ring, divider, link, field; no hotspot, indicator, tag, header height | Sizes every component needs, without Client-01 leftovers |
| D14 | The icon library sets icon sizes and the stroke width; `border-width/1-5` only for 1.5px libraries | Sizes follow the library's grid, and no raw stroke number is left without a token (Client-01's 1.5px stroke had none) |
| D15 | Dark mode per project: a Dark Theme mode from the same primitives, contrast per mode, `.dark` class in CSS | The user decided to ask per project; the class strategy is Tailwind v4's standard and maps directly to a Figma mode |
| D16 | Motion and z-index deferred: no tokens, Tailwind defaults | No premature design decisions (user principle) |
| D17 | A family not in Figma gets the closest available stand-in, recorded in its description | Designing can start at once, and swapping later is one STRING value |
| D18 | CSS only from a model Figma has confirmed (`figma-verified` or `figma`) | Figma is the designer's truth; CSS from an unverified spec would drift from the file |
| D19 | No documentation boards in v1; Overview stays empty | The user asked for variables, styles and page names; the details live in descriptions, the CSS and the report |
| D20 | Identity colours kept exactly; Pantone and CMYK approximations confirmed and marked; every colour gets a confirmed role | Brand colours are the client's; they are never altered silently, and print-only colours stay off screen |
| D21 | Brand and accent get a 50–950 OKLCH ramp with the exact hex on the nearest Tailwind step, hue-named; unused steps pruned | Tailwind-like steps and names are predictable for developers; pruning keeps the panel short |
| D22 | Base colours white, black, transparent, plus paper and ink when defined; one `neutral` family, tinted when the identity is not black on white; Theme mapped by contrast | The skill adds the neutrals itself (user request), and mapping by contrast keeps any paper and ink accessible |
| D23 | An `accent` Theme group only when there is a second colour, built by the brand rules | No empty tokens; the same rules keep both colours accessible |
| D24 | `status.set: danger` reproduces Client-01; `full` adds success, warning and info by the same rules | Client-01 needed only errors; product UIs need all four |
| D25 | Brand-surface cases UD-3, UD-4, UD-5: option A, written into descriptions; ask only if A fails | The cheapest safe rule, recorded, so there are no hidden accessibility gaps |
| D26 | Large-only rules name their surfaces; disabled and decorative are exempt and stated; 1 decimal in descriptions, 2 in the report | Exact claims avoid misuse; one rounding rule everywhere |
| D27 | `color/black-alpha/10` and `/40` as house constants; grid tint = brand accent step at 10% | The same overlay and shadow look everywhere; the grid tint shows the project's brand |
| D28 | Font files are inspected, never installed or copied; the CSS lists real family, stand-in, generic; `@font-face` template in the report | The Plugin API cannot install fonts, and font licences forbid copying |
| D29 | Refuse to build in a Starter plan; the mode chunk explains a mode-limit error | Starter allows one mode per collection, and the build needs three; failing early is clearer than a half-built file |
| D30 | No text below 11px and no smaller style rendering larger than a bigger one, from 320 × 480 up; new projects floor every size below 16px | Fixes Client-01's edge case (Body/SM rendered below the floored Body/XS at 480px tall) |
| D31 | `hiddenFromPublishing` false everywhere, primitives hidden by scopes; the live Client-01 order wins | Library publishing works the same in every file; the panel order matches the reference file |

## Decided by the owner on 2026-12-07

Three of the agency defaults were set by the owner after the first delivery. They replace the proposals in the
rows below wherever those say otherwise, and they are the only places where the agency default differs from
Client-01's own answer (`cw_common.ANCHOR` keeps Client-01's answers; `cw_common.DEFAULTS` holds the agency defaults).

| Field | Agency default | Before | What the designer sees |
|---|---|---|---|
| `neutral` | `brand`: greys tinted toward the brand colour (lightness of Tailwind neutral, chroma of Tailwind gray per step, hue of the brand). When the identity defines a paper or an ink colour, `auto` is still recommended, because those colours are the brand's own | by tone: `pure`, `warm`, `cool` or `auto` | "Marka tonlu" as the recommended option of the Nötrler question |
| `actions.primary` | `brand`: the primary button takes the brand colour, on the brand step that carries its label at the contrast target | `ink` | "Marka rengi (Önerilen)" first |
| `links` | `brand`: links take the brand step that passes as text at any size, underlined | `ink` | "Marka rengi (Önerilen)" first |

Also decided: **no option, question, preview or message names Client-01** (or any other client project). The option
descriptions in `references/interview.md` lost every such mention; test `DOC-no-project-names` keeps it so.

Still open from the self-review: a second focus-ring token (D25 option A) and the 24 px floor for target sizes.

## Open items for the owner

1. **Confirm D1–D31.** In particular the choices the user never confirmed in Client-01: the breakpoints 768 / 1200 and
   the scaling bands (assistant research), the Tablet = Desktop spacing ladder, and the one-notch-lighter weights as a
   house option.
2. **Font licences.** Who checks the web licence of a corporate font, and where approved font files live. The skill
   only references fonts and marks the `@font-face` template "fill in after licence check".
3. **Documentation boards (v2).** The Overview page could get boards generated from the variables (D19), which would
   avoid the board drift Client-01's audits found.
4. **Tone defaults.** `references/interview.md` §5.4 maps each tone to a default corner, control, density, weight and
   neutral. It is a proposal; `cw_layout.py` and `cw_model.py` implement it (deviation 18).
5. **Brand share wording.** `accentShare` moderate and dominant need numbers or a sentence in the surface/brand
   description (Client-01: "roughly 10% of a view").
6. **Reference sites** are read qualitatively, without measuring. A later version could measure radii, spacing and
   type with a browser.
7. **Python 3.9.** The macOS system `python3` is 3.9; every script must stay compatible (checked for `cw_common.py` and
   `cw_tailwind.py`; the full test suite also passes on the system Python 3.9.6).
8. **Icon licences.** Check each library's current licence before a release; the report quotes them.
9. **Ultrawide floor (R1-01).** Kept without a floor; revisit if a project pins full-screen scenes.
10. **Motion and z-index tokens (D16)** once the agency settles a motion language.
11. **Figma end-to-end tests (T4)** in temporary `msay-test-…` files in the agency organisation's drafts.
12. **Distribution.** Where the claude.ai zip is published (repository releases or a shared folder) and who updates it.
    The plugin has no licence field; one is needed only for a public directory.
13. **Trigger evaluation.** Run skill-creator's description loop on `docs/trigger-eval.json` (needs the `claude` CLI and
    the network): `python -m scripts.run_loop --eval-set docs/trigger-eval.json --skill-path
    skills/msay-design --model <model id> --max-iterations 5` from the skill-creator folder, with absolute paths.
14. **Inverse focus ring.** Whether D12 should gain a `focus/ring-inverse` token for focusable items on inverse or brand
    surfaces (deviation 36); until then the two-tone ring or the placement rule covers it.
15. **Wider desktop references.** A Desktop reference width above 1744 needs the D30 floor extended to 16px text
    (deviation 24).

## Deviations from the blueprint

From the foundation build:

1. Figma rejects a dot in a variable name, so D14's `border-width/1.5` is written `border-width/1-5`.
2. The Client-01 fixture keeps its own small-text floor (`{sizePx: 12, floorPx: 11}`); new projects use
   `{belowPx: 16, floorPx: 11}` (D30). The schema accepts both.
3. Dark mode is implemented in the CSS generator (D15) instead of the extraction spec's hard error.
4. Client-01's anchor answers record custom outline icons with a 1.5px stroke, and the brand #FF6900 as described
   ("orange"), not exact.
5. Unanswered fonts fall back to the agency default family, Google Sans Flex alone, for every role (the owner's
   decision of 2026-12-07; before it, the Client-01 pair with Google Sans Code). A monospace family joins only when
   the designer names one; Client-01's own pair stays in `cw_common.CLIENT01_FONTS` for the anchor tests.
6. The Paralel fixture sets actions and links to brand.
7. `pages.json` gives each page a short English purpose; D1 lists only the names.
8. The synthetic fixtures contain invented details (document path, placeholder reference URLs, keywords).
9. The CSS report counts lines as newlines + 1, as the original generator did.

From the skill documents:

10. This file covers D1–D31; the blueprint grew from 27 to 31 decisions.
11. A new Figma file is created in step 5, after the preview is approved, not in the preflight. Nothing is created
    before the designer answers; the preflight still checks the connector, the plan and Python.
12. Round 2 runs as two question-tool calls (2a and 2b), because the tool takes at most four questions per call.
    Corners and controls are asked as one question with the four common pairs. The neutral tone is asked only when the
    sources disagree, and the brand share is asked with the identity colours.
13. A pre-approved mode is defined for prompts such as "soru sorma … önizlemeyi onaylıyorum": the recommended options
    are taken and listed as assumptions, and the blockers still stop the run.
14. Colour names in `answers.json` are English (translations of the document's names), because Figma descriptions may
    quote them (D2). Revised by 40: `name` as the document writes it, `nameEn` for Figma.
15. The example answers in `assets/example-answers/` are complete versions of the synthetic fixtures: English colour
    names (Kavruk: the document's Turkish names with `nameEn`, see 40), placeholder reference URLs with full signals, the stand-in Inter for Kavruk Sans, and weight `standard` for
    Paralel.
16. The Figma font probe (`cw_type.py probe-js`, then `apply-probe`) needs a file session. For an existing file it runs
    right after round 0; for a new file, in step 5 after `create_new_file`, followed by a re-derivation. Until then
    `availableInFigma` is provisional.
17. The claude.ai zip leaves out `tests/` and `evals/`; the skill does not need them at run time.

From the integration build:

18. `cw_model.py` fills an unanswered weight and neutral with the tone's recommendation (`interview.md` §5.4; neutral
    `auto` when the identity has paper or ink, §5.3), as `cw_layout.py` already did for corner, control and density.
    The Client-01 anchor applies only when the tone is unanswered too. The preview and report section 8 give the reason
    of every default (tone, identity, derived, anchor). This settles open item 4 for the derivation modules.
19. `cw_model.py` writes a third file, `report-data.json` (`msay-report-data/1`, the name `cw_report.py` looks
    for), with the modules' report data, the defaults with their reasons and the Turkish module warnings. Exit 1 means
    written, but a decision is needed (a failing contrast pair, a rejected override or a failing check). Revised by
    26: placement rules waiting for confirmation exit 0 with `confirm:` lines; script and file errors exit 2.
20. T3 runs the synthetic projects through the real CLIs and the Node mock of the Plugin API (build chunks, verify
    chunks, `compare`); without Node it falls back to the Python side of the hash contract.

From the review fixes (25 defects; the defect number is in brackets):

21. An icon font (Material Symbols) sizes its glyphs through the font size, so `icon/size/*` gets the scopes
    `WIDTH_HEIGHT` and `FONT_SIZE` for font libraries and only `WIDTH_HEIGHT` for SVG libraries; the hint and the
    scope check now agree [1].
22. Sync never writes a model that does not validate, with or without `--force`. Items without a house name are the
    designer's own: they stay in Figma and are listed, never taken into the model or the CSS [2].
23. Verify and dump nonces carry a per-run salt and never repeat the previous plan's nonce; a new verify deletes every
    older `verify-NN.js` and its returns, so an old return can no longer pass D18 [3].
24. A Desktop reference width is capped at 1744 in the schema: above it, 16px text scales below the 11px floor that D30
    applies only under 16px. `layout.md` explains the cap; wider references need a change to D30 first [4].
25. The font probe lists the plain weights first and returns `cut: true` when Figma has more than 16 upright styles; a
    cut list is treated as unknown (no weight snap, the designer is asked), and optical-size or cut prefixes such as
    `9pt`, `Display` and `Caption` are read as the weight [5].
26. `cw_model.py` keeps exit 0 when only placement rules wait for confirmation, and prints them as `confirm:` lines;
    SKILL.md step 3 documents this and says the build waits until the designer approves each rule (recorded in
    `answers.json` `contrast.accepted`, as `"<token> on <surface>"`). Exit 1 stays "a decision is needed"; script and
    file errors now exit 2. This revises deviation 19. The fix's other option, exit 1 for every unconfirmed rule,
    would stop pre-approved runs on rules the designer usually accepts [6].
27. The `#111111` canvas goes only on the 16 house pages; the designer's own pages in an existing file keep theirs, as
    ground rule 3 and house-rules §9 say. `figma-build.md` was changed to match [7].
28. `vars.js` loads the fonts of every local text style before it changes a value that text is bound to (font size,
    line height, weight, letter spacing), not only before a font-family change, and reports the count as `fonts` [8].
29. Sync gets `cw_figma.py refresh`: after `ingest`, it rewrites the value statements of descriptions (hex and
    opacity leads, Used-by sentences, contrast ratios, px and rem leads, text-style sizes and weights, the font-family
    role list and stand-in sentences) from the ingested values, then runs K-06 and K-07. It exits 1 when a statement
    is left that it cannot rewrite. K-06 now also checks every stated contrast ratio in Theme descriptions against the
    computed one (tolerance 0.06, so a 1-decimal ratio may round either way). The real font arriving in Figma goes
    through `cw_figma.py probe` and `probe-read`, `cw_model.py`, `build` and `verify`, not through sync (SKILL.md,
    "Later: the real font is in Figma") [9].
30. The report's §11 sync step speaks to the designer ("Figma'yı güncelledim, CSS'i yenile") instead of printing a
    command recipe; every command the report and the docs print is parsed by its script's argparse in a test [10, 14].
31. The skill description was rewritten to about 860 characters with compound Turkish triggers only (no bare
    "MSAY", "token" or "yeni proje"); step 0 preflight runs only for build, sync or refresh requests. The trigger
    eval set (`docs/trigger-eval.json`, 10 should-trigger and 10 should-not queries) is ready for skill-creator's
    `run_loop`, but has not been run: this build works offline [11].
32. Consecutive small parts of different groups now share one chunk while it stays under 30,000 characters (for
    example `05-responsive-2-component.js`; effect and grid styles share the `fx-styles.js` template), so fewer
    calls carry the build. Every chunk checks a hash of its own data before it writes (`TRANSCRIPTION_MISMATCH`), so
    a copy that lost a character writes nothing. `cw_figma.py status` shows which chunks have returned, for resuming
    after a lost context [12].
33. Every Turkish template the model copies uses the formal "siz"; a test rejects -mısın/-misin/-musun/-müsün endings
    in SKILL.md, the references and the scripts [13].
34. The preview and the report speak Turkish without JSON or internal jargon: defaults as sentences, "ajans
    varsayılanı" instead of the anchor, "basit dönüşüm", "ikincil vurgu rengi", sections renumbered after empty ones
    are dropped, the uppercase Display and Overline roles stated, and the large-text threshold explained in one plain
    sentence [15, 19].
35. The report opens with "Sizden beklenenler", the one list of what the designer must decide; internal notes moved into
    the defaults section [16].
36. A focus ring that fails on one surface is offered the two-tone ring (an inner paper-coloured ring, built with the
    components) or the placement rule, and "change the colour" only when a palette colour passes. No
    `focus/ring-inverse` token was added: it would change the D12 Theme set, which is the owner's call [17].
37. Questions are packed into question-tool calls of up to four, whatever their round, and the first call offers
    "Kalan her şeyde önerilerinizle ilerleyin", which switches to pre-approved mode [18].
38. Display and Overline stay uppercase in every project (D7); there is no override. The preview says so, and the
    interview has the answer for a designer who asks [19].
39. The primary action colour follows the identity document first, then the prompt, then the tone; the Kavruk example
    answers now match the Kavruk PDF the eval uses [20].
40. Colour `name` is the name as the identity document writes it (often Turkish) and is what the Turkish preview shows;
    an optional `nameEn` is used in Figma descriptions (D2). This revises deviation 14; the Kavruk example answers use
    both (deviation 15) [21].
41. claude.ai: a PDF the Read tool cannot open is read with the view tool, `pypdf` or `pdftotext`; `skillNames` is given
    in both forms (`figma-use`, `figma:figma-use`). Two evals were added: `question-tool-round-one` (AskUserQuestion)
    and `claude-ai-upload-paths` (`get_figma_skill`, `/mnt/user-data`; it needs a writable `/mnt`) [22].
42. Long references got a contents list, and `house-rules.md` a one-page summary that SKILL.md now asks for instead of
    the full file. §12 (D1–D31) stays in `house-rules.md`, because the blueprint (§4) places the agency defaults there
    and the skill cites D-numbers at run time; §13 stays too, marked as maintainer material [23].
43. Without a font file the stand-in character comes from the tone (`typography.md` §6, rule 5), or the designer is
    asked in one line what the font resembles; a colour given as a word is snapped to the nearest Tailwind v4 colour
    and confirmed (`color.md`), so two designers get the same result [24].
44. The version stays in four fields (plugin.json, marketplace.json metadata and plugin entry, `cw_common.VERSION`);
    the README names all four and a test checks that they agree [25].

From iteration 2 (the self-review of the first evaluation round; its item is in brackets, as priority.number):

45. D1 covers the three `---` dividers: the canvas is `#111111` on all 16 house pages. A probe in Figma on 2026-12-05
    (scratch file `msay-test-divider-probe`) showed that the Plugin API takes a background on a divider and that
    Figma keeps it. It held for a page named `---` after `createPage()`, for one made with `createPageDivider()`, with
    the background written before the name, after it, and in a later call; a later read still returned it, and the
    page stayed a divider. So `pages.js` colours every house page and counts the `dividers`, the verify chunk reads
    the canvas of every page (the divider flag is gone; `compare` refuses lines that still carry it), `compare` fails
    on a house divider without the canvas, and `pages.json`, `house-rules.md`, `figma-build.md`, the hand-off
    template, the preview and the report all say "all 16, the 3 dividers included". The other option, to leave the
    dividers at Figma's default and say so everywhere, was dropped: it keeps an exception to D1 in every text and
    leaves three canvases that no check reads. A file built before this change fails `compare` on its three dividers
    until `01-pages.js` runs again (it recolours them and creates nothing). In an existing file a `---` that already
    sits where a house divider belongs counts as that house divider, as before, and now gets the canvas; any other
    `---` of the designer's is not touched. This extends deviation 27 [P1.1].
46. A value written without the designer deciding it is recorded in `answers.json`, in a new top-level `assumptions`
    list of `{path, value, reason}` (the reason is a Turkish sentence, shown as written). `validate_answers` refuses
    an entry whose path is not written in the file, whose value differs from the stored one, the same entry twice,
    an internal code in the reason, and `confirmed: true` on a colour that is listed. The preview and the report show
    three groups that never overlap: the designer's answers, the assumptions with their reasons, and the agency
    defaults (fields left out). Section 8 of the report and the last section of the preview are now "Varsayımlar ve
    varsayılanlar"; the sentence "Her alan tasarımcının cevabından geldi" is gone, and the report's open items name
    the number of assumptions before anything else the designer has to do. A layout rule in `contrast.accepted` that
    is also listed reads "Ön onayınızla kabul edilen yerleşim kuralı" and "ön onayınızla kabul edildi", never
    "onayladınız".
    `cw_figma.py probe-read` adds the entry when it picks a stand-in itself, and `cw_type.py apply-probe` drops an
    assumed stand-in with its entry once the family is in Figma. New example and fixture: `kavruk-preapproved.json`
    [P1.2].
47. A stand-in font is labelled by where it came from. `standInChoice` is `designer` (named in the answers),
    `assumption` (in the answers and listed under `assumptions`) or `proposed` (cw_type's closest Google Fonts family
    for the character). The fallback label "tasarımcının seçimi" and the advice to change the `font-family/…`
    variable by hand are gone: the note gives the path SKILL.md prescribes (tell Claude; the fonts are probed again
    and the foundation is updated) [P1.3].
48. `layout.pageMargin` is no agency default: the density sets the page margins (Yoğun 24 / 24 / 16, Dengeli
    48 / 32 / 16, Ferah 120 / 40 / 20). `DEFAULT_ANSWERS` holds `layout.referenceWidths` only.
    `cw_model.effective_answers` records the margin that `cw_layout.parameters` really used as the default
    `layout.pageMargin` with the source `density:<density>`, shown as "yoğunluğa göre (Ferah)" in the preview and in
    section 8.2 of the report; it records nothing when an answer or an override on `Responsive:grid/margin` set the
    margin. `validate_answers` refuses a `layout.pageMargin` of 48 / 32 / 16: in iteration 1 that triple was written
    as "the default" next to an airy density, and the preview then gave 120 / 40 / 20 in one place and 48 / 32 / 16 in
    another. `cw_layout.parameters` still reads the triple as "not answered", so a file that never went through
    validation cannot produce two margins either. A designer who wants exactly 48 / 32 / 16 with another density gets
    it with overrides on `Responsive:grid/margin`, one per mode. The other option, to keep the triple valid and treat
    it as an answer, was dropped: an answer nobody gave would silently beat the density. The defaults tables of the
    preview and the report also drop every field whose value is empty (file key, plan key, overrides, a mono font
    nobody named): `cw_report.shown_defaults`; the sidecar keeps every record. BLUEPRINT 4.1 still shows `pageMargin`
    in its example answers: read it as a margin the designer brought [P2.4].
49. The open questions form one queue. The identity follow-ups of interview.md §6 that apply come first, in the
    order of its table (Renk rolleri, Marka payı, Ekran rengi, Renk eşleme), then §7, §8.1 and §8.2; answered
    questions are dropped and the rest is packed into question-tool calls of up to four, whatever section a question
    comes from. "Renk rolleri" is asked only when the skill proposed a role: when the designer gave every role, or
    the only colour is one typed HEX (the brand colour, `confirmed: true`), it is skipped. The proceed option is the
    last option of the first question of the first call, whichever question that is. Without a question tool the
    same queue is one numbered message. The other option, a call of its own for the follow-ups, was dropped: it costs
    a round and separates the colours from the tone they inform [P2.5].
50. The tone options are ranked by the evidence: the recommended tone, the second tone the designer named, the tone
    signals of the reference sites in the order of the sites, the cue table of the prompt, then the rest in table
    order. A tone the evidence supports is never left behind "Diğer". The review's other proposal, to move the
    proceed option to the question with the fewest options, was not taken: the proceed option stays on the first
    question (deviation 49) [P2.6].
51. A print-only colour has no screen value. Its `hex` stays `null`, and `validate_answers` refuses a hex on a
    colour with the role `print-only` that comes from CMYK or Pantone (a print-only colour the document gives in HEX
    or RGB keeps its value). The naive conversion is computed from `original` for one place only, the report's open
    item about that colour, and is marked "yaklaşık" there (`cw_report.approximate_hex`, `print_only_line`); the
    tables, the preview, the primitives and the CSS never carry it. `confirmed` stays `false` for a role nobody
    confirmed. In iteration 1 the same PDF gave `null` in one run and #45B80B with `confirmed: true` in another
    [P2.7].
52. Turkish uppercase has one sentence, `cw_common.UPPERCASE_NOTE_TR`, printed wherever the uppercase rule is stated
    to the designer: the preview, section 5 of the report, the hand-off, the templates and answers of interview.md
    and typography.md. The CSS header carries `UPPERCASE_NOTE_CSS` (English, ASCII) when `codegen.uppercaseLangNote`
    is true and a text style is uppercase; `house_codegen` sets the flag, Client-01's own codegen block does not have
    it, so its CSS stays byte-identical (a T2 known difference). The sentence differs from the review's draft in one
    point: it names what goes wrong ("istanbul" becomes "ISTANBUL"). That Figma's Upper case turns i into I is taken
    from the review; it was not probed in Figma in this round [P2.8].
53. Reply first, then read. Before the first fetch the designer gets "Referans sitelerinize bakıyorum; birkaç dakika
    sürebilir.". The budget per site is one fetch of the page and at most one more request for its main stylesheet:
    no retry, no second page, no other service. A site that could not be read gives its signals from what is known
    about it, recorded as an assumption with that reason. In iteration 1 the first question took 11 minutes [P2.9].
54. Turkish text carries no internal code. The preview, sections 1 to 11 of the report, the hand-off and every
    Turkish string of the scripts are free of decision numbers (D7), owner-decision numbers (UD-3) and check ids
    (K-01, T-C13); a check is named by its Turkish title (`cw_report.TR_CHECK`), and English module text that has no
    Turkish version passes through `cw_common.strip_internal_codes`. `cw_common.internal_codes` is the detector (it
    leaves hex colours such as #D25A1E and token names alone). The numbers live in the English Figma descriptions,
    as before, and in a new appendix of the report, "Ek: Kural ve kontrol kodları": D1 to D31 with a Turkish line
    each, and every check with its id, title, result and first finding (the tool's English output). The report keeps
    its 11 numbered sections. A step number of SKILL.md ("5. adımdaki") and a script command ("probe-js") count as
    internal too and are gone from the warnings [P3.10].
55. The hand-off is a file, `handoff.md`, written by `cw_report.py` next to the report and from the same data
    (`--handoff F`, `--no-handoff`). At most 25 lines of text (`HANDOFF_MAX_LINES`): what was built, the decisions,
    the assumptions (a line per group, every entry named, the reasons in section 8.1), at most three open items (the
    heading gives the total of section 10), the files. The placement rules moved to a new last subsection of section
    4 of the report ("Yerleşim kuralları"), the class names are in section 7, and the message points there. The
    title says "hazır" only for a model Figma confirmed with no failing check. Generated, not written from a
    template, because the hand-offs of iteration 1 ran to 4.8–6.3K characters and disagreed with their own reports;
    the offline runs of iteration 2 give 25 lines and 2.6K characters for Kavruk, 19 lines and 1.8K for Paralel. The
    skill adds only what the file cannot know: the Figma link of a new file, the pages kept in an existing file, the
    download paths in claude.ai [P3.11].
56. "ev kuralı", "ev sabiti" and the other "ev …" wordings are "ajans …" everywhere in `cw_model.py` and
    `cw_report.py`: a calque of "house rule" that matched nothing else in the skill [P3.12].
57. Found while reading the outputs of iteration 2 as the designer would, and fixed with the items above:
    the preview's contrast line adds up in every mode (passed + exempt + below the threshold = pairs; the pairs that
    pass as large text only are named inside "below", where they were counted a second time before:
    `cw_model.contrast_line`), and an uncovered pair is named in Turkish; the placement table has one row per token,
    surface and rule, with the modes side by side (a rule recorded once per mode was listed twice); the target-size
    warning gives the token's own value and the size it shrinks to ("control/height/sm (24px) 18px'e iner"), where
    "(18px)" alone read as a second value for the control height (the default itself, no floor for target sizes,
    stays with the owner: decision D of the self-review); the defaults tables give two stored words in plain terms
    ("Body rolüyle aynı (Kavruk Sans)" for an overline role of `body`, "hareket (motion)" for `motion`:
    `cw_report.default_value`); an open item too long for section 1 or for the hand-off is cut at a word, never
    inside one; four strings that spoke about the designer ("tasarımcı onaylamalı") address the designer as "siz";
    the two intros lost their "tarafından". What still reads as tool text: the "Ne yapmalı" lines of a failing check
    name the scripts that fix it, and the preview's intro names `cw_model.py`.
58. Review of iteration 2. In a file that holds no house page yet, every `---` is the designer's: `pages.js` takes
    an existing `---` as a house divider only when at least one house page was found by name, and `compare` follows
    the same rule. Before, such a file had its own dividers taken as the three house dividers and recoloured, and
    the house pages were inserted between the designer's pages; that broke ground rule 3 and the sentence "any other
    `---` of the designer's stays as it is". Now the 16 house pages are created as one block at the start and the
    designer's pages follow, untouched, whatever canvas their dividers have. A `---` between house pages (a file an
    earlier version built, or a `---` next to a house page) is still the house divider, as deviation 45 says. Not
    changed: with only some house pages in the file, the first `---` between two of them is taken even when the
    designer made it; the file then already follows the house structure, and the divider sits where one belongs.
59. Review of iteration 2. A placement rule that still waits for the designer's yes is the one open item that needs
    an answer, so the hand-off shows it first among its three open items and counts it in the contrast clause
    ("…her biri bir yerleşim kuralına bağlı, 1 kural onayınızı bekliyor"); before, it could fall behind the cap while
    the clause read as if every rule were settled. The item itself speaks to the designer: the words "onaylarsanız
    answers.json contrast.accepted listesine … eklenir" are gone from the preview, the report and the hand-off, and
    the key to record is on the `confirm:` line of `cw_model.py`'s summary, which only the model reads.
60. Review of iteration 2, smaller points. The reason of an assumption is refused for any internal code
    (`cw_common.internal_codes`), not only for a D-number, as the schema says. The preview's line about the checks
    no longer prints "0 atlandı (Figma ya da CSS gerektirenler kurulumdan sonra çalışır)": nothing was skipped, so it
    says in words that the comparison with Figma and the CSS check follow the build. The report names a file by its
    place in the output folder (`tokens/<slug>-theme.css`), never by its absolute path: the appendix printed the
    designer's home folder in a document that goes to the developer. `interview.md` sections 7 and 8 no longer
    describe their questions as calls of their own ("one call", "two calls", "Call 2a"), which contradicted the one
    queue of deviation 49; D17 in the decision table no longer says that swapping a font is one variable change
    (deviation 47 made the probe the only way back).
61. Review of iteration 2. A collection of the designer's under a house name is never built over. The documents
    offered "Üzerine mi kurayım" while `vars.js` stopped with `MODES`; now every document says what the code does:
    the collection is named with its modes, and the designer renames or removes it or names another file. Two gaps
    in the code were closed with it. A collection with a house name, Figma's default mode and the designer's own
    variables passed the modes check, had its mode renamed and received the house variables: the new pre-check
    `FOREIGN_COLLECTION` stops the first part of a collection that holds variables and none of that part's house
    names (an earlier build always holds them; an empty collection is still used). A type clash could not be asked
    at step 0, because the probe returned no types: `probe --model` sends the house names and types (about 9K
    characters for Client-01) and returns the clashes and the house-named count per collection, and SKILL.md runs it
    in step 5 before the first chunk.
62. Review of iteration 2, the coordinator's smaller points. The kept line also covers the designer's collections,
    variables and styles (true by construction: the chunks update by house name and never delete). The proceed
    phrase is recognised in both registers; what the skill writes is formal. The hand-off's print-only item has no
    conversion, so deviation 51's "one place only" holds. An explicit statement in the identity document is an
    answer with its source, shown in the preview message; a vague one ranks the options; in pre-approved mode it is
    an assumption with the document as its reason. The source lives in the preview message only: `answers.json` has
    no field for it. The 25-line cap counts `handoff.md`, not the three lines the chat message may add.
63. Review of iteration 2. The file's name is never read from Figma: through the connector the document root is
    named "Document". `probe.js` returns the key only, `probe-read` compares it with `project.figma.fileKey` (a
    problem when they differ), and `apply_defaults` derives "<name> — Foundations" for a new file only; an existing
    file shows the name the designer or the link gave, or "var olan dosya (adı kaydedilmedi)" in the report.

## T2 known differences

T2 (`tests/test_t2_client01.py`, BLUEPRINT 6) derives Client-01 from `tests/fixtures/client01/answers.json` with
`cw_model.py` and compares the result with the Client-01 model fixture. Names, types, scopes, WEB syntax, values and
aliases are equal. Every remaining difference is listed below with the decision behind it; the test fails on any other
difference and on any row that no longer occurs. `python3 tests/test_t2_client01.py` prints the diff table
(`--verbose` shows both values).

How the comparison reads the two models: text-style fields the Client-01 dumps omit count as Figma's defaults, as
`cw_figma.canon_text` reads them, and Figma ids count only as present or absent. With Client-01's own type context
(`cw_type.CLIENT01_CONTEXT`) the D9, P-12 and D30 rows disappear, so they are house policy, not derivation errors
(`T2-client01-context`). The derived model with Client-01's `codegen.json` produces `expected.css` minus the 17 lines of the D13
tokens, plus `--icon-stroke-width: 1.5px` (`T2-css`).

| Area | Item | Difference | Decision | Reason |
|---|---|---|---|---|
| variable | `Responsive:layout/header-height` | only in Client-01 | D13 | An Client-01 project component; the generic Component core has no header height; the skill builds no header |
| variable | `Component:tag/height` | only in Client-01 | D13 | An Client-01 project component; the generic Component core has no tag |
| variable | `Component:tag/padding-x` | only in Client-01 | D13 | An Client-01 project component; the generic Component core has no tag |
| variable | `Component:tag/gap` | only in Client-01 | D13 | An Client-01 project component; the generic Component core has no tag |
| variable | `Component:indicator/size/sm` | only in Client-01 | D13 | An Client-01 project component; the generic Component core has no indicator |
| variable | `Component:indicator/size/md` | only in Client-01 | D13 | An Client-01 project component; the generic Component core has no indicator |
| variable | `Component:hotspot/size` | only in Client-01 | D13 | An Client-01 project component; the generic Component core has no hotspot |
| variable | `Component:hotspot/halo` | only in Client-01 | D13 | An Client-01 project component; the generic Component core has no hotspot |
| gridStyle | `Grid/Desktop 12` | only in Client-01 | D6 | Only the bound Grid/Responsive; static copies drift (UD-7 A) |
| gridStyle | `Grid/Tablet 8` | only in Client-01 | D6 | Only the bound Grid/Responsive; static copies drift (UD-7 A) |
| gridStyle | `Grid/Mobile 4` | only in Client-01 | D6 | Only the bound Grid/Responsive; static copies drift (UD-7 A) |
| gridStyle | `Grid/Responsive` | `layoutGrids[0].boundColor` | D27 | Records the primitive the grid tint copies (color/orange/500 at 10%); Figma cannot bind a grid colour, so it is never written to Figma |
| order | `Responsive` | order | D31 | Client-01 added scale/reference-height, scale/safe-height and font-family/mono later, after other groups; the house order keeps each group together (FIG-L1, K-14) |
| order | `Component` | order | D31 | Client-01 added focus-ring/radius and the link underline tokens later; the house order keeps each group together (FIG-L1, K-14) |
| variable | `Primitives:border-width/1-5` | only derived | D14 | The 1.5px icon stroke gets a primitive; Figma refuses the dot of border-width/1.5 |
| variable | `Component:icon/stroke-width` | only derived | D14 | The icon library's stroke width becomes a token; Client-01's raw 1.5px stroke had none |
| variable | `Theme:text/brand` | description | D26 | A large-only rule names the surfaces it applies to and the surface where any size passes |
| variable | `Theme:focus/ring` | description | D25 | Option A of UD-3: no focusable content on surface/brand, stated in the description |
| variable | `Theme:selection/bg` | description | D25 | Option A of UD-4: brand sections use selection:bg-inverse selection:text-inverse |
| variable | `Theme:action/ghost/bg-hover` | description | D25 | Option A of UD-5: ghost buttons sit on page, subtle or raised surfaces, not muted |
| variable | `Responsive:scale/unit` | description | D19 | The scaling formula is quoted from the theme CSS, not from board 07: there are no boards |
| variable | `Responsive:scale/reference-width` | description | D19 | The scaling formula is quoted from the theme CSS, not from board 07: there are no boards |
| variable | `Responsive:scale/min-width` | description | D19 | The scaling formula is quoted from the theme CSS, not from board 07: there are no boards |
| variable | `Responsive:scale/max-width` | description | D19 | The scaling formula is quoted from the theme CSS, not from board 07: there are no boards |
| variable | `Component:focus-ring/offset` | description | D19 | The board 06 sample and UI-kit sentence is dropped: there are no boards |
| variable | `Component:control/height/sm` | description | D13 | The hotspot label is an Client-01 component |
| variable | `Component:media/radius` | description | D13 | Generic media frames (images, video, embeds) instead of Client-01's 3D stage frames |
| variable | `Component:icon/size/md` | description | D14 | Names the icon library and its 24px grid |
| variable | `Primitives:font-family/sans` | description | D9 | Google Sans Flex has an opsz axis that Figma does not expose, so code sets font-optical-sizing: none |
| variable | `Responsive:font-family/overline` | description | P-12 | Client-01's project words (the project mark, index numbers) are dropped |
| variable | `Responsive:font-size/body/sm` | description | D30 | The house small-text floor: every size below 16px is floored at 11px in code |
| variable | `Responsive:font-size/label/md` | description | D30 | The house small-text floor: every size below 16px is floored at 11px in code |
| variable | `Responsive:font-size/overline/md` | description | D30 | The house small-text floor: every size below 16px is floored at 11px in code |
| variable | `Responsive:font-size/mono/md` | description | D30 | The house small-text floor: every size below 16px is floored at 11px in code |
| textStyle | `Body/SM` | description | D30 | The house small-text floor: every size below 16px is floored at 11px in code |
| textStyle | `Label/MD` | description | D30 | The house small-text floor: every size below 16px is floored at 11px in code |
| textStyle | `Overline/MD` | description | D30 | The house small-text floor: every size below 16px is floored at 11px in code; P-12 drops the project words |
| textStyle | `Mono/MD` | description | D30 | The house small-text floor: every size below 16px is floored at 11px in code |
| model | `source` | value | D18 | A derived model is a spec until Figma confirms it; cw_figma compare writes figma-verified |
| model | `meta` | value | BLUEPRINT 3.2 | Provenance: the fixture records its conversion from the Client-01 dumps, the derived model its answers, defaults and contrast target |
| model | `fonts[0].axes` | only derived | D9 | The type module records Google Sans Flex's variable axes (opsz is not in Figma); the fixture has no axes |
| model | `codegen.smallTextFloor.belowPx` | only derived | D30 | New projects floor every size below 16px ({belowPx: 16, floorPx: 11}) |
| model | `codegen.smallTextFloor.sizePx` | only in Client-01 | D30 | Client-01 keeps its own floor ({sizePx: 12, floorPx: 11}); the fixture records it |
| model | `codegen.base.fontOpticalSizing` | value | D9 | Font-optical-sizing: none for a family with opsz |
| model | `codegen.docs` | only in Client-01 | D19 | No documentation boards, so no board names |
| model | `codegen.darkMode` | only derived | D15 | Dark mode is asked per project; null records the answer no |
| model | `codegen.uppercaseLangNote` | only derived | D7 | New projects say in the CSS header that Turkish uppercase needs `lang="tr"`; Client-01's own codegen block has no such key, so its CSS stays byte-identical |
| model | `ids` | only in Client-01 | D18 | The fixture carries the Figma ids of the live file; a derived model has none until cw_figma compare |

## The owner's decisions of 2026-12-07

Made in the first real project (smagdala); the CHANGELOG lists the code that follows them.

1. **Default font.** A skipped font answer takes Google Sans Flex alone, for every role.
2. **No monospace family unless asked.** The skill never adds or proposes one. A project without one has no mono
   role: five roles, 19 styles, no mono token and no mono utility. The role, its six tokens and its two styles exist
   only when the designer names a monospace family.
3. **Sans options.** Google Sans Flex first, with Inter Tight and Urbanist among the options.
4. **Leftovers.** What an earlier build of the foundation left in Figma is removed only by `prune`, by name and with
   the designer's yes. The designer's own items are never removed.

## The owner's decision of 2026-12-08

Made in the smagdala project, when a 10px Overline/SM met the 11px floor.

1. **The small-text floor can come down to 10px.** The house floor stays 11px. A project lowers it only when the
   designer asks for a smaller text size, with `layout.smallTextFloor` in `answers.json` (10, 10.5 or 11). Below 10
   is refused. A size under the floor without that answer fails the checks with a message that names both ways out.
