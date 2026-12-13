"""
name: update
origin: kurpy://builtin_module/update
priority: 700
"""

import asyncio
import shlex
import subprocess
import sys

import kurpy.api
from kurpy.api.utils import get_installed_version, get_running_version
from kurpy.engine import update_check
from kurpy.i18n import t
from kurpy.system.directories import REPO_ROOT
from kurpy.system.utils import run_cmd
from kurpy.system.version import __version__


def _describe(error: subprocess.CalledProcessError) -> str:
    text = t('error.command_failed', command=shlex.join(error.cmd), code=error.returncode)
    details = (error.stderr or '').strip()
    return f'{text}\n{details}' if details else text


async def update():
    if not REPO_ROOT:
        return t('update.not_git')

    old_version = get_running_version()

    try:
        await asyncio.to_thread(run_cmd, ['git', 'pull', '--ff-only'], REPO_ROOT)
        await asyncio.to_thread(
            run_cmd,
            [sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'],
            REPO_ROOT,
        )
    except FileNotFoundError:
        return t('update.git_missing')
    except subprocess.CalledProcessError as e:
        return t('update.failed', details=_describe(e))

    new_version = get_installed_version()
    if old_version == new_version:
        return t('update.up_to_date')
    return await kurpy.api.variables['restart'](t('update.done', version=new_version))


async def check():
    try:
        latest = await asyncio.to_thread(update_check.fetch_latest)
    except (OSError, ValueError) as e:
        return t('update.check_failed', reason=getattr(e, 'reason', None) or e)
    if update_check.is_newer(latest, __version__):
        return t('update.check_new', latest=latest, current=__version__)
    return t('update.check_current', current=__version__)


update.check = check

__all__ = ['update']
