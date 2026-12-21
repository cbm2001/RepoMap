# RepoMap: two-person recording script

AI-assisted rehearsal draft. Keep the assistance disclosed as required by the
course. Bracketed directions are actions, not spoken words.

**Target: 3:40, including a 30-second demo.** The final recording must stay below
4:00. These time ranges are rehearsal targets, not measured speaking durations.

## Slide 1 — Person 1 — 0:00–0:10

“Our project is RepoMap. It helps developers find the code behind a question
about a Python library.”

## Slide 2 — Person 1 — 0:10–0:40

“If you’re new to a codebase, you probably don’t know which function to search
for. You might just want to know where Flask turns a dictionary into a response.
That’s the kind of question we’re working with. You choose a library, ask in
everyday language, and get back code snippets you can check, along with their
files and line numbers.”

## Slide 3 — Person 1 — 0:40–1:30

“We used Flask, Requests, HTTPX, Click, and FastAPI. We split their source into
functions, methods, and classes, giving us just under twenty-eight hundred
chunks. We kept comments and docstrings, since they help explain what the code
does. We also fixed the repository versions, so we can repeat the experiment on
the same code.

Our questions come from the libraries’ documentation. We used ten for development
and thirty for testing. For a fair comparison, the methods share the same pool
of snippets, graded from zero to four. Those labels started with AI-generated
judgments and include human reviews and audit corrections.”

[Person 2 takes over. Show slide 4.]

## Slide 4 — Person 2 — 1:30–2:20

“For BM25, we match the words in a question against the code, file path, and
function name. We also split identifiers into parts, so a name like make response
can match the separate words make and response.

Semantic search instead compares embeddings of the question and code. We split
long chunks into overlapping windows so the model can see more than just the
beginning. We use a pretrained model, without training it on our questions.

Hybrid combines the BM25 and semantic rankings using reciprocal-rank fusion.
That lets us combine their positions without mixing their very different
scores. Random retrieval gives us a baseline for comparison.”

## Slide 5 — Person 2 — 2:20–3:00

“This chart shows nDCG at ten: higher scores mean more relevant code near the
top. Hybrid had the highest average, zero point five four nine, compared with
zero point three nine six for BM25. So combining rankings helped on this test
set. It didn’t help every question, though. With only thirty test questions and
mostly generated labels, we’d need more evaluation before making a broader
claim.”

[Switch to the prepared interface. FastAPI and Hybrid selected. Keep explanation
generation unchecked. Person 1 handles the entire short demo.]

## Demo — Person 1 — 3:00–3:30

[Have this exact question entered before recording:]

> How does FastAPI build the API schema shown in its documentation and avoid rebuilding it on every call?

“Here’s our FastAPI question. With Hybrid selected, the first result is the
OpenAPI method.

[Run the search, or show its already-loaded results to avoid a loading delay.]

Opening the full chunk shows it building and caching the schema. It reuses that
schema unless the routes change.

[Expand result 1, FastAPI.openapi. Point to the cached-schema check and
self.openapi_schema = get_openapi(...).]

The file path and line numbers let us check the implementation ourselves.”

## Closing — Person 2 — 3:30–3:40

[Return to slide 5.]

“The main takeaway is that combining search methods can help us find useful,
checkable implementation code.”

## Recording preparation — not spoken

- Warm Hybrid with FastAPI selected before recording. Use the exact development
  question above and confirm FastAPI.openapi appears first.
- Keep the demo to one method and one source inspection. The results chart
  already covers the method comparison; do not repeat it live.
- Keep generated explanations off. We evaluated code rankings, not the factual
  quality of those explanations.
- Rehearse at a conversational pace and allow time for handoffs. Target 3:40
  leaves 20 seconds of buffer under the limit.
- Extra narration explains why source versions are fixed, why comments stay,
  identifier splitting, long-code windows, and rank fusion instead of raw-score addition.

## Evidence — not spoken

- data/chunks/*.stats.json: 2,767 chunks from 135 files. The narration rounds
  this to just under 2,800. Async definitions and module ranges are also included.
- Question bank and active pool: 40 evaluated documentation-grounded questions,
  split into 10 development and 30 test questions.
- data/runs/four_methods.test.metrics.json: Hybrid mean nDCG@10 0.5487857825;
  BM25 0.3957220317. The mean advantage does not hold for every question.
- Coverage: 2,217 graded pairs, 1,969 AI-generated, 228 human-review, 20 human-audit.
- search.py and semantic.py: identifier components, windows, maximum-window
  scoring and reciprocal-rank fusion. Labels evaluate retrieval; they do not train it.
- The demo is development query fastapi-07. Its saved Hybrid ranking places
  FastAPI.openapi first. The method is in fastapi/applications.py, lines
  1085–1118. It rebuilds a missing schema or one whose route version changed,
  then returns the cached schema. No retrieval settings changed for this script.
