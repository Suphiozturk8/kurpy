"""
name: restart
origin: kurpy://builtin_module/restart
priority: 500
"""

import os
import sys
from textwrap import dedent

from kurpy import app
from kurpy.api import cancel_initial_edit
from kurpy.engine.modules import Module
from kurpy.i18n import t
from kurpy.system.cleaner import clean_pycache
from kurpy.system.directories import PROJECT_ROOT
from kurpy.system.flush import flush_pending
from kurpy.system.utils import FILENAME_PREFIX


def _save_restart_notice(chat_id: int, message_id: int, text: str) -> None:
    """Save a one-time module that writes `text` under the message after startup."""
    code = dedent(
        f"""
        from kurpy.api.parse_kurpy_message import parse_kurpy_message
        from kurpy.engine.message_design import edit_message
        msg = await client.get_messages({chat_id}, {message_id})
        if not msg or msg.empty or not (parsed := parse_kurpy_message(msg)).is_kurpy_message:
            return
        await edit_message(msg, parsed.code, {text!r})
        """
    )
    Module(
        name='__restart_message',
        once=True,
        code=code,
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
