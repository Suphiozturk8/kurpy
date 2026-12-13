import asyncio
import copy
import time
from datetime import UTC, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from pyrogram import enums

import kurpy.api
from conftest import run
from kurpy.api import config
from kurpy.engine.away import Away
from kurpy.engine.digest import digest
from kurpy.engine.limits import current_rss_mb
from kurpy.engine.scheduler import scheduler
from kurpy.engine.triggers import Trigger, manager, match_trigger
from kurpy.engine.utils import PACKAGE_NAMES, _hint
from kurpy.engine.scheduler import format_moment
from kurpy.engine.when import PastTimeError, parse_when
from kurpy.i18n import get_language, set_language, t
from kurpy.storage import history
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


def test_history_search(evaluate):
    history.clear()
    try:
        history.add('import time\ntime.sleep(1)', True)
        history.add('print("hello")', True)
        history.add('1 / 0', False)
        text = evaluate('history.search("SLEEP")').result
        assert 'import time' in text and 'hello' not in text
        assert text.startswith("Matches for 'SLEEP':")
        assert '3. import time' in text
        assert evaluate('history.search("zzz")').result == t('history.search_none', query="'zzz'")
        assert evaluate('history.search()').result == t('history.search_usage')
        assert '(failed)' in evaluate('history.search("1 / 0")').result or '1. 1 / 0' in (
            evaluate('history.search("1 / 0")').result
        )
    finally:
        history.clear()


NOW = datetime(2026, 1, 1, 8, 0, tzinfo=UTC).timestamp()


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('10m', NOW + 600),
        ('2h', NOW + 7200),
        ('09:30', datetime(2026, 1, 1, 9, 30, tzinfo=UTC).timestamp()),
        ('07:00', datetime(2026, 1, 2, 7, 0, tzinfo=UTC).timestamp()),
        ('tomorrow 09:00', datetime(2026, 1, 2, 9, 0, tzinfo=UTC).timestamp()),
        ('YARIN 09:00', datetime(2026, 1, 2, 9, 0, tzinfo=UTC).timestamp()),
        ('today 20:15', datetime(2026, 1, 1, 20, 15, tzinfo=UTC).timestamp()),
        ('2026-12-31 18:00', datetime(2026, 12, 31, 18, 0, tzinfo=UTC).timestamp()),
    ],
)
def test_parse_when(text, expected):
    assert parse_when(text, NOW, UTC) == expected


def test_parse_when_uses_the_time_zone():
    tokyo = ZoneInfo('Asia/Tokyo')
    assert parse_when('18:00', NOW, tokyo) == NOW + 3600
    assert format_moment(NOW, tokyo) == '2026-01-01 17:00'


@pytest.mark.parametrize('text', ['soon', '', '25:00', 'tomorrow 24:61', '2026-13-40 10:00', '1'])
def test_parse_when_rejects_nonsense(text):
    with pytest.raises(ValueError):
        parse_when(text, NOW, UTC)


@pytest.mark.parametrize('text', ['today 07:00', '2025-01-01 10:00'])
def test_parse_when_reports_times_that_are_over(text):
    with pytest.raises(PastTimeError):
        parse_when(text, NOW, UTC)


def test_at_schedules_lists_and_cancels(evaluate):
    try:
        added = evaluate('await at("1h", "print(1)")').result
        assert added.startswith('One-time job at-') and 'scheduled for' in added
        name = added.split()[2]
        assert name in evaluate('at()').result
        assert name not in evaluate('every()').result
        job = scheduler.jobs[name]
        assert job.once and 3500 < job.next_run - time.time() <= 3600
        assert evaluate(f'at.cancel("{name}")').result == t('at.cancelled', name=repr(name))
        assert evaluate('at()').result == t('at.empty')
        assert evaluate(f'at.cancel("{name}")').result == t('at.not_found', name=repr(name))
    finally:
        for job in [j for j in scheduler.jobs.values() if j.once]:
            scheduler.remove(job.name)


def test_at_rejects_bad_times(evaluate):
    assert 'Invalid time' in evaluate('await at("whenever", "1")').result
    assert evaluate('await at("2020-01-01 10:00", "1")').result == t(
        'at.past', value="'2020-01-01 10:00'"
    )
    assert 'Reply to a message' in evaluate('await at("10m")').result
    assert evaluate('at.cancel("every_job")').result.startswith('No one-time job')


