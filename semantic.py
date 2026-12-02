"""Pinned semantic embeddings and reciprocal-rank fusion for a repository corpus."""

import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
from time import perf_counter
import uuid

import numpy as np

from extract import ROOT


CONFIG = json.loads((ROOT / 'config/retrieval.json').read_text(encoding='utf-8'))
_ENCODER = None


def encoder():
    global _ENCODER
    if _ENCODER is None:
        import torch
        from sentence_transformers import SentenceTransformer

        torch.set_num_threads(4)
        torch.manual_seed(42)
        # Prefer an exact cached snapshot, avoiding a network lookup during search.
        cached = Path.home() / '.cache/huggingface/hub' / (
            'models--' + CONFIG['model'].replace('/', '--')) / 'snapshots' / CONFIG['revision']
        location = str(cached) if cached.is_dir() else CONFIG['model']
        _ENCODER = SentenceTransformer(
            location, revision=CONFIG['revision'], device='cpu', trust_remote_code=False)
        _ENCODER.max_seq_length = CONFIG['max_sequence_length']
        _ENCODER.eval()
    return _ENCODER


def reciprocal_rank_fusion(rankings, constant=60):
    """Combine ranked chunk IDs; each method contributes at most once per chunk."""
    if constant <= 0:
        raise ValueError('RRF constant must be positive.')
    scores = {}
    for ranking in rankings:
        if len(ranking) != len(set(ranking)):
            raise ValueError('A ranking contains repeated chunk IDs.')
        for rank, chunk_id in enumerate(ranking, 1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (constant + rank)
    return sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id)), scores


