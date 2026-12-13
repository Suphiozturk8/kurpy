import asyncio
import logging
from asyncio import Event, Task
from contextvars import Context
from dataclasses import dataclass

from pyrogram import errors
from pyrogram.types import Message

from kurpy import app
from kurpy.engine import message_design
from kurpy.i18n import t

logger = logging.getLogger(__name__)


@dataclass
class InitialEdit:
    cancel: Event
    ensure: Event
    task: Task[None] | None = None


pending_edits: dict[tuple[int, int], InitialEdit] = {}


async def _edit_now(message: Message, code: str, ctx: Context) -> None:
    await message_design.edit_message(
        message,
        code,
        output=ctx.run(lambda: app.ctx._output) or '',
        is_running=True,
    )


async def _edit_after_delay(
    message: Message, code: str, delay: float, ctx: Context, edit: InitialEdit
) -> None:
    try:
        await asyncio.wait_for(edit.cancel.wait(), timeout=delay)
        if edit.ensure.is_set():
            await _edit_now(message, code, ctx)
        return
    except TimeoutError:
        pass

    try:
        updated_message = await app.client.get_messages(message.chat.id, message.id)
    except (ValueError, errors.RPCError):
        logger.warning(
            t('log.message_fetch_failed', chat=message.chat.id, id=message.id),
            exc_info=True,
        )
        return
    if updated_message is None or updated_message.empty:
        return
    if updated_message.edit_date != message.edit_date:
        return

    if ctx.run(lambda: app.ctx.is_manual_output):
        return

    await _edit_now(updated_message, code, ctx)


async def start_initial_edit(message: Message, code: str, delay: float, ctx: Context) -> None:
    if not delay:
        await _edit_now(message, code, ctx)
        return
    edit = InitialEdit(Event(), Event())
    edit.task = asyncio.create_task(_edit_after_delay(message, code, delay, ctx, edit))
    pending_edits[(message.chat.id, message.id)] = edit


async def cancel_initial_edit(message: Message, ensure_edit: bool = False) -> None:
    edit = pending_edits.pop((message.chat.id, message.id), None)
    if edit is None:
        return
    if ensure_edit:
        edit.ensure.set()
    edit.cancel.set()
    try:
        await edit.task
    except errors.RPCError as error:
        logger.warning(t('log.edit_failed', reason=error))


__all__ = ['start_initial_edit', 'cancel_initial_edit']
