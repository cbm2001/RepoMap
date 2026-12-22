"""Check a collaborator's annotation handoff using only the Python standard library."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

from repomap.annotation import read_frozen_json

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--annotator', choices=['1', '2'], required=True)
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.exit(1, 'Use Python 3.10 or newer for annotation.\n')
    pool = ROOT / 'data/annotation/pools/expanded_v4'
    tasks_path = pool / f'annotator_{args.annotator}.new.tasks.jsonl'
    required = [tasks_path, pool / 'assignments.jsonl', ROOT / 'tools/annotate.py',
                ROOT / 'repomap/annotation.py', ROOT / 'repomap/corpus.py', ROOT / 'config/annotation_settings.json']
    for path in required:
        if not path.is_file():
            parser.exit(1, f'Missing {path.relative_to(ROOT)}. Pull the complete handoff commit.\n')
    tasks = [json.loads(line) for line in tasks_path.read_text(encoding='utf-8').splitlines()]
    assignments = {r['query_id']: str(r['annotator']) for r in (
        json.loads(line) for line in (pool / 'assignments.jsonl').read_text(encoding='utf-8').splitlines())}
    manifest = json.loads((ROOT / 'config/repositories.json').read_text(encoding='utf-8'))
    questions = read_frozen_json(ROOT / 'config/evaluation_questions.json',
                                 ROOT / 'config/evaluation_questions.sha256')['questions']
    question_text = {q['query_id']: q['question'] for q in questions}
    commits = {r['name']: r['commit'] for r in manifest['repositories']}
    if not tasks or len({t['task_id'] for t in tasks}) != len(tasks):
        parser.exit(1, 'Task file is empty or repeats task IDs.\n')
    for task in tasks:
        expected_id = hashlib.sha256(f"{task['query_id']}:{task['chunk_id']}".encode()).hexdigest()
        if (task['task_id'] != expected_id or task['commit'] != commits[task['repository']]
                or assignments[task['query_id']] != args.annotator
                or task['question'] != question_text[task['query_id']]):
            parser.exit(1, 'Task identity, corpus commit, or assignment mismatch.\n')
        if len(task['source'].splitlines()) != task['end_line'] - task['start_line'] + 1:
            parser.exit(1, f"Source range mismatch for {task['task_id']}.\n")
        if any(key in task for key in ['method', 'rank', 'score', 'origins', 'split']):
            parser.exit(1, 'Use the blinded annotation tasks.\n')
    print(f'Annotator {args.annotator}: {len(tasks)} complete, distinct new tasks verified.')
    print('All source text is included. Annotation uses the Python standard library.')
    print(f'Review journal: data/annotation/judgments/annotator_{args.annotator}.expanded_v4.jsonl')


if __name__ == '__main__':
    main()
