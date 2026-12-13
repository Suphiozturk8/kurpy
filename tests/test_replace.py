from types import SimpleNamespace

import pytest

import kurpy.api
from conftest import make_message, run
from kurpy.api import confirm
from kurpy.engine.modules import MODULES_DIR
from kurpy.engine.scheduler import scheduler
from kurpy.engine.triggers import manager
from kurpy.i18n import get_language, set_language, t
from kurpy.storage import aliases, snippets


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


@pytest.fixture(autouse=True)
def clean(client):
    yield
    confirm.take(55)
    aliases.save({})
    for name in list(kurpy.api.variables):
        if name.startswith('repl_'):
            kurpy.api.variables.pop(name, None)
    for name in list(scheduler.jobs):
        scheduler.remove(name)
    for name in list(manager.triggers):
        manager.remove(name)
    for name in list(snippets.names()):
        snippets.delete(name)
    for path in MODULES_DIR.glob('repl_*.py'):
        path.unlink()


def _say(code, reply=None):
    message = make_message(code, 55, reply_to_message=reply)
    return run(kurpy.api.kurpy_eval(code, message)).result


def test_alias_list_shows_only_the_names(evaluate):
    evaluate('await alias.add("repl_a", "print(1)")')
    evaluate('await alias.add("repl_b", "print(\'a long line that must not be listed\')")')
    text = evaluate('alias()').result
    assert 'repl_a()' in text and 'repl_b()' in text
    assert 'print' not in text and 'long line' not in text


@pytest.mark.parametrize(
    ('first', 'second', 'word'),
    [
        ('await alias.add("repl_x", "1")', 'await alias.add("repl_x", "2")', 'alias'),
        ('await every.add("repl_x", "1h", "1")', 'await every.add("repl_x", "2h", "1")', 'job'),
        ('await snippets.save("repl_x", "1")', 'await snippets.save("repl_x", "2")', 'snippet'),
        ('await on.mention("repl_x", "1")', 'await on.mention("repl_x", "2")', 'trigger'),
        (
            'await modules.add("repl_x", "repl_v = 1")',
            'await modules.add("repl_x", "repl_v = 2")',
            'module',
        ),
    ],
)
def test_replacing_asks_first_and_yes_replaces(first, second, word, evaluate):
    assert 'Confirmation' not in str(_say(first))
    asked = _say(second)
    assert 'Confirmation required' in asked
    assert f'The {word} ' in asked and "'repl_x'" in asked and 'already exists' in asked
    assert 'yes()' in asked and 'no()' in asked
    answer = _say('yes()')
    assert 'Confirmation' not in str(answer)
    assert _stored(word) == '2'


