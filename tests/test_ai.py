import copy
import http.server
import json
import threading

import pytest

import kurpy.api
from conftest import make_message, run
from kurpy.api import config
from kurpy.engine import ai_client
from kurpy.engine.utils import last_traceback
from kurpy.i18n import get_language, set_language, t
from kurpy.storage import history
from kurpy.system.directories import CONFIG_FILE

PROVIDER = ai_client.Provider('openai', 'm', 'http://x', 100)


@pytest.fixture(autouse=True)
def english():
    previous = get_language()
    set_language('en')
    yield
    set_language(previous)


@pytest.fixture(autouse=True)
def keep_result_numbers():
    from kurpy.engine import results

    counter = results._counter
    yield
    results._counter = counter
    results.clear()


@pytest.fixture
def saved_config():
    backup = CONFIG_FILE.read_bytes() if CONFIG_FILE.exists() else None
    data = copy.deepcopy(config.get(None))
    yield
    config.set(None, data)
    if backup is None:
        CONFIG_FILE.unlink(missing_ok=True)
    else:
        CONFIG_FILE.write_bytes(backup)
    run(_reset_memory())


async def _reset_memory():
    kurpy.api.variables['ask'].reset()


class Server:
    def __init__(self, style='openai', pieces=('Hel', 'lo ', 'world')):
        self.style = style
        self.pieces = list(pieces)
        self.requests: list[dict] = []
        self.models_status = 200
        self.models_body: dict = {'data': [{'id': 'some-model'}, {'id': 'other-model'}]}
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                outer.requests.append({'path': self.path, 'headers': self.headers, 'body': body})
                self.send_response(200)
                self.end_headers()
                self.wfile.write(outer.reply(body.get('stream', False)).encode())

            def do_GET(self):
                outer.requests.append({'path': self.path, 'headers': self.headers, 'body': None})
                self.send_response(outer.models_status)
                self.end_headers()
                self.wfile.write(json.dumps(outer.models_body).encode())

            def log_message(self, *args):
                pass

        self.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f'http://127.0.0.1:{self.httpd.server_port}'

    def reply(self, stream: bool) -> str:
        text = ''.join(self.pieces)
        if self.style == 'anthropic':
            if not stream:
                return json.dumps({'content': [{'type': 'text', 'text': text}]})
            events = [{'type': 'message_start'}]
            events += [
                {'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': p}}
                for p in self.pieces
            ]
            return ''.join(f'event: x\ndata: {json.dumps(e)}\n\n' for e in events)
        if not stream:
            return json.dumps({'choices': [{'message': {'content': text}}]})
        events = [{'choices': [{'delta': {'content': p}}]} for p in self.pieces]
        return ''.join(f'data: {json.dumps(e)}\n\n' for e in events) + 'data: [DONE]\n\n'

    def close(self):
        self.httpd.shutdown()


@pytest.fixture
def server(saved_config, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key-123')
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'test-key-456')
    instance = Server()
    config.set('ai.provider', 'openai')
    config.set('ai.model', 'some-model')
    config.set('ai.base_url', instance.url)
    yield instance
    instance.close()


def test_openai_style_answer(server, evaluate):
    assert evaluate('await ask("hi")').result == 'Hello world'
    request = server.requests[0]
    assert request['path'] == '/chat/completions'
    assert request['headers']['Authorization'] == 'Bearer test-key-123'
    assert request['body']['model'] == 'some-model'
    assert [m['role'] for m in request['body']['messages']] == ['system', 'user']
    assert 'stream' not in request['body']


def test_anthropic_style_answer(server, evaluate):
    server.style = 'anthropic'
    config.set('ai.provider', 'anthropic')
    assert evaluate('await ask("hi")').result == 'Hello world'
    request = server.requests[0]
    assert request['path'] == '/v1/messages'
    assert request['headers']['x-api-key'] == 'test-key-456'
    assert request['body']['system'] and request['body']['messages'][0]['role'] == 'user'


