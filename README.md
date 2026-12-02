# RepoMap

Search Python library source code using natural-language questions and BM25, seeded random, semantic, or hybrid retrieval.

## Collaborator quick start: annotate the new pairs

Clone or pull this repository, open a terminal in `RepoMap`, and use Python 3.10 or newer.
The new tasks include their full source code. Annotation needs no pip packages, model downloads,
or library checkouts. Annotator 1 has 119 new pairs and Annotator 2 has 98.

For Annotator 2, run the commands below. Replace **every** `2` in the commands with `1` for the other assignment.

```text
python -X utf8 check_setup.py --annotator 2
python -X utf8 annotate.py --annotator 2 --tasks data/annotation/pools/expanded_v4/annotator_2.new.tasks.jsonl --journal data/annotation/judgments/annotator_2.expanded_v4.jsonl --status
python -X utf8 annotate.py --annotator 2 --tasks data/annotation/pools/expanded_v4/annotator_2.new.tasks.jsonl --journal data/annotation/judgments/annotator_2.expanded_v4.jsonl
```

Enter 0-4 for a grade, add an optional reason, use `u` for uncertainty, `s` to skip, and `q` to stop.
Repeat the last command to resume. The display includes your position and remaining count.
Each reviewer writes to their own numbered `expanded_v4` journal. Evaluation discovers those
journals automatically and joins reviews by stable task ID. Keep the original draft and audit files.

Pull before beginning a session. Commit and push your own numbered journal when you finish.
A separate branch and pull request can be used if both reviewers are working at once.
The default annotation command without `--tasks` opens the original assignment, so use the
explicit commands above for these new pairs.

The handoff was tested in an isolated copy with LF line endings and a fresh Python environment.
Both numbered annotation workflows passed start/save/quit/resume checks before installing any
project packages. Installing `requirements.txt` then passed all 33 tests, BM25/random search,
and evaluation coverage checks. The optional semantic model stack was exercised in the local
semantic environment; its large downloads were not repeated in the isolated baseline environment.

## Semantic search and local demo

The optional semantic environment uses Python 3.10 and the versions in `requirements-semantic.txt`.
Create a fresh environment with Python 3.10 and install that file. Use the commands below for a standalone installation.
The baseline `.venv` continues to support BM25, random retrieval, and annotation.

```powershell
py -3.10 -m venv .venv-semantic
.\.venv-semantic\Scripts\python.exe -m pip install -r requirements-semantic.txt
.\.venv-semantic\Scripts\python.exe search.py --repository flask --method semantic --question "How does Flask check whether a session cookie is too old?"
.\.venv-semantic\Scripts\python.exe search.py --repository flask --method hybrid --question "How does Flask check whether a session cookie is too old?"
.\.venv-semantic\Scripts\python.exe serve.py
```

On macOS/Linux, use `python3.10 -m venv .venv-semantic` and
`.venv-semantic/bin/python` in place of the Windows interpreter path above.
The first semantic search downloads the pinned public encoder if it is absent from the Hugging Face
cache, then builds local embeddings. The optional explanation downloads a separate pinned model.
Internet access and disk space for PyTorch and model weights are needed for this optional setup.
The application runs on CPU. Existing extracted corpora are sufficient for search and scoring.

Open `http://127.0.0.1:8765` after the server starts. The demo provides all four search methods,
full retrieved chunks, evidence excerpts, and GitHub links pinned to the corpus commits.
The optional explanation checkbox runs `google/flan-t5-base` locally on the highest-ranked implementation
excerpt. The local model can produce generic or incomplete explanations. Its output is an experimental draft to check against the cited evidence. Retrieval metrics
evaluate the code ranking separately from this explanation.

`config/retrieval.json` pins `sentence-transformers/msmarco-MiniLM-L12-cos-v5` to a full model
revision. This is a practical pretrained semantic-search baseline, trained on natural-language
passages. We chose it from the locally cached models before running semantic evaluation.
The model's 384-token context uses up to 64 metadata tokens plus source windows of 256 tokens
with a 224-token stride. Every source token is covered. A chunk's semantic score is its maximum
cosine similarity across windows. This avoids truncating long classes to their opening text,
but larger chunks have more windows that could match. The original AST chunks and IDs stay the
retrieval/evaluation units. Hybrid retrieval uses equal-weight reciprocal rank fusion over
the top 50 BM25 and semantic chunks, with constant 60. These settings were fixed without test tuning.

Embeddings are cached under ignored `data/embeddings/`, keyed by corpus content, model revision,
implementation, and package versions. A fresh clone recomputes them. Query latency includes
question encoding and ranking, and excludes model loading and code embedding. Saved historical
BM25/random latency comes from its original execution, so cross-environment timing is descriptive.

