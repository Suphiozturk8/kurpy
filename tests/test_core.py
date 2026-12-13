import asyncio
import contextvars
import sys
import types
from types import SimpleNamespace

import pytest
from pyrogram import enums, errors

from conftest import make_message, run
from kurpy import app
from kurpy.api.config import config
from kurpy.engine import handlers, initial_edit, limits, message_design, rich_output
from kurpy.engine.reactions_fix import ReactionsFixResult


def _message(chat_id=5, message_id=9, **extra):
    chat = SimpleNamespace(id=chat_id, type=enums.ChatType.PRIVATE)
    fields = {'text': 'x', 'chat_id': chat_id, 'message_id': message_id, 'chat': chat, **extra}
    return make_message(**fields)


@pytest.fixture
def saved_settings():
    import copy

    from kurpy.system.directories import CONFIG_FILE

    backup = CONFIG_FILE.read_bytes() if CONFIG_FILE.exists() else None
    data = copy.deepcopy(config.get(None))
    yield
    config.set(None, data)
    if backup is None:
        CONFIG_FILE.unlink(missing_ok=True)
    else:
        CONFIG_FILE.write_bytes(backup)


def test_eval_timeout_is_off_when_zero_and_a_number_otherwise(saved_settings):
    config.set('core.eval_timeout', 0)
    assert limits.eval_timeout() is None
    config.set('core.eval_timeout', 12)
    assert limits.eval_timeout() == 12


def test_memory_use_is_measured_on_linux():
    value = limits.current_rss_mb()
    assert value is None or value > 1


def test_memory_falls_back_when_psutil_is_missing(monkeypatch):
    monkeypatch.setattr(limits, 'psutil', None)
    monkeypatch.setattr(limits.sys, 'platform', 'win32')
    assert limits.current_rss_mb() is None


async def _sleeper():
    await asyncio.sleep(30)


def test_the_watchdog_cancels_a_task_that_uses_too_much_memory(monkeypatch):
    monkeypatch.setattr(limits, 'CHECK_INTERVAL', 0.01)
    monkeypatch.setattr(limits, 'current_rss_mb', lambda: 500.0)

    async def scenario():
        task = asyncio.create_task(_sleeper())
        dog = limits.Watchdog(task, 100)
        dog.start()
        with pytest.raises(asyncio.CancelledError):
            await task
        dog.stop()
        return dog.killed

    assert run(scenario()) is True


def test_the_watchdog_leaves_small_tasks_alone_and_can_be_off(monkeypatch):
    monkeypatch.setattr(limits, 'CHECK_INTERVAL', 0.01)
    monkeypatch.setattr(limits, 'current_rss_mb', lambda: 50.0)

    async def scenario():
        task = asyncio.create_task(_sleeper())
        off = limits.Watchdog(task, 0)
        off.start()
        on = limits.Watchdog(task, 100)
        on.start()
        await asyncio.sleep(0.1)
        state = (off._runner, task.done(), on.killed)
        on.stop()
        task.cancel()
        return state

    assert run(scenario()) == (None, False, False)


@pytest.fixture
def edits(monkeypatch):
    calls = []

    async def record(message, code, output='', is_running=False):
        calls.append((message.id, code, output, is_running))

    monkeypatch.setattr(message_design, 'edit_message', record)
    yield calls
    initial_edit.pending_edits.clear()


def _initial(message, delay, *, manual=False):
    context = contextvars.copy_context()
    if manual:
        context.run(lambda: setattr(app.ctx, 'is_manual_output', True))

    async def scenario():
        await initial_edit.start_initial_edit(message, 'print(1)', delay, context)
        return context

    return scenario


def test_the_first_edit_is_immediate_without_a_delay(edits):
    run(_initial(_message(), 0)())
    assert edits == [(9, 'print(1)', '', True)]


def test_a_delayed_edit_happens_when_the_code_is_still_running(client, edits):
    message = _message()
    client.stored[(5, 9)] = message

    async def scenario():
        await _initial(message, 0.01)()
        await asyncio.sleep(0.1)

    run(scenario())
    assert edits == [(9, 'print(1)', '', True)]


