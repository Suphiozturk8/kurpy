import logging
from dataclasses import asdict
from pathlib import Path
from typing import Any


from kurpy.engine import notify
from kurpy.engine.digest import digest
from kurpy.i18n import t
from kurpy.storage.jsonstore import load_json, save_json

logger = logging.getLogger(__name__)

MAX_FAILURES = 5


class PersistentRegistry[Item]:
    def __init__(
        self,
        path: Path,
        item_type: type[Item],
        *,
        invalid_key: str,
        save_failed_key: str,
        failed_key: str,
        auto_paused_key: str,
        notify_failed_key: str,
        log_failed_key: str,
    ):
        self.items: dict[str, Item] = {}
        self._path = path
        self._item_type = item_type
        self._invalid_key = invalid_key
        self._save_failed_key = save_failed_key
        self._failed_key = failed_key
        self._auto_paused_key = auto_paused_key
        self._notify_failed_key = notify_failed_key
        self._log_failed_key = log_failed_key

    def load(self) -> None:
        self.items.clear()
        data = load_json(self._path, [])
        if not isinstance(data, list):
            return
        for raw in data:
            try:
                item = self._item_type(**raw)
            except TypeError:
                logger.warning(t(self._invalid_key, item=repr(raw)))
                continue
            self.items[item.name] = item

    def save(self) -> None:
        try:
            save_json(self._path, [asdict(item) for item in self.items.values()])
        except OSError:
            logger.warning(t(self._save_failed_key), exc_info=True)

    def _put(self, item: Any) -> bool:
        replaced = item.name in self.items
        self.items[item.name] = item
        self.save()
        return replaced

    def remove(self, name: str) -> bool:
        if self.items.pop(name, None) is None:
            return False
        self.save()
        return True

    def _set_enabled(self, name: str, enabled: bool) -> Item | None:
        item = self.items.get(name)
        if item is None:
            return None
        item.enabled = enabled
        item.failures = 0
        return item

    def record_success(self, item: Any) -> None:
        item.failures = 0
        item.last_error = None

    async def record_failure(self, item: Any, error: Exception) -> None:
        item.failures += 1
        item.last_error = f'{type(error).__name__}: {error}'
        logger.warning(t(self._log_failed_key, name=item.name), exc_info=True)
        paused = item.failures >= MAX_FAILURES
        if paused:
            item.enabled = False
        if not paused and digest.enabled:
            digest.add(item.name, item.last_error)
            return
        text = t(self._failed_key, name=item.name, error=item.last_error)
        if paused:
            text += '\n' + t(self._auto_paused_key, count=MAX_FAILURES)
        try:
            await notify.send_message(text)
        except Exception:
            logger.warning(t(self._notify_failed_key, name=item.name), exc_info=True)