Saved runs and the expanded pool are included in the handoff. Reproduction commands below create
new snapshots and refuse existing output paths. In a fresh clone, use unique output paths rather
than overwriting the committed runs. For example, add `--output data/runs/four_methods.local.jsonl`
to `run_retrieval.py`, and give `expand_pool.py` a new `--output` directory.

The original commands used to create the saved snapshots are shown below:

```powershell
.\.venv-semantic\Scripts\python.exe run_retrieval.py --split development
.\.venv-semantic\Scripts\python.exe run_retrieval.py --split all
.\.venv-semantic\Scripts\python.exe expand_pool.py --runs data/runs/four_methods.all.jsonl
.\.venv-semantic\Scripts\python.exe evaluate.py --runs data/runs/four_methods.all.jsonl --pool data/annotation/pools/expanded_v4 --coverage --output data/runs/four_methods.coverage.json --export-judgments data/annotation/consolidated.expanded_v4.jsonl
```

The versioned expanded pool preserves the original 50 candidates per question and adds all
new top-ten pairs from the four methods. Assignment ownership and stable IDs are preserved.
`annotator_1.new.tasks.jsonl` and `annotator_2.new.tasks.jsonl` contain only the added review tasks: 119 and 98 respectively. The original annotation settings retain the original assignment files; use explicit task paths to review the additions.
Use `annotate.py --tasks <that-file> --annotator 1` (or 2) to grade them. Unknown pairs stay
unjudged. The coverage report lists missing grades before a complete comparison is attempted.

Judgment consolidation validates question/source identity and grades, takes the latest entry
per reviewer, rejects conflicting human grades, and applies the separate guided-audit overrides
after the ordinary journals. AI-generated labels and human audit/review provenance are retained. Original
historical baseline result files precede this consolidation change. Write new metric outputs:

```powershell
.\.venv-semantic\Scripts\python.exe evaluate.py --runs data/runs/four_methods.all.jsonl --pool data/annotation/pools/expanded_v4 --split test --output data/runs/four_methods.test.metrics.json --figure data/runs/four_methods.test.metrics.png
```

Scoring refuses unjudged retrieved or pooled chunks. Complete new judgments before running the
final command. Recall and ideal nDCG rankings are computed against the shared pool. Expansion
can change those denominators, so every method must be rescored against the same pool.

## Current state

The original 2,000 labels are fixed as `original_v1` under
`config/label_policy.json`. All 20 guided-audit decisions are included (eight
correct the AI grades). Current exports call the machine-origin labels
`ai_generated`; fixed labels are not a claim of full human validation.
Historical suggestion files retain their original names and provenance.

