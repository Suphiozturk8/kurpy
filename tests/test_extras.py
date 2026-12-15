import copy
import http.server
import io
import json
import stat
import threading
import zipfile
from datetime import UTC, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
import yaml
from pyrogram import errors

import kurpy.api
from conftest import run
from kurpy.api import config, confirm, flood
from kurpy.engine import cron, module_search, restore
from kurpy.engine.scheduler import timezone
from kurpy.engine.triggers import Trigger, match_trigger
from kurpy.i18n import get_language, set_language, t
from kurpy.system.directories import CONFIG_FILE, DATA_DIR, MODULES_DIR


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


def _serve(handler):
    server = http.server.HTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_port}'


def _flood(seconds):
    return errors.FloodWait(value=seconds)


@pytest.fixture
def quick_flood(monkeypatch, saved_config):
    monkeypatch.setattr(flood, 'EXTRA_WAIT', 0.0)


def _flaky(failures, seconds):
    calls = []

    async def call():
        calls.append(1)
        if len(calls) <= failures:
            raise _flood(seconds)
        return 'done'

    return call, calls


def test_flood_wait_is_waited_out_and_retried(quick_flood):
    call, calls = _flaky(2, 0.01)
    assert run(flood.with_flood_wait(call)) == 'done'
    assert len(calls) == 3


def test_flood_wait_gives_up_after_three_tries(quick_flood):
    call, calls = _flaky(10, 0.01)
    with pytest.raises(errors.FloodWait):
        run(flood.with_flood_wait(call))
    assert len(calls) == 3


def test_long_flood_wait_is_not_waited_out(quick_flood):
    config.set('core.flood_max_wait', 5)
    call, calls = _flaky(1, 6)
    with pytest.raises(errors.FloodWait):
        run(flood.with_flood_wait(call))
    assert len(calls) == 1


def test_flood_wait_can_be_switched_off(quick_flood):
    config.set('core.flood_max_wait', 0)
    call, calls = _flaky(1, 0.01)
    with pytest.raises(errors.FloodWait):
        run(flood.with_flood_wait(call))
    assert len(calls) == 1


def _message(text='hi', user_id=5, username='bob', **extra):
    return SimpleNamespace(
        chat=SimpleNamespace(id=1, username=None),
        from_user=SimpleNamespace(id=user_id, username=username),
        text=text,
        caption=None,
        mentioned=True,
        **extra,
    )


@pytest.mark.parametrize(
    ('wanted', 'matches'),
    [(5, True), ('5', True), ('bob', True), ('@Bob', True), (6, False), ('@alice', False)],
)
def test_trigger_user_filter(wanted, matches):
    trigger = Trigger(name='t', kind='mention', code='1', user=wanted)
    assert bool(match_trigger(trigger, _message())) is matches


def test_trigger_user_filter_needs_a_sender():
    trigger = Trigger(name='t', kind='mention', code='1', user='bob')
    message = _message()
    message.from_user = None
    assert not match_trigger(trigger, message)


def test_trigger_media_filter():
    photo = _message(photo=object())
    plain = _message(photo=None)
    trigger = Trigger(name='t', kind='message', code='1', pattern='hi', media='photo')
    assert match_trigger(trigger, photo)
    assert not match_trigger(trigger, plain)
    odd = Trigger(name='t', kind='message', code='1', pattern='hi', media='text')
    assert not match_trigger(odd, photo)


def test_old_trigger_records_still_load():
    old = {'name': 'a', 'kind': 'mention', 'code': '1', 'cooldown': 1.0, 'enabled': True}
    trigger = Trigger(**old)
    assert trigger.user is None and trigger.media is None
    assert match_trigger(trigger, _message())


