import unittest
from unittest.mock import patch

from tools.run_development import retrieve_development


class DevelopmentTests(unittest.TestCase):
    def query(self, query_id, split, commit='abc'):
        return {'query_id': query_id, 'split': split, 'repository': 'flask',
                'commit': commit, 'question': query_id + ' question'}

    @patch('repomap.search.RepositorySearch')
    def test_held_out_questions_never_reach_search(self, search_class):
        searcher = search_class.return_value
        searcher.commit = 'abc'
        searcher.search.side_effect = lambda *args, **kwargs: {'results': []}
        queries = [self.query('test-01', 'test'), self.query('dev-01', 'development'),
                   self.query('test-02', 'test'), self.query('dev-02', 'development')]
        runs = retrieve_development(queries)
        self.assertEqual(len(runs), 4)
        self.assertEqual({r['query_id'] for r in runs}, {'dev-01', 'dev-02'})
        self.assertEqual({call.args[0] for call in searcher.search.call_args_list},
                         {'dev-01 question', 'dev-02 question'})
        self.assertEqual([call.kwargs['method'] for call in searcher.search.call_args_list],
                         ['bm25', 'random', 'bm25', 'random'])
        search_class.assert_called_once_with('flask')

    @patch('repomap.search.RepositorySearch')
    def test_commit_mismatch_prevents_search(self, search_class):
        search_class.return_value.commit = 'different'
        with self.assertRaises(ValueError):
            retrieve_development([self.query('dev', 'development')])
        search_class.return_value.search.assert_not_called()

    @patch('repomap.search.RepositorySearch')
    def test_test_only_input_does_not_build_an_index(self, search_class):
        with self.assertRaises(ValueError):
            retrieve_development([self.query('held-out', 'test')])
        search_class.assert_not_called()


if __name__ == '__main__':
    unittest.main()
