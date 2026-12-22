"""Run the fixed semantic/hybrid configurations and retain the original baseline runs."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from repomap.evaluation import load_questions, read_jsonl, DEFAULT_RUNS, POOL
from repomap.corpus import ROOT, file_hash, write_jsonl
from repomap.search import RepositorySearch
from repomap.semantic import CONFIG


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', choices=['development', 'test', 'all'], default='development')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    output = args.output or ROOT / f'data/runs/four_methods.{args.split}.jsonl'
    if output.exists():
        parser.error('Output exists. Use a new output path to preserve the run snapshot.')
    selected = {r['query_id'] for r in read_jsonl(POOL / 'assignments.jsonl')}
    questions = [q for q in load_questions() if q['query_id'] in selected
                 and (args.split == 'all' or q['split'] == args.split)]
    allowed = {q['query_id'] for q in questions}
    baselines = [r for r in read_jsonl(DEFAULT_RUNS) if r['query_id'] in allowed]
    if len(baselines) != 2 * len(questions):
        raise ValueError('Expected exactly two saved baseline runs per selected question.')
    hashes = {name: file_hash(ROOT / name) for name in [
        'config/evaluation_questions.json', 'config/repositories.json',
        'config/retrieval.json', 'repomap/search.py', 'repomap/semantic.py', 'tools/run_retrieval.py']}
    runs = list(baselines)
    searchers = {}
    for number, query in enumerate(questions, 1):
        repository = query['repository']
        if repository not in searchers:
            searchers[repository] = RepositorySearch(repository)
            # Prepare the model/code cache and warm query inference outside measured runs.
            searchers[repository].search('Where is this library configured?', 1, 'semantic')
        searcher = searchers[repository]
        if query['commit'] != searcher.commit:
            raise ValueError('Question/corpus commit mismatch.')
        for method in ('semantic', 'hybrid'):
            run = searcher.search(query['question'], 10, method)
            run.update(query_id=query['query_id'], split=query['split'],
                       dataset_version='2.0', created_at_utc=datetime.now(timezone.utc).isoformat(),
                       input_hashes=hashes, configuration_selection=CONFIG['selection_policy'])
            runs.append(run)
        print(f'{number}/{len(questions)} queries retrieved ({args.split}).', flush=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    write_jsonl(output, runs)
    print(f'Saved {len(runs)} runs to {output}.', flush=True)


if __name__ == '__main__':
    main()