class SemanticIndex:
    def __init__(self, searcher):
        self.searcher = searcher
        self.model = encoder()
        corpus = ROOT / f'data/chunks/{searcher.repository}.jsonl'
        self.provenance = {
            'configuration': CONFIG,
            'corpus_sha256': hashlib.sha256(corpus.read_bytes()).hexdigest(),
            'implementation_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'sentence_transformers_version': version('sentence-transformers'),
            'transformers_version': version('transformers'),
            'torch_version': version('torch'),
            'numpy_version': version('numpy'),
            'device': 'cpu',
            'chunk_ids': [c['chunk_id'] for c in searcher.chunks],
        }
        key = hashlib.sha256(json.dumps(self.provenance, sort_keys=True).encode()).hexdigest()
        folder = ROOT / 'data/embeddings'
        folder.mkdir(parents=True, exist_ok=True)
        cache = folder / f'{searcher.repository}.{key[:20]}.npz'
        if cache.exists():
            with np.load(cache, allow_pickle=False) as data:
                self.vectors = data['vectors']
                self.owners = data['owners']
                self.line_ranges = data['line_ranges']
                if json.loads(str(data['provenance'])) != self.provenance:
                    raise ValueError('Embedding cache provenance mismatch.')
        else:
            texts, owners, ranges = self._windows()
            print(f'Embedding {searcher.repository}: {len(texts)} windows from '
                  f'{len(searcher.chunks)} chunks.', flush=True)
            self.vectors = self.model.encode(
                texts, batch_size=32, normalize_embeddings=True,
                convert_to_numpy=True, show_progress_bar=False).astype(np.float32)
            self.owners = np.asarray(owners, dtype=np.int32)
            self.line_ranges = np.asarray(ranges, dtype=np.int32)
            temporary = cache.with_name(cache.name + f'.{uuid.uuid4().hex}.tmp')
            try:
                with temporary.open('wb') as stream:
                    np.savez_compressed(stream, vectors=self.vectors, owners=self.owners,
                                        line_ranges=self.line_ranges,
                                        provenance=json.dumps(self.provenance, sort_keys=True))
                os.replace(temporary, cache)
            finally:
                temporary.unlink(missing_ok=True)
        count = len(self.searcher.chunks)
        if (self.vectors.ndim != 2 or len(self.vectors) != len(self.owners)
                or self.line_ranges.shape != (len(self.owners), 2)
                or set(self.owners.tolist()) != set(range(count))
                or not np.isfinite(self.vectors).all()
                or not np.allclose(np.linalg.norm(self.vectors, axis=1), 1, atol=1e-4)):
            raise ValueError('Invalid embedding cache arrays.')

    def _windows(self):
        tokenizer = self.model.tokenizer
        texts, owners, ranges = [], [], []
        for position, chunk in enumerate(self.searcher.chunks):
            source = chunk['source'].replace('\r\n', '\n').replace('\r', '\n')
            offsets = tokenizer(source, add_special_tokens=False, truncation=False,
                                return_offsets_mapping=True, verbose=False)['offset_mapping']
            if not offsets:
                offsets = [(0, len(source))]
            metadata = f"{chunk['file_path']}\n{chunk['qualified_name']}"
            metadata_ids = tokenizer.encode(metadata, add_special_tokens=False)
            metadata = tokenizer.decode(metadata_ids[:CONFIG['metadata_tokens']])
            for start in range(0, len(offsets), CONFIG['source_window_stride']):
                end = min(start + CONFIG['source_window_tokens'], len(offsets))
                first, last = offsets[start][0], offsets[end - 1][1]
                texts.append(metadata + '\n' + source[first:last])
                owners.append(position)
                ranges.append((chunk['start_line'] + source[:first].count('\n'),
                               chunk['start_line'] + source[:max(first, last - 1)].count('\n')))
                if end == len(offsets):
                    break
        return texts, owners, ranges

    def score(self, question):
        query = self.model.encode([question], normalize_embeddings=True,
                                  convert_to_numpy=True, show_progress_bar=False)[0]
        similarities = self.vectors @ query
        scores = np.full(len(self.searcher.chunks), -np.inf)
        np.maximum.at(scores, self.owners, similarities)
        return scores, similarities

    def search(self, question, k, method):
        start = perf_counter()
        scores, similarities = self.score(question)
        chunks = self.searcher.chunks
        semantic_order = sorted(range(len(chunks)), key=lambda i: (-float(scores[i]), chunks[i]['chunk_id']))
        if method == 'hybrid':
            # Import lazily to keep the baseline module independently usable.
            from search import tokenize
            lexical = self.searcher.bm25.get_scores(tokenize(question))
            lexical_order = sorted(range(len(chunks)), key=lambda i: (-float(lexical[i]), chunks[i]['chunk_id']))
            depth = CONFIG['rrf_depth']
            ids, fused = reciprocal_rank_fusion([
                [chunks[i]['chunk_id'] for i in lexical_order[:depth]],
                [chunks[i]['chunk_id'] for i in semantic_order[:depth]]], CONFIG['rrf_constant'])
            by_id = {c['chunk_id']: i for i, c in enumerate(chunks)}
            # Extend deterministically for CLI requests larger than the fusion union.
            remaining = [chunks[i]['chunk_id'] for i in semantic_order if chunks[i]['chunk_id'] not in fused]
            positions = [by_id[chunk_id] for chunk_id in (ids + remaining)[:k]]
        else:
            positions = semantic_order[:k]
        results = []
        for rank, position in enumerate(positions, 1):
            windows = np.flatnonzero(self.owners == position)
            best = windows[int(np.argmax(similarities[windows]))]
            chunk = chunks[position]
            score = fused.get(chunk['chunk_id'], 0.0) if method == 'hybrid' else float(scores[position])
            results.append({'rank': rank, 'score': score, **chunk,
                            'semantic_evidence_lines': self.line_ranges[best].tolist()})
        return {
            'repository': self.searcher.repository, 'commit': self.searcher.commit,
            'question': question, 'method': method, 'requested_k': k, 'seed': None,
            'retrieval_ms': (perf_counter() - start) * 1000,
            'timing_scope': 'Question encoding, ranking, fusion if selected, and assembly; excludes model/corpus loading and code embedding.',
            'embedding_provenance': {key: value for key, value in self.provenance.items() if key != 'chunk_ids'},
            'source_windows': len(self.owners), 'results': results,
        }
