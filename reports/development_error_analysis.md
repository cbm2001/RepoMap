# Development error analysis and demo review

AI-assisted inspection on 2026-12-01, starting from commit `d458701`.
These selected cases are working evidence for the team's own analysis. They are
not a representative sample, a held-out comparison, or new human annotations.
Retrieval settings and judgment journals were not changed.

## Scope and evidence

- Live searches: three frozen Flask pilots, four methods each, ten results.
  Pilots were already exploratory and are excluded from development/test scores.
  Machine-readable responses, exact excerpts, draft explanations, and automated
  check totals are saved in `demo_checks.json` by `../review_demo.py`.
- Qualitative retrieval review: five saved development questions that include
  Annotator 1's recent reviews. Every pooled pair for these five questions has a
  grade, but many are AI-generated labels. The current 98 missing labels belong to
  other questions. This review does not substitute for that missing annotation.
- `development_cases.json` records all top-ten results from all four methods for
  these five questions, including stable IDs, paths, ranges, grades, and sources
  of grades. AI-generated grades are fixed for evaluation but have not all been human-validated.
- Source inspection used the frozen checkout/chunks, rather than inferring
  correctness from the saved labels alone. Observations below were made by the
  assistant; they were not inserted into human review journals.

## Flask: dictionary return value (`flask-01`)

Question: where does a dictionary returned from an endpoint become a response?

- BM25: the helper `make_response` ranks first (AI-generated grade 3), while the direct
  `Flask.make_response` implementation ranks fifth (human-review grade 4).
- Semantic: a `ConfigAttribute.__get__` overload ranks first (human-review 0).
  `Flask.make_response` falls to eighth.
- Hybrid: helper first, direct implementation third. This improves the direct
  method's position relative to either individual list in this example.
- Source evidence: `src/flask/app.py:1224–1364`; the implementation tests for
  dictionary/list return values and calls `self.json.response(rv)`.
- Failure mechanism: a short type overload can match semantically without
  containing the requested behavior. Hybrid helps here, but still leaves an
  unrelated routing command above the direct implementation.

## Requests: redirect history (`requests-05`)

Question: how are redirects followed and intermediate responses remembered?

- BM25: `SessionRedirectMixin.resolve_redirects` is fourth (AI 4), and
  `Session.send` eighth (AI 4).
- Semantic: `Response.next` ranks first (human-review 0). `Session` ranks fifth
  (AI 4) and `Session.send` eighth.
- Hybrid: `Session` ranks third and `Session.send` fourth (both draft 4).
- Source evidence: `src/requests/sessions.py:186–307` contains the redirect loop,
  history maintenance, request rebuilding, and subsequent sends.
  `src/requests/models.py:891–894` merely returns the prepared next request.
- Failure mechanism: the phrase about a next redirect request is related but
  does not explain following redirects or retaining response history. A broad
  class containing relevant methods can receive grade 4 while being much harder
  to inspect than the direct method. Class and method hits are not independent
  pieces of evidence.

## HTTPX: request/response callbacks (`httpx-03`)

Question: where are callbacks for logging outgoing requests and responses called?

- BM25's first result is `Auth` (AI 0); none of its top ten has grade 3 or 4.
- Semantic's first result is `BaseTransport.handle_request` (human-review 0).
  Broad `Client` and `AsyncClient` classes appear at ranks eight and nine (AI 3).
- Hybrid also puts the abstract transport method first; its top ten contains no
  grade-3/4 result under the current fixed labels.
- Source evidence: the abstract transport method ends in `NotImplementedError`.
  Actual hook calls are in `httpx/_client.py`, in
  `Client._send_handling_redirects:964–999` and
  `AsyncClient._send_handling_redirects:1679–1715`. They iterate over the request
  and response entries in `_event_hooks` and call/await the hooks.
- Failure mechanism: user wording says callbacks/logging, while the source says
  event hooks. Semantic retrieval still drifts toward generic sending/transport
  descriptions. Fusion preserves a bad result when the input rankings favor it.
- Do not say that no answering code exists: the source contains it, and semantic
  retrieval reaches enclosing classes. The failure is precision and localization.

## Click: error message parameter names (`click-09`)

Question: how does a `BadParameter` error include the option or argument name?

- BM25 puts `BadParameter` first (human-audit grade 4).
- Semantic puts `BadOptionUsage.__init__` first (human-review 1) and retrieves no
  grade-3/4 item in its top ten under current labels.
- Hybrid puts `BadOptionUsage` first (AI 1); the direct `BadParameter` class
  falls to ninth (human-audit 4).
- Source evidence: `src/click/exceptions.py:114–156`; `format_message` selects
  `param_hint` or `self.param.get_error_hint(self.ctx)`, joins the hints, and
  formats them with the message. The other constructor at lines 316–320 only
  assigns `option_name` after calling its superclass.
