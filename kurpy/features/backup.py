"""
name: backup
origin: kurpy://builtin_module/backup
priority: 840
"""

import asyncio
import io
import zipfile
from datetime import datetime

from pyrogram import errors

from kurpy import app
from kurpy.system.directories import DATA_DIR
from kurpy.i18n import t

SKIPPED_DIRS = {'workdir', 'downloads', '__pycache__'}
SKIPPED_SUFFIXES = ('.session', '.session-journal', '.log', '.log.1')
SKIPPED_NAMES = {'secrets.json', 'vars.pkl'}


def _build_archive() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(DATA_DIR.rglob('*')):
            relative = path.relative_to(DATA_DIR)
            if not path.is_file() or SKIPPED_DIRS & set(relative.parts):
                continue
            if path.name.endswith(SKIPPED_SUFFIXES) or path.name in SKIPPED_NAMES:
                continue
            archive.write(path, relative.as_posix())
    return buffer.getvalue()


async def backup():
    name = f'kurpy-backup-{datetime.now():%Y%m%d-%H%M%S}.zip'
    try:
        data = await asyncio.to_thread(_build_archive)
        await app.client.send_document('me', io.BytesIO(data), file_name=name)
    except (OSError, errors.RPCError) as e:
        return t('backup.failed', reason=e)
    return t('backup.done', name=name)


__all__ = ['backup']