def test_on_stores_and_shows_the_filters(evaluate):
    try:
        bad = evaluate('await on.mention("filtered", "1", media="gif")').result
        assert bad.startswith('Invalid media type')
        evaluate('await on.mention("filtered", "1", user="@bob", media="Photo")')
        shown = evaluate('on.show("filtered")').result
        assert 'User: @bob' in shown and 'Media: photo' in shown
        evaluate('await on.mention("plain", "1")')
        assert 'User: anyone' in evaluate('on.show("plain")').result
    finally:
        evaluate('on.remove("filtered")')
        evaluate('on.remove("plain")')


def test_cron_uses_the_given_time_zone():
    tokyo = ZoneInfo('Asia/Tokyo')
    after = datetime(2026, 1, 1, 0, 0, tzinfo=UTC).timestamp()
    expected = datetime(2026, 1, 2, 0, 0, tzinfo=UTC).timestamp()
    assert cron.next_run('0 9 * * *', after, tokyo) == expected
    assert cron.next_run('0 9 * * *', after, ZoneInfo('UTC')) == after + 9 * 3600


def test_timezone_setting(saved_config, evaluate):
    assert timezone() is None
    assert evaluate('settings("core.timezone", "Asia/Tokyo")').result == (
        'core.timezone = Asia/Tokyo'
    )
    assert timezone() == ZoneInfo('Asia/Tokyo')
    assert 'time zone name' in evaluate('settings("core.timezone", "Mars/Base")').result
    assert config.get('core.timezone') == 'Asia/Tokyo'
    evaluate('settings("core.timezone", reset=True)')
    assert timezone() is None


def _zip(entries, links=()):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
        for name in links:
            info = zipfile.ZipInfo(name)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, '/etc/passwd')
    return buffer.getvalue()


def test_restore_reads_only_safe_files():
    data = _zip(
        {
            'config.yml': 'core: {language: en}\n',
            'modules/a.py': 'x = 1\n',
            'snippets/s.py': 'y = 2\n',
            '../evil.py': 'bad',
            '/abs.py': 'bad',
            'sub/../../up.py': 'bad',
            'C:/win.py': 'bad',
            'kurpy.session': 'bad',
            'secrets.json': '{}',
            'workdir/w.py': 'bad',
            'kurpy.log': 'bad',
        },
        links=['modules/link.py'],
    )
    files, skipped = restore.read_archive(data)
    assert sorted(path.as_posix() for path, _ in files) == [
        'config.yml',
        'modules/a.py',
        'snippets/s.py',
    ]
    assert sorted(skipped) == sorted(
        [
            '../evil.py',
            '/abs.py',
            'sub/../../up.py',
            'C:/win.py',
            'kurpy.session',
            'secrets.json',
            'workdir/w.py',
            'kurpy.log',
            'modules/link.py',
        ]
    )


def test_restore_rejects_bad_archives():
    with pytest.raises(zipfile.BadZipFile):
        restore.read_archive(b'not a zip')
    too_many = _zip({f'm/{i}.py': '' for i in range(restore.MAX_ENTRIES + 1)})
    with pytest.raises(ValueError):
        restore.read_archive(too_many)


def test_restore_writes_files_and_keeps_credentials(saved_config):
    config.set('core.api_id', 123)
    config.set('core.api_hash', 'keepme')
    data = _zip(
        {
            'config.yml': 'core:\n  language: en\n  api_id: 999\n  eval_timeout: 7\n',
            'modules/restored_mod.py': 'x = 1\n',
        }
    )
    files, skipped = restore.read_archive(data)
    try:
        text = restore.apply_restore(files, skipped)
        assert text == t('restore.done', count=2)
        assert (MODULES_DIR / 'restored_mod.py').read_text() == 'x = 1\n'
        assert config.get('core.api_id') == 123
        assert config.get('core.api_hash') == 'keepme'
        assert config.get('core.eval_timeout') == 7
        saved = yaml.safe_load(CONFIG_FILE.read_text(encoding='utf-8'))
        assert saved['core']['api_id'] == 123
    finally:
        (MODULES_DIR / 'restored_mod.py').unlink(missing_ok=True)


