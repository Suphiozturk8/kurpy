import asyncio
import time
from types import SimpleNamespace

import pytest

import kurpy.api
from conftest import make_message, run
from kurpy.api import config
from kurpy.engine import reactions_fix
from kurpy.engine.autodelete import AutoDeleter, autodeleter, parse_delay, text_digest
from kurpy.i18n import get_language, help_text, set_language, t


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
def deleter():
    instance = AutoDeleter()
    yield instance
    run(instance.stop())


@pytest.fixture
def clean_help_settings():
    yield
    config.unset('core.help_auto_delete')
    config.unset('core.help_delete_after')


def _wait(seconds: float):
    run(asyncio.sleep(seconds))


def _message(chat_id=1, message_id=7, text='help()'):
    return make_message(text, chat_id, message_id)


def _help(code: str, message=None):
    return run(kurpy.api.kurpy_eval(code, message or _message(text=code)))


@pytest.fixture
def quiet_hash(monkeypatch):
    monkeypatch.setattr(reactions_fix, 'update_hash', lambda *args, **kwargs: None)


def test_message_is_deleted_after_the_delay(client, deleter):
    run(_schedule(deleter, 0.05))
    assert client.deleted == []
    _wait(0.3)
    assert client.deleted == [(1, [7])]
    assert deleter.items == []


async def _schedule(deleter, delay, digest=None):
    deleter.schedule(1, 7, delay, digest)


def test_edited_message_is_left_alone(client, deleter):
    client.stored[(1, 7)] = SimpleNamespace(text='my own text', caption=None, empty=False)
    run(_schedule(deleter, 0.05, text_digest('the help text')))
    _wait(0.3)
    assert client.deleted == []
    assert deleter.items == []


def test_unchanged_message_is_deleted(client, deleter):
    client.stored[(1, 7)] = SimpleNamespace(text='the help text', caption=None, empty=False)
    run(_schedule(deleter, 0.05, text_digest('the help text')))
    _wait(0.3)
    assert client.deleted == [(1, [7])]


def test_vanished_message_is_not_deleted_again(client, deleter):
    run(_schedule(deleter, 0.05, text_digest('x')))
    _wait(0.3)
    assert client.deleted == []
    assert deleter.items == []


def test_cancel_stops_the_deletion(client, deleter):
    run(_schedule(deleter, 0.1))
    assert deleter.cancel(1, 7) is True
    assert deleter.cancel(1, 7) is False
    _wait(0.3)
    assert client.deleted == []


def test_pending_deletions_survive_a_restart(client, deleter):
    run(_schedule(deleter, 600))
    run(deleter.stop())
    restarted = AutoDeleter()

    async def start():
        restarted.start()

    try:
        run(start())
        assert [(i.chat_id, i.message_id) for i in restarted.items] == [(1, 7)]
        assert restarted.items[0].due > time.time() + 500
    finally:
        restarted.cancel(1, 7)
        run(restarted.stop())


def test_overdue_deletion_runs_right_after_start(client):
    first = AutoDeleter()
    run(_schedule(first, 600))
    run(first.stop())
    first.items[0].due = time.time() - 10
    first._save()
    second = AutoDeleter()

    async def start():
        second.start()

    try:
        run(start())
        _wait(0.3)
        assert client.deleted == [(1, [7])]
    finally:
        run(second.stop())


@pytest.mark.parametrize(
    ('value', 'seconds'),
    [(5, 5), ('30', 30), ('30s', 30), ('2m', 120), ('1h', 3600), ('1d', 86400)],
)
def test_parse_delay_accepts_numbers_and_times(value, seconds):
    assert parse_delay(value) == seconds


@pytest.mark.parametrize('value', [0, 4, -3, True, 'abc', '2d', 86401, None, [1]])
def test_parse_delay_rejects_bad_values(value):
    with pytest.raises(ValueError):
        parse_delay(value)


