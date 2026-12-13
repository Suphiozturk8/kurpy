import asyncio
import hashlib
import logging
import time
from dataclasses import asdict, dataclass

from pyrogram import errors

from kurpy import app
from kurpy.api.messages import get_text
from kurpy.engine.scheduler import parse_interval
from kurpy.i18n import t
from kurpy.storage.jsonstore import load_json, save_json
from kurpy.system.directories import DATA_DIR

logger = logging.getLogger(__name__)

PENDING_FILE = DATA_DIR / 'pending_deletions.json'
MIN_DELAY = 5.0
MAX_DELAY = 86400.0


@dataclass
class Pending:
    chat_id: int
    message_id: int
    due: float
    digest: str | None = None


def parse_delay(value) -> float:
    seconds = parse_interval(value)
    if not MIN_DELAY <= seconds <= MAX_DELAY:
        raise ValueError(str(value))
    return seconds


def text_digest(text: str | None) -> str:
    return hashlib.sha256(str(text or '').strip().encode('utf-8')).hexdigest()[:16]


class AutoDeleter:
    def __init__(self):
        self._items: dict[tuple[int, int], Pending] = {}
        self._tasks: dict[tuple[int, int], asyncio.Task] = {}

    @property
    def items(self) -> list[Pending]:
        return list(self._items.values())

    def start(self) -> None:
        data = load_json(PENDING_FILE, [])
        for raw in data if isinstance(data, list) else []:
            try:
                item = Pending(**raw)
            except TypeError:
                continue
            self._add(item)

    async def stop(self) -> None:
        tasks = list(self._tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()

    def schedule(
        self, chat_id: int, message_id: int, delay: float, digest: str | None = None
    ) -> Pending:
        item = Pending(chat_id, message_id, time.time() + max(0.0, float(delay)), digest)
        self._add(item)
        self._save()
        return item

    def cancel(self, chat_id: int, message_id: int) -> bool:
        key = (chat_id, message_id)
        task = self._tasks.pop(key, None)
        if task is not None:
            task.cancel()
        found = self._items.pop(key, None) is not None
        if found:
            self._save()
        return found

    def _add(self, item: Pending) -> None:
        key = (item.chat_id, item.message_id)
        previous = self._tasks.pop(key, None)
        if previous is not None:
            previous.cancel()
        self._items[key] = item
        self._tasks[key] = asyncio.create_task(self._run(item))

    def _save(self) -> None:
        try:
            save_json(PENDING_FILE, [asdict(item) for item in self._items.values()])
        except OSError:
            logger.warning(t('log.autodelete_save_failed'), exc_info=True)

    async def _run(self, item: Pending) -> None:
        key = (item.chat_id, item.message_id)
        await asyncio.sleep(max(0.0, item.due - time.time()))
        try:
            await self._delete(item)
        except Exception:
            logger.warning(
                t('log.autodelete_failed', chat=item.chat_id, id=item.message_id), exc_info=True
            )
        if self._items.get(key) is item:
            del self._items[key]
            self._tasks.pop(key, None)
            self._save()

    async def _delete(self, item: Pending) -> None:
        if item.digest is not None:
            try:
                current = await app.client.get_messages(item.chat_id, item.message_id)
            except errors.RPCError:
                current = False
            if current is not False:
                if current is None or getattr(current, 'empty', False):
                    return
                if text_digest(get_text(current)) != item.digest:
                    logger.debug(t('log.autodelete_changed', chat=item.chat_id, id=item.message_id))
                    return
        try:
            await app.client.delete_messages(item.chat_id, [item.message_id])
        except errors.RPCError:
            logger.warning(
                t('log.autodelete_failed', chat=item.chat_id, id=item.message_id), exc_info=True
            )


autodeleter = AutoDeleter()

__all__ = [
    'MAX_DELAY',
    'MIN_DELAY',
    'AutoDeleter',
    'Pending',
    'autodeleter',
    'parse_delay',
    'text_digest',
]