- Five frozen corpora: Flask, Requests, HTTPX, Click, and FastAPI.
- 2,767 code chunks from 135 Python files and 60,406 source lines; no extraction failures.
- Lexical retrieval uses `rank-bm25==0.2.2` with BM25Okapi defaults (k1=1.5, b=0.75, epsilon=0.25).
- 50 documentation-grounded questions, with two development and eight test questions per library.
- Original annotation subset: 40 questions, 50 candidates each, divided between Annotators 1 and 2 (1,000 items each). The expanded shared pool adds 217 pairs, giving 2,217 total (50-62 per question).
- Original AI-generated labels cover 2,000 pairs. Current consolidation contains 1,969 AI-generated labels, 130 human reviews (including Annotator 1's 119 new pairs), 20 guided-audit decisions, and 98 unjudged pairs assigned to Annotator 2.

Semantic retrieval, rank fusion, pool expansion, judgment consolidation, and the local cited-evidence demo are implemented. Complete the expanded-pool review before reporting the final four-method comparison. Do not use held-out rankings or judgments for tuning. AI label coverage is not completion of human annotation.

Source-backed writing notes and selected development examples are in
[reports/data_and_methods_notes.md](reports/data_and_methods_notes.md) and
[reports/development_error_analysis.md](reports/development_error_analysis.md).
These are AI-assisted working materials for the team's own writing, not final results.

With `serve.py` running locally, reproduce the pilot-only integration checks:

```powershell
.\.venv-semantic\Scripts\python.exe review_demo.py
```

This requires the frozen Flask checkout to validate source lines, and saves
`reports/demo_checks.json`. It checks citation integrity separately from explanation
quality; it does not grade or change annotation files or run held-out questions.

## Setup

Run commands in this directory using Python 3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

The environment, downloaded repositories, Python caches, local `.env` files, and history folders are ignored by Git.

## Files to keep in Git

- Python scripts, tests, and `requirements.txt`.
- `config/`: pinned repository URLs, commits and licenses, frozen questions, annotation configuration, and pooling keywords.
- `data/chunks/`: extracted source, collection statistics, and error logs.
- `data/runs/`: current package development results and original package pilot results.
- `data/annotation/pools/reduced_v3/`: active tasks, assignments, calibration, and private selection provenance.
- `data/annotation/judgments/`: saved human reviews for Annotators 1 and 2.
- Numbered AI draft exports, canonical `llm_suggestions.jsonl`, draft summary, and source-review inputs under `data/annotation/llm_batches/source_review/`.

The numbered AI exports contain only `grade` and `reason`, in the order of each numbered task file. The canonical suggestions file retains task IDs and model provenance needed to join these records correctly. See [ANNOTATION_GUIDE.md](ANNOTATION_GUIDE.md).

## Frozen source acquisition and extraction

`config/repositories.json` is authoritative for each checkout path, source directory, full commit, and license. Recreate all checkouts from that manifest:

```powershell
$manifest = Get-Content config/repositories.json -Raw | ConvertFrom-Json
foreach ($repo in $manifest.repositories) {
    git clone $repo.url $repo.checkout_path
    git -C $repo.checkout_path checkout --detach $repo.commit
}
foreach ($repo in $manifest.repositories) {
    .\.venv\Scripts\python.exe extract.py --repository $repo.name
}
```

Use these clone commands only when the checkout paths do not already exist. Keep the recorded commits fixed. The collected libraries are read as source, never installed, imported, or executed by the pipeline.

The AST extractor emits definitions once, including decorators, nested definitions, async functions, methods, full classes, and remaining module-level source ranges. Full classes and enclosing definitions intentionally overlap nested chunks. Module fragments need not be standalone executable programs. Each chunk includes its stable ID, repository, commit, path, qualified name, type, inclusive line range, and original text. Changed checkouts or mismatched commits are rejected; parse/read failures are logged and cause a nonzero exit.

## Search and baseline runs

```powershell
.\.venv\Scripts\python.exe search.py --repository flask --question "How does Flask check whether a session cookie is too old?"
.\.venv\Scripts\python.exe search.py --repository flask --question "How does Flask check whether a session cookie is too old?" --method random --seed 42
.\.venv\Scripts\python.exe run_pilots.py
.\.venv\Scripts\python.exe run_development.py
```

Both methods search only the selected repository and return ten unique chunks by default, with full metadata. BM25 indexes source, paths, and qualified names. Tokenization lowercases identifiers and adds snake_case/camelCase components; comments and docstrings remain, with no stemming or stopword removal. BM25 ties use chunk IDs. Random sampling is without replacement; its effective seed depends on the recorded seed, repository, and exact question. Random scores are null.

Search previews show the first 12 source lines by default; `--preview-lines` changes this, and `--output path.json` saves full results. Reported query latency excludes corpus loading, indexing, and output.

The development runner searches only the ten development questions, saving 20 runs in `data/runs/development_baselines.v2.package_bm25.jsonl`. It records versions, settings, commits, and input/code hashes. Rankings reproduce; timestamps and timing vary. The pilot runner writes six runs to `data/runs/pilot_baselines.package_bm25.jsonl`; `pilot_baselines.jsonl` preserves the original package pilot output. Pilots are outside the formal question set.

## Questions and annotation

The frozen version-2 question bank has ten questions per library: four feature-location, five behavior, and one named-error question. They are synthetic documentation-based scenarios, not collected user reports. Each has a pinned documentation source and excerpt checksum. The fixed development/test split uses seed 42; saved assignments are authoritative. Documentation grounding does not itself establish source relevance or complete answerability.

```powershell
.\.venv\Scripts\python.exe validate_questions.py
.\.venv\Scripts\python.exe annotate.py --annotator 1 --status
.\.venv\Scripts\python.exe annotate.py --annotator 1
```

Use `2` for the other reviewer. The interface shows progress and remaining items. After checking the code, `a` accepts the draft, `0`-`4` overrides it, `u` flags uncertainty, `s` skips, and `q` stops. Existing human reviews resume by task ID.

The reduced subset preserves previously judged pairs and top-ten candidates from random, earlier homework BM25, and current package BM25. Compact selection provenance is retained in the active pool's `private/` directory; superseded full pools and implementation backups have been removed. This directory separation hides method/rank information from ordinary review commands but is not access control.

AI-generated labels were generated in chat from AST-derived synopses with targeted source checks, rather than exhaustive line-by-line reading of every chunk. The source inputs and explicit decisions are retained for reproducibility. `export_ai_drafts.py` can regenerate draft exports from those decisions; it does not independently re-grade them. Do not describe numbered assignments as two independent human judgments, or count unjudged candidates as grade zero. New semantic/hybrid candidates may require additional review before formal comparison.

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe validate_questions.py
```

Tests cover extraction ranges and determinism, tokenization and retrieval, repository isolation, development-only search, annotation identity and resume behavior, and suggestion validation. Final nDCG@10, MRR@10, and Recall@10 comparisons wait for a shared relevance pool across the proposed retrieval methods.