def test_a_one_time_job_runs_once_and_disappears():
    scheduler.add_once('at-test', time.time() - 1, 'once_ran = 41 + 1')
    job = scheduler.jobs['at-test']
    try:
        run(scheduler._execute(job))
        assert 'at-test' not in scheduler.jobs
        assert kurpy.api.variables['once_ran'] == 42
    finally:
        scheduler.remove('at-test')
        kurpy.api.variables.pop('once_ran', None)


def test_a_failing_one_time_job_is_reported_and_removed(client):
    scheduler.add_once('at-bad', time.time() - 1, '1 / 0')
    try:
        run(scheduler._execute(scheduler.jobs['at-bad']))
        assert 'at-bad' not in scheduler.jobs
        assert any('ZeroDivisionError' in str(sent[2]) for sent in client.sent)
    finally:
        scheduler.remove('at-bad')


@pytest.fixture
def clean_digest(saved_config):
    digest.items.clear()
    yield
    digest.items.clear()


def test_failures_are_collected_into_one_summary(client, clean_digest):
    config.set('core.failure_digest_hours', 1)
    scheduler.add('digest-job', 600, '1 / 0')
    job = scheduler.jobs['digest-job']
    try:
        run(scheduler._execute(job))
        run(scheduler._execute(job))
        assert client.sent == []
        assert len(digest.items) == 2
        assert run(digest.flush()) is True
        (sent,) = client.sent
        assert 'Failure summary (2)' in sent[2] and 'digest-job' in sent[2]
        assert digest.items == [] and run(digest.flush()) is False
    finally:
        scheduler.remove('digest-job')


def test_a_failed_summary_is_kept_for_the_next_try(client, clean_digest, monkeypatch):
    from kurpy.engine import notify

    async def broken(text):
        raise ConnectionError

    config.set('core.failure_digest_hours', 1)
    digest.add('a', 'boom')
    monkeypatch.setattr(notify, 'send_message', broken)
    assert run(digest.flush()) is False
    assert digest.items == ['a: boom'] and digest.since is not None


def test_digest_counts_from_the_first_failure(client, clean_digest):
    config.set('core.failure_digest_hours', 1)
    digest.add('a', 'boom')
    first = digest.since
    digest.add('b', 'boom')
    assert digest.since == first
    run(digest.tick())
    assert client.sent == []
    digest.since = time.time() - 3700
    run(digest.tick())
    assert len(client.sent) == 1 and digest.since is None


def test_a_waiting_summary_is_sent_once_the_digest_is_switched_off(client, clean_digest):
    config.set('core.failure_digest_hours', 1)
    digest.add('a', 'boom')
    config.set('core.failure_digest_hours', 0)
    run(digest.tick())
    assert len(client.sent) == 1 and 'a: boom' in client.sent[0][2]


def test_the_first_failure_does_not_send_the_summary_at_once(client, clean_digest):
    config.set('core.failure_digest_hours', 0.03)
    time.sleep(0.01)
    digest.add('first', 'boom')
    run(digest.tick())
    assert client.sent == []


def test_a_paused_job_is_still_reported_at_once(client, clean_digest):
    config.set('core.failure_digest_hours', 1)
    scheduler.add('digest-pause', 600, '1 / 0')
    job = scheduler.jobs['digest-pause']
    job.failures = 4
    try:
        run(scheduler._execute(job))
        assert not job.enabled and len(client.sent) == 1 and digest.items == []
    finally:
        scheduler.remove('digest-pause')


def test_without_a_digest_every_failure_is_sent(client, clean_digest):
    scheduler.add('digest-off', 600, '1 / 0')
    try:
        run(scheduler._execute(scheduler.jobs['digest-off']))
        assert len(client.sent) == 1 and digest.items == []
    finally:
        scheduler.remove('digest-off')


def _private(chat_id=5, **sender):
    return SimpleNamespace(
        chat=SimpleNamespace(id=chat_id, type=enums.ChatType.PRIVATE),
        from_user=SimpleNamespace(id=chat_id, is_bot=False, is_self=False, **sender),
    )


def test_away_answers_each_person_once_per_cooldown():
    away = Away()
    away.save = lambda: None
    away.turn_on('brb', None, 100.0, now=1000.0)
    message = _private()
    assert away.should_reply(message, now=1000.0)
    away.replied[5] = 1000.0
    assert not away.should_reply(message, now=1050.0)
    assert away.should_reply(message, now=1100.0)
    assert away.should_reply(_private(6), now=1050.0)


