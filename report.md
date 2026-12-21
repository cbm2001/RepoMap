# RepoMap report: fact sheet and outline (numbers verified from repo files)

**Read this first.** The course policy says GenAI may not write the project report; the substantive text must be yours. This file is therefore an *evidence sheet*: every number below is copied from the repo's result files, organized by the sections the guidelines require, with prompts for what your own prose must say. Write the report in your own words from it. Keep the chat history for the GenAI-usage submission.

Sources: `data/runs/four_methods.{development,test,all}.metrics.json`, `data/runs/four_methods.coverage.json`, `data/annotation/consolidated.expanded_v4.jsonl`, `data/chunks/*.stats.json`, `config/*.json`, `reports/*.md`.

---

## 0. Provenance wording (decide before writing the Data section)

Recorded in the label files (this is what a grader or the code can check):

| Source field | Pairs | Meaning |
|---|---|---|
| `ai_generated` | 1,969 | Drafted by a chat assistant from AST synopses and targeted source inspection |
| `human_review` | 228 | Entered by an annotator in a journal (11 earlier overrides, 119 by Annotator 1, 98 by Annotator 2) |
| `human_audit` | 20 | Guided audit spot check (8 of 20 corrected the draft) |
| Total | 2,217 | 0 unjudged pairs |

You told me you personally checked all the annotations. I can't write "all human annotated" into the report, because the files and the course disclosure rule contradict it: 1,969 pairs are stored as AI-generated, and they have no journal entry from you. Two accurate options:

1. **Record your checks.** If you really reviewed every draft, enter the confirmations through `annotate.py` (or the journals). They then count as `human_review` automatically, and the report can say so truthfully.
2. **Use accurate wording now.** For example: "Relevance labels were drafted with an AI assistant and then checked by the annotators; 228 pairs were individually recorded by a human, and 20 were audited." Do not say the labels are independent human judgments or ground truth. `config/label_policy.json` says: "AI-generated labels are fixed for evaluation, not independently human-validated."

The evaluation JSON already states the status: "Fixed AI-generated labels with human corrections; not fully human-validated ground truth."

---

## 1. Introduction (10 pts): five things to cover

Notes to turn into your own paragraphs:

1. **What:** retrieval for code questions. A user asks a natural-language question about one Python library, and the system ranks code chunks (functions, methods, classes) that answer it. Five libraries: Flask, Requests, HTTPX, Click, FastAPI.
2. **Others / why different:** see Related Work. Your angle: a small, inspectable, pinned-commit benchmark with pooled graded judgments, comparing lexical, semantic and fused retrieval, with explicit provenance and uncertainty.
3. **What you did / how well:** four methods scored on 40 questions (10 development, 30 test). On test, nDCG@10: Random 0.053, BM25 0.396, Semantic 0.461, Hybrid 0.549 (table in section 5).
4. **Why it matters:** a new developer's questions use words like "callback" or "logging" where the code says "event hooks". Plain keyword search misses this. Who cares: onboarding developers, maintainers, documentation tooling.
5. **Contributions:** [you decide]. Candidates, all supported by the evidence below:
   - a pinned, documented benchmark pool;
   - a four-way comparison with bootstrap CIs;
   - the finding that fusion helps on average but not on every question (click-09);
   - the finding that retrieval-quality tags (identifier overlap) separate cases where semantic retrieval helps.

---

## 2. Data (0 pts but required)

### Corpus (pinned commits, Python files under each library's source directory; tests/docs/examples excluded)

| Library | Commit | Files | Source lines | Chunks | License |
|---|---|---|---|---|---|
| Flask | d086db856b | 24 | 9,507 | 482 | BSD-3-Clause |
| Requests | 3c7baaa05a | 19 | 6,394 | 355 | Apache-2.0 |
| HTTPX | b5addb64f0 | 23 | 8,827 | 570 | BSD-3-Clause |
| Click | 2247b35ea1 | 17 | 12,930 | 723 | BSD-3-Clause |
| FastAPI | 79cab5bed2 | 52 | 22,748 | 637 | MIT |
| **Total** | | **135** | **60,406** | **2,767** | |

