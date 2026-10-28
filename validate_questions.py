"""Check the frozen question set and its documentation sources; no retrieval."""

from collections import Counter
import argparse
import hashlib
import json
import random
import subprocess

from extract import ROOT


def validate():
    path = ROOT / 'config/evaluation_questions.json'
    checksum = (ROOT / 'config/evaluation_questions.sha256').read_text().split()[0]
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError('Question file differs from its recorded checksum. Review and explicitly version changes before using it.')
    data = json.loads(path.read_text(encoding='utf-8'))
    if data['dataset_version'] != '2.0':
        raise ValueError('Expected the newcomer-oriented version 2 question set.')
    manifest = json.loads((ROOT / 'config/repositories.json').read_text(encoding='utf-8'))
    pilots = json.loads((ROOT / 'config/pilot_questions.json').read_text(encoding='utf-8'))['questions']
    questions = data['questions']
    if len(questions) != 50:
        raise ValueError('Expected exactly 50 questions.')
    if len({q['query_id'] for q in questions}) != 50:
        raise ValueError('Duplicate query IDs.')
    normalize = lambda text: ' '.join(text.lower().split()).rstrip('?.!')
    texts = [normalize(q['question']) for q in questions]
    if len(set(texts)) != 50 or set(texts) & {normalize(p['question']) for p in pilots}:
        raise ValueError('Duplicate questions or exact overlap with pilots.')
    if {q['repository'] for q in questions} != {r['name'] for r in manifest['repositories']}:
        raise ValueError('Repository membership differs from the manifest.')
    rng = random.Random(data['split_policy']['seed'])
    for repo in manifest['repositories']:
        name = repo['name']
        group = [q for q in questions if q['repository'] == name]
        if len(group) != 10:
            raise ValueError(f'{name}: expected ten questions.')
        if Counter(q['split'] for q in group) != {'development': 2, 'test': 8}:
            raise ValueError(f'{name}: invalid development/test split.')
        if Counter(q['question_type'] for q in group) != {
            'where_feature_is_implemented': 4,
            'how_behavior_works': 5,
            'specific_function_or_error': 1,
        }:
            raise ValueError(f'{name}: invalid question-type coverage.')
        if Counter(q['wording_style'] for q in group) != {
            'task_or_observed_behavior': 9, 'named_error': 1,
        }:
            raise ValueError(f'{name}: expected nine scenario questions and one named-error question.')
        expected_dev = set(rng.sample(range(10), 2))
        checkout = ROOT / repo['checkout_path']
        commit = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
        if commit != repo['commit']:
            raise ValueError(f'{name}: checkout commit differs from manifest.')
        for index, question in enumerate(group):
            if question['query_id'] != f'{name}-{index+1:02d}':
                raise ValueError('Unexpected question order or ID.')
            if (question['split'] == 'development') != (index in expected_dev):
                raise ValueError('Saved split does not match seeded selection.')
            if question['commit'] != repo['commit'] or not question['question'].strip():
                raise ValueError('Question commit or text is invalid.')
            if question['identifier_overlap'] is not None:
                raise ValueError('Identifier overlap has not been assessed for this question set yet.')
            source = question['source']
            source_path = (checkout / source['file_path']).resolve()
            if not source_path.is_relative_to((checkout / 'docs').resolve()):
                raise ValueError('Question source must be within repository documentation.')
            lines = source_path.read_text(encoding='utf-8').splitlines()
            start, end = source['start_line'], source['end_line']
            if not 1 <= start <= end <= len(lines):
                raise ValueError('Invalid documentation line range.')
            excerpt = '\n'.join(lines[start-1:end])
            if not excerpt.strip() or hashlib.sha256(excerpt.encode('utf-8')).hexdigest() != source['excerpt_sha256']:
                raise ValueError('Documentation excerpt is empty or has changed.')
            expected_url = repo['url'].removesuffix('.git') + '/blob/' + commit + '/' + source['file_path'] + f'#L{start}-L{end}'
            if source['url'] != expected_url:
                raise ValueError('Documentation URL does not match the pinned local source.')
    return questions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--show-questions', action='store_true')
    parser.add_argument('--repository', help='Limit displayed questions, not validation.')
    args = parser.parse_args()
    try:
        questions = validate()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Validation failed: {error}\n')
    if args.repository and args.repository not in {q['repository'] for q in questions}:
        parser.error('Unknown repository.')
    print('Verified 50 unique questions: 10 per repository, 10 development / 40 test.')
    print('Verified frozen checksum, seeded split, repository commits, and all 50 documentation excerpts.')
    print('Relevance labels and identifier overlap remain unassessed. No retrieval was run.')
    if args.show_questions:
        for question in questions:
            if not args.repository or question['repository'] == args.repository:
                print(f"\n{question['query_id']} [{question['split']}] {question['question']}")
                source = question['source']
                print(f"  Source: {source['file_path']}:{source['start_line']}-{source['end_line']}")


if __name__ == '__main__':
    main()
