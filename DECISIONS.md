# Decisions log

Dated record of what I found, what I decided and why. Newest entries at the bottom.

---

## 2026-11-09 — Classification: O-level / A-level means basic / advanced, not junior / senior

**Found:** The spec says "classes 8-9 or equivalent O-level → junior; 10-11 or equivalent A-level → senior". On turgor.ru, each round has an O-level paper and an A-level paper, and **each one covers both 8-9 and 10-11 classes**. For example, the 31st Tournament page says "Осенний тур, 8 - 9 классы, базовый вариант, 18 октября 2009" (Autumn round, classes 8-9, basic variant).

**Decision:** Treat O-level as **basic** and A-level as **advanced**. Use the class numbers (8-9 or 10-11) to decide junior or senior.

**Why:** The spec says to "check it against the source", and the source contradicts the working classification. If I followed the spec literally, half the folders would be wrong or empty.

**To confirm:** Check that this holds in early tournaments (1–5), which use different page layouts.

---

## 2026-11-09 — Source format: basic is HTML, advanced is PDF

**Found:** On the 31st Tournament page (2009), the two variants come in different formats:
- **Basic (18 Oct)** is plain Russian text on the HTML page itself, with no diagrams. Point values sit in a side column that gets mixed into the wrapped lines (e.g. "вы- 4 брали"), and words are hyphenated across line breaks.
- **Advanced (25 Oct)** is a separate Russian PDF (`os31sl.pdf`). It covers both 8-9 and 10-11 classes in one file and contains the diagrams.

**Decision:** Handle these as two source formats, each with its own extraction step, feeding one shared translate → render → check pipeline.
- HTML: separate the point values from the problem text, and rejoin hyphenated words.
- PDF: split the file into 8-9 and 10-11 sections, extract the text, and extract the images and attach them to the right problems.

**Why:** Basic is the easier path (text only), so I'll build it end to end first. Advanced adds PDF splitting and diagrams on top. The spec asks me to compare at least one problem with the original **for each source format**, so that means one HTML comparison and one PDF comparison.

---

## 2026-11-09 — Reference repo used for learning only

**Found:** A public repo (Muhammad-Mashhood/tournament-of-towns-agent) attempts a similar task.

**Decision:** I'll study it for structure but not copy its code.

**Why:** I wanted to understand and be able to defend every line of my own code and every decision. The repo also has problems I want to avoid:
- it applies the spec's O/A classification without checking it against the source
- the four demo sources are hard-coded instead of discovered by the crawler
- there are no diagrams
- maths is not typeset (a raw `\ldots` appears in an output PDF)
- costs come from a hand-typed price table rather than real spend

**What I took from it:** the pipeline stages (inventory → fetch → extract → translate → render → validate → manifest), a budget guard before each model call, checkpoints for resuming, and prompts kept in versioned files.

---

## 2026-11-09 — Scope

**Decision:** "Written problem sets" means the autumn and spring rounds, basic and advanced, junior and senior. These are excluded and recorded in the manifest as out of scope:
- oral rounds (Устный тур)
- solutions (Решения, often .doc files)
- summer conferences
- the remote contest

**Why:** These are not written problem sets, and the spec says to exclude solutions.

---

## 2026-11-09 — Inventory covers the whole archive; only the 4 demo sets get processed

**Decision:** `python run.py inventory` lists every problem set in the archive in `manifest.csv`. Translation and rendering only run on the four 2009 sets for now.

**Why:** The spec separates the two. The workflow must be able to "process the full archive" and the manifest must be "of the source inventory", but "you do not need to complete a run of the entire archive". Listing everything costs nothing (no model calls) and shows exactly what's left.

**Result (first full run):** 357 rows: 315 in scope, 31 ambiguous, 11 excluded. Every link in the index is accounted for, and all four demo sets were found with the correct dates. Details are in `logs/inventory_report.md`.

---

## 2026-11-09 — Things the inventory run taught me

- **The right index page.** `/en/problems/` only lists the recent English tournaments (50 links). The full archive is at `/en/problems/allproblems.php` (330 links). The reconciliation check caught this, because the demo sets were missing.
- **Four eras, five source formats:**

  | Tournaments | Years | Format |
  |---|---|---|
  | 1–9 | 1980–1988 | HTML, irregular structure (many marked ambiguous) |
  | 10–31 | 1988–2010 | HTML text, one section per age group (`index.php#turnir31otm`); some sections only link to a PDF or PostScript file |
  | 32–36 | 2010–2015 | Russian PDFs, one per variant, both age groups in one file |
  | 37–48 | 2015–2026 | English PDFs (O-level / A-level), both age groups in one file |

  Formats: `html_text` 213, `pdf_en` 88, `pdf_ru` 42, `ps_ru` 2 (PostScript, needs converting first).
- **Older class numbers.** Before about 1990, the groups were 7-8 and 9-10 classes (once 6-7-8), because Russia had 10 school years. I treat these as junior and senior respectively ("or equivalent" in the spec).
- **Older variant names.** Basic was called тренировочный or подготовительный (training/preparatory) and advanced was called основной (main). The 4th Tournament used "Л" (easy) and "Т" (hard). All are mapped in `harness/classify.py`.
- **Back-to-back anchors.** Tournament 30 puts the junior and senior anchors together because one file covers both. My first version produced an empty junior section; it's fixed now.
- **Two numbering styles.** Problems are numbered "1." in 2000s plain text and "Задача 1." ("Problem 1.") in 1990s HTML. All in-scope HTML sets now count 4–7 problems, which is plausible.
- **Maths in the HTML.** The 1990s pages use HTML for maths, e.g. `<SUP>2</SUP>` for a square and `<U><</U>` for ≤. Extraction must keep this; plain text extraction would lose it.
- **English PDFs have no date** in the index. The date must come from the PDF itself.
- **Possible control source:** the index links to an English archive at math.toronto.edu for older years. This could serve as a disclosed control.

**Recorded as ambiguous (31 rows), not guessed** (resolved later the same day, see "Resolving the ambiguous rows" below):
- Tournaments 1–4: no clear round or variant.
- Tournaments 5, 7–9: a round with no basic/advanced split.
- Tournament 9's separate "training round".
- Tournament 10 spring: an extra Moscow-only variant, which duplicates a slot.
- Tournament 14 spring advanced and a few early sets: anchors missing from the page.

---

## 2026-11-09 — Basic HTML sets are extracted by code, not by a model

**Found:** The 2009 basic sheets are fixed-width text. The points sit in a left column, usually on the problem's second line ("  4      брали 10 гирь..."). Words are hyphenated at line ends, and the author is right-aligned in brackets.

**Decision:** Extract these with rules (`harness/extract_html.py`) and use the model only for translation.

**Why:** The layout is regular, so code reads it exactly and for free. Extraction errors (wrong points, lost authors) are the hardest to spot later, and code is easier to test than a model. Both sets match my hand-written expected answers (`tests/fixtures/expected/`): 5 problems each, points 3-4-4-5-5 (junior) and 4-4-4-4-5 (senior), with all authors.

**Limit:** Other eras (1990s "Задача N." HTML, PDFs) need their own extractors, or a model-based extractor with code checks. Not built yet.

---

## 2026-11-09 — Checks found while writing the expected answers

- **The same problem appears in both papers:** the safe-code problem is junior #4 (5 points) and senior #1 (4 points). This is normal in the Tournament, but the spec asks to record duplicates, so the QA note should mention it.
- **The reference repo's QA note named the wrong author** for junior problem 5. It says G.A. Galperin; the source says А.Ю.Эвнин (A.Yu. Evnin). Writing expected answers from the source, not from tool output, is what caught it.
- **A footnote must be kept.** The senior sheet ends with "Примечание" explaining the `a^3 + ... = 100^{100}` notation. It's captured as `notes_ru`.

---

## 2026-11-09 — Model calls: budget, cost recording and testing without the key

**Decisions (in `harness/llm.py`):**
- **Safety limit of $4** of the $5 cap. Before each call: recorded spend + this call's worst-case cost (from OpenRouter's public price list) must stay under it, otherwise the run stops.
- **Recorded cost is OpenRouter's own figure** for each call (`usage.cost`), not my estimate, so my numbers can be reconciled with the OpenRouter dashboard. If it's missing, the trace says the cost was estimated.
- **Every call is logged** in `logs/run_trace.jsonl`: set, step, model, prompt version, tokens, cost, generation id. Prompts are not logged, and the key is never written anywhere (tested).
- **Identical requests are cached**, so re-running costs nothing.
- **Fake mode** (`TOT_FAKE_LLM=1`) runs everything without network or key. All of the above is covered by tests that spend nothing.

**Prices on 9 Nov 2026** (OpenRouter list, per million tokens, input / output), for choosing a model later:

| Model | Input | Output | Worst case per set* |
|---|---|---|---|
| google/gemini-2.5-flash | $0.30 | $2.50 | $0.008 |
| deepseek/deepseek-chat-v3.1 | $0.25 | $0.95 | $0.003 |
| anthropic/claude-sonnet-4.5 | $3.00 | $15.00 | $0.050 |

