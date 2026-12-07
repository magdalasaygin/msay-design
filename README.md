# msay-design

MSAY's design-system foundation skill for Claude (Claude Code plugin, Claude Desktop and claude.ai). It sets up the
Figma foundation of a new project, that is its variables, styles and pages, so that every project looks as if it came
from the same hand: the same architecture, the same names, the same description language, the same rem and contrast
detail. Only the values change from project to project: fonts, brand colours, font weights, corners, density, icon
library and dark theme.

Anyone can build a variable table. The point of this skill is that every file that leaves MSAY has the same order, was
made with the same care and has passed the same checks.

**Language.** The skill talks to the designer in Turkish, and its preview, report and summary are in Turkish.
Everything it writes into Figma (names and descriptions) is English.

## What does it do?

1. **It interviews you about the project, in Turkish:** project name, Figma file, the corporate identity guide or the
   brand colours, fonts (by name or as a file), reference sites, design direction (tone, corners, density, font
   weight), icon library, dark theme and status colours. It does not ask again for what your message already gave.
2. **It reads the corporate identity:** it takes screen-ready values for the colours in the guide and confirms the
   role of each colour with you. It adds the neutral (grey) and background colours itself.
3. **It shows a preview:** colours and contrast results, the type scale in px and rem, corners, density, icons and
   fallback fonts.
4. **After your approval it builds in Figma:**
   - 4 variable collections: Primitives, Theme (Light; Light and Dark if you want one), Responsive (Desktop, Tablet,
     Mobile), Component;
   - text styles, effect (shadow) styles and one grid style;
   - the agency's 16 pages, by name and in order; all 16 canvases are #111111, the three `---` dividers included.
5. **It verifies:** it compares the result in Figma with the model, value by value.
6. **It writes the code side:** from the verified Figma file it produces the Tailwind CSS v4 theme file and the
   foundation report in Turkish (`FOUNDATION-REPORT.md`), and it ends in the chat with a summary of at most 25 lines
   (`handoff.md`).

## What does it not do?

- It does not build components (button, card and so on), a header, a footer, screens or documentation boards. Those
  are your decisions.
- It touches no Figma file other than the one you chose. It does not delete or rename your pages, collections,
  variables or styles. What an earlier build of this foundation left behind (the old size after you made the Display
  titles smaller, for example) is removed only when you say so. If the file already has a collection of yours with one of the agency's names (Primitives,
  Theme, Responsive, Component), it does not build over it; it tells you and waits for your decision.
- It does not invent colours or fonts; when one is missing, it asks.
- It does not copy font files, embed them in CSS or upload them to Figma.

## Requirements

- **A Figma connection.**
  - Claude Code: the Figma plugin (`/plugin install figma@claude-plugins-official`) or the claude.ai Figma connector.
  - claude.ai and Claude Desktop: Settings → Connectors → Figma.
  - On first use you are asked to authorise it with your Figma account.
- **A paid Figma plan.** The build is done in the agency organisation. The Responsive collection needs three modes;
  Starter plans do not allow that, so the skill does not build in a Starter plan.
- **Python 3.9 or newer.** No extra packages are needed. On macOS, check with `python3 --version` in Terminal; if it
  is missing, `xcode-select --install` installs it.
- **claude.ai and Claude Desktop:** code execution and file creation must be turned on under Settings → Capabilities.
  Python is ready there.
- Optional: Node and the Tailwind CLI, only to try the generated CSS by compiling it.

## Installation

### Claude Code (plugin)

In Claude Code:

```
/plugin marketplace add magdalasaygin/msay-design
/plugin install msay-design@msay
```

If you forked the repository or downloaded it to your computer, write your own `user/repo` name, the full git address
or the path of the folder instead of `magdalasaygin/msay-design`. Restart Claude Code after installing.

The same can be done from the terminal:

```
claude plugin marketplace add magdalasaygin/msay-design
claude plugin install msay-design@msay
```

### Claude Desktop and claude.ai (zip)

1. Get `msay-design.zip` from the repository's Releases page, or build it yourself as shown below.
2. Under Settings → Capabilities → Skills, upload the zip with "Upload skill" and turn the skill on.
3. Connect the Figma connector, and make sure code execution and file creation is turned on.

To build the zip, run this in the root folder of the repository (macOS or Linux):

```
mkdir -p dist
cd skills && zip -r ../dist/msay-design.zip msay-design \
  -x '*/__pycache__/*' '*.pyc' '*/.DS_Store' 'msay-design/evals/*' 'msay-design/tests/*'
```

The zip must have the `msay-design/` folder at the top, with `SKILL.md` inside it. The tests and the evaluations
(evals) are left out of the zip; the skill does not need them to run.

## Usage

Ask Claude in Turkish; the skill starts on its own. Examples:

