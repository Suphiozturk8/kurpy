import json
import os
import stat
import sys

import pytest

from kurpy.storage import history, jsonstore, message_marks, secrets, snippets
from kurpy.storage.message_marks import PersistentMarkStore, migrate_legacy_config
from kurpy.system.directories import MODULES_DIR


def test_write_atomic_creates_a_private_file(tmp_path):
    path = tmp_path / 'nested' / 'data.json'
    jsonstore.save_json(path, {'a': 'ğ'})
    assert json.loads(path.read_text(encoding='utf-8')) == {'a': 'ğ'}
    assert not path.with_name('data.json.tmp').exists()
    if sys.platform != 'win32':
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


def test_load_json_keeps_a_broken_file(tmp_path):
    path = tmp_path / 'broken.json'
    path.write_text('{not json', encoding='utf-8')
    assert jsonstore.load_json(path, []) == []
    assert not path.exists()
    assert path.with_name('broken.json.broken').read_text(encoding='utf-8') == '{not json'
    assert jsonstore.load_json(tmp_path / 'missing.json', {'x': 1}) == {'x': 1}


def test_snippets_round_trip():
    snippets.write('greeting', 'print("hi")')
    assert 'greeting' in snippets.names()
    assert snippets.read('greeting') == 'print("hi")'
    assert snippets.delete('greeting')
    assert not snippets.delete('greeting')
    assert snippets.read('greeting') is None


@pytest.mark.parametrize('name', ['../modules/victim', 'a/b', '..', '', 'x.y'])
def test_snippets_reject_names_that_leave_the_folder(name):
    snippets.write('keep', 'pass')
    victim = MODULES_DIR / 'victim.py'
    victim.write_text('x = 1', encoding='utf-8')
    try:
        assert snippets.read(name) is None
        assert snippets.delete(name) is False
        with pytest.raises(ValueError):
            snippets.write(name, 'pass')
        assert victim.exists()
    finally:
        victim.unlink()
        snippets.delete('keep')


@pytest.fixture
def secret_store():
    secrets.reset_cache()
    yield secrets
    for name in secrets.names():
        secrets.delete(name)
    secrets.reset_cache()


def test_secrets_are_redacted(secret_store):
    secret_store.put('API_TOKEN', 'abcdef123456')
    secret_store.put('PIN', '123')
    assert secret_store.get('API_TOKEN') == 'abcdef123456'
    text = 'token=abcdef123456 pin=123'
    assert secret_store.redact(text) == 'token=<API_TOKEN> pin=123'
    assert secret_store.names() == ['API_TOKEN', 'PIN']
    assert secret_store.delete('PIN')
    assert not secret_store.delete('PIN')


def test_history_skips_sensitive_and_own_commands():
    history.clear()
    history.add('print(1)', True)
    history.add('secrets.set("KEY", "value")', True)
    history.add('history.run(1)', True)
    history.add('   ', True)
    history.add('1 / 0', False)
    assert history.entries() == [{'code': '1 / 0', 'ok': False}, {'code': 'print(1)', 'ok': True}]
    for index in range(history.MAX_ENTRIES + 5):
        history.add(f'x = {index}', True)
    assert len(history.entries()) == history.MAX_ENTRIES
    assert history.entries()[0]['code'] == f'x = {history.MAX_ENTRIES + 4}'
    history.clear()


def test_persistent_mark_store_keeps_the_newest_entries(tmp_path, monkeypatch):
    monkeypatch.setattr(message_marks, 'DATA_DIR', tmp_path)
    store = PersistentMarkStore('marks', limit=3)
    for message_id in range(5):
        store.put((1, message_id), f'hash{message_id}')
    store.flush()
    store.reset()
    assert len(store) == 3
    assert (1, 0) not in store
    assert store.get((1, 4)) == 'hash4'
    store.discard((1, 4))
    assert (1, 4) not in store


class _LegacyConfig:
    def __init__(self, data):
        self.data = data
        self.removed = []

    def get(self, key):
        return self.data.get(key)

    def unset(self, key):
        self.removed.append(key)
        self.data.pop(key, None)


def test_migrate_legacy_config(monkeypatch):
    content = PersistentMarkStore('legacy_hashes')
    ignored = PersistentMarkStore('legacy_ignored')
    monkeypatch.setattr(message_marks, 'content_hashes', content)
    monkeypatch.setattr(message_marks, 'ignored_messages', ignored)
    monkeypatch.setattr(message_marks, 'PERSISTENT_STORES', (content, ignored))
    legacy = _LegacyConfig(
        {
            'core.reactions_fix.messages': {'-100': {'5': 'abc', 'bad': 'x'}},
            'prevent_eval.ignored_messages': [[1, 2], ['x', 3], [4]],
        }
    )
    assert migrate_legacy_config(legacy) == 2
    assert content.get((-100, 5)) == 'abc'
    assert (1, 2) in ignored
    assert 'core.reactions_fix.messages' in legacy.removed
    assert migrate_legacy_config(_LegacyConfig({})) == 0


def test_default_data_dir_depends_on_how_kurpy_is_installed(tmp_path):
    from pathlib import Path

    from kurpy.system.directories import default_data_dir

    checkout = tmp_path / 'checkout'
    checkout.mkdir()
    (checkout / 'pyproject.toml').write_text('')
    home = Path('/home/someone')
    assert default_data_dir(checkout, 'linux', {}, home) == checkout / 'data'

    installed = tmp_path / 'site-packages'
    assert default_data_dir(installed, 'linux', {}, home) == home / '.local/share/kurpy'
    assert default_data_dir(installed, 'linux', {'XDG_DATA_HOME': '/x'}, home) == Path('/x/kurpy')
    assert default_data_dir(installed, 'darwin', {}, home) == (
        home / 'Library/Application Support/kurpy'
    )
    assert default_data_dir(installed, 'win32', {'APPDATA': 'C:/Roaming'}, home) == Path(
        'C:/Roaming/kurpy'
    )
    assert default_data_dir(installed, 'win32', {}, home) == home / 'AppData/Roaming/kurpy'


@pytest.mark.skipif(sys.platform == 'win32', reason='POSIX permissions')
def test_restrict_permissions_makes_the_folder_and_session_private(tmp_path):
    from kurpy.system.directories import restrict_permissions

    folder = tmp_path / 'data'
    folder.mkdir(mode=0o755)
    folder.chmod(0o755)
    session = folder / 'kurpy.session'
    session.write_text('x')
    session.chmod(0o644)
    other = folder / 'config.yml'
    other.write_text('x')
    other.chmod(0o644)
    restrict_permissions(folder)
    assert folder.stat().st_mode & 0o777 == 0o700
    assert session.stat().st_mode & 0o777 == 0o600
    assert other.stat().st_mode & 0o777 == 0o644
    restrict_permissions(tmp_path / 'missing')


def test_corrupt_secrets_file_is_set_aside_and_reading_still_works(secret_store):
    secrets.SECRETS_FILE.write_text('{broken', encoding='utf-8')
    secret_store.reset_cache()
    assert secret_store.names() == []
    assert secrets.SECRETS_FILE.with_name('secrets.json.broken').exists()
    secret_store.put('KEY_ONE', 'abcdef123456')
    assert secret_store.get('KEY_ONE') == 'abcdef123456'
    secrets.SECRETS_FILE.with_name('secrets.json.broken').unlink()
