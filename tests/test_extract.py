import ast
from pathlib import Path
import tempfile
import unittest

from repomap.corpus import extract_chunks, read_source


class ExtractionTests(unittest.TestCase):
    def chunks(self, source, commit='abc'):
        return extract_chunks(source, 'fixture', commit, 'src/example.py')

    def test_decorators_nesting_async_and_module_ranges(self):
        source = '''import os
SETTING = 1

@decorate(
    enabled=True
)
class Example:
    @property
    def value(self):
        def helper():
            return 1
        return helper()

    async def fetch(self):
        return self.value

async def outside():
    return 2

TAIL = 3
'''
        chunks = self.chunks(source)
        definitions = [c for c in chunks if c['chunk_type'] != 'module']
        expected_count = sum(isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(ast.parse(source)))
        self.assertEqual(len(definitions), expected_count)
        by_name = {c['qualified_name']: c for c in definitions}
        self.assertEqual(by_name['Example']['start_line'], 4)
        self.assertEqual(by_name['Example.value']['start_line'], 8)
        self.assertEqual(by_name['Example.value']['chunk_type'], 'method')
        self.assertEqual(by_name['Example.value.helper']['chunk_type'], 'function')
        self.assertEqual(by_name['Example.value.helper']['enclosing_class'], 'Example')
        self.assertEqual(by_name['Example.fetch']['chunk_type'], 'async_method')
        self.assertEqual(by_name['outside']['chunk_type'], 'async_function')
        self.assertIn(by_name['Example.value']['source'], by_name['Example']['source'])
        module_chunks = [c for c in chunks if c['chunk_type'] == 'module']
        self.assertEqual(len(module_chunks), 2)
        self.assertIn('import os', module_chunks[0]['source'])
        self.assertIn('TAIL = 3', module_chunks[1]['source'])
        for chunk in chunks:
            self.assertEqual(chunk['source'], ''.join(source.splitlines(keepends=True)[chunk['start_line'] - 1:chunk['end_line']]))

    def test_reproducibility_and_repeated_names(self):
        source = 'class C:\n    @property\n    def x(self): return 1\n    @x.setter\n    def x(self, value): pass\n'
        first = self.chunks(source)
        self.assertEqual(first, self.chunks(source))
        self.assertEqual(len(first), len({c['chunk_id'] for c in first}))
        changed = self.chunks(source, commit='different')
        self.assertTrue({c['chunk_id'] for c in first}.isdisjoint(c['chunk_id'] for c in changed))

    def test_conditional_definition_and_empty_file(self):
        source = 'if True:\n    def f():\n        return 1\nVALUE = 2\n'
        chunks = self.chunks(source)
        self.assertEqual(sum(c['qualified_name'] == 'f' for c in chunks), 1)
        modules = [c for c in chunks if c['chunk_type'] == 'module']
        self.assertEqual([c['source'] for c in modules], ['if True:\n', 'VALUE = 2\n'])
        self.assertEqual(self.chunks(''), [])
        self.assertEqual(self.chunks('\n   \n'), [])

    def test_encoding_and_original_newlines(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'example.py'
            path.write_bytes(b'# coding: latin-1\r\nNAME = "caf\xe9"\r\n')
            source = read_source(path)
            self.assertIn('caf\u00e9', source)
            self.assertEqual(self.chunks(source)[0]['source'], source)
            self.assertIn('\r\n', source)

    def test_syntax_error_is_not_silently_accepted(self):
        with self.assertRaises(SyntaxError):
            self.chunks('def broken(:\n')


if __name__ == '__main__':
    unittest.main()
