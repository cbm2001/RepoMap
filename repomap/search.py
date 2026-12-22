"""Search extracted repository code with BM25 or a seeded random baseline."""

from importlib.metadata import version
import json
import random
import re
from time import perf_counter

from rank_bm25 import BM25Okapi

from . import ROOT


def tokenize(text):
    """Keep identifiers and add snake_case/camelCase components, then lowercase."""
    tokens = []
    for identifier in re.findall(r'[A-Za-z0-9_]+', text):
        tokens.append(identifier.lower())
        spaced = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1 \2', identifier)
        spaced = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', spaced)
        parts = spaced.replace('_', ' ').lower().split()
        if parts and parts != [identifier.lower()]:
            tokens.extend(parts)
    return tokens


class RepositorySearch:
    def __init__(self, repository):
        manifest = json.loads((ROOT / 'config/repositories.json').read_text(encoding='utf-8'))
        config = next((r for r in manifest['repositories'] if r['name'] == repository), None)
        if config is None:
            raise ValueError(f'Unknown repository: {repository}')
        folder = ROOT / 'data/chunks'
        stats = json.loads((folder / f'{repository}.stats.json').read_text(encoding='utf-8'))
        if stats['files_failed'] or (folder / f'{repository}.errors.jsonl').read_bytes():
            raise ValueError('Corpus extraction is partial; inspect its errors before searching.')
        chunks = [json.loads(line) for line in (folder / f'{repository}.jsonl').read_text(encoding='utf-8').splitlines()]
        if not chunks or len(chunks) != stats['chunks']:
            raise ValueError('Corpus is empty or does not match its recorded chunk count.')
        if stats['commit'] != config['commit'] or any(
            c['repository'] != repository or c['commit'] != config['commit'] for c in chunks
        ):
            raise ValueError('Corpus repository/commit does not match the manifest.')
        if len({c['chunk_id'] for c in chunks}) != len(chunks):
            raise ValueError('Corpus has duplicate chunk IDs.')
        self.repository = repository
        self.commit = config['commit']
        self.chunks = sorted(chunks, key=lambda c: c['chunk_id'])
        documents = []
        for chunk in self.chunks:
            text = '\n'.join([chunk['file_path'], chunk['qualified_name'], chunk['source']])
            documents.append(tokenize(text))
        self.bm25 = BM25Okapi(documents)

    def search(self, question, k=10, method='bm25', seed=42):
        if not question.strip():
            raise ValueError('Question must not be blank.')
        if k < 1:
            raise ValueError('Result count must be positive.')
        if method not in ('bm25', 'random', 'semantic', 'hybrid'):
            raise ValueError('Unknown retrieval method.')
        if method in ('semantic', 'hybrid'):
            from .semantic import SemanticIndex
            if not hasattr(self, 'semantic_index'):
                self.semantic_index = SemanticIndex(self)
            return self.semantic_index.search(question, min(k, len(self.chunks)), method)
        start = perf_counter()
        query_tokens = tokenize(question)
        limit = min(k, len(self.chunks))
        if method == 'bm25':
            scores = self.bm25.get_scores(query_tokens)
            positions = sorted(range(len(self.chunks)), key=lambda i: (-float(scores[i]), self.chunks[i]['chunk_id']))[:limit]
        else:
            effective_seed = f'{seed}:{self.repository}:{question}'
            positions = random.Random(effective_seed).sample(range(len(self.chunks)), limit)
            scores = [None] * len(self.chunks)
        results = []
        for rank, position in enumerate(positions, start=1):
            score = None if method == 'random' else float(scores[position])
            results.append({'rank': rank, 'score': score, **self.chunks[position]})
        elapsed_ms = (perf_counter() - start) * 1000
        return {
            'repository': self.repository, 'commit': self.commit, 'question': question,
            'method': method, 'requested_k': k, 'seed': seed if method == 'random' else None,
            'random_seed_policy': 'seed:repository:exact_question' if method == 'random' else None,
            'query_tokens': query_tokens,
            'query_has_indexed_tokens': any(t in self.bm25.idf for t in query_tokens),
            'retrieval_ms': elapsed_ms,
            'timing_scope': 'Query tokenization, ranking, and result assembly; excludes corpus loading, indexing, and output.',
            'bm25_implementation': 'rank_bm25.BM25Okapi',
            'rank_bm25_version': version('rank-bm25'),
            'bm25_parameters': {'k1': self.bm25.k1, 'b': self.bm25.b, 'epsilon': self.bm25.epsilon},
            'bm25_idf_policy': 'Package default: negative IDFs replaced by epsilon times average IDF.',
            'candidate_policy': 'Score every repository chunk, including zero-score nonmatches; break ties by chunk ID.',
            'results': results,
        }


def baseline_rankings(questions):
    """Run random and BM25 retrieval, reusing each repository index."""
    searchers = {}
    runs = []
    for query in questions:
        repository = query['repository']
        if repository not in searchers:
            searchers[repository] = RepositorySearch(repository)
        searcher = searchers[repository]
        if query['commit'] != searcher.commit:
            raise ValueError('Question and corpus commits differ.')
        for method in ['bm25', 'random']:
            run = searcher.search(query['question'], k=10, method=method, seed=42)
            run['query_id'] = query['query_id']
            run['split'] = query['split']
            runs.append(run)
    return runs