def test_a_delayed_edit_is_cancelled_when_the_code_finishes_first(client, edits):
    message = _message()
    client.stored[(5, 9)] = message

    async def scenario():
        await _initial(message, 5)()
        await initial_edit.cancel_initial_edit(message)
        await initial_edit.cancel_initial_edit(message)

    run(scenario())
    assert edits == [] and initial_edit.pending_edits == {}


def test_cancelling_can_still_force_the_edit(client, edits):
    message = _message()
    client.stored[(5, 9)] = message

    async def scenario():
        await _initial(message, 5)()
        await initial_edit.cancel_initial_edit(message, ensure_edit=True)

    run(scenario())
    assert edits == [(9, 'print(1)', '', True)]


def test_a_failed_initial_edit_does_not_break_the_finishing_code(client, monkeypatch):
    message = _message()
    client.stored[(5, 9)] = message

    async def failing(message, code, output='', is_running=False):
        raise errors.MessageIdInvalid()

    monkeypatch.setattr(message_design, 'edit_message', failing)

    async def scenario():
        await _initial(message, 5)()
        await initial_edit.cancel_initial_edit(message, ensure_edit=True)

    run(scenario())
    assert initial_edit.pending_edits == {}


def test_a_failed_final_flush_keeps_the_result(monkeypatch):
    from kurpy.api.kurpy_eval import Flusher

    calls = []

    async def failing(message, code, output='', is_running=False):
        calls.append(1)
        raise errors.MessageIdInvalid()

    monkeypatch.setattr(message_design, 'edit_message', failing)
    monkeypatch.setattr(initial_edit, 'pending_edits', {})
    monkeypatch.setattr(type(app.ctx), '_output', property(lambda self: 'one'))
    flusher = Flusher('print(1)', _message())

    async def scenario():
        await flusher.flush_now()
        flusher.finish()

    run(scenario())
    assert calls == [1]


@pytest.mark.parametrize('case', ['edited', 'missing', 'empty', 'manual', 'fetch_failed'])
def test_a_delayed_edit_is_skipped_when_it_would_be_wrong(client, edits, case):
    message = _message()
    stored = _message()
    if case == 'edited':
        stored.edit_date = 123
    if case == 'empty':
        stored.empty = True
    if case != 'missing':
        client.stored[(5, 9)] = stored
    if case == 'fetch_failed':

        async def broken(chat_id, message_id):
            raise errors.RPCError('boom')

        client.get_messages = broken

    async def scenario():
        await _initial(message, 0.01, manual=case == 'manual')()
        await asyncio.sleep(0.1)

    run(scenario())
    assert edits == []


class _Recorder:
    def __init__(self):
        self.sent = []
        self.fail = set()

    async def send_photo(self, chat_id, file, **kwargs):
        if 'photo' in self.fail:
            raise errors.RPCError('no photo')
        self.sent.append(('photo', chat_id, file.name))

    async def send_document(self, chat_id, file, file_name=None, **kwargs):
        if 'document' in self.fail:
            raise errors.RPCError('no document')
        self.sent.append(('document', chat_id, file_name))


@pytest.fixture
def media(monkeypatch):
    recorder = _Recorder()
    monkeypatch.setattr(app, 'client', recorder)
    return recorder


PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 20


@pytest.mark.parametrize(
    ('data', 'extension'),
    [
        (PNG, 'png'),
        (b'\xff\xd8\xff\xe0abc', 'jpg'),
        (b'GIF89a123', 'gif'),
        (b'GIF87a123', 'gif'),
        (b'RIFF1234WEBPdata', 'webp'),
        (b'plain bytes', None),
    ],
)
def test_images_are_recognised_by_their_signature(data, extension):
    assert rich_output.image_extension(data) == extension


def test_an_image_is_sent_as_a_photo_and_falls_back_to_a_document(media):
    message = _message()
    assert run(rich_output.send_image(message, PNG)) is True
    assert media.sent == [('photo', 5, 'image.png')]
    media.fail.add('photo')
    assert run(rich_output.send_image(message, PNG, 'jpg')) is True
    assert media.sent[-1] == ('document', 5, 'image.jpg')
    media.fail.add('document')
    assert run(rich_output.send_image(message, PNG)) is False


