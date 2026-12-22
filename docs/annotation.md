# Fixed labels and annotation provenance

## Current label policy (2026-12-02)

The original 2,000 labels are fixed as `original_v1` in
`data/annotation/labels/original_v1.jsonl`, with a checksum in
`config/label_policy.json`. All 20 guided-audit decisions are incorporated,
including eight corrections to the original AI grades. No further corrections
were inferred for unaudited pairs. The frozen version contains 1,969
`ai_generated`, 11 `human_review`, and 20 `human_audit` labels. Fixed describes
version stability, not complete human validation. Keep AI provenance explicit.

The 217 added pairs are separate: Annotator 1 completed 119; Annotator 2 has 98
remaining in this checkout. They are not covered by the original label freeze.
Evaluation rejects silent changes to frozen labels. Any deliberate future
correction requires a new documented version preserving the old snapshot.

The following sections document the original AI-assisted workflow. Historical
Suggestion exports use neutral filenames and preserve their original records. Current
consolidated exports use `ai_generated`, not `ai_draft`.

## Original review workflow

The active assignment has 40 questions: 20 for Annotator 1 and 20 for Annotator 2,
with exactly 50 code chunks per question (1,000 items each). Four questions per
library are assigned to each annotator. The selection retains previously reviewed
questions and all three question types, including the five named-error questions.
The original 50-question bank remains unchanged; ten questions are outside this
reduced evaluation subset. Record this subset explicitly in the update report.

## Start or resume

Run these commands from RepoMap:

```powershell
.\.venv\Scripts\python.exe -m tools.annotate --annotator 1
.\.venv\Scripts\python.exe -m tools.annotate --annotator 2
```

The tool selects the active numbered task file automatically. Use `--status`
for progress, `--query-id click-01` to review one question, or `--human-only`
to hide AI assistance for an independent audit. Calibration is optional and
available with `--calibration`; it is not a prerequisite for reviewing drafts.

Every item shows the full source, question, original line numbers, draft grade,
reason, and suggested evidence lines. Methods, retrieval ranks, and scores stay
hidden. The display includes item position, question/chunk position, and remaining
human-review counts. Saved progress resumes by stable task ID.

- `a`: after checking the code, accept the AI draft and move on immediately.
- `0` through `4`: replace the draft with your own grade; an evidence note is optional.
- `u`: flag uncertainty for later review; this does not count as finished.
- `s`: skip without grading.
- `q`: save already entered reviews and stop.

The AI draft files are separate from human journals. Accepting a draft records a
human confirmation and retains the machine suggestion/model provenance. Replacing
it records your chosen grade alongside the original draft. Your prior human grades
have priority: the reviewer skips already-confirmed items, even when an AI draft
exists for them. Neither accepting nor overriding rewrites earlier journal entries.

## Relevance rubric

- **0: Irrelevant.** Does not help answer the question.
- **1: Related topic.** Shares concepts but gives no answer or needed support.
- **2: Supporting code.** Needed helper or context, rather than the direct answer.
- **3: Partial direct answer.** Implements a relevant part, with important behavior elsewhere.
- **4: Direct answer.** Contains the main implementation/evidence needed for the question.

Judge the whole displayed chunk. A full class can qualify because its answering
method is included. Similar words alone are not enough. Code that delegates to an
external dependency may provide partial evidence; note missing evidence instead
of guessing. Several chunks may be relevant to one question.

## What was generated

Active configuration is in `config/annotation_settings.json`. Tasks are under
`data/annotation/pools/reduced_v3/`. All 2,000 items have AI draft grades in
`data/annotation/label_suggestions.jsonl`; the numbered exports are
`data/annotation/annotator_1.suggested_labels.jsonl` and
`data/annotation/annotator_2.suggested_labels.jsonl`. No API key or paid API call was used
for these drafts. They were produced by the assistant in this chat.

The two numbered exports contain only `grade` and `reason`, with 1,000 entries
each in the same order as the corresponding numbered task file. Full linking
and model metadata are retained in the combined suggestions file for reproducible evaluation. Simplifying the
exports does not convert AI drafts into human-confirmed judgments.

