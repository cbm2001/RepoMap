from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
p=ROOT/'output/pdf/RepoMap_Final_Report_LaTeX/main.tex'
text=p.read_text(encoding='utf-8')
edits={
"The question bank contains fifty synthetic, documentation-grounded questions, ten per library. The evaluated subset contains forty questions, eight per library. A reproducible split assigns two development and six test questions per library, yielding ten development and thirty test questions. Ten bank questions are outside the scored subset; the report therefore does not claim evaluation on all fifty.":
"The question bank contains fifty synthetic, documentation-grounded questions, ten per library. The original seed-42 split assigns two development and eight test questions per library. Annotation workload was later reduced to forty evaluated questions, eight per library, leaving ten development and thirty test questions (two development and six test per library). Subset selection retained reviewed questions and named-error coverage, then used query-ID order; it did not use grade values. All ten excluded bank questions belong to the test split. Because the reduction was not a fresh random sample, the scored subset may favor the retained topics. The report does not claim evaluation on all fifty.",
"It includes candidates retained from earlier random and BM25 retrieval stages.":
"Its construction retains previously reviewed chunks and top-ten results from random retrieval, earlier homework BM25, and package BM25, then fills to fifty using prior BM25 depth. Stable task-ID order hides ranking order during annotation; this is not a uniform random sample of fifty chunks.",
"Queries run on CPU; model loading and document embedding are excluded from retrieval timing.":
"Queries run on CPU with four PyTorch threads; model loading and document embedding are excluded from retrieval timing.",
"An optional local \\code{google/flan-t5-base} component drafts an explanation from the leading excerpt. This component is experimental and is excluded from retrieval-quality metrics.":
"An optional local \\code{google/flan-t5-base} component uses the first excerpt that does not appear to be a pure overload declaration. This can differ from the top-ranked result. Excerpts contain at most eighteen lines; generation truncates input to 512 tokens, permits at most 128 new tokens, and uses deterministic three-beam decoding. The generator is pinned to revision \\path{7bcac572ce56db69c1ea7c8af255c5d7c9672fc2}. This component is experimental and is excluded from retrieval-quality metrics.",
"The repository supplies baseline and semantic dependency files and reproducible entry points.":
"The repository supplies separate baseline and semantic dependency files and reproducible entry points. Saved semantic-run metadata records Sentence Transformers 5.4.0, Transformers 5.5.3, PyTorch 2.5.1+cu124, and NumPy 1.24.0; the PyTorch build suffix does not mean these runs used a GPU.",
"The evaluator excludes a question from a metric if that metric is undefined because its pool has no relevant chunk; all thirty test questions have defined values in the main table.":
"nDCG is undefined when the ideal discounted gain is zero. MRR and recall are undefined when the pool contains no grade-at-least-2 chunk. Undefined values are excluded from their respective averages; all thirty test questions have defined values for all three metrics in the main table.",
"Each repository contributes only six test questions, so these are descriptive analyses rather than robust estimates of library-specific performance.":
"Each repository contributes only six test questions, so these are descriptive analyses rather than robust estimates of library-specific performance. The saved overlap tags use pooled chunks graded at least 3 to build a vocabulary from qualified names, paths, and code identifiers. The fraction of non-stopword question words found in that vocabulary is compared with the median: above-median questions are high, and the rest are low. String and comment tokens are normally excluded; the implementation uses a regex fallback if Python tokenization fails. This diagnostic preprocessing is separate from BM25 tokenization, which retains comments and uses no stopword removal.",
"The semantic implementation also moved from the risk of truncating long source chunks to overlapping windows. The current windowed approach covers source text more fully, but the project did not run a truncation-versus-windowing ablation and cannot quantify the benefit.":
"The implemented semantic design uses overlapping windows to address the risk of truncating long source chunks. A truncation-only system was not evaluated as a separate experimental condition, so no measured gain from windowing is claimed.",
"Numerical results come from the saved test/development metric files, corpus statistics, and consolidated labels; report preparation did not rerun retrieval, tune models, or change judgments.":
"Numerical results come from saved rankings, corpus statistics, and consolidated labels. The report audit independently recalculated metrics from saved rankings and replayed the eighty BM25/random rankings for verification. It did not rerun semantic-model inference, tune settings, change saved experimental runs, or modify judgments."
}
for old,new in edits.items():
    assert old in text,old[:100]
    text=text.replace(old,new)
anchor='\\section{Evaluation and Results}'
validation=r'''\subsection{Implementation validation}
The current validation suite passes all 34 tests, covering extraction boundaries, decorators, nested and asynchronous definitions, encodings, stable IDs, repository isolation, deterministic retrieval, judgment identity checks, frozen-label integrity, hand-computed metric examples, and reciprocal rank fusion. A separate report audit re-extracted all 135 source files without writing new corpora and reproduced all 2,767 stored chunks, including their text and line ranges. It also replayed eighty saved BM25/random rankings and independently recalculated per-query metrics for all 160 saved rankings, aggregate means, and test bootstrap intervals. Live judgment consolidation matched the committed export. These checks establish implementation consistency; they do not independently validate the relevance of generated labels. Semantic inference and answer generation were not rerun during this audit.

'''
assert anchor in text
text=text.replace(anchor,validation+anchor)
p.write_text(text,encoding='utf-8')
print('Updated',len(edits),'technical explanations and added validation subsection.')
