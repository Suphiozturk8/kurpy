"""
name: purge
origin: kurpy://builtin_module/purge
priority: 640
"""

from itertools import batched

from kurpy import app
from kurpy.api import confirm, resolve_chat
from kurpy.api.utils import is_own_message
from kurpy.i18n import t

MAX_COUNT = 200
CONFIRM_OVER = 20
SCAN_LIMIT = 2000
DELETE_BATCH = 100


async def purge(count: int = 10, chat=None):
    message = app.ctx.msg
    try:
        count = int(count)
    except (TypeError, ValueError):
        count = 0
    if not 1 <= count <= MAX_COUNT:
        return t('purge.invalid', max=MAX_COUNT)
    if chat is None:
        if message is None:
            return t('error.message_only')
        chat_id = message.chat.id
    else:
        found = await resolve_chat(chat)
        if found is None:
            return t('info.not_found', value=repr(chat))
        chat_id = found.id

    if count > CONFIRM_OVER:
        pending = confirm.guard(t('confirm.purge', count=count), lambda: purge(count, chat))
        if pending:
            return pending

    own = message.id if message is not None and message.chat.id == chat_id else None
    ids: list[int] = []
    async for old in app.client.get_chat_history(chat_id, limit=SCAN_LIMIT):
        if old.id != own and is_own_message(old):
            ids.append(old.id)
            if len(ids) >= count:
                break
    for batch in batched(ids, DELETE_BATCH):
        await app.client.delete_messages(chat_id, list(batch))
    return t('purge.deleted', count=len(ids))


__all__ = ['purge']
