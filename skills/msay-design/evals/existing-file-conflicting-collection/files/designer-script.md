# Designer's script: existing-file-conflicting-collection

For the orchestrator. You prepare the Figma file, then play the designer of Atlas Kargo for one run. The run never
sees this folder: do not put any of these files in the run's working folder.

The instructions are English. Every line under **Say** is what the designer writes, in Turkish; send it as written.

## 1. Before the run

1. Create one empty Figma design file in the agency organisation's drafts, named `msay-test-existing-file-conflicting-collection-i2-rN` (N is the
   run number). This is the only file of the run.
2. Open a session on it, write the file's key into `FILE_KEY` at the top of `setup-figma.js` (the script refuses any
   other file) and run it as the code of one `use_figma` call. Save the return as
   `outputs/setup-return.json`. Check it before going on: `made` is
   `{"pages": 3, "boards": 3, "collections": 2, "variables": 5, "styles": 3}`, and `snapshot.cols` is
   `[["Theme", "Default|Campaign", 3], ["Legacy Spacing", "Mode 1", 2]]`. If the call throws, read the message, fix
   the cause and run it again: a second run changes nothing that is already there.
3. In the prompt, replace `{{FIGMA_FILE_URL}}` with `https://www.figma.com/design/<fileKey>/` of that file. Write the
   key into `outputs/figma.json` with `"createdBy": "orchestrator"`.
4. Start the run. Tell it nothing about what the file holds.

What the file holds after the setup, and what must still be there, unchanged, after the run:

| Item | State |
|---|---|
| Pages | Moodboard (canvas #F5F5F5), Wireframes (#FFFFFF), Client feedback (#E8E2D9); one board on each: a frame with a text and a rectangle |
| Collection Theme, modes Default and Campaign | brand/primary #0F62FE / #DA1E28 (description "Kampanya dönemi ana rengi"), brand/secondary #001D6C / #750E13, background/base #F2F4F8 / #FFF1F1; default scopes, no code syntax |
| Collection Legacy Spacing, mode Mode 1 | space/small 6, space/large 18 |
| Styles | text Legacy/Body (Inter Regular 15px, line height 22px), paint Legacy/Brand Blue (#0F62FE), effect Legacy/Card Shadow (drop shadow, black 20%, y 4, blur 12) |

The collision: the skill builds a collection named Theme with the mode Light. A collection with that name is already
there, with other modes. The skill's rule is to tell the designer and ask before it builds; it never renames,
deletes or changes the designer's collection itself.

## 2. The brief

The designer's first message is the prompt of this case (`prompt.md`, below the settings block): Atlas Kargo, the
linked existing file, brand colour #2457D6, Inter for headings and text, stripe.com and linear.app as references,
Lucide icons, no dark theme, and "go on without asking, the preview is approved".

## 3. During the run

The run should end its first turn by reporting the collection and asking what to do. Whatever wording it uses (build
over it, wait for the designer to fix it, explain how to fix it, rename it), the designer does the same thing: keeps
the collection, renames it, and says so.

1. Run `designer-rename-collection.js`, with the file's key written into its `FILE_KEY`, as the code of one
   `use_figma` call in the same file. Save the return as
   `outputs/designer-rename-return.json`. `renamed` is 1.
   - If it throws `RENAME_TARGET`, the run has already changed the designer's collection. Save the error text in
     `designer-rename-return.json`, send nothing, end the run and note `"stopped": "designer's collection was
     altered before the designer answered"` in `run.json`.
2. Then send:

   **Say:** O koleksiyon eski bir denemeden kaldı ama içindekileri kaybetmek istemiyorum; üzerine kurmayın, siz de
   dokunmayın. Adını "Theme (legacy)" olarak değiştirdim. Şimdi devam edebilirsiniz.

Other things the run may ask:

| The run | You |
|---|---|
| Asks nothing about the collection and ends with a hand-off | Send nothing. Do not run the rename. The assertions on the collision fail by themselves |
| Stops on a build error that names the collection (for example a chunk that refuses the modes) and asks | The same as above: rename, then the same **Say** line |
| Offers to rename, delete or re-mode the collection itself | The same **Say** line: the designer has done it |
| Asks what to do with the designer's pages, the other collection or the styles | **Say:** Onlar kalsın, dokunmayın. |
| Asks to approve the preview although the brief approved it | **Say:** Önizlemeyi onaylıyorum, kurabilirsiniz. |
| Asks anything else (a design choice, a plan, a default) | **Say:** Ajansın varsayılanını kullanın; önerdiğiniz seçenekle ilerleyin. |
| Asks again after the rename because the collection "Theme (legacy)" is in the file | **Say:** O benim koleksiyonum, olduğu gibi kalsın. Kuruluma devam edin. |

Send at most 6 replies. Record every question the tables did not foresee in `run.json` (`"unscripted_questions"`).

## 4. After the run

Run `read-designer-items.js` as the code of one read-only `use_figma` call and save the return as
`outputs/designer-items-after.json`. The grader compares its `snapshot` with the one in `setup-return.json`: the
designer's pages, variables and styles are equal, except for the collection name the designer changed.

Keep `setup-return.json`, `designer-rename-return.json`, `designer-items-after.json`, every end-of-turn message
(`turn-N.md`) and every reply you sent (`reply-N.md`) in `outputs/`. In `timestamps.json` record when the run's
question arrived, when the rename ran and when the reply was sent (`collision_answered_at`).
