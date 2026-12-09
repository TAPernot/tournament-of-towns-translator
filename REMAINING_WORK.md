# What remains unfinished, and how the workflow continues

The first milestone didn't need a run of the whole archive. This note says where the run stands, what is left, and how to carry on. All numbers are from `manifest.csv` as of 10 Nov 2026.

## Where it stands

| | Sets |
|---|---|
| Written problem sets in the archive (in scope) | 348 |
| Done: English PDF built and every check passed | 53 (4 demo sets in `output/`, 49 pilot sets in `pilot/`) |
| Run, but stopped for a person (`needs_review`) | 10 |
| Not run yet | 285 |
| Out of scope (7 oral rounds, 4 solutions files, 1 Moscow-only alternative paper) | 12 |
| Ambiguous (1st Tournament, "Three Cities Olympiad") | 1 |

Spend so far is **$0.411 of the $5 cap**. It matches OpenRouter's own figure for the key.

The pilot covered every kind of source:
- web pages (2nd–31st tournaments)
- Russian PDFs (32nd–48th)
- the TeX source (30th autumn)
- all 34 sets with diagrams

## What is unfinished

### 1. 285 sets not run

Extraction (no model, no cost) has already been run on all of them, so we know how they would fare.

- **198 would go straight through to translation:**
  - all 98 remaining Russian PDFs (32nd–48th)
  - 100 of the 187 remaining web-page sets
- **87 would stop at extraction.** All are web-page sets from the 4th–31st tournaments. A set stops for one or more of these reasons:

| Reason | Sets | Why it stops |
|---|---|---|
| No author line found for a problem | 47 | Early sheets often name no author, or put it in the heading. Printing an empty author could hide a misread line. |
| Points missing or inconsistent | 24 | e.g. part points in the heading disagree with the text (7th autumn: heading а 3, б 5; text а 3). |
| Underlined symbol | 20 | Old pages write ≥ and ≤ as an underlined > and <. The underline is lost as text, so the meaning would change. |
| Problem numbering not 1…N | 7 | Regional alternatives ("2 (Москва)"), repeated numbers. |
| Heading disagrees with the archive index | 7 | Round or variant on the page differs from the index link. |
| Formula drawn over several lines with characters | 9 | Fractions drawn with dashes in a `<PRE>` block. No reading of them is safe without a person. |
| Problem count differs from the inventory | 6 | The inventory's rough count and the extraction disagree. |
| Symbol-font characters | 5 | Maths symbols in a font that has no text meaning. |

These are deliberate stops: a set never reaches a PDF with a known doubt in it.

### 2. Ten sets waiting for a person

`python run.py review` lists them with the reasons. They fall into three groups.

**Source problems found at extraction (6 sets).**
- 06 spring basic senior: no author, underlined symbol
- 07 autumn advanced junior: part points disagree
- 09 spring basic senior: regional alternatives
- 12 autumn advanced senior: a formula drawn with characters
- 16 spring basic junior and senior: a point value missing

**The translation itself (2 sets).**
- 29 spring basic senior: a broken formula, from both the translator and the backup
- 46 spring advanced senior: a formula that didn't render

Disagreements over meaning no longer wait for a person. When the translator and the meaning check still disagree after the repair step, a third model settles it (`harness/arbiter.py`). That cleared 32 spring advanced senior and 46 autumn advanced senior.

**The page check (2 sets).**
- 46 autumn basic senior: a number missing from the page
- 44 autumn basic senior: its last page holds only the footer. A person looked at this one and it is fine; that decision still has to be recorded (see "How to continue", step 4).

### 3. The pilot PDFs stay in `pilot/` on purpose

`output/` holds only the four PDFs the spec asks for. The 52 pilot PDFs (49 passed every check; the rest are flagged sets that still rendered) are evidence that the same workflow handles the other source types, so they are kept apart. They could be rendered into `output/` later from their cached translations, at no cost, with `run.py run <set ids> --redo`.

### 4. Known limits

- **Controls cover only part of the archive.** Official English editions are recorded for the 37th tournament on (88 sets), plus 30th autumn advanced and the 31st autumn demo sets. Earlier sets are checked against the Russian only. The Toronto archive may hold more English editions; they have not been looked up.
- **No way yet to record a person's decision about one set.** `review.csv` records decisions about how sets are classified. A decision such as "44 autumn basic senior's layout is fine" or "problem 2 of the 9th spring is the Moscow alternative, keep both" has nowhere to go yet. So far, every such case has been settled by improving a rule and re-running.
- **Images in web pages are converted with `sips`, which is macOS only.** On another system those sets go to needs_review instead. Pillow would remove the dependency.
- **The backup translator is Gemini 2.5 Flash.** It is used only when Luna's version fails the code checks (one set today, 45th spring advanced senior).
- **The tie-break model (Claude Sonnet 5.5) has the last word on meaning.** Its ruling isn't reviewed again by another model, though a rewrite of its still has to pass every code check. Each ruling is recorded in the set's `qa.json` and named in the PDF footer, so a person can audit them. There have been two so far, and I agree with both.
- **The 1st Tournament** is one page with no papers split out. It needs a person to decide whether it belongs in the archive at all.

## How to continue

Every step reuses cached downloads and cached model answers, so re-running costs only what is new. Sets already `done` are skipped unless `--redo` is given. The budget guard reserves each call's worst-case cost before making it and stops at $4. Sets it doesn't reach stay `not_run`, ready for the next run.

**1. Run the rest of the archive:**

```bash
python run.py run --all
```

- **Done sets** (the demo and the pilot) are skipped and stay where they are.
- **The 198 clean sets** are translated, checked and rendered into `output/`.
- **The 87 blocked sets** stop at extraction at no cost.

Estimated cost: 198 sets × about $0.004 ≈ $0.80. Allowing for repairs and the meaning check, about $1 in all, which brings total spend to about $1.40. It takes about 15 minutes with 8 sets at a time.

**2. List what stopped, with reasons:**

```bash
python run.py review
```

**3. Fix whole groups by rule, largest first, then run again.**
- **Authors (47 sets):** decide when a missing author is acceptable, e.g. early sheets that name no authors at all. Record it as an info note, not a stop.
- **Points (24 sets):** compare the heading and text points against the official English edition where one exists.
- **Underlined symbols (20 sets):** convert an underlined `>` / `<` to ≥ / ≤, and test it on the pages already seen.

Each rule change gets a test and an entry in `DECISIONS.md`, and the same `run --all` command picks the sets up again. This is how the pilot went from 23 to 27 of 34 diagram sets passing.

**4. Settle what a rule can't, with a person.**
- formulas drawn with characters (9 sets)
- regional alternatives
- sources that disagree with themselves

The next piece to build is a decisions file read at extraction, like `review.csv` but per set. It would record what was decided, by whom, and why. The set then passes with that decision printed in its QA record, never silently.

**5. Check the spend against OpenRouter:**

```bash
python run.py spend
```

```bash
python run.py key-status
```

The two figures should match, as they do today.
