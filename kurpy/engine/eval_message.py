import asyncio
import logging
import random
import string
from asyncio import Task
from contextvars import Context
from time import perf_counter
from typing import Any

from pyrogram import errors
from pyrogram.types import Message

from kurpy import app
from kurpy.engine import message_design, notify, output_tags, post_eval, rich_output
from kurpy.engine.initial_edit import cancel_initial_edit, start_initial_edit
from kurpy.engine.limits import Watchdog, eval_timeout
from kurpy.engine.privacy import hides_private_data
from kurpy.engine.utils import format_traceback, join_parts
from kurpy.api.config import config
from kurpy.api.flood import with_flood_wait
from kurpy.api.kurpy_eval import constants, kurpy_eval
from kurpy.api.messages import respond
from kurpy.i18n import t
from kurpy.storage import history
from kurpy.storage.secrets import redact

logger = logging.getLogger(__name__)

running_messages: dict[tuple[int, int], Task[Any]] = {}


OUTPUT_FILE_THRESHOLD = 3000
OUTPUT_PREVIEW_LENGTH = 1500
OUTPUT_FILE_NAME = 'output.txt'

_masked_numbers: dict[str, str] = {}


def mask_phone_number(text: str) -> str:
    if not config.flag('core.mask_phone'):
        return text
    phone = getattr(getattr(app.client, 'me', None), 'phone_number', None)
    if not phone:
        return text
    digits = str(phone).lstrip('+')
    masked = _masked_numbers.setdefault(digits, '888' + ''.join(random.choices(string.digits, k=8)))
    return text.replace(digits, masked)


def mask_output(message: Message, text: str | None) -> str | None:
    if text and hides_private_data(message):
        return redact(mask_phone_number(text))
    return text


async def send_output_file(message: Message, text: str) -> bool:
    return await rich_output.send_file(message, text.encode('utf-8'), OUTPUT_FILE_NAME)


async def deliver_tagged(
    tag: str, message: Message, full_text: str
) -> tuple[str | None, str, str] | None:
    if tag == 'file':
        if await send_output_file(message, full_text):
            return None, t('note.output_sent_as_file', name=OUTPUT_FILE_NAME), ''
        return None, t('note.output_truncated'), ''
    try:
        for chunk in output_tags.chunks(full_text):
            if tag == 'saved':
                await with_flood_wait(
                    lambda chunk=chunk: app.client.send_message(notify.SAVED_MESSAGES, chunk)
                )
            else:
                await respond(message, chunk)
    except errors.RPCError:
        logger.warning(t('log.output_tag_failed', tag=tag), exc_info=True)
        return None
    note = 'note.output_saved' if tag == 'saved' else 'note.output_raw'
    return None, t(note), ''


async def fit_output(
    message: Message, result: str | None, output: str, exc: str
) -> tuple[str | None, str, str]:
    full_text = join_parts(result, output, exc)
    if len(full_text) <= OUTPUT_FILE_THRESHOLD:
        return result, output, exc

    if await send_output_file(message, full_text):
        return None, t('note.output_sent_as_file', name=OUTPUT_FILE_NAME), ''
    preview = full_text[:OUTPUT_PREVIEW_LENGTH].rstrip() + '…'
    return None, f'{preview}\n\n{t("note.output_truncated")}', ''


async def _deliver(
    message: Message,
    code: str,
    result: str | None,
    output: str,
    exc: str,
    elapsed: float,
) -> Message | None:
    tag = output_tags.parse(code)
    full_text = join_parts(result, output, exc)
    tagged = await deliver_tagged(tag, message, full_text) if tag and full_text else None
    if tagged is not None:
        result, output, exc = tagged
    else:
        result, output, exc = await fit_output(message, result, output, exc)
    return await message_design.edit_message(
        message,
        code,
        result,
        traceback=exc,
        output=output,
        elapsed=elapsed,
    )


async def eval_message(code: str, message: Message) -> Message | None:
    eval_ctx = Context()
    msg_key = (message.chat.id, message.id)

    delay = config.number('core.initial_edit_delay')
    await start_initial_edit(message, code, delay, eval_ctx)

    timeout = eval_timeout()
    task = asyncio.create_task(kurpy_eval(code, message, filename=None, ctx=eval_ctx))
    running_messages[msg_key] = task
    memory_limit = config.number('core.max_memory_mb')
    watchdog = Watchdog(task, memory_limit)
    watchdog.start()
    started_at = perf_counter()
    try:
        eval_result = await asyncio.wait_for(task, timeout=timeout)
    except asyncio.CancelledError:
        if not watchdog.killed:
            raise
        result = None
        output = ''
        exc = t('error.memory_limit', mb=f'{memory_limit:g}')
        constants['exc'] = exc
        history.add(code, False)
    except Exception as error:
        result = None
        output = ''
        if isinstance(error, TimeoutError) and task.cancelled():
            exc = t('error.eval_timeout', seconds=f'{timeout:g}')
            constants['exc'] = exc
        else:
            exc, constants['exc'] = format_traceback()
        history.add(code, False)
    else:
        if eval_ctx.run(lambda: app.ctx.is_manual_output):
            return None
        if eval_result.result is None:
            result = ''
        else:
            rendered = await rich_output.render(eval_result.result, message)
            result = rendered.text
        output = eval_result.output or ''
        exc = ''
        constants['exc'] = None
        history.add(code, True)
    finally:
        watchdog.stop()
        elapsed = perf_counter() - started_at
        await cancel_initial_edit(message)
        running_messages.pop(msg_key, None)

    result, output, exc = (mask_output(message, part) for part in (result, output, exc))

    post_eval.run()

    try:
        return await _deliver(message, code, result, output, exc, elapsed)
    except errors.MessageIdInvalid:
        return None


__all__ = ['eval_message', 'running_messages']
