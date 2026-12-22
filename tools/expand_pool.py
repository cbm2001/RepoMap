"""Add new semantic/hybrid top-ten candidates to the existing blinded annotation pool."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import os
import tempfile

from repomap.evaluation import POOL, read_jsonl, load_questions
from repomap.corpus import ROOT, write_jsonl
from repomap.search import RepositorySearch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT / 'data/annotation/pools/expanded_v4')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Pool exists. Use another version directory.')
    assignments = read_jsonl(POOL / 'assignments.jsonl')
    owners = {r['query_id']: r['annotator'] for r in assignments}
    queries = {q['query_id']: q for q in load_questions()}
    existing = read_jsonl(POOL / 'candidates.jsonl')
    tasks = {(r['query_id'], r['chunk_id']): r for r in existing}
    old_keys = set(tasks)
    provenance = read_jsonl(POOL / 'private/selection_provenance.jsonl')
    origins = {r['task_id']: r for r in provenance}
    runs = read_jsonl(args.runs)
    expected = {(query_id, method) for query_id in owners for method in ('bm25', 'random', 'semantic', 'hybrid')}
    if Counter((r['query_id'], r['method']) for r in runs) != Counter(expected):
        raise ValueError('Provide exactly four methods for each of the forty active questions.')
    corpora = {}
    for run in runs:
        query = queries[run['query_id']]
        if (run['question'], run['repository'], run['commit']) != (
                query['question'], query['repository'], query['commit']):
            raise ValueError('Retrieval run differs from the frozen question/corpus.')
        if len(run['results']) != 10 or [r['rank'] for r in run['results']] != list(range(1, 11)):
            raise ValueError('Expected ten consecutively ranked results per run.')
        if len({r['chunk_id'] for r in run['results']}) != 10:
            raise ValueError('Run has duplicate chunks.')
        repo = query['repository']
        if repo not in corpora:
            corpora[repo] = {c['chunk_id']: c for c in RepositorySearch(repo).chunks}
        for result in run['results']:
            chunk = corpora[repo][result['chunk_id']]
            if any(result[field] != chunk[field] for field in chunk):
                raise ValueError('Retrieved source differs from the canonical corpus.')
            key = (run['query_id'], chunk['chunk_id'])
            task_id = hashlib.sha256(f'{key[0]}:{key[1]}'.encode()).hexdigest()
            if key not in tasks:
                tasks[key] = {'task_id': task_id, 'query_id': key[0], 'question': query['question'], **chunk}
                origins[task_id] = {'task_id': task_id, 'query_id': key[0], 'chunk_id': key[1], 'origins': []}
            origins[task_id]['origins'].append({'method': run['method'], 'rank': result['rank'],
                                               'score': result['score'], 'run_file': os.path.relpath(args.runs.resolve(), ROOT)})
    ordered = sorted(tasks.values(), key=lambda r: (r['query_id'], r['task_id']))
    added = [t for t in ordered if (t['query_id'], t['chunk_id']) not in old_keys]
    counts = Counter(t['query_id'] for t in ordered)
    summary = {'created_at_utc': datetime.now(timezone.utc).isoformat(),
               'previous_pool': str(POOL.relative_to(ROOT)), 'queries': len(owners),
               'tasks': len(ordered), 'new_pairs': len(added),
               'candidates_per_query': dict(sorted(counts.items())),
               'policy': 'Preserve all original fifty candidates and add the deduplicated union of four methods at ten results per question.',
               'runs_sha256': hashlib.sha256(args.runs.read_bytes()).hexdigest(),
               'previous_candidates_sha256': hashlib.sha256((POOL / 'candidates.jsonl').read_bytes()).hexdigest(),
               'retrieval_config_sha256': hashlib.sha256((ROOT / 'config/retrieval.json').read_bytes()).hexdigest(),
               'new_grades_created': 0}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temporary:
        staging = Path(temporary) / 'pool'
        (staging / 'private').mkdir(parents=True)
        write_jsonl(staging / 'candidates.jsonl', ordered)
        write_jsonl(staging / 'new_candidates.jsonl', added)
        write_jsonl(staging / 'private/selection_provenance.jsonl', sorted(origins.values(), key=lambda r: r['task_id']))
        write_jsonl(staging / 'calibration.jsonl', read_jsonl(POOL / 'calibration.jsonl'))
        write_jsonl(staging / 'assignments.jsonl', [dict(a, candidate_count=counts[a['query_id']]) for a in assignments])
        for owner in ('1', '2'):
            write_jsonl(staging / f'annotator_{owner}.tasks.jsonl', [t for t in ordered if owners[t['query_id']] == owner])
            write_jsonl(staging / f'annotator_{owner}.new.tasks.jsonl', [t for t in added if owners[t['query_id']] == owner])
        (staging / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
        os.replace(staging, args.output)
    print(f'Created {len(ordered)} pairs, including {len(added)} new candidates in {args.output}.')


if __name__ == '__main__':
    main()
