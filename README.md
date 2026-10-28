# RepoMap

Repository search for natural-language questions about Python codebases.
The first milestone is reproducible source acquisition, followed by code
extraction and random/BM25 retrieval. Semantic retrieval, hybrid fusion,
relevance judging, and answer generation come later.

## Current stage: first guided session

- Created an independent Python 3.12.7 environment in `.venv`.
- Installed and pinned BM25 and NumPy in `requirements.txt`.
- Downloaded Flask and checked out the full commit recorded in
  `config/repositories.json` in detached HEAD mode.
- Confirmed the license from Flask's `pyproject.toml` and `LICENSE.txt`.
- Inspected source only; Flask and its dependencies are not installed or executed.
- Extraction, indexes, retrieval commands, and evaluation results are not implemented yet.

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

## Next guided session

Build the AST extractor for Flask. Each output record will store a stable
chunk ID, repository, commit, file path, qualified name, chunk type, line
range, and original source text. Verify source ranges on small examples
before extracting the complete library. Keep full classes alongside their
methods and document that intentional overlap.

Before inspecting any search output, write three pilot questions separately
from the eventual 50-question evaluation set.
