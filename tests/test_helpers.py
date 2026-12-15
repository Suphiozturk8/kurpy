import logging
from types import SimpleNamespace

import pytest
from pyrogram import errors

from conftest import make_message, run
from kurpy.api import targets
from kurpy.api.module_proxy import CallableModule
from kurpy.api.transformers import CodeTransformerStore
from kurpy.i18n import t
from kurpy.system import cleaner, flush, logs


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        (None, None),
        (True, None),
        ('', None),
        ('  ', None),
        (42, 42),
        ('-1001', -1001),
        ('@name', 'name'),
        ('https://t.me/name/', 'name'),
        ('t.me/name', 'name'),
        ('ME', 'me'),
        ('self', 'me'),
    ],
)
def test_parse_ref(value, expected):
    assert targets.parse_ref(value) == expected


def test_resolve_chat_returns_none_when_lookup_fails(client):
    assert run(targets.resolve_chat('me')).id == 'me'
    assert run(targets.resolve_chat(None)) is None

    async def broken(chat_id):
        raise errors.RPCError()

    client.get_chat = broken
    assert run(targets.resolve_chat('someone')) is None


def test_resolve_message_understands_ids_objects_and_links(client):
    asked = []

    async def get_messages(chat_id, message_id):
        asked.append((chat_id, message_id))
        return SimpleNamespace(id=message_id, empty=message_id == 404)

    client.get_messages = get_messages
    here = make_message(chat_id=5)
    assert run(targets.resolve_message(here)) is here
    assert run(targets.resolve_message(7, here)).id == 7
    assert run(targets.resolve_message(7)) is None
    assert run(targets.resolve_message('t.me/c/123/45')).id == 45
    assert run(targets.resolve_message('https://t.me/c/123/9/45?single')).id == 45
    assert run(targets.resolve_message('t.me/name/46')).id == 46
    assert run(targets.resolve_message('t.me/name/404')) is None
    assert run(targets.resolve_message('not a link')) is None
    assert asked == [(5, 7), (-100123, 45), (-100123, 45), ('name', 46), ('name', 404)]


def test_callable_module_delegates_and_hides_dunder_names():
    import math

    proxy = CallableModule(math, lambda x: x * 2)
    assert proxy(4) == 8
    assert proxy.sqrt(9) == 3
    assert 'sqrt' in dir(proxy)
    with pytest.raises(AttributeError):
        proxy.__getattr__('__wrapped__')
    with pytest.raises(TypeError):
        CallableModule(math)()
    with pytest.raises(AttributeError):
        CallableModule(None).__getattr__('anything')


def test_renaming_a_transformer_to_an_existing_name_is_rejected():
    store = CodeTransformerStore()
    first, second = (lambda c: c), (lambda c: c)
    store['a'] = first
    store['b'] = second
    with pytest.raises(ValueError) as raised:
        store[0] = ('b', first)
    assert str(raised.value) == t('error.transformer_exists', name='b')
    assert [name for name, _ in store] == ['a', 'b']
    store[0] = ('a', second)
    store[0] = ('c', first)
    assert [name for name, _ in store] == ['c', 'b']


def test_clean_pycache_removes_cache_folders(tmp_path):
    (tmp_path / 'one' / '__pycache__').mkdir(parents=True)
    (tmp_path / '__pycache__').mkdir()
    (tmp_path / 'one' / 'keep.py').write_text('x = 1')
    assert cleaner.clean_pycache(tmp_path) == 2
    assert (tmp_path / 'one' / 'keep.py').exists()
    assert cleaner.clean_pycache(tmp_path) == 0


def test_flush_runs_every_handler_even_after_a_failure(monkeypatch, caplog):
    monkeypatch.setattr(flush, '_handlers', [])
    calls = []

    def broken():
        calls.append('broken')
        raise RuntimeError

    def fine():
        calls.append('fine')

    flush.register(broken)
    flush.register(fine)
    flush.register(fine)
    flush.flush_pending()
    assert calls == ['broken', 'fine']
    assert any('flush' in record.getMessage().lower() for record in caplog.records)


def test_log_formatter_hides_sensitive_values():
    formatter = logs.RedactingFormatter(lambda: ('topsecret-hash', None, 'abc'))
    record = logging.LogRecord('x', logging.INFO, __file__, 1, 'hash=topsecret-hash abc', (), None)
    text = formatter.format(record)
    assert 'topsecret-hash' not in text
    assert logs.REDACTED in text
    assert text.endswith(f'hash={logs.REDACTED} abc')


def test_read_tail_returns_only_the_last_lines(monkeypatch, tmp_path):
    log_file = tmp_path / 'kurpy.log'
    log_file.write_text('\n'.join(f'line {n}' for n in range(1, 11)), encoding='utf-8')
    monkeypatch.setattr(logs, 'LOG_FILE', log_file)
    assert logs.read_tail(3) == 'line 8\nline 9\nline 10'
    log_file.write_bytes(b'ok\n\xff\xfe broken\n')
    assert 'broken' in logs.read_tail(5)
    log_file.unlink()
    with pytest.raises(FileNotFoundError):
        logs.read_tail(1)


def test_a_failing_builtin_module_does_not_stop_the_others(monkeypatch, caplog):
    from kurpy.engine import modules

    ran = []

    class Fake:
        def __init__(self, name, fail=False):
            self.name, self.fail = name, fail

        async def run(self):
            ran.append(self.name)
            if self.fail:
                raise RuntimeError(self.name)

    monkeypatch.setattr(modules, 'get_std_modules', lambda: [Fake('broken', True), Fake('std')])
    monkeypatch.setattr(modules, 'get_user_modules', lambda: [Fake('user')])
    run(modules.run_modules())
    assert ran == ['broken', 'std', 'user']
    assert any(
        t('log.module_run_failed', name="'broken'") in r.getMessage() for r in caplog.records
    )
