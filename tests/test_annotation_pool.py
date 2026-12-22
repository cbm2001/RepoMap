import unittest

from tools.build_annotation_pool import pool_query


class FakeSearch:
    commit = 'abc'

    def __init__(self):
        self.chunks = [{'chunk_id': str(i), 'repository': 'fixture', 'commit': 'abc',
                        'file_path': 'example.py', 'qualified_name': f'f{i}', 'chunk_type': 'function',
                        'enclosing_class': None, 'start_line': 1, 'end_line': 1, 'source': 'pass\n'}
                       for i in range(120)]

    def search(self, question, k, method, seed=42):
        positions = range(50) if method == 'bm25' else range(45, 55)
        return {'method': method, 'question': question, 'results': [
            {'rank': rank, 'score': 1.0, **self.chunks[i]}
            for rank, i in enumerate(positions, 1)
        ][:k]}


class PoolTests(unittest.TestCase):
    def setUp(self):
        self.query = {'query_id': 'fixture-01', 'repository': 'fixture', 'commit': 'abc',
                      'question': 'What happens?', 'split': 'test'}
        self.searcher = FakeSearch()

    def test_deduplication_blinding_and_reproducible_order(self):
        tasks, provenance, _, count = pool_query(self.query, self.searcher, {}, [])
        self.assertEqual(len(tasks), 55)
        self.assertEqual(count, 0)
        self.assertEqual(len({t['task_id'] for t in tasks}), 55)
        self.assertTrue(all(not set(t) & {'method', 'score', 'rank', 'split', 'origins'} for t in tasks))
        overlap = next(r for r in provenance if r['chunk_id'] == '45')
        self.assertEqual(len(overlap['origins']), 2)
        self.assertEqual(tasks, pool_query(self.query, self.searcher, {}, [])[0])

    def test_new_expert_chunk_and_future_semantic_union(self):
        extra = {'query_id': 'fixture-01', 'method': 'semantic', 'repository': 'fixture',
                 'commit': 'abc', 'question': 'What happens?',
                 'results': [{'chunk_id': '70', 'rank': 1, 'score': 0.8}]}
        tasks, _, _, count = pool_query(self.query, self.searcher, {'chunk_ids': ['65']}, [extra])
        self.assertEqual(len(tasks), 57)
        self.assertEqual(count, 1)
        self.assertTrue({'65', '70'} <= {t['chunk_id'] for t in tasks})

    def test_invalid_source_or_excess_expert_selection_rejected(self):
        with self.assertRaises(ValueError):
            pool_query(self.query, self.searcher, {'chunk_ids': ['missing']}, [])
        with self.assertRaises(ValueError):
            pool_query(self.query, self.searcher, {'chunk_ids': [str(i) for i in range(60, 81)]}, [])
        wrong = {**self.query, 'commit': 'different'}
        with self.assertRaises(ValueError):
            pool_query(wrong, self.searcher, {}, [])

    def test_wrong_question_in_extra_run_rejected(self):
        extra = {'method': 'semantic', 'repository': 'fixture', 'commit': 'abc',
                 'question': 'A different question', 'results': []}
        with self.assertRaises(ValueError):
            pool_query(self.query, self.searcher, {}, [extra])


if __name__ == '__main__':
    unittest.main()
