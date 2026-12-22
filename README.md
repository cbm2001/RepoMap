# RepoMap

Ask a question about Flask, Requests, HTTPX, Click, or FastAPI and jump to the Python code that answers it. RepoMap searches a local snapshot of each library and links every result to its file and lines on GitHub.

![RepoMap search form with FastAPI selected and a question about schema caching](docs/images/search.png)

## Run locally

Install Git and Python 3.10. Clone the repository using its GitHub **Code** button, then open a terminal in the cloned RepoMap directory.

**Windows PowerShell**

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m repomap
```

**macOS or Linux**

```sh
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m repomap
```

Open [localhost:8765](http://127.0.0.1:8765). To choose another port, add `--port 8767` to the launch command. Stop the server with Ctrl+C.

## Try a search

Choose **FastAPI** and **BM25**, then ask *How does FastAPI build the API schema shown in its documentation and avoid rebuilding it on every call?* The first match opens the implementation of `FastAPI.openapi`. Expand the full chunk to read the method, or follow its source link to the pinned revision.

![First FastAPI search result showing the source path, line numbers and code excerpt](docs/images/result.png)

| Search method | When to use it |
|---|---|
| BM25 | Match words and identifiers such as function or exception names. |
| Semantic | Find code with wording similar in meaning to the question. |
| Hybrid | Combine lexical and semantic rankings. |
| Random | Sample chunks from the selected library. |

The source index ships with the project. BM25 uses rank-bm25 and NumPy. Semantic and hybrid search run on CPU using Sentence Transformers, Transformers, and PyTorch. Their first use downloads the pinned encoder and builds a local embedding cache. The optional explanation checkbox downloads a separate FLAN-T5 model and generates a draft from a retrieved excerpt. The source link lets you check its answer.

## Project layout

- `repomap/` contains the Python server and retrieval code.
- `web/` contains the search interface.
- `config/` records library revisions and retrieval settings.
- `data/chunks/` holds the searchable source. Upstream licenses and notices are in [data/licenses](data/licenses).

The local API exposes `GET /api/config` and `POST /api/search`. A search accepts a repository, question, method, and result count from 1 to 10.


## Tests and evaluation

The repository includes the question bank, graded relevance labels, annotation journals, saved rankings, and evaluation tools. The benchmark uses generated labels with recorded human reviews and audit corrections. The [annotation guide](docs/annotation.md) describes their provenance and the grading rubric.

Install the evaluation dependencies and run the tests from the repository root:

```sh
python -m pip install -r requirements-evaluation.txt
python -m unittest discover -s tests
```

Reproduce test metrics from the saved rankings:

```sh
python -m repomap.evaluation --runs data/runs/four_methods.all.jsonl --pool data/annotation/pools/expanded_v4 --split test --output data/runs/local.test.metrics.json --figure data/runs/local.test.metrics.png
```

The evaluator reports nDCG@10, MRR@10, and recall within the judged pool, with bootstrap confidence intervals. Use fresh output filenames to preserve the saved experiment.

- `tests/` covers chunk extraction, retrieval, annotation validation, metrics, and rank fusion.
- `tools/` contains annotation, pool preparation, and ranking-export commands. Run them as modules, such as `python -m tools.run_retrieval --help`.
- `data/annotation/` contains labels, their recorded origins, and review journals.
- `data/runs/` contains saved rankings and metrics.
- `notebooks/inspect_results.ipynb` supports interactive inspection of results and labels.
