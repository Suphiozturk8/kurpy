import asyncio
import logging
from collections.abc import Awaitable, Callable

from pyrogram import enums, filters
from pyrogram.handlers import (
    ChatMemberUpdatedHandler,
    DeletedMessagesHandler,
    EditedMessageHandler,
    MessageHandler,
)
from pyrogram.types import Message

import kurpy.api
from kurpy import app
from kurpy.engine import reactions_fix
from kurpy.engine import message_design
from kurpy.engine.away import away
from kurpy.engine.eval_message import eval_message, running_messages
from kurpy.api.messages import get_text
from kurpy.api.parse_code import parse_code
from kurpy.api.transformers import exec_hooks
from kurpy.api.utils import outgoing_messages
from kurpy.i18n import t
from kurpy.engine.reactions_fix import ReactionsFixResult
from kurpy.engine.triggers import manager as trigger_manager

logger = logging.getLogger(__name__)

_background_tasks: set[asyncio.Task] = set()


def _run_in_background(message: Message, action: Callable[[], Awaitable[None]]):
    async def guarded():
        try:
            await action()
        except Exception:
            logger.exception(t('log.message_failed', chat=message.chat.id, id=message.id))
            try:
                await message_design.send_error(message)
            except Exception:
                logger.exception(t('log.error_message_failed'))

    task = asyncio.create_task(guarded())
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


async def handle_message(original_message: Message, *, only_show_warning: bool = False) -> None:
    message_data = kurpy.api.parse_kurpy_message(original_message)

    if message_data.is_kurpy_message:
        if not (message := await exec_hooks.apply(original_message, is_edit=True)):
            return

        message_data = kurpy.api.parse_kurpy_message(message)
        if not message_data.is_kurpy_message:
            return

        code = message_data.code
    else:
        if not (message := await exec_hooks.apply(original_message, is_edit=False)):
            return

        res = await parse_code(get_text(message))
        if not res.is_code:
            reactions_fix.update_hash(message, in_memory=True)
            return

        code = get_text(message)

    if only_show_warning:
        await message_design.edit_message(message, code, t('warning.edit_again'))
    else:
        await eval_message(code, message)


async def process_edited_message(message: Message) -> None:
    if message.chat.type == enums.ChatType.CHANNEL:
        return
    if (message.chat.id, message.id) in running_messages:
        return

    action = reactions_fix.check_hash(message)
    if action is ReactionsFixResult.IGNORE:
        return
    await handle_message(message, only_show_warning=action is ReactionsFixResult.SHOW_WARNING)


async def on_new_message(_, message: Message) -> None:
    _run_in_background(message, lambda: handle_message(message))


async def on_message_edited(_, message: Message) -> None:
    _run_in_background(message, lambda: process_edited_message(message))


async def on_incoming_message(_, message: Message) -> None:
    if message.chat is None:
        return
    for user in message.new_chat_members or []:
        try:
            await trigger_manager.dispatch_update(
                'joined', message.chat, user, {'user': user, 'update': message}, user.id
            )
        except Exception:
            logger.exception(t('log.trigger_dispatch_failed'))
    try:
        await away.handle(message)
    except Exception:
        logger.exception(t('log.away_failed'))
    try:
        await trigger_manager.dispatch(message)
    except Exception:
        logger.exception(t('log.trigger_dispatch_failed'))


async def on_incoming_edited(_, message: Message) -> None:
    if message.chat is None:
        return
    try:
        await trigger_manager.dispatch(message, 'edited')
    except Exception:
        logger.exception(t('log.trigger_dispatch_failed'))


async def on_deleted(_, messages) -> None:
    for message in messages:
        chat = getattr(message, 'chat', None)
        if chat is None:
            continue
        try:
            await trigger_manager.dispatch_update('deleted', chat, None, {'deleted_id': message.id})
        except Exception:
            logger.exception(t('log.trigger_dispatch_failed'))


async def on_member_updated(_, update) -> None:
    new = getattr(update, 'new_chat_member', None)
    if new is None or getattr(update, 'old_chat_member', None) is not None:
        return
    user = getattr(new, 'user', None)
    try:
        await trigger_manager.dispatch_update(
            'joined', update.chat, user, {'user': user, 'update': update}, getattr(user, 'id', None)
        )
    except Exception:
        logger.exception(t('log.trigger_dispatch_failed'))


def add_handlers():
    app.client.add_handler(MessageHandler(on_new_message, outgoing_messages))
    app.client.add_handler(EditedMessageHandler(on_message_edited, outgoing_messages))
    app.client.add_handler(MessageHandler(on_incoming_message, filters.incoming), group=1)
    app.client.add_handler(EditedMessageHandler(on_incoming_edited, filters.incoming), group=1)
    app.client.add_handler(DeletedMessagesHandler(on_deleted), group=1)
    app.client.add_handler(ChatMemberUpdatedHandler(on_member_updated), group=1)
