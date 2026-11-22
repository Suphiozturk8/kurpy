import asyncio
import os
import signal
import sys
from dataclasses import dataclass
from pathlib import Path

from kurpy.api.config import DEFAULTS, config
from kurpy.i18n import t

BIN_DIR_NAME = 'Scripts' if sys.platform == 'win32' else 'bin'
PYTHON_NAME = 'python.exe' if sys.platform == 'win32' else 'python'


def output_limit() -> int:
    return int(config.number('core.shell_max_kb') * 1024)


def shell_timeout(timeout: float | None = None) -> float:
    """Return the given time limit, or the configured one (0 means the default)."""
    return float(timeout or config.number('core.shell_timeout') or DEFAULTS['core.shell_timeout'])


class Workspace:
    def __init__(self):
        self.cwd: Path | None = None
        self.venv: Path | None = None

    def directory(self) -> Path:
        return self.cwd or Path.cwd()

    def resolve(self, path) -> Path:
        target = Path(os.path.expanduser(str(path)))
        return target if target.is_absolute() else self.directory() / target

    def _bin_dir(self) -> Path | None:
        if self.venv is None:
            return None
        return self.venv / BIN_DIR_NAME

    def python(self) -> str:
        bin_dir = self._bin_dir()
        if bin_dir is None:
            return sys.executable
        return str(bin_dir / PYTHON_NAME)

    def env(self) -> dict[str, str]:
        env = os.environ.copy()
        bin_dir = self._bin_dir()
        if bin_dir is not None:
            env['VIRTUAL_ENV'] = str(self.venv)
            env['PATH'] = str(bin_dir) + os.pathsep + env.get('PATH', '')
            env.pop('PYTHONHOME', None)
        return env

    def is_venv(self, path: Path) -> bool:
        return (path / BIN_DIR_NAME / PYTHON_NAME).exists()


workspace = Workspace()


@dataclass
class ProcResult:
    output: str
    code: int | None
    timed_out: bool = False
    truncated: bool = False

    def describe(self, timeout: float) -> str:
        """Format the result for the user: output, cut note and exit code."""
        if self.timed_out:
            return t('sh.timeout', seconds=f'{timeout:g}')
        parts = [self.output or t('sh.no_output')]
        if self.truncated:
            parts.append(t('note.output_cut', kb=output_limit() // 1024))
        if self.code:
            parts.append(t('sh.exit_code', code=self.code))
        return '\n'.join(parts)


async def terminate(proc: asyncio.subprocess.Process) -> None:
    try:
        if sys.platform == 'win32':
            proc.kill()
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    await proc.wait()


async def _collect(proc, max_bytes: int) -> tuple[bytes, bool]:
    chunks: list[bytes] = []
    total = 0
    truncated = False
    while True:
        data = await proc.stdout.read(65536)
        if not data:
            break
        if not max_bytes or total + len(data) <= max_bytes:
            chunks.append(data)
            total += len(data)
        else:
            chunks.append(data[: max_bytes - total])
            truncated = True
            await terminate(proc)
            break
    await proc.wait()
    return b''.join(chunks), truncated


async def _supervise(proc, timeout: float, max_bytes: int | None) -> ProcResult:
    if max_bytes is None:
        max_bytes = output_limit()
    try:
        raw, truncated = await asyncio.wait_for(_collect(proc, max_bytes), timeout)
    except TimeoutError:
        await terminate(proc)
        return ProcResult('', proc.returncode, timed_out=True)
    except asyncio.CancelledError:
        await terminate(proc)
        raise
    return ProcResult(
        raw.decode('utf-8', errors='replace').rstrip(),
        proc.returncode,
        truncated=truncated,
    )


async def run_shell(
    command: str,
    timeout: float,
    *,
    cwd: str | os.PathLike | None = None,
    max_bytes: int | None = None,
) -> ProcResult:
    proc = await asyncio.create_subprocess_shell(
        command,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        start_new_session=sys.platform != 'win32',
        cwd=str(cwd or workspace.directory()),
        env=workspace.env(),
    )
    return await _supervise(proc, timeout, max_bytes)


async def run_exec(
    argv: list[str],
    timeout: float,
    *,
    cwd: str | os.PathLike | None = None,
    env: dict[str, str] | None = None,
    preexec_fn=None,
    max_bytes: int | None = None,
) -> ProcResult:
    kwargs = {}
    if preexec_fn is not None and sys.platform != 'win32':
        kwargs['preexec_fn'] = preexec_fn
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        start_new_session=sys.platform != 'win32',
        cwd=str(cwd or workspace.directory()),
        env=env if env is not None else workspace.env(),
        **kwargs,
    )
    return await _supervise(proc, timeout, max_bytes)


__all__ = [
    'ProcResult',
    'Workspace',
    'output_limit',
    'run_exec',
    'run_shell',
    'shell_timeout',
    'terminate',
    'workspace',
]
