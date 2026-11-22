import http.server
import importlib.util
import threading
from types import SimpleNamespace

import pytest

import kurpy.api
from conftest import PROJECT_ROOT, run
from kurpy.api import config
from kurpy.api.workspace import ProcResult, run_shell
from kurpy.i18n import get_language, help_text, set_language, t
from kurpy.system.directories import DATA_DIR, MODULES_DIR


@pytest.fixture(autouse=True)
def english():
    previous = get_language()
    set_language('en')
    yield
    set_language(previous)


def test_every_documented_command_exists():
    namespace = {**kurpy.api.constants, **kurpy.api.variables}
    syntax_only = {'code', ';', '//', '.await', 'cancel', 'stop', 'msg', 'orig'}
    for category in help_text.categories():
        for entry in category.entries:
            if entry.name in syntax_only:
                continue
            head, _, attribute = entry.name.partition('.')
            assert head in namespace, entry.name
            assert not attribute or hasattr(namespace[head], attribute), entry.name


def test_help_topics_resolve():
    for category in help_text.categories():
        assert help_text.resolve(category.key) is not None
        for entry in category.entries:
            assert help_text.resolve(entry.name) is not None
    assert help_text.resolve('no-such-topic') is None
    assert len(help_text.overview_html()) < 4096


def test_purge_deletes_in_batches_of_100(client, evaluate):
    client.history = [SimpleNamespace(id=index, outgoing=index % 2 == 0) for index in range(400)]
    result = evaluate('await purge(150, chat=-100555)')
    assert result.result == t('purge.deleted', count=150)
    assert [len(ids) for _, ids in client.deleted] == [100, 50]
    assert all(chat == -100555 for chat, _ in client.deleted)
    assert evaluate('await purge(0, chat=1)').result == t('purge.invalid', max=200)


def test_settings_validate_values(evaluate):
    try:
        assert evaluate('settings("core.eval_timeout", 5)').result == 'core.eval_timeout = 5'
        assert config.get('core.eval_timeout') == 5
        assert 'must be a number' in evaluate('settings("core.eval_timeout", -1)').result
        assert 'tr, en' in evaluate('settings("core.language", "xx")').result
        assert evaluate('settings("core.nope", 1)').result == t(
            'settings.unknown', name='core.nope'
        )
        protected = evaluate('settings("core.api_hash", "x")').result
        assert protected == t('settings.protected', name='core.api_hash')
        evaluate('settings("core.eval_timeout", reset=True)')
        assert config.get('core.eval_timeout') is None
    finally:
        config.unset('core.eval_timeout')


def test_alias_runs_code_with_arguments(evaluate):
    assert 'greet' in evaluate('await alias.add("greet", "print(\'hi\', *args)")').result
    try:
        assert evaluate('await greet("there")').result == 'hi there'
        assert (
            t('alias.name_reserved', name="'print'")
            == evaluate('await alias.add("print", "1")').result
        )
    finally:
        evaluate('alias.remove("greet")')
    assert 'greet' not in kurpy.api.variables


def test_snippet_commands_cannot_leave_their_folder(evaluate):
    victim = MODULES_DIR / 'victim.py'
    victim.write_text('x = 1', encoding='utf-8')
    try:
        evaluate('await snippets.save("keep", "pass")')
        result = evaluate('snippets.remove("../modules/victim")').result
        assert result == t('snippets.not_found', name="'../modules/victim'")
        assert victim.exists()
        assert evaluate('modules.remove("../../config")').result.startswith('No module named')
    finally:
        victim.unlink(missing_ok=True)
        evaluate('snippets.remove("keep")')


def _load_feature(name: str):
    """Import a built-in feature file as a plain module (features need no injected names)."""
    path = PROJECT_ROOT / 'kurpy' / 'features' / f'{name}.py'
    spec = importlib.util.spec_from_file_location(f'feature_{name}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ('command', 'dangerous'),
    [
        ('rm -rf /tmp/x', True),
        ('git push origin main --force', True),
        ('mkfs.ext4 /dev/sda1', True),
        ('shutdown now', True),
        ('ls -la', False),
        ('echo removed', False),
        ('git status', False),
        ('rmdir empty', False),
    ],
)
def test_destructive_shell_commands_need_confirmation(command, dangerous):
    assert _load_feature('shell').is_dangerous(command) is dangerous


@pytest.mark.parametrize(
    ('command', 'check'),
    [
        ('echo hello', lambda r: r.output == 'hello' and r.code == 0),
        ('exit 3', lambda r: r.code == 3),
        ('sleep 5', lambda r: r.timed_out),
    ],
)
def test_run_shell(command, check):
    assert check(run(run_shell(command, 0.5 if 'sleep' in command else 10)))


def test_run_shell_truncates_long_output():
    result = run(run_shell('yes kurpy | head -c 100000', 10, max_bytes=1000))
    assert result.truncated
    assert len(result.output) <= 1000


def test_process_result_description():
    assert ProcResult('', 0).describe(5) == t('sh.no_output')
    assert ProcResult('', None, timed_out=True).describe(5) == t('sh.timeout', seconds='5')
    assert ProcResult('out', 2).describe(5) == 'out\n' + t('sh.exit_code', code=2)


def test_py_runs_code_in_a_separate_process(evaluate):
    assert evaluate('await py("print(6 * 7)")').result == '42'


class _ModuleHandler(http.server.BaseHTTPRequestHandler):
    body = b'"""\nname: ../../escaped\n"""\ninstalled_marker = 1\n'

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(self.body)

    def log_message(self, *args):
        pass


def test_remote_install_keeps_the_confirmed_name(evaluate):
    server = http.server.HTTPServer(('127.0.0.1', 0), _ModuleHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f'http://127.0.0.1:{server.server_port}/tool.py'
    try:
        result = evaluate(f'await modules.install("{url}")').result
        assert result == t('modules.installed', name="'tool'")
        assert (MODULES_DIR / 'tool.py').exists()
        assert not (DATA_DIR.parent / 'escaped.py').exists()
        assert 'name: tool' in (MODULES_DIR / 'tool.py').read_text(encoding='utf-8')
    finally:
        server.shutdown()
        (MODULES_DIR / 'tool.py').unlink(missing_ok=True)
        kurpy.api.variables.pop('installed_marker', None)


@pytest.mark.parametrize(
    'source', ['ftp://example.com/x.py', 'http://example.com/x.py', 'not a repo']
)
def test_remote_install_rejects_unsafe_sources(evaluate, source):
    result = evaluate(f'await modules.install("{source}")').result
    assert result == t('modules.install_invalid', source=repr(source))
