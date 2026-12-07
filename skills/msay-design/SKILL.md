---
name: msay-design
description: Builds an MSAY design-system foundation in Figma. Interviews the designer in Turkish (fonts, identity guide, reference sites, direction, icon library, dark mode), derives a web palette from the brand colours, builds four variable collections, text, effect and grid styles and the 16 agency pages, verifies them, and writes a Tailwind v4 theme and a Turkish report. Use it when someone sets up a new project's design system or Figma variables, turns a corporate identity guide into a web colour palette, or wants the Tailwind CSS refreshed after editing the Figma variables. Turkish triggers include MSAY tasarım sistemi, yeni projeye tasarım sistemi kur, tasarım sistemi temeli, Figma değişkenleri kur, kurumsal kimlikten renk paleti, Figma'yı güncelledim CSS'i yenile, token'ları Tailwind'e aktar. Never builds components, headers, footers or screens.
---

# msay-design

Build a project's design-system foundation in Figma so that it looks as if the same hand made every MSAY file:
the same architecture, names, scopes, code syntax, description wording, rem rules, scaling, contrast checks and page
structure. Only the project's values change: fonts, brand colours, weights, shape, density, icon library, dark mode.

**Builds:** variables in four collections (Primitives, Theme, Responsive, Component), text styles, effect styles, one
grid style, the agency's 16 named pages, then a Tailwind CSS v4 theme file and a Turkish foundation report.

**Never builds:** components (buttons and so on), header, footer, screens or documentation boards.

## Ground rules

Each rule has a reason; keep the reason in mind when a case is not covered here.

1. **Turkish to the designer, English in Figma.** Every message the designer reads is Turkish (formal "siz", correct
   characters ç ğ ı İ ö ş ü), including progress notes and errors. Everything written into Figma (names, descriptions)
   is English with British spelling (colour, centre). Token names, file paths and CSS stay as they are. Turkish text
   carries no internal code (D7, UD-3, K-01): name the rule in words ("ajans kuralı"); the codes stay in the English
   Figma descriptions and in the report's appendix. *Why:* MSAY designers work in Turkish, while Figma names and
   descriptions feed code and the developer hand-off and must read the same in every file (D2).
2. **Foundations only.** Never draw components, buttons, a header, a footer, screens or documentation boards, not even
   as a sample. *Why:* the agency decided that button structures, header and footer are the designer's call in each
   project; anything extra becomes cleanup and drifts from the system.
3. **Touch only the Figma file the designer chose:** the new file you create for this project, or the one existing file
   they linked. Never write to any other file; never rename or delete the designer's own pages, collections, modes,
   variables or styles, and never build over a collection of theirs that carries a house name (step 0, item 4).
   *Why:* agency files are shared, and the build chunks update by name, which is safe only inside the intended file.
4. **Figma calls in order, one at a time.** Call `create_session` with the file key before any file tool (`use_figma`,
   `get_metadata`, `get_screenshot`) and reuse its session id. Never run two `use_figma` calls in parallel; wait for
   each result before the next. *Why:* the chunks depend on each other (Theme aliases Primitives, styles bind
   variables), the Plugin API cannot reorder variables so creation order becomes the panel order, and parallel writes
   race.
5. **Load the Figma skills first.** Before the first `use_figma`, load `figma-use` and `figma-generate-library` if they
   are available; before `create_new_file`, load `figma-create-new-file`. Without the Figma plugin (claude.ai), fetch
   them with the Figma connector's `get_figma_skill` tool. *Why:* they carry the Plugin API rules the chunks assume and
   the recovery steps when a call fails.
6. **Never invent identity.** Brand colours and fonts come from the designer or the identity document; if they are
   missing, ask. The one exception is a pre-approved run without fonts (below). Never copy values from
   `assets/example-answers/` or `tests/`: they show the format only. *Why:* a foundation built on guessed colours
   looks finished and gets used.
7. **Scripts do the maths.** Derivation, naming, rem values, contrast, chunks, verification and CSS come from
   `scripts/`. Never hand-edit `model.json`, a chunk or the CSS; change `answers.json` (or its `overrides`) and re-run.
   *Why:* the scripts implement the house rules exactly; hand edits break the round-trip check.
