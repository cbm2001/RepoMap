"""Shared identities and validation for human and LLM-assisted annotation."""

import hashlib
import json


def read_frozen_json(path, checksum_path):
    """Accept Git's LF/CRLF checkout conversion while rejecting content changes."""
    expected = checksum_path.read_text(encoding='utf-8').split()[0]
    raw = path.read_bytes()
    lf = raw.replace(b'\r\n', b'\n')
    spellings = (raw, lf, lf.replace(b'\n', b'\r\n'))
    if not any(hashlib.sha256(value).hexdigest() == expected for value in spellings):
        raise ValueError('Question file differs from its recorded checksum. Review and version content changes.')
    return json.loads(raw.decode('utf-8'))


def annotator_id(value):
    value = str(value).strip()
    aliases = {'1': '1', 'annotator 1': '1', 'annotator_1': '1', 'cheryl': '1',
               '2': '2', 'annotator 2': '2', 'annotator_2': '2', 'yuganshi': '2'}
    return aliases.get(value.lower(), value)


def context_hash(task):
    identity = {key: task[key] for key in ['query_id', 'question', 'chunk_id', 'commit', 'source']}
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode('utf-8')).hexdigest()


def validate_suggestion(record, task):
    if record.get('origin') != 'llm' or record.get('status') != 'suggested':
        raise ValueError('An LLM suggestion must remain explicitly machine-generated and unconfirmed.')
    if record['task_id'] != task['task_id'] or record['context_sha256'] != context_hash(task):
        raise ValueError('LLM suggestion does not match the current question and source.')
    grade = record['suggested_grade']
    if grade is not None and (type(grade) is not int or not 0 <= grade <= 4):
        raise ValueError('Suggested grade must be 0-4 or null.')
    if not isinstance(record['reason'], str) or not record['reason'].strip():
        raise ValueError('LLM suggestion needs an explanation.')
    if type(record['uncertain']) is not bool:
        raise ValueError('Uncertainty must be a boolean.')
    if grade is not None and grade >= 2 and not record['evidence_lines']:
        raise ValueError('A supporting/direct grade needs source evidence lines.')
    for line in record['evidence_lines']:
        if type(line) is not int or not task['start_line'] <= line <= task['end_line']:
            raise ValueError('Suggested evidence lines fall outside the chunk.')
    if not record.get('model'):
        raise ValueError('LLM suggestion needs model provenance.')
    return record


def load_suggestions(path, tasks):
    if not path.exists():
        return {}
    by_id = {task['task_id']: task for task in tasks}
    records = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        record = json.loads(line)
        if record['task_id'] in by_id:
            validate_suggestion(record, by_id[record['task_id']])
            records[record['task_id']] = record
    return records
