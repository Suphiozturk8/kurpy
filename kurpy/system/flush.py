import logging
from collections.abc import Callable

from kurpy.i18n import t

logger = logging.getLogger(__name__)

_handlers: list[Callable[[], None]] = []


def register(handler: Callable[[], None]) -> None:
    if handler not in _handlers:
        _handlers.append(handler)


def flush_pending() -> None:
    for handler in _handlers:
        try:
            handler()
        except Exception:
            logger.exception(t('log.flush_failed', name=repr(handler)))
