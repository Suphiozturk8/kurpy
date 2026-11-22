"""
name: confirm
origin: kurpy://builtin_module/confirm
priority: 605
"""

from kurpy import app
from kurpy.api import confirm
from kurpy.i18n import t


async def yes():
    message = app.ctx.msg
    if message is None:
        return t('confirm.nothing')
    pending = confirm.take(message.chat.id)
    if pending is None:
        return t('confirm.nothing')
    token = confirm.confirmed.set(True)
    try:
        return await pending.runner()
    finally:
        confirm.confirmed.reset(token)


def no():
    message = app.ctx.msg
    if message is None or confirm.take(message.chat.id) is None:
        return t('confirm.nothing')
    return t('confirm.cancelled')


__all__ = ['no', 'yes']
