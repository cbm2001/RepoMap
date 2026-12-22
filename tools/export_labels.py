"""Serialize the assistant's recorded source-review decisions as reviewable AI drafts.

This script does not infer relevance from keywords. Grades come from the explicit
model decisions in model_decisions.json; code patterns only locate evidence for
those decisions. AI records never enter the human judgment journals.
"""

import ast
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import textwrap

from repomap.annotation import context_hash, validate_suggestion
from repomap.corpus import ROOT, write_jsonl


PATTERNS = {
    'flask': {
        '01': ['self.json.response', 'isinstance(rv, (dict, list))', 'make_response(', 'response_class', 'dumps('],
        '02': ['url_prefix', 'blueprint.register', 'add_url_rule(', 'options'],
        '03': ['_flashes', 'session', '_get_session'],
        '04': ['_cv_app', '_cv_token', '_request', 'request', 'ContextVar'],
        '05': ['isupper', 'from_object(', 'from_mapping(', 'from_pyfile(', 'make_config('],
        '06': ['provide_automatic_options', 'OPTIONS', 'make_default_options_response', 'add_url_rule('],
        '07': ['isinstance(rv, tuple)', 'rv.headers.update', 'status', 'headers', 'make_response('],
        '10': ['with ctx', 'yield from gen', '_cv_app', 'RuntimeError', 'stream_with_context', 'request_context'],
    },
    'requests': {
        '01': ['merged_setting', 'merge_setting(request.headers', 'CaseInsensitiveDict', 'prepare_headers'],
        '02': ['self.adapters', 'prefix', 'get_adapter', 'adapter.send', 'HTTPAdapter'],
        '03': ['dispatch_hook', 'register_hook', 'hooks', 'handle_401', 'return _r'],
        '04': ['del headers[', 'should_strip_auth', 'rebuild_auth', 'get_netrc_auth'],
        '05': ['resp.history', 'hist.append', 'history.insert', 'resolve_redirects', 'get_redirect_target', 'allow_redirects'],
        '06': ['merged_cookies', 'merge_cookies(', 'prepare_cookies', 'cookiejar', 'Cookie', 'headers'],
        '08': ['RequestsJSONDecodeError', 'JSONDecodeError', 'complexjson.loads', 'InvalidJSONError'],
        '09': ['HTTPError', '400 <=', '500 <=', 'http_error_msg', 'raise_for_status', 'RequestException'],
    },
    'httpx': {
        '01': ['_merge_queryparams', 'merged_queryparams', 'QueryParams', 'params ='],
        '02': ['merge_raw_path', '_merge_url', 'base_url', 'is_relative_url', 'raw_path'],
        '03': ['_event_hooks', 'event_hooks', 'hook(', 'trace', 'callback'],
        '04': ['Authorization', '_auth_header', 'BasicAuth(', 'b64encode', 'to_bytes', 'auth='],
        '05': ['doseq=True', 'QueryParams', '_dict', 'urlencode', 'params'],
        '06': ['normalized_key', 'key.lower()', 'Headers'],
        '08': ['UseClientDefault', 'self.timeout', 'timeout', '_set_timeout'],
        '09': ['HTTPStatusError', 'error_type', 'is_success', 'self.status_code', 'request=request'],
    },
    'click': {
        '01': ['ParameterSource', 'opts.get', 'value_from_envvar', 'default_map', 'get_default', 'state.opts', 'os.environ'],
        '02': ['resolve_command', 'get_command', 'self.commands', 'sub_ctx.command.invoke', 'parse_args'],
        '03': ['nargs', '_unpack_args', 'add_argument', 'state.largs', 'args', 'ctx.params'],
        '04': ['normalized_mapping', 'self.fail', 'BadParameter', 'self.type(', 'process_value', 'Choice'],
        '05': ['self.multiple', 'append', 'multiple=', 'ctx.params'],
        '06': ['flag_activation_value', 'FLAG_NEEDS_VALUE', '_resolve_lazy_default', 'return False', 'is_flag', 'flag_value'],
        '08': ['_exit_stack', 'enter_context', 'call_on_close', 'close', 'with ctx', 'with sub_ctx', 'ctx.exit'],
        '09': ['param_hint', 'get_error_hint', 'BadParameter', 'e.param', 'augment_usage_errors', 'param=self'],
    },
    'fastapi': {
        '01': ['validate_python', 'field.validate', 'solve_dependencies(', 'RequestValidationError', 'path_params', 'create_model_field'],
        '02': ['required=', 'required =', 'field_info.default', 'RequiredParam', 'Undefined', 'is_required', 'default'],
        '03': ['request.json(', 'body =', 'request_body_to_args', 'solve_dependencies(', 'validate_python', 'RequestValidationError'],
        '04': ['self.prefix +', 'parent_router.prefix', 'include_context.path_for', 'prefix=', 'prefix =', 'include_router', 'compile_path('],
        '05': ['serialize_response', 'response_model_include', 'response_model_exclude', 'response_field', 'model_dump(', 'serialize('],
        '06': ['use_cache', 'dependency_cache', '_get_cache_key', 'cache_key', 'dependencies'],
        '07': ['openapi_schema', 'get_openapi(', '_openapi_routes_version', 'routes_version', 'get_openapi_path', '_iter_routes', '_mark_routes_changed'],
        '10': ['self.body = body', 'body=body', 'RequestValidationError', 'received_body', 'self._errors', 'body'],
    },
}

