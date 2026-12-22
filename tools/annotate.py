"""Review blinded code chunks in the terminal and save human relevance grades."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from repomap.corpus import ROOT
from repomap.annotation import annotator_id, load_suggestions


RUBRIC = '''Relevance grades (judge the code against this question):
0 = Irrelevant: does not help answer the question.
1 = Related topic: shares concepts, but gives no useful answer or needed support.
2 = Supporting code: needed helper/context, but does not directly implement the answer.
3 = Partial direct answer: implements a relevant part, but important behavior is missing.
4 = Direct answer: contains the main implementation/evidence needed for this question.
Large class chunks can qualify if the answering code is actually included.
Mentioning the right words alone is not enough. Do not penalize code for its retrieval position.
Use u for uncertain/missing external evidence; uncertainty is NOT a relevance grade.'''


def question_hash(task):
    return hashlib.sha256(task['question'].encode('utf-8')).hexdigest()


def completed_tasks(journal, tasks, annotator):
    current = {t['task_id']: t for t in tasks}
    latest = {}
    if journal.exists():
        for line in journal.read_text(encoding='utf-8').splitlines():
            record = json.loads(line)
            if annotator_id(record['annotator']) != annotator_id(annotator):
                raise ValueError('Journal contains another annotator; use a separate journal.')
            task = current.get(record['task_id'])
            if task is not None:
                if record['question_sha256'] != question_hash(task):
                    raise ValueError('Question wording changed; previous judgments need review.')
                if record['chunk_id'] != task['chunk_id'] or record['commit'] != task['commit']:
                    raise ValueError('Judgment does not match the current source chunk.')
                if record['grade'] is not None and (
                    type(record['grade']) is not int or not 0 <= record['grade'] <= 4
                ):
                    raise ValueError('Journal contains an invalid relevance grade.')
                latest[record['task_id']] = record
    return {task_id for task_id, r in latest.items()
            if r['status'] == 'judged' and r['grade'] is not None and r.get('origin', 'human') == 'human'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tasks', type=Path)
    parser.add_argument('--annotator', required=True)
    parser.add_argument('--calibration', action='store_true', help='Review the optional shared sample.')
    parser.add_argument('--suggestions', type=Path)
    parser.add_argument('--human-only', action='store_true', help='Hide machine suggestions for independent review.')
    parser.add_argument('--journal', type=Path)
    parser.add_argument('--query-id', help='Review one question only.')
    parser.add_argument('--status', action='store_true', help='Show progress without prompting or writing.')
    args = parser.parse_args()
    if not args.annotator.strip():
        parser.error('Annotator must not be blank.')
    args.annotator = annotator_id(args.annotator)
    settings_path = ROOT / 'config/annotation_settings.json'
    settings = json.loads(settings_path.read_text()) if settings_path.exists() else {}
    pool = ROOT / settings.get('pool_directory', 'data/annotation/pools/reduced_v3')
    if args.tasks is None:
        args.tasks = pool / ('calibration.jsonl' if args.calibration else f'annotator_{args.annotator}.tasks.jsonl')
    all_tasks = [json.loads(line) for line in args.tasks.read_text(encoding='utf-8').splitlines()]
    if not all_tasks or len({t['task_id'] for t in all_tasks}) != len(all_tasks):
        parser.error('Task file is empty or contains duplicate task IDs.')
    if any(any(key in t for key in ['rank', 'score', 'origins', 'method', 'split']) for t in all_tasks):
        parser.error('Use a blinded task file, not private retrieval/provenance files.')
    tasks = [t for t in all_tasks if not args.query_id or t['query_id'] == args.query_id]
    if not tasks:
        parser.error('No tasks match the requested question.')
    assignments_path = args.tasks.parent / 'assignments.jsonl'
    if assignments_path.exists() and not args.calibration and args.tasks.name != 'calibration.jsonl':
        assignments = {r['query_id']: annotator_id(r['annotator']) for r in (
            json.loads(line) for line in assignments_path.read_text(encoding='utf-8').splitlines())}
        if any(assignments.get(task['query_id']) != args.annotator for task in tasks):
            parser.error('These tasks belong to another assignment. Use your matching numbered task file.')
    name = ''.join(c if c.isalnum() or c in '-_' else '_' for c in args.annotator.lower())
    default_stage = 'calibration' if args.tasks.name == 'calibration.jsonl' else 'full'
    journal = args.journal or ROOT / f'data/annotation/judgments/annotator_{name}.{default_stage}.jsonl'
    done = completed_tasks(journal, tasks, args.annotator)
    suggestion_path = args.suggestions or ROOT / settings.get('suggestions_file', 'data/annotation/label_suggestions.jsonl')
    suggestions = {} if args.human_only else load_suggestions(suggestion_path, tasks)

    def show_progress():
        print(f'{len(done)}/{len(tasks)} chunks graded; {len(tasks) - len(done)} still need a grade in this selection.')

    show_progress()
    print(f'Generated labels available for {len(suggestions)}/{len(tasks)} chunks.')
    if args.status:
        return
    print(RUBRIC)
    print(f'Annotator {args.annotator}. Machine suggestions require your confirmation and may be wrong.')
    task_file_hash = hashlib.sha256(args.tasks.read_bytes()).hexdigest()
    question_ids = list(dict.fromkeys(t['query_id'] for t in tasks))
    question_totals = Counter(t['query_id'] for t in tasks)
    question_positions = Counter()
    for position, task in enumerate(tasks, start=1):
        question_positions[task['query_id']] += 1
        if task['task_id'] in done:
            continue
        print(f'\nAnnotation item {position}/{len(tasks)} in this selection (not retrieval rank).')
        print(f"Question {question_ids.index(task['query_id']) + 1}/{len(question_ids)} | "
              f"chunk {question_positions[task['query_id']]}/{question_totals[task['query_id']]} for this question.")
        show_progress()
        print(f"\nQUESTION {task['query_id']}: {task['question']}")
        print(f"{task['file_path']}:{task['start_line']}-{task['end_line']} | {task['qualified_name']}")
        print('Source:')
        for number, line in enumerate(task['source'].splitlines(), start=task['start_line']):
            print(f'{number:5}: {line}')
        suggestion = suggestions.get(task['task_id'])
        if suggestion is not None:
            print(f"\nGenerated label grade: {suggestion['suggested_grade']} | model: {suggestion['model']}")
            print('Reason: ' + suggestion['reason'])
            print('Suggested evidence lines: ' + ', '.join(str(n) for n in suggestion['evidence_lines']))
            if suggestion['uncertain']:
                print('Extra review flagged: inspect the full code, then accept/change the generated label or use u.')
            if suggestion.get('source_review_scope'):
                print('Label source review: ' + suggestion['source_review_scope'])
        while True:
            try:
                answer = input('\nGrade 0-4 / a accept generated label / u uncertain / s skip / q save and stop: ').strip().lower()
            except (EOFError, KeyboardInterrupt):
                print('\nStopped; previously entered judgments are saved.')
                return
            if answer == 'q':
                print('Stopped; previously entered judgments are saved.')
                return
            if answer == 's':
                print('Skipped; this item still needs a grade.')
                show_progress()
                break
            accepted_llm = answer == 'a'
            if accepted_llm:
                if suggestion is None or suggestion['suggested_grade'] is None:
                    print('No definite generated label is available. Enter your own grade or u.')
                    continue
                answer = str(suggestion['suggested_grade'])
            if answer not in ['0', '1', '2', '3', '4', 'u']:
                print('Enter 0-4, a, u, s, or q.')
                continue
            reason = ''
            if not accepted_llm:
                try:
                    reason = input('Evidence or uncertainty note (optional): ').strip()
                except (EOFError, KeyboardInterrupt):
                    print('\nCurrent item not saved; previous judgments are saved.')
                    return
            record = {
                'task_id': task['task_id'], 'query_id': task['query_id'], 'chunk_id': task['chunk_id'],
                'repository': task['repository'], 'commit': task['commit'], 'annotator': args.annotator,
                'grade': None if answer == 'u' else int(answer),
                'status': 'needs_review' if answer == 'u' else 'judged',
                'reason': reason, 'question_sha256': question_hash(task),
                'task_file_sha256': task_file_hash, 'rubric_version': '0-4-v1',
                'created_at_utc': datetime.now(timezone.utc).isoformat(),
                'origin': 'human',
                'human_review_status': 'needs_review' if answer == 'u' else 'confirmed',
                'annotation_mode': ('llm_accepted' if accepted_llm else 'llm_shown_human_graded') if suggestion else 'human_only',
            }
            if suggestion is not None:
                record['llm_suggestion'] = suggestion
            journal.parent.mkdir(parents=True, exist_ok=True)
            with journal.open('a', encoding='utf-8') as output:
                output.write(json.dumps(record, ensure_ascii=True) + '\n')
            if record['status'] == 'judged':
                done.add(task['task_id'])
            print(f'Saved to {journal}')
            if answer == 'u':
                print('Marked uncertain; this item still needs a grade.')
            show_progress()
            break
    print('\nReview pass finished.')
    show_progress()


if __name__ == '__main__':
    main()
