# Original labels: audit reconciliation and version freeze

Checked on 2026-12-02. All 20 recorded user audit grades match the consolidated
labels. Twelve match the original AI grade; eight differ. These eight corrections
were already incorporated, so this review introduces no further grade changes.
The user-approved revision to audit item 2 is preserved as 2, with the earlier
entry retained in the append-only journal.

Corrections retained (original AI grade to user audit grade):

- Item 4, `App`: 1 to 0. Generic application context is insufficient for request isolation.
- Item 6, `SessionRedirectMixin.resolve_redirects`: 3 to 2. Calls the relevant auth-rebuilding helper without implementing its header-removal decision.
- Item 13, module declarations: 1 to 0. Parameter-type declarations do not explain value-source precedence.
- Item 14, `Parameter`: 2 to 1. Generic conversion machinery does not establish the requested boolean-flag activation rules.
- Item 17, `FastAPI.post`: 1 to 2. Documents and forwards relevant response-model filtering settings.
- Item 18, `APIRouter.include_router`: 3 to 2. Handles prefix configuration; final endpoint-path composition is elsewhere.
- Item 19, `get_request_handler.app`: 4 to 3. Reads JSON and delegates core validation to dependency solving.
- Item 20, `APIRouter`: 1 to 0. Generic routing membership does not establish preservation of the original error body.

These explanations summarize the existing assistant rubric review; the user
provided numeric grades, not these written reasons. The audit used guided
excerpts/summaries with links to full chunks. It was a diagnostic selected sample
from one user, not two independent reviewers or a representative accuracy study.
No grade shifts were extrapolated to unaudited pairs.

## Fixed evaluation version

`data/annotation/labels/original_v1.jsonl` freezes the 2,000 original consolidated
labels: 1,969 AI-generated, 11 human-review, and 20 human-audit labels. Source
provenance and available model/journal metadata remain explicit.
`config/label_policy.json` records the checksum, count, and policy. Evaluation
rejects silent grade/source/reason changes and snapshot checksum mismatches.
Line-ending normalization allows the same snapshot in Windows and Unix checkouts.

Current consolidated exports use `ai_generated` rather than `ai_draft`.
Historical suggestion records and legacy filenames remain unchanged as evidence
of how the labels were created. Fixed means the version will stay constant; it
does not mean the unaudited labels have become human-confirmed ground truth.

The separate 217 expanded-pool pairs are outside this original-version freeze:
119 are human-reviewed, 98 remain unjudged. Retrieval settings, question splits,
ranking files, and all human grades remain unchanged by this update.
