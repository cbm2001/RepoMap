# Final report audit

Checked against the final-report handout, current source code, frozen source
checkouts, saved rankings, annotation journals, and final metric artifacts.
The audited PDF and LaTeX ZIP are under `output/pdf/`.

## Outcome

The reported experiment numbers agree with the project artifacts. No retrieval
settings, saved rankings, grades, or human journals were changed by this audit.
Technical clarifications and a validation subsection were added to the report;
both deliverables were rebuilt. This is a factual/coverage audit, not a grade
prediction or certification of submission-policy compliance.

## Guideline coverage

| Requirement | Evidence in the report | Status |
|---|---|---|
| Introduction: problem, prior work/difference, work/results, importance, contribution (10) | Section 1 covers all five elements | Covered |
| Data: sources, acquisition, preprocessing, examples, final statistics, annotation | Section 2, corpus and grade/provenance tables; examples also inspected in Discussion | Covered |
| At least five related papers (10) | BM25, Sentence-BERT, RRF, CodeSearchNet, CodeBERT; each discussed and cited | Covered |
| Detailed methods, decisions, libraries, citations, methodology chart (40) | Section 4 and Figure 1; parameters, source windows, fusion, dependencies, validation | Covered |
| Baselines and proposed approach evaluated; exact setup; results table/figure (30) | Section 5; all four methods, metrics, shared pool, splits, intervals, Tables 3-4 and Figure 2 | Covered |
| Discussion explains outcomes and failures rather than restating scores (20) | Section 6; inspected development cases, localization, label and pool limitations | Covered |
| Conclusion | Section 10, findings, limitations, code link | Covered |
| Other things tried, with concrete detail (10) | Section 7; earlier BM25, pilots, generation failure, annotation workflow; no invented ablation | Covered |
| What to do differently or next (10) | Section 8; human validation, controlled experiments, localization, generation evaluation | Covered |
| Team work distribution | Section 9 attributes setup, retrieval, annotation, evaluation, demo checks, and fact-sheet preparation from commit history | Documented; limited to recorded contributions |
| Student-written substantive report | Current prose is assistant-generated and explicitly disclosed | Does not meet the handout rule |
| Report PDF + video + runnable code/README + relevant GenAI usage/history | PDF and report-source ZIP exist; the source ZIP is not the code-submission ZIP | Separate submission items still need checking |

The handout sets no report page or word limit. An ablation is encouraged, rather
than explicitly required; the report accurately says one was not performed.
No claim is made that a unit-test pass or a bibliography guarantees full credit.

## Numerical and implementation checks

- Read all 135 frozen source files and re-extracted every definition/module range
  in memory. All 2,767 resulting chunks match stored metadata, source text, IDs,
  and line ranges. Repeated extraction was identical. Source totals: 60,406 lines.
- Verified all five checkout HEADs equal the manifest commits. No extraction
  failures are recorded. Empty source files count as files even if they emit no
  nonempty chunk.
- Matched live judgment consolidation to the exported 2,217 records, including
  grade, source, and reason. Sources: 1,969 generated; 228 human review; 20 audit.
- Verified grades 0/1/2/3/4 have counts 1,287/531/219/96/84, respectively; 399 pairs
  meet the grade >= 2 threshold. The twenty selected audit items include eight
  changes relative to the original suggestions.
- Verified the expanded pool retains all original 2,000 pairs, adds exactly 217,
  has 50-62 candidates per question, and covers every saved top-ten result.
- Verified bank/active splits: original bank 10 development + 40 test; active
  subset 10 development + 30 test. Each library contributes 2 development + 6 test
  questions to scoring. The active types are 20 feature-location, 15 behavior,
  and 5 named-error questions.
- Independently recalculated nDCG, MRR, and pool-limited recall for every one of
  the 160 saved rankings. They match all per-query saved values and aggregate
  development/test/all means. Independently reproduced all twelve test bootstrap
  intervals (four methods x three metrics, 10,000 resamples, seed 42).
