import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from repomap.annotation import context_hash
from repomap.evaluation import consolidated_judgments, validate_label_freeze


class ConsolidationTests(unittest.TestCase):
    def test_fixed_labels_reject_grade_changes_and_snapshot_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'config').mkdir()
            record = dict(task_id='t', query_id='q', chunk_id='c', commit='sha',
                          grade=2, grade_source='ai_generated', reason='Supporting call.')
            snapshot = root / 'labels.jsonl'
            snapshot.write_text(json.dumps(record) + '\n')
            policy = dict(snapshot='labels.jsonl', pairs=1,
                          sha256=hashlib.sha256(snapshot.read_bytes().replace(b'\r\n', b'\n')).hexdigest())
            (root / 'config/label_policy.json').write_text(json.dumps(policy))
            with patch('repomap.evaluation.ROOT', root):
                validate_label_freeze([record, dict(record, query_id='new', chunk_id='new')])
                with self.assertRaisesRegex(ValueError, 'frozen label changed'):
                    validate_label_freeze([dict(record, grade=3)])
                snapshot.write_text(json.dumps(dict(record, grade=3)) + '\n')
                with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                    validate_label_freeze([record])

    def test_latest_audit_revision_overrides_draft_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pool = root / 'pool'
            pool.mkdir()
            task = {'query_id': 'q', 'question': 'Where?', 'chunk_id': 'c', 'task_id': 't',
                    'commit': 'abc', 'source': 'pass\n', 'start_line': 1, 'end_line': 1}
            (pool / 'candidates.jsonl').write_text(json.dumps(task) + '\n')
            annotation = root / 'data/annotation'
            annotation.mkdir(parents=True)
            suggestion = {'task_id': 't', 'query_id': 'q', 'chunk_id': 'c', 'origin': 'llm',
                          'status': 'suggested', 'context_sha256': context_hash(task),
                          'suggested_grade': 0, 'reason': 'No operation.', 'uncertain': False,
                          'evidence_lines': [], 'model': 'fixture'}
            (annotation / 'label_suggestions.jsonl').write_text(json.dumps(suggestion) + '\n')
            audit = annotation / 'audit/sample'
            audit.mkdir(parents=True)
            review = {'query_id': 'q', 'chunk_id': 'c', 'task_id': 't', 'commit': 'abc',
                      'question_sha256': hashlib.sha256(b'Where?').hexdigest(),
                      'annotator': '1', 'grade': 1, 'status': 'judged', 'origin': 'human',
                      'created_at_utc': '2026-11-01T00:00:00+00:00', 'reason': ''}
            revised = {**review, 'grade': 2, 'created_at_utc': '2026-11-02T00:00:00+00:00'}
            journal = audit / 'annotator_1.judgments.jsonl'
            journal.write_text(json.dumps(review) + '\n' + json.dumps(revised) + '\n')
            with patch('repomap.evaluation.ROOT', root):
                records = consolidated_judgments(pool)
                self.assertEqual(records[0]['grade'], 2)
                self.assertEqual(records[0]['grade_source'], 'human_audit')
                self.assertEqual(records[0]['source'], 'pass\n')
                ordinary = annotation / 'judgments'
                ordinary.mkdir()
                later_review = {**review, 'grade': 4, 'created_at_utc': '2026-11-03T00:00:00+00:00'}
                (ordinary / 'annotator_1.full.jsonl').write_text(json.dumps(later_review) + '\n')
                self.assertEqual(consolidated_judgments(pool)[0]['grade'], 4)
                journal.write_text(json.dumps({**review, 'commit': 'changed'}) + '\n')
                with self.assertRaises(ValueError):
                    consolidated_judgments(pool)


if __name__ == '__main__':
    unittest.main()
