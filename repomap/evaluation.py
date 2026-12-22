"""Score ranked runs with nDCG@10, MRR@10 and Recall@10 against the pooled relevance grades.

Grades come from saved AI-generated labels, overridden by applicable human journals.
The original label version is frozen and checked against its recorded checksum.
Human entries are joined by (question, chunk). A retrieved chunk without a grade is an error: unjudged
chunks are never counted as grade zero. Recall is limited to the judged pool.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import random
from statistics import mean

from repomap.annotation import annotator_id
from repomap.annotation import read_frozen_json, validate_suggestion
from repomap.corpus import ROOT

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
    return read_frozen_json(ROOT / 'config/evaluation_questions.json',
                            ROOT / 'config/evaluation_questions.sha256')['questions']


def active_pool():
    settings = json.loads((ROOT / 'config/annotation_settings.json').read_text(encoding='utf-8'))
    return ROOT / settings['pool_directory']


def validate_label_freeze(records):
    """Reject silent changes to versioned original labels; new pool items stay live."""
    policy_path = ROOT / 'config/label_policy.json'
    if not policy_path.exists():
        return
    policy = json.loads(policy_path.read_text(encoding='utf-8'))
    path = ROOT / policy['snapshot']
    if hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != policy['sha256']:
        raise ValueError('Frozen label checksum mismatch. Create an explicit new label version.')
    frozen = read_jsonl(path)
    fields = ('task_id', 'query_id', 'chunk_id', 'commit', 'grade', 'grade_source', 'reason')
    by_key = {(r['query_id'], r['chunk_id']): r for r in frozen}
    if len(by_key) != len(frozen) or len(frozen) != policy['pairs']:
        raise ValueError('Frozen label count or identity mismatch.')
    for record in records:
        previous = by_key.get((record['query_id'], record['chunk_id']))
        if previous is not None and any(record[field] != previous[field] for field in fields):
            raise ValueError('A frozen label changed. Preserve v1 and create an explicit new label version.')


def consolidated_judgments(pool=None):
    """Validate identities, preserve latest reviewer entries, then apply guided-audit overrides."""
    pool = pool or active_pool()
    tasks = {(r['query_id'], r['chunk_id']): r for r in read_jsonl(pool / 'candidates.jsonl')}
    if len(tasks) != len(read_jsonl(pool / 'candidates.jsonl')):
        raise ValueError('Pool contains duplicate question/chunk pairs.')
    result = {}
    for record in read_jsonl(ROOT / 'data/annotation/label_suggestions.jsonl'):
        key = (record['query_id'], record['chunk_id'])
        if key in tasks:
            validate_suggestion(record, tasks[key])
            if record['suggested_grade'] is not None:
                result[key] = {'grade': record['suggested_grade'], 'grade_source': 'ai_generated',
                               'reason': record['reason'], 'origin_record': record}
    journals = sorted((ROOT / 'data/annotation/judgments').glob('*.jsonl'))
    audit_journals = sorted((ROOT / 'data/annotation/audit').glob('*/annotator_*.judgments.jsonl'))
    for stage, paths in [('human_review', journals), ('human_audit', audit_journals)]:
        latest = {}
        for path in paths:
            for record in read_jsonl(path):
                key = (record['query_id'], record['chunk_id'])
                if key not in tasks:
                    continue
                task = tasks[key]
                expected = hashlib.sha256(task['question'].encode()).hexdigest()
                if (record['commit'] != task['commit'] or record['question_sha256'] != expected
                        or record['task_id'] != task['task_id']):
                    raise ValueError(f'Human judgment identity mismatch: {path.name}, {key}.')
                grade = record['grade']
                if grade is not None and (type(grade) is not int or not 0 <= grade <= 4):
                    raise ValueError('Human grade must be an integer from 0 through 4.')
                reviewer = annotator_id(record['annotator'])
                identity = (key, reviewer)
                candidate = {**record, 'journal': str(path.relative_to(ROOT))}
                previous = latest.get(identity)
                if previous is None or candidate['created_at_utc'] >= previous['created_at_utc']:
                    latest[identity] = candidate
        by_pair = defaultdict(list)
        for (key, _), record in latest.items():
            if (record['status'] == 'judged' and record['grade'] is not None
                    and record.get('origin', 'human') == 'human'):
                by_pair[key].append(record)
        for key, records in by_pair.items():
            if len({record['grade'] for record in records}) != 1:
                raise ValueError(f'Conflicting human grades need reconciliation: {key}.')
            newest = max(records, key=lambda r: r['created_at_utc'])
            previous = result.get(key)
            if (previous and previous['grade_source'] != 'ai_generated'
                    and previous['origin_record']['created_at_utc'] > newest['created_at_utc']):
                continue
            result[key] = {'grade': newest['grade'], 'grade_source': stage,
                           'reason': newest.get('reason', ''), 'origin_record': newest}
    records = [dict(tasks[key], **result.get(key, {'grade': None, 'grade_source': 'unjudged', 'reason': ''}))
               for key in sorted(tasks)]
    validate_label_freeze(records)
    return records


def load_grades(pool=None):
    """Return validated current grades, with human audit corrections taking priority."""
    grades = {}
    for record in consolidated_judgments(pool):
        if record['grade'] is not None:
            grades[(record['query_id'], record['chunk_id'])] = (record['grade'], record['grade_source'])
    return grades


def load_pools(pool=None):
    pools = defaultdict(set)
    for record in read_jsonl((pool or active_pool()) / 'candidates.jsonl'):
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
            if result['chunk_id'] not in pools[query_id]:
                raise ValueError(f'Retrieved chunk is outside the shared pool: {key}.')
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

    palette = [('random', 'Random', '#9AA0A6'), ('bm25', 'BM25', '#1A73E8'),
               ('semantic', 'Semantic', '#168576'), ('hybrid', 'Hybrid', '#B34E98')]
    methods = [item for item in palette if item[0] in summary_all['all']]
    fig, ax = plt.subplots(figsize=(8, 5), dpi=200)
    width = 0.8 / len(methods)
    offsets = [(i - (len(methods) - 1) / 2) * width for i in range(len(methods))]
    for offset, (method, label, color) in zip(offsets, methods):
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
    ax.set_title(f'Retrieval comparison ({n} {split_label}questions, 95% bootstrap CI)\n'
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
    parser.add_argument('--pool', type=__import__('pathlib').Path,
                        help='Shared pool directory; defaults to active annotation settings.')
    parser.add_argument('--coverage', action='store_true', help='Report unjudged items before scoring.')
    parser.add_argument('--export-judgments', type=__import__('pathlib').Path)
    args = parser.parse_args()
    suffix = '' if args.split == 'all' else f'_{args.split}'
    args.output = args.output or str(ROOT / f'data/runs/baseline_metrics{suffix}.json')
    args.figure = args.figure or str(ROOT / f'data/runs/baseline_metrics{suffix}.png')
    runs = read_jsonl(__import__('pathlib').Path(args.runs))
    questions = load_questions()
    pools = load_pools(args.pool)
    judgments = consolidated_judgments(args.pool)
    if args.export_judgments:
        from repomap.corpus import write_jsonl
        args.export_judgments.parent.mkdir(parents=True, exist_ok=True)
        exported = []
        for record in judgments:
            fields = ['task_id', 'query_id', 'chunk_id', 'repository', 'commit',
                      'grade', 'grade_source', 'reason']
            row = {field: record[field] for field in fields}
            original = record.get('origin_record', {})
            row['provenance'] = {key: original[key] for key in (
                'journal', 'model', 'context_sha256', 'created_at_utc',
                'review_input_scope', 'annotation_mode', 'revision_note') if key in original}
            exported.append(row)
        write_jsonl(args.export_judgments, exported)
    if args.split != 'all':
        in_split = {q['query_id'] for q in questions if q['split'] == args.split}
        runs = [r for r in runs if r['query_id'] in in_split]
        if not runs:
            raise ValueError(f'No runs for the {args.split} split.')
    if args.coverage:
        grades = {(r['query_id'], r['chunk_id']): r['grade'] for r in judgments}
        missing = []
        for run in runs:
            count = sum(grades.get((run['query_id'], r['chunk_id'])) is None
                        for r in run['results'][:K])
            if count:
                missing.append({'query_id': run['query_id'], 'method': run['method'], 'unjudged_top10': count})
        report = {'runs': len(runs), 'grade_sources': dict(Counter(r['grade_source'] for r in judgments)),
                  'runs_with_unjudged_results': missing,
                  'unjudged_pairs': sum(r['grade'] is None for r in judgments),
                  'ready_for_complete_comparison': not missing and all(r['grade'] is not None for r in judgments)}
        __import__('pathlib').Path(args.output).write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps(report, indent=2))
        return
    rows, sources = evaluate(runs, questions, load_grades(args.pool), pools, args.threshold,
                            load_overlap_tags())
    result = {
        'runs_file': args.runs, 'split': args.split, 'k': K, 'relevance_threshold': args.threshold,
        'pool_directory': str(args.pool or active_pool()),
        'label_sources': dict(Counter(r['grade_source'] for r in judgments)),
        'evaluation_status': 'Fixed AI-generated labels with human corrections; not fully human-validated ground truth.',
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
