# Data and methods: evidence for the team's report

Label-policy update, 2026-12-02: the original 2,000 labels are fixed as
`original_v1`, including all recorded human audit corrections. Current machine
labels are named `ai_generated`. See `label_freeze_review.md` and
`../config/label_policy.json`; AI provenance remains explicit.

AI-assisted working notes checked against the repository on 2026-12-01, starting
at commit `d458701`. This is an outline for the team's own writing, not a finished
submission. Preserve the annotation provenance and limitations when adapting it.

## Data collection and scope

- Task: rank code chunks for a natural-language question within its named Python
  library. Questions never search across all libraries at once.
- Official repositories, complete commit IDs, source roots, licenses, and checkout
  locations: `config/repositories.json`. Default-branch HEAD was acquired once and
  frozen. The recorded commit, rather than the current upstream version, defines
  the corpus. Source is read without importing or executing collected libraries.
- Included: Python files under the recorded library source directory. Tests,
  documentation, examples, and dependencies outside that directory are excluded
  from retrieval. Documentation is used separately to ground questions.
- Counts recomputed by extraction, rather than copied from the proposal:
  - Flask: 24 files, 9,507 lines, 482 chunks; BSD-3-Clause.
  - Requests: 19 files, 6,394 lines, 355 chunks; Apache-2.0.
  - HTTPX: 23 files, 8,827 lines, 570 chunks; BSD-3-Clause.
  - Click: 17 files, 12,930 lines, 723 chunks; BSD-3-Clause.
  - FastAPI: 52 files, 22,748 lines, 637 chunks; MIT.
  - Total: 135 files, 60,406 source lines, 2,767 chunks; zero extraction failures.
- Evidence: `data/chunks/*.stats.json`, `data/chunks/*.errors.jsonl`, manifest.
  Source-line totals count files once; chunk source lengths overlap and should
  not be added to estimate collection size.

## Chunk extraction

- Implementation: Python `ast` in `extract.py`. Definitions emitted once,
  including async functions/methods and nested definitions; decorator lines are
  included. Entire classes and enclosing functions intentionally overlap their
  nested definitions. Remaining module-level text is stored as contiguous ranges.
- Types: 401 classes, 648 functions, 36 async functions, 1,362 methods,
  85 async methods, and 235 module ranges.
- Every record stores stable chunk ID, repository, full commit, relative path,
  qualified name, enclosing class, type, inclusive start/end lines, and original
  source. IDs hash the repository/commit/path/type/name/range identity.
- Limits to mention: nested/class overlap can occupy multiple result positions;
  module fragments may not parse alone; some definitions are overload declarations
  or abstract stubs; large class chunks may contain both relevant and unrelated
  code. External implementation details are outside the corpus.

## Questions and split

- `config/evaluation_questions.json`: 50 synthetic documentation-grounded
  onboarding questions, ten per library. They are not real user search logs.
  Pinned documentation paths, ranges, and checksums retain the question sources.
- Frozen bank: two development and eight test questions per library, seed 42.
  Original exploratory pilots in `config/pilot_questions.json` are separate;
  some relevant code was already inspected, so pilots are not blind evaluation.
- Actual evaluated subset: 40 questions, eight per library, comprising ten
  development and thirty test questions. Ten bank questions remain excluded.
  Subset contains 20 feature-location, 15 behavior, and five named-error questions.
- Evidence: `data/annotation/pools/reduced_v3/summary.json` and saved assignments.
  Do not describe all 50 questions as evaluated. Documentation grounding alone
  does not establish that all answers are present in the collected source.
- No retrieval settings were changed during this review. New live demo checks use
  only pilots; qualitative error analysis uses saved development rankings.

## Four retrieval methods

1. **Random:** sample repository chunks without replacement. Seed 42 is combined
   with repository and exact question text. Random scores are null.
2. **BM25:** `rank-bm25==0.2.2`, `BM25Okapi`, defaults `k1=1.5`, `b=0.75`,
   `epsilon=0.25`. Index source, file path, and qualified name. Lowercase original
   identifiers and add snake_case/camelCase components. Keep comments/docstrings;
   no stopword removal or stemming. Score all chunks, including zero matches.
3. **Semantic:** `sentence-transformers/msmarco-MiniLM-L12-cos-v5`, revision
   `09660d808c6038205655b469ac62c39fe7288ed4`. Normalize query/code embeddings;
   rank by cosine similarity. Source windows contain up to 256 tokenizer tokens,
   stride 224; prepend up to 64 metadata tokens. Maximum sequence length 384.
   A chunk receives its best window's similarity. CPU inference, four threads;
   5,341 windows across five libraries. General language pretrained model, not a
   code-specific model trained or fine-tuned on this project.
4. **Hybrid:** equal-weight reciprocal-rank fusion of BM25 and semantic top 50:
   `score(chunk) = sum(1 / (60 + rank))` over lists containing that chunk.
   Scores combine ranks, not raw lexical and cosine scores.

