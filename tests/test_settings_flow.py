import asyncio
import itertools
import time
from types import SimpleNamespace

import pytest
from pyrogram import errors

import kurpy.api
from conftest import run
from kurpy.api.config import config
from kurpy.engine import message_design, reactions_fix
from kurpy.i18n import get_language, set_language, t

CHAT = 77
BLOCK = 1
replies = itertools.count(100)
CURRENT = {}
TOUCHED = (
    'core.language',
    'core.eval_timeout',
    'core.shell_timeout',
    'core.help_auto_delete',
    'core.help_delete_after',
    'ai.provider',
    'ai.model',
)


@pytest.fixture(autouse=True)
def english():
    previous = get_language()
    set_language('en')
    yield
    set_language(previous)


@pytest.fixture(autouse=True)
def restore_config(client):
    saved = {key: config.get(key) for key in TOUCHED}
    yield
    for key, value in saved.items():
        if value is None:
            config.unset(key)
        else:
            config.set(key, value)


@pytest.fixture
def hook():
    return dict(iter(kurpy.api.exec_hooks))['settings_wizard']


def _cell(function, name):
    return function.__closure__[function.__code__.co_freevars.index(name)]


class Log(list):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.deleted = []
        self.failing = {}
        self.failing_delete = set()

    @property
    def screen(self):
        return self[-1]


@pytest.fixture
def edits(hook, monkeypatch):
    log = Log()

    async def fake_edit_text(message, text, entities=None):
        if message.id in log.failing:
            raise log.failing[message.id]
        log.append(text)
        log.ids.append(message.id)
        return message

    monkeypatch.setattr(message_design, 'edit_text', fake_edit_text)
    monkeypatch.setattr(reactions_fix, 'update_hash', lambda *args, **kwargs: None)
    monkeypatch.setitem(CURRENT, 'log', log)
    wizard = _cell(hook, 'wizard').cell_contents
    wizard.clear()
    yield log
    wizard.clear()


def _message(text, outgoing=True, number=None):
    number = number or next(replies)

    async def delete():
        CURRENT['log'].deleted.append(number)
        if number in CURRENT['log'].failing_delete:
            raise errors.MessageDeleteForbidden()

    return SimpleNamespace(
        chat=SimpleNamespace(id=CHAT),
        id=number,
        text=text,
        caption=None,
        entities=None,
        caption_entities=None,
        outgoing=outgoing,
        from_user=None,
        reply_to_message=None,
        reply_to_message_id=None,
        delete=delete,
    )


def _code(code, block=BLOCK):
    result = run(kurpy.api.kurpy_eval(code, _message(code, number=block))).result
    run(asyncio.sleep(0))
    run(asyncio.sleep(0))
    return result


def _reply(hook, edits, text, outgoing=True):
    before = len(edits)
    result = run(hook(_message(text, outgoing), False))
    return result, edits[before:]


def _wizard(hook):
    return _cell(hook, 'wizard').cell_contents


def _last_reply_id():
    return next(replies) - 1


def test_edit_runs_inside_the_result_block(hook, edits):
    assert _code('settings.edit()') is None
    assert edits.ids == [BLOCK]
    screen = edits.screen
    assert screen.startswith('settings.edit()\n\n' + t('title.running'))
    assert t('settings.group_general') in screen
    assert '1. core.language = ' in screen
    assert screen.count('1. core.language') == 1
    assert CHAT in _wizard(hook)


def test_the_block_stays_running_while_you_answer(hook, edits):
    _code('settings.edit()')
    _, sent = _reply(hook, edits, '7')
    assert sent[0].startswith('settings.edit()\n\n' + t('title.running'))
    assert 'core.eval_timeout' in sent[0]
    assert edits.ids == [BLOCK, BLOCK]
    assert edits.deleted == [_last_reply_id()]


def test_pick_by_number_and_by_name(hook, edits):
    _code('settings.edit()')
    _, sent = _reply(hook, edits, '2')
    assert 'core.log_level' in sent[0]
    _reply(hook, edits, 'b')
    _, sent = _reply(hook, edits, 'eval_timeout')
    assert t('settings.desc.core.eval_timeout') in sent[0]