def test_ollama_needs_no_key_and_gemini_has_its_own(server, evaluate, monkeypatch):
    config.set('ai.provider', 'ollama')
    assert evaluate('await ask("hi")').result == 'Hello world'
    assert 'Authorization' not in server.requests[0]['headers']
    config.set('ai.provider', 'gemini')
    monkeypatch.setenv('GEMINI_API_KEY', '')
    assert 'GEMINI_API_KEY' in evaluate('await ask("hi")').result
    assert ai_client.BASE_URLS['ollama'] == 'http://localhost:11434/v1'
    assert ai_client.BASE_URLS['gemini'].endswith('/v1beta/openai')


def test_other_providers_need_a_model(server, evaluate):
    config.unset('ai.model')
    assert evaluate('await ask("hi")').result == t('ai.model_needed', provider='openai')
    assert server.requests == []


@pytest.mark.parametrize('style', ['openai', 'anthropic'])
def test_streamed_answer_is_printed_while_it_arrives(server, evaluate, style):
    server.style = style
    config.set('ai.provider', style)
    config.set('ai.stream', True)
    result = evaluate('await ask("hi")')
    assert result.output == 'Hello world'
    assert result.result is None
    assert server.requests[0]['body']['stream'] is True


def test_stream_errors_are_reported(server, evaluate):
    config.set('ai.stream', True)
    server.pieces = ['not json at all']
    server.reply = lambda stream: 'data: {broken\n\n'
    assert evaluate('await ask("hi")').result == t('ai.bad_response')


def test_memory_sends_earlier_exchanges(server, evaluate):
    config.set('ai.memory', 2)
    for question in ('one', 'two', 'three'):
        evaluate(f'await ask("{question}")')
    last = [m['content'] for m in server.requests[2]['body']['messages'][1:]]
    assert last == ['one', 'Hello world', 'two', 'Hello world', 'three']
    assert evaluate('ask.reset()').result == t('ai.memory_cleared')
    evaluate('await ask("four")')
    assert len(server.requests[3]['body']['messages']) == 2


def test_memory_is_off_by_default(server, evaluate):
    evaluate('await ask("one")')
    evaluate('await ask("two")')
    assert len(server.requests[1]['body']['messages']) == 2


def test_secrets_are_not_sent_to_the_provider(server, evaluate):
    from kurpy.storage import secrets

    secrets.put('MY_TOKEN', 'super-secret-value')
    try:
        evaluate('await ask("my token is super-secret-value")')
        sent = server.requests[0]['body']['messages'][-1]['content']
        assert 'super-secret-value' not in sent and '<MY_TOKEN>' in sent
    finally:
        secrets.delete('MY_TOKEN')


@pytest.fixture
def failed_run(monkeypatch):
    monkeypatch.setattr(history, 'entries', lambda: [{'ok': False, 'code': '1/0'}])
    previous = last_traceback['full']
    last_traceback['full'] = 'ZeroDivisionError'
    yield
    last_traceback['full'] = previous


def _message():
    return make_message(chat_id=31)


def test_fix_apply_runs_the_code_only_after_confirmation(server, failed_run):
    server.pieces = ['Use this:\n```python\nprint(40 + 2)\n```']
    shown = run(kurpy.api.kurpy_eval('await fix(apply=True)', _message())).result
    assert 'Use this:' in shown and '```python' in shown
    assert 'Run the first code block of the answer above?' in shown
    assert shown.count('print(40 + 2)') == 1
    assert 'Type yes()' in shown
    assert 'stream' not in server.requests[0]['body']
    assert run(kurpy.api.kurpy_eval('yes()', _message())).result == '42'


def test_fix_apply_without_code_or_message_runs_nothing(server, failed_run, evaluate):
    server.pieces = ['No code here']
    text = run(kurpy.api.kurpy_eval('await fix(apply=True)', _message())).result
    assert t('ai.fix_no_code') in text
    assert evaluate('await fix(apply=True)').result == t('error.message_only')