The assistant reviewed AST-derived synopses for all 876 unique candidate chunks
and checked core matching function bodies in detail. This was not an exhaustive
line-by-line reading of every full chunk. That input limitation is recorded in
each draft. Large classes and incomplete source fragments are flagged for extra
review. The full original code is shown to the human reviewer. The model backend
revision was not exposed; provenance states that explicitly rather than inventing
an API model ID. Source-review inputs and explicit model decisions are preserved
under `data/annotation/review_batches/source_review/`.

AI grades are provisional, may be wrong, and are not human ground truth. Draft
coverage must not be reported as completion of the course's human annotation
requirement. The report should describe the AI-assisted workflow, human review,
and any remaining unreviewed or uncertain cases. Do not claim two independent
human judgments simply because drafts have numbered assignments.

## Preserved progress and selection

Active task files and numbered human journals are preserved. Superseded pools and redundant named journals have been removed. Saved grades were migrated without changing their grade values. Five existing calibration
judgments also match Annotator 1's full assignment and have been carried over;
all ten original calibration judgments remain available in the numbered
calibration journal. Do not continue the old commands naming legacy task files.

Each 50-chunk pool retains previously judged pairs and the top ten results from
random retrieval, homework BM25, and active package BM25. Remaining candidates
come from the earlier lexical pool. Selection does not use relevance grade values.
Private package runs and compact selection provenance are retained in the active pool for reproducibility. Held-out
rankings and judgments must not be used to tune retrieval.

Expert search and semantic/hybrid expansion remain future work. If those methods
introduce new candidates outside this subset, additional judgments may be needed;
1,000 is the current assignment size, not a promise that final pooling never grows.
Do not treat unjudged chunks as grade zero when reporting final metrics. Journal
reconciliation and final metric computation remain separate steps.


## Annotation scripts retained

- `tools/build_annotation_pool.py`: creates blinded candidate pools and records their selection provenance; needed for later semantic/hybrid expansion.
- `tools/annotate.py`: displays tasks, saves human grades, and reports remaining review counts.
- `repomap/annotation.py`: validates identities and suggestions so grades stay linked to the correct question and source.
- `tools/export_labels.py`: regenerates the numbered grade/reason exports from the recorded source-review decisions.

The optional API/batch tool was removed because the present drafts were generated in chat. These scripts support review and reproducibility; the saved data records the annotation work. AI drafts remain distinct from human confirmations.

## Guided sample audit

Twenty user grades are saved separately under `data/annotation/audit/sample_v1/`, with four items per library and ten from each original numbered assignment. The same user supplied all twenty grades; these are not two independent reviewers. `comparisons.jsonl` pairs the audit grades with the unchanged AI drafts, and `summary.json` records counts and limitations.

This was a guided spot-check using selected code excerpts or summaries and links to full chunks. Full-chunk inspection was not established for every item. AI grades were hidden until the user responded. The sample deliberately covers draft-grade categories and uncertainty; its agreement counts must not be generalized to all 2,000 drafts. User corrections remain in the audit journals and have not silently overwritten original drafts or full-assignment journals.

## Expanded shared pool

The four-method run adds 217 new question/chunk pairs in `data/annotation/pools/expanded_v4/`. The complete pool has 2,217 pairs. Original task IDs and the initial 2,000 pairs are preserved. Numbered ownership follows the original question assignments.

Review only the new pairs using the commands below. The tool displays current position and remaining items and resumes saved reviews.

```powershell
.\.venv\Scripts\python.exe -m tools.annotate --annotator 1 --tasks data/annotation/pools/expanded_v4/annotator_1.new.tasks.jsonl --journal data/annotation/judgments/annotator_1.expanded_v4.jsonl
.\.venv\Scripts\python.exe -m tools.annotate --annotator 2 --tasks data/annotation/pools/expanded_v4/annotator_2.new.tasks.jsonl --journal data/annotation/judgments/annotator_2.expanded_v4.jsonl
```

Annotator 1 has 119 new pairs and Annotator 2 has 98. These pairs currently have no draft grade. New reviews are appended to the separate numbered expanded_v4 journals. Evaluation with `--pool data/annotation/pools/expanded_v4` consolidates those journals with the original AI drafts and guided-audit overrides. Its coverage mode reports remaining missing grades. Complete the shared pool before calculating a full four-method comparison.
