"""Extract code as text and AST metadata, without importing collected libraries."""

import argparse
import ast
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tokenize


ROOT = Path(__file__).resolve().parents[1]
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_source(path):
    """Respect Python encoding declarations and preserve original line endings."""
    raw = path.read_bytes()
    encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
    return raw.decode(encoding)


def extract_chunks(source, repository, commit, file_path):
    """Return definitions and contiguous source outside definitions for one file.

    Full classes overlap their methods. Nested definitions also overlap their
    enclosing definitions. Each AST definition is emitted exactly once.
    """
    tree = ast.parse(source, filename=file_path)
    lines = source.splitlines(keepends=True)
    chunks = []
    definition_lines = set()

    def add_chunk(kind, name, enclosing_class, start, end):
        identity = [repository, commit, file_path, kind, name, start, end]
        chunk_id = hashlib.sha256(
            json.dumps(identity, ensure_ascii=True).encode('utf-8')
        ).hexdigest()
        chunks.append({
            'chunk_id': chunk_id,
            'repository': repository,
            'commit': commit,
            'file_path': file_path,
            'qualified_name': name,
            'enclosing_class': enclosing_class,
            'chunk_type': kind,
            'start_line': start,
            'end_line': end,
            'source': ''.join(lines[start - 1:end]),
        })

    def visit(node, scopes):
        if isinstance(node, DEFINITIONS):
            names = [name for name, _ in scopes] + [node.name]
            qualified_name = '.'.join(names)
            class_positions = [i for i, (_, kind) in enumerate(scopes) if kind == 'class']
            enclosing_class = None
            if class_positions:
                last_class = class_positions[-1]
                enclosing_class = '.'.join(name for name, _ in scopes[:last_class + 1])

            if isinstance(node, ast.ClassDef):
                kind = 'class'
            elif scopes and scopes[-1][1] == 'class':
                kind = 'async_method' if isinstance(node, ast.AsyncFunctionDef) else 'method'
            else:
                kind = 'async_function' if isinstance(node, ast.AsyncFunctionDef) else 'function'

            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            end = node.end_lineno
            add_chunk(kind, qualified_name, enclosing_class, start, end)
            definition_lines.update(range(start, end + 1))
            scopes = scopes + [(node.name, 'class' if kind == 'class' else 'function')]

        for child in ast.iter_child_nodes(node):
            visit(child, scopes)

    visit(tree, [])

    # Keep contiguous gaps rather than joining nonadjacent source lines.
    start = None
    for number in range(1, len(lines) + 2):
        is_remaining = number <= len(lines) and number not in definition_lines
        if is_remaining and start is None:
            start = number
        elif not is_remaining and start is not None:
            end = number - 1
            if ''.join(lines[start - 1:end]).strip():
                add_chunk('module', f'<module>:{start}', None, start, end)
            start = None

    chunks.sort(key=lambda chunk: (
        chunk['start_line'], chunk['end_line'], chunk['chunk_type'], chunk['qualified_name']
    ))
    return chunks


def write_jsonl(path, records):
    with path.open('w', encoding='utf-8', newline='\n') as output:
        for record in records:
            output.write(json.dumps(record, ensure_ascii=True) + '\n')


def extract_repository(config, output_directory):
    checkout = ROOT / config['checkout_path']

    def git(*args):
        return subprocess.check_output(['git', '-C', str(checkout), *args], text=True).strip()

    if git('rev-parse', 'HEAD') != config['commit']:
        raise ValueError('Checkout commit differs from the repository manifest.')
    if git('status', '--porcelain', '--untracked-files=all'):
        raise ValueError('Checkout has local changes; restore the frozen dataset before extraction.')

    source_directory = checkout / config['source_directory']
    if not source_directory.is_dir():
        raise ValueError(f'Source directory does not exist: {source_directory}')

    paths = []
    for path in sorted(source_directory.rglob('*.py')):
        relative = path.relative_to(source_directory)
        if not any(part in config['exclude'] for part in relative.parts):
            paths.append(path)
    if not paths:
        raise ValueError('No Python source files found.')

    chunks = []
    errors = []
    source_lines = 0
    files_parsed = 0
    for path in paths:
        file_path = path.relative_to(checkout).as_posix()
        try:
            source = read_source(path)
            file_chunks = extract_chunks(source, config['name'], config['commit'], file_path)
        except (SyntaxError, UnicodeError, LookupError, OSError, ValueError) as error:
            errors.append({
                'repository': config['name'], 'commit': config['commit'],
                'file_path': file_path, 'error_type': type(error).__name__, 'message': str(error),
            })
            continue
        for chunk in file_chunks:
            expected = ''.join(source.splitlines(keepends=True)[chunk['start_line'] - 1:chunk['end_line']])
            if chunk['source'] != expected:
                raise AssertionError(f'Invalid source range: {file_path}')
        chunks.extend(file_chunks)
        source_lines += len(source.splitlines(keepends=True))
        files_parsed += 1

    if len({chunk['chunk_id'] for chunk in chunks}) != len(chunks):
        raise AssertionError('Duplicate chunk IDs.')
    statistics = {
        'repository': config['name'], 'commit': config['commit'],
        'python_files_found': len(paths), 'python_files_parsed': files_parsed,
        'files_failed': len(errors), 'source_lines_in_parsed_files': source_lines,
        'chunks': len(chunks), 'chunks_by_type': dict(sorted(Counter(c['chunk_type'] for c in chunks).items())),
        'overlap_policy': 'Full classes and enclosing functions overlap their nested definitions.',
    }
    output_directory.mkdir(parents=True, exist_ok=True)
    name = config['name']
    write_jsonl(output_directory / f'{name}.jsonl', chunks)
    write_jsonl(output_directory / f'{name}.errors.jsonl', errors)
    (output_directory / f'{name}.stats.json').write_text(
        json.dumps(statistics, indent=2) + '\n', encoding='utf-8'
    )
    return statistics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data' / 'chunks')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'config' / 'repositories.json').read_text(encoding='utf-8'))
    config = next((r for r in manifest['repositories'] if r['name'] == args.repository), None)
    if config is None:
        parser.error(f'Unknown repository: {args.repository}')
    statistics = extract_repository(config, args.output_dir)
    print(json.dumps(statistics, indent=2))
    if statistics['files_failed']:
        parser.exit(1, 'Extraction is partial: inspect the errors JSONL before using the corpus.\n')


if __name__ == '__main__':
    main()
