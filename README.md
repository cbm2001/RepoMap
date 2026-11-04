# RepoMap

Search Python library source code using natural-language questions and BM25 or seeded random retrieval.

## Current state

- Five frozen corpora: Flask, Requests, HTTPX, Click, and FastAPI.
- 2,767 code chunks from 135 Python files and 60,406 source lines; no extraction failures.
- Active retrieval uses `rank-bm25==0.2.2` with BM25Okapi defaults (k1=1.5, b=0.75, epsilon=0.25).
- 50 documentation-grounded questions, with two development and eight test questions per library.
- Active annotation subset: 40 questions, 50 candidates each, divided between Annotators 1 and 2 (1,000 items each).
- AI draft grades and reasons exist for all 2,000 tasks. They remain provisional; numbered human-review journals are separate.

Semantic retrieval, hybrid pooling, judgment reconciliation, and final metrics remain future work. Do not use held-out rankings or judgments for tuning. Draft coverage is not completion of human annotation.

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

AI drafts were generated in chat from AST-derived synopses with targeted source checks, rather than exhaustive line-by-line reading of every chunk. The source inputs and explicit decisions are retained for reproducibility. `export_ai_drafts.py` can regenerate draft exports from those decisions; it does not independently re-grade them. Do not describe numbered assignments as two independent human judgments, or count unjudged candidates as grade zero. New semantic/hybrid candidates may require additional review before formal comparison.

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe validate_questions.py
```

Tests cover extraction ranges and determinism, tokenization and retrieval, repository isolation, development-only search, annotation identity and resume behavior, and suggestion validation. Final nDCG@10, MRR@10, and Recall@10 comparisons wait for a shared relevance pool across the proposed retrieval methods.
