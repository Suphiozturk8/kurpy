import io
import logging
import re
from collections.abc import Awaitable, Callable

from pyrogram import errors

from kurpy import app
from kurpy.api.config import config
from kurpy.api.flood import with_flood_wait
from kurpy.i18n import t

logger = logging.getLogger(__name__)

SAVED_MESSAGES = 'me'
NUMERIC_RGX = re.compile(r'^-?\d+$')


def log_chat() -> int | str | None:
    value = config.get('core.log_chat')
    text = '' if value is None else str(value).strip()
    if not text:
        return None
    return int(text) if NUMERIC_RGX.match(text) else text


async def _deliver(send: Callable[[int | str], Awaitable]) -> str:
    chat = log_chat()
    if chat is not None:
        try:
            await with_flood_wait(lambda: send(chat))
            return t('notify.log_chat', chat=chat)
        except (errors.RPCError, KeyError, ValueError) as error:
            logger.warning(t('log.notify_fallback', chat=chat, reason=type(error).__name__))
    await with_flood_wait(lambda: send(SAVED_MESSAGES))
    return t('notify.saved')


async def send_message(text: str) -> str:
    return await _deliver(lambda chat: app.client.send_message(chat, text))


async def send_document(data: bytes, file_name: str) -> str:
    return await _deliver(
        lambda chat: app.client.send_document(chat, io.BytesIO(data), file_name=file_name)
    )


__all__ = ['log_chat', 'send_document', 'send_message']
