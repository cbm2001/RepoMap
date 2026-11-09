"""Score ranked runs with nDCG@10, MRR@10 and Recall@10 against the pooled relevance grades.

Grades come from the saved AI draft grades, overridden by any human journal entry for
the same (question, chunk). A retrieved chunk without a grade is an error: unjudged
chunks are never counted as grade zero. Recall is limited to the judged pool.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import random
from statistics import mean

from annotation_support import annotator_id
from extract import ROOT

K = 10
POOL = ROOT / 'data/annotation/pools/reduced_v3'
DEFAULT_RUNS = ROOT / 'data/runs/baselines.all40.package_bm25.jsonl'
METRICS = ['ndcg', 'mrr', 'recall']
LABELS = {'ndcg': 'nDCG@10', 'mrr': 'MRR@10', 'recall': 'Recall@10'}


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def load_questions():
    """Load the frozen question bank, checking its recorded checksum.

    The checksum was recorded on CRLF line endings; a Git checkout may have converted
    the file to LF. Both spellings of the same content are accepted.
    """
    path = ROOT / 'config/evaluation_questions.json'
    expected = (ROOT / 'config/evaluation_questions.sha256').read_text().split()[0]
    raw = path.read_bytes()
    candidates = {raw, raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')}
    if not any(hashlib.sha256(c).hexdigest() == expected for c in candidates):
        raise ValueError('Question file differs from its recorded checksum.')
    return json.loads(raw.decode('utf-8'))['questions']


def load_grades():
    """Return {(query_id, chunk_id): (grade, source)} with human journals taking priority."""
    grades = {}
    for record in read_jsonl(ROOT / 'data/annotation/llm_suggestions.jsonl'):
        if record['suggested_grade'] is not None:
            grades[(record['query_id'], record['chunk_id'])] = (record['suggested_grade'], 'ai_draft')
    for path in sorted((ROOT / 'data/annotation/judgments').glob('*.jsonl')):
        for record in read_jsonl(path):
            annotator_id(record['annotator'])  # reject malformed records early
            if (record['status'] == 'judged' and record['grade'] is not None
                    and record.get('origin', 'human') == 'human'):
                grades[(record['query_id'], record['chunk_id'])] = (record['grade'], 'human_review')
    return grades


def load_pools():
    pools = defaultdict(set)
    for record in read_jsonl(POOL / 'candidates.jsonl'):
        pools[record['query_id']].add(record['chunk_id'])
    return pools


def dcg(gains):
    return sum(g / math.log2(i + 2) for i, g in enumerate(gains))


def gain(grade):
    return 2 ** grade - 1


def score_run(ranked_grades, pool_grades, threshold):
    """Metrics for one run. Returns None for a metric that is undefined for this question."""
    ideal = dcg([gain(g) for g in sorted(pool_grades, reverse=True)[:K]])
    ndcg = dcg([gain(g) for g in ranked_grades[:K]]) / ideal if ideal > 0 else None
    relevant_in_pool = sum(g >= threshold for g in pool_grades)
    if relevant_in_pool == 0:
        return {'ndcg': ndcg, 'mrr': None, 'recall': None}
    hits = [g >= threshold for g in ranked_grades[:K]]
    first = next((i for i, hit in enumerate(hits, start=1) if hit), None)
    return {'ndcg': ndcg, 'mrr': 1 / first if first else 0.0, 'recall': sum(hits) / relevant_in_pool}


def bootstrap_ci(values, resamples=10000, seed=42):
    if len(values) < 2:
        return (None, None)
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(resamples))
    return means[int(0.025 * resamples)], means[int(0.975 * resamples) - 1]


def load_overlap_tags():
    path = ROOT / 'config/identifier_overlap.json'
    return json.loads(path.read_text(encoding='utf-8'))['tags'] if path.exists() else {}


def evaluate(runs, questions, grades, pools, threshold, overlap_tags=None):
    by_id = {q['query_id']: q for q in questions}
    overlap_tags = overlap_tags or {}
    rows, sources = [], Counter()
    for run in runs:
        query_id = run['query_id']
        if query_id not in pools:
            raise ValueError(f'{query_id} is not in the annotation pool.')
        ranked = []
        for result in run['results'][:K]:
            key = (query_id, result['chunk_id'])
            if key not in grades:
                raise ValueError(f'Ungraded retrieved chunk for {query_id}: {result["qualified_name"]}. '
                                 'Judge it before scoring; it is not counted as grade zero.')
            ranked.append(grades[key][0])
            sources[grades[key][1]] += 1
        pool_grades = [grades[(query_id, c)][0] for c in pools[query_id] if (query_id, c) in grades]
        if len(pool_grades) != len(pools[query_id]):
            raise ValueError(f'{query_id}: some pooled chunks are ungraded.')
        question = by_id[query_id]
        rows.append({
            'query_id': query_id, 'method': run['method'], 'split': question['split'],
            'repository': question['repository'], 'question_type': question['question_type'],
            'identifier_overlap': overlap_tags.get(query_id) or 'untagged',
            'retrieval_ms': run['retrieval_ms'], **score_run(ranked, pool_grades, threshold),
        })
    return rows, sources


def summarize(rows, key=None):
    """Mean of each metric per method (and per key value) over questions where it is defined."""
    groups = defaultdict(list)
    for row in rows:
        groups[(row[key] if key else 'all', row['method'])].append(row)
    summary = {}
    for (group, method), items in sorted(groups.items()):
        entry = {'questions': len(items), 'retrieval_ms': mean(r['retrieval_ms'] for r in items)}
        for metric in METRICS:
            values = [r[metric] for r in items if r[metric] is not None]
            low, high = bootstrap_ci(values)
            entry[metric] = {'mean': mean(values) if values else None, 'n': len(values),
                             'ci95': [low, high]}
        summary.setdefault(group, {})[method] = entry
    return summary


def print_table(title, summary):
    print(f'\n{title}')
    print(f'{"group":<26}{"method":<8}{"n":>4}  ' + '  '.join(f'{LABELS[m]:>10}' for m in METRICS) + '  ms/query')
    for group, methods in summary.items():
        for method, entry in methods.items():
            cells = '  '.join(f'{entry[m]["mean"]:>10.3f}' if entry[m]['mean'] is not None else f'{"n/a":>10}'
                              for m in METRICS)
            print(f'{group:<26}{method:<8}{entry["questions"]:>4}  {cells}  {entry["retrieval_ms"]:.1f}')


def plot(summary_all, path, threshold, split_label=''):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    methods = [('random', 'Random', '#9AA0A6'), ('bm25', 'BM25', '#1A73E8')]
    fig, ax = plt.subplots(figsize=(8, 5), dpi=200)
    width = 0.36
    for offset, (method, label, color) in zip([-width / 2, width / 2], methods):
        means = [summary_all['all'][method][m]['mean'] for m in METRICS]
        errors = [[means[i] - summary_all['all'][method][m]['ci95'][0] for i, m in enumerate(METRICS)],
                  [summary_all['all'][method][m]['ci95'][1] - means[i] for i, m in enumerate(METRICS)]]
        positions = [i + offset for i in range(len(METRICS))]
        ax.bar(positions, means, width, yerr=errors, capsize=4, label=label, color=color)
        for x, value, top in zip(positions, means, errors[1]):
            ax.text(x, value + top + 0.015, f'{value:.2f}', ha='center', va='bottom', fontsize=11)
    n = summary_all['all']['bm25']['questions']
    ax.set_xticks(range(len(METRICS)))
    ax.set_xticklabels([LABELS[m] for m in METRICS], fontsize=13)
    ax.set_ylabel('Mean score over questions', fontsize=13)
    ax.set_xlabel('Metric', fontsize=13)
    ax.set_ylim(0, 1.0)
    ax.tick_params(axis='y', labelsize=12)
    ax.set_title(f'Random vs BM25 baselines ({n} {split_label}questions, 95% bootstrap CI)\n'
                 f'Recall/MRR count grade >= {threshold} as relevant', fontsize=13)
    ax.legend(fontsize=12)
    ax.grid(axis='y', alpha=0.3)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', default=str(DEFAULT_RUNS))
    parser.add_argument('--threshold', type=int, default=2, help='Minimum grade counted relevant for MRR and Recall.')
    parser.add_argument('--split', choices=['all', 'development', 'test'], default='all',
                        help='Score only the questions of one split (default: all 40).')
    parser.add_argument('--output')
    parser.add_argument('--figure')
    args = parser.parse_args()
    suffix = '' if args.split == 'all' else f'_{args.split}'
    args.output = args.output or str(ROOT / f'data/runs/baseline_metrics{suffix}.json')
    args.figure = args.figure or str(ROOT / f'data/runs/baseline_metrics{suffix}.png')
    runs = read_jsonl(__import__('pathlib').Path(args.runs))
    questions = load_questions()
    if args.split != 'all':
        in_split = {q['query_id'] for q in questions if q['split'] == args.split}
        runs = [r for r in runs if r['query_id'] in in_split]
        if not runs:
            raise ValueError(f'No runs for the {args.split} split.')
    rows, sources = evaluate(runs, questions, load_grades(), load_pools(), args.threshold,
                            load_overlap_tags())
    result = {
        'runs_file': args.runs, 'split': args.split, 'k': K, 'relevance_threshold': args.threshold,
        'ndcg_gain': '2^grade - 1', 'runs_scored': len(rows),
        'retrieved_item_grade_sources': dict(sources),
        'note': 'Recall is limited to the judged pool; metrics undefined for a question (no relevant '
                'chunk in its pool) are excluded from that metric, see n.',
        'overall': summarize(rows),
        'by_split': summarize(rows, 'split'),
        'by_repository': summarize(rows, 'repository'),
        'by_question_type': summarize(rows, 'question_type'),
        'by_identifier_overlap': summarize(rows, 'identifier_overlap'),
        'per_query': rows,
    }
    pathlib_output = __import__('pathlib').Path(args.output)
    pathlib_output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f'{len(rows)} runs scored; grade sources of retrieved items: {dict(sources)}')
    for title, key in [('Overall', 'overall'), ('By split', 'by_split'),
                       ('By repository', 'by_repository'), ('By question type', 'by_question_type'),
                       ('By identifier overlap', 'by_identifier_overlap')]:
        print_table(title, result[key])
    plot(result['overall'], args.figure, args.threshold, '' if args.split == 'all' else f'{args.split} ')
    print(f'\nSaved {args.output} and {args.figure}')


if __name__ == '__main__':
    main()
