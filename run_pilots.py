"""Save both baseline rankings for the prewritten Flask pilot questions."""

import json

from extract import ROOT, write_jsonl
from search import RepositorySearch


def main():
    questions = json.loads((ROOT / 'config/pilot_questions.json').read_text(encoding='utf-8'))['questions']
    searchers = {}
    runs = []
    for query in questions:
        if query['split'] != 'pilot':
            raise ValueError('This runner accepts pilot questions only.')
        repository = query['repository']
        if repository not in searchers:
            searchers[repository] = RepositorySearch(repository)
        searcher = searchers[repository]
        if query['commit'] != searcher.commit:
            raise ValueError('Pilot question and corpus commits differ.')
        for method in ['bm25', 'random']:
            run = searcher.search(query['question'], k=10, method=method, seed=42)
            run['query_id'] = query['query_id']
            run['split'] = 'pilot'
            runs.append(run)
            print(f"{query['query_id']} | {method} | {run['retrieval_ms']:.2f} ms")
            for result in run['results'][:3]:
                print(f"  {result['rank']}. {result['qualified_name']} ({result['file_path']}:{result['start_line']}-{result['end_line']})")
    output = ROOT / 'data/runs/pilot_baselines.package_bm25.jsonl'
    output.parent.mkdir(parents=True, exist_ok=True)
    write_jsonl(output, runs)
    print(f'Saved {len(runs)} runs to {output}')


if __name__ == '__main__':
    main()
