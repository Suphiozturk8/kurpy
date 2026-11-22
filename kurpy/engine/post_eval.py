import logging
from collections.abc import Callable

from kurpy.i18n import t

logger = logging.getLogger(__name__)

callbacks: dict[str, Callable[[], None]] = {}


def run() -> None:
    for name, callback in list(callbacks.items()):
        try:
            callback()
        except Exception:
            logger.exception(t('log.post_eval_failed', name=name))
