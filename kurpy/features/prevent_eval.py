"""
name: prevent_eval
origin: kurpy://builtin_module/prevent_eval
priority: 400
"""

import re

from pyrogram import enums
from pyrogram.types import Message

import kurpy.api
from kurpy import app
from kurpy.api.messages import edit_text, get_entities, get_reply_message, get_text
from kurpy.api.utils import outgoing_messages_filter
from kurpy.engine import reactions_fix
from kurpy.engine.eval_message import running_messages
from kurpy.storage.message_marks import ignored_messages

MODULE_NAME = 'prevent_eval'
CANCEL_RGX = re.compile(r'(?i)^(iptal|cancel)\(\)$')
INTERRUPT_RGX = re.compile(r'(?i)^(durdur|stop)\(\)$')
CHAT_SCAN_LIMIT = 10
THREAD_SCAN_LIMIT = 50


async def cancel_message(message: Message, permanent: bool = True) -> bool:
    parsed = kurpy.api.parse_kurpy_message(message)

    if task := running_messages.get((message.chat.id, message.id)):
        task.cancel()
    if not parsed.is_kurpy_message:
        return False
    message = await edit_text(message, parsed.code)

    if permanent:
        ignored_messages.put((message.chat.id, message.id))
    else:
        reactions_fix.update_hash(message)

    return True


async def handle_cancel(message: Message, permanent: bool = True):
    target: Message | None = await get_reply_message(message)
    thread_id = None

    if target and target.automatic_forward:
        thread_id = target.id
        target = None

    if target and target.service == enums.MessageServiceType.FORUM_TOPIC_CREATED:
        thread_id = target.id
        target = None

    if not target:
        scan_limit = THREAD_SCAN_LIMIT if thread_id else CHAT_SCAN_LIMIT
        async for msg in app.client.get_chat_history(
            message.chat.id, limit=scan_limit, max_id=message.id - 1
        ):
            if thread_id and thread_id not in (
                msg.message_thread_id,
                msg.reply_to_top_message_id,
            ):
                continue
            if not outgoing_messages_filter(msg):
                continue
            parsed = kurpy.api.parse_kurpy_message(msg)
            if parsed.is_kurpy_message:
                target = msg
                break

    if not target or not outgoing_messages_filter(target):
        return

    if await cancel_message(target, permanent):
        await message.delete()


async def handle_comment(message: Message):
    ignored_messages.put((message.chat.id, message.id))

    entities = list(get_entities(message))
    for ent in entities:
        if ent.offset < 2:
            ent.length -= 2 - ent.offset
            ent.offset = 0
        else:
            ent.offset -= 2
    await edit_text(
        message,
        get_text(message)[2:],
        [ent for ent in entities if ent.length > 0],
    )


async def exec_hook(message: Message, is_edit: bool):
    if (message.chat.id, message.id) in ignored_messages:
        return False

    text = get_text(message)
    is_comment = text.startswith('//') and text[2:].strip()
    is_cancel = CANCEL_RGX.fullmatch(text) is not None
    is_interrupt = INTERRUPT_RGX.fullmatch(text) is not None
    if not is_comment and not is_cancel and not is_interrupt:
        return True

    if is_cancel or is_interrupt:
        await handle_cancel(message, permanent=is_cancel)
    elif is_comment:
        await handle_comment(message)

    return False


kurpy.api.exec_hooks.add(MODULE_NAME, exec_hook)

__all__ = []
