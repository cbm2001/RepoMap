"""Build blinded human-annotation tasks; retrieve test queries only for pooling."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from importlib.metadata import version
from pathlib import Path

from repomap.corpus import ROOT, write_jsonl
from repomap.search import RepositorySearch
from tools.validate_questions import validate


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pool_query(query, searcher, expert, additional_runs):
    if searcher.commit != query['commit']:
        raise ValueError('Question and corpus commits differ.')
    corpus = {chunk['chunk_id']: chunk for chunk in searcher.chunks}
    selected = {}
    runs = []

    def add(chunk_id, origin):
        if chunk_id not in corpus:
            raise ValueError(f'Unknown chunk for {query["query_id"]}: {chunk_id}')
        selected.setdefault(chunk_id, []).append(origin)

    for method, k in [('bm25', 50), ('random', 10)]:
        run = searcher.search(query['question'], k=k, method=method, seed=42)
        run.update(query_id=query['query_id'], split=query['split'])
        runs.append(run)
        for result in run['results']:
            add(result['chunk_id'], {'method': method, 'rank': result['rank'], 'score': result['score']})

    # Expert selections supplement the base pool; at most twenty NEW chunks.
    expert_added = 0
    for chunk_id in expert.get('chunk_ids', []):
        if chunk_id not in selected:
            if expert_added >= 20:
                raise ValueError('Expert selections exceed twenty additional chunks.')
            expert_added += 1
        add(chunk_id, {'method': 'expert_manual'})
    for terms in expert.get('search_terms', []):
        if not isinstance(terms, str) or not terms.strip():
            raise ValueError('Expert search terms must be nonblank strings.')
        run = searcher.search(terms, k=20, method='bm25')
        run.update(query_id=query['query_id'], split=query['split'],
                   purpose='expert_keyword_search', annotation_question=query['question'])
        runs.append(run)
        for result in run['results']:
            chunk_id = result['chunk_id']
            if chunk_id not in selected:
                if expert_added >= 20:
                    continue
                expert_added += 1
            add(chunk_id, {'method': 'expert_keyword', 'search_terms': terms,
                           'rank': result['rank'], 'score': result['score']})

    seen_methods = set()
    for run in additional_runs:
        method = run['method']
        if method not in ('semantic', 'hybrid') or method in seen_methods:
            raise ValueError('Provide at most one semantic and one hybrid run per question.')
        seen_methods.add(method)
        if (run['repository'], run['commit'], run['question']) != (
            query['repository'], query['commit'], query['question']
        ):
            raise ValueError('Additional run does not match the frozen question and corpus.')
        results = sorted(run['results'], key=lambda result: result['rank'])
        if len({r['chunk_id'] for r in results}) != len(results):
            raise ValueError('Additional run contains duplicate chunk IDs.')
        if len({r['rank'] for r in results}) != len(results) or any(r['rank'] < 1 for r in results):
            raise ValueError('Additional run ranks must be distinct positive integers.')
        runs.append(run)
        for result in results[:50]:
            add(result['chunk_id'], {'method': method, 'rank': result['rank'], 'score': result.get('score')})

    if not 50 <= len(selected) <= 180:
        raise ValueError(f'{query["query_id"]}: expected 50-180 distinct chunks, got {len(selected)}.')

    # Hash-based presentation order is stable and unrelated to retrieval rank.
    tasks = []
    provenance = []
    for chunk_id, origins in selected.items():
        task_id = hashlib.sha256(f'{query["query_id"]}:{chunk_id}'.encode()).hexdigest()
        tasks.append({'task_id': task_id, 'query_id': query['query_id'],
                      'question': query['question'], **corpus[chunk_id]})
        provenance.append({'task_id': task_id, 'query_id': query['query_id'],
                           'chunk_id': chunk_id, 'split': query['split'], 'origins': origins})
    tasks.sort(key=lambda task: task['task_id'])
    provenance.sort(key=lambda record: record['task_id'])
    return tasks, provenance, runs, expert_added


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data/annotation/pools/v1')
    parser.add_argument('--expert-file', type=Path, default=ROOT / 'config/expert_keywords.json')
    parser.add_argument('--additional-runs', type=Path, action='append', default=[])
    args = parser.parse_args()
    if args.output_dir.exists():
        parser.error('Output already exists. Use a new pool version; never overwrite annotation tasks.')
    questions = validate()
    expert_config = json.loads(args.expert_file.read_text(encoding='utf-8'))
    if expert_config['question_file_sha256'] != (ROOT / 'config/evaluation_questions.sha256').read_text().split()[0]:
        raise ValueError('Expert configuration belongs to a different question version.')
    experts = expert_config['queries']
    known_ids = {q['query_id'] for q in questions}
    if set(experts) != known_ids:
        raise ValueError('Expert configuration must contain exactly the frozen question IDs.')
    additional = {query_id: [] for query_id in known_ids}
    for path in args.additional_runs:
        for line in path.read_text(encoding='utf-8').splitlines():
            run = json.loads(line)
            if run['query_id'] not in known_ids:
                raise ValueError('Additional run has an unknown query ID.')
            additional[run['query_id']].append(run)

    searchers = {}
    all_tasks, all_provenance, all_runs, assignments = [], [], [], []
    counts = {}
    calibration = []
    for query in questions:
        repository = query['repository']
        if repository not in searchers:
            searchers[repository] = RepositorySearch(repository)
        tasks, provenance, runs, expert_added = pool_query(
            query, searchers[repository], experts[query['query_id']], additional[query['query_id']]
        )
        annotator = '1' if int(query['query_id'].rsplit('-', 1)[1]) % 2 else '2'
        assignments.append({'query_id': query['query_id'], 'annotator': annotator, 'candidate_count': len(tasks)})
        counts[query['query_id']] = {'candidates': len(tasks), 'expert_chunks_added': expert_added}
        # Five varied candidates from each of the first two development queries.
        # Selection provenance stays private, just as for the full pool.
        if query['split'] == 'development' and len(calibration) < 10:
            wanted = {runs[0]['results'][0]['chunk_id'], runs[0]['results'][4]['chunk_id'],
                      runs[1]['results'][0]['chunk_id']}
            sample = [t for t in tasks if t['chunk_id'] in wanted]
            sample += [t for t in tasks if t['chunk_id'] not in wanted][:5-len(sample)]
            calibration.extend(sorted(sample, key=lambda task: task['task_id']))
        all_tasks.extend(tasks)
        all_provenance.extend(provenance)
        all_runs.extend(runs)

    hashes = {name: digest(ROOT / name) for name in [
        'config/evaluation_questions.json', 'config/repositories.json',
        'repomap/search.py', 'requirements.txt', 'tools/build_annotation_pool.py'
    ]}
    hashes['expert_configuration'] = digest(args.expert_file)
    for repository in searchers:
        hashes[f'corpus:{repository}'] = digest(ROOT / f'data/chunks/{repository}.jsonl')
    for path in args.additional_runs:
        hashes[f'additional:{path.name}'] = digest(path)
    summary = {
        'created_at_utc': datetime.now(timezone.utc).isoformat(), 'dataset_version': '2.0',
        'pool_policy': 'Top 50 active BM25 + 10 seeded random + up to 20 new expert chunks + up to 50 each semantic/hybrid, deduplicated by chunk ID.',
        'bm25_implementation': 'rank_bm25.BM25Okapi',
        'package_versions': {'rank-bm25': version('rank-bm25'), 'numpy': version('numpy')},
        'test_policy': 'Fixed test queries retrieved solely to construct judgments; keep private rankings and test judgments out of tuning.',
        'queries': len(questions), 'tasks': len(all_tasks), 'judgments_created': 0,
        'expert_queries_with_selections': sum(bool(e['search_terms'] or e['chunk_ids']) for e in experts.values()),
        'additional_methods': sorted({r['method'] for r in all_runs if r['method'] in ('semantic', 'hybrid')}),
        'counts_by_query': counts, 'input_hashes': hashes,
        'annotator_query_counts': dict(Counter(a['annotator'] for a in assignments)),
    }
    output = args.output_dir
    (output / 'private').mkdir(parents=True)
    write_jsonl(output / 'candidates.jsonl', all_tasks)
    write_jsonl(output / 'calibration.jsonl', calibration)
    write_jsonl(output / 'private/provenance.jsonl', all_provenance)
    write_jsonl(output / 'private/retrieval_runs.jsonl', all_runs)
    write_jsonl(output / 'assignments.jsonl', assignments)
    owners = {a['query_id']: a['annotator'] for a in assignments}
    for annotator in ['1', '2']:
        write_jsonl(output / f'annotator_{annotator}.tasks.jsonl',
                    [t for t in all_tasks if owners[t['query_id']] == annotator])
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(f'Created {len(all_tasks)} blinded tasks across {len(questions)} queries in {output}')
    print('Assigned 25 queries each; ten tasks prepared for shared calibration.')
    print('No relevance labels generated. Expert additions and semantic/hybrid expansion remain pending.')


if __name__ == '__main__':
    main()