def test_a_file_is_sent_or_reported_as_failed(media):
    message = _message()
    assert run(rich_output.send_file(message, b'data', 'a.txt')) is True
    assert media.sent == [('document', 5, 'a.txt')]
    media.fail.add('document')
    assert run(rich_output.send_file(message, b'data', 'a.txt')) is False


def test_rendering_images_reports_what_happened(media):
    message = _message()
    sent = run(rich_output.render(PNG, message))
    assert sent.sent and sent.text
    media.fail.update({'photo', 'document'})
    failed = run(rich_output.render(PNG, message))
    assert not failed.sent and failed.text


def test_rendering_plain_values(saved_settings):
    message = _message()
    assert run(rich_output.render(None, message)).text is None
    assert run(rich_output.render(42, message)).text == '42'
    assert run(rich_output.render(b'not an image', message)).text == "b'not an image'"
    short = {'a': 1}
    assert run(rich_output.render(short, message)).text == str(short)
    long = {'key': 'x' * 80, 'other': [1, 2, 3]}
    pretty = run(rich_output.render(long, message)).text
    assert pretty.startswith('{\n  "key"') and pretty.endswith('}')
    config.set('core.pretty_output', False)
    assert run(rich_output.render(long, message)).text == str(long)


class _Table:
    columns = ('a', 'b')

    def __init__(self, rows):
        self.rows = rows

    def __len__(self):
        return self.rows

    def to_string(self, max_rows=None, max_cols=None):
        return f'table of {self.rows}'

    def to_csv(self):
        return 'a,b\n1,2\n'


def _fake_module(monkeypatch, name, **attributes):
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    monkeypatch.setitem(sys.modules, name, module)


def test_small_tables_are_shown_and_big_ones_are_sent_as_csv(monkeypatch, media):
    _fake_module(monkeypatch, 'pandas', DataFrame=_Table, Series=type('Series', (), {}))
    message = _message()
    small = run(rich_output.render(_Table(3), message))
    assert small.text == 'table of 3' and not small.sent and media.sent == []
    big = run(rich_output.render(_Table(500), message))
    assert big.sent and big.text.startswith('table of 500')
    assert media.sent == [('document', 5, 'table.csv')]


def test_pictures_from_pillow_and_matplotlib_are_sent(monkeypatch, media):
    class Image:
        mode = 'CMYK'

        def convert(self, mode):
            return self

        def save(self, buffer, format):
            buffer.write(PNG)

    class Figure:
        def savefig(self, buffer, **kwargs):
            buffer.write(PNG)

    class Axes:
        figure = Figure()

    _fake_module(monkeypatch, 'PIL.Image', Image=Image)
    _fake_module(monkeypatch, 'matplotlib.figure', Figure=Figure)
    _fake_module(monkeypatch, 'matplotlib.axes', Axes=Axes)
    message = _message()
    for value in (Image(), Figure(), Axes()):
        assert run(rich_output.render(value, message)).sent
    assert [item[0] for item in media.sent] == ['photo'] * 3


def test_a_failing_renderer_falls_back_to_text(monkeypatch, media):
    class Figure:
        def savefig(self, buffer, **kwargs):
            raise RuntimeError('broken')

        def __str__(self):
            return 'figure'

    _fake_module(monkeypatch, 'matplotlib.figure', Figure=Figure)
    assert run(rich_output.render(Figure(), _message())).text == 'figure'


@pytest.fixture
def hooks(monkeypatch):
    log = SimpleNamespace(evaluated=[], edits=[], hashes=[], errors=[])

    async def apply(message, is_edit):
        return message

    async def evaluate(code, message):
        log.evaluated.append(code)

    async def edit(message, code, output=''):
        log.edits.append((code, output))

    async def send_error(message):
        log.errors.append(message.id)

    monkeypatch.setattr(handlers.exec_hooks, 'apply', apply)
    monkeypatch.setattr(handlers, 'eval_message', evaluate)
    monkeypatch.setattr(handlers.message_design, 'edit_message', edit)
    monkeypatch.setattr(handlers.message_design, 'send_error', send_error)
    monkeypatch.setattr(
        handlers.reactions_fix, 'update_hash', lambda m, in_memory: log.hashes.append(m.id)
    )
    return log