def test_restore_ignores_a_broken_config(saved_config):
    config.set('core.eval_timeout', 3)
    files, skipped = restore.read_archive(_zip({'config.yml': '- just\n- a list\n'}))
    text = restore.apply_restore(files, skipped)
    assert t('restore.config_invalid') in text
    assert config.get('core.eval_timeout') == 3


def test_backup_and_restore_round_trip():
    (DATA_DIR / 'secrets.json').write_text('{"A": "b"}')
    (DATA_DIR / 'x.session').write_text('s')
    (MODULES_DIR / 'roundtrip.py').write_text('z = 1\n')
    try:
        names = zipfile.ZipFile(io.BytesIO(restore.build_archive())).namelist()
        assert 'modules/roundtrip.py' in names
        assert 'secrets.json' not in names and 'x.session' not in names
    finally:
        (MODULES_DIR / 'roundtrip.py').unlink(missing_ok=True)
        (DATA_DIR / 'secrets.json').unlink(missing_ok=True)
        (DATA_DIR / 'x.session').unlink(missing_ok=True)


def test_restore_command_needs_a_backup_file(client):
    message = SimpleNamespace(
        chat=SimpleNamespace(id=2), id=1, text='restore()', caption=None, reply_to_message=None
    )
    message.reply_to_message_id = None
    result = run(kurpy.api.kurpy_eval('restore()', message))
    assert result.result == t('restore.reply')


def test_module_search_url_and_results():
    url = module_search.search_url('weather bot')
    assert 'topic%3Akurpy-module+weather+bot' in url
    assert 'topic%3Akurpy-module' in module_search.search_url(None)
    data = {
        'items': [
            {'full_name': 'a/b', 'stargazers_count': 7, 'description': 'Hi\n there'},
            {'full_name': 'c/d', 'stargazers_count': None, 'description': None},
            {'nope': 1},
        ]
    }
    assert module_search.parse_results(data) == [
        module_search.Found('a/b', 7, 'Hi there'),
        module_search.Found('c/d', 0, ''),
    ]
    with pytest.raises(ValueError):
        module_search.parse_results({'message': 'rate limited'})
    with pytest.raises(ValueError):
        module_search.parse_results([])


def test_modules_search_command(evaluate, monkeypatch):
    reply = {'items': [{'full_name': 'me/cool', 'stargazers_count': 3, 'description': 'Cool'}]}
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            body = json.dumps(reply if 'zero' not in self.path else {'items': []}).encode()
            self.send_response(200 if 'broken' not in self.path else 500)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server, base = _serve(Handler)
    monkeypatch.setattr(module_search, 'API_URL', base + '/search')
    try:
        text = evaluate('await modules.search("cool")').result
        assert '1. me/cool (3 stars) - Cool' in text
        assert 'modules.install("owner/repo")' in text
        assert 'q=topic%3Akurpy-module+cool' in seen[0]
        assert evaluate('await modules.search("zero")').result == t('modules.search_empty')
        assert 'Could not search' in evaluate('await modules.search("broken")').result
    finally:
        server.shutdown()


def test_module_update_shows_what_changes(evaluate):
    state = {'body': b'"""\nname: difftool\n"""\nvalue = 1\n'}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(state['body'])

        def log_message(self, *args):
            pass

    server, base = _serve(Handler)
    message = SimpleNamespace(
        chat=SimpleNamespace(id=77), id=3, text='x', caption=None, reply_to_message=None
    )
    message.reply_to_message_id = None
    try:
        evaluate(f'await modules.install("{base}/difftool.py")')
        state['body'] = b'"""\nname: difftool\n"""\nvalue = 2\nextra = 3\n'
        result = run(kurpy.api.kurpy_eval('await modules.update()', message)).result
        assert 'Confirmation required' in result
        assert '# difftool' in result and '-value = 1' in result and '+value = 2' in result
        assert '+extra = 3' in result
        confirm.take(77)
    finally:
        server.shutdown()
        (MODULES_DIR / 'difftool.py').unlink(missing_ok=True)
        for name in ('value', 'extra'):
            kurpy.api.variables.pop(name, None)


