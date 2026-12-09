# QA note

What was checked, how, and with what result. The status of 10 Nov 2026. The reasoning behind each check is in DECISIONS.md; the run trace is `logs/run_trace.jsonl`.

## Summary

- **All four demo PDFs are `done`.** Every automatic check passed, and each was inspected by hand, page by page, against the Russian original.
- **Re-rendered with the final code on 10 Nov,** all four come out byte-identical to the delivered files. The manifest's hashes therefore identify them exactly.
- **Every source format was compared with the original by a person** on at least one problem:
  - web page
  - 2009 PDF
  - 30th autumn TeX
  - 37th–48th Russian PDF
- **The inventory accounts for every link in the archive index.**
- **Spend:** $0.411 of the $5 cap. It matches OpenRouter's own figure for the key.
- **Run so far:** 63 sets across all source types, the 4 demo sets plus 59 in the pilot. 53 passed every check and 10 wait for a person, each with a stated reason.

## 1. The four demo sets

| Set | Pages | Points (from the Russian) | Translator | Checks | Cost | SHA-256 (first 12) |
|---|---|---|---|---|---|---|
| 31-fall-basic-junior | 1 | 3 4 4 5 5 | gpt-6-luna, prompt v6 | all pass | $0.0040 | `6f330ad29da4` |
| 31-fall-basic-senior | 1 | 4 4 4 4 5 | gpt-6-luna, prompt v6 | all pass | $0.0026 | `282e18589625` |
| 31-fall-advanced-junior | 1 | 4 6 6 6 9 10 14 | gpt-6-luna, prompt v6 | all pass | $0.0035 | `81f2a5b1bcb5` |
| 31-fall-advanced-senior | 2 | 4 6 7 9 9 12 14 | gpt-6-luna, prompt v6 | all pass | $0.0041 | `928afb996938` |

All four were translated on the first attempt by the main model: no backup model, no repair, no tie-break. Problems a senior paper shares with the junior paper were translated once and reused (senior basic 1, senior advanced 6).

**Inspected by hand against the Russian, page by page.** These were checked:
- superscripts, ∥ and ≠
- the line breaks in junior basic problem 3, which follow the source
- the two errors the meaning check was built to catch: "vertex to vertex" (junior basic 3) and "with a total of n factors" (senior advanced 4)
- names written as in the source (Olya, not Olga)
- authors, points and dates

**Against the official English editions** (Toronto archive, used only as controls): the problem count and numbers match. The official editions are free adaptations, so some differences come from the editions themselves, not from us. These are recorded as known differences, not flags:
- **Points:** the official A-level points differ (junior 4 6 6 6 8 9 12; senior 4 6 7 8 8 10 11). Ours are taken from the Russian sheet, and the Russian points were checked by hand on the source page.
- **Numbers:** the official editions add or drop some, such as "the other 9 jars".
- **A condition:** the official senior basic problem 1 leaves out the "good code" condition.

The Russian is always the reference for meaning.

## 2. Checks applied to every set

**At extraction (code, no model).** The set stops if any of these hold:
- problem numbers aren't 1…N
- a point value is missing, or part points disagree
- an author can't be found
- the round, level or date disagrees with the archive index
- the problem count disagrees with the inventory
- the source has an underlined symbol, Symbol-font characters, or a formula drawn over several lines with characters

**On the translation (code).**
- every number in the Russian is in the English, counted by occurrence
- formulas are balanced, with no mangled LaTeX
- no Russian letters are left
- authors are present
- no solution, hint or answer words
- the length is in proportion to the Russian

**Against the official English edition, where one exists** (94 sets): the problem count, the points, and the numbers in each problem. Differences that already exist between the Russian and the official edition are separated out, so only differences our translation adds are flagged.

**Meaning check** (Claude Haiku 5.5, a different company from the translator): it pairs every Russian phrase with its English and lists anything missing, added or changed. A failed or unreadable review counts as a flag, never as a pass.

**Repair and tie-break.** Flagged problems are corrected by the translator, which may disagree. If the two models still disagree, Claude Sonnet 5.5 rules. Its ruling is recorded in `qa.json` and named in the PDF footer.

**On the finished PDF** (read back from the file):
- every problem number, point value, number and author is on the page
- the scoring rule and the source link are present
- the disclosure footer is on every page
- no page holds only the footer
- there are no Russian letters, no raw LaTeX, and no missing glyphs or overfull lines
- no solution words that aren't in the source
- the PDF metadata is clean: empty author, the disclosure in the subject, and no key, user name or local paths anywhere in the file

**Diagrams.**
- every diagram is matched to its problem
- every problem whose text mentions a figure has one
- copied diagrams contain no Russian text, hidden text included
- Russian labels in character drawings are mapped to the letters the translation uses

## 3. Comparison with the original, by a person, per source format

| Source format | Set and problem | Result |
|---|---|---|
| Web page (fixed-width text) | 31st autumn basic junior 3 | Faithful, after prompt v6 and the meaning check fixed "vertex to vertex" (DECISIONS.md, 9 Nov) |
| PDF, 2009 (both levels in one file) | 31st autumn advanced senior 4 | Faithful, after "n factors in total" was restored (DECISIONS.md, 9 Nov) |
| TeX source, compiled by the harness | 30th autumn advanced junior 5 | Faithful; the fraction ½ was taken correctly from the page image (`review/spot-check/`) |
| Russian PDF, 37th–48th | 44th autumn advanced junior 5 | Faithful; the diagram was copied whole, with all its labels (`review/spot-check/`) |

