# Figma build, read-back and sync

This runbook covers BLUEPRINT §5 steps 0, 5 and 6 and the later sync. `scripts/cw_figma.py` writes every piece of
JavaScript; you never write Plugin API code by hand, never edit a chunk and never print one in the chat.

The build creates only:
- the 16 house pages with the `#111111` canvas on all 16, the three `---` dividers included (D1; the designer's own
  pages keep theirs);
- the four variable collections with their modes (D3);
- the text, effect and grid styles.

It creates no components, header, footer or documentation boards (D19): those are the designer's.

Rule IDs: D* = BLUEPRINT §4; L* = the lessons in the figma extraction spec (§4); figma-use = the Figma skill's rules.

Run every command in the project folder (`cd "$OUT"`); `$SKILL` is the skill folder (SKILL.md, "Resolve the skill
folder"). Paths such as `build/` and `model.json` are relative to `$OUT`.

## Contents

1. Before the first call
2. Sending a chunk
3. Step 0: look at the file (read-only)
4. Step 5: build
5. When something fails
6. Fonts
7. Step 6: verify against Figma
8. Later: sync after the designer edited Figma
9. The hash contract
10. Plugin API rules the chunks follow
11. Files in `build/`

---

## 1. Before the first call

1. Load the `figma-use` skill, and `figma-generate-library` for library work. Do this once per conversation, before the
   first `use_figma` call.
2. Call `create_session` with the file key and a short task description. Reuse the returned `sessionId` on every
   Figma call that follows, reads included.
3. Make the calls strictly one after another. Wait for each result before the next call; never run two at once. Each
   call starts on the first page with no fonts loaded, so every chunk loads what it needs itself.

## 2. Sending a chunk

Every `use_figma` call takes these parameters:

| Parameter | Value |
|---|---|
| `code` | The full text of the chunk file, unchanged. Read the file and pass its text without the line numbers the Read tool shows. If a plain read of a large file is refused, read it in pieces with `offset` and `limit` and join them exactly. |
| `description` | The chunk's `description` from `build/build-plan.json` (or `verify-plan.json`), or the first line of the file. |
| `fileKey` | The file key: `figma.com/design/<fileKey>/…`; a branch URL uses the branch key. |
| `sessionId` | From `create_session`. |
| `skillNames` | `figma-use,figma-generate-library` (Claude Code plugin skills may be listed as `figma:figma-use,figma:figma-generate-library`; pass the names the way the skill list shows them) |

Each chunk carries a hash of its own data, written by `cw_figma.py`. Before any write it hashes the data it received and
throws `TRANSCRIPTION_MISMATCH` when the two differ, so a copy that lost or changed a character writes nothing.

Context budget: the Client-01 build is about 7 chunks of up to 30,000 characters each (about 130 KB in all). Send each
chunk right after reading it and never read a sent chunk again; every copy costs context. In claude.ai, where the
context is smaller, keep the rest of the turn short while the chunks run.

Each chunk returns compact JSON under 3.5 KB. The local context plugin cuts longer tool output at about 4 KB, so the
chunks budget their own returns and page the rest.

Save a return when a later command reads it (probe, verify, dump): write the returned JSON object exactly as it came
back to `build/<chunk name>.out.json`, for example `build/verify-02.out.json`. The readers accept the object alone,
a `{"result": …}` wrapper or the tool's text blocks. They ignore the returns of an older plan: every return carries
its chunk key, for example `verify-02.535a`.

## 3. Step 0: look at the file (read-only)

```
python3 "$SKILL/scripts/cw_figma.py" probe [answers.json] [--model model.json] --out build/
```

Run `build/00-probe.js`, and save the return as `build/00-probe.out.json`. The return holds:
- the file key, the current page, and whether it is the empty default page of a new file;
- the page names;
- the collections with their modes, variable counts and publishing flag;
- the style counts;
- for every font family the answers use (and the stand-ins `cw_type` would pick), the upright styles Figma has,
  the number of italics, and near spellings;
- with `--model`: the variables that exist under a house name with another type (`clash`), and for each
  collection with a house name the number of its variables that carry a house name.

**The file is known by its key, never by its name.** Through the Figma connector the document root is named
"Document" whatever the file is called, so the probe returns no name and no script compares one. The name you show
the designer is the one `create_new_file` was called with, or the one the designer used; `probe-read` checks the
key Figma returns against `project.figma.fileKey`.

**Run it twice in an existing file:** at step 0 without arguments, to tell the designer what the file holds, and
again with `answers.json` and `--model model.json` before the first build chunk. Only the second run can tell an
earlier build from a collection of the designer's that has a house name, and can name a variable of another type.

```
python3 "$SKILL/scripts/cw_figma.py" probe-read build/00-probe.out.json answers.json --out answers.json [--fonts-out build/figma-fonts.json]
```

`probe-read` does three things:
- It sets `availableInFigma`, and the static weights, through `cw_type.apply_probe`.
- It checks the stand-ins (D17). When the stand-in the model step would pick is missing from Figma too, it writes
  the first candidate Figma does have into `standIn` and says so. Tell the designer.
- It prints what it found in the file. A `note:` line is for you; a `problem:` line stops the build (exit 1):
  - a collection with a house name and other modes (the chunk would stop with `MODES`);
  - with `--model`, a collection with a house name that holds variables and none under a house name
    (`FOREIGN_COLLECTION`), and a variable under a house name with another type (`TYPE_CLASH`);
  - two collections with the same name (`DUPLICATE_COLLECTION`);
  - a file key other than `project.figma.fileKey`: the session is open on another file.

  The first three are collisions with something of the designer's. Never build over it and never change it: tell
  the designer, who renames or removes it or names another file (`interview.md` §14), then run the probe again.
  A collection with a house name, fitting modes and house-named variables is an earlier build of this foundation:
  the note says so, and the build updates it by name. Collections without a house name are the designer's and
  stay untouched.

It also exits 1 when a family has no usable stand-in at all. Ask the designer then (D28).

`cw_type.py probe-js` and `apply-probe` do the font part alone, if you only need that.

## 4. Step 5: build

```
python3 "$SKILL/scripts/cw_figma.py" build model.json --out build/
```

It writes `build/NN-<step>.js` in run order, plus `build/build-plan.json` (file, key, step, item count, characters
and description of each chunk). It also removes old `NN-*.js` chunks and their saved returns from the folder. A large
group is split into numbered parts, and consecutive small parts of different groups share one chunk while it stays
under 30,000 characters: the file name joins their steps, for example `05-responsive-2-component.js` or
`07-effect-styles-grid-styles.js`. Run the chunks in numeric order:

| Step | Chunks | What it does |
|---|---|---|
| pages | `01-pages.js` | House pages by exact name, `---` separators by position. Missing pages are created after their predecessor. In a new file the lone empty `Page 1` becomes the first page (D1). The designer's pages are never renamed, moved, deleted or recoloured. Canvas `#111111` on every house page, the three `---` dividers included: a divider is an ordinary page to the Plugin API, it takes a background and keeps it. Of several `---` between the same two house pages, the one that already has the canvas is the house divider, so a divider the designer added keeps its own canvas. A designer page that already has a house name counts as that house page and gets the canvas. In a file with no house page yet, every `---` is the designer's: the 16 house pages are created as one block at the start of the file and the designer's pages follow, untouched. |
| primitives | `02-primitives[-n].js` | Collection Primitives [Value], then its variables. |
| theme | `03-theme.js` | Theme [Light] or [Light, Dark] (D15). |
| responsive | `04-responsive-1.js`, `-2` … | Responsive [Desktop, Tablet, Mobile]. A large collection is split, and part 2 refuses to run before part 1 (`ORDER`). |
| component | `NN-component.js`, or shared: `NN-responsive-2-component.js` | Component [Value]. |
| text styles | `NN-text-styles.js` | The Role/Size styles, each bound to its four role tokens (L11). |
| effect styles | `NN-effect-styles.js`, or shared: `NN-effect-styles-grid-styles.js` | Shadow/* styles, colour bound to the alpha primitive (L12). |
| grid styles | `NN-grid-styles.js`, or shared as above | Grid/Responsive, bound to grid/columns, grid/margin and grid/gutter (D6). |

How the variable chunks work:
- They find the collection and every variable by name. A new variable is created in house order. The Plugin API
  cannot reorder variables, so the creation order stays for good (L1). The build warns when the model is not in
  house order.
- They then set, only where the value differs:
  - explicit scopes;
  - the WEB code syntax;
  - the description;
  - `hiddenFromPublishing` (false, D31);
  - every mode's value, aliases by qualified name (L10).
- They rename the default `Mode 1` and add the missing modes.
- Before a value that text styles use changes (a font family, size, line height, letter spacing or paragraph
  spacing), they load the fonts of the local text styles: Figma refuses to change such a variable while a bound
  style's font is not loaded. The return lists the fonts it loaded under `fonts`.

### Reading a build return

```json
{"k": "03-theme", "c": "Theme", "created": 56, "updated": 0, "unchanged": 0, "errors": [], "total": 56}
```

- `errors` must be empty.
- `u` lists up to 12 updated names; `moreErrors` counts the errors past 10.
- A chunk that carries several parts (for example `05-responsive-2-component`) returns the sums at the top, every
  error prefixed with its collection or style kind, and the counts of each part under `parts`.
- The pages chunk returns `created`, `renamed`, `unchanged`, `canvas` (house pages recoloured in this run, dividers
  included), `dividers` (the house `---` pages that read the canvas when the chunk ends: 3) and `kept` (the
  designer's pages, untouched). A page whose canvas did not take is an error.
- A second run of any chunk returns only `unchanged`. That is the idempotency check.

Save each return as `build/<chunk>.out.json` (for example `build/03-theme.out.json`): `status` reads them. Give the
designer one Turkish line per chunk, for example "Figma'ya kuruyorum (3/7): Theme, 56 değişken".

## 5. When something fails

### Pre-check errors: the call throws and nothing was written

| Code | Meaning | Do |
|---|---|---|
| `TRANSCRIPTION_MISMATCH` | The code sent differs from the chunk file (a character lost or changed in the copy). | Read the chunk file again and send its full text unchanged. |
| `MISSING_ALIAS_TARGETS` | An alias points to a variable that does not exist yet. | Run the earlier chunks first, in order. |
| `ORDER` | A later part of a split collection ran before the earlier part. | Run the earlier part, then this one. |
| `DUPLICATE_COLLECTION` | Two collections share a house name. | Never touch either. The designer renames or removes theirs, or names another file. |
| `TYPE_CLASH` | A variable with a house name exists with another type. | Never change it. The designer renames or removes it (or its collection), or names another file. |
| `MODES` | A collection with a house name has modes other than the house ones (a default `Mode N` is fine). | Never build over it. The designer renames or removes it, or names another file. Only when it is an earlier build whose modes were renamed: the designer gives the modes their house names back. |
| `FOREIGN_COLLECTION` | A collection with a house name holds variables and none under a house name: it is the designer's own, not an earlier build (an empty collection under a house name is used as the house collection). | Never build over it. The designer renames or removes it, or names another file. |
| `MODE_LIMIT` | The plan refused a mode: a Starter team allows one (D29). The collection this call created is taken back. | Ask to move the file to the agency organisation. |
| `MISSING_VARIABLES` | A style chunk ran before the variables it binds. | Run the variable chunks first. |
| `MISSING_FONTS` | A text style needs a family or style Figma does not have. The message lists what Figma has. | See §6. |
| `IN_USE` | `prune` only: a variable or style that stays still aliases or binds an item on the removal list. | Run the build chunks first (they repoint the aliases), or take that item off the list (§7). |

After the cause is fixed, run the same chunk again. The four collision codes (`DUPLICATE_COLLECTION`, `TYPE_CLASH`,
`MODES`, `FOREIGN_COLLECTION`) are never yours to fix: the item belongs to the designer. The probe with `--model`
(§3) reports all four before the first chunk, so a chunk normally meets one only when the file changed meanwhile.

### Errors inside a return

The chunk wrote every other item; read each message. Fix the cause (usually a model value Figma refuses), rebuild the
chunks if the model changed, then run the same chunk again. It only touches what still differs.

### Tool errors

A `use_figma` error (timeout, connection, internal) says whether it is safe to retry without reading the canvas
(`safeToRetryWithoutCanvasRead`):
- **True:** the call changed nothing. Run the same chunk once more.
- **False, or the retry fails:** the call may have stopped part-way. Run the verify chunks (step 6) or the probe to
  see the state, tell the designer in one line, then run the same chunk again. Every chunk finds items by name and
  never creates a duplicate, so re-running completes the work.

### Resuming

To resume after an interruption or a compacted context, run:

```
python3 "$SKILL/scripts/cw_figma.py" status --out build/
```

It lists the chunks of `build-plan.json` with a saved, error-free return of this plan and names the next chunk to run
(exit 0 when every chunk is done, 1 otherwise). Start there. Re-running an earlier chunk is harmless: it reports
`unchanged`. If the model changed meanwhile, run `build` again (it forgets the old returns) and start at
`01-pages.js`.

### Say it in Turkish (examples)

- **`MODE_LIMIT`:** "Bu dosya Starter planında; Responsive üç, koyu tema iki mod istiyor. Dosyayı MSAY
  organizasyonuna taşıyabilir misiniz? Taşıyınca kaldığım yerden devam ederim."
- **`MISSING_FONTS`:** "<Aile> <stil> Figma'da yok. Yerine <yedek aile> kullanmamı onaylıyor musunuz? Font Figma'ya
  yüklenince bana haber verin; yoklayıp temeli güncellerim."
- **`DUPLICATE_COLLECTION`:** "Dosyada '<ad>' adında iki koleksiyon var. İkisine de dokunmuyorum. Size ait olanın
  adını değiştirir ya da onu kaldırırsanız, ya da başka bir dosya gösterirseniz devam ederim."
- **`MODES` / `FOREIGN_COLLECTION` / `TYPE_CLASH`:** the lines of `interview.md` §14 ("Dosyanızda <ad> adında bir
  koleksiyon var … Koleksiyonunuzun üzerine kurmuyorum ve ona dokunmuyorum …").
- **`TRANSCRIPTION_MISMATCH`:** say nothing to the designer; read the chunk again and send it unchanged.

## 6. Fonts

- The Plugin API cannot install fonts (D28). A text-styles chunk checks every family and style first. When one is
  missing, it throws `MISSING_FONTS` before writing anything; the message lists the styles Figma has.
- Fix it in this order:
  1. Pick a stand-in (D17): run the probe and `probe-read`, or set `standIn` in `answers.json`.
  2. Re-derive the model, run `build` again, then run the text-styles chunk.
- Never guess a style name. Figma spells them per family ("Semi Bold" in Inter, "SemiBold" elsewhere), and the
  probe gives the real spelling.
- **The real font arrives later.** When the designer says the font is now in Figma, never edit the font-family
  variable by hand: its weights may differ from the stand-in's. Run the same path as the first build:
  1. `probe answers.json --out build/`, run `00-probe.js`, save its return;
  2. `probe-read build/00-probe.out.json answers.json --out answers.json --fonts-out build/figma-fonts.json` (sets `availableInFigma`, reads the real
     weights, and drops a stand-in that is listed in `assumptions` together with its entry; a stand-in the designer
     named stays in the answers, and Figma shows the real family; `cw_type.py apply-probe` does the font part alone);
  3. `cw_model.py answers.json --probe build/figma-fonts.json` (new descriptions, snapped weights, Figma's own
     style names such as `Semi Bold` or `600`, report data), show what changed;
  4. `build`, run the chunks (the variable chunks load the fonts before the family changes);
  5. `verify` and `compare`, then the CSS and the report (SKILL.md steps 6-7).
- Fonts are loaded inside every chunk that needs them (figma-use rule 8):
  - the variable chunks, before they change a font-family value;
  - the text-styles chunk, for the style fonts, the current fonts of the styles it edits, and every family a bound
    font-family variable resolves to in any mode.

## 7. Step 6: verify against Figma

```
python3 "$SKILL/scripts/cw_figma.py" verify model.json --out build/
```

It writes small read-only `verify-NN.js` chunks and `build/verify-plan.json`.
- Each chunk reads the live items of one or more jobs: pages, one collection, or one style kind.
- It builds a canonical string per item and hashes it (§9).
- It returns `hash name` lines under the byte budget.

Run each chunk and save each return as `build/verify-NN.out.json`. Then:

```
python3 "$SKILL/scripts/cw_figma.py" compare model.json build/verify-*.out.json --out figma-model.json [--file-key KEY]
python3 "$SKILL/scripts/cw_check.py" model.json figma-model.json
```

What `compare` checks:
- every house page in order, the separators, and the canvas of all 16 house pages, the three `---` dividers included
  (a file built before the dividers were coloured fails here until `01-pages.js` has run again);
- each collection's modes and publishing flag;
- every variable and style.

What it reports: matches, mismatches, items missing from Figma, extra items, unread items, and order warnings (L1).

What it writes:
- `verify-report.json`: the full lists.
- `dump-names.txt`: the mismatched and extra names, ready for `dump --names @…`.
- `figma-model.json`: only when nothing mismatches, nothing is missing and every page was read. It is the model with
  `source: "figma-verified"` (D18), so the CSS may be generated from it. On a failed compare, an older
  `figma-model.json` is removed, because it no longer matches Figma.

Extra items, such as the designer's own variables in a house collection, do not block verification. They are listed,
and they are not in the CSS.

**Leftovers of an earlier build (`prune`).** An item under `extra` has a house name, Figma has it and the model does
not: an earlier build of this foundation created it and the model lost it since. Display titles that became smaller
leave their old size primitive; a project that gave up its monospace family leaves the Mono styles and tokens. They
do no harm and are not in the CSS. Remove them only when the designer says so:

```
python3 "$SKILL/scripts/cw_figma.py" prune model.json --names "Primitives:font-size/192" "Mono/MD" --out build/
```

- `prune` takes only names from the `extra` list of the last compare (`verify-report.json`), and only after a compare
  that passed. It refuses every other name: the model's own items stay, and the designer's items (the `designer`
  list) are never offered.
- Show the designer the list and wait for a yes to it. Pre-approval does not cover a removal. Say that a layer which
  used a removed style or variable keeps its look and loses the link.
- Run `build/prune.js` as one `use_figma` call and save the return as `build/prune.out.json`. It removes the styles,
  then the variables, and returns the counts; `gone` names what was already removed.
- `IN_USE` means an item that stays still aliases or binds one on the list, and nothing was removed. Run the build
  chunks first, or take that item off the list.
- Verify and compare again: the `extra` list is then empty.

**A cut page.** If a verify return holds `next`, the byte budget stopped it early; `compare` then reports unread items.
Run this, run the new chunks it writes, and compare again with all the returns:

```
python3 "$SKILL/scripts/cw_figma.py" verify --from build/ --out build/
```

**Mismatches.**
1. See the live records:

   ```
   python3 "$SKILL/scripts/cw_figma.py" dump --names @dump-names.txt --model model.json --out build/
   ```

   `@` reads the names from a file, one per line. `compare` writes `dump-names.txt` next to its `--out` file, here
   the project folder. Names can also be given directly: `Theme:text/primary`, `Body/MD`, `"Grid/Desktop 12"` (quote
   a name with spaces).
2. Run the dump chunks and save their returns as `build/dump-NN.out.json`. Each return holds full records as JSON
   strings.
3. Then either:
   - make Figma follow the model: run the build chunk that owns the item again;
   - or take Figma's version into the model:

     ```
     python3 "$SKILL/scripts/cw_figma.py" ingest build/dump-*.out.json --model model.json --out model.json --partial --drop-missing verify-report.json
     ```

4. Verify again.

After two rounds that still fail, report the remaining differences to the designer.

## 8. Later: sync after the designer edited Figma

**The cheap way (a model exists).** It costs a few calls:
1. `verify` and `compare`.
2. `dump --names @dump-names.txt --model model.json --out build/`, then run its chunks.
3. `ingest --partial --drop-missing verify-report.json`. It takes Figma's values, and Figma's descriptions, which
   still state the old values.
4. `python3 "$SKILL/scripts/cw_figma.py" refresh model.json`. It rewrites every value statement from the new values:
   - colour primitives: the hex, the opacity and the Used-by list;
   - Theme: the stated contrast ratios, per mode;
   - Responsive, Component and text styles: px/rem, per-mode lists, ratios to font size, weights, letter spacing;
   - fonts: when a variable that held a stand-in now holds the real family, `fonts[]` marks it available and the
     stand-in sentence goes. Probe the fonts afterwards to check the weights (§6).

   Every other word of a description is kept. It names the build steps that own the rewritten items.
5. `build model.json --out build/`, then send only the chunks whose names hold those steps (`build-plan.json`). This
   writes the new descriptions into Figma.
6. `verify` and `compare` again. The last compare writes `figma-model.json` (`figma-verified`) from a model that now
   equals the file.
7. `cw_check.py model.json` before the CSS:
   - **K-06 or K-07 still fails** (`refresh` exits 1 and lists them): a statement it cannot rewrite, for example a
     numeric primitive whose name no longer matches its value (K-03), or a sentence the designer wrote. Show the
     item to the designer in Turkish; fix it in Figma, then sync again.
   - **A contrast pair now fails** (D11): the new colour no longer passes where the description places it. Tell the
     designer the ratio; they change the colour in Figma, or approve a placement rule (`color.md`). Never ship the
     CSS while a pair fails.

The designer's own items (pages, variables, styles that are not house items) are listed by `compare` and never
taken in by `ingest`.

**The full dump.** Use it when there is no trustworthy model, or the file was restructured. It costs about one call
per 9 items (Client-01: 38 calls, the inventory and 37 pages).

```
python3 "$SKILL/scripts/cw_figma.py" dump --all --out build/
```

1. Run `build/dump-00.js`, the inventory: it reads the size of every record. Save its return as
   `build/dump-00.out.json`.
2. Plan the pages from the inventory:

   ```
   python3 "$SKILL/scripts/cw_figma.py" dump --all --inventory build/dump-00.out.json --out build/
   ```

   This writes exactly sized pages: `dump-01.js` …
3. Run them and save every return.
4. Ingest:

   ```
   python3 "$SKILL/scripts/cw_figma.py" ingest build/dump-*.out.json --model model.json --out figma-model.json
   ```

The ingested model:
- has `source: "figma"`;
- takes collections, variables and styles from Figma, in live order;
- takes project, fonts and codegen from `--model`, and keeps the code-only fields `cssUnit` and `css`.

Collections that are not house collections are left out and listed. Every unread item is a failure. `dump --from
build/` continues a cut page. `--force` writes anyway, with `source: "spec"`, never a CSS source.

## 9. The hash contract

The canonical strings are built from the live file by `scripts/figma/canon.js` and from the model by `cw_figma.py`.
Change both together, then run `tests/run_tests.py`; F04 and F05 compare the two sides through the Node mock.

| Part | Rule |
|---|---|
| Separators | Fields are joined with U+001F, modes with U+001E. |
| Variable | name, type, sorted scopes, WEB syntax, hidden 0/1, description, then `Mode=value` per mode in mode order. |
| Values | Colours as `#RRGGBBAA` (each channel `floor(x·255+0.5)`). Numbers rounded half up to 4 decimals without trailing zeros, so float32 storage does not matter. Aliases as `alias:Collection:name`. |
| Text style | name, family, style, size, line height, letter spacing, case, decoration, paragraph spacing and indent, leading trim, bindings `field=Collection:name` sorted, description. |
| Effect style | name, description, then each layer as type, visibility, offset, radius, spread, colour, bound colour, blend mode. |
| Grid style | name, description, then each grid as pattern, visibility, colour, alignment, gutter, count, offset (not for CENTER), section size (not for STRETCH), bindings. |
| Descriptions | Unescaped first: Figma reads them back HTML-escaped. |
| Hash | FNV-1a 32-bit over UTF-16 code units, written as 7 base-36 digits. |

## 10. Plugin API rules the chunks follow

Read this before changing a template in `scripts/figma/`.

**Calls and pages**
- `use_figma` runs the code as an async function body, so top-level `await` and `return` work.
- Never use `loadAllPagesAsync`, `setPluginData` or `createImageAsync`.
- Call `setCurrentPageAsync` at most once. The chunks never call it, and never read the children of other pages.
- `page.backgrounds` takes a SOLID paint with `color` {r, g, b} and a separate `opacity`, never `color.a`.

**Order of work**
- Pre-checks run before the first write and throw. A failed pre-check leaves the file as it was, so it is safe to
  retry.
- Load fonts before any text-style edit and before changing a font-family variable (figma-use rule 8).

**Variables**
- Always set scopes explicitly: an empty list for reference-only variables (L2). A new variable starts with
  `ALL_SCOPES`.
- Set the WEB code syntax on every variable.
- Variable names cannot contain a dot: `border-width/1-5`.
- The API cannot reorder variables, so create them in house order (L1).

**Descriptions**
- Write a description whole, never read-modify-write: Figma reads it back HTML-escaped.
- House descriptions never contain `< > & " '`.

**Bindings**
- `setBoundVariableForEffect` and `setBoundVariableForLayoutGrid` return new objects; use what they return.
- A layout-grid colour cannot be bound.

**Matching and returns**
- Match collections, variables and styles by name, and aliases by `Collection:name` (L10).
- Never delete the designer's items.
- Keep returns under 3.5 KB: measure them as pretty JSON, counting non-ASCII as 6-byte escapes, and page with `next`.
- Keep chunks under 45,000 characters (the tool takes 50,000). The build splits at 30,000, and never so that a part
  aliases a variable a later part creates.

## 11. Files in `build/`

| File | Written by | Read by |
|---|---|---|
| `00-probe.js`, `00-probe.out.json` | `probe`, you | `probe-read` |
| `NN-<step>.js`, `build-plan.json` | `build` | you (send in order) |
| `verify-NN.js`, `verify-plan.json`, `verify-NN.out.json` | `verify`, you | `compare`, `verify --from` |
| `dump-NN.js`, `dump-plan.json`, `dump-NN.out.json` | `dump`, you | `ingest`, `dump --from` |
| `verify-report.json`, `dump-names.txt` (next to `--out`) | `compare` | you, `dump --names`, `ingest --drop-missing`, `prune` |
| `prune.js`, `prune.out.json` | `prune`, you | you (the counts) |

Exit codes for every command:
- **0** ok.
- **1** a check failed: a mismatch, a missing item, unread pages, or an invalid result.
- **2** input error.

Output stays under 4 KB; `compare --verbose` prints longer lists.
