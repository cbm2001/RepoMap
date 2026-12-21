# RepoMap

RepoMap finds the Python code behind a natural-language question. Choose Flask, Requests, HTTPX, Click, or FastAPI and inspect ranked functions, methods, classes, and module snippets. Each result links to the exact source lines at the indexed Git commit.

## Install and run locally

Use Git and Python 3.10 for the full application. The five extracted corpora are included. You can search them without installing the indexed libraries. Run these commands from a terminal:

```sh
git clone https://github.com/cbm2001/RepoMap.git
cd RepoMap
```

On Windows PowerShell:

```powershell
py -3.10 -m venv .venv-semantic
.\.venv-semantic\Scripts\python.exe -m pip install -r requirements-semantic.txt
.\.venv-semantic\Scripts\python.exe serve.py
```

On macOS or Linux:

```sh
python3.10 -m venv .venv-semantic
source .venv-semantic/bin/activate
python -m pip install -r requirements-semantic.txt
python serve.py
```

Open [RepoMap locally](http://127.0.0.1:8765). Select **FastAPI** and **BM25**, then ask *How does FastAPI build the API schema shown in its documentation and avoid rebuilding it on every call?* Open the first result, `FastAPI.openapi`, to inspect the schema cache logic. Stop the server with Ctrl+C.

## Search methods and requirements

| Method | How it ranks code | Dependencies |
|---|---|---|
| BM25 | Matches query words, full identifiers and their components | rank-bm25, NumPy |
| Random | Samples distinct chunks with a reproducible seed | Same baseline environment |
| Semantic | Ranks each chunk by its best matching source window | Sentence Transformers, Transformers, PyTorch |
| Hybrid | Combines the BM25 and semantic rankings using reciprocal rank fusion | Full environment |

The full dependency versions are pinned in [requirements-semantic.txt](requirements-semantic.txt). Search runs on CPU. The first semantic or hybrid query downloads the pinned encoder and builds a local embedding cache. The optional explanation feature downloads a separate FLAN-T5 model. Check generated explanations against the cited source. Matplotlib is used to plot evaluation results.

For a smaller BM25/random environment, use Python 3.12 and [requirements.txt](requirements.txt). After activating your chosen environment, you can also search from the terminal:

```sh
python search.py --repository flask --method bm25 --question "Where does a dictionary returned by a view become a response?" --k 3
```

## How the pieces fit together

```mermaid
flowchart LR
  A[Pinned Python source] --> B[AST chunks with file and line ranges]
  B --> C[BM25 index]
  B --> D[Semantic windows]
  C --> E[Hybrid rank fusion]
  D --> E
  C --> F[Ranked source links]
  D --> F
  E --> F
```

[extract.py](extract.py) builds the searchable chunks from the revisions in [the repository manifest](config/repositories.json). [search.py](search.py) and [semantic.py](semantic.py) implement retrieval. [serve.py](serve.py) serves the local interface and search API. Use `GET /api/config` for available methods and repositories and `POST /api/search` with a JSON object containing `repository`, `question`, `method`, and an optional `k` from 1 to 10.

## Dataset utilities

Run maintenance commands from the repository root using Python modules. For example, use `python -m tools.validate_questions` with the frozen source checkouts, or `python -m tools.run_retrieval --help` for ranking export options. Annotation and scoring remain available through `annotate.py` and `evaluate.py`.

## Evaluate and develop

The benchmark contains 40 evaluated questions and 2,217 graded question–chunk pairs. It uses AI-generated judgments with recorded human reviews and audit corrections. See the [annotation guide](ANNOTATION_GUIDE.md) for the rubric and provenance. To score the saved rankings on the 30 test questions, write to a fresh output path:

```sh
python evaluate.py --runs data/runs/four_methods.all.jsonl --pool data/annotation/pools/expanded_v4 --split test --output data/runs/local.test.metrics.json
python -m unittest discover -s tests
```

![Four retrieval methods compared on test nDCG, MRR and pooled recall at ten results](data/runs/four_methods.test.metrics.png)

The source snapshots retain their upstream licenses, listed per library in the manifest. Repository checkouts and regenerated model caches stay local.