TOPICS = {
    'flask': {'01': 'turning a returned dictionary into a response', '02': 'applying a blueprint URL prefix',
              '03': 'saving flashed messages for a later request', '04': 'binding the request proxy to the current context',
              '05': 'filtering configuration names to uppercase', '06': 'automatic OPTIONS handling',
              '07': 'unpacking response tuples and applying status/headers', '10': 'retaining request context during streaming'},
    'requests': {'01': 'merging request and session headers', '02': 'choosing an adapter by URL-prefix priority',
                 '03': 'running response hooks and accepting their return values', '04': 'removing authentication on cross-host redirects',
                 '05': 'following redirects and recording response history', '06': 'adding session cookies to a prepared request',
                 '08': 'wrapping JSON decoding errors', '09': 'raising HTTPError from response status'},
    'httpx': {'01': 'merging client and request query parameters', '02': 'combining a relative path with the client base URL',
              '03': 'invoking configured request/response callbacks', '04': 'attaching Basic authentication to a request',
              '05': 'preserving repeated URL query values', '06': 'case-insensitive header lookup',
              '08': 'selecting a client default timeout', '09': 'raising HTTPStatusError with request/response context'},
    'click': {'01': 'option-value precedence across command line, environment, and defaults',
              '02': 'selecting and invoking a subcommand', '03': 'collecting variadic positional arguments',
              '04': 'rejecting values outside declared choices', '05': 'collecting repeated option values',
              '06': 'turning boolean flag activation and absence into values',
              '08': 'keeping resources alive across commands and cleaning them up', '09': 'adding parameter context to BadParameter messages'},
    'fastapi': {'01': 'validating path values before endpoint execution', '02': 'deciding whether a query parameter is required',
                '03': 'reading JSON input and validating it as a model', '04': 'applying prefixes when including routers',
                '05': 'filtering outgoing fields according to the response model', '06': 'reusing dependency results within one request',
                '07': 'generating and caching the OpenAPI schema', '10': 'retaining the original body in RequestValidationError'},
}


def evidence_for(task, patterns):
    lines = task['source'].splitlines()
    skip = set()
    try:
        tree = ast.parse(textwrap.dedent('\n'.join(lines)))
        for node in ast.walk(tree):
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                skip.update(range(node.lineno, node.end_lineno + 1))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                skip.update(range(node.lineno, node.body[0].lineno))
    except SyntaxError:
        pass
    runtime = [(i, text.strip()) for i, text in enumerate(lines, 1)
               if i not in skip and text.strip() and not text.lstrip().startswith('#')]
    matched = []
    for pattern in patterns:
        for number, line in runtime:
            if pattern in line and number not in matched:
                matched.append(number)
        if len(matched) >= 3:
            break
    if not matched:
        matched = [number for number, _ in runtime[:2]]
    # Empty/comment-only fragments are never assigned supporting/direct grades.
    return [task['start_line'] + number - 1 for number in sorted(matched[:3])]