All 31 sets with diagrams that were run were also checked by eye: the English page beside the Russian page each diagram came from (`review/diagrams/all-diagram-sets.pdf`). This found and fixed:
- a shifted first row in a character drawing
- diagram labels running into the Russian text
- a crop that caught the edge of an author line

## 4. Inventory reconciliation

`logs/inventory_report.md` reconciles the archive index with the manifest automatically:
- **Links:** 332 links inside tournament entries, every one accounted for. 17 navigation links are ignored.
- **Manifest rows:** 361 in total.
  - 348 in-scope written problem sets
  - 12 excluded: 7 oral rounds, 4 solutions files, 1 Moscow-only alternative paper
  - 1 ambiguous: the 1st Tournament, a single "Three Cities Olympiad" page with no papers split out
- **Classification:**
  - 324 rows from the index wording and page headings
  - 24 by stated rules (single round; an unlabelled main paper is advanced)
  - 6 by recorded human decisions (`review.csv`)
  - 5 where a fault on the website was worked around: anchors missing, misnamed, or typed with Cyrillic look-alike letters
- **Duplicates:** two levels in one PDF are recorded as a shared file (`combined_file`), not as duplicates. The 4th Tournament's basic paper reuses problems 1–3 of the advanced paper; it is recorded with 2 problems of its own.

The report's status counts date from the inventory run; the manifest has the current ones.

## 5. Pilot beyond the demo

Beyond the demo, 59 sets were run into `pilot/`:
- web pages from the 2nd–31st tournaments
- Russian PDFs from the 32nd–48th
- the 30th autumn TeX
- all 34 sets with diagrams

49 passed every check. These 10 wait for a person (`python run.py review`, `logs/needs_review.md`):

| Set | Stopped at | Reason |
|---|---|---|
| 06 spring basic senior | extraction | no author for problem 4; underlined symbols |
| 07 autumn advanced junior | extraction | part points in the heading (3, 5) disagree with the text (3) |
| 09 spring basic senior | extraction | regional alternatives: numbering 1, 2, 2, 3, 3, 4 |
| 12 autumn advanced senior | extraction | a formula drawn over several lines with characters |
| 16 spring basic junior | extraction | no point value for problem 4 |
| 16 spring basic senior | extraction | no point value for problem 3 |
| 29 spring basic senior | translation | a broken formula from both the translator and the backup |
| 46 spring advanced senior | PDF check | a formula did not render |
| 46 autumn basic senior | PDF check | a number in problem 3 is not found on the page |
| 44 autumn basic senior | PDF check | its second page holds only the last line of problem 5, its author and the footer. **Checked by a person on 10 Nov: the layout is fine.** There is nowhere yet to record this decision so that the set passes (REMAINING_WORK.md). |

**Problems found by the pilot and fixed by rule,** each with a test and a DECISIONS.md entry:
- false number alarms against the official editions: "two" and "twos", "nonagon" for "9-gon"
- diagram labels in the Russian text
- authors read wrongly
- missing problem counts

## 6. Run trace and spend

`logs/run_trace.jsonl` has one line per model call: time, set, step, model, prompt version, tokens, cost, cache hit, and OpenRouter's generation id. The cost recorded is OpenRouter's own figure for each call.

| | |
|---|---|
| Recorded spend (`run.py spend`) | $0.4111 |
| OpenRouter usage for the key (`run.py key-status`) | $0.4111 |
| Safety limit / hard cap | $4.00 / $5.00 |

**By model:**

| Model | Paid calls | Spend |
|---|---|---|
| anthropic/claude-haiku-5.5 (meaning check) | 89 | $0.187 |
| openai/gpt-6-luna (translator, repair) | 90 | $0.099 |
| anthropic/claude-sonnet-5.5 (tie-break; earlier tests) | 7 | $0.064 |
| google/gemini-2.5-flash (backup) | 16 | $0.038 |
| deepseek/deepseek-v4.1-flash (comparison only) | 6 | $0.015 |
| google/gemini-3.8-flash (comparison only) | 1 | $0.008 |

Spend covers all development: model comparisons, prompt versions, reviewer tests, the pilot and the demo.

## 7. Disclosure and safety

- **The footer of every PDF** says it is an unofficial translation of the Russian original, links to it, names the models and prompt version, and says that numbers, points and dates come from the source by code. Where they apply, it also says that a tie-break model decided a disagreement and that diagrams are copied.
- **Official English editions are used only as checks.** No text from them reaches a PDF.
- **No hand edits.** Every PDF comes from the workflow, and re-rendering gives the same bytes.
- **The API key** is read only from `.env` (ignored by git). It is not in the code, git history, logs, caches or PDFs; each was scanned before committing.
- **Solutions are excluded:** solutions files are out of scope, and solution, hint and answer words are checked for in both the translation and the finished page.