def test_unknown_pick_keeps_the_wizard_open(hook, edits):
    _code('settings.edit()')
    result, sent = _reply(hook, edits, 'zzz')
    assert result is False
    assert 'zzz' in sent[0]
    assert _wizard(hook)[CHAT]['stage'] == 'pick'
    _, sent = _reply(hook, edits, '1')
    assert 'core.language' in sent[0]


def test_ambiguous_pick_lists_the_matches(hook, edits):
    _code('settings.edit()')
    _, sent = _reply(hook, edits, 'timeout')
    assert 'core.eval_timeout, core.shell_timeout' in sent[0]
    assert _wizard(hook)[CHAT]['stage'] == 'pick'


def test_a_change_returns_to_the_list_and_q_completes_the_block(hook, edits):
    _code('settings.edit()')
    _reply(hook, edits, 'core.eval_timeout')
    _, sent = _reply(hook, edits, '15')
    assert config.get('core.eval_timeout') == 15
    assert 'core.eval_timeout = 15' in sent[0]
    assert t('settings.group_limits') in sent[0]
    assert t('title.running') in sent[0]
    assert _wizard(hook)[CHAT]['stage'] == 'pick'
    result, sent = _reply(hook, edits, 'q')
    assert result is False
    assert sent[0].startswith('settings.edit()\n\n' + t('title.result'))
    assert 'core.eval_timeout = 15' in sent[0]
    assert t('title.running') not in sent[0]
    assert CHAT not in _wizard(hook)


def test_quitting_without_changes_says_so(hook, edits):
    _code('settings.edit()')
    _reply(hook, edits, 'q')
    assert t('settings.edit_cancelled') in edits.screen
    assert edits.screen.startswith('settings.edit()\n\n' + t('title.result'))


def test_the_summary_lists_every_change(hook, edits):
    _code('settings.edit()')
    _reply(hook, edits, 'core.eval_timeout')
    _reply(hook, edits, '15')
    _reply(hook, edits, 'core.shell_timeout')
    _reply(hook, edits, '30')
    _reply(hook, edits, 'q')
    assert 'core.eval_timeout = 15' in edits.screen
    assert 'core.shell_timeout = 30' in edits.screen
    assert config.get('core.shell_timeout') == 30


def test_back_returns_to_the_list_without_changes(hook, edits):
    _code('settings.edit()')
    _reply(hook, edits, 'core.eval_timeout')
    before = config.get('core.eval_timeout')
    _, sent = _reply(hook, edits, 'b')
    assert t('settings.group_general') in sent[0]
    assert config.get('core.eval_timeout') == before


def test_invalid_value_asks_again_and_dash_resets(hook, edits):
    _code('settings.edit()')
    _reply(hook, edits, 'core.eval_timeout')
    _, sent = _reply(hook, edits, 'abc')
    assert 'core.eval_timeout' in sent[0]
    assert _wizard(hook)[CHAT]['stage'] == 'value'
    _, sent = _reply(hook, edits, '-')
    assert t('settings.reset', name='core.eval_timeout') in sent[0]


def test_choice_prompt_lists_the_values(hook, edits):
    _code('settings.edit()')
    _, sent = _reply(hook, edits, 'ai.provider')
    assert 'anthropic, openai, gemini, ollama' in sent[0]


def test_linked_setting_is_asked_in_the_wizard(hook, edits):
    config.unset('ai.model')
    _code('settings.edit()')
    _reply(hook, edits, 'ai.provider')
    _, sent = _reply(hook, edits, 'ollama')
    assert 'ai.provider = ollama' in sent[0]
    assert 'ai.model' in sent[0]
    assert _wizard(hook)[CHAT]['stage'] == 'value'
    _, sent = _reply(hook, edits, 'llama3')
    assert 'ai.model = llama3' in sent[0]
    assert t('settings.group_ai') in sent[0]
    assert config.get('ai.model') == 'llama3'


def test_direct_call_runs_the_chain_in_the_result_block(hook, edits):
    config.unset('ai.model')
    assert _code('settings("ai.provider", "ollama")') is None
    assert edits.ids == [BLOCK]
    assert edits.screen.startswith('settings("ai.provider", "ollama")\n\n' + t('title.running'))
    assert 'ai.provider = ollama' in edits.screen
    assert 'ai.model' in edits.screen
    assert _wizard(hook)[CHAT]['direct'] is True
    result, sent = _reply(hook, edits, 'llama3')
    assert result is False
    assert sent[0].startswith('settings("ai.provider", "ollama")\n\n' + t('title.result'))
    assert 'ai.provider = ollama' in sent[0]
    assert 'ai.model = llama3' in sent[0]
    assert config.get('ai.model') == 'llama3'
    assert CHAT not in _wizard(hook)


