"""Run random and BM25 baselines on development questions only."""

from datetime import datetime, timezone
import hashlib
import json
import platform
from importlib.metadata import version

from extract import ROOT, write_jsonl
from search import RepositorySearch
from validate_questions import validate


def retrieve_development(questions):
    # Filter before any indexing or search. There is deliberately no test option.
    development = [q for q in questions if q['split'] == 'development']
    if not development:
        raise ValueError('No development questions found.')
    searchers = {}
    runs = []
    for query in development:
        repository = query['repository']
        if repository not in searchers:
            searchers[repository] = RepositorySearch(repository)
        searcher = searchers[repository]
        if query['commit'] != searcher.commit:
            raise ValueError('Question and corpus commits differ.')
        for method in ['bm25', 'random']:
            run = searcher.search(query['question'], k=10, method=method, seed=42)
            run['query_id'] = query['query_id']
            run['split'] = 'development'
            runs.append(run)
    return runs


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    questions = validate()
    dataset_path = ROOT / 'config/evaluation_questions.json'
    dataset = json.loads(dataset_path.read_text(encoding='utf-8'))
    runs = retrieve_development(questions)
    expected = {q['query_id'] for q in questions if q['split'] == 'development'}
    if len(expected) != 10 or len(runs) != 20:
        raise ValueError('Expected 10 development questions and 20 baseline runs.')
    hashes = {
        'questions': file_hash(dataset_path),
        'repository_manifest': file_hash(ROOT / 'config/repositories.json'),
        'search_implementation': file_hash(ROOT / 'search.py'),
        'runner_implementation': file_hash(ROOT / 'run_development.py'),
    }
    created_at = datetime.now(timezone.utc).isoformat()
    for run in runs:
        if run['query_id'] not in expected:
            raise ValueError('Unexpected question in development output.')
        results = run['results']
        if len(results) != 10 or len({r['chunk_id'] for r in results}) != 10:
            raise ValueError('Expected ten distinct results per run.')
        if any(r['repository'] != run['repository'] or r['commit'] != run['commit'] for r in results):
            raise ValueError('Result is from another repository or commit.')
        run['dataset_version'] = dataset['dataset_version']
        run['created_at_utc'] = created_at
        run['python_version'] = platform.python_version()
        run['numpy_version'] = version('numpy')
        run['input_hashes'] = {
            **hashes, 'corpus': file_hash(ROOT / 'data/chunks' / f"{run['repository']}.jsonl")
        }
    output = ROOT / 'data/runs/development_baselines.v2.package_bm25.jsonl'
    output.parent.mkdir(parents=True, exist_ok=True)
    write_jsonl(output, runs)
    for run in runs:
        top = run['results'][0]
        print(f"{run['query_id']} | {run['method']} | top: {top['qualified_name']} ({top['file_path']}:{top['start_line']})")
    print(f'Saved {len(runs)} runs to {output}')
    print('No test questions were searched. These are unjudged rankings, not evaluation scores.')


if __name__ == '__main__':
    main()
