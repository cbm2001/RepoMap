import math
import unittest

from repomap.evaluation import evaluate, score_run


class ScoreRunTests(unittest.TestCase):
    def test_hand_computed_metrics(self):
        # Ranked grades [0, 3, 0, 2]; pool also holds a grade-4 chunk that was not retrieved.
        ranked = [0, 3, 0, 2, 0, 0, 0, 0, 0, 0]
        pool = ranked + [4]
        result = score_run(ranked, pool, threshold=2)
        dcg = 7 / math.log2(3) + 3 / math.log2(5)
        ideal = 15 / math.log2(2) + 7 / math.log2(3) + 3 / math.log2(4)
        self.assertAlmostEqual(result['ndcg'], dcg / ideal)
        self.assertAlmostEqual(result['mrr'], 1 / 2)
        self.assertAlmostEqual(result['recall'], 2 / 3)

    def test_no_relevant_in_pool_is_undefined(self):
        result = score_run([0] * 10, [0, 1, 1], threshold=2)
        self.assertIsNone(result['mrr'])
        self.assertIsNone(result['recall'])


class EvaluateTests(unittest.TestCase):
    questions = [{'query_id': 'q1', 'split': 'development', 'repository': 'r', 'question_type': 't'}]

    def run_for(self, chunks):
        return {'query_id': 'q1', 'method': 'bm25', 'retrieval_ms': 1.0,
                'results': [{'chunk_id': c, 'qualified_name': c} for c in chunks]}

    def test_ungraded_retrieved_chunk_raises(self):
        grades = {('q1', 'a'): (4, 'ai_draft')}
        with self.assertRaises(ValueError):
            evaluate([self.run_for(['a', 'b'])], self.questions, grades, {'q1': {'a', 'b'}}, 2)

    def test_unpooled_question_raises(self):
        with self.assertRaises(ValueError):
            evaluate([self.run_for(['a'])], self.questions, {('q1', 'a'): (4, 'ai_draft')}, {}, 2)

    def test_scores_and_sources(self):
        grades = {('q1', 'a'): (4, 'human_review'), ('q1', 'b'): (0, 'ai_draft')}
        rows, sources = evaluate([self.run_for(['a', 'b'])], self.questions, grades, {'q1': {'a', 'b'}}, 2)
        self.assertAlmostEqual(rows[0]['ndcg'], 1.0)
        self.assertEqual(sources['human_review'], 1)


if __name__ == '__main__':
    unittest.main()
