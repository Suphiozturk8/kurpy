import asyncio
import logging
from collections import OrderedDict
from typing import Any

from kurpy.i18n import t
from kurpy.storage.jsonstore import load_json, save_json
from kurpy.system.directories import DATA_DIR
from kurpy.system.flush import register

logger = logging.getLogger(__name__)

MAX_MARKS = 2000
FLUSH_DELAY = 2.0

MessageKey = tuple[int, int]


def _encode(key: MessageKey) -> str:
    return f'{key[0]}:{key[1]}'


def _decode(text: str) -> MessageKey | None:
    chat, _, message = text.rpartition(':')
    try:
        return int(chat), int(message)
    except ValueError:
        return None


class MarkStore:
    def __init__(self, limit: int = MAX_MARKS):
        self._limit = limit
        self._items: OrderedDict[MessageKey, Any] = OrderedDict()

    def get(self, key: MessageKey, default: Any = None) -> Any:
        return self._items.get(key, default)

    def put(self, key: MessageKey, value: Any = True) -> None:
        self._items.pop(key, None)
        self._items[key] = value
        while len(self._items) > self._limit:
            self._items.popitem(last=False)
        self._changed()

    def discard(self, key: MessageKey) -> None:
        if self._items.pop(key, None) is not None:
            self._changed()

    def __contains__(self, key: MessageKey) -> bool:
        return key in self._items

    def __len__(self) -> int:
        return len(self._items)

    def clear(self) -> None:
        self._items.clear()
        self._changed()

    def _changed(self) -> None:
        pass


class PersistentMarkStore(MarkStore):
    def __init__(self, name: str, limit: int = MAX_MARKS):
        super().__init__(limit)
        self._name = name
        self._loaded = False
        self._dirty = False
        self._timer: asyncio.TimerHandle | None = None
        self._timer_loop: asyncio.AbstractEventLoop | None = None

    @property
    def path(self):
        return DATA_DIR / f'{self._name}.json'

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        data = load_json(self.path, {})
        if not isinstance(data, dict):
            return
        for text, value in data.items():
            key = _decode(text)
            if key is not None:
                self._items[key] = value
        while len(self._items) > self._limit:
            self._items.popitem(last=False)

    def get(self, key: MessageKey, default: Any = None) -> Any:
        self._ensure_loaded()
        return super().get(key, default)

    def put(self, key: MessageKey, value: Any = True) -> None:
        self._ensure_loaded()
        super().put(key, value)

    def discard(self, key: MessageKey) -> None:
        self._ensure_loaded()
        super().discard(key)

    def __contains__(self, key: MessageKey) -> bool:
        self._ensure_loaded()
        return super().__contains__(key)

    def __len__(self) -> int:
        self._ensure_loaded()
        return super().__len__()

    def clear(self) -> None:
        self._ensure_loaded()
        super().clear()

    def _changed(self) -> None:
        self._dirty = True
        if self._timer is not None and not self._timer_loop.is_closed():
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            self.flush()
            return
        self._timer_loop = loop
        self._timer = loop.call_later(FLUSH_DELAY, self.flush)

    def flush(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if not self._dirty:
            return
        self._dirty = False
        data = {_encode(key): value for key, value in self._items.items()}
        try:
            save_json(self.path, data)
        except OSError:
            self._dirty = True
            logger.warning(t('log.marks_save_failed', name=self._name), exc_info=True)

    def reset(self) -> None:
        self.flush()
        self._items.clear()
        self._loaded = False


content_hashes = PersistentMarkStore('content_hashes')
ignored_messages = PersistentMarkStore('ignored_messages')
pending_hashes = MarkStore()

PERSISTENT_STORES = (content_hashes, ignored_messages)

LEGACY_HASHES_KEY = 'core.reactions_fix.messages'
LEGACY_IGNORED_KEYS = ('prevent_eval.ignored_messages', 'module_manager.ignored_messages')


def flush_all() -> None:
    for store in PERSISTENT_STORES:
        store.flush()


register(flush_all)


def migrate_legacy_config(config) -> int:
    migrated = 0
    hashes = config.get(LEGACY_HASHES_KEY)
    if isinstance(hashes, dict):
        for chat, messages in hashes.items():
            if not isinstance(messages, dict):
                continue
            for message, digest in messages.items():
                key = _decode(f'{chat}:{message}')
                if key is not None and isinstance(digest, str):
                    content_hashes.put(key, digest)
                    migrated += 1
    for legacy_key in LEGACY_IGNORED_KEYS:
        entries = config.get(legacy_key)
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if isinstance(entry, (list, tuple)) and len(entry) == 2:
                try:
                    ignored_messages.put((int(entry[0]), int(entry[1])))
                except (TypeError, ValueError):
                    continue
                migrated += 1
    found = hashes is not None or any(config.get(key) is not None for key in LEGACY_IGNORED_KEYS)
    if found:
        flush_all()
        config.unset(LEGACY_HASHES_KEY)
        for legacy_key in LEGACY_IGNORED_KEYS:
            config.unset(legacy_key)
        for section in ('core.reactions_fix', 'prevent_eval', 'module_manager'):
            if config.get(section) == {}:
                config.unset(section)
    return migrated
