"""Save both baseline rankings for the prewritten Flask pilot questions."""

import json

from repomap.corpus import ROOT, write_jsonl
from repomap.search import baseline_rankings


def main():
    questions = json.loads((ROOT / 'config/pilot_questions.json').read_text(encoding='utf-8'))['questions']
    if any(query['split'] != 'pilot' for query in questions):
        raise ValueError('This runner accepts pilot questions only.')
    runs = baseline_rankings(questions)
    for run in runs:
        print(f"{run['query_id']} | {run['method']} | {run['retrieval_ms']:.2f} ms")
        for result in run['results'][:3]:
            print(f"  {result['rank']}. {result['qualified_name']} ({result['file_path']}:{result['start_line']}-{result['end_line']})")
    output = ROOT / 'data/runs/pilot_baselines.package_bm25.jsonl'
    output.parent.mkdir(parents=True, exist_ok=True)
    write_jsonl(output, runs)
    print(f'Saved {len(runs)} runs to {output}')


if __name__ == '__main__':
    main()
