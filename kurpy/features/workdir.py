"""
name: workdir
origin: kurpy://builtin_module/workdir
priority: 635
"""

import os
import sys
import tempfile
import venv as stdlib_venv
from pathlib import Path

import kurpy.api
from kurpy import app
from kurpy.api import config
from kurpy.api.code_tools import code_or_reply
from kurpy.api.module_proxy import CallableModule
from kurpy.api.workspace import run_exec, shell_timeout, workspace
from kurpy.i18n import t

DEFAULT_ISOLATED_MEMORY_MB = 1024
VENV_TIMEOUT = 300.0
MAX_FILE_BYTES = 64 * 1024 * 1024
KEPT_ENV = (
    'PATH',
    'LANG',
    'LC_ALL',
    'TZ',
    'SYSTEMROOT',
    'COMSPEC',
    'PATHEXT',
    'LD_LIBRARY_PATH',
    'LD_PRELOAD',
    'PREFIX',
    'ANDROID_ROOT',
    'ANDROID_DATA',
)


def cd(path=None):
    if path is None:
        return t('cd.current', path=workspace.directory())
    target = workspace.resolve(path).resolve()
    if not target.is_dir():
        return t('cd.missing', path=target)
    workspace.cwd = target
    return t('cd.changed', path=target)


def cwd():
    return str(workspace.directory())


class VenvObject(CallableModule):
    def __call__(self, path=None):
        if path is None:
            return self.status()
        return self.use(path)

    def status(self):
        if workspace.venv is None:
            return t('venv.none')
        return t('venv.active', path=workspace.venv)

    def use(self, path):
        target = workspace.resolve(path).resolve()
        if not workspace.is_venv(target):
            return t('venv.invalid', path=target)
        workspace.venv = target
        return t('venv.active', path=target)

    def off(self):
        workspace.venv = None
        return t('venv.off')

    async def new(self, path):
        target = workspace.resolve(path).resolve()
        if target.is_file() or (target.is_dir() and any(target.iterdir())):
            return t('venv.exists', path=target)
        try:
            result = await run_exec(
                [sys.executable, '-m', 'venv', str(target)],
                VENV_TIMEOUT,
                cwd=workspace.directory(),
            )
        except OSError as e:
            return t('sh.start_failed', reason=e)
        if result.code or result.timed_out:
            return t('venv.create_failed', details=result.output[-500:])
        workspace.venv = target
        return t('venv.created', path=target)


async def py(code=None, timeout=None):
    text, error = await code_or_reply(code, app.ctx.msg, 'error.code_or_reply')
    if error:
        return error
    limit = shell_timeout(timeout)
    try:
        result = await run_exec([workspace.python(), '-c', text], limit)
    except OSError as e:
        return t('sh.start_failed', reason=e)
    return result.describe(limit)


def _limits(memory_mb: float, cpu_seconds: float):
    if sys.platform == 'win32':
        return None

    def apply():
        import resource

        memory = int(memory_mb * 1024 * 1024)
        cpu = int(cpu_seconds) + 1
        android = sys.platform == 'android' or 'ANDROID_ROOT' in os.environ
        for name, value in (
            ('RLIMIT_DATA' if android else 'RLIMIT_AS', memory),
            ('RLIMIT_CPU', cpu),
            ('RLIMIT_FSIZE', MAX_FILE_BYTES),
        ):
            try:
                resource.setrlimit(getattr(resource, name), (value, value))
            except (ValueError, OSError, AttributeError):
                pass

    return apply


def _clean_env(folder: str) -> dict[str, str]:
    env = {key: os.environ[key] for key in KEPT_ENV if key in os.environ}
    env['HOME'] = folder
    env['TMPDIR'] = folder
    env['PYTHONIOENCODING'] = 'utf-8'
    return env


async def isolated(code=None, timeout=None):
    text, error = await code_or_reply(code, app.ctx.msg, 'error.code_or_reply')
    if error:
        return error
    limit = shell_timeout(timeout)
    memory_mb = config.number('core.max_memory_mb') or DEFAULT_ISOLATED_MEMORY_MB
    with tempfile.TemporaryDirectory(prefix='kurpy-isolated-') as folder:
        script = Path(folder) / 'main.py'
        script.write_text(text, encoding='utf-8')
        try:
            result = await run_exec(
                [workspace.python(), '-I', str(script)],
                limit,
                cwd=folder,
                env=_clean_env(folder),
                preexec_fn=_limits(memory_mb, limit),
            )
        except OSError as e:
            return t('sh.start_failed', reason=e)
    return result.describe(limit)


kurpy.api.variables['venv'] = VenvObject(stdlib_venv)

__all__ = ['cd', 'cwd', 'isolated', 'py']