def _stored(word):
    if word == 'alias':
        return aliases.load()['repl_x']
    if word == 'job':
        return str(int(scheduler.jobs['repl_x'].interval // 3600))
    if word == 'snippet':
        return snippets.read('repl_x')
    if word == 'trigger':
        return manager.triggers['repl_x'].code
    return (MODULES_DIR / 'repl_x.py').read_text().split('repl_v = ')[1].strip()


@pytest.mark.parametrize(
    ('first', 'second', 'word'),
    [
        ('await alias.add("repl_x", "1")', 'await alias.add("repl_x", "2")', 'alias'),
        ('await every.add("repl_x", "1h", "1")', 'await every.add("repl_x", "2h", "1")', 'job'),
        ('await snippets.save("repl_x", "1")', 'await snippets.save("repl_x", "2")', 'snippet'),
        ('await on.mention("repl_x", "1")', 'await on.mention("repl_x", "2")', 'trigger'),
    ],
)
def test_no_keeps_the_old_one(first, second, word):
    _say(first)
    assert 'Confirmation required' in _say(second)
    assert _say('no()') == t('confirm.cancelled')
    assert _stored(word) == '1'


@pytest.mark.parametrize(
    'command',
    [
        'await alias.add("repl_x", "1")',
        'await every.add("repl_x", "1h", "1")',
        'await snippets.save("repl_x", "1")',
        'await on.mention("repl_x", "1")',
    ],
)
def test_the_same_definition_is_not_asked_about(command):
    _say(command)
    assert 'Confirmation' not in str(_say(command))


def test_without_a_message_nothing_is_asked(evaluate):
    evaluate('await alias.add("repl_x", "1")')
    evaluate('await alias.add("repl_x", "2")')
    assert aliases.load()['repl_x'] == '2'


def test_turning_confirmations_off_skips_the_question(saved_config):
    from kurpy.api import config

    config.set('core.confirm_dangerous', False)
    _say('await alias.add("repl_x", "1")')
    assert 'Confirmation' not in str(_say('await alias.add("repl_x", "2")'))
    assert aliases.load()['repl_x'] == '2'


@pytest.fixture
def saved_config():
    import copy

    from kurpy.api import config
    from kurpy.system.directories import CONFIG_FILE

    backup = CONFIG_FILE.read_bytes() if CONFIG_FILE.exists() else None
    data = copy.deepcopy(config.get(None))
    yield
    config.set(None, data)
    if backup is None:
        CONFIG_FILE.unlink(missing_ok=True)
    else:
        CONFIG_FILE.write_bytes(backup)


def test_schedules_are_named_the_way_people_say_them(evaluate):
    added = evaluate('await every.add("repl_d", "daily 09:05", "1")').result
    assert added == t('every.added', name="'repl_d'", interval='daily 09:05')
    evaluate('await every.add("repl_w", "0 9 * * 1-5", "1")')
    evaluate('await every.add("repl_i", "2h", "1")')
    listing = evaluate('every()').result
    assert 'repl_d - daily 09:05 - ' in listing
    assert 'repl_w - cron 0 9 * * 1-5 - ' in listing
    assert 'repl_i - every 2 h - ' in listing
    assert 'every every' not in listing
    assert 'Interval: daily 09:05' in evaluate('every.show("repl_d")').result


class _SecretMessage(SimpleNamespace):
    async def delete(self):
        self.deleted = True


def _say_secret(code, *, fail=False):
    from pyrogram import errors

    message = _SecretMessage(
        chat=SimpleNamespace(id=55),
        message_thread_id=None,
        id=1,
        text=code,
        caption=None,
        outgoing=True,
        reply_to_message=None,
        reply_to_message_id=None,
        deleted=False,
    )
    if fail:

        async def broken():
            raise errors.RPCError('boom')

        message.delete = broken
    return message, run(kurpy.api.kurpy_eval(code, message)).result


@pytest.fixture
def secret_name():
    from kurpy.storage import secrets

    yield 'REPL_SECRET'
    secrets.delete('REPL_SECRET')
    secrets._held.clear()


def test_replacing_a_secret_asks_in_place_and_deletes_on_yes(client, secret_name):
    from kurpy.storage import secrets

    _say_secret('await secrets.set("REPL_SECRET", "value-one")')
    assert secrets.get(secret_name) == 'value-one'
    message, asked = _say_secret('await secrets.set("REPL_SECRET", "value-two")')
    assert 'Confirmation required' in asked and "'REPL_SECRET'" in asked
    assert 'value-two' not in asked
    assert not message.deleted and secrets.get(secret_name) == 'value-one'
    assert secrets.redact('shown value-two') == 'shown <REPL_SECRET>'
    assert secrets.redact_held('shown value-two') == 'shown <REPL_SECRET>'
    assert 'Confirmation' not in str(_say('yes()'))
    assert secrets.get(secret_name) == 'value-two'
    assert message.deleted


def test_a_pending_secret_is_hidden_even_in_saved_messages(client, secret_name):
    from kurpy.engine.privacy import mask_code

    _say_secret('await secrets.set("REPL_SECRET", "value-one")')
    _say_secret('await secrets.set("REPL_SECRET", "value-two")')
    saved = SimpleNamespace(chat=SimpleNamespace(id=1), outgoing=True)
    assert 'value-two' not in mask_code(saved, 'secrets.set("REPL_SECRET", "value-two")')


def test_no_keeps_the_old_secret_and_the_message(client, secret_name):
    from kurpy.storage import secrets

    _say_secret('await secrets.set("REPL_SECRET", "value-one")')
    message, _ = _say_secret('await secrets.set("REPL_SECRET", "value-two")')
    assert _say('no()') == t('confirm.cancelled')
    assert secrets.get(secret_name) == 'value-one' and not message.deleted


def test_the_same_secret_value_is_not_asked_about(client, secret_name):
    _say_secret('await secrets.set("REPL_SECRET", "value-one")')
    _, again = _say_secret('await secrets.set("REPL_SECRET", "value-one")')
    assert 'Confirmation' not in str(again)


def test_a_replaced_secret_is_saved_even_if_its_message_cannot_be_deleted(client, secret_name):
    from kurpy.storage import secrets

    _say_secret('await secrets.set("REPL_SECRET", "value-one")')
    _say_secret('await secrets.set("REPL_SECRET", "value-two")', fail=True)
    assert _say('yes()') == t('secrets.delete_failed', name='REPL_SECRET')
    assert secrets.get(secret_name) == 'value-two'


def _upload(client, name, data):
    import io

    async def download_media(message, in_memory=False):
        return io.BytesIO(data)

    client.download_media = download_media
    return SimpleNamespace(document=SimpleNamespace(file_name=name, file_size=len(data)))


def test_loading_over_an_existing_snippet_asks_first(client):
    _say('await snippets.save("repl_x", "1")')
    reply = _upload(client, 'repl_x.py', b'2')
    assert 'Confirmation required' in _say('await snippets.load()', reply)
    assert snippets.read('repl_x') == '1'
    assert 'repl_x' in _say('yes()')
    assert snippets.read('repl_x') == '2'


def test_loading_a_new_or_identical_snippet_does_not_ask(client):
    reply = _upload(client, 'repl_x.py', b'1')
    assert 'Confirmation' not in str(_say('await snippets.load()', reply))
    assert 'Confirmation' not in str(_say('await snippets.load()', reply))
    assert snippets.read('repl_x') == '1'