- Replayed all eighty BM25/random rankings: ordered chunk IDs match the saved
  runs. Every saved result matches its canonical repository chunk.
- Verified saved semantic configuration and corpus fingerprints. Saved window
  counts are Flask 903, Requests 599, HTTPX 880, Click 1,225, FastAPI 1,734: 5,341
  total. Semantic/model inference was not rerun.
- Checked the rounded repository and overlap tables against saved metrics.
- Checked Flask, Click, and FastAPI example ranks and FastAPI's exact line range
  and cache logic against saved rankings and frozen source.
- Ran the existing suite: 34 tests passed. The suite checks structural and
  implementation properties; it is not an independent relevance-label study.
- Checked the five research references against publisher/author/ACL/arXiv pages.

| Method | Test nDCG@10 | Test MRR@10 | Test pool-limited Recall@10 |
|---|---:|---:|---:|
| Random | 0.053 | 0.113 | 0.053 |
| BM25 | 0.396 | 0.622 | 0.338 |
| Semantic | 0.461 | 0.800 | 0.351 |
| Hybrid | 0.549 | 0.751 | 0.441 |

## Clarifications made

1. Distinguished the original seed-42 split (2 development / 8 test per library)
   from the later reduced subset (2 development / 6 test). Documented selection
   policy and possible selection bias; did not call it a fresh random sample.
2. Explained the original pool's retention rules: previously reviewed chunks,
   random@10, homework-BM25@10, package-BM25@10, then prior-BM25 fill.
3. Defined identifier-overlap tags and separated their diagnostic stopword
   filtering from BM25's no-stopword-removal tokenization.
4. Corrected the generator description: first usable excerpt rather than
   necessarily rank one; included 18-line cap, token limits, decoding, revision.
5. Added actual saved semantic package versions and CPU thread count.
6. Distinguished nDCG's zero-ideal condition from MRR/recall's lack of grade-2
   relevant chunks.
7. Removed any implication that a truncation-only model was evaluated. Windowing
   is implemented, but there is no truncation/windowing ablation.
8. Added actual validation results and updated the reproducibility appendix to
   acknowledge baseline replay and independent rescoring during this audit.
9. Described the five specific-function-or-error questions as named-error
   questions, matching their actual wording.

## Project-update feedback reconciliation

The supplied feedback refers to developer patches as ground truth and a
Random/Grep-only update with a November 8 milestone. Inspection of the actual
`IR_Project_Update.pdf` in Downloads instead finds Random/BM25 results, an
explicit BM25 baseline, and a plan for semantic retrieval and RRF. It contains
no Grep or developer-patch experiment. This discrepancy is documented rather
than treated as evidence that those experiments were performed. No claim is
made that the original November milestone was met.

The final report now explicitly fixes method roles across Introduction,
Methods, and Results: Random control; BM25 lexical baseline; semantic encoder
comparison; hybrid RRF combined approach. All four have saved rankings and
shared-pool results. BM25 uses individual query tokens and identifier
components, not a full-query exact-phrase match. No additional Grep run or
unmeasured claim of improvement over Grep was invented. Data clarifies that
labels apply to question-chunk pairs, not whole files or developer patches.

## Remaining limitations

Most relevance labels have not been independently human-validated. Recalculation
confirms that the metrics follow the recorded grades; it cannot establish that
those grades are correct. The audit did not rerun semantic generation, collect a
user study, perform parameter ablations, measure agreement between independent
raters, or perform a paired significance test. Cross-environment latency remains
descriptive. Those limits are preserved in the report.

The machine-readable audit is included in the LaTeX ZIP at
`evidence/report_audit.json`. Its 2,610 checks include repeated per-result and
per-query consistency checks, not 2,610 independent experiments.

## Team distribution update

Section 9 now describes both members' recorded contributions using commit authors,
messages, changed files, and annotation reviews. See `team_contribution_evidence.md`.
No percentages, sole-authorship claim, or unrecorded recording/writing roles were
inferred. This replaces the earlier incomplete team-section placeholder.