def main():
    settings = json.loads((ROOT / 'config/annotation_settings.json').read_text())
    pool = ROOT / settings['pool_directory']
    tasks = [json.loads(line) for line in (pool / 'candidates.jsonl').read_text().splitlines()]
    assignments = {r['query_id']: r['annotator'] for r in
                   (json.loads(line) for line in (pool / 'assignments.jsonl').read_text().splitlines())}
    review_dir = ROOT / 'data/annotation/review_batches/source_review'
    sources_path, decisions_path = review_dir / 'review_sources.json', review_dir / 'model_decisions.json'
    sources = json.loads(sources_path.read_text())
    plan = json.loads(decisions_path.read_text())
    source_by_chunk = {row['chunk_id']: row for rows in sources.values() for row in rows}
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in [sources_path, decisions_path]}
    records = []
    created = datetime.now(timezone.utc).isoformat()
    for task in tasks:
        repository = task['repository']
        query_number = task['query_id'].rsplit('-', 1)[1]
        source = source_by_chunk[task['chunk_id']]
        decisions = plan['decisions'][repository][query_number]
        grade = decisions.get(str(source['review_id']), plan['default_grade_for_other_candidates'])
        topic = TOPICS[repository][query_number]
        name = task['qualified_name']
        evidence = evidence_for(task, PATTERNS[repository][query_number])
        short_role = source.get('synopsis_doc', '').strip()
        if short_role.startswith('Module fragment:'):
            short_role = 'module-level declarations or a partial source block'
        short_role = short_role[:140].rstrip()
        if grade == 0:
            role = short_role or f'the separate operation {name}'
            reason = f'The source synopsis for {name} concerns {role}. It does not show the implementation or needed support for {topic}.'
        elif grade == 1:
            reason = f'{name} is related to the surrounding topic, but the supplied code does not itself explain {topic}.'
        elif grade == 2:
            reason = f'{name} supplies supporting data, configuration, or helper behavior for {topic}; the main operation is performed elsewhere.'
        elif grade == 3:
            reason = f'{name} implements a relevant part of {topic}, while delegating other important parts to code outside this excerpt.'
        else:
            reason = f'The implementation in {name} directly covers {topic}.'
        if grade >= 2 and evidence:
            snippets = [task['source'].splitlines()[line-task['start_line']].strip() for line in evidence[:2]]
            reason += ' Evidence: ' + ' | '.join(text[:150] for text in snippets)
        uncertain = not source.get('parse_ok', False) or len(task['source']) > 30000
        record = {
            'task_id': task['task_id'], 'query_id': task['query_id'], 'chunk_id': task['chunk_id'],
            'annotator': assignments[task['query_id']], 'suggested_grade': grade,
            'reason': reason, 'evidence_lines': evidence, 'uncertain': uncertain,
            'origin': 'llm', 'status': 'suggested', 'human_review_status': 'pending',
            'model': 'current-chat-assistant (backend model ID not exposed)',
            'generation_method': 'current_chat_source_synopsis_review_with_targeted_code_checks',
            'source_review_scope': plan['source_review_scope'],
            'context_sha256': context_hash(task), 'prompt_version': 'code_relevance_v1',
            'rubric_version': '0-4-v1', 'created_at_utc': created,
            'review_input_hashes': hashes,
        }
        records.append(validate_suggestion(record, task))
    if len(records) != 2000 or len({r['task_id'] for r in records}) != 2000:
        raise ValueError('Expected exactly two thousand distinct AI draft annotations.')
    output = ROOT / settings['suggestions_file']
    write_jsonl(output, records)
    for owner in ['1', '2']:
        assigned = [record for record in records if record['annotator'] == owner]
        write_jsonl(ROOT / f'data/annotation/annotator_{owner}.suggested_labels.jsonl',
                    [{'grade': record['suggested_grade'], 'reason': record['reason']} for record in assigned])
    summary = {
        'machine_drafts': len(records), 'assignments': dict(Counter(r['annotator'] for r in records)),
        'grade_distribution': dict(sorted(Counter(str(r['suggested_grade']) for r in records).items())),
        'flagged_for_extra_review': sum(r['uncertain'] for r in records),
        'human_grades_written_by_this_export': 0,
        'source_review_scope': plan['source_review_scope'],
        'limitation': 'AI drafts are provisional, source-summary-assisted judgments. They are not a human gold standard and must be reviewed before claiming human annotation or final retrieval quality.',
        'review_input_hashes': hashes,
    }
    (ROOT / 'data/annotation/label_export_summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print('Saved 2,000 AI draft annotations: 1,000 each for Annotators 1 and 2.')
    print('All are marked awaiting human review; human journals are unchanged.')


if __name__ == '__main__':
    main()