def _parsed(is_kurpy, code=None):
    return lambda message: SimpleNamespace(is_kurpy_message=is_kurpy, code=code)


def test_plain_code_is_evaluated_and_plain_text_is_remembered(monkeypatch, hooks):
    import kurpy.api

    message = _message(text='1 + 1')
    monkeypatch.setattr(kurpy.api, 'parse_kurpy_message', _parsed(False))

    async def code_yes(text):
        return SimpleNamespace(is_code=True)

    async def code_no(text):
        return SimpleNamespace(is_code=False)

    monkeypatch.setattr(handlers, 'parse_code', code_yes)
    run(handlers.handle_message(message))
    assert hooks.evaluated == ['1 + 1'] and hooks.hashes == []
    monkeypatch.setattr(handlers, 'parse_code', code_no)
    run(handlers.handle_message(message))
    assert hooks.evaluated == ['1 + 1'] and hooks.hashes == [9]


def test_an_edited_kurpy_message_is_evaluated_or_only_warned_about(monkeypatch, hooks):
    import kurpy.api

    message = _message()
    monkeypatch.setattr(kurpy.api, 'parse_kurpy_message', _parsed(True, 'print(1)'))
    run(handlers.handle_message(message))
    assert hooks.evaluated == ['print(1)']
    run(handlers.handle_message(message, only_show_warning=True))
    assert hooks.evaluated == ['print(1)'] and hooks.edits[0][0] == 'print(1)'


def test_a_message_dropped_by_the_hooks_is_ignored(monkeypatch, hooks):
    import kurpy.api

    async def drop(message, is_edit):
        return None

    monkeypatch.setattr(handlers.exec_hooks, 'apply', drop)
    monkeypatch.setattr(kurpy.api, 'parse_kurpy_message', _parsed(True, 'print(1)'))
    run(handlers.handle_message(_message()))
    assert hooks.evaluated == []


@pytest.mark.parametrize(
    ('action', 'expected'),
    [(ReactionsFixResult.IGNORE, None), (ReactionsFixResult.SHOW_WARNING, True), ('other', False)],
)
def test_edits_follow_the_reactions_fix_decision(monkeypatch, action, expected):
    seen = []

    async def handled(message, only_show_warning=False):
        seen.append(only_show_warning)

    monkeypatch.setattr(handlers, 'handle_message', handled)
    monkeypatch.setattr(handlers.reactions_fix, 'check_hash', lambda message: action)
    run(handlers.process_edited_message(_message()))
    assert seen == ([] if expected is None else [expected])


def test_channel_and_running_messages_are_not_processed_again(monkeypatch):
    seen = []

    async def handled(message, only_show_warning=False):
        seen.append(message.id)

    monkeypatch.setattr(handlers, 'handle_message', handled)
    monkeypatch.setattr(handlers.reactions_fix, 'check_hash', lambda m: ReactionsFixResult.EVALUATE)
    channel = _message()
    channel.chat.type = enums.ChatType.CHANNEL
    run(handlers.process_edited_message(channel))
    handlers.running_messages[(5, 9)] = object()
    try:
        run(handlers.process_edited_message(_message()))
    finally:
        handlers.running_messages.pop((5, 9), None)
    assert seen == []


def test_background_failures_are_reported_in_the_chat(hooks):
    async def scenario():
        async def boom():
            raise RuntimeError('boom')

        handlers._run_in_background(_message(), boom)
        await asyncio.gather(*handlers._background_tasks)

    run(scenario())
    assert hooks.errors == [9]


def test_a_failing_error_report_does_not_escape(monkeypatch, hooks):
    async def broken(message):
        raise RuntimeError('also broken')

    monkeypatch.setattr(handlers.message_design, 'send_error', broken)

    async def scenario():
        async def boom():
            raise RuntimeError('boom')

        handlers._run_in_background(_message(), boom)
        await asyncio.gather(*handlers._background_tasks)

    run(scenario())