- "Yeni proje için tasarım sistemi kur." (Set up a design system for a new project.)
- "Kavruk için Figma'da tasarım sistemi temelini kurar mısın? Kurumsal kimlik kılavuzu ekte." (Could you set up the
  design-system foundation for Kavruk in Figma? The corporate identity guide is attached.)
- "Paralel için design system kuralım: ana renk #2E5BFF, ikincil #00C2A8, fontlar IBM Plex Sans ve IBM Plex Mono,
  ikonlar Lucide, koyu tema da lazım." (Let's set up a design system for Paralel: primary colour #2E5BFF, secondary
  #00C2A8, fonts IBM Plex Sans and IBM Plex Mono, Lucide icons, and a dark theme too.)
- "Soru sormadan ilerle, eksiklerde önerilenleri seç, önizlemeyi onaylıyorum." (Go on without asking, pick the
  recommended option where something is missing, I approve the preview.) In this case the skill stops only where it
  must (for example when there is no brand colour at all) and lists its assumptions at the end.
- "Figma'da renkleri değiştirdim, CSS'i Figma'dan yenile." (I changed the colours in Figma, refresh the CSS from
  Figma.)

The flow in short:

1. One message with a numbered list of questions for what is missing.
2. A table of the corporate identity colours, and your confirmation.
3. Design-direction questions with options; the recommended option always comes first.
4. The preview, and your approval.
5. The Figma build and its verification.
6. The CSS, the report and the summary in Turkish.

## Where do the outputs go?

| Environment | Folder |
|---|---|
| Claude Code | `design-system/<slug>/` in the project you are working in |
| claude.ai and Claude Desktop | `/mnt/user-data/outputs/<slug>/` (downloadable from the chat) |

`<slug>` is the project name written in lower-case letters and digits (Client-01 → `client01`). The folder holds:

- `answers.json`: your answers from the interview;
- `model.json` and `preview.md`: the derived tokens and the Turkish preview;
- `build/`: the build and verification steps sent to Figma;
- `figma-model.json`: the model as verified in Figma;
- `tokens/<slug>-theme.css` and `.meta.json`: the Tailwind CSS v4 theme file;
- `FOUNDATION-REPORT.md`: the Turkish report with the contrast tables, layout rules, rem values, decisions and open
  items. The agency's rule numbers and check codes appear only in the appendix of the report;
- `handoff.md`: the short summary shown in the chat: what was built, the decisions, what was chosen without asking
  you, the open items and the files.

Everything on the Figma side is in the file you chose.

## Updating

- **Claude Code:** run `/plugin marketplace update msay`, then update msay-design from the `/plugin` menu. In the
  terminal: `claude plugin update msay-design@msay`. Then restart Claude Code.
- **claude.ai and Claude Desktop:** remove the old version in the Skills settings and upload the new zip.

## Changing the agency defaults

The agency's rules and defaults are kept in one place:

- `skills/msay-design/references/house-rules.md`: the fixed rules, and the table of defaults D1–D31 in §12;
- `docs/DECISIONS.md`: the reason for each decision, and the open items;
- `skills/msay-design/scripts/cw_common.py`: the rules as code. house-rules.md §13 says which rule is in which
  function.

When you change a default:

1. Update the rule in house-rules.md and its reason in DECISIONS.md; change the constant in the code too if needed.
2. Run the tests: `python3 skills/msay-design/tests/run_tests.py`.
3. Raise the version in four fields together: `version` in `.claude-plugin/plugin.json`, `metadata.version` and
   `plugins[0].version` in `.claude-plugin/marketplace.json`, and `VERSION` in `cw_common.py`. The `DOC-version` test
   checks that the four are the same.
4. Validate with `claude plugin validate .`, rebuild the zip and share it.

Architecture and build plan: `docs/BLUEPRINT.md`. What changed from version to version: `docs/CHANGELOG.md`.

## Licence notes

- Licensed fonts are only named: their files are not copied, not embedded in CSS and not uploaded to Figma. In the
  CSS the real font comes first, then the fallback font used in Figma, then the generic font family. The `@font-face`
  template in the report is filled in after the web licence of the font has been checked.
- The report gives the name, package and licence of the icon library; check the licence before you use it in the
  project.
- This repository is open source under the MIT licence: see `LICENSE`.
- Part of the colour scales comes from the default palette of Tailwind CSS (MIT): see `THIRD-PARTY-NOTICES.md`.

## Troubleshooting

| Situation | What to do |
|---|---|
| A warning that there is no Figma connection | Install the Figma plugin or the connector and authorise it (see Requirements) |
| A warning about the Starter plan | Open the file in the agency organisation, or move it there |
| `python3` is not found | On macOS run `xcode-select --install`, then `python3 --version` |
| The font does not appear in Figma | Upload the font to your Figma account (Settings → Account → Your uploaded fonts), or have it uploaded as a shared font of the organisation. A font that is only installed on your computer is visible in your Figma app but not to Claude. The fallback font is used until then |
| A contrast warning | The skill asks you about the fix it proposes; the build does not start until you decide |
