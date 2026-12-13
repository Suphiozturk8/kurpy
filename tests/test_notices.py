import copy
import time

import pytest
from pyrogram import errors

from conftest import run
from kurpy.api import config
from kurpy.engine import notify, setting_links
from kurpy.engine.scheduler import Missed, scheduler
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


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        (None, None),
        ('', None),
        ('   ', None),
        ('-1001234567890', -1001234567890),
        ('@mylog', '@mylog'),
        ('mylog', 'mylog'),
        (-100123, -100123),
    ],
)
def test_log_chat_reading(saved_config, value, expected):
    config.set('core.log_chat', value)
    assert notify.log_chat() == expected


def test_notices_go_to_saved_messages_by_default(client, saved_config):
    config.unset('core.log_chat')
    target = run(notify.send_message('hello'))
    assert client.sent == [('message', 'me', 'hello')]
    assert target == t('notify.saved')


def test_notices_go_to_the_log_chat_when_one_is_set(client, saved_config):
    config.set('core.log_chat', '-1001234567890')
    target = run(notify.send_message('hello'))
    assert client.sent == [('message', -1001234567890, 'hello')]
    assert target == t('notify.log_chat', chat=-1001234567890)
    run(notify.send_document(b'zip', 'b.zip'))
    assert client.sent[-1] == ('document', -1001234567890, 'b.zip')


def test_an_unreachable_log_chat_falls_back_to_saved_messages(client, saved_config, monkeypatch):
    config.set('core.log_chat', '-1001')
    original = client.send_message

    async def picky(chat_id, text, **kwargs):
        if chat_id != 'me':
            raise errors.RPCError()
        return await original(chat_id, text, **kwargs)

    monkeypatch.setattr(client, 'send_message', picky)
    assert run(notify.send_message('hello')) == t('notify.saved')
    assert client.sent == [('message', 'me', 'hello')]


def test_the_fallback_warning_is_short_and_has_no_traceback(client, saved_config, monkeypatch):
    import logging

    config.set('core.log_chat', '-1001')
    original = client.send_message
    records = []

    class Collect(logging.Handler):
        def emit(self, record):
            records.append(record)

    async def picky(chat_id, text, **kwargs):
        if chat_id != 'me':
            raise errors.RPCError()
        return await original(chat_id, text, **kwargs)

    monkeypatch.setattr(client, 'send_message', picky)
    handler = Collect()
    logger = logging.getLogger('kurpy.engine.notify')
    logger.addHandler(handler)
    try:
        run(notify.send_message('hello'))
    finally:
        logger.removeHandler(handler)
    (record,) = records
    assert record.exc_info is None
    assert 'RPCError' in record.getMessage() and '-1001' in record.getMessage()


def test_failed_jobs_are_reported_to_the_log_chat(client, saved_config):
    config.set('core.log_chat', '@mylog')
    scheduler.add('notice-job', 600, '1 / 0')
    try:
        run(scheduler._execute(scheduler.jobs['notice-job']))
        assert [s[1] for s in client.sent] == ['@mylog']
        assert 'notice-job' in client.sent[0][2]
    finally:
        scheduler.remove('notice-job')


def test_backup_goes_where_notices_go(client, saved_config, evaluate):
    config.unset('core.log_chat')
    result = evaluate('await backup()').result
    assert result.startswith('Backup sent to your Saved Messages chat: kurpy-backup-')
    assert client.sent[-1][:2] == ('document', 'me')
    config.set('core.log_chat', '-1009')
    result = evaluate('await backup()').result
    assert result.startswith('Backup sent to the log chat -1009: ')
    assert client.sent[-1][:2] == ('document', -1009)


def test_the_log_chat_setting_is_checked(saved_config, evaluate):
    assert evaluate('settings("core.log_chat", "@mylog")').result == 'core.log_chat = @mylog'
    assert evaluate('settings("core.log_chat", -1001234)').result == 'core.log_chat = -1001234'
    assert config.get('core.log_chat') == '-1001234'
    assert 'must be empty' in evaluate('settings("core.log_chat", "no good!")').result
    assert 'must be empty' in evaluate('settings("core.log_chat", "ab")').result
    assert config.get('core.log_chat') == '-1001234'
    evaluate('settings("core.log_chat", reset=True)')
    assert notify.log_chat() is None


@pytest.fixture
def clean_jobs():
    yield
    for name in list(scheduler.jobs):
        scheduler.remove(name)
    from kurpy.api import variables

    variables.pop('missed_ran', None)


