import unittest

from repomap.semantic import reciprocal_rank_fusion


class FusionTests(unittest.TestCase):
    def test_combines_reciprocal_ranks_and_breaks_ties_by_id(self):
        ids, scores = reciprocal_rank_fusion([['b', 'a'], ['a', 'b']], constant=60)
        self.assertEqual(ids, ['a', 'b'])
        self.assertAlmostEqual(scores['a'], 1 / 61 + 1 / 62)

    def test_rejects_repeated_chunks_and_invalid_constant(self):
        with self.assertRaises(ValueError):
            reciprocal_rank_fusion([['a', 'a']])
        with self.assertRaises(ValueError):
            reciprocal_rank_fusion([['a']], constant=0)


if __name__ == '__main__':
    unittest.main()
