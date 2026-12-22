import json
from pathlib import Path
import tempfile
import unittest

from tools.annotate import completed_tasks, question_hash


class AnnotationTests(unittest.TestCase):
    def setUp(self):
        self.task = {'task_id': 'task', 'query_id': 'query', 'question': 'What happens?',
                     'chunk_id': 'chunk', 'commit': 'abc'}

    def record(self, grade=0, status='judged'):
        return {'task_id': 'task', 'annotator': 'Cheryl', 'question_sha256': question_hash(self.task),
                'chunk_id': 'chunk', 'commit': 'abc', 'grade': grade, 'status': status}

    def test_zero_is_a_completed_grade_but_uncertain_is_not(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / 'labels.jsonl'
            journal.write_text(json.dumps(self.record()) + '\n')
            self.assertEqual(completed_tasks(journal, [self.task], 'Cheryl'), {'task'})
            with journal.open('a') as output:
                output.write(json.dumps(self.record(None, 'needs_review')) + '\n')
            self.assertEqual(completed_tasks(journal, [self.task], 'Cheryl'), set())

    def test_different_annotator_and_changed_question_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / 'labels.jsonl'
            journal.write_text(json.dumps(self.record()) + '\n')
            with self.assertRaises(ValueError):
                completed_tasks(journal, [self.task], 'Yuganshi')
            changed = {**self.task, 'question': 'A revised question?'}
            with self.assertRaises(ValueError):
                completed_tasks(journal, [changed], 'Cheryl')

    def test_missing_journal_is_unjudged_and_invalid_grade_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / 'labels.jsonl'
            self.assertEqual(completed_tasks(journal, [self.task], 'Cheryl'), set())
            journal.write_text(json.dumps(self.record(5)) + '\n')
            with self.assertRaises(ValueError):
                completed_tasks(journal, [self.task], 'Cheryl')


if __name__ == '__main__':
    unittest.main()