def test_away_ignores_groups_bots_and_yourself():
    away = Away()
    away.save = lambda: None
    away.turn_on('brb', None, 100.0)
    group = _private()
    group.chat.type = enums.ChatType.GROUP
    bot = _private()
    bot.from_user.is_bot = True
    me = _private()
    me.from_user.is_self = True
    nobody = _private()
    nobody.from_user = None
    assert not any(away.should_reply(m) for m in (group, bot, me, nobody))


def test_away_switches_itself_off_when_the_time_is_up():
    away = Away()
    away.save = lambda: None
    away.turn_on('brb', 60.0, 100.0, now=1000.0)
    assert away.active(now=1059.0)
    assert not away.active(now=1061.0) and not away.enabled


def test_away_sends_one_reply(client):
    away = Away()
    away.save = lambda: None
    away.turn_on('back at five', None, 3600.0)
    message = _private(9)
    assert run(away.handle(message)) is True
    assert run(away.handle(message)) is False
    assert [s[1:3] for s in client.sent] == [(9, 'back at five')]
    assert away.count == 1


def test_away_commands(evaluate):
    from kurpy.engine.away import away

    try:
        assert evaluate('away.on()').result == t('away.text_needed')
        assert 'Invalid time' in evaluate('away.on("brb", "soon")').result
        assert 'Invalid time' in evaluate('away.on("brb", "1h", "x")').result
        on = evaluate('away.on("back soon", "2h", "30m")').result
        assert on.startswith('Away mode is on until 20') and '30 min' in on
        status = evaluate('away()').result
        assert 'Away mode: on' in status and 'back soon' in status
        assert evaluate('away.off()').result == t('away.disabled')
        assert evaluate('away()').result == t('away.status_off')
        assert 'until you turn it off' in evaluate('away.on("x")').result
    finally:
        away.turn_off()


def test_status_report(evaluate):
    text = evaluate('status()').result
    for label in ('Kurpy ', 'Running for:', 'Telegram:', 'Jobs:', 'Away mode:', 'Last error:'):
        assert label in text
    assert current_rss_mb() is None or current_rss_mb() > 0


def _incoming(text='hi', user_id=5):
    return SimpleNamespace(
        id=1,
        chat=SimpleNamespace(id=1, username=None),
        from_user=SimpleNamespace(id=user_id, username='bob'),
        text=text,
        caption=None,
        mentioned=False,
    )


@pytest.fixture
def clean_triggers():
    yield
    for name in list(manager.triggers):
        manager.remove(name)
    for key in ('ev_seen', 'ev_id', 'ev_user', 'ev_ids'):
        kurpy.api.variables.pop(key, None)


def _finish(tasks):
    run(asyncio.gather(*tasks))


def test_edited_trigger_matches_edited_messages_only(clean_triggers):
    manager.add(Trigger(name='ed', kind='edited', code='ev_seen = trigger', pattern='hello'))
    manager.add(Trigger(name='plain', kind='message', code='1', pattern='hello'))
    new = run(manager.dispatch(_incoming('hello there')))
    assert len(new) == 1
    _finish(new)
    assert 'ev_seen' not in kurpy.api.variables
    tasks = run(manager.dispatch(_incoming('say hello'), 'edited'))
    assert len(tasks) == 1
    _finish(tasks)
    assert kurpy.api.variables['ev_seen'] == 'ed'
    assert run(manager.dispatch(_incoming('nothing'), 'edited')) == []


def test_edited_trigger_without_a_pattern_matches_any_edit():
    trigger = Trigger(name='ed2', kind='edited', code='1')
    assert match_trigger(trigger, _incoming('anything'))
    assert not match_trigger(Trigger(name='m', kind='message', code='1'), _incoming('x'))


def test_deleted_trigger_gets_the_message_id(clean_triggers):
    manager.add(Trigger(name='gone', kind='deleted', code='ev_id = deleted_id', chat=1))
    manager.add(Trigger(name='other', kind='deleted', code='ev_seen = 1', chat=2))
    chat = SimpleNamespace(id=1, username=None)
    tasks = run(manager.dispatch_update('deleted', chat, None, {'deleted_id': 77}))
    assert len(tasks) == 1
    _finish(tasks)
    assert kurpy.api.variables['ev_id'] == 77 and 'ev_seen' not in kurpy.api.variables