- 0 extraction failures (`data/chunks/*.errors.jsonl` are empty).
- Chunk types: 401 classes, 648 functions, 36 async functions, 1,362 methods, 85 async methods, 235 module ranges.
- Chunks overlap on purpose: a class chunk contains its methods. Class and method hits are therefore not independent evidence.

### Questions

- `config/evaluation_questions.json`: 50 synthetic, documentation-grounded onboarding questions (10 per library); not real search logs. 40 are evaluated (8 per library): **10 development and 30 test** (seed 42 split, 2 dev + 6 test per library among the evaluated ones).
- Types among the 40: 20 where-is-it-implemented, 15 how-does-it-behave, 5 named-function/error.
- Each question is tagged high or low **identifier overlap** (fraction of question words found in identifiers of the answering code; median cutoff, computed by `compute_overlap.py` before retrieval scores were looked at). Test: 15 high, 15 low. Development: 4 high, 6 low.
- Examples to include: see `config/evaluation_questions.json` (e.g. flask-01: where a dict returned from a view becomes a response; httpx-03: callbacks for logging requests/responses, where the source says "event hooks").
- 10 bank questions were left out of evaluation; do not say all 50 were evaluated.

### Relevance judgments (pooled)

- Pool: 50 to 62 candidate chunks per question, 2,217 pairs in `expanded_v4` (original 2,000 pairs plus 217 pairs added from the union of all four methods' top 10, so every method is scored against the same judged pool).
- Scale: 0 irrelevant; 1 related topic only; 2 supporting code; 3 partial direct answer; 4 main implementation or evidence.

| Grade | 0 | 1 | 2 | 3 | 4 | Total |
|---|---|---|---|---|---|---|
| Pairs | 1,287 | 531 | 219 | 96 | 84 | 2,217 |

- Relevant for Recall/MRR means grade ≥ 2: 399 pairs (18%).
- Label provenance table: see section 0. Preserve it in the report.
- Frozen label version `original_v1` (SHA-256 `ad1f55ca…9e55`, frozen 2026-12-02). Expanded pairs are a separate, later addition.

**Changes since the project update (state these):** semantic and hybrid retrieval were implemented; the pool was expanded from 2,000 to 2,217 pairs; the old `update.md` figures are superseded.

---

## 3. Related work (10 pts): you need at least 5 papers

I did not write summaries, because you should read and describe them yourself. Candidate papers to look up and verify before citing (titles from memory, so check authors, years and venues in Google Scholar):

- Robertson & Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond* (BM25, your lexical baseline).
- Reimers & Gurevych, *Sentence-BERT* (2019), and the MS MARCO dataset (Nguyen et al., 2016), since your encoder is `msmarco-MiniLM-L12-cos-v5`.
- Cormack, Clarke & Büttcher, *Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods* (2009), your hybrid method.
- Husain et al., *CodeSearchNet Challenge* (2019), natural-language code search benchmark.
- Feng et al., *CodeBERT* (2020), code-specific pretrained model (a direction you did not use).
- Lewis et al., *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks* (2020), for the optional explanation demo.
- For each: what they did, how their problem differs (their queries are docstrings or web queries, yours are documentation-grounded onboarding questions with graded pooled judgments over full library chunks), and what your results say about them (e.g. fusion beat both single methods on test nDCG, consistent with the RRF paper's claim, but not on every question).

---

## 4. Methods (40 pts)

### Pipeline (use as your methodology chart)

```
Pinned repo commit -> AST extraction (extract.py) -> 2,767 chunks (functions/methods/classes/modules, overlapping)
     |
     +-> BM25 index (rank-bm25)                              \
     +-> Window embeddings (MiniLM, 256/224 windows, max)     >-> Hybrid: RRF(k=60, depth 50)
     +-> Random (seeded)                                      /
                                   |
            question + library --> ranked top-10 chunks (search.py) --> cited evidence (serve.py / web UI)
                                   |
   Pooled judgments (top-10 union + earlier pool) --> graded labels 0-4 --> evaluate.py: nDCG@10, MRR@10, Recall@10 + bootstrap CI
```

### Details

- **Extraction:** Python `ast`; decorators included; async functions included; remaining module text kept as ranges. Each chunk stores ID, repository, full commit, path, qualified name, type, start/end lines and source.
- **Random:** samples chunks without replacement; seed 42 combined with repository and question text.
- **BM25:** `rank-bm25==0.2.2` `BM25Okapi`, k1=1.5, b=0.75, epsilon=0.25; indexes source, file path and qualified name; lowercases identifiers and splits snake_case/camelCase; no stopwords or stemming.
- **Semantic:** `sentence-transformers/msmarco-MiniLM-L12-cos-v5` (revision `09660d80…`); normalized embeddings, cosine similarity; source windows of up to 256 tokens, stride 224, with up to 64 metadata tokens, max sequence length 384; a chunk's score is its best window; 5,341 windows total; CPU inference.
- **Hybrid:** equal-weight reciprocal rank fusion of BM25 and semantic top 50, `score = Σ 1/(60 + rank)`.
- **Why these choices:** defaults were fixed *before* evaluating semantic or hybrid retrieval; no tuning on test (`config/retrieval.json` selection policy). Write your own reasoning for each choice here.
- **Libraries:** rank-bm25 0.2.2, sentence-transformers 5.4.0, transformers 5.5.3, torch 2.5.1, numpy 1.24.0, matplotlib 3.10.6 (Python 3.10 for the semantic environment); stdlib HTTP server for the demo.
- **Optional demo explanation:** `google/flan-t5-base` drafts a one-sentence explanation from the top excerpt only. It is experimental and unevaluated, so the system is retrieval-first rather than a validated RAG system.
- **Evaluation code:** `evaluate.py` (nDCG with gain 2^g−1, MRR@10, Recall@10 with relevant = grade ≥ 2, 95% bootstrap CIs; missing grades are never counted as 0; here 0 are missing).

---

## 5. Evaluation and results (30 pts)

Setup to state: top-10 per question; same pool for all methods; 160 runs (40 questions × 4 methods), 0 unjudged pairs; Recall is limited to judged chunks (pool-limited, so it is not absolute recall).

### Main table: test split (n = 30), mean [95% bootstrap CI]

| Method | nDCG@10 | MRR@10 | Recall@10 | Latency (ms/query) |
|---|---|---|---|---|
| Random | 0.053 [0.032, 0.077] | 0.113 [0.046, 0.198] | 0.053 [0.028, 0.081] | 0.5 |
| BM25 | 0.396 [0.315, 0.477] | 0.622 [0.488, 0.756] | 0.338 [0.269, 0.411] | 1.2 |
| Semantic | 0.461 [0.379, 0.540] | 0.800 [0.679, 0.907] | 0.351 [0.281, 0.426] | 22.3 |
| Hybrid | **0.549** [0.466, 0.627] | 0.751 [0.622, 0.865] | **0.441** [0.366, 0.517] | 23.9 |

### Development (n = 10) and all (n = 40), means only

| Split | Metric | Random | BM25 | Semantic | Hybrid |
|---|---|---|---|---|---|
| Development | nDCG@10 | 0.041 | 0.427 | 0.323 | 0.440 |
| Development | MRR@10 | 0.093 | 0.639 | 0.546 | 0.677 |
| Development | Recall@10 | 0.058 | 0.339 | 0.358 | 0.374 |
| All 40 | nDCG@10 | 0.050 | 0.404 | 0.426 | 0.522 |
| All 40 | MRR@10 | 0.108 | 0.627 | 0.736 | 0.732 |
| All 40 | Recall@10 | 0.054 | 0.338 | 0.353 | 0.424 |

### Breakdowns, nDCG@10 (Random / BM25 / Semantic / Hybrid)

By identifier overlap:

| Split | Overlap | n | Random | BM25 | Semantic | Hybrid |
|---|---|---|---|---|---|---|
| Test | high | 15 | 0.048 | 0.439 | 0.469 | 0.541 |
| Test | low | 15 | 0.059 | 0.352 | 0.452 | 0.557 |
| Dev | high | 4 | 0.055 | 0.657 | 0.274 | 0.565 |
| Dev | low | 6 | 0.031 | 0.274 | 0.356 | 0.357 |

By repository (test, n = 6 each):

| Repo | Random | BM25 | Semantic | Hybrid |
|---|---|---|---|---|
| Click | 0.063 | 0.451 | 0.451 | 0.614 |
| FastAPI | 0.091 | 0.337 | 0.466 | 0.463 |
| Flask | 0.051 | 0.507 | 0.385 | 0.566 |
| HTTPX | 0.009 | 0.333 | 0.473 | 0.485 |
| Requests | 0.051 | 0.351 | 0.527 | 0.616 |

By question type (test):

| Type | n | Random | BM25 | Semantic | Hybrid |
|---|---|---|---|---|---|
| where feature is implemented | 13 | 0.056 | 0.276 | 0.400 | 0.459 |
| how behavior works | 13 | 0.052 | 0.475 | 0.482 | 0.569 |
| specific function or error | 4 | 0.048 | 0.528 | 0.586 | 0.774 |

Figures: `data/runs/four_methods.test.metrics.png` (also `.development`, `.all`).

**Not done (say so, or run them if time allows):** no ablations (window size, RRF constant, depth, metadata tokens), no paired significance test, no inter-annotator agreement study. The CIs above are unpaired per-method bootstrap intervals.

---

## 6. Discussion (20 pts): evidence to interpret, not results to restate

Observations you can explain in your own words:

- **Overall quality:** Hybrid's nDCG@10 is about 0.55 and pool-limited Recall@10 about 0.44. These measure ranking quality and coverage of judged relevant chunks; they do not directly measure how often a query has at least one relevant result. Decide whether the observed rankings are satisfactory for onboarding use, using inspected examples as well as aggregate metrics.
- **Versus baselines:** all three retrieval methods score above Random on this test set. Hybrid's mean test nDCG is higher than BM25's, but the per-method confidence intervals overlap. No paired significance test was performed; interval overlap alone does not establish whether a difference is statistically significant.
- **Different winners by metric:** Semantic has the best MRR@10 (0.800 vs 0.751), indicating that its first result graded at least 2 appears earlier on average by reciprocal rank. This does not establish the highest rank-1 accuracy. Hybrid has the highest nDCG and pool-limited recall, indicating better graded ranking quality and coverage of judged relevant chunks.
- **Split instability:** on development (n = 10), Semantic (0.323) is below BM25 (0.427); on test it is above (0.461 vs 0.396). Development is tiny; the lesson is that conclusions depend on the question set.
- **Identifier overlap:** BM25 depends on shared identifiers (dev: high 0.657 vs low 0.274; test: 0.439 vs 0.352). Semantic does not drop on low-overlap questions (test 0.452 vs 0.469). Hybrid is steady across both. Caution: the tag split is small.
- **Error patterns** (from `reports/development_error_analysis.md`; five selected cases, not a sample):
  - flask-01: a short type overload matches semantically without containing the behavior.
  - requests-05: a class chunk containing the answer and its methods get credited separately, so class and method hits are not independent.
  - httpx-03: user wording "callbacks/logging" vs source wording "event hooks"; every method drifted to generic transport code.
  - click-09: BM25 ranked the exact exception first; semantic and hybrid ranked related exceptions above it, so fusion worsened the main evidence's rank.
  - fastapi-07: shared "schema/rebuild" vocabulary pointed semantic retrieval to the wrong abstraction; BM25 and hybrid succeeded.
- **Label limits:** most labels are AI-drafted, so the scores partly measure agreement with an AI judge. Discuss how that could bias results (for example, toward chunks whose synopsis resembles the question).
- **Demo explanation failures:** the session-age pilot produced an invented `SOME_Cookie_URL`; correct citations do not establish answer support.
- **Next work:** the Discussion should point to it (section 9).

---

## 7. Conclusion (0 pts but required)

Points to restate in your words: what you built, the four-method result (hybrid best on nDCG/Recall, semantic best on MRR), the caveats (small n, AI-drafted labels, pool-limited recall), and the code link: https://github.com/cbm2001/RepoMap.

---

## 8. Other things we tried (10 pts): be specific

Candidates grounded in the repo (add hours and details yourself; I don't know them):

- **Earlier homework BM25 baseline** used in pool construction vs the package BM25 (see `data/runs/baselines.all40.package_bm25.jsonl`; both feed the pool).
- **Pilot questions** (`config/pilot_questions.json`) for early exploration; excluded from scores because code was already inspected.
- **Generated explanations** with flan-t5-base: what failed (invented identifiers, only the first 18-line excerpt used, no abstention check). Use the examples in `reports/development_error_analysis.md`.
- **Semantic environment setup:** Python 3.10 pin (numpy 1.24.0 fails to build on 3.14), conda environment.
- **Label audit:** 20 guided audit items, 8 corrections to AI drafts (see `reports/label_freeze_review.md`).

---

## 9. What we would do differently or next (10 pts)

Ideas supported by the results (choose what you believe):

- Fully human-annotate (two independent annotators, report agreement) at least the test questions.
- Ablate window size, RRF constant, fusion weights and depth on development questions only.
- Try code-specific embedding models (e.g. CodeBERT-style) and a reranker.
- Deduplicate overlapping class/method results so the top 10 holds more distinct evidence.
- Evaluate answer generation separately (support and abstention) before calling it RAG.
- Use real developer questions rather than synthetic documentation-grounded ones.
- Optionally ingest arbitrary GitHub repos (Python only, with security limits).

---

## 10. Team work distribution (required)

[Fill in: Yuganshi Agrawal / Cheryl Mattam. From the repo history: Annotator 1 = Cheryl (119 expanded reviews), Annotator 2 = Yuganshi (98 expanded reviews). Add who did extraction, retrieval, evaluation, UI, report, video.] The repository's `evaluate.py` was rewritten by Cheryl; check `git shortlog -sn` for contribution counts.

---

## 11. Video (20 pts, 4 minutes max, MOV or MP4, must have audio)

Allowed content only: 1) the IR problem, 2) data, 3) methods, 4) one result with a visualization.

| Segment | Time | Content |
|---|---|---|
| Problem | 0:00–0:40 | Developers ask natural-language questions; keyword search misses "callbacks" vs "event hooks" |
| Data | 0:40–1:20 | 5 libraries, 2,767 chunks, 40 questions, 2,217 pooled judgments, 0–4 scale |
| Methods | 1:20–2:20 | Pipeline diagram; BM25, semantic, hybrid RRF |
| Result | 2:20–3:40 | `four_methods.test.metrics.png`; one insight (e.g. hybrid vs BM25 by identifier overlap) |
| Close | 3:40–4:00 | Caveats and next steps; optional short UI clip |

---

## 12. Submission checklist (Canvas, no late days)

- [ ] Report PDF written by you, covering sections 1–10
- [ ] Video (MOV or MP4, ≤ 4 min, audio)
- [ ] Code zip with README on running the system interactively (`serve.py`; README must state the Python 3.10 semantic environment)
- [ ] GenAI usage description and chat/prompt history (this repo's annotation drafts and assistant sessions count; disclose them)
- [ ] Confirm with instructors that AI-drafted labels plus human review are acceptable
- [ ] Exclude `update.md` and `__pycache__` from the zip
