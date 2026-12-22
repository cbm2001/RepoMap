"""Run the untuned random and BM25 baselines on every question in the annotation pool.

run_development.py stays development-only. This runner exists because the baselines
have no tunable settings, so scoring them on the test questions does not use test data
for tuning. Any later method (semantic, hybrid) must still be configured on the
development questions only.
"""

from datetime import datetime, timezone
import json
import platform
from importlib.metadata import version

from repomap.corpus import ROOT, file_hash, write_jsonl
from repomap.search import RepositorySearch
from repomap.evaluation import load_questions


def pool_query_ids():
    path = ROOT / 'data/annotation/pools/reduced_v3/assignments.jsonl'
    return [json.loads(line)['query_id'] for line in path.read_text(encoding='utf-8').splitlines()]


def main():
    questions = {q['query_id']: q for q in load_questions()}
    query_ids = pool_query_ids()
    if len(query_ids) != 40 or len(set(query_ids)) != 40:
        raise ValueError('Expected 40 distinct pool questions.')
    dataset_path = ROOT / 'config/evaluation_questions.json'
    dataset = json.loads(dataset_path.read_text(encoding='utf-8'))
    hashes = {
        'questions': file_hash(dataset_path),
        'repository_manifest': file_hash(ROOT / 'config/repositories.json'),
        'search_implementation': file_hash(ROOT / 'repomap/search.py'),
        'runner_implementation': file_hash(ROOT / 'tools/run_baselines_all.py'),
    }
    created_at = datetime.now(timezone.utc).isoformat()
    searchers, runs = {}, []
    for query_id in query_ids:
        query = questions[query_id]
        repository = query['repository']
        if repository not in searchers:
            searchers[repository] = RepositorySearch(repository)
        searcher = searchers[repository]
        if query['commit'] != searcher.commit:
            raise ValueError('Question and corpus commits differ.')
        for method in ['bm25', 'random']:
            run = searcher.search(query['question'], k=10, method=method, seed=42)
            results = run['results']
            if len(results) != 10 or len({r['chunk_id'] for r in results}) != 10:
                raise ValueError('Expected ten distinct results per run.')
            run.update({
                'query_id': query_id, 'split': query['split'],
                'dataset_version': dataset['dataset_version'], 'created_at_utc': created_at,
                'python_version': platform.python_version(), 'numpy_version': version('numpy'),
                'input_hashes': {**hashes, 'corpus': file_hash(ROOT / 'data/chunks' / f'{repository}.jsonl')},
            })
            runs.append(run)
    output = ROOT / 'data/runs/baselines.all40.package_bm25.jsonl'
    write_jsonl(output, runs)
    splits = {s: sum(r['split'] == s for r in runs) for s in ['development', 'test']}
    print(f'Saved {len(runs)} runs ({splits}) to {output}')


if __name__ == '__main__':
    main()
