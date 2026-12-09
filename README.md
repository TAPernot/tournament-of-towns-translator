# Tournament of Towns: English problem sets

An agent and harness that turn the Russian problem sets of the Tournament of Towns archive (turgor.ru) into English PDFs. They keep the maths, numbers, conditions, problem numbers, points, authors and diagrams, and leave out solutions.

**Source material.** The problems belong to the Tournament of Towns and its organisers; the Russian originals are published at [turgor.ru](https://www.turgor.ru). The English PDFs here are unofficial machine translations made for this project. Copies of the source documents are not included: `manifest.csv` records each one's URL and hash, and a run fetches them again.

The four demo sets are the 31st Tournament, autumn 2009:

| Set | PDF |
|---|---|
| 18 Oct 2009, basic, classes 8–9 | `output/junior/basic/31-fall-basic-junior.pdf` |
| 18 Oct 2009, basic, classes 10–11 | `output/senior/basic/31-fall-basic-senior.pdf` |
| 25 Oct 2009, advanced, classes 8–9 | `output/junior/advanced/31-fall-advanced-junior.pdf` |
| 25 Oct 2009, advanced, classes 10–11 | `output/senior/advanced/31-fall-advanced-senior.pdf` |

They were made by the same workflow meant for the whole archive, with no hand edits. `output/` holds only these four.

## What's where

| | |
|---|---|
| `output/` | The four demo PDFs (the deliverables). |
| `manifest.csv` | Every item in the archive index, one row each: URLs, classification (round, basic/advanced, junior/senior, date), scope, source format, problem counts, source and output hashes, model, cost, status. |
| `QA.md` | The QA note: what was checked, how, and the results. |
| `REMAINING_WORK.md` | What is unfinished, and how the workflow continues. |
| `DECISIONS.md` | A dated log of every design decision, test and fix, with the reasons. |
| `logs/run_trace.jsonl` | One line per model call: time, set, step, model, prompt version, tokens, cost, cache hit. |
| `logs/inventory_report.md` | How the archive index was reconciled with the manifest. |
| `logs/needs_review.md` | Sets waiting for a person, with the reasons. |
| `logs/batches/` | One report per run: each set's result, time and spend. |
| `logs/comparisons/` | Side-by-side model and prompt comparisons (`run.py compare`). |
| `pilot/` | 52 trial PDFs from other years and source types. They show the same workflow on sets beyond the demo, and are kept out of `output/`. |
| `review/` | Pages for checking by hand: every set with a diagram (`review/diagrams/`) and the per-format spot check (`review/spot-check/`). |
| `controls.csv` | Official English editions, used only to check our translations, never as our text. |
| `review.csv` | Recorded human decisions about how unclear archive entries are classified. |
| `harness/` | The code (see below). |
| `prompts/` | Every prompt, versioned. |
| `tests/` | 149 tests; no network, no model calls. |

## Setup

macOS, Python 3.11.

```bash
brew install tectonic poppler
```

```bash
python3.11 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
cp .env.example .env
```

Then paste the OpenRouter key into `.env`. The key is read only from there: it never appears in the code, the logs, the caches or the PDFs, and `.env` is ignored by git.

- **Tectonic** compiles the LaTeX.
- **Poppler** (`pdftotext`, `pdftocairo`, `pdftoppm`) reads the source PDFs and crops diagrams.
- `sips` (built into macOS) converts web-page images. On another system, those few sets go to needs_review instead.

Check the setup without spending anything:

```bash
.venv/bin/python -m pytest -q
```

```bash
.venv/bin/python run.py translate 31-fall-basic-senior --fake
```

`--fake` (or `TOT_FAKE_LLM=1`) uses a stand-in model: no network, no spend.

## Run

```bash
.venv/bin/python run.py inventory
```

This crawls the archive index and writes `manifest.csv` and `logs/inventory_report.md`. It makes no model calls.

```bash
.venv/bin/python run.py run 31-fall-basic-junior 31-fall-basic-senior 31-fall-advanced-junior 31-fall-advanced-senior
```

This runs the demo sets end to end: extract, translate, check, render. Sets run 8 at a time (`--workers`).

```bash
.venv/bin/python run.py run --all
```

This runs every in-scope set in the manifest. It isn't needed in this period; REMAINING_WORK.md has the estimate (about $1 more).

`--output-root pilot` writes PDFs under another folder, for trial runs. The steps can also be run one at a time:

```bash
.venv/bin/python run.py extract 31-fall-basic-junior
```

```bash
.venv/bin/python run.py translate 31-fall-basic-junior
```

```bash
.venv/bin/python run.py render 31-fall-basic-junior
```

`render` only reads the saved translation, so it rebuilds a PDF without any model call. The demo PDFs come out byte for byte the same every time, so their hashes in the manifest can be checked.

## Resume and re-run

- **Sets already `done` are skipped** unless `--redo` is given. A stopped run continues where it left off.
- **Downloads are cached** in `cache/`, and **model replies** in `cache/llm/`. The cache key covers the model, the prompt version and the exact input. A re-run costs only what changed: an edited prompt or a new set. Cut-off or empty replies are never cached.
- **Every stage writes its result to disk** (`work/<set>/`), so a run can stop at any point and pick up from there.
- **Budget guard:** before each call, the harness reserves that call's worst-case cost. It stops at $4.00 (`TOT_BUDGET_LIMIT`), under the key's $5.00 hard cap, and works safely with several sets running at once. A set it doesn't reach stays `not_run`, ready for the next run.

`cache/` is not in git. Without it, `run` and `translate` call the models again; `render` doesn't need it.

## Inspect

```bash
.venv/bin/python run.py review
```

This lists the sets that need a person, with the reasons, and writes `logs/needs_review.md`.

```bash
.venv/bin/python run.py spend
```

```bash
.venv/bin/python run.py key-status
```

`spend` gives calls and spend from the trace. `key-status` asks OpenRouter for the key's usage; the two should match.

```bash
.venv/bin/python run.py compare 31-fall-basic-junior
```

This builds a side-by-side report of every saved translation of a set (`logs/comparisons/model_comparison_*.md`).

For one set, `work/<set>/` holds the files below. The source files and extracted text are created when you run the set; they are left out of this repository.

| File | What it is |
|---|---|
| `source.txt`, `source.pdf` | The Russian source as read |
| `extracted.json` | Problems, points, authors, round and date, diagrams, and any warnings |
| `source-page-N.png`, `figures/` | Page images sent to the translator (PDF sources), and cropped diagrams |
| `translations/` | Every attempt: each model, each prompt version, each repair |
| `translation.json` | The chosen translation, with its checks, attempts, repairs and tie-break rulings |
| `render/` | The `.tex`, the LaTeX log, page images, and `qa.json` (every post-render check, the hash, the status) |

## How a set is processed

```mermaid
flowchart TD
    A[Russian source<br/>web page, PDF or TeX] --> B["1 · Extract (code only)<br/>numbers, points, authors, date, diagrams"]
    B -->|doubtful source| R1[needs_review<br/>no cost]
    B --> C["2 · Translate<br/>gpt-6-luna, prompt v6<br/>+ page images for PDFs"]
    C --> D["3 · Code checks<br/>numbers, formulas, no Russian,<br/>official English control"]
    D -->|fail| E[Backup translator<br/>gemini-2.5-flash]
    E --> D2[Code checks]
    D2 -->|fail| R2[needs_review]
    D -->|pass| F
    D2 -->|pass| F["4 · Meaning check<br/>claude-haiku-5.5"]
    F -->|no flags| H
    F -->|flags| G["5 · Repair<br/>translator fixes or disagrees"]
    G -->|resolved| H
    G -->|still disputed| T["Tie-break<br/>claude-sonnet-5.5"]
    T --> H["6 · Render (LaTeX)"]
    H --> I["PDF checks<br/>every number, point, author;<br/>footer, no Russian, clean metadata"]
    I -->|pass| OK["done<br/>PDF + hash + cost in manifest"]
    I -->|fail| R3[needs_review]

    subgraph S ["Around every model call"]
        direction LR
        K[Cache] ~~~ L[Budget guard<br/>stops at $4] ~~~ M[Run trace<br/>model, tokens, cost]
    end
```

The numbered steps below match the chart.

1. **Extract (code only, no model).** The harness reads the Russian original: the web page, the PDF, or (30th autumn) the TeX source, compiled by the harness. Rules pull out each problem's number, points, author and text, plus the round and date, and diagrams are cropped from the source. If anything is doubtful, the set stops here as needs_review, at no cost.
2. **Translate.** The model gets the Russian text, and for PDFs also the page image, since formulas don't survive text extraction. It returns only the problem text, authors and notes. Numbers, points, dates and layout come from step 1, never from the model. Problems a senior paper shares with the junior paper are translated once.
3. **Code checks.** Every number and formula is kept, `$` signs are balanced, and there are no Russian letters or solution words. The problem count, points and numbers are compared with the official English edition where one exists. If these fail, the backup model translates the set.
4. **Meaning check.** A second model, from a different company, lines up every Russian phrase with its English and lists anything missing, added or changed.
5. **Repair.** Only the flagged problems are corrected, by the translator, which may disagree. If the two models still disagree, a third model decides. Its ruling is recorded and named in the PDF footer.
6. **Render and check the PDF.** LaTeX builds the page. The finished PDF is read back to confirm:
   - every problem number, point value, number and author is on the page
   - there is no Russian or raw LaTeX
   - the footer disclosure is on every page
   - no page holds only the footer
   - the PDF metadata is clean

   The manifest then records the hash, cost and status: `done` or `needs_review`.

Every PDF's footer says it is an unofficial translation of the Russian original, links to it, and names the models used. When there is a diagram, it says it was copied from the original.

## Models and prompts

| Role | Model | Prompt | Why |
|---|---|---|---|
| Translator | `openai/gpt-6-luna` | `prompts/v6/translate.md` | In a side-by-side test of four cheap models on the demo sets, it passed every check and matched the official editions. No other model was more faithful, and it was the cheapest (about $0.001–0.002 per set). |
| Backup translator | `google/gemini-2.5-flash` | same | Passed every test, fastest, different company, so an outage at one doesn't hit both. Used only when the translator's version fails the code checks. |
| Meaning check | `anthropic/claude-haiku-5.5` | `prompts/review/v2/review.md` | A third company, so the blind spots differ. Pairing each Russian phrase with its English caught 3 of 3 known errors; a yes/no question caught 0, even with a bigger model. |
| Repair | the translator | `prompts/repair/v1/repair.md` | Fixes only the flagged problems, instead of re-translating the whole set and risking new errors. |
| Tie-break | `anthropic/claude-sonnet-5.5` | `prompts/arbiter/v1/arbiter.md` | Stronger than the other two and takes neither side. Runs only when they still disagree (2 of 63 sets so far, about $0.007 each). |

Each prompt starts with a header: its purpose, input, output, safeguards and changelog. Older versions are kept, and every saved translation and trace line records the prompt version it used. The models and prompt versions can be changed with environment variables (`TOT_MODEL`, `TOT_PROMPT_VERSION`, …) without editing code.

The criteria were accurate, quick and cheap. Bigger models (Claude Sonnet, Gemini 3.8) were in the first comparison but were ruled out on cost for a full-archive run: they would have needed to be clearly more faithful, and they weren't. The tests and results are in DECISIONS.md.

## Cost

- **Spend so far: $0.411 of the $5.00 cap**, over all development, model comparisons and 63 sets. It matches OpenRouter's own usage figure for the key.
- **The four demo sets** cost $0.0026–$0.0041 each, including the meaning check (`cost_usd` in the manifest).
- **By step:**

| Step | Spend |
|---|---|
| Meaning check | $0.221 |
| Translation | $0.171 |
| Tie-break | $0.014 |
| Repair | $0.003 |
| Diagram descriptions (an approach tried and dropped) | $0.003 |

- **The whole archive** would come to about $1.40 in total. See REMAINING_WORK.md.

## What's unfinished

See [REMAINING_WORK.md](REMAINING_WORK.md). In short:
- 285 sets haven't been run. 198 of them would go straight through. 87 early web-page sets would stop for known source problems, such as missing authors, point values that disagree, and ≥ written as an underlined >.
- 10 sets that were run are waiting for a person, each with its reason.
