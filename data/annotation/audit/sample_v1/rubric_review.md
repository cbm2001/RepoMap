# Rubric review after the guided sample

These are assistant recommendations, not new human judgments. The original AI drafts and user grades remain unchanged except the explicitly approved item 2 revision from 1 to 2; its original entry is retained. The audit used excerpts or summaries with full-source links; it does not establish exhaustive inspection of every complete chunk.

## Clarifications proposed for future grading

- 0: No useful connection to the specific behavior asked about. Sharing a library, HTTP terminology, or general application setup is insufficient for 1.
- 1: A specific topical connection exists, but the chunk supplies no useful implementation, configuration, or call-path evidence for the requested behavior.
- 2: A concrete supporting role is visible, such as carrying the relevant configuration or calling the helper that performs the operation. The requested operation is not implemented in this chunk.
- 3: The chunk itself implements an important requested step but another important requested step is elsewhere. Delegation alone does not automatically earn 3.
- 4: The chunk contains the main implementation needed to answer the question. Normal helper use does not automatically reduce a 4; assess whether the missing helper contains an essential part of the behavior being asked about.

Judge a whole class by the useful code it contains. Do not penalize size alone, but flag a class when inspection is insufficient. Documentation and comments are part of the indexed chunk and may supply explanatory evidence; distinguish that from actually implementing the behavior.

## Disagreement notes

- Item 2, Blueprint.__init__: user 1, AI 2. Passing the exact url_prefix argument into the parent constructor is concrete configuration flow. Proposed 2 under the clarified rule, consistent with item 17. User approved revising the audit grade to 2 after rubric discussion. Original 1 is retained in the append-only audit journal.
- Item 4, App / request isolation: user 0, AI 1. Generic application context is insufficient to earn 1. Retain user 0 provisionally; the linked large class was not fully displayed.
- Item 6, resolve_redirects: user 2, AI 3. The shown call to rebuild_auth establishes the relevant call path, but does not show the authentication-header removal decision. User 2 is supported by the clarified rule.
- Item 13, parameter-type declarations / option precedence: user 0, AI 1. Declarations of parameter types do not explain value-source precedence. User 0 is supported.
- Item 14, Parameter / boolean flag activation: user 1, AI 2. Generic conversion machinery does not itself establish flag activation/absence rules. Retain user 1 provisionally; more complete call-path evidence could justify 2, but a generic return False is insufficient by itself.
- Item 17, FastAPI.post / output filtering: user 2, AI 1. Exact response-model filtering settings are documented and forwarded to the router. User 2 is supported as concrete configuration flow.
- Item 18, include_router / endpoint prefixes: user 2, AI 3. The method validates and records the prefix, while final endpoint-path composition is outside the shown method. User 2 is supported for the specific endpoint-path question.
- Item 19, request handler / reading and validating JSON: user 3, AI 4. The handler reads JSON and passes it to solve_dependencies, but core model validation/conversion is elsewhere. User 3 is supported for this two-part question.
- Item 20, APIRouter / original error body: user 0, AI 1. General routing membership alone is insufficient to earn 1. Retain user 0 provisionally; full inspection of the large class by the user was not established.

## Consequences

Do not apply these recommendations to every existing draft automatically. They identify rubric boundaries to check in a later focused review. This sample was selected by draft-grade strata and uncertainty and cannot estimate overall label accuracy. Assignment IDs 1 and 2 are not independent human reviewers.