def test_joined_trigger_filters_by_user(clean_triggers):
    manager.add(Trigger(name='hi', kind='joined', code='ev_user = user.id', user='@bob'))
    chat = SimpleNamespace(id=1, username=None)
    stranger = SimpleNamespace(id=8, username='eve')
    assert run(manager.dispatch_update('joined', chat, stranger, {'user': stranger})) == []
    newcomer = SimpleNamespace(id=5, username='bob')
    tasks = run(manager.dispatch_update('joined', chat, newcomer, {'user': newcomer}))
    _finish(tasks)
    assert kurpy.api.variables['ev_user'] == 5


def test_joins_are_counted_per_member_not_per_trigger(clean_triggers):
    manager.add(Trigger(name='jk', kind='joined', code='1', cooldown=60))
    chat = SimpleNamespace(id=1, username=None)
    first = run(manager.dispatch_update('joined', chat, None, None, key=5))
    other = run(manager.dispatch_update('joined', chat, None, None, key=6))
    again = run(manager.dispatch_update('joined', chat, None, None, key=5))
    assert (len(first), len(other), len(again)) == (1, 1, 0)
    _finish(first + other)


def test_a_join_message_runs_the_trigger_for_every_new_member(clean_triggers):
    from kurpy.engine import handlers

    kurpy.api.variables['ev_ids'] = []
    manager.add(Trigger(name='jm', kind='joined', code='ev_ids.append(user.id)', cooldown=60))
    members = [SimpleNamespace(id=5, username='a'), SimpleNamespace(id=6, username='b')]
    message = SimpleNamespace(
        id=1,
        chat=SimpleNamespace(id=1, type=enums.ChatType.GROUP, username=None),
        from_user=members[0],
        new_chat_members=members,
        text=None,
        caption=None,
        mentioned=False,
        outgoing=False,
    )
    run(handlers.on_incoming_message(None, message))
    run(asyncio.sleep(0.1))
    assert sorted(kurpy.api.variables['ev_ids']) == [5, 6]
    update = SimpleNamespace(
        chat=message.chat, new_chat_member=SimpleNamespace(user=members[0]), old_chat_member=None
    )
    run(handlers.on_member_updated(None, update))
    run(asyncio.sleep(0.1))
    assert sorted(kurpy.api.variables['ev_ids']) == [5, 6]


def test_on_registers_the_event_triggers(evaluate, clean_triggers):
    assert evaluate('await on.edited("e1", "1", pattern="(")').result.startswith('Invalid')
    evaluate('await on.edited("e1", "1", pattern="hi")')
    evaluate('await on.deleted("d1", "1", chat=-100)')
    evaluate('await on.joined("j1", "1", user="@bob")')
    listing = evaluate('on()').result
    assert 'edited /hi/' in listing and 'deleted' in listing and 'joined' in listing
    assert manager.triggers['j1'].user == '@bob'


def test_module_hint_names_the_pip_package():
    assert 'opencv-python' in _hint(ModuleNotFoundError(name='cv2'))
    assert 'pillow' in _hint(ModuleNotFoundError(name='PIL.Image'))
    assert 'requests' in _hint(ModuleNotFoundError(name='requests'))
    assert _hint(ValueError('x')) == ''
    assert PACKAGE_NAMES['yaml'] == 'pyyaml'


def test_a_provider_other_than_anthropic_needs_a_model():
    from kurpy.engine.ai_client import needs_model

    assert needs_model('openai', None) and needs_model('ollama', '')
    assert not needs_model('openai', 'gpt') and not needs_model('anthropic', None)


def test_the_console_filter_hides_file_only_records():
    import logging

    from kurpy.system.logs import ConsoleFilter

    plain = logging.LogRecord('x', logging.WARNING, __file__, 1, 'm', (), None)
    quiet = logging.LogRecord('x', logging.WARNING, __file__, 1, 'm', (), None)
    quiet.file_only = True
    assert ConsoleFilter().filter(plain) is True
    assert ConsoleFilter().filter(quiet) is False


