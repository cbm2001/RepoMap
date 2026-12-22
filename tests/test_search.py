import unittest

from repomap.search import RepositorySearch, tokenize


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.searcher = RepositorySearch('flask')

    def test_identifier_and_natural_language_tokens(self):
        tokens = tokenize('open_session HTTPStatus getCookie session cookies')
        for token in ['open_session', 'open', 'session', 'httpstatus', 'http', 'status', 'getcookie', 'get', 'cookie', 'cookies']:
            self.assertIn(token, tokens)
        self.assertEqual(tokenize('cookie'), ['cookie'])
        self.assertEqual(tokenize('__init__'), ['__init__', 'init'])

    def test_named_function_retrieval_and_repository_isolation(self):
        run = self.searcher.search('register_error_handler', k=10)
        self.assertTrue(any(c['qualified_name'].endswith('.register_error_handler') for c in run['results']))
        self.assertTrue(all(c['repository'] == 'flask' and c['commit'] == self.searcher.commit for c in run['results']))
        scores = [c['score'] for c in run['results']]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(run['bm25_implementation'], 'rank_bm25.BM25Okapi')
        self.assertEqual(run['bm25_parameters'], {'k1': 1.5, 'b': 0.75, 'epsilon': 0.25})
        self.assertEqual(run['rank_bm25_version'], '0.2.2')

    def test_reproducible_rankings_and_no_duplicate_results(self):
        for method in ['bm25', 'random']:
            first = self.searcher.search('session cookie', method=method)
            second = self.searcher.search('session cookie', method=method)
            self.assertEqual(first['results'], second['results'])
            ids = [c['chunk_id'] for c in first['results']]
            self.assertEqual(len(ids), len(set(ids)))

    def test_random_seed_and_limit(self):
        first = self.searcher.search('cookie', method='random', seed=1)
        second = self.searcher.search('cookie', method='random', seed=2)
        self.assertNotEqual(first['results'], second['results'])
        self.assertTrue(all(c['score'] is None for c in first['results']))
        run = self.searcher.search('cookie', k=len(self.searcher.chunks) + 1)
        self.assertEqual(len(run['results']), len(self.searcher.chunks))

    def test_no_matching_tokens_and_invalid_inputs(self):
        run = self.searcher.search('zzzzzznoindexedtokenzzzzzz')
        self.assertFalse(run['query_has_indexed_tokens'])
        self.assertTrue(all(c['score'] == 0 for c in run['results']))
        for question, k, method in [('', 10, 'bm25'), ('cookie', 0, 'bm25'), ('cookie', 10, 'other')]:
            with self.assertRaises(ValueError):
                self.searcher.search(question, k=k, method=method)


if __name__ == '__main__':
    unittest.main()
