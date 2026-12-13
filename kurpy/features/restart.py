"""
name: restart
origin: kurpy://builtin_module/restart
priority: 500
"""

import os
import sys

from kurpy import app
from kurpy.api import cancel_initial_edit
from kurpy.engine.modules import Module
from kurpy.engine.restart_notice import notice_code
from kurpy.i18n import t
from kurpy.system.cleaner import clean_pycache
from kurpy.system.directories import PROJECT_ROOT
from kurpy.system.flush import flush_pending
from kurpy.system.utils import FILENAME_PREFIX


def _save_restart_notice(chat_id: int, message_id: int, text: str) -> None:
    Module(
        name='__restart_message',
        once=True,
        code=notice_code(chat_id, message_id, text),
        origin=f'{FILENAME_PREFIX}restart_message',
        priority=0,
    ).save()


async def restart(msg: str | None = None):
    message = app.ctx.msg
    if message is not None:
        _save_restart_notice(message.chat.id, message.id, str(msg or t('restart.done')))
        await cancel_initial_edit(message, ensure_edit=True)
    flush_pending()
    clean_pycache()
    os.chdir(PROJECT_ROOT)
    os.execv(sys.executable, [sys.executable, *sys.orig_argv[1:]])


__all__ = ['restart']
