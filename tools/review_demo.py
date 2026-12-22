"""Check a running local demo on the frozen pilots, never evaluation questions.

Run in the semantic environment after starting serve.py. This checks retrieval
and citation integrity; explanation quality still requires source inspection.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from repomap.corpus import ROOT, read_source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8765')
    parser.add_argument('--output', default='reports/demo_checks.json')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'config/repositories.json').read_text())
    repos = {r['name']: r for r in manifest['repositories']}
    pilots = json.loads((ROOT / 'config/pilot_questions.json').read_text())['questions']
    corpora = {name: {c['chunk_id']: c for c in map(json.loads,
               (ROOT / f'data/chunks/{name}.jsonl').read_text(encoding='utf-8').splitlines())}
               for name in {p['repository'] for p in pilots}}

    def post(payload):
        request = Request(args.url + '/api/search', json.dumps(payload).encode(),
                          {'Content-Type': 'application/json'})
        # Searches have no persistent side effects; retry a dropped local socket.
        for attempt in range(2):
            try:
                with urlopen(request, timeout=180) as response:
                    return json.load(response)
            except (ConnectionResetError, ConnectionAbortedError):
                if attempt:
                    raise

    checks, cases = Counter(), []
    for pilot in pilots:
        for method in ('bm25', 'random', 'semantic', 'hybrid'):
            payload = dict(repository=pilot['repository'], question=pilot['question'],
                           method=method, k=10, explain=True)
            response = post(payload)
            run, evidence = response['run'], response['evidence']
            assert run['repository'] == pilot['repository'] and run['method'] == method
            assert run['commit'] == pilot['commit']
            assert len(run['results']) == len(evidence) == 10
            assert len({r['chunk_id'] for r in run['results']}) == 10
            for result, citation in zip(run['results'], evidence):
                canonical = corpora[pilot['repository']][result['chunk_id']]
                for key in ('repository', 'commit', 'file_path', 'start_line', 'end_line', 'source'):
                    assert result[key] == canonical[key], key
                repo = repos[result['repository']]
                source = read_source(ROOT / repo['checkout_path'] / result['file_path'])
                lines = source.splitlines()
                start, end = citation['start_line'], citation['end_line']
                assert result['start_line'] <= start <= end <= result['end_line']
                assert citation['excerpt'] == '\n'.join(lines[start - 1:end])
                assert citation['url'].endswith(
                    f"/blob/{result['commit']}/{result['file_path']}#L{start}-L{end}")
                checks['validated_citations'] += 1
            explanation = response['explanation']
            assert all(n in {e['number'] for e in evidence} for n in explanation['source_numbers'])
            checks['successful_requests'] += 1
            cases.append(dict(query_id=pilot['query_id'], question=pilot['question'],
                              method=method, retrieval_ms=run['retrieval_ms'],
                              results=[{k: v for k, v in r.items() if k != 'source'}
                                       for r in run['results']], evidence=evidence,
                              explanation=explanation))
            destination = ROOT / args.output
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(json.dumps(dict(complete=False, checks=dict(checks),
                                                   cases=cases), indent=2) + '\n', encoding='utf-8')
            print(pilot['query_id'], method, run['results'][0]['qualified_name'], flush=True)
    for payload in (dict(repository='flask', question=''),
                    dict(repository='unknown', question='test'),
                    dict(repository='flask', question='test', k=11)):
        try:
            post(payload)
        except HTTPError as error:
            assert error.code == 400
            checks['rejected_invalid_requests'] += 1
        else:
            raise AssertionError('Invalid input accepted')
    repeat = post(dict(repository=pilots[0]['repository'], question=pilots[0]['question'],
                       method='random', k=10, explain=False))
    original = next(c for c in cases if c['query_id'] == pilots[0]['query_id'] and c['method'] == 'random')
    assert [r['chunk_id'] for r in repeat['run']['results']] == [r['chunk_id'] for r in original['results']]
    checks['repeated_random_rankings_matched'] += 1
    report = dict(complete=True, scope='Frozen Flask pilots only; no development or test queries executed.',
                  baseline_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  checks=dict(checks), cases=cases,
                  limitation='Citation integrity is not proof of explanation correctness.')
    destination = ROOT / args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(checks)), flush=True)


if __name__ == '__main__':
    main()