*3,000 characters in and up to 3,000 tokens out. Across ~315 sets, a mid-priced model fits the budget comfortably, but a top model only fits for the demos plus sampling. To decide with a small comparison on one set.

---

## 2026-11-09 — Resolving the ambiguous rows: 31 → 1

**Why bother:** Every ambiguous row is a problem set the workflow can't process. Resolving them makes the archive more complete. But a wrong classification puts a paper in the wrong folder, which is worse than an honest "ambiguous". So every resolution had to come from the source's own wording or from a rule I can state and defend, never a guess.

**How:** I read the heading of every section on the affected tournament pages. Each one says its round, classes and variant in its own words.

**1. Website errors, worked around automatically (5 rows).** Matching now falls back from the anchor name to the section heading:
- 14th Tournament: anchor `turnir14vоm` is typed with a Cyrillic "о", and the senior advanced anchor is a copy-paste duplicate of `turnir14vts`.
- 9th Tournament: the spring sections reuse the autumn anchor names (`turnir9om`, `turnir9os`).
- 4th Tournament: anchor `tur2lm` is named `turnir4tur2lm` on the page.

Each is recorded in the manifest as a "source issue". Sections are now located by their position on the page, because duplicated anchor names can't identify a section.

**2. Unlabelled papers: a rule (20 rows).** Before the 1980s split into two variants, each round had one paper. Later, when an easier "training" (тренировочный) or "preparatory" (подготовительный) paper was added, the original became the "main" (основной) paper, and the main paper is what's now called advanced (A-level). So:
- a round with **only one paper**: that paper is **advanced** (5th autumn, 7th, 8th autumn, 9th autumn, 4th round 1)
- an **unlabelled paper alongside a basic one**: it's the main paper, so **advanced** (8th spring)
- if a labelled advanced paper already exists, the rule doesn't apply and the row is left for a human

**3. Tournaments with one round all year (4 rows):** 2nd and 3rd Tournaments → round `single`, then rule 2 applies. The 4th Tournament's "first round" / "second round" are kept as `round1` / `round2` rather than guessing autumn or spring. Round only affects the file name, not the output folder.

**4. Recorded human decisions, in `review.csv` (with reasons):**
- 9th Tournament "training round" (21 Feb 1988, a month before the main spring round) → spring, basic. From the 10th Tournament on, the same slot is called the spring "training variant".
- 10th Tournament Moscow-only paper ("для москвичей", "for Muscovites") → excluded as a regional variant. This also removes the duplicate.
- 4th Tournament variant "Л": a note for extraction. It consists of problems 1–3 of variant "Т" plus its own problems 4 and 5.
- 1st Tournament → **stays ambiguous**. It's the "Three Cities Olympiad" (Kyiv, Moscow, Riga), spring 1980: one paper with a class range on each problem (e.g. "8-10"). Splitting it into junior/senior or basic/advanced would invent a structure the source doesn't have.

**Why `review.csv` and not hand-editing the manifest:** the manifest is regenerated on every run. Human decisions stored as data (index link, field, value, reason) are versioned in git, re-applied automatically and visible in the report. Hand edits would be lost on the next run and leave no trace.

**Result:** 344 in scope, 1 ambiguous, 12 excluded. The report now shows how each row was classified: 320 from the archive's wording alone, 24 by rule, 6 by recorded decision, 5 with a website error worked around. Tests in `tests/test_inventory.py` reproduce each website quirk on small made-up pages.

---

## 2026-11-09 — LaTeX engine: Tectonic

**Decision:** Render PDFs with Tectonic 0.17 (`brew install tectonic`), not a full TeX distribution.

**Why:** It's a single ~20 MB program that needs no admin password, and it downloads only the packages a document uses (MacTeX is ~5 GB). Anyone reviewing the work can install it with one command. Real LaTeX is needed because the spec says to preserve mathematical notation: `$100^{100}$` must print as a superscript, not as the raw text `100^{100}` (which is what the reference repo's output did).

**Test results:**
- The first compile took ~90 s while it downloaded fonts and packages; later compiles take a couple of seconds.
- **Reproducible output:** without settings, compiling the same file twice gives different PDF hashes, because a timestamp is embedded. With `SOURCE_DATE_EPOCH` fixed, two compiles give byte-identical PDFs. I'll fix it, so an unchanged hash in the manifest means "nothing changed" and a changed hash means something really did.
- **No personal data leaks into the PDF:** no username or local file paths. I set the metadata deliberately (below).
- **Checking PDFs by their text needs care:** extracted text flattens superscripts (`a^3` reads back as `a3`). Validation must compare numbers and points, not formulas character by character.

---

## 2026-11-09 — Metadata: comes from code, never from the model

**Decision:** Everything that isn't problem text comes from the manifest and the extractor, never from the model: tournament, round, date, age group, variant, problem numbers, points and source URL. The model only translates problem text, author names and footnotes.

**Why:** These facts are already known exactly, so asking the model to repeat them only adds chances for error (a wrong date or point value looks plausible and is easy to miss). It also makes the prompt shorter and cheaper. The prompt gets a little context (a maths olympiad, ages 13–18, the age group), because that helps word choice.

**PDF metadata** is set deliberately for each file:
- Title: tournament, round, date, variant, age group
- Subject: "Unofficial English translation" + the source URL (disclosure, as the spec asks)
- Creator: the workflow name
- Author: left empty, so no personal names. The problem authors appear on the page, credited to the original setters.
- Never the API key, username or local paths (checked above, to be added to the automatic checks).

---

## 2026-11-09 — Disclosed English controls for the four demo sets

**Found:** turgor.ru links to an English archive at math.toronto.edu. Its index page now returns 403 Forbidden (dead link), but the individual files still download: `TT2009F_JOproblems.pdf`, `_SOproblems`, `_JAproblems`, `_SAproblems` ("Courtesy of Andy Liu"). A UWA mirror refused downloads (HTTP 520).

**Decision:** Record them in `controls.csv` as disclosed controls. They're used only to check my translations, never copied or presented as mine.

**What they confirm independently:**
- The papers are titled "**Junior O-Level**" / "**Senior O-Level**", which confirms O-level = basic, with junior/senior separate.
- The stated points are 3-4-4-5-5 and 4-4-4-4-5, exactly my hand-written expected answers.

**Limits:** They are free adaptations, not literal translations. Senior problem 2 is rephrased as "six points" instead of "a closed six-segment polygonal line", and there are no author credits. So comparison must be on facts (numbers, points, conditions), not wording.

---

## 2026-11-09 — Translation prompt v1 and the first real call

**Prompt (`prompts/v1/translate.md`):**
- context: a maths olympiad, ages 13–18, the age group
- one task: translate, nothing else
- explicit rules on keeping numbers and conditions, LaTeX for formulas, and how to transliterate authors
- "do not solve, hint, add or correct" (doubts go in `translator_note` instead)
- a short glossary of standard olympiad terms
- source wrapped in `<source>` tags and treated as data
- strict JSON reply

The human-readable header (version, purpose, changelog) is stripped before sending.

**Checks on every reply (`harness/translate.py`, tested in `tests/test_translate.py`):**
- same problem numbers
- every number in the Russian appears in the English
- no Russian letters left
- authors present
- balanced `$` signs
- no "solution/hint/answer"
- length within 0.6–1.8× the Russian
- translator notes surfaced

Checks only warn; they never fix.

**First real call** (9 Nov, 14:53 UTC): senior problem 3 only, `google/gemini-2.5-flash`. 772 tokens in, 109 out, **$0.000504** as reported by OpenRouter, generation `gen-1794235989-KG0ENZpVbj4lwqBxotAB`. Translation: "Do there exist positive integers $a, b, c, d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$?" by M. V. Murashkin. All checks passed, and it matches the control's meaning.

**Reconciliation:** immediately after the call, OpenRouter's key endpoint still showed usage $0. It appears to update with a delay. To recheck and record; the generation id lets the call be found on the OpenRouter activity page.

**Model choice so far:** Gemini 2.5 Flash was used to test the plumbing, not chosen yet. Next is a small comparison of 2–3 models on a full set.

---

## 2026-11-09 — Model comparison on the senior basic set

**Setup:** The same prompt (v1) and the same input (all 5 problems plus the footnote of `31-fall-basic-senior`) were sent to four models from three companies across the price range. Total cost **$0.024**. Full side-by-side output: `logs/comparisons/model_comparison_31-fall-basic-senior.md` (`python run.py compare <set>`).

| Model | Cost | Tokens in / out | Seconds | Checks | Whole archive (256 Russian sets, est.) |
|---|---|---|---|---|---|
| anthropic/claude-sonnet-5.5 | $0.0112 | 1734 / 774 | 5.5 | pass | $2.87 |
| google/gemini-3.8-flash | $0.0084 | 1291 / 1992 | 14.0 | pass | $2.16 |
| google/gemini-2.5-flash | $0.0020 | 1292 / 655 | 3.1 | pass (after parser fix) | $0.52 |
| deepseek/deepseek-v4.1-flash | $0.0016 | 1297 / 3244 | 14.6 | pass | $0.42 |