def test_plain_fix_only_explains(server, failed_run, evaluate):
    server.pieces = ['The cause\n```python\nprint(1)\n```']
    assert 'The cause' in evaluate('await fix()').result


def test_extract_code():
    assert ai_client.extract_code('a\n```python\nx = 1\n```\nb') == 'x = 1'
    assert ai_client.extract_code('```\ny = 2\n```') == 'y = 2'
    assert ai_client.extract_code('no code') is None
    assert ai_client.extract_code('```python\n\n```') is None


def test_delta_reading():
    openai = {'choices': [{'delta': {'content': 'a'}}]}
    assert ai_client._delta('openai', openai) == 'a'
    assert ai_client._delta('openai', {'choices': []}) == ''
    assert ai_client._delta('openai', {'choices': [{'delta': {}}]}) == ''
    anthropic = {'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': 'b'}}
    assert ai_client._delta('anthropic', anthropic) == 'b'
    assert ai_client._delta('anthropic', {'type': 'ping'}) == ''


def test_models_lists_what_the_provider_offers_and_marks_the_current_one(server, evaluate):
    text = evaluate('await ask.models()').result
    assert 'Models of openai:' in text
    assert 'some-model (current)' in text and 'other-model' in text
    request = server.requests[0]
    assert request['path'] == '/models'
    assert request['headers']['Authorization'] == 'Bearer test-key-123'


def test_models_uses_each_providers_own_listing(server, evaluate, monkeypatch):
    server.models_body = {'data': [{'id': 'claude-x'}]}
    config.set('ai.provider', 'anthropic')
    assert 'claude-x' in evaluate('await ask.models()').result
    request = server.requests[-1]
    assert request['path'] == '/v1/models?limit=100'
    assert request['headers']['x-api-key'] == 'test-key-456'
    config.set('ai.provider', 'ollama')
    assert 'claude-x' in evaluate('await ask.models()').result
    assert 'Authorization' not in server.requests[-1]['headers']


def test_gemini_models_are_filtered_and_use_the_native_listing(server, evaluate, monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY', 'g-key')
    server.models_body = {
        'models': [
            {'name': 'models/chat-model', 'supportedGenerationMethods': ['generateContent']},
            {'name': 'models/embed-model', 'supportedGenerationMethods': ['embedContent']},
        ]
    }
    config.set('ai.provider', 'gemini')
    config.set('ai.base_url', server.url + '/openai')
    text = evaluate('await ask.models()').result
    assert 'chat-model' in text and 'embed-model' not in text and 'models/' not in text
    request = server.requests[-1]
    assert request['path'] == '/models?pageSize=200'
    assert request['headers']['x-goog-api-key'] == 'g-key'


def test_models_reports_failures_in_plain_words(server, evaluate, monkeypatch):
    server.models_status = 401
    assert 'HTTP 401' in evaluate('await ask.models()').result
    server.models_status = 200
    server.models_body = {'data': []}
    assert evaluate('await ask.models()').result == t('ai.models_none', provider='openai')
    server.models_body = {'unexpected': 1}
    assert evaluate('await ask.models()').result == t('ai.bad_response')
    monkeypatch.delenv('OPENAI_API_KEY')
    assert evaluate('await ask.models()').result == t('ai.no_key', name='OPENAI_API_KEY')


def test_fix_apply_keeps_the_code_in_the_question_when_the_answer_is_too_long(server, failed_run):
    server.pieces = ['Long explanation. ' * 200 + '\n```python\nprint(40 + 2)\n```']
    shown = run(kurpy.api.kurpy_eval('await fix(apply=True)', _message())).result
    assert 'Run the code the AI suggested?' in shown
    assert 'Run the first code block' not in shown
    assert shown.count('print(40 + 2)') == 2
    assert 'Type yes()' in shown
