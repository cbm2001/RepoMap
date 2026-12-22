"""Tag each pooled question as high or low identifier overlap with its answering code.

The frozen question file is not edited (its checksum is recorded); the tag is written to
config/identifier_overlap.json instead.

Definition (fixed before looking at retrieval scores):
  * Answering chunks: pooled chunks for the question with relevance grade >= 3.
  * Identifier vocabulary: lowercase sub-tokens (snake_case / camelCase split) of the
    qualified names, file-path parts and code NAME tokens of those chunks. Strings,
    docstrings and comments are excluded, so ordinary prose cannot create overlap.
  * Question words: lowercase alphabetic words, minus a small stopword list.
  * overlap = fraction of question words found in the identifier vocabulary.
  * high / low = above / at-or-below the median overlap across the scored questions.
Questions with no grade >= 3 chunk have no shared identifiers by definition, so they are tagged low.
"""

import io
import json
import re
import tokenize as pytokenize
from statistics import median

from repomap.evaluation import load_grades, load_pools, load_questions
from repomap.corpus import ROOT

STOPWORDS = set('''a an the i my me we our you your it its is are was were be been do does did
done how what where when why which who whom whose that this these those of in on at to from by
for with as and or but if then than so into onto over under out up down not no can could should
would will just get gets got set sets use uses used using there here have has had also any all
some each one two when whenever while before after across between per via'''.split())


def subtokens(text):
    out = set()
    for identifier in re.findall(r'[A-Za-z0-9_]+', text):
        spaced = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1 \2', identifier)
        spaced = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', spaced)
        out.update(p for p in spaced.replace('_', ' ').lower().split() if p)
    return out


def code_names(source):
    """NAME tokens of the code, ignoring strings and comments; fall back to a rough regex."""
    names = []
    try:
        for token in pytokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == pytokenize.NAME:
                names.append(token.string)
    except (pytokenize.TokenError, IndentationError, SyntaxError):
        names = re.findall(r'[A-Za-z_][A-Za-z0-9_]*', source)
    return names


def main():
    questions = {q['query_id']: q for q in load_questions()}
    grades, pools = load_grades(), load_pools()
    chunks = {}
    for repo in {q['repository'] for q in questions.values()}:
        for line in (ROOT / f'data/chunks/{repo}.jsonl').read_text(encoding='utf-8').splitlines():
            chunk = json.loads(line)
            chunks[chunk['chunk_id']] = chunk
    rows = []
    for query_id in sorted(pools):
        answering = [chunks[c] for c in pools[query_id] if grades[(query_id, c)][0] >= 3]
        words = {w for w in re.findall(r'[a-z]+', questions[query_id]['question'].lower())
                 if w not in STOPWORDS and len(w) > 1}
        vocab = set()
        for chunk in answering:
            vocab |= subtokens(chunk['qualified_name'] + ' ' + chunk['file_path'])
            vocab |= subtokens(' '.join(code_names(chunk['source'])))
        shared = sorted(words & vocab)
        rows.append({'query_id': query_id, 'answering_chunks': len(answering), 'question_words': len(words),
                     'shared_words': shared,
                     'overlap': len(shared) / len(words) if answering and words else None})
    scored = [r['overlap'] for r in rows if r['overlap'] is not None]
    cut = median(scored)
    for r in rows:
        r['identifier_overlap'] = 'high' if r['overlap'] is not None and r['overlap'] > cut else 'low'
    result = {'definition': __doc__.strip(), 'median_cutoff': cut, 'grade_threshold': 3,
              'tags': {r['query_id']: r['identifier_overlap'] for r in rows}, 'detail': rows}
    (ROOT / 'config/identifier_overlap.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    counts = {t: sum(r['identifier_overlap'] == t for r in rows) for t in ['high', 'low']}
    print(f'median overlap {cut:.3f}; tags {counts}')
    for r in sorted(rows, key=lambda r: -(r['overlap'] or 0))[:4] + sorted(rows, key=lambda r: r['overlap'] or 0)[:4]:
        print(f"{r['query_id']:<14}{r['overlap']!s:<22}{r['identifier_overlap']}  {r['shared_words']}")


if __name__ == '__main__':
    main()
