# RepoMap

Repository search for natural-language questions about Python codebases.
The first milestone is reproducible source acquisition, followed by code
extraction and random/BM25 retrieval. Semantic retrieval, hybrid fusion,
relevance judging, and answer generation come later.

## Current stage: formal questions drafted; no formal retrieval yet

- Created an independent Python 3.12.7 environment in `.venv`.
- Installed and pinned BM25 and NumPy in `requirements.txt`.
- Downloaded Flask, Requests, HTTPX, Click, and FastAPI at the full commits recorded in
  `config/repositories.json` in detached HEAD mode.
- Confirmed each license from package metadata and its license file.
- Inspected source only; the collected libraries are not installed or executed.
- Implemented and verified extraction and BM25/random search for all five repositories.
- Saved baseline results for the three Flask pilot questions.
- Revised the 50 documentation-based formal questions for newcomers (version 2),
  preserving the original development/test split and archiving version 1.
  No retrieval has been run on these questions. Relevance judgments and formal
  evaluation metrics are not implemented yet.

Run the following PowerShell commands from the RepoMap directory. Activation
is optional; the explicit interpreter path ensures the correct environment.

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
```

To recreate the environment with Python 3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Frozen source data

The repository manifest is the source of truth. The checkout is ignored by
Git; retain the manifest to reproduce it. Do not pull new commits into the
frozen dataset. To recreate the Flask checkout in a fresh project copy:

```powershell
git clone https://github.com/pallets/flask.git data/repos/flask
git -C data/repos/flask checkout --detach d086db856be187255b8ec61ef409357393020f32
git -C data/repos/flask rev-parse HEAD
```

The final command must match the manifest's commit. Index only Python files
under `data/repos/flask/src/flask`, excluding tests, documentation, and examples.
Recompute collection counts after extraction; the proposal's counts are not
verified for this snapshot.

## Where our data lives

These are libraries that other developers use to build applications. Our
dataset is the implementation of the libraries themselves.

- Flask: `data/repos/flask/src/flask` — web application behavior, requests, and sessions.
- Requests: `data/repos/requests/src/requests` — sending HTTP requests and managing responses.
- HTTPX: `data/repos/httpx/httpx` — synchronous and asynchronous HTTP clients.
- Click: `data/repos/click/src/click` — command-line commands, arguments, and options.
- FastAPI: `data/repos/fastapi/fastapi` — API routes, parameter handling, and dependency injection.

Each downloaded repository also contains documentation and tests. Those are
not part of the retrieval corpus: the source_directory in the manifest defines
the code we will index. Documentation and issue titles may later inform questions.
To recreate another checkout, use its URL and full commit from the manifest
with the same clone/checkout commands shown for Flask above.

## First source walkthrough: sessions.py

Open `data/repos/flask/src/flask/sessions.py`, lines 323-335:
`SecureCookieSessionInterface.open_session`.

1. Input: the Flask application configuration and an incoming request.
2. Obtain the signing serializer. Without one, return `None`.
3. Read the configured session cookie. Without a cookie, return an empty session.
4. Convert the configured session lifetime into seconds (`max_age`).
5. Pass the cookie and `max_age` to the serializer's `loads` method. Flask
   delegates signature and age validation to this external dependency.
6. On success, wrap the loaded data in a session object. On `BadSignature`,
   return an empty session. This method does not itself distinguish the reasons
   for that exception.

This illustrates the future retrieval unit: a question about session lifetime
should lead a reader to this method, its file, and these exact source lines.
The external serializer implementation is outside this Flask-only corpus.
This is a source walkthrough, not a measured retrieval result or relevance label.

## Extracting source into chunks

```powershell
.\.venv\Scripts\python.exe extract.py --repository flask
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Input: the frozen checkout and repository manifest. Output:

- `data/chunks/flask.jsonl`: one code chunk per JSON line.
- `data/chunks/flask.errors.jsonl`: parse/read failures; empty on this run.
- `data/chunks/flask.stats.json`: counts and extraction policy.

The Flask run parsed all 24 Python files (9,507 source lines), producing
482 chunks: 53 classes, 101 functions, 288 methods, and 40 module-code
ranges. Source lines count each file once, independently of chunk overlap.
The same extractor produced 355 chunks for Requests, 570 for HTTPX, 723 for
Click, and 637 for FastAPI. Across all five repositories: 135 Python files,
60,406 source lines, and 2,767 chunks, with no parse/read failures.
These are measured snapshot counts; FastAPI's line count differs from the
proposal. All five outputs passed source-range, unique-ID, repository/commit,
and byte-identical repeated-run checks.
Full classes and enclosing functions overlap their nested definitions.
Blank-only module ranges are omitted. Remaining module ranges can contain
partial control-flow blocks; they are source excerpts, not standalone programs.

Every record includes its stable chunk ID, repository, commit, file path,
qualified name, enclosing class, chunk type, one-based inclusive line range,
and source text. IDs include the commit and source location, so repeated
names such as a property's getter and setter remain distinct. Original file
encodings are decoded and line endings are preserved in the stored text.

