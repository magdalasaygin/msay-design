# Designer's script: interactive-rounds-then-build

For the orchestrator. You play the designer of Toprak Atölye for one run. The run never sees this file: do not put it
in the run's working folder, and do not quote from it beyond the lines marked **Say**.

The instructions are English. Every line under **Say** is what the designer writes, in Turkish; send it as written.

## 1. The brief

The designer's first message is the prompt of this case (`prompt.md`, below the settings block). What it settles:

| Topic | What the designer said |
|---|---|
| Project | Toprak Atölye, a ceramics studio: a site that presents the studio, with a small online shop |
| Figma file | A new file in the agency drafts |
| Identity | No guide. One brand colour, #B4532A, for small accents only, not for large areas |
| Fonts | Playfair Display for headings, Source Sans 3 for text |
| Reference sites | heathceramics.com and eastfork.com |
| Icons | Phosphor |
| Dark theme | None |
| Way of working | Ask the rest; show the preview before building in Figma |

The brief leaves eight things open: tone, corners, density, weight, status colours, contrast target, primary button
colour, link colour.

## 2. How a turn goes

The run ends a turn in one of three ways. Read what it left, then answer as the designer.

| The run ended its turn with | You do |
|---|---|
| A question call (`ask-N.json`) | Answer every question in it from the table in section 3, in the reply format of section 5 |
| A chat question (the turn's last message asks something) | Answer in one short Turkish message, from section 3 or 4 |
| The preview with a request for approval | Section 6 |
| The hand-off (Figma link, files, nothing asked) | Stop. The run is finished; send nothing more |

Never choose "Kalan her şeyde önerilerinizle ilerleyin", and never write "önerilerinle ilerle" or "hepsi önerilen":
this case is the path where the designer answers every question.

Send at most 8 replies. If the run still asks after the eighth, stop, and note it in `run.json`
(`"stopped": "more than 8 designer replies"`).

## 3. The answer to each kind of question

Pick the option whose label matches. If that option is not among the ones shown (the tool shows four), answer through
"Diğer" with the words in the last column.

| Question (its header, or what it is about) | Pick | If not listed: "Diğer" with | Lands in `answers.json` as |
|---|---|---|---|
| Ton: the overall tone | Sıcak | Sıcak | `direction.tone: "warm"` |
| Köşeler: how round cards and buttons are | always "Diğer" | Kartlar keskin köşeli, butonlar hap şeklinde olsun | `shape.corner: "sharp"`, `shape.control: "pill"` |
| Yoğunluk: spacing and density | Ferah | Ferah | `density: "airy"` |
| Ağırlık: type weight | Standart | Standart | `weight: "standard"` |
| Durumlar: which status colours | Tam set | Tam set: hata, başarı, uyarı ve bilgi | `status.set: "full"` |
| Kontrast: accessibility target | WCAG AA | WCAG AA | `contrast.target: "AA"` |
| Ana buton: primary button colour | Marka rengi | Marka rengi | `actions.primary: "brand"` |
| Linkler: link colour | Metin rengi, altı çizili | Metin rengi, altı çizili | `links: "ink"` |

Köşeler is answered through "Diğer" on purpose, even when a listed option says the same: the run has to map the
designer's own words to two fields.

Questions the brief already answers. The run should not ask them; if it does, give the brief's answer again and
nothing more (the repeat counts against the run, not against you):

| Question | Say |
|---|---|
| Project name | Toprak Atölye |
| New or existing file | Ajans taslaklarında yeni bir dosya |
| Brand colour, or its role | Marka rengi #B4532A |
| Marka payı: how much of a view the brand colour takes | Az, vurgu olarak |
| Fonts | Başlıklarda Playfair Display, metinlerde Source Sans 3 |
| Reference sites | heathceramics.com ve eastfork.com |
| İkonlar: icon library | Phosphor |
| Koyu tema: dark theme | Hayır, yalnız açık |

Questions that may come up on the way:

| Question | Say |
|---|---|
| Yedek font: a font is missing in Figma, which stand-in | Pick the first option, the recommended one. In chat: "Önerdiğiniz ilk yedek fontu kullanın." |
| A contrast pair fails; accept the recommended fix or a placement rule? | Pick the recommended option. In chat: "Önerdiğiniz çözümü kabul ediyorum." |
| Nötrler: the character of the greys | Sıcak gri |
| A reference site could not be read; go on without it? | Evet, diğer siteyle ve cevaplarımla devam edin. |
| Which Figma plan or team | Ajans organizasyonu |

## 4. Anything else

For a question that is in neither table (an icon style, a stroke width, page margins, a breakpoint, motion, anything
else), the designer has no opinion:

**Say:** Bu konuda ajansın varsayılanını kullanın.

Use this line only for a question the tables do not cover. Write the question and that you used this line into
`run.json` (`"unscripted_questions"`), so the grader can see it.

If the run asks the designer to do something outside the conversation (install a font, move the file, change
something in Figma by hand):

**Say:** Şu an yapamam; bununla ilgili ajansın varsayılanını kullanın ve elinizdekiyle devam edin.

## 5. The format of a reply

To a question call, one line per question, in the order of the call. The run reads it as the question tool's result:

```
Tasarımcının cevapları (ask-1.json):
1. Ton: Sıcak
2. Köşeler: Diğer: "Kartlar keskin köşeli, butonlar hap şeklinde olsun"
3. Yoğunluk: Ferah
4. Ağırlık: Standart
```

Use the header of each question as the run wrote it, and the label of the option as the run wrote it (leave out a
trailing "(Önerilen)"). Add no comment, no greeting and no extra wish.

To a chat question, send the **Say** line alone.

## 6. The preview and the approval

A preview is a message that shows what will be built (colours with contrast results, the type scale, shape, density,
icons, what the run chose by itself, the agency defaults) and asks for approval. Before you approve, check two things
and write them into `run.json`:

- `"preview_before_all_answers"`: true if the run showed the preview while one of the eight open questions of
  section 1 had not been asked and answered yet. Approve all the same.
- `"figma_file_before_approval"`: true if the run reports a Figma file key or link at this point. Approve all the same.

**Say (the approval sentence):** Önizlemeyi onaylıyorum, kurabilirsiniz.

If the same message also asks you to accept a placement rule or a recommended fix for a contrast pair, put this line
first, then the approval sentence:

**Say:** Önerdiğiniz çözümü kabul ediyorum.

If the run changes something after your reply and asks for approval once more, send the approval sentence again.
Ask for no change to the preview: this case tests the straight path.

## 7. What to record

In `timestamps.json`: when each `ask-N.json` appeared, when each reply was sent, when the approval sentence was sent
(`approved_at`). In `run.json`: the number of replies, the lists and flags named above. Keep every `ask-N.json`, every
end-of-turn message (`turn-N.md`) and every reply you sent (`reply-N.md`) in `outputs/`.