def test_dangerous_shell_commands_are_logged_to_the_file_only(evaluate):
    import logging

    records = []

    class Collect(logging.Handler):
        def emit(self, record):
            records.append(record)

    logger = logging.getLogger('kurpy://builtin_module/shell')
    handler = Collect()
    logger.addHandler(handler)
    try:
        evaluate('sh("rm -rf /nonexistent_kurpy_test_dir")')
    finally:
        logger.removeHandler(handler)
    warnings = [r for r in records if r.levelno == logging.WARNING]
    assert warnings and all(getattr(r, 'file_only', False) for r in warnings)


def test_a_short_trace_is_shown_as_text_and_a_long_one_is_sent_as_a_file(client, evaluate):
    from kurpy.engine.utils import last_traceback

    previous = last_traceback['full']
    sent = []

    from kurpy.engine import rich_output

    async def fake_send_file(message, data, name):
        sent.append((name, len(data)))
        return True

    try:
        last_traceback['full'] = 'Traceback\nValueError: short'
        original = rich_output.send_file
        rich_output.send_file = fake_send_file
        message = SimpleNamespace(
            chat=SimpleNamespace(id=70),
            id=1,
            text='x',
            caption=None,
            outgoing=True,
            reply_to_message=None,
            reply_to_message_id=None,
        )

        def say(code):
            return run(kurpy.api.kurpy_eval(code, message)).result

        assert say('trace()') == 'Traceback\nValueError: short' and sent == []
        assert say('trace(file=True)') == t('trace.sent') and sent == [('traceback.txt', 27)]
        last_traceback['full'] = 'x' * 2500
        sent.clear()
        assert say('trace()') == t('trace.sent') and len(sent) == 1
        assert say('trace(file=False)') == 'x' * 2500 and len(sent) == 1
        last_traceback['full'] = None
        assert say('trace()') == t('trace.empty')
    finally:
        rich_output.send_file = original
        last_traceback['full'] = previous


def test_the_restart_notice_leaves_no_variables_behind(client, evaluate):
    from kurpy.engine.restart_notice import notice_code

    before = set(kurpy.api.variables)
    evaluate(notice_code(1, 2, 'Done'))
    assert set(kurpy.api.variables) == before


def _mention_message(text='', mentioned=True, replies_to_me=False, entities=None):
    return SimpleNamespace(
        id=1,
        chat=SimpleNamespace(id=1, username=None),
        from_user=SimpleNamespace(id=5, username='bob'),
        text=text,
        caption=None,
        mentioned=mentioned,
        entities=entities,
        reply_to_message=SimpleNamespace(outgoing=True) if replies_to_me else None,
    )


@pytest.fixture
def me_is_ihpus(client):
    client.me.username = 'ihpus'
    client.me.id = 777


def test_a_mention_trigger_ignores_plain_replies(me_is_ihpus):
    trigger = Trigger(name='m', kind='mention', code='1')
    reply = _mention_message('tamam', replies_to_me=True)
    assert match_trigger(trigger, reply) is None
    assert match_trigger(Trigger(name='r', kind='reply', code='1'), reply)


def test_a_mention_trigger_still_matches_real_mentions(me_is_ihpus):
    trigger = Trigger(name='m', kind='mention', code='1')
    entity = SimpleNamespace(type=enums.MessageEntityType.MENTION, offset=0, length=6)
    assert match_trigger(trigger, _mention_message('@ihpus selam', entities=[entity]))
    assert match_trigger(trigger, _mention_message('selam'))
    assert not match_trigger(trigger, _mention_message('selam', mentioned=False))


def test_a_reply_that_also_mentions_you_runs_both(me_is_ihpus):
    trigger = Trigger(name='m', kind='mention', code='1')
    by_name = SimpleNamespace(type=enums.MessageEntityType.MENTION, offset=0, length=6)
    other = SimpleNamespace(type=enums.MessageEntityType.MENTION, offset=0, length=4)
    text_mention = SimpleNamespace(
        type=enums.MessageEntityType.TEXT_MENTION, offset=0, length=3, user=SimpleNamespace(id=777)
    )
    assert match_trigger(
        trigger, _mention_message('@ihpus tamam', replies_to_me=True, entities=[by_name])
    )
    assert not match_trigger(
        trigger, _mention_message('@bob tamam', replies_to_me=True, entities=[other])
    )
    assert match_trigger(
        trigger, _mention_message('ben tamam', replies_to_me=True, entities=[text_mention])
    )