def test_timer_shows_sets_and_resets(clean_help_settings):
    timer = kurpy.api.variables['help'].timer
    assert 'on' in timer() and '1 min' in timer()
    assert '2 min' in timer('2m') and config.get('core.help_delete_after') == 120
    assert 'off' in timer('off') and config.get('core.help_auto_delete') is False
    assert 'is on' in timer(True) and config.get('core.help_auto_delete') is True
    assert 'is off' in timer(False)
    assert 'Invalid value' in timer('soon')
    assert 'Invalid value' in timer(2)
    assert 'reset' in timer(reset=True)
    assert config.get('core.help_delete_after') is None
    assert config.get('core.help_auto_delete') is None


def test_setting_a_delay_does_not_change_whether_it_is_on(clean_help_settings):
    timer = kurpy.api.variables['help'].timer
    timer('off')
    assert 'off' in timer(45)
    assert config.get('core.help_auto_delete') is False


def test_help_schedules_its_own_deletion(client, quiet_hash, clean_help_settings):
    try:
        _help('help("ping")')
        (item,) = [i for i in autodeleter.items if (i.chat_id, i.message_id) == (1, 7)]
        assert 55 < item.due - time.time() <= 60
        assert item.digest == text_digest(client.edits[-1][2])
        assert 'will be deleted in 1 min' in client.edits[-1][2]
    finally:
        autodeleter.cancel(1, 7)


def test_help_keeps_the_message_when_asked_or_when_switched_off(
    client, quiet_hash, clean_help_settings
):
    try:
        _help('help("ping", delete=False)')
        assert autodeleter.items == []
        assert 'will be deleted' not in client.edits[-1][2]

        config.set('core.help_auto_delete', False)
        _help('help("ping")')
        assert autodeleter.items == []

        _help('help("ping", delete="30s")')
        (item,) = autodeleter.items
        assert 25 < item.due - time.time() <= 30
    finally:
        autodeleter.cancel(1, 7)


def test_help_uses_the_configured_delay(client, quiet_hash, clean_help_settings):
    config.set('core.help_delete_after', 300)
    try:
        _help('help()')
        (item,) = [i for i in autodeleter.items if (i.chat_id, i.message_id) == (1, 7)]
        assert 295 < item.due - time.time() <= 300
    finally:
        autodeleter.cancel(1, 7)


def test_help_with_a_bad_delay_changes_nothing(client, quiet_hash):
    result = _help('print(await help("ping", delete="soon"))')
    assert 'Invalid value' in result.output
    assert client.edits == []
    assert autodeleter.items == []


def test_settings_validate_the_delay(evaluate, clean_help_settings):
    assert 'between 5 and 86400' in evaluate('settings("core.help_delete_after", 3)').result
    assert 'must be True or False' in evaluate('settings("core.help_auto_delete", 1)').result
    assert evaluate('settings("core.help_delete_after", 120)').result == (
        'core.help_delete_after = 120'
    )
    assert config.get('core.help_delete_after') == 120


def test_help_search_finds_commands_by_a_word():
    names = [entry.name for entry in help_text.search('delete')]
    assert 'purge' in names
    assert next(entry.name for entry in help_text.search('purg')) == 'purge'
    assert help_text.search('no-such-word-anywhere') == []
    assert help_text.search('   ') == []
    html = help_text.search_html('purg', help_text.search('purg'))
    assert 'Results for: purg' in html and 'purge(count, chat)' in html


def test_help_searches_when_the_topic_is_not_a_name(client, quiet_hash):
    try:
        _help('help("purg")', _message(message_id=8, text='help("purg")'))
        assert 'purge(count, chat)' in client.edits[-1][2]
        _help('help("zzzzqqqq")', _message(message_id=9, text='help("zzzzqqqq")'))
        assert t('help.not_found_title') in client.edits[-1][2]
    finally:
        autodeleter.cancel(1, 8)
        autodeleter.cancel(1, 9)