- Failure mechanism: broad semantic similarity among exception classes outweighs
  the exact named exception. This is a clear case where fusion worsens the rank
  of the main evidence relative to BM25. It does not establish a general winner.

## FastAPI: OpenAPI construction and caching (`fastapi-07`)

Question: how is the schema built and rebuilding avoided on repeated calls?

- BM25 and hybrid put `FastAPI.openapi` first (AI-generated grade 4).
- Semantic puts a module fragment first (human-review 0), `FastAPI` second
  (AI 4), and the direct method fifth (AI 4).
- Source evidence: `fastapi/applications.py:1085–1118`; reuse
  `self.openapi_schema` unless absent or the router's routes version changed.
  Otherwise call `get_openapi`, save the schema/version, then return the schema.
  The semantic top fragment, `fastapi/openapi/models.py:431–435`, calls
  `model_rebuild()` on three model classes; it is not application schema caching.
- Failure mechanism: shared schema/rebuilding vocabulary points to the wrong
  abstraction. The lexical and fused methods provide a successful direct answer
  in this case. The AI-generated grade is consistent with inspected source, but that
  assistant inspection is not an independent human judgment.

## Demo checks and problems

Completed integration checks: 12 successful pilot searches, 120 validated source
excerpts/pinned links, three invalid requests rejected with HTTP 400, and one
repeated random ranking reproduced exactly. `demo_checks.json` has
`complete: true`; these counts concern integrity, not explanation accuracy.

The browser successfully rendered the named-handler pilot with ten BM25 results,
source line numbers, full-commit GitHub links, and expandable full chunks.
`Scaffold.register_error_handler` appeared second, at
`src/flask/sansio/scaffold.py:649–662`; expanding it showed the assignment into
`error_handler_spec[None][code][exc_class]`. The pilot intentionally names a
function and is not representative of the more natural-language evaluation set.

Automated checks validate each returned chunk against the canonical corpus,
each displayed excerpt against the actual frozen source file, and each link's
commit/path/range. They also check repository isolation, ten distinct results,
explanation reference numbers, invalid-input rejection, and repeated random
rankings. These are integrity checks, not relevance or factuality metrics.

Observed explanation failure on the session-age pilot:

- The correct source is `SecureCookieSessionInterface.open_session`,
  `src/flask/sessions.py:323–335`: convert the permanent lifetime to seconds and
  pass it as `max_age` to the signing serializer's `loads`. Age validation is
  delegated to the serializer dependency; Flask handles signature failure.
- Top-ranked full `SessionInterface` chunks are broad. BM25's first 18-line
  preview does not contain this behavior. A semantic window instead discusses
  HTTP-only/secure-cookie configuration, also unrelated to cookie age.
- The semantic and hybrid draft explanations reproduce the unrelated topic and
  invent `SOME_Cookie_URL`, which is absent from every frozen Flask chunk.
  The BM25 explanation gives an incomplete statement about `open_session`;
  random retrieval produces an irrelevant code fragment rather than abstaining.
- The generator uses only one excerpt and has no reliable correctness or
  abstention check. Even a chunk containing the answer may show an unhelpful
  18-line preview. Correct citations therefore do not establish answer support.

On the handler-selection pilot, the main lookup implementation is
`App._find_error_handler`, `src/flask/sansio/app.py:869–892`: it searches handler
maps by status code, blueprint/application scope, and exception-class ancestry.
BM25 retrieves this method fifth. Semantic and hybrid miss the direct method in
their top ten on this pilot (enclosing/calling code may still be present).
Their generated explanations name dispatch/finalization statements without
explaining the selection order. Random retrieval returns a route-listing fragment.

The named registration pilot is a useful browsing success: BM25 and hybrid show
`Scaffold.register_error_handler` second, including the actual storage assignment.
Their first result's short preview is the decorator's documentation, so selecting
only the first excerpt can still fail even with answering evidence at rank two.
Browser verification covered both method selections and expanding the full source.

## Next actions and reporting boundaries

1. Complete Annotator 2's 98 new reviews, reconsolidate, and verify coverage.
   Then rescore all four saved rankings against the same expanded pool. This
   removes missing grades, but does not make remaining AI-generated labels human labels.
2. In the report, retain mixed success/failure examples and grade provenance.
   Do not generalize from these five deliberately selected development cases.
3. Treat the interface as a cited-source browsing demo with an experimental
   explanation option. Before presenting it as an answering system, improve
   excerpt selection and evaluate answer support/abstention separately.
4. If experimenting with extraction, models, fusion, or generation next, use
   pilots/development only and version any changed settings/pools. Do not alter
   the already frozen test protocol in response to held-out observations.