def test_update_check_compares_versions():
    from kurpy.engine import update_check

    assert update_check.parse_version("__version__ = '1.4.2'\n") == '1.4.2'
    with pytest.raises(ValueError):
        update_check.parse_version('<html>not found</html>')
    with pytest.raises(ValueError):
        update_check.parse_version("__version__ = '1.2.0-beta'")
    assert update_check.is_newer('1.10.0', '1.9.3')
    assert update_check.is_newer('1.2.1', '1.2')
    assert not update_check.is_newer('1.2.0', '1.2.0')
    assert not update_check.is_newer('1.2.0', '1.2')
    assert not update_check.is_newer('1.1.9', '1.2.0')


def test_update_check_command(evaluate, monkeypatch):
    from kurpy.engine import update_check
    from kurpy.system.version import __version__

    state = {'body': b"__version__ = '99.0.0'\n", 'status': 200}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(state['status'])
            self.end_headers()
            self.wfile.write(state['body'])

        def log_message(self, *args):
            pass

    server, base = _serve(Handler)
    monkeypatch.setattr(update_check, 'VERSION_URL', base + '/version.py')
    try:
        assert evaluate('await update.check()').result == t(
            'update.check_new', latest='99.0.0', current=__version__
        )
        state['body'] = f"__version__ = '{__version__}'\n".encode()
        assert evaluate('await update.check()').result == t(
            'update.check_current', current=__version__
        )
        state['body'] = b'garbage'
        assert 'Could not check for updates' in evaluate('await update.check()').result
        state['status'] = 404
        assert 'Could not check for updates' in evaluate('await update.check()').result
    finally:
        server.shutdown()


def test_star_import_of_an_empty_module_is_allowed(evaluate, monkeypatch):
    import sys
    import types

    module = types.ModuleType('kurpy_empty_star')
    module.__all__ = []
    monkeypatch.setitem(sys.modules, 'kurpy_empty_star', module)
    assert evaluate('from kurpy_empty_star import *\n5').result == 5


def test_format_size_and_last_run():
    from kurpy.engine.scheduler import format_last_run
    from kurpy.engine.utils import format_size

    assert format_size(512) == '512 B'
    assert format_size(1536) == '1.5 KB'
    assert format_size(5 * 1024**2) == '5.0 MB'
    assert format_last_run(None) == t('common.none')
    assert len(format_last_run(0.5 + 86400)) == len('2000-01-01 00:00:00')


def test_adding_a_transformer_twice_keeps_one_entry():
    from kurpy.api.transformers import CodeTransformerStore

    store = CodeTransformerStore()
    store.add('x', lambda code: code)
    store.add('x', lambda code: code)
    assert len(store) == 1


def test_download_bytes_checks_size_and_download_errors(client):
    def reply(size):
        return SimpleNamespace(document=SimpleNamespace(file_size=size))

    async def good(message, in_memory=False):
        return io.BytesIO(b'abc')

    async def bad(message, in_memory=False):
        raise errors.RPCError()

    client.download_media = good
    assert run(kurpy.api.download_bytes(reply(3), 10)) == (b'abc', None)
    assert run(kurpy.api.download_bytes(reply(30), 10)) == (None, t('common.file_too_large'))
    assert run(kurpy.api.download_bytes(reply(30))) == (b'abc', None)
    client.download_media = bad
    assert run(kurpy.api.download_bytes(reply(3), 10)) == (None, t('common.download_failed'))

    async def nothing(message, in_memory=False):
        return None

    client.download_media = nothing
    assert run(kurpy.api.download_bytes(reply(3), 10)) == (None, t('common.download_failed'))
    client.download_media = good
    photo = SimpleNamespace(document=None)
    assert run(kurpy.api.download_bytes(photo, 10)) == (b'abc', None)