@pytest.fixture
def dispatched(monkeypatch):
    log = SimpleNamespace(updates=[], messages=[], away=[], fail=False)

    async def dispatch_update(kind, chat, user, data, key=None):
        if log.fail:
            raise RuntimeError('trigger failed')
        log.updates.append((kind, chat, user, key))

    async def dispatch(message, kind=None):
        if log.fail:
            raise RuntimeError('trigger failed')
        log.messages.append((message.id, kind))

    async def handle(message):
        if log.fail:
            raise RuntimeError('away failed')
        log.away.append(message.id)

    monkeypatch.setattr(handlers.trigger_manager, 'dispatch_update', dispatch_update)
    monkeypatch.setattr(handlers.trigger_manager, 'dispatch', dispatch)
    monkeypatch.setattr(handlers.away, 'handle', handle)
    return log


def test_incoming_messages_reach_triggers_away_mode_and_joins(dispatched):
    newcomer = SimpleNamespace(id=77)
    message = _message(new_chat_members=[newcomer])
    run(handlers.on_incoming_message(None, message))
    assert dispatched.updates == [('joined', message.chat, newcomer, 77)]
    assert dispatched.messages == [(9, None)] and dispatched.away == [9]
    dispatched.fail = True
    run(handlers.on_incoming_message(None, message))
    nowhere = _message()
    nowhere.chat = None
    run(handlers.on_incoming_message(None, nowhere))
    assert dispatched.messages == [(9, None)]


def test_edited_incoming_messages_are_dispatched_as_edits(dispatched):
    run(handlers.on_incoming_edited(None, _message()))
    assert dispatched.messages == [(9, 'edited')]
    nowhere = _message()
    nowhere.chat = None
    run(handlers.on_incoming_edited(None, nowhere))
    dispatched.fail = True
    run(handlers.on_incoming_edited(None, _message()))
    assert dispatched.messages == [(9, 'edited')]


def test_deleted_messages_are_dispatched_when_their_chat_is_known(dispatched):
    known = _message(message_id=3)
    unknown = SimpleNamespace(id=4)
    run(handlers.on_deleted(None, [known, unknown]))
    assert dispatched.updates == [('deleted', known.chat, None, None)]
    dispatched.fail = True
    run(handlers.on_deleted(None, [known]))


def test_new_members_are_dispatched_but_changes_to_old_members_are_not(dispatched):
    chat = SimpleNamespace(id=5)
    user = SimpleNamespace(id=8)
    joined = SimpleNamespace(
        chat=chat, new_chat_member=SimpleNamespace(user=user), old_chat_member=None
    )
    run(handlers.on_member_updated(None, joined))
    assert dispatched.updates == [('joined', chat, user, 8)]
    changed = SimpleNamespace(
        chat=chat, new_chat_member=SimpleNamespace(user=user), old_chat_member=object()
    )
    left = SimpleNamespace(chat=chat, new_chat_member=None, old_chat_member=object())
    run(handlers.on_member_updated(None, changed))
    run(handlers.on_member_updated(None, left))
    assert len(dispatched.updates) == 1
    dispatched.fail = True
    run(handlers.on_member_updated(None, joined))


def test_new_and_edited_messages_are_handled_in_the_background(monkeypatch):
    seen = []

    async def handled(message, only_show_warning=False):
        seen.append(('new', message.id))

    async def edited(message):
        seen.append(('edited', message.id))

    monkeypatch.setattr(handlers, 'handle_message', handled)
    monkeypatch.setattr(handlers, 'process_edited_message', edited)

    async def scenario():
        await handlers.on_new_message(None, _message())
        await handlers.on_message_edited(None, _message(message_id=2))
        await asyncio.gather(*handlers._background_tasks)

    run(scenario())
    assert sorted(seen) == [('edited', 2), ('new', 9)]


def test_every_handler_is_registered_once(monkeypatch):
    added = []
    monkeypatch.setattr(
        app, 'client', SimpleNamespace(add_handler=lambda h, group=0: added.append((h, group)))
    )
    handlers.add_handlers()
    assert len(added) == 6
    assert sorted(group for _, group in added) == [0, 0, 1, 1, 1, 1]