def test_missed_jobs_are_skipped_not_run(clean_jobs):
    now = time.time()
    scheduler.add('late-repeat', 600, 'missed_ran = 1')
    scheduler.add_once('late-once', now - 30, 'missed_ran = 2')
    scheduler.add('future-repeat', 600, 'missed_ran = 3')
    scheduler.add_once('future-once', now + 500, 'missed_ran = 4')
    scheduler.add('paused', 600, 'missed_ran = 5')
    scheduler.jobs['late-repeat'].next_run = now - 100
    scheduler.jobs['paused'].next_run = now - 100
    scheduler.jobs['paused'].enabled = False
    future = {n: scheduler.jobs[n].next_run for n in ('future-repeat', 'future-once')}

    missed = scheduler.skip_missed(now)

    assert {m.name for m in missed} == {'late-repeat', 'late-once'}
    repeat = next(m for m in missed if m.name == 'late-repeat')
    assert not repeat.once and repeat.due == now - 100
    assert now + 599 <= repeat.next_run <= now + 601
    assert scheduler.jobs['late-repeat'].next_run == repeat.next_run
    assert 'late-once' not in scheduler.jobs
    assert next(m for m in missed if m.name == 'late-once').once
    assert {n: scheduler.jobs[n].next_run for n in future} == future
    assert scheduler.jobs['paused'].next_run == now - 100
    from kurpy.api import variables

    assert 'missed_ran' not in variables


def test_nothing_is_skipped_when_nothing_is_late(clean_jobs):
    scheduler.add('on-time', 600, '1')
    assert scheduler.skip_missed() == []


def test_the_skipped_jobs_are_announced(client, saved_config, clean_jobs):
    config.unset('core.log_chat')
    missed = [
        Missed('daily', 1_700_000_000, False, 1_700_086_400),
        Missed('once', 1_700_000_000, True),
    ]
    run(scheduler._announce(missed))
    ((_, chat, text),) = client.sent
    assert chat == 'me'
    assert text.startswith('Kurpy was not running when these jobs were due')
    assert '- daily: was due ' in text and 'next run ' in text
    assert '- once: was due ' in text and text.endswith('cancelled')


def test_start_skips_and_announces_jobs_that_were_late(client, clean_jobs):
    now = time.time()
    scheduler.add('boot-job', 600, 'missed_ran = 9')
    scheduler.jobs['boot-job'].next_run = now - 60
    scheduler.save()

    async def boot():
        await scheduler.stop()
        scheduler.items.clear()
        scheduler.start()
        await asyncio.sleep(0.05)

    import asyncio

    try:
        run(boot())
        assert scheduler.jobs['boot-job'].next_run > now
        assert any('boot-job' in str(s[2]) for s in client.sent)
        from kurpy.api import variables

        assert 'missed_ran' not in variables
    finally:
        run(scheduler.stop())


def test_provider_links_to_the_model(saved_config):
    config.unset('ai.model')
    assert setting_links.follow_ups('ai.provider', 'openai') == ['ai.model']
    assert setting_links.follow_ups('ai.provider', 'ollama') == ['ai.model']
    assert setting_links.follow_ups('ai.provider', 'anthropic') == []
    config.set('ai.model', 'something')
    assert setting_links.follow_ups('ai.provider', 'openai') == []


def test_help_deletion_links_to_its_delay():
    assert setting_links.follow_ups('core.help_auto_delete', True) == ['core.help_delete_after']
    assert setting_links.follow_ups('core.help_auto_delete', False) == []


@pytest.mark.parametrize(
    'key', ['core.timezone', 'core.log_chat', 'ai.stream', 'ai.memory', 'core.eval_timeout']
)
def test_independent_settings_ask_nothing_more(key):
    assert setting_links.follow_ups(key, True) == []
    assert setting_links.follow_ups(key, 'x') == []


def test_the_queue_hands_out_one_question_at_a_time(saved_config):
    config.unset('ai.model')
    queue: list[str] = []
    assert setting_links.next_key(queue, 'ai.provider', 'openai') == 'ai.model'
    assert queue == []
    assert setting_links.next_key(queue, 'ai.model', 'x') is None
    queue = ['core.help_delete_after']
    assert setting_links.next_key(queue, 'core.help_auto_delete', True) == 'core.help_delete_after'
    assert queue == []
    assert setting_links.next_key([], None, None) is None
    assert setting_links.next_key(['a', 'b'], None, None) == 'a'


def test_every_linked_setting_is_a_real_setting():
    from kurpy.api.config import DEFAULTS

    for source, _, target in setting_links.LINKS:
        assert source in DEFAULTS and target in DEFAULTS