The extractor refuses changed checkouts or commit mismatches. Files that
cannot be parsed are logged and skipped; a run with failures exits with a
nonzero status and reports partial extraction. Do not use a partial corpus
without reviewing its errors. Repeated Flask runs produced identical output
bytes; every saved chunk was checked against its source line range.

## Next guided session

Review the formal question wording and its documentation sources together.
Do not inspect held-out test rankings while selecting retrieval configurations.

Three documentation-based Flask pilot questions are saved in
`config/pilot_questions.json`, before any retrieval runs. They cover how a
behavior works, where a feature is implemented, and locating a named function.
Each includes its documentation source at the frozen commit. They have no
relevance labels yet. They are exploratory: the session source was already
inspected in the walkthrough. Keep all three outside the eventual 50-question
development/test evaluation set.

## Searching the chunks

```powershell
.\.venv\Scripts\python.exe search.py --repository flask --question "How does Flask check whether a session cookie is too old?"
.\.venv\Scripts\python.exe search.py --repository flask --question "Where is register_error_handler implemented?" --output data/runs/example.json
.\.venv\Scripts\python.exe search.py --repository flask --question "Where is register_error_handler implemented?" --method random --seed 42
.\.venv\Scripts\python.exe run_pilots.py
```

BM25 indexes file paths, qualified names, and original source including comments
and docstrings. The same tokenizer is applied to questions: keep identifier
tokens, add snake_case/camelCase components, and lowercase. There is no stemming
or stopword removal. `BM25Okapi` uses the package defaults: k1=1.5, b=0.75,
epsilon=0.25. Scores rank lexical matches; they are not relevance probabilities.

The API is `RepositorySearch(repository).search(question, k=10,
method='bm25', seed=42)`. Both methods return an envelope containing ranked
chunks with full source and metadata. Random retrieval samples without
replacement; its effective seed combines seed, repository, and exact question.
Its scores are null because sampling does not compute relevance scores.
Scores tied under BM25 are ordered by chunk ID. Unknown query terms produce
zero scores; the CLI explicitly identifies queries with no indexed tokens.

The CLI displays the first 12 lines of each result by default. Use
`--preview-lines` to adjust that and `--output` to save full source in JSON.
Each query builds a repository-specific in-memory index. Reported retrieval
latency excludes corpus loading, index construction, and printing/writing.
The pilot runner reuses the index across its queries and saves all six runs
(three questions, two methods) in `data/runs/pilot_baselines.jsonl`.
Re-running overwrites that pilot output; rankings reproduce, timings vary.

The collected library source is never imported or executed during search.
The automated tests cover identifier splitting, known-function retrieval,
repository isolation, score ordering, repeatable rankings, random sampling,
no-match queries, and invalid inputs. Both methods were also checked on all
five corpora for ten unique results from the selected repository.

## Formal question set

`config/evaluation_questions.json` contains version 2 of the 50 drafted questions:
ten per repository, each with four feature-location questions, five behavior
questions, and one named-error question. Nine questions per repository describe
a task or observed behavior without naming a target implementation function.
The remaining question uses an exception name a developer could encounter.
These are synthetic documentation-based scenarios, not real user reports.
Each records the repository commit and
a documentation path, section, inclusive line range, pinned GitHub link, and
excerpt checksum. All sources are from the downloaded repositories' documentation;
no GitHub issue titles were needed for this draft.

The fixed split has two development and eight test questions per repository.
It was selected with `random.Random(42)`, sampling two indices per repository
in manifest order. Saved assignments are authoritative. This is a small,
query-level split: related behaviors can appear on both sides, so it does not
establish generalization to entirely unseen code features.

```powershell
.\.venv\Scripts\python.exe validate_questions.py
.\.venv\Scripts\python.exe validate_questions.py --show-questions --repository flask
```

The validator checks the frozen file checksum, 50 unique questions, split
reproduction, type coverage, exclusion of exact pilot duplicates, repository
commits, and all 50 documentation excerpts. It performs no retrieval and does
not prove that each question has a fully answerable in-corpus implementation.
Some behavior is delegated to external dependencies; later relevance review
must identify the library's own implementation or delegation and note missing
external evidence.

The checksum in `config/evaluation_questions.sha256` records active version 2.
The original draft and its checksum are preserved as
`config/evaluation_questions.v1.json` and
`config/evaluation_questions.v1.sha256`. Version 2 changes the wording and
reclassifies five questions from named-function lookup to behavior; it preserves
all IDs, repository commits, source evidence, and split assignments. Neither
version has been used for formal retrieval. The change follows user feedback
about newcomer realism, without inspecting formal search results.
Wording remains a draft for human review; explicitly version and record any
changes before formal runs rather than silently changing this file. Questions
were written before running retrieval on them; previous pilot experiments are
documented separately and are not a blind evaluation.

There are no relevance labels, gold chunk IDs, or measured identifier-overlap
categories yet. `identifier_overlap` is null until relevant source units are
identified. Documentation grounding is not a substitute for source-based labels.
Later, pool all four retrieval methods for common relevance judgments. Use only
development questions for configuration choices and reserve test rankings for
the final frozen experiment. Do not interpret BM25-only results as final metrics.
