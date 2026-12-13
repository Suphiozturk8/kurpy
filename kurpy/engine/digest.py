import logging
import time

from kurpy.api.config import config
from kurpy.engine import notify
from kurpy.i18n import t

logger = logging.getLogger(__name__)

MAX_ITEMS = 100


class Digest:
    def __init__(self):
        self.items: list[str] = []
        self.since: float | None = None

    @property
    def enabled(self) -> bool:
        return config.number('core.failure_digest_hours') > 0

    def add(self, name: str, error: str) -> None:
        if not self.items:
            self.since = time.time()
        self.items.append(f'{name}: {error}')
        del self.items[:-MAX_ITEMS]

    async def flush(self) -> bool:
        if not self.items:
            return False
        items, self.items = self.items, []
        self.since = None
        text = t('digest.text', count=len(items), items='\n'.join(f'- {item}' for item in items))
        try:
            await notify.send_message(text)
        except Exception:
            logger.warning(t('log.digest_failed'), exc_info=True)
            self.items = [*items, *self.items][-MAX_ITEMS:]
            self.since = time.time()
            return False
        return True

    async def tick(self) -> None:
        if not self.items:
            return
        hours = config.number('core.failure_digest_hours')
        waited = time.time() - (self.since or time.time())
        if hours <= 0 or waited >= hours * 3600:
            await self.flush()


digest = Digest()

__all__ = ['Digest', 'digest']