**What I found:**
- **All four are mathematically faithful on this set.** Every number, condition and author is kept, and none added hints. The differences are style: Gemini 3.8 reads most naturally ("matches the password in at least one position"); Sonnet and DeepSeek stay closest to the Russian wording. A 5-problem basic set is too easy to separate them on accuracy.
- **Gemini 2.5 Flash broke the JSON** by writing LaTeX backslashes unescaped (`\parallel`). The dangerous version of this bug is silent: `\ne` (≠) parses as valid JSON and becomes a line break plus "e", so a condition disappears from the problem. Fixed in the parser (a single backslash followed by letters is treated as LaTeX), with a new check that flags hidden control characters, and tests for both. The saved reply was re-read from cache at no cost.
- **Hidden reasoning tokens are billed.** Gemini 3.8 and DeepSeek returned ~750 tokens of visible text but were billed for 2,000–3,200 output tokens. Cost per set is therefore not predictable from text length alone, which is a reason to record OpenRouter's actual cost rather than estimate it.
- **Cost decides more than quality here.** Sonnet or Gemini 3.8 for the whole archive would use over half of the $5 cap before extracting the PDF sets. DeepSeek or Gemini 2.5 would cost under $0.60.

**Small open decision:** the senior footnote only exists because the plain-text page couldn't show $100^{100}$ as a superscript. In a typeset PDF it's redundant. Kept for now (faithful to the source); to revisit.

**Decision:** pending. See the next entry once chosen.

---

## 2026-11-09 — Two more cheap models, and the default model chosen

**Criteria (mine):** accurate first, then quick and cheap.

**Added to the comparison** (same prompt and input; $0.0018 for both):

| Model | Cost | Tokens in / out | Seconds | Checks | Whole archive (est.) |
|---|---|---|---|---|---|
| openai/gpt-6-luna | $0.0007 | 1226 / 1048 | 9.0 | pass | $0.17 |
| anthropic/claude-haiku-5.5 | $0.0011 | 1734 / 1814 | 7.7 | pass | $0.28 |

Both are faithful on every problem. GPT-6 Luna's problem 1 is the clearest of all six models ("in at least one position, the digit in the code matches the corresponding digit in the password"), and its JSON came back clean, with no escape problems.

**Decision: default model `openai/gpt-6-luna`** (set in `harness/translate.py`; override with `TOT_MODEL` or `--model`).
- **Accurate:** equal to the top models on this set, as judged by me against the Russian.
- **Cheapest of the six:** about $0.17 for all 256 Russian sets, leaving the budget for PDF extraction and checks.
- **Speed is acceptable:** 9 s per set, about 40 minutes for the archive one at a time. Gemini 2.5 Flash is faster (3 s) but costs 3× more and broke the JSON format.

**Kept as the quality reference:** `anthropic/claude-sonnet-5.5`, to re-check the advanced sets, where models are more likely to differ.

**Limits of this evidence:** one easy 5-problem set, one run per model. Cost and time vary between runs (hidden reasoning tokens). To confirm on an advanced set before the full run.

**Note for the renderer:** Luna uses typographic apostrophes (’). LaTeX must handle Unicode text.

Total spent on the comparison: $0.0256 across 7 paid calls.

---

## 2026-11-09 — Every translation is now compared with the official English edition

**Gap found:** the model comparison above was judged only against the Russian, by me, on the easiest set (senior basic: clean HTML, short problems, one formula, no diagrams). The official edition was only used to confirm the points.

