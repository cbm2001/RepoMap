# Team contribution evidence

This account uses commit authors, messages, and changed files in the local
history at `07a0d5e`, plus the current conversation. It describes recorded
contributions, not exclusive code authorship, relative effort, or hours.
Implementation and writing assistance remain disclosed separately in the report.

## Cheryl Mattam (`cbm2001`)

| Recorded contribution | Evidence |
|---|---|
| Project setup, repository manifest, dependencies, initial README | `f6fcbed` |
| Frozen corpus/extraction pipeline, question bank, pilot questions, initial BM25/random search, extraction/search tests | `3895a8f` (`came up with questions for each repo`) |
| Annotation interface/support, candidate-pool construction, development runner, annotation tests | `d7c6dc3` (`midway updates`) |
| Annotation guide and guided audit records | `bce5c47` (`annotation updated.`); numbered audit filenames are not treated as proof of two independent raters |
| Semantic window embeddings, RRF hybrid, model/configuration setup, expanded pool, annotation consolidation extensions, local HTTP interface and UI, 119 Annotator 1 expanded reviews | `d458701` |
| Demo checks, selected development error analysis, data/methods evidence notes | `82ba57d` (`tested demo`) |
| Original-label reconciliation/freeze policy, integrity checks, provenance updates | `32031cb` (`reviewed original labels.`) |

## Yuganshi Agrawal (`yuganshiii`)

| Recorded contribution | Evidence |
|---|---|
| Initial evaluation implementation/tests, all-question baseline runner/results, identifier-overlap tagging, `inspect_results.ipynb` | `9ca5091` |
| Evaluation updates and test-split baseline metrics/figure | `8a34355` |
| 98 Annotator 2 expanded-pool reviews | `499ffda` |
| Consolidated completed expanded-pool judgments; final development/test/all four-method metrics, coverage, and result figures | `9244a0d` |
| Report fact sheet containing verified results and outline | `07a0d5e` |

## Shared and unrecorded work

- Both contributed to annotation: 119 and 98 added pairs, respectively. The eleven
  earlier human-review overrides and twenty guided audit judgments are separate
  from these expanded-review totals.
- Evaluation work spans both authors: Yuganshi introduced the metric/evaluation
  tools; Cheryl extended consolidation, source validation, and frozen-label
  safeguards; Yuganshi committed the completed final scoring outputs.
- The current conversation shows Cheryl directing demo/presentation preparation
  and report review, but Git has no committed slide deck, final report PDF, or
  video recording. The section does not invent a division of report prose,
  narration, video editing, or recording responsibilities.
- Commit counts (seven and five) were inspected for navigation only and are not
  used as effort percentages. No equality or unequal-work claim is inferred.

The final report uses this recorded scope to describe work distribution without
leaving a placeholder for unverified responsibilities.
