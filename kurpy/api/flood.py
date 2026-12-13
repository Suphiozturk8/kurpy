import asyncio
import logging
from collections.abc import Awaitable, Callable

from pyrogram import errors

from kurpy.api.config import config
from kurpy.i18n import t

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
EXTRA_WAIT = 1.0


async def with_flood_wait[T](call: Callable[[], Awaitable[T]]) -> T:
    limit = config.number('core.flood_max_wait')
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await call()
        except errors.FloodWait as error:
            wait = float(getattr(error, 'value', 0) or 0)
            if attempt == MAX_ATTEMPTS or wait > limit:
                raise
            logger.warning(
                t('log.flood_wait', seconds=f'{wait:g}', attempt=attempt, total=MAX_ATTEMPTS)
            )
            await asyncio.sleep(wait + EXTRA_WAIT)
    raise AssertionError('unreachable')


__all__ = ['with_flood_wait']
