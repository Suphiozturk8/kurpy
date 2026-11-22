"""
name: run
origin: kurpy://builtin_module/run
priority: 660
"""

from kurpy import app
from kurpy.api.code_tools import get_reply_code, run_code
from kurpy.i18n import t


async def run():
    message = app.ctx.msg
    replied, code = await get_reply_code(message)
    if replied is None:
        return t('run.reply_needed')
    if not code:
        return t('error.no_code_in_reply')
    return await run_code(code, message)


__all__ = ['run']