- Evidence: `search.py`, `semantic.py`, `config/retrieval.json`, and per-run
  `embedding_provenance`/`input_hashes`. Sort chunk IDs to resolve score ties.
- Semantic configuration was fixed before semantic/hybrid evaluation, with no
  held-out tuning. More windows give large chunks more opportunities for a match;
  overlapping chunks are distinct candidates, not deduplicated by content.
- Dependency targets: `requirements.txt`, `requirements-semantic.txt`. Saved run
  metadata records actual installed versions; for example PyTorch's installed
  build was `2.5.1+cu124` even though execution used CPU.

## Pool construction and judgment provenance

- Original pool: 50 chunks per question, 2,000 pairs over 40 questions, 876 unique
  chunks. Preserve prior reviews and top ten from random, earlier homework BM25,
  and package BM25; fill from prior BM25 depth. This is not a uniformly sampled
  set of 50 documents. Selection details remain in the pool's private provenance.
- Expanded pool `expanded_v4`: retain every original pair and add the deduplicated
  union of all four current methods' top ten. Adds 217 pairs, yielding 2,217 pairs
  and 50–62 candidates per question. Every method is scored against the same pool.
- Rubric: 0 irrelevant; 1 related topic without answer/support; 2 supporting code;
  3 partial direct answer; 4 main implementation/evidence. Judge the whole chunk,
  including relevant methods inside full class chunks.
- Original 2,000 grades were AI-generated labels produced in chat using AST synopses and
  targeted source inspection. This was not exhaustive reading of all full chunks.
  Numbered assignments are not evidence of two independent human judgments.
- Current consolidation: **1,969 AI-generated labels, 130 human reviews, 20 human audit
  decisions, and 98 unjudged pairs**. Human reviews include 119 new pairs completed
  by Annotator 1 and 11 earlier overrides. The 20-item guided audit is a spot check,
  not an independent agreement study or representative accuracy estimate.
- Remaining expanded assignment: Annotator 2, 98 pairs. Completing these removes
  missing grades but still leaves most original pool labels as AI-generated labels.
- Implementation validates question/chunk identity and source commit, applies
  latest applicable human decisions, and rejects conflicting human grades.
  Preserve AI provenance and original journals rather than overwriting them.
- Evidence: `ANNOTATION_GUIDE.md`, `evaluate.py`, original suggestions and human
  journals, `data/annotation/consolidated.expanded_v4.jsonl`, pool summary.

## Evaluation protocol to describe after labels are ready

- Cutoff ten for all methods. `nDCG@10`: gain `2^grade - 1`, logarithmic rank
  discount, normalized by the ideal ranking of the shared pool.
- `MRR@10`: reciprocal rank of first result with grade at least 2; zero if none.
- `Recall@10`: retrieved grade-at-least-2 chunks divided by all such chunks in
  the pool. This is pooled recall, not recall against every relevant corpus chunk.
- Undefined metrics for questions without relevant pooled items are excluded
  with their contributing counts recorded. Macro averages; 95% bootstrap
  intervals with 10,000 resamples and seed 42. Small samples limit precision.
- Retrieval latency excludes acquisition, corpus/model loading, code embedding,
  indexing, and output. Includes question processing, ranking, assembly, and
  fusion when selected. Reused baseline timings and later semantic timings come
  from different environments; do not present them as a controlled speed study.
- Saved rankings exist for all four methods, but **the final common-pool metric
  comparison remains blocked by the 98 unjudged pairs**. Missing is never grade 0.
  Old baseline metrics use an earlier label/pool state and are not final results.

## Cited-evidence demonstration

- `serve.py` / `web/index.html`: library and method selection, top ten results,
  exact source excerpts, expandable full chunks, and GitHub links pinned to the
  corpus commit and inclusive lines. Preview capped at 18 lines; semantic previews
  use the best-scoring window. Correct links do not guarantee answering evidence.
- Optional draft explanation: `google/flan-t5-base`, revision
  `7bcac572ce56db69c1ea7c8af255c5d7c9672fc2`; one retrieved excerpt, 512 input
  tokens, at most 128 generated tokens, deterministic three-beam decoding.
  Pure overload excerpts are skipped where recognized. There is no trained or
  evaluated claim-verification component. Do not call outputs verified answers.
- Pilot check evidence and limitations: `demo_checks.json` and
  `development_error_analysis.md`. Generation quality and link/source integrity
  are assessed separately.

## Remaining writing decisions for the team

- Write final data/methods text in your own words using these artifact pointers.
- Keep original labels fixed under `config/label_policy.json`; disclose their AI
  provenance and limited human audit coverage. Do not infer complete human validation.
- After Annotator 2 merges reviews, reconsolidate, check coverage, then score every
  method against `expanded_v4` using the same relevance threshold and split.
- Keep development observations separate from held-out final results; distinguish
  retrieval evaluation from the qualitative explanation demo.
