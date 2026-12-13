"""
name: backup
origin: kurpy://builtin_module/backup
priority: 840
"""

import asyncio
import zipfile
from datetime import datetime

from pyrogram import errors

from kurpy import app
from kurpy.api import confirm, download_bytes, get_reply_message
from kurpy.engine import notify
from kurpy.engine.restore import MAX_RESTORE_BYTES, apply_restore, build_archive, read_archive
from kurpy.i18n import t


async def backup():
    name = f'kurpy-backup-{datetime.now():%Y%m%d-%H%M%S}.zip'
    try:
        data = await asyncio.to_thread(build_archive)
        target = await notify.send_document(data, name)
    except (OSError, errors.RPCError) as e:
        return t('backup.failed', reason=e)
    return t('backup.done', name=name, target=target)


async def restore():
    message = app.ctx.msg
    replied = await get_reply_message(message) if message else None
    if replied is None or not replied.document:
        return t('restore.reply')
    name = replied.document.file_name or ''
    if not name.endswith('.zip'):
        return t('restore.type')
    data, error = await download_bytes(replied, MAX_RESTORE_BYTES)
    if error:
        return error
    try:
        files, skipped = await asyncio.to_thread(read_archive, data)
    except (OSError, errors.RPCError) as e:
        return t('restore.failed', reason=e)
    except zipfile.BadZipFile:
        return t('restore.invalid')
    except ValueError:
        return t('restore.too_large')
    if not files:
        return t('restore.none')

    async def proceed():
        try:
            return apply_restore(files, skipped)
        except OSError as e:
            return t('restore.failed', reason=e)

    pending = confirm.guard(t('restore.confirm', count=len(files), name=name), proceed, always=True)
    return pending if pending else await proceed()


__all__ = ['backup', 'restore']