8. **CSS only after Figma confirms it (D18).** `cw_tailwind.py` runs only on the verified `figma-model.json` (step 6).
9. **Ask instead of inventing a value.** Spacing stays on the 15-step scale (0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56,
   64, 80, 120, 160; never 2 or 6). If a request does not fit, explain the scale and offer the nearest steps (D5).

## Before you start

### Resolve the skill folder

Every path here is relative to the folder that holds this SKILL.md. Find its absolute path first:

- **Claude Code** prints it when the skill loads ("Base directory for this skill"). As a plugin it sits under
  `~/.claude/plugins/cache/msay/msay-design/<version>/skills/msay-design`; as a personal skill under
  `~/.claude/skills/msay-design`.
- **claude.ai and Claude Desktop:** under `/mnt/skills/`, usually `/mnt/skills/user/msay-design`.
- **Otherwise:** `find ~/.claude /mnt/skills -name SKILL.md -path '*msay-design*' -not -path '*/evals/*' 2>/dev/null`

Below, `$SKILL` is that absolute path and `$OUT` the output folder. Shell variables do not survive between tool calls:
write both paths out in full in every command, or set them at the start of the same command.

### Output folder (`$OUT`)

- **Claude Code:** `design-system/<slug>/` inside the current working directory (the designer's project), absolute.
- **claude.ai / Claude Desktop** (a sandbox with `/mnt/user-data`): `/mnt/user-data/outputs/<slug>/`, so the designer
  can download the files.

The slug is the project name in lower-case ASCII letters and digits, Turkish letters transliterated (`Client-01` →
`client01`, `Kavruk Kahve` → `kavrukkahve`). Create the folder with `mkdir -p` once the name is known. It will hold
`answers.json`, `model.json`, `preview.md`, `build/`, `figma-model.json`, `tokens/<slug>-theme.css` with its
`.meta.json`, and `FOUNDATION-REPORT.md`. If it already holds an `answers.json`, ask whether to continue that project or
start over.

### References: read each when its step comes

| File | Read it |
|---|---|
| `references/house-rules.md` | First, before step 3: its one-page summary at the top; a numbered section when a step needs it, §12 for a D-number |
| `references/interview.md` | Before step 1: exact Turkish wording, skip logic, reference-site signals, message formats, answer mapping |
| `references/color.md` | Step 2 (identity colours, screen values, roles) and whenever a contrast check fails |
| `references/typography.md` | Fonts, font files, stand-ins, weights, the type scale |
| `references/layout.md` | Shape, density, icon library, rem and scaling questions |
| `references/figma-build.md` | Before step 5: chunk order, idempotency, Plugin API rules, failure recovery |
| `references/checks.md` | When any check fails: what it verifies and how to fix it |
| `references/tailwind.md` | Step 7 and any developer question about the CSS |
| `assets/example-answers/*.json` | When writing `answers.json`: complete examples of the format |

Every script has `--help`. If a flag in this file disagrees with a script's `--help`, follow `--help`.

### Asking questions

- **With a question tool** (AskUserQuestion in Claude Code): at most 4 questions per call, 2–4 options each, a header of
  at most 12 characters. It adds "Other" by itself, so the designer can always type an answer. Put the recommended
  option first and end its label with "(Önerilen)".
- **Without one** (claude.ai, Claude Desktop chat): put every open question of the queue (step 1, item 7) into one
  numbered chat message (`interview.md` §9) and wait for the reply.

### Two ways of working

- **Interactive (default).** Ask what is missing, confirm colour roles, show the preview and wait for approval.
- **Pre-approved.** The designer says something like "soru sorma", "sormadan ilerle", "önerilerinle ilerle",
  "önerilenlerle ilerle" or "önizlemeyi onaylıyorum", in either register ("sormadan ilerleyin" and "önerilerinizle
  ilerleyin" count the same). Then take the recommended option at every decision point below and record it as an
  assumption (next paragraph). Still stop and ask when: no brand colour is given; nothing names the project; only a
  Starter plan is available; a contrast failure has no passing alternative; an existing file holds a collection or
  a variable of the designer's under a house name. If no font is given, use the house default family (Google Sans
  Flex for every role, no monospace family) and list it as the first assumption.

**Assumptions are recorded, never remembered.** In both modes, every value you write into `answers.json` without the
designer deciding it goes there twice: at its field, and in the top-level `assumptions` list as
`{"path": "density", "value": "airy", "reason": "Kılavuz bol beyaz alan istiyor."}` (`interview.md` §12). That
covers a recommended option taken without asking, a colour role proposed from the identity document, a stand-in
font, a placement rule accepted under pre-approval and a signal for a site you could not read.
- The preview, the report and the hand-off are written from this list. A value that is in the file but not in the
  list is shown as the designer's own answer, so a missing entry makes those texts false.
- A colour's `confirmed` is `true` only when the designer confirmed the role and the screen value, or gave both. A
  proposed role stays `false`, in pre-approved mode too.
- When the designer decides a value later, change the field and remove its entry. A field nobody decided is left
  out: it is listed as an agency default by itself.

### Decision points

| Decision | Recommended option | Ask (interactive mode) |
|---|---|---|
| Figma plan | The agency organisation | Several paid plans fit; only a Starter plan exists (stop, D29) |
| Target file | A new file in that plan | Round 0, unless the prompt says |
| Colour roles and screen values | Proposed from the document (D20) | Always confirm (interactive) |
| Font not available in Figma | Closest stand-in (D17, `typography.md`) | Always confirm (interactive) |
| Tone, shape, density, weight, neutral | Prompt, then reference-site signals, then the tone defaults, then Client-01 (`interview.md` §5) | Rounds 1–2 |
| Icons, dark mode, status colours, contrast target, action and link colour | As `interview.md` §8 | Round 2 |
| A failing contrast pair | The recommended fix (another step, a placement rule) | Always: it blocks the build (D11) |
| Brand-surface cases UD-3, UD-4, UD-5 | Option A (D25) | Only if option A fails for this palette |
| The preview | | Always, unless pre-approved |
| A collection or variable of the designer's under a house name | None: the designer renames or removes it, or names another file | Always, pre-approved too |

## Step 0: Preflight (read-only)

Run items 1–3 before your first reply when the request is to build, sync or refresh a foundation; they are quick and
change nothing. A question about the skill or the system needs no preflight: answer it.

1. **Python.** `python3 --version` (3.9 or newer), then `python3 "$SKILL/scripts/cw_common.py" selftest`; it prints
   `PASS …`.
2. **Figma connector.** Call `whoami`. If the tool is missing or fails, explain in Turkish how to connect Figma (Claude
   Code: the Figma plugin or the claude.ai Figma connector; claude.ai: Settings, Connectors, Figma).
3. **Plan (D29).** From the plans `whoami` lists, choose the agency organisation (the agency's paid plan), or the paid
   team the designer names; if several paid plans fit and none is named, ask. Never build in a Starter plan: Responsive
   needs three modes and a dark Theme two, which Starter does not allow. Say so in Turkish and ask for a paid plan.
4. **Target file.** Settle new or existing (round 0). Do not create a file yet: a new file is created in step 5, after
   approval. For an existing file:
   - Take the key from the URL (`figma.com/design/<fileKey>/…`; a branch URL uses the branch key).
   - Call `create_session`, then run one read-only `use_figma` inspection (`figma-build.md` §3). It returns the page
     names, the collections with their modes and variable counts, and the style counts (never the file's name: call
     the file what the designer calls it).
   - Tell the designer in Turkish what exists and what the build would add or update. A collection under a house
     name (Primitives, Theme, Responsive, Component) that is not an earlier build of this foundation is theirs: name
     it with its modes and stop until they have renamed or removed it, or named another file (`interview.md` §14).
     Never build over it or change it yourself, pre-approved or not. Step 5, item 6 looks again with the model.

If Python or the connector is missing, say so in the round-0 message and carry on with the interview: nothing is built
until both work.

## Step 1: Interview, in Turkish

Read `references/interview.md` first. It holds the exact wording.

1. **Collect what the prompt already answers** (skip logic, `interview.md` §4). Never ask it again. If an identity
   document is already attached, read it first (step 2): it may answer the colours, the fonts and the tone.
2. **Round 0, one numbered chat message**, for whatever is still missing:
   - the project name;
   - a new or an existing Figma file;
   - the corporate identity document (path or upload) or the brand colours;
   - the fonts per role (name or file);
   - 2–3 reference sites.

   Then wait. Build nothing and pick no colours or fonts before the answer arrives.
3. **Reference sites.** Reply first, then read: before the first fetch say "Referans sitelerinize bakıyorum; birkaç
   dakika sürebilir." Fetch each site (WebFetch or your web tool) and derive the six signals (`interview.md` §5):
   tone, corner, control, density, weight, neutral. They only pre-select options; they never become tokens.
   **Budget per site:** one fetch of the page and at most one more for its main stylesheet; no retries, no second
   page, no other service. If a site cannot be read within that, use only what you reliably know about it (recorded
   as an assumption), or skip it, and say so. Tell the designer in one or two lines what you saw (`interview.md` §5.5).
4. **Identity colours (step 2)** run here, when there is a document or there are colours to confirm.
5. **Fonts.**
   - Add a monospace family only when the designer asks for one; never propose it yourself. The connector sees
     uploaded and shared fonts, never one that is only installed: check the computer first (`interview.md` §13).
   - For uploaded font files run `python3 "$SKILL/scripts/cw_type.py" inspect --json "<font file or folder>"` with
     the absolute path. It prints the family, styles, weights, axes and a licence hint (D28), and `answersFamily`, a
     ready `fonts.families[]` entry for `answers.json`; its `file` is the path as you gave it (a relative path only
     works relative to `$OUT`).
   - The Plugin API cannot install fonts. For a family Figma may lack, tell the designer how to make it available
     (`interview.md` §13) and propose a stand-in (D17):
     `python3 "$SKILL/scripts/cw_type.py" standins --character <characterGuess>` lists the candidates. Without a font
     file, take the character from the tone (`typography.md` §6, rule 5), or ask in one line what the font resembles;
     never guess from the name alone.
   - No fonts at all and the designer wants options: offer the tone's three pairs from `typography.md` §6 ("Font
     pairs per tone"), the first as "(Önerilen)".
   - `availableInFigma` is provisional until the font probe (step 5, item 3) checks the target file. For an existing
     file the session from step 0 is already open, so probe early: right after round 0, run the probe with the family
     names and any stand-in candidates (`probe-js "<family>" …`), then run `apply-probe` once `answers.json` exists
     (item 8). Round 2 then asks only for the stand-ins that are really needed.
6. **Round 1** (question tool): tone, corners and controls, density, weight (`interview.md` §7). The tone options
   are ranked by the evidence: the recommended tone, then the tones the prompt and the reference signals support,
   then the rest.
7. **Round 2** (`interview.md` §8): icon library, dark mode, status colours, contrast target, primary action colour
   and link colour, plus the neutral tone and the font stand-in when they are open.

   The open questions form one queue (`interview.md` §2): the identity follow-ups of step 2 first (Renk rolleri,
   Marka payı, Ekran rengi, Renk eşleme), then round 1, then round 2. Ask only the questions still open, packed into
   question-tool calls of up to four each whatever their round: five open questions take two calls, not three, and
   a follow-up shares its call with round 1. Skip "Renk rolleri" when you proposed no role (one typed HEX is the
   brand colour, `confirmed: true`). Offer to go on with your recommendations twice, in the formal form: in the
   closing line of round 0, and as the last option ("Kalan her şeyde önerilerinizle ilerleyin") of the first question
   of the first call, whichever question that is; when the designer takes it, switch to pre-approved mode for the rest.
8. **Write `$OUT/answers.json`** (format `msay-answers/1`; field mapping in `interview.md` §12). Then validate it:

   ```
   python3 "$SKILL/scripts/cw_common.py" validate "$OUT/answers.json"
   ```

   Fix every error. Treat each warning as a question for the designer: an unconfirmed colour role, a CMYK-only screen
   colour, a missing stand-in. Pre-approved: do not ask; the role stays unconfirmed and is in `assumptions`.

## Step 2: Corporate identity extraction

1. **Read the document.** Use the Read tool for a PDF (pass `pages` for long files) and for images. Look for it at the
   path the designer gives or in the working folder; in claude.ai, uploads are in `/mnt/user-data/uploads/`. If the
   Read tool cannot open the PDF there, read it with the view tool, or with Python (`pypdf`) or `pdftotext` in the
   sandbox; look at the pages as images when the colour swatches matter.
2. **List every colour** with its print values (Pantone, CMYK) and its screen values (HEX, RGB).
3. **Choose the screen value (D20):**
   - The document's HEX or RGB comes first and is kept exactly.
   - A Pantone with no stated screen value gets a proposed approximation that the designer must confirm.
   - A CMYK-only colour that is used on screen is never converted silently. Show a naive conversion,
     R = 255 × (1 − C) × (1 − K) and the same for G and B, marked "yaklaşık". The report then tells the designer to
     get the official screen value from the brand owner.
   - A `print-only` colour gets no screen value: `hex` stays `null` and nothing is converted, shown or stored
     (`validate` refuses a converted hex). The report gives the naive conversion in its open items only, marked
     "yaklaşık".
   - Only colours given as words or picked from a site may be snapped to the nearest Tailwind v4 colour; offer it.
4. **Propose a role for each colour** from the document's usage notes: `brand` (exactly one), `accent` (optional),
   `paper` (the page colour), `ink` (text and dark surfaces), `print-only` (not used on screen).
5. **Take the typeface and tone notes** in the document as pre-filled answers.
6. **Confirm.** Show the confirmation table (`interview.md` §6) and confirm the roles, the brand share of a view
   (`accentShare`) and every approximate value; these follow-up questions head the question queue (step 1, item 7).
   `confirmed` is `true` only for a role the designer confirmed or gave. In `answers.json`, record the document
   under `brand.document` (path and pages). Give each colour its name as the document writes it (`name`: "Kavruk
   Turuncusu"); the Turkish preview and report show it. `nameEn` ("Kavruk Orange") is optional, for English text
   only: Figma descriptions never quote colour names.

## Step 3: Derive

Read the summary at the top of `references/house-rules.md` once per session before this step (its numbered sections
when you need the detail). Then run:

```
cd "$OUT" && python3 "$SKILL/scripts/cw_model.py" answers.json --out model.json --preview preview.md
```

It writes `model.json` (source `spec`), `preview.md` (Turkish) and `report-data.json` (the modules' report data, which
`cw_report.py` reads in step 7). When `build/font-probe.out.json` exists (step 5, item 3), it takes Figma's own style
names from it. Exit codes:
- **0:** ready for the preview. Read the `confirm:` lines too: each is a failing pair the model settles with a
  placement rule, and it still needs the designer's yes (D11). Interactive: ask in step 4. Pre-approved: add
  `"<token> on <surface>"` to `contrast.accepted` and the same string as an `assumptions` entry (path
  `contrast.accepted`), then run this step again. The `assumptions:` line must name every value you wrote unasked.
- **1:** written, but the designer must decide something first: a failing contrast pair with no rule, a rejected
  override or a failing check. Each is listed on stdout and under "Kararlar ve onaylar" in `preview.md`; take it to
  step 4.
- **2:** the answers do not validate or cannot be derived, or the script failed (a file it could not read or write,
  an internal error). Read the message, fix `answers.json` (never `model.json`) and run it again.

## Step 4: Preview and approval

1. **Show the preview.** Read `preview.md` and show the designer its summary in the `interview.md` §10 format:
   - the palette with the contrast results;
   - the type scale in px and rem for Desktop, Tablet and Mobile;
   - shape, density and the icon library;
   - the stand-in fonts;
   - the assumptions and the agency defaults, as two lists;
   - any failing check.
2. **Contrast failures (D11, D25, D26).** Each failing pair needs a decision before building: the recommended fix, or a
   documented exception the designer accepts. Ask only when a check fails. Explain in Turkish, with the ratio. When
   the designer accepts a placement rule, add it to `answers.json` as `contrast.accepted: ["<token> on <surface>"]`
   (no `assumptions` entry: it is their own yes) and re-run step 3, so the preview and the report show it as approved.
3. **Changes.** Put them into `answers.json`: change the answer, or add an entry to `overrides` for a token-level edit,
   for example `{"token": "Component:control/height/lg", "mode": null, "value": {"alias": "Primitives:spacing/56"},
   "note": "Taller primary buttons"}`. Re-run step 3 and show what changed.
4. **Approval.** Go on only when the designer approves ("onaylıyorum", "tamam", "devam").

**Pre-approved:** show a two- or three-line summary that says how many values were assumed, and go on. Stop only
for a contrast failure with no passing alternative.

## Step 5: Build in Figma

Read `references/figma-build.md` first.

1. **Create the file (new files only).** Load `figma-create-new-file`, then call `create_new_file` with the plan key
   from step 0 and the name from `project.figma.fileName` (for example "Kavruk — Foundations"). Write the returned key
   into `answers.json` (`project.figma.fileKey`, `planKey`).
2. **Open a session.** Call `create_session` with the file key and a short task description. Reuse the session id on
   every Figma call that follows.
3. **Font probe.** Skip it if it already ran in this file and the fonts have not changed since.

   ```
   cd "$OUT" && mkdir -p build && python3 "$SKILL/scripts/cw_type.py" probe-js --answers answers.json > build/font-probe.js
   ```

   Run `build/font-probe.js` as one read-only `use_figma` call and save the returned list as
   `build/font-probe.out.json`. Then:

   ```
   cd "$OUT" && python3 "$SKILL/scripts/cw_type.py" apply-probe answers.json build/font-probe.out.json
   ```

   It sets `availableInFigma` for every family it checked and prints what changed. A family that turned out to be
   missing needs a stand-in: ask (interactive), or take the closest one and write it as `standIn` with an
   `assumptions` entry at `fonts.families[<i>].standIn` (pre-approved).
   A near match ("check the spelling") means the family name is probably misspelt: confirm it with the designer.
4. **Re-derive** if items 1 or 3 changed `answers.json`: re-run step 3, so `model.json` carries the file key and the
   fonts Figma has. If the preview changed (a stand-in, a weight), tell the designer in one line before building.
5. **Generate the chunks:**

   ```
   cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" build model.json --out build/
   ```

   They are written as `build/NN-*.js` in run order: pages, primitives, theme, responsive, component, text styles,
   effect styles, grid style. A large group is split into numbered parts, and small neighbours share a chunk (for
   example the last Responsive part with Component, and the effect with the grid styles): about 7 chunks, under
   30,000 characters each.
6. **Run each chunk** in numeric order:
   - **In an existing file, look once more before the first chunk**, now with the model (`figma-build.md` §3): run
     `cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" probe answers.json --model model.json --out build/`, send
     `build/00-probe.js` (read-only), save its return as `build/00-probe.out.json`, then run `probe-read`. A
     `problem:` line names a collection or a variable of the designer's under a house name, or another file than
     the chosen one: stop and tell the designer (step 0, item 4). Nothing is built until it is gone.
   - Read the file and pass its full text unchanged as the code of one `use_figma` call (without the line numbers the
     Read tool shows). If a plain read of a large file is refused, read it with `offset` and `limit` in pieces and
     join them exactly. Never retype, shorten or summarise a chunk.
   - Send each chunk right after reading it, and never read a chunk again once it is sent: every copy costs context.
   - Each chunk checks a hash of its data before writing. `TRANSCRIPTION_MISMATCH` means the code you sent differs
     from the file; nothing was written. Read the file again and send it unchanged.
   - Wait for the result, check the returned counts, and save the return as `build/<chunk>.out.json` (for example
     `build/03-theme.out.json`).
   - Give the designer one short Turkish line per chunk ("Figma'ya kuruyorum (3/7): Theme, 56 değişken").
   - Never print a chunk in the chat and never edit one. Each chunk is idempotent: it updates by name and never deletes
     the designer's own items.
   - **After a lost or compacted context**, run `cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" status --out build/`:
     it lists the chunks with a saved return and names the next one. Continue from there.
7. **Errors** (`figma-build.md` §5).
   - A chunk that throws a pre-check error (`MISSING_FONTS`, `ORDER` …) wrote nothing. Fix the cause, then run the
     same chunk again. `MODES`, `FOREIGN_COLLECTION`, `DUPLICATE_COLLECTION` and `TYPE_CLASH` name something of the
     designer's under a house name: the designer fixes that, never you (step 0, item 4). A return with a non-empty
     `errors` list wrote everything else; fix the cause and run it again.
   - A `use_figma` tool error (timeout, connection) says whether it is safe to retry without reading the canvas
     (`safeToRetryWithoutCanvasRead`). If true, run the same chunk once more. If false, or the retry fails, run the
     verify chunks (step 6) to see the state, tell the designer in one line, then run the same chunk again: the
     chunks find items by name and never create duplicates.
   - `MODE_LIMIT` means the file's plan cannot hold the modes (D29). Explain it in Turkish and ask the designer to
     move the file to the agency organisation.

## Step 6: Verify against Figma

`use_figma` returns are cut at about 4 KB, and every chunk you send costs output tokens. The read-back therefore
compares hashes instead of dumping the file.

```
cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" verify model.json --out build/
```

Run each `build/verify-NN.js` with `use_figma`, one at a time. Write each result, exactly as returned, to
`build/verify-NN.out.json`. Then compare and check:

```
cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" compare model.json build/verify-*.out.json --out figma-model.json
cd "$OUT" && python3 "$SKILL/scripts/cw_check.py" model.json figma-model.json --answers answers.json
```

- **0 mismatches.** `compare` writes `figma-model.json` (`figma-verified`). Leftovers (`extra`): `figma-build.md` §7.
- **Mismatches, or missing or extra items** (`figma-build.md` §7). `compare` lists them in `verify-report.json` and
  writes the names to `dump-names.txt`:
  1. `cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" dump --names @dump-names.txt --model model.json --out build/`
     writes targeted dump chunks for just those items.
  2. Run them, save each return as `build/dump-NN.out.json`, find the cause, and re-run the build chunk that owns the
     item.
  3. Verify again.

  After two rounds that still fail, stop and report the remaining differences to the designer in Turkish.

## Step 7: Export

```
cd "$OUT" && python3 "$SKILL/scripts/cw_tailwind.py" figma-model.json
cd "$OUT" && python3 "$SKILL/scripts/cw_report.py" model.json figma-model.json
```

- **`cw_tailwind.py`** writes `tokens/<slug>-theme.css` and its `.meta.json` next to the model.
  - Exit 0: clean.
  - Exit 1: issues, and nothing is written. Read the report line, fix the cause in Figma through its build chunk,
    verify again, then regenerate.
  - Exit 2: invalid input, or a model that Figma has not confirmed (D18).
  - Never ship a file written with `--force`.
- **`cw_report.py`** writes `FOUNDATION-REPORT.md` and `handoff.md` in Turkish, from the two models and the
  `answers.json`, `report-data.json` and CSS files next to `model.json`. The report holds:
  - contrast tables with 2-decimal ratios, and the placement rules as one table;
  - rem tables and example classes;
  - the stand-ins and the `@font-face` template;
  - the assumptions, the agency defaults and the open items;
  - an appendix with the agency decision numbers and the check ids, the only place they appear.

## Step 8: Hand-off, in Turkish

Show `$OUT/handoff.md` as the hand-off (`interview.md` §11). It is written from the same data as the report and
holds at most 25 lines of text; the cap counts that file, not the three additions below:

- what was built, with counts per collection and per style kind; the canvas is on all 16 pages, the three `---`
  dividers included;
- the decisions, each stand-in with its real source, and the Turkish uppercase note;
- the assumptions: every entry of `answers.json` `assumptions`, grouped, with the reasons in report section 8.1.
  Never write that every value came from the designer, and never call an assumed value "onayladınız" or "seçiminiz";
- up to three open items, with the total and a pointer to report section 10;
- the files.

The chat message may add three things the script cannot know, and nothing else: the Figma link
`https://www.figma.com/design/<fileKey>` when `handoff.md` has none, in an existing file the line about what was kept
(the designer's pages, and their own collections, variables and styles), and in claude.ai the files in
`/mnt/user-data/outputs/<slug>/` so the designer can download them. Do not add placement rules, class names or the
type scale: the message points to the report for them.

## Later: sync after the designer edits Figma

When the designer changes values in Figma and wants fresh CSS ("Figma'yı güncelledim, CSS'i yenile"), use the cheap
way when `model.json` exists (`figma-build.md` §8); it costs a few calls:

1. Step 6 `verify` and `compare`. The differences land in `dump-names.txt`.
2. `cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" dump --names @dump-names.txt --model model.json --out build/`,
   then run its chunks and save each return as `build/dump-NN.out.json`.
3. Take Figma's version into the model:
   `cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" ingest build/dump-*.out.json --model model.json --out model.json --partial --drop-missing verify-report.json`
   The designer's own pages, variables and styles are listed and stay in Figma; they are never taken in.
4. Rewrite the value statements of the descriptions (px/rem, Used-by lists, contrast ratios, fonts) from the new
   values: `cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" refresh model.json`
5. Run `build` and send only the chunks whose names hold the steps `refresh` names (`build-plan.json`), so Figma
   gets the new descriptions.
6. `verify` and `compare` again: `compare` writes `figma-model.json` (`figma-verified`).
7. Run `cw_check.py model.json figma-model.json`. When `refresh` exited 1, or a contrast pair now fails (D11), tell
   the designer in Turkish what changed and what it breaks; never ship the CSS over a failing pair
   (`figma-build.md` §8). Then continue with step 7 of the build.

Without a trustworthy model (or after a restructured file), dump everything, in two steps:

```
cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" dump --all --out build/
```

Run `build/dump-00.js` (the inventory) and save its return as `build/dump-00.out.json`. Then plan the pages:

```
cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" dump --all --inventory build/dump-00.out.json --out build/
```

Run each new dump chunk, save each return as `build/dump-NN.out.json`, then:

```
cd "$OUT" && python3 "$SKILL/scripts/cw_figma.py" ingest build/dump-*.out.json --model model.json --out figma-model.json
```

Continue with step 7. The ingested model has source `figma`.

## Later: the real font is in Figma

When the designer says a font that had a stand-in is now installed or shared in Figma ("Font Figma'ya yüklendi"),
never change the font-family variable by hand, and never tell the designer to: the weights may differ. Run probe,
`probe-read`, `cw_model.py`, `build` and `verify` again, as in steps 0 and 3-7 (`figma-build.md` §6); `probe-read`
drops an assumed stand-in with its `assumptions` entry. Tell the designer which styles changed.

## Troubleshooting

| Symptom | What to do |
|---|---|
| No Figma tools, or `whoami` fails | Explain the connection steps in Turkish (step 0); do not build |
| Only a Starter plan | Stop (D29): ask for the agency organisation |
| `python3` missing or older than 3.9 | Explain in Turkish: macOS `xcode-select --install`, or python.org; in claude.ai, turn on code execution |
| `validate` errors on `answers.json` | Fix `answers.json`; the message names the field |
| `cw_model.py` exit 1 | A decision is needed first: show `preview.md` section 1 to the designer (step 4) |
| `cw_model.py` exit 2 | Read the message; fix answers or overrides, never `model.json` |
| A failing contrast pair | Offer the recommended fix or a documented exception (`checks.md`, `color.md`) |
| A `use_figma` error | Follow `safeToRetryWithoutCanvasRead`, then `figma-build.md` §5 |
| A cut-off `use_figma` return | Use the chunk's paged variant (`figma-build.md`); keep returns under 3.5 KB |
| Verify mismatches | Targeted dump, fix through the owning chunk, verify again (step 6) |
| `cw_tailwind.py` exit 2 | The model is not verified: finish step 6 first |
| A font missing in Figma | Stand-in (D17); tell the designer how to upload the font to their Figma account or share it in the organisation (`interview.md` §13). A font that is only installed on the computer is not visible to Claude |
