"""
name: pip
origin: kurpy://builtin_module/pip
priority: 680
"""

import importlib
import re
from importlib import metadata

import kurpy.api
from kurpy.api.workspace import run_exec, workspace
from kurpy.i18n import t

VERSION_PART = r'[<>=!~]=?[A-Za-z0-9.*+!_\-]+'
SPEC_RGX = re.compile(
    r'^[A-Za-z0-9][A-Za-z0-9._\-]*'
    r'(\[[A-Za-z0-9,._\-]+\])?'
    rf'({VERSION_PART}(,{VERSION_PART})*)?$'
)
INSTALL_TIMEOUT = 600.0
LIST_TIMEOUT = 60.0
TAIL_LINES = 8


def _tail(output: str) -> str:
    return '\n'.join(output.splitlines()[-TAIL_LINES:])


async def _run(arguments: list[str], success: str) -> str:
    argv = [
        workspace.python(),
        '-m',
        'pip',
        *arguments,
    ]
    try:
        result = await run_exec(argv, INSTALL_TIMEOUT)
    except OSError as e:
        return t('pip.start_failed', reason=e)
    if result.timed_out:
        return t('pip.timeout', seconds=f'{INSTALL_TIMEOUT:g}')
    if result.code:
        return t('pip.failed', details=_tail(result.output))
    importlib.invalidate_caches()
    if workspace.venv is not None:
        success += '\n' + t('pip.venv_note', path=workspace.venv)
    return success


def _validated(packages) -> tuple[list[str], str | None]:
    names = [str(p).strip() for p in packages if str(p).strip()]
    if not names:
        return [], t('pip.usage')
    for name in names:
        if not SPEC_RGX.match(name):
            return [], t('pip.invalid', name=repr(name))
    return names, None


class PipObject:
    async def __call__(self, *packages, upgrade: bool = False):
        return await self.install(*packages, upgrade=upgrade)

    async def install(self, *packages, upgrade: bool = False):
        names, error = _validated(packages)
        if error:
            return error
        arguments = ['install', '--disable-pip-version-check', '--no-input']
        if upgrade:
            arguments.append('--upgrade')
        return await _run([*arguments, *names], t('pip.installed', names=', '.join(names)))

    async def remove(self, *packages):
        names, error = _validated(packages)
        if error:
            return error
        return await _run(
            ['uninstall', '-y', '--disable-pip-version-check', *names],
            t('pip.removed', names=', '.join(names)),
        )

    async def list(self, query: str | None = None):
        if workspace.venv is None:
            entries = sorted(
                {
                    (dist.metadata['Name'] or '', dist.version)
                    for dist in metadata.distributions()
                    if dist.metadata['Name']
                },
                key=lambda item: item[0].lower(),
            )
            lines = [f'{name}=={version}' for name, version in entries]
        else:
            try:
                result = await run_exec(
                    [workspace.python(), '-m', 'pip', 'list', '--format=freeze'], LIST_TIMEOUT
                )
            except OSError as e:
                return t('pip.start_failed', reason=e)
            if result.timed_out:
                return t('pip.timeout', seconds=f'{LIST_TIMEOUT:g}')
            if result.code:
                return t('pip.failed', details=_tail(result.output))
            lines = result.output.splitlines()
        if query:
            lines = [line for line in lines if str(query).lower() in line.lower()]
        if not lines:
            return t('pip.none')
        return t('pip.list', count=len(lines), items='\n'.join(lines))


kurpy.api.variables['pip'] = PipObject()

__all__ = []
