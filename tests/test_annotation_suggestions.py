import contextlib
import io
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import tools.annotate as annotate
from repomap.annotation import context_hash, read_frozen_json, validate_suggestion


class AnnotationSuggestionTests(unittest.TestCase):
    def setUp(self):
        self.task = {'task_id': 'task', 'query_id': 'q', 'question': 'What happens?',
                     'chunk_id': 'chunk', 'commit': 'abc', 'repository': 'fixture',
                     'file_path': 'example.py', 'qualified_name': 'f', 'start_line': 1,
                     'end_line': 1, 'source': 'pass\n'}
        self.item = {'task_id': 'task', 'suggested_grade': 0, 'reason': 'This code does nothing.',
                     'uncertain': False, 'evidence_lines': [1]}

    def suggestion(self):
        return {**self.item, 'chunk_id': self.task['chunk_id'], 'origin': 'llm', 'status': 'suggested',
                'context_sha256': context_hash(self.task), 'model': 'fixture-model'}

    def test_frozen_question_checksum_accepts_git_newlines_but_rejects_edits(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'questions.json'
            checksum = Path(folder) / 'questions.sha256'
            original = b'{\r\n  "questions": []\r\n}\r\n'
            checksum.write_text(hashlib.sha256(original).hexdigest())
            path.write_bytes(original.replace(b'\r\n', b'\n'))
            self.assertEqual(read_frozen_json(path, checksum), {'questions': []})
            path.write_bytes(original.replace(b'[]', b'[1]'))
            with self.assertRaises(ValueError):
                read_frozen_json(path, checksum)

    def test_wrong_numbered_assignment_is_rejected_before_review(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tasks = root / 'annotator_2.new.tasks.jsonl'
            tasks.write_text(json.dumps(self.task) + '\n')
            (root / 'assignments.jsonl').write_text(json.dumps({'query_id': 'q', 'annotator': '2'}) + '\n')
            args = ['tools.annotate.py', '--annotator', '1', '--tasks', str(tasks), '--status']
            with patch('sys.argv', args), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    annotate.main()
            self.assertEqual(error.exception.code, 2)

    def test_context_identity_and_evidence_validation(self):
        record = self.suggestion()
        self.assertEqual(record['origin'], 'llm')
        with self.assertRaises(ValueError):
            validate_suggestion(record, {**self.task, 'question': 'Changed?'})
        with self.assertRaises(ValueError):
            validate_suggestion({**record, 'evidence_lines': [100]}, self.task)

    def test_machine_suggestion_never_counts_as_human_completion(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / 'journal.jsonl'
            record = {**self.suggestion(), 'annotator': '1', 'grade': 0, 'status': 'judged',
                      'commit': 'abc', 'question_sha256': annotate.question_hash(self.task)}
            journal.write_text(json.dumps(record) + '\n')
            self.assertEqual(annotate.completed_tasks(journal, [self.task], '1'), set())

    def test_accepting_suggestion_requires_input_and_saves_human_confirmation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tasks, suggestions, journal = root/'tasks.jsonl', root/'suggestions.jsonl', root/'journal.jsonl'
            tasks.write_text(json.dumps(self.task) + '\n')
            suggestions.write_text(json.dumps(self.suggestion()) + '\n')
            args = ['tools.annotate.py', '--tasks', str(tasks), '--annotator', '1',
                    '--suggestions', str(suggestions), '--journal', str(journal)]
            with patch('sys.argv', args), patch('builtins.input', side_effect=['a', '']), contextlib.redirect_stdout(io.StringIO()):
                annotate.main()
            record = json.loads(journal.read_text())
            self.assertEqual(record['grade'], 0)
            self.assertEqual(record['origin'], 'human')
            self.assertEqual(record['annotation_mode'], 'llm_accepted')
            self.assertEqual(record['llm_suggestion']['origin'], 'llm')
            self.assertEqual(annotate.completed_tasks(journal, [self.task], '1'), {'task'})

if __name__ == '__main__':
    unittest.main()
