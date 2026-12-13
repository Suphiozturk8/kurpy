import copy
from types import SimpleNamespace

import pytest

from conftest import make_message, run
from kurpy.api import config
from kurpy.engine import message_design, rich_output
from kurpy.engine.eval_message import OUTPUT_FILE_THRESHOLD, eval_message
from kurpy.i18n import get_language, set_language, t
from kurpy.system.directories import CONFIG_FILE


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


@pytest.fixture
def edits(monkeypatch, client):
    recorded = []

    async def fake_edit_message(message, code, result='', traceback='', output='', **kwargs):
        if not kwargs.get('is_running'):
            recorded.append(
                SimpleNamespace(code=code, result=result, traceback=traceback, output=output)
            )
        return message

    monkeypatch.setattr(message_design, 'edit_message', fake_edit_message)
    return recorded


def _message(text='x', chat_id=900):
    return make_message(text, chat_id)


def _send(code, chat_id=900):
    run(eval_message(code, _message(code, chat_id)))


def test_result_of_an_expression(edits):
    _send('2 ** 10')
    assert [(e.code, e.result, e.traceback) for e in edits] == [('2 ** 10', '1024', '')]


def test_printed_output_and_result_are_separate(edits):
    _send('print("hi")\n40 + 2')
    assert (edits[0].output.strip(), edits[0].result) == ('hi', '42')


def test_variables_survive_between_messages(edits):
    _send('flow_value = 21')
    _send('flow_value * 2')
    assert edits[-1].result == '42'


def test_an_error_is_shown_as_a_traceback(edits):
    _send('1 / 0')
    assert 'ZeroDivisionError' in edits[0].traceback
    assert not edits[0].result


def test_a_trailing_semicolon_hides_the_result(edits):
    _send('1 + 1;')
    assert not edits[0].result


def test_long_output_is_sent_as_a_file(edits, monkeypatch):
    sent = []

    async def fake_send_file(message, data, name):
        sent.append((name, data))
        return True

    monkeypatch.setattr(rich_output, 'send_file', fake_send_file)
    _send(f'print("a" * {OUTPUT_FILE_THRESHOLD + 500})')
    assert sent[0][0] == 'output.txt' and len(sent[0][1]) > OUTPUT_FILE_THRESHOLD
    assert edits[0].output == t('note.output_sent_as_file', name='output.txt')
    assert 'aaaa' not in edits[0].output
    assert not edits[0].result


def test_when_the_file_cannot_be_sent_a_preview_is_kept(edits, monkeypatch):
    async def failing_send_file(message, data, name):
        return False

    monkeypatch.setattr(rich_output, 'send_file', failing_send_file)
    _send(f'print("a" * {OUTPUT_FILE_THRESHOLD + 500})')
    assert edits[0].output.startswith('aaaa')
    assert edits[0].output.endswith(t('note.output_truncated'))


def test_raw_tag_sends_a_plain_message(edits, client):
    _send('print("plain text")  # raw')
    assert ('message', 900, 'plain text') in [s[:3] for s in client.sent]
    assert t('note.output_raw') in edits[0].output


def test_the_time_limit_stops_the_code(edits, saved_config):
    config.set('core.eval_timeout', 0.2)
    _send('import asyncio\nawait asyncio.sleep(5)')
    assert t('error.eval_timeout', seconds='0.2') in (edits[0].traceback + edits[0].output)


def test_a_result_of_none_shows_nothing_like_the_python_prompt(edits):
    _send('flow_none = 21')
    _send('print("hi")')
    _send('flow_none;')
    assert edits[0].result == ''
    assert edits[1].result == '' and edits[1].output.strip() == 'hi'
    assert edits[2].result == ''


def test_the_title_says_done_when_there_is_nothing_to_show(captured_title):
    run(message_design.edit_message(_message('x'), 'x = 1', None, elapsed=0.1))
    run(message_design.edit_message(_message('x'), 'print(1)', '', output='1'))
    run(message_design.edit_message(_message('x'), '1 / 0', None, traceback='Boom'))
    assert captured_title[0].startswith('x = 1\n\nDone')
    assert captured_title[1].startswith('print(1)\n\nResult')
    assert captured_title[2].startswith('1 / 0\n\nError')


@pytest.fixture
def captured_title(monkeypatch):
    from kurpy.engine import reactions_fix

    texts = []

    async def fake_edit_text(message, text, entities=None):
        texts.append(text)
        return message

    monkeypatch.setattr(message_design, 'edit_text', fake_edit_text)
    monkeypatch.setattr(reactions_fix, 'update_hash', lambda *args, **kwargs: None)
    return texts


@pytest.fixture
def stored_secret(client):
    from kurpy.storage import secrets

    client.me.id = 900
    secrets.put('FLOW_KEY', 'sk-very-secret-value')
    yield
    secrets.delete('FLOW_KEY')


def test_secrets_are_masked_in_other_chats_but_not_in_saved_messages(edits, stored_secret):
    _send('print(secrets.get("FLOW_KEY"))', chat_id=901)
    _send('print("sk-very-secret-value")', chat_id=901)
    assert edits[0].output.strip() == '<FLOW_KEY>'
    assert edits[1].output.strip() == '<FLOW_KEY>'
    _send('print("sk-very-secret-value")', chat_id=900)
    assert edits[2].output.strip() == 'sk-very-secret-value'


def test_saved_messages_can_be_masked_too(edits, stored_secret, saved_config):
    config.set('core.mask_saved_messages', True)
    _send('print("sk-very-secret-value")', chat_id=900)
    assert edits[0].output.strip() == '<FLOW_KEY>'


def test_the_phone_number_follows_the_same_rule(edits, stored_secret, client):
    client.me.id = 900
    from kurpy.engine import eval_message as module

    assert module.hides_private_data(_message('x', 901)) is True
    assert module.hides_private_data(_message('x', 900)) is False


def test_a_secret_typed_into_the_code_is_hidden_in_the_message(captured_title, stored_secret):
    code = 'print("sk-very-secret-value")'
    run(message_design.edit_message(_message(code, 901), code, '', output='x'))
    run(message_design.edit_message(_message(code, 900), code, '', output='x'))
    assert 'sk-very-secret-value' not in captured_title[0]
    assert captured_title[0].startswith('print("<FLOW_KEY>")')
    assert captured_title[1].startswith(code)


def test_the_running_message_hides_the_secret_too(captured_title, stored_secret):
    code = 'x = "sk-very-secret-value"'
    run(message_design.edit_message(_message(code, 901), code, is_running=True))
    assert 'sk-very-secret-value' not in captured_title[0]