**Decision:** whenever `controls.csv` lists an official edition for a set, `run.py translate` and `run.py compare` check against it automatically (`harness/controls.py`, tested in `tests/test_controls.py`):
- same number of problems
- same points (official vs our extractor's reading of the Russian)
- same numbers in each problem, both ways. Number words are converted ("forty" = 40), and flattened superscripts are tolerated (the official PDF's text reads `100^{100}` as `100100`). 0 and 1 are ignored because "one" appears everywhere.

Differences appear as `CONTROL:` flags, and the comparison report shows the official text under each problem for reading by eye. Wording is never compared automatically, because the official edition is a free adaptation.

**Result for all six models on the senior basic set:** count, points and numbers all match the official edition. Re-checked from cache at no cost.

**What reading them side by side shows:** the official edition is not ground truth. In problem 1 it drops a condition from the Russian: the safe opens only if a *good* code (seven different digits) is entered, but the official version just says "seven digits". Our translations keep it. So the Russian stays the reference for meaning, and the control is a second opinion on facts.

**Limits:**
- The number check can't see a changed condition word ("at least" → "more than"). That needs a person, or a stronger model asked specifically to compare meaning; possible later, at a small cost.
- Still only tested on the senior basic set. The junior basic set and the harder advanced sets (once PDF extraction exists) must go through the same comparison before the model choice is final.

---

## 2026-11-09 — Testing "Luna is best" on the junior basic set

**Why these four:** with my criteria (accurate, quick, cheap), Sonnet and Gemini 3.8 can't win even if slightly better, because their cost rules them out for the full archive. So only the four cheap models were re-tested: GPT-6 Luna, Claude Haiku 5.5, Gemini 2.5 Flash and DeepSeek v4.1 Flash. Cost $0.0079.

**Decision rule, written before running:** Luna stays the default unless it gets a check warning or a flag against the official edition, or another model is clearly more faithful on 2+ problems. Ties go to the cheaper model.

| Model | Cost | Seconds | Own checks | vs official |
|---|---|---|---|---|
| openai/gpt-6-luna | $0.0008 | 12.0 | 2 warnings | 1 flag |
| anthropic/claude-haiku-5.5 | $0.0012 | 9.3 | pass | match |
| google/gemini-2.5-flash | $0.0019 | 2.9 | pass | match |
| deepseek/deepseek-v4.1-flash | $0.0039 | 7.2 | pass | match |

**Result: Luna triggered the rule.** It wrote "Ten weights" and "Two thousand people" in words instead of digits. The meaning is correct, and it's better English style (no sentence starting with a numeral), but the checks can only verify digits, so the output can't be checked automatically. The cause is an ambiguity in prompt v1 ("keep every number" doesn't say "as digits"), not a translation error. Following the rule honestly: Luna doesn't stay default just because I expected it to win.

**Other findings:**
- **A bug in my own parser fix**, caught by reading the output: Haiku's problem 3 showed a literal `\n`. The LaTeX repair treated any backslash followed by letters as LaTeX, so a real line break ("\nDetermine") became text. Fixed: LaTeX is now repaired only inside `$…$` formulas, with the old behaviour as a last resort. There's a test with Haiku's exact output, and all saved replies were re-read from cache at no cost.
- **Style differs in ways the prompt should settle:** Haiku and DeepSeek wrap every plain number in `$…$` (`$40$ g`); Haiku uses British spelling (colour, grey) while others use American; the official editions use British spelling.
- **Cost and speed vary between runs:** DeepSeek cost 2.4× more than on the senior set ($0.0039 vs $0.0016), and Luna took 12 s instead of 9 s. One run per model is a thin basis for speed and cost claims.

**Next (proposed): prompt v2**, fixing the ambiguities rather than switching models on a technicality:
- numbers stay as digits, exactly as in the source; rephrase a sentence rather than start it with a numeral
- `$…$` only for expressions and variables, not bare numbers
- British spelling, consistent with the official editions

Then re-run the four models on both basic sets with v2 (about $0.015), and apply the same decision rule.

---

## 2026-11-09 — Prompt v2: re-test on both basic sets

**Change (prompts/v2/translate.md, now the default):** numbers as digits exactly as in the source, rephrase rather than start a sentence with a numeral; `$…$` only for expressions and variables, not bare numbers; British spelling. Same four models, same decision rule, both basic sets. Reports: `logs/comparisons/model_comparison_31-fall-basic-{junior,senior}__v2.md` (v1 reports renamed `__v1`; `compare` now only compares runs from one prompt version).

| Model | Junior cost / s | Senior cost / s | Own checks | vs official | Whole archive (est.) |
|---|---|---|---|---|---|
| openai/gpt-6-luna | $0.0009 / 13.5 | $0.0008 / 18.6 | pass, pass | match, match | ~$0.21 |
| anthropic/claude-haiku-5.5 | $0.0015 / 10.8 | $0.0015 / 10.4 | pass, pass | match, match | ~$0.38 |
| google/gemini-2.5-flash | $0.0020 / 3.2 | $0.0021 / 3.1 | pass, pass | match, match | ~$0.52 |
| deepseek/deepseek-v4.1-flash | $0.0035 / 33.4 | $0.0025 / 53.1 | pass, **no reply** | match, not compared | ~$0.77 |

**Result: Luna stays the default under the rule.** No check warnings, no flags against the official editions, and no other model is clearly more faithful in meaning on 2+ problems. The v1 issue ("Ten weights") is gone.

**What reading against the Russian still found (none changes the meaning):**
- **Luna over-applies the digits rule.** Where the source writes a number as a word, Luna writes digits: семизначный…семи → "7-digit…7 distinct digits", шестизвенная → "with 6 segments", две столицы → "2 capitals", десяти → "10". The prompt says words stay words; the automatic checks can't see this, because they only look for digits that appear in the source.
- Haiku ignores the glossary once (звено → "links", not "segment"). Gemini writes "circle" for круг; "disc" is precise.
- In junior problem 3, Luna and Gemini keep "Determine…" on the line of condition 3), exactly as the source does; Haiku and DeepSeek start a new line. Either is acceptable.

**DeepSeek dropped.** On v2 it used its whole token allowance on hidden reasoning and returned no text in 3 of 4 calls (4000 tokens twice; 8000 once on senior), costing $0.0062 for nothing, and it was the slowest at 33–53 s. That's unreliable for 256 sets.

**Harness fixes from this run:**
- An empty reply crashed the parser. It's now a clear warning ("the model returned no text…"), with a test.
- `finish_reason` and `empty_reply` are recorded in the trace.
- Empty replies are never cached, so a re-run doesn't replay a failure.
- A paid empty reply still counts towards spend.
- Output allowance raised from 4000 to 8000 tokens for reasoning models (the budget check reserves for the larger worst case).
- When a reply can't be read, the control line now says "not compared" instead of falsely printing "all match".

**Speed note for the full archive:** run one after another, Luna's ~15 s per set is about 64 min for 256 sets, against about 13 min for Gemini 2.5 Flash at 2.5× the cost (~$0.52 vs ~$0.21). Both are far inside the budget. Running sets in parallel would remove most of the difference.

Spend so far: $0.0518 over 21 paid calls (the v2 round cost $0.0184, including $0.0062 of empty DeepSeek replies).

**Next (proposed): prompt v3, a one-line clarification**: "keep each number in the same form as the source: digits stay digits, words stay words". Re-run Luna only on both basic sets (about $0.002).

---

## 2026-11-09 — Prompt v3 and a backup model

**Prompt v3 (now the default):** one rule changed: numbers keep the form the source uses, so digits stay digits and words stay words. The examples in the prompt are deliberately not taken from the two test sets, so the prompt isn't taught the answers it's scored on.

**Luna on v3 (both basic sets):** $0.0008 and $0.0010, all own checks pass, matches the official editions on both. Word numbers are fixed: "seven-digit code consisting of seven different digits", "six-segment polygonal line", "two capitals", "ten companies".

**Still seen when reading against the Russian (meaning unchanged):**
- Junior 2 opens with "Ten weights" where the source has "10 гирь": a sentence-start rephrasing the prompt asks the model to avoid. The official edition does the same ("Ten weights").
- Junior 3 says "cardboard circle" for картонный круг. v2 said "disc", so the wording varies between runs. A glossary line (круг = disc, окружность = circle) would settle it; it's left for a future prompt version so the model isn't re-tested again now.

**Check gap found and fixed:** "Ten weights" passed only because "10" appears again later in the same problem. The check asked whether each number appears somewhere, not how many times. Now:
- it counts occurrences, so a number lost once out of two appearances is caught;
- it reads number words as numbers ("Ten" = 10), so a correct rephrasing isn't flagged.

Re-checking all 21 saved real translations raised no new false alarms. Luna v1's "Two thousand people" is still flagged, correctly. Two tests added.

**Backup model: google/gemini-2.5-flash.** `run.py translate <set>` (no `--model`) tries Luna, then Gemini if Luna:
- raises a model error (e.g. an outage), or
- returns an empty or unreadable reply, or
- fails an own check, or
- gets a flag against an official edition.

A translator note alone does not trigger the backup. A budget stop is never swallowed. If both fail, the less-flagged one is kept and marked `needs_review`. Every attempt is saved and traced, and the chosen translation goes to `work/<set>/translation.json` for the renderer, with `attempts` and `used_fallback` recorded.

Why Gemini 2.5 Flash:
- it passed every test so far, on both basic sets and both prompt versions;
- it's the fastest (~3 s);
- it's a different provider, so an outage or quirk at one is unlikely to hit both;
- at about $0.002 per set, even 100% fallback would add only ~$0.50 for the whole archive.

`--model X` still runs one model with no backup, for comparisons. Five tests cover: no backup when Luna passes; no backup for a translator note alone; backup on an unreadable reply, a control flag or a model error; both failing → least bad plus `needs_review`; budget stop not swallowed.

Spend so far: $0.0536 over 23 paid calls.

---

## 2026-11-09 — PDF renderer and post-render checks

**Built:** `run.py render <set_id>…` (`harness/render.py`). It turns the chosen translation into `output/<level>/<variant>/<id>.pdf` with Tectonic, reads the PDF back to check it, saves a page image per page plus `qa.json` in `work/<id>/render/`, and updates the manifest row (status, output hash, problem count, model, cost).

**What comes from code, not the model:** the heading (tournament, years, round, date, paper, grades), problem numbers, points, the scoring rule, the "Note in the original" label and the disclosure footer.
- **Scoring rule** ("Итог подводится по трем задачам…"): it's a fixed phrase, so it's translated once in a code table: "The final score is based on the three problems with the best results." An unknown phrase stops the render and asks for review, rather than being dropped or sent to the model unseen.
- **Footnote (open question, now resolved):** kept, labelled "Note in the original". It's source content, so removing it would be an edit, even though the rendered formula makes it partly redundant.
- **Season:** "Autumn Round", matching the British spelling chosen in prompt v2.

**Security: the model's LaTeX is not trusted.** A LaTeX file can read files and run commands, and the formulas come from a model. So:
- plain text is fully escaped;
- formulas may use only a short list of maths commands (`\parallel`, `\ne`, `\frac`, …), and anything else, such as `\input` or `\write18` or the `^^` character trick, stops the render;
- Tectonic runs with `--untrusted`.

All of this is tested.

**Post-render checks (any failure → status `needs_review`, never `done`):**
1. The compile log has no missing characters and no line running into the margin.
2. Problem numbers and points on the page match the source, in order.
3. Every number in each Russian problem appears in that problem on the page. Spaces are ignored, because PDF text flattens `a^3` to `a3`.
4. Every author, the footnote, the scoring rule and the disclosure line are on the page.
5. There's no Russian, no raw LaTeX, and no solution, hint or answer wording above the footer.
6. Nothing private is in the PDF bytes, text or metadata: no `sk-or-`, `/Users/`, username or `OPENROUTER`.
7. Metadata: empty Author, disclosure in Subject, Creator `tot-archive-agent`.

**First render found five issues, all fixed:**
- Two of my own layout mistakes: "Tournament of Towns" printed twice in the heading, and "Note in the original. Note: …". The leading "Note:" is now stripped, since code prints the label.
- One real layout fault: the long source URL ran 15 pt into the margin; it's now on its own line.
- Two false alarms in the checks:
  - pypdf reads "ffi" in "Unofficial" as one joined character (a ligature), so the disclosure line wasn't found. Fixed by normalising the text with NFKC.
  - The solution-word check matched my own footer, "Solutions are not included". It now checks only above the footer.

**Results:** both basic PDFs are `done`, 1 page each, 5 problems each, with every check passing. I inspected both page images against the Russian: superscripts, ∥ and ≠ render, and the line breaks in junior problem 3 follow the source. Re-rendering gives byte-identical files (fixed `SOURCE_DATE_EPOCH`), so the manifest hash means something. Translation cost recorded in the manifest: $0.000758 (junior) and $0.000956 (senior).

**Known wording issue (unchanged):** junior problem 3 says "circle" for картонный круг. Fixing it needs a glossary line in the next prompt version.

**Tools:** poppler (`brew install poppler`) for page images. It's optional: without it, rendering and checks still run, just without the PNGs. Nine renderer tests: escaping, line breaks, unsafe LaTeX refused, allowed maths passed through, unknown scoring rule stops, heading from code, and a real compile where the checks pass a good page and catch a lost number and a lost author.

---

## 2026-11-09 — Prompt v4/v5 and the advanced (PDF) sets

**Prompt v4:** glossary line круг = disc, окружность = circle. It worked: junior basic problem 3 now says "cardboard disc".

**But reading v4 against the Russian found a meaning loss the checks can't see.** Junior basic problem 3, condition 3: "касается предыдущего вершиной к вершине" ("touches the previous one **vertex to vertex**") came out as "touches the previous one **at a vertex**". That's weaker: it no longer says the contact is vertex with vertex. v3 had it right. Temperature is 0, but the wording still varies between prompt versions. **Not fixed yet: this is in the demo PDF.**

**Correction to my Day 1 survey:** the advanced PDF (`os31sl.pdf`) has **no diagrams**: no images and no drawings, only text and formulas. I had assumed diagrams. Diagram handling is still needed for other years, but not for this demo.

**PDF extraction (`harness/extract_pdf.py`):**
- Page 1 is junior (8–9) and page 2 is senior (10–11), found from each page's own heading, never assumed.
- Text comes from poppler's `pdftotext -layout` (now required for PDF sources). pypdf ran words together ("нихбольшойкуб") and printed glyph names ("/emdash.cyr").
- Code reads the structure: problem numbers, the points column (including part points, junior problem 5 = (а) 2 + (б) 7), authors (the right-aligned last line), line-end hyphens and the scoring rule. All of it was checked against the page images.
- **Bug found:** pdftotext writes "ё" as "е" plus a separate combining accent (U+0308), which broke the scoring-rule lookup. All PDF text is now normalised (NFC). It cost nothing: the only "ё" was in the scoring rule, which the model never sees, so the prompts were unchanged and came from cache.

**Formulas:** extracted text loses formula layout: "(a + b2 )(b + a2 )" is really (a+b²)(b+a²), "AP Q" is APQ, and senior problem 4's underbrace ("11…11, n ones") becomes stray fragments.
- Code flags those fragments as a warning, rather than guessing.
- **Prompt v5** adds a note for PDF sources only: use the text for wording and the attached page image for formulas. Each set's page goes to the model as a greyscale 100 dpi PNG.
- For HTML sources the v5 prompt is byte-identical to v4, so the basic sets moved to v5 from cache at no cost.
- It works: (a+b²)(b+a²), APQ and $[n]!$ all came back right.
- Luna, Gemini and Haiku all accept images at no extra charge per image. Luna's cost went from about $0.0009 to $0.0010–0.0013 per set (about 1,500 more input tokens).
- The budget estimate now counts each image as 3,000 tokens.

**Official advanced editions differ from the Russian:**

| | Junior points | Senior points |
|---|---|---|
| Russian original | 4, 6, 6, 6, (2+7), 10, 14 | 4, 6, 7, 9, 9, 12, 14 |
| Official English edition | 4, 6, 6, 6, (2+6), 9, 12 | 4, 6, 7, 8, 8, 10, 11 |

They also paraphrase ("the other 9 jars", "2009 n × n pieces"). The Russian is the source we translate, so its points are kept. The official edition's different points are recorded as an ambiguity in `controls.csv`.

**Control comparison changed to a baseline method:**
- **Numbers:** the Russian itself is run through the same comparison, and only differences our translation adds are flagged. Reason: without this, the official edition's own changes flagged every advanced set, which would have triggered the backup model and review for nothing.
- **Points:** these come from our extraction, so a mismatch is accepted as "known" only while our points equal the values checked against the page image (`controls.csv: source_points_checked`); any other extraction result is flagged again.
- Reports now list the known differences separately. Three tests added.
- The command-line message no longer says "points all match" when they don't.

**Advanced translations (Luna, v5): all checks pass, no backup needed.** Reading them line by line against the Russian found:
- **Senior problem 4 dropped a condition:** "всего n сомножителей" ("n factors in total"). Only "the last factor has n ones" is kept. It's mathematically implied, but it's an omission. **Not fixed yet: this is in the demo PDF.**
- Оля is "Olga" in junior problem 7 and "Olya" in senior problem 6, the same problem. Olya is right.
- "100 pirates…" and "2009 identical squares…" start sentences with digits, against the prompt. Style only.

**Renderer changes:**
- Part points are shown as "[9 points: (a) 2, (b) 7]".
- Two new scoring-rule wordings were added. The lookup ignores ё/е and the closing full stop.
- The disclosure moved into a footer on every page: the senior advanced footer had spilled onto a page of its own.
- New check: every page must carry the disclosure and some problem text. That spill wasn't caught before, so it's covered now.
- `\underbrace`, `\binom` and similar safe commands were added to the maths allowlist.
- **Cost bug fixed:** the manifest showed $0 for sets answered from cache. Cost is now tied to the exact request (its hash), so it stays right after any re-run from cache.

**Result:**
- All four PDFs are `done`, one page each. I inspected every page against the source.
- Manifest cost per set: $0.000957, $0.000928, $0.00104, $0.00125.
- 69 tests pass.
- Total spend: $0.0577 over 27 paid calls.

**The open issue is the important one:** two meaning losses (basic junior problem 3, advanced senior problem 4) passed every automatic check, and only reading the Russian caught them. For 256 sets nobody will read every line, so the workflow needs an automatic meaning check.

**Proposed next step:** a second model, from a different provider, compares each Russian problem with its English and lists any condition added, dropped or changed. A finding sends the set to retry or the backup model, then to `needs_review`. Estimated cost is about $0.002 per set (about $0.50 for the archive). Test it first on these two known misses plus the clean sets, to see whether it catches them without false alarms.

---

## 2026-11-09 — Meaning check (second model) and prompt v6

**Problem:** two translation errors passed every code check, because both kept every number and formula:
- basic junior problem 3: "vertex to vertex" became "at a vertex"
- advanced senior problem 4: "n factors in total" was dropped

Code can't see meaning, and nobody will read 256 sets line by line.

**Decision: one model translates, a different model reviews.** The reviewer doesn't translate. It gets each Russian problem and the English side by side, and lists anything missing, added or changed (`harness/review.py`, `prompts/review/`).
- **Reviewer:** `anthropic/claude-haiku-5.5`. Anthropic differs from both the translator (OpenAI) and the backup (Google), so their blind spots are less likely to line up.
- **When it runs:** only on translations that pass the code checks, because one that fails goes to the backup anyway.
- **What a finding does:** it counts as a failure, like any other check. The backup model translates and is reviewed too; if neither is clean, the set is `needs_review`.
- **An unreadable or failed review is a flag, not a pass.**
- There is no same-model retry: at temperature 0 with caching, it would return the same answer.

**Why not translate twice and compare?** Two correct translations rarely use the same words, and code can't tell a rewording from a change of meaning. That approach would also double the translation cost.

**Testing the reviewer on the v5 translations (two known errors, plus Olga/Olya):**

| Reviewer prompt | Model | Caught | False alarms | Cost (4 sets) |
|---|---|---|---|---|
| v1: yes/no verdict per problem | Haiku | 0 of 3 | 0 | $0.0027 |
| v1 | Sonnet | 0 of 3 | 0 | $0.040 |
| v2: phrase-by-phrase alignment first | Haiku | **3 of 3** | **0** | $0.010 |

- **The prompt mattered more than the model.** With a yes/no question both models skimmed and answered "same meaning" for everything. Making the reviewer pair every Russian phrase with its English first caught all three, including the second "vertex" mention in problem 3, with the cheaper model. So the reviewer stays on Haiku, at about $0.0025 per set (about $0.65 for the archive).
- **v2 replies are long.** 4,000 tokens cut off 3 of 4 replies, so the limit is now 12,000.
- **Cache fix:** `llm.py` no longer caches cut-off replies (`finish_reason: length`), so a re-run can't replay a truncated answer.

**Prompt v6 (translation):** two general rules, neither naming a test problem:
- Translate every phrase; don't shorten or merge one because it seems implied.
- Write people's names letter for letter, keeping short forms short (Petya, not Peter).

A per-name lookup table was rejected because it only fixes names already spotted.

**Result (v6 plus the meaning check):**
- All four sets were clean on Luna at the first attempt, with no backup used.
- I read the three spots myself:
  - "touches the preceding one at a vertex of each square", i.e. vertex to vertex
  - "with a total of n factors"
  - Olya in both sets
- All four PDFs re-rendered and are `done`. Advanced senior is now two pages (problem 7 continues onto page 2), and both pages pass the per-page checks.
- Manifest cost per set, including the review: $0.0040, $0.0029, $0.0035, $0.0047.
- 79 tests pass.
- Total spend: $0.134 (including the reviewer tests).

**Still open (the reviewer can't see these):**
- Максим is "Maxim" in one set and "Maksim" in the other. Both are correct spellings, but the reviewer sees one set at a time, so it can't catch inconsistency across sets.
- Sentences starting with digits ("2000 people registered…"). Style only.

---

## 2026-11-09 — Shared problems are translated once

**Problem:** the junior and senior papers of a round often share a problem. In the 31st autumn round:
- basic junior 4 = senior 1 (the safe code)
- advanced junior 7 = senior 6 (Olya and Maxim)

The Russian is word-for-word identical, author included, yet Luna translated each pair differently:
- "The safe's password" vs "The password to the safe"
- "Maxim" vs "Maksim"

The reviewer checks one set at a time, so it can't see this.

**Decision (`harness/shared.py`):**
- **Junior owns the shared problems.** The junior set always translates all its own problems.
- **A senior problem reuses the junior English only when:**
  - its Russian text and author are identical to a junior problem of the same round and variant (spacing ignored)
  - the junior translation is clean (not `needs_review`, not fake)
  - the junior translation used the same prompt version
- **Everything else is translated as before.** That includes near-matches: a senior version with an extra part or a different number must not get the junior English.
- **Why a fixed owner:** the result doesn't depend on the order sets are run in. If the junior set isn't translated yet, the senior set translates everything and records why.
- **Model and review:** only the unshared problems go to the model and to the meaning check. The shared ones were already checked with the junior set. The code checks and the official-edition comparison still run on the whole merged set.
- **Model comparisons:** reuse is on only in the normal pipeline. Comparisons always translate everything, so they stay fair.
- **Record:** the translation file says which problems were reused and from where (`reused`, `sharing_notes`).

**Result:**
- Shared problems now read identically in both PDFs: "Maksim" in both, and the same safe wording.
- The junior PDFs are byte-identical to before (answered from cache).
- The senior sets were re-translated (6 and 4 problems) and I read every problem against the Russian. All are correct, and "100 pirates" no longer starts a sentence.
- Senior cost per set dropped about 12%: basic $0.0029 → $0.0026, advanced $0.0047 → $0.0041. Here only 2 of 24 problems are shared, so the saving is about 6% over the four sets. Other years may share more.
- 87 tests pass. Total spend: $0.141.

---

## 2026-11-09 — Fix rather than switch, and running sets in parallel

### Fix rather than switch (`harness/repair.py`, `prompts/repair/v1/`)

**Problem:** when the meaning check flagged a problem, the backup model (Gemini) translated the whole set from scratch:
- It could add new errors to problems that were already fine.
- Gemini was the weaker translator in our comparisons.
- It paid for a full translation and a full review to fix one sentence.

**Decision:** when the meaning check is the only failure and every finding names a problem, only those problems are corrected:
1. **Repair:** Luna gets the Russian, its English and the reviewer's findings, and changes only what's wrong. It may disagree; the reviewer can be wrong.
2. **Backup for those problems only:** if the corrected English is still flagged, the backup model translates just those problems. Its version is kept only if it is better.
3. **A person:** if still flagged, or Luna disagreed, the set is `needs_review`. A disagreement is never forced through either way.

After each step:
- the code checks and the official-edition comparison rerun on the whole merged set
- the meaning check reruns only on the changed problems

Other failures still use a whole-set backup: broken JSON, lost numbers, an unreadable review.

**Records:**
- The translation file lists `repairs` (before, after, reason, which model), `disagreements` and `problem_models`.
- If any problem came from the backup, the PDF footer names that model too.

**Test 1, the three known errors** (old v5 translations, reviewer v2):

| Set, problem | Finding | Luna's repair | Re-review |
|---|---|---|---|
| basic junior 3 | "at a vertex" (twice) is weaker | both changed to "vertex to vertex", nothing else touched | clean |
| advanced junior 7 | Olga for Оля | "Olya" throughout | clean |
| advanced senior 4 | "n factors" dropped | added "with a total of $n$ factors" | clean |

All three were fixed by the first repair, with no backup needed. Each repair cost $0.0002–0.0004, against about $0.0035 for a whole-set backup translation and review.

**Test 2, made-up findings on correct problems** (basic senior):
- "звенья should be 'sides', not 'segments'": Luna disagreed, correctly ("segments" is the term for the links of a polygonal line).
- "натуральные числа can include 0, so 'positive integers' is stronger": Luna disagreed, correctly.

Both were left unchanged and would go to `needs_review`. So a false alarm from the reviewer costs a person's look; it doesn't produce a worse translation.

### Running sets in parallel (`harness/batch.py`, `run.py run`)

**Problem:**
- Time per set (median from the trace): Luna 15 s, review 15 s, PDF build a few seconds. That's about 35–40 s per set.
- For about 256 sets, one after another, that's around 2.5–3 hours.

**Decision:** `python run.py run --all --workers 8` extracts, translates and renders sets 8 at a time, in threads (the work is mostly waiting on the network). Expected time is about 20–25 minutes, at the same cost.

**What made it safe:**
- **Budget:** each model call now reserves its worst-case cost under a lock before it starts, and releases it when its real cost is in the trace. Before, 8 calls in flight could each pass the check and together go over the limit. Tested with 20 threads asking at once against room for 10: exactly 10 allowed.
- **Run trace, manifest and caches:** writes go through a lock. Cache and manifest files are written whole, then swapped in, so nothing reads a half-written file.
- **Downloads:** one at a time, so the 1-second pause for turgor.ru still holds.
- **Order:** all junior sets run first, then the rest, so senior sets can reuse shared problems.
- **Failures:** one failing set doesn't stop the others. A budget stop ends the batch, and sets not started are reported.
- **Resume:** sets already `done` are skipped unless `--redo`.
- **Extraction warnings:** formula fragments in PDF text are expected and don't stop a set (the page image and the meaning check cover them); any other extraction warning does.
- **Report:** each batch writes one, `logs/batches/batch_<time>.json`.

**Result:**
- The four sets ran through `run.py run --redo --workers 4`. The PDFs and manifest are byte-identical to before, and all 107 trace lines parse.
- These calls were all answered from cache, so this run shows the runner works and changes no output. It doesn't measure the speed-up; the first full-archive run will.
- 102 tests pass. Total spend: $0.145.

---

## 2026-11-10 — Pilot: 22 sets from other years

**Why:** the four demo sets are all from 2009. Before a full-archive run, I needed evidence the agent works on other years, and a real `needs_review` rate.

**Sample:** 22 sets, one junior/senior pair from each of 11 tournaments:
- years: 5, 9, 12, 16, 20, 24, 27, 30 (HTML) and 32, 34, 36 (Russian PDF)
- picked at random with a fixed seed
- PDFs go to `pilot/`, so `output/` stays the four demo deliverables

**First extraction (free) found the main gap:** only 8 of 22 sets were read correctly.

| Finding | Sets affected (whole archive) | Fix |
|---|---|---|
| 1984–2004 pages use "Задача N.(points)", which the reader didn't know, so 0 problems were found | 160 of 212 HTML sets | new reader for that layout; all 160 headings surveyed first: "(4)", "(2+3+4)" per part, no points, "1т", "(Москва)" |
| **Plain-text conversion dropped maths markup:** `n<SUP>2</SUP>` became "n2", silently changing problems | `<SUP>` in 81 sets, `<SUB>` in 47 | powers become `^{2}`, indices `_{1}`, underlined < and > become ≤ and ≥; unknown underlined symbols and Symbol-font characters are flagged, not guessed |
| The site footer ran into the last section: its logos looked like figures, and "Дизайн сайта…" ended up in a problem | the last section of ~30 pages | cut each section at the footer |
| Part points written in the text ("а)(4) …") | older sets | read as part points |
| An author followed by an editor's note, or with a city ("Н. Седракян, Ереван") | older sets | recognised |
| 2015 PDFs: a number alone on its line before "а)", and part points on the next line | 36th Tournament; also 34 senior problem 4, which the old reader got wrong (3 instead of 2+3) | fixed |

**Rules added:**
- **A field missing from every problem means the source doesn't give it** (some years have no authors, or no points). That's a note, not a warning. A field missing from only some problems is still flagged.
- **The sheet's date beats the archive index's.** 30th spring: the sheet says 1 March 2009, the index 22 February. The difference is recorded.
- **Manifest values decided earlier are accepted** when the manifest notes record the decision (the 9th Tournament's training round).
- **Figures:** a set with an image, a `<PRE>` text diagram, or a problem that mentions "рис." is `needs_review` ("figure not reproduced yet"), never silently passed. No pilot set had one once the footer was cut.
- **Solution words:** "has a **solution** in integers" (27th) was flagged as a leaked answer. Now flagged only when the English mentions solution/hint/answer more often than the Russian mentions решение/подсказка/ответ.
- **Carets as notation:** "7^7^7^7^7^7^7" (30th) is a problem about brackets that writes powers with carets, and it broke LaTeX. Chains of carets with no braces are printed literally.
- **Scoring rule:** "очки" = "баллы", and ";" = ",". **Older grade wording:** "9-10 кл." is now read as grades.
- **Headings:** a year-only date prints "Autumn Round — 1990", never a bare dash.

**Pilot result (after fixes, no hand edits):**

| Status | Sets | Reason |
|---|---|---|
| done | 18 | |
| needs_review | 2 | 16th spring: one problem has no points on the sheet, while the others do |
| needs_review | 1 | 9th spring senior: "Москва" / "Кроме Москвы" regional alternatives with duplicate numbers |
| needs_review | 1 | 32nd spring senior: reviewer says "did not intersect" is weaker than "не задели" ("did not touch"); Luna disagrees. A judgement call, so it goes to a person |

- **All 4 reviews are genuine:** 3 are source gaps and 1 is a disagreement. None is a reader failure.
- **Repair worked in the wild:** 27 senior problem 5 had "при этом" ("in the process") dropped. The reviewer caught it, Luna added it, and the re-review was clean.
- **Speed:** 22 sets in 112 s with 8 workers, about 5 s per set against about 35 s one at a time.
- **Cost:** $0.063 for the 19 sets translated (translation $0.022, review $0.040, repair $0.001), about $0.0033 per set. That projects to about $0.85 for 256 sets.
- **Unchanged:** the demo PDFs are byte-identical (their extracted text didn't change, so the translation cache still answers). 109 tests pass. Total spend: $0.207.

**I inspected these pages** for 5 spring senior (1984), 12 fall senior (1990), 30 spring junior (2009) and 36 spring junior (2015). Parts, part points, powers, the editor's note, authors and dates all came out right.

**Still to decide before the full run:**
- ~~**Tournaments 37–48 (88 sets)** have only English PDFs in the archive.~~ Resolved 10 Nov: Russian originals found; the English editions are controls (see below).
- ~~**The 2 PostScript sets** need a converter.~~ Resolved 10 Nov: the published TeX source is compiled (see below).
- **Regional alternatives** (9th Tournament) need a rule: print both versions, labelled.
- ~~**Figures are only detected, not reproduced.**~~ 10 Nov: copied from the Russian original (see below).

---

## 2026-11-10 — Tournaments 37–48: Russian originals as the source, English editions as controls

**Problem.** From the 37th Tournament on, the archive index links only the official English PDFs. The spec allows English editions only as disclosed controls, so translating from them, or copying them, was not an option.

**Finding.** The Russian originals sit at a predictable address on turgor.ru: `problems/NN/{os|vs}-NN-{baz|sl}-avt.pdf`. In that address, os = autumn, vs = spring, baz = basic and sl = advanced. I checked this by hand on the Russian archive pages, and it holds for all 88 sets.

**Decision.** The inventory now works it out in code (`inventory.russian_original`):
- **English problem PDF in the index:** the inventory derives the Russian address and downloads it. If it is there, it becomes the source (`pdf_ru`). The English edition is recorded in the manifest's `control_url` column and added to `controls.csv` as a disclosed control. Hand-written control rows are never overwritten.
- **No Russian original:** the English edition stays the listed source, flagged. No set needed this.
- **Rounds missing from the English index:** for these tournaments the inventory also looks for Russian rounds the index doesn't list. It found the **47th spring** papers (4 sets), which the English index doesn't have yet. A missing file is normal: the 48th spring hasn't been held.

**Reading the English editions.** The turgor editions differ from the Toronto ones used for 31-fall:
- one file holds both age groups
- points sit in a left-hand column
- the 42nd autumn file maps the letter "f" to a page-break character

`controls._read_points_column` reads this layout with `pdftotext -layout`. It picks the junior or senior paper, adds up the points for each problem and its parts, and ignores footnote markers. The Toronto reader is still used for files without this layout.

**Fixes that comparing against the controls turned up:**
- **A single space after the problem or part number** (37th autumn, "1. Будем…", "а) Придумайте…"). The reader expected two spaces, so it lost problem 1 and a part's points. It now accepts one space before a capital letter.
- **Long author lists** reach further left than the "right-aligned" threshold, so the author was merged into the problem text (9 sets). A line made only of names, indented past the text, now counts as the author line. Figure labels on the same line ("A  B") are dropped.
- **No authors anywhere on the sheet** (34th spring) is now a note, as it already was for HTML sheets.
- **The index gives no date** for these PDFs. The sheet's date is used and recorded as a note, not a warning.
- **Re-running the inventory** used to wipe the output path a run had recorded (pilot/…), and reset `needs_review` back to `not_run`. Both are now kept when the source is unchanged.

**Result:**
- **Extraction:** 134 Russian PDF sets extract with no blocking warning. 23 of them refer to a figure, so they go to needs_review at render, as before.
- **Agreement with the English editions:** problem count and points agree on all 88 sets that have one. The only differences are the 31-fall Toronto adaptations, which were already checked and recorded.
- **Manifest:** 361 rows, 348 in scope. Nothing outside 37–48 changed.
- **Regression checks:** the demo PDFs are byte-identical and 110 tests pass.
- **Cost:** no model calls were made.

**PostScript / TeX.** Only one paper needs it: the 30th autumn advanced paper (`os30os.ps`, 26 Oct 2008), which covers 2 sets. Its TeX source `os30os.tex` is also published.

---

## 2026-11-10 — The 30th autumn advanced paper: compile the published TeX

**Problem.** The archive links only a PostScript file (`os30os.ps`). It has bitmap fonts, so it has no usable text. The same folder also publishes the TeX source, `os30os.tex`. That file is LaTeX 2.09 in a DOS Cyrillic encoding (cp866).

**Options considered:**
- a dedicated TeX reader
- sending the raw TeX to the model
- Ghostscript plus OCR
- leaving both sets as needs_review

**Decision.** Compile the TeX to a PDF in code (`harness/tex_source.py`, source format `tex_ru`), then use the normal PDF reader. The compiled sheet has the same "points | problems" table as the later Russian PDFs, so no new reader is needed. The conversion is mechanical and recorded:
- **Encoding:** the file is decoded as cp866 or cp1251, whichever gives Russian text.
- **Preamble:** `\documentstyle[12pt]{article}` is replaced with a LaTeX2e preamble that uses a Unicode Cyrillic font (CMU), because Tectonic can't load the old 8-bit Cyrillic fonts.
- **Letters:** `\"е` becomes ё.
- **Paper size:** A4. On Tectonic's default Letter, problem 7's author falls off the page.

The text, points, authors and formulas are untouched. The compile is pinned to a fixed date, so the PDF comes out the same every time. The inventory picks the `.tex` whenever a linked `.ps` file has a `.tex` next to it.

**Controls.** The Toronto archive has English editions for this round (`TT2008F_JA/SAproblems.pdf`). They are added to `controls.csv`. Problem count and points agree on both papers: 4 6 6 6 8 9 10. The Toronto reader now also accepts a problem that starts with a number ("1 [4] 100 Queens…").

**Check fixes this run found:**
- **Fractions in compiled text.** ½ (`\frac12`) comes out of the compiled PDF as "12", so the number check reported "12" missing. A number is now accepted when the English writes it as a fraction with those digits (`\frac{1}{2}`, `1/2`).
- **Russian number words in the control check.** The Russian baseline counts number words (двух → 2), so an English "two pans" isn't flagged against an official edition that leaves it out. This works one way only. A first version also demanded "two" wherever the Russian said "два". That flagged "every pair of towns" and sent a clean Luna translation to the backup model. The backup's problem 2 mixed "weights" and "stones", and the meaning check missed it. Lost digits are still caught by the digit check.
- **`\dots` written in plain text** is printed as an ellipsis. Any other command in plain text is still escaped, and the raw-LaTeX check still catches it.

**Result.** Both sets are done (in pilot/), with no repairs and no disagreements. Cost: $0.014 for both, including the runs the false flags caused. The final translations account for $0.008 of that. The demo PDFs are byte-identical, and 121 tests pass.


---

## 2026-11-10 — Diagrams are copied from the Russian original

**Before.** A set with a figure always went to needs_review, because figures were not reproduced. That was about 29 sets across the archive.

**First try, dropped the same day: describe them in words.** The model wrote *Diagram: <40 words>* under the problem. It cost about $0.0005 per set, but a description is not the diagram, and the spec asks for diagrams to be preserved. A wrong description would also reach the PDF unchecked. Removed (`diagrams.py`, `prompts/describe/`).

**Decision (user's request): copy each figure from the source.** This is possible because no diagram in the archive has Russian words in it (all 29 checked). Only one has Cyrillic letters, the 7th autumn advanced junior maze, and those are single labels. No model call, so it costs nothing.

**How (`harness/figures.py`).**
- **PDF sources** (31st on, and the compiled 30th autumn TeX):
  1. Render the page at 72 dpi and blank out every word, using pdftotext's word boxes. The ink left over is drawing.
  2. Merge nearby ink into clusters. Drop thin rules (fraction bars, heading lines) by size.
  3. Pull short labels (A, O₁, ω) back in, but only when a label is closer to the figure than to the Russian text on its line.
  4. The figure belongs to the last problem number above its middle.
  5. Cut it out of the source PDF as a vector PDF (`pdftocairo`), so it stays sharp. Print it under the problem at its original size (at most 400 pt wide).
- **HTML image files:** converted to PNG (`sips`; XeTeX can't read GIF) and placed under the problem they sit in.
- **Drawings made of characters (`<PRE>`):** printed character for character in a fixed-width font, centred. Cyrillic labels are swapped for the Latin letters the translation actually uses (К→K, and В→C when the translator turned a list А, Б, В into A, B, C). If any label can't be matched, the set goes to needs_review.
- **Footer:** "Diagrams are copied from the Russian original." It appears only on sheets with figures.

**Still needs_review:**
- a figure that can't be matched to a problem
- a problem that refers to a figure, but none was found next to it
- images in the source, but no figure found
- Russian text inside a cropped figure
- an image that couldn't be converted

**Survey of all 134 PDF sets:** figures were found in 28. Every problem whose text mentions a figure got one. Crops were checked by eye on 10 sets (37th–48th): the cube, hexagon, chessboard, star, nonagon and circle figures came out whole, with their labels.

**`<PRE>` blocks, found while testing.** Of the 30 HTML sets flagged for `<PRE>`, 16 were just the whole sheet in a fixed-width font, not figures. Of the rest:
- **Drawings (4 sets: 2nd, 6th ×2, 7th).** Mostly drawing characters, and no `=`, `+` or `<`. These are now figures: taken out of the problem text and printed as drawn under the problem. Before, they reached the translator as "| | - - o".
- **Formulas (10 sets).** Fractions drawn with dashes (12th, 13th, 18th, 22nd…). They stay in the text, and the set stops at extraction with a warning. That is the same verdict as before, but it now costs nothing.

**Other fixes the test sets surfaced:**
- **Maths allow-list:** added `\overrightarrow`, `\vec`, all Greek letters, and `array`/`matrix`/`cases` environments. Any other `\begin{…}` is refused.
- **Single-round papers** with no round name or date printed an empty `\\` line, which is a LaTeX error. The line is now left out.
- **A literal `\n` in plain text** (the model escaped its line break twice) is printed as a line break.
- **Render failures:** a translation already marked needs_review that fails to compile is recorded as needs_review, not as a crash.

**Tested on 8 sets.** Done, with the figure copied:
- 43rd autumn basic junior (a PDF image of a cube, never mentioned in the text)
- 48th autumn advanced junior (a vector hexagon)
- 4th round 1 advanced senior (GIF)
- 2nd advanced senior and 6th spring advanced junior (character drawings)

Still needs_review, for other reasons:
- 29th spring basic senior: the translation has an unclosed `$`
- 7th autumn advanced junior: part points disagree in the source. Its maze drawing was checked on its own: the labels map cleanly to K, M, A, B, C.
- 12th autumn advanced senior: a text formula

The demo PDFs are byte-identical (no figures in the 31st autumn sets) and 138 tests pass. Total spend is $0.253 (the extra $0.005 is the 7th autumn translation, run to check its maze labels).

---

## 2026-11-10 — Fixes from the manual diagram check

**Character drawing shifted (2nd Tournament).** The first row of the drawing lost its indent. Cause: the HTML parser drops spaces at the start of a fragment. Drawings are now taken from the source without the parser, space for space. The 6th Tournament drawing had the same fault.

**Backup model used on false alarms.** Four sets printed "google/gemini-2.5-flash" in the footer. That was literally true: Gemini's version was printed, with prompt v6, after the code checks and the second-model meaning check. But in three of them (42nd, 43rd and 44th autumn), Luna's translation had been thrown out over false alarms from the comparison with the official English:
- an idiom: "no two of which are equal" where the official says "distinct" (the Russian has no number either)
- "the two legs" of a right triangle
- "9-gon" against the official "nonagon"
- digits "2" against the official "twos"

The comparison now:
- reads "twos", "nonagon" and so on as numbers, plus the Russian "двойки" and "девятиугольник"
- notes a number our English only spells out, instead of failing on it
- still fails on any digit we add, and on any number of theirs we lack

Those sets now use Luna's translation and pass. The 45th spring advanced senior keeps Gemini, correctly: Luna's version had a broken formula.

**Diagram labels inside the Russian text.** When a diagram sits beside the text, pdftotext prints its labels on the same lines ("…точ- F E", "20◦"). These were sent to the translator as part of the problem in 6 sets (39th, 41st, 44th, 45th, 46th spring and 48th autumn). The page text is still read whole, because its columns are what extraction relies on. Then:
- each line beside a diagram is cut where its text really ends (found by reading that strip of the page on its own)
- lines made only of the diagram's labels, right of the text column, are dropped

Across all 136 PDF sets, only those 6 changed, and their points are unchanged. One author (44th autumn, problem 4) had been read as "X" and is now right. The 6 sets were translated again.

**Result:** 27 of the 34 diagram sets pass, up from 23. Spend is $0.398.

---

## 2026-11-10 — A third model settles meaning disagreements

**Problem.** After the repair step, two sets were still waiting for a person over a single phrase. In each, the translator (Luna) and the meaning check (Haiku) disagreed and both gave reasons:
- 32nd spring advanced senior, problem 3: "не задели" was translated "did not intersect"
- 46th autumn advanced senior, problem 7: "с перекрытиями" was translated "overlapping one another"

**Rejected: let the reviewer translate and use that as the reference.** The reviewer is the cheapest model in the pipeline (Haiku), picked for independence, not skill. Making its version the answer would also remove the check: nothing would review it. And most needs_review sets are source or layout problems that no translator can fix.

**Decision: a tie-break by a third, stronger model** (`harness/arbiter.py`, `prompts/arbiter/v1`).
- **When it runs:** only at the end of the repair step, only for problems still in dispute, and only when the code checks pass.
- **What it sees:** the Russian, the English, the reviewer's findings and the translator's reply. For PDF sources, it also sees the page images.
- **What it decides:** "translation_ok" (the English stands) or "reviewer_right", with the corrected English. A correction changes only what is needed and must pass every code check again. If it fails one, the set stays needs_review.
- **Model:** `anthropic/claude-sonnet-5.5`. It is stronger than both other models and takes neither side's role. It costs about $0.007 per dispute.
- **Disclosure:** every ruling is stored in the translation record and `qa.json`, with the verdict, the reason, and the text before and after. The PDF footer adds: "Where the translator and the meaning check disagreed (problem N), a third model (…) decided."
- **Not re-reviewed by Haiku:** that would just restart the disagreement. The ruling is final on meaning, and it is recorded so a person can audit it.

**Result on the two sets:**
- **32nd spring, problem 3: reviewer right.** "Не задели" means "did not touch", which is stricter than "did not intersect". The English now says "did not touch".
- **46th autumn, problem 7: translation ok.** "С перекрытиями" says the napkins overlap, so "overlapping one another" adds nothing.

I agree with both rulings. Both sets are now `done`. Spend for the two calls was $0.013; total spend is $0.411. 149 tests pass.

---

## 2026-11-10 — Per-format spot check: the two source types added since the demo

The spec asks for at least one problem per source format to be compared with the original by a person. The web-page and 2009 PDF formats were checked on the demo sets. The two source types added since were checked by hand on 10 Nov (`review/spot-check/index.html`, with the original and our PDF side by side):

| Source type | Problem | What was checked | Verdict |
|---|---|---|---|
| TeX source, compiled by the harness | 30th autumn advanced junior, problem 5 | The condition a₁ + … + aₙ ≤ ½, which text extraction flattens to "12" and the translator took from the page image; points and author | **Yes**, faithful |
| Russian PDF (37th–48th) | 44th autumn advanced junior, problem 5 | The copied nonagon diagram with all its labels; the condition "each … 20° greater than the preceding one"; "nine-gon" for "девятиугольник" | **Yes**, faithful |

Also on 10 Nov, the four demo PDFs were re-rendered with the current code. They are byte-identical to the delivered files and pass every check.

---

## Format survey (Day 1)

| Tournament | Year | Round | Format | Language | Text selectable? | Both age groups in one file? | Notes |
|---|---|---|---|---|---|---|---|
| 31 | 2009 | Autumn basic (18 Oct) | HTML text on page | Russian | yes | yes | no diagrams; point values mixed into wrapped lines |
| 31 | 2009 | Autumn advanced (25 Oct) | PDF (`os31sl.pdf`) | Russian | yes | yes | one PDF for 8-9 and 10-11; ~~contains diagrams~~ no diagrams, only formulas (corrected 9 Nov) |
| | | | | | | | |

## Open questions (answered 10 Nov)

- ~~Do early tournaments (1–5) follow the same O/A and junior/senior structure?~~ **No, and the inventory handles it.**
  - 1st: a "Three Cities Olympiad" page with no papers split out. It is the one `ambiguous` row (review.csv).
  - 2nd–3rd: one paper per age group, with no round. These are round `single`, variant `advanced`.
  - 4th: two rounds (`round1`, `round2`). Round 2's basic ("Л") paper is problems 1–3 of the advanced ("Т") paper plus 4л and 5л. The manifest counts 2 problems for it, and review.csv records this.
  - 5th on: autumn/spring rounds and basic/advanced papers, as later. Early years call the age groups 7–8 / 9–10 rather than 8–9 / 10–11. They still map to junior/senior.
- ~~Which years are scanned images and need OCR?~~ **None.**
  - All 212 HTML sets are text.
  - All 134 Russian PDFs have selectable text, and all extract without a blocking warning.
  - The only non-text sources were the 30th autumn advanced PostScript files. The TeX the PostScript was made from is used instead.
- ~~From which year are official English PDFs available to use as disclosed controls?~~ **The 37th tournament (2015–16) on, on turgor.ru: 88 sets.** Two earlier editions from the Toronto archive are also recorded: 30th autumn advanced and the four 31st autumn demo sets. All are listed in `controls.csv` and used for QA only. Toronto may hold English editions of other earlier years, but they have not been looked up.