def test_direct_call_chain_ends_after_the_last_answer(hook, edits):
    _code('settings("core.help_auto_delete", True)')
    assert 'core.help_delete_after' in edits.screen
    _reply(hook, edits, '30')
    assert 'core.help_delete_after = 30' in edits.screen
    assert t('title.result') in edits.screen
    assert CHAT not in _wizard(hook)


def test_direct_call_back_closes_with_what_was_saved(hook, edits):
    _code('settings("core.help_auto_delete", True)')
    _reply(hook, edits, 'b')
    assert t('title.result') in edits.screen
    assert 'core.help_auto_delete = True' in edits.screen
    assert CHAT not in _wizard(hook)


@pytest.mark.parametrize(
    'code',
    [
        'settings("core.eval_timeout", 5)',
        'settings("ai.provider", "anthropic")',
        'settings("core.help_auto_delete", False)',
        'settings("core.eval_timeout", -1)',
        'settings("core.eval_timeout", reset=True)',
        'settings("core.eval_timeout")',
    ],
)
def test_direct_call_without_a_linked_setting_asks_nothing(code, hook, edits):
    _code(code)
    assert CHAT not in _wizard(hook)
    assert edits == []


def test_other_messages_are_ignored(hook, edits):
    _code('settings.edit()')
    result, sent = _reply(hook, edits, '1', outgoing=False)
    assert result is None
    assert sent == []
    result, sent = _reply(hook, edits, '   ')
    assert result is None
    assert sent == []


def test_an_expired_wizard_does_not_swallow_messages(hook, edits):
    _code('settings.edit()')
    _wizard(hook)[CHAT]['expires'] = time.time() - 1
    result, sent = _reply(hook, edits, '1')
    assert result is None
    assert sent == []


def test_a_wizard_left_alone_completes_the_block(hook, edits):
    settings = kurpy.api.variables['settings']
    begin = _cell(type(settings).edit, '_begin').cell_contents
    cell = _cell(begin, 'WIZARD_TTL')
    original = cell.cell_contents
    cell.cell_contents = 0.05
    try:
        _code('settings.edit()')
        run(asyncio.sleep(0.3))
    finally:
        cell.cell_contents = original
    assert edits.screen.startswith('settings.edit()\n\n' + t('title.result'))
    assert t('settings.edit_timeout') in edits.screen
    assert CHAT not in _wizard(hook)


def test_starting_again_completes_the_previous_block(hook, edits):
    _code('settings.edit()')
    _code('settings.edit()', block=2)
    closed = [text for text, block in zip(edits, edits.ids, strict=True) if block == BLOCK]
    assert closed[-1].startswith('settings.edit()\n\n' + t('title.result'))
    assert t('settings.edit_cancelled') in closed[-1]
    assert _wizard(hook)[CHAT]['message'].id == 2


def test_a_lost_block_ends_the_wizard_quietly(hook, edits):
    _code('settings.edit()')
    edits.failing[BLOCK] = errors.MessageIdInvalid()
    result, sent = _reply(hook, edits, '7')
    assert result is False
    assert sent == []
    assert CHAT not in _wizard(hook)


def test_a_reply_that_cannot_be_deleted_does_not_stop_the_wizard(hook, edits):
    _code('settings.edit()')
    edits.failing_delete.add(next(replies) + 1)
    result, sent = _reply(hook, edits, '7')
    assert result is False
    assert 'core.eval_timeout' in sent[0]
    _reply(hook, edits, '15')
    assert config.get('core.eval_timeout') == 15


def test_screens_are_masked_like_other_results(hook, edits, monkeypatch):
    from kurpy.storage import secrets as secret_store

    secret_store.put('FLOW_TOKEN', 'swordfish')
    config.set('ai.model', 'swordfish')
    try:
        _code('settings.edit()')
        assert 'swordfish' not in edits.screen
    finally:
        secret_store.delete('FLOW_TOKEN')
