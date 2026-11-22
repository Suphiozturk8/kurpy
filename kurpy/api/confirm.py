import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass

from kurpy import app
from kurpy.api.config import config
from kurpy.i18n import t

TTL_SECONDS = 60.0

confirmed: ContextVar[bool] = ContextVar('confirmed', default=False)


@dataclass
class Pending:
    label: str
    runner: Callable[[], Awaitable]
    expires: float


_pending: dict[int, Pending] = {}


def enabled() -> bool:
    return config.flag('core.confirm_dangerous')


def guard(label: str, runner: Callable[[], Awaitable], *, always: bool = False) -> str | None:
    message = app.ctx.msg
    if message is None or confirmed.get():
        return None
    if not always and not enabled():
        return None
    _pending[message.chat.id] = Pending(label, runner, time.time() + TTL_SECONDS)
    return t('confirm.required', action=label, seconds=int(TTL_SECONDS))


def take(chat_id: int) -> Pending | None:
    pending = _pending.pop(chat_id, None)
    if pending is None or pending.expires < time.time():
        return None
    return pending


__all__ = ['confirmed', 'guard', 'take', 'enabled', 'Pending', 'TTL_SECONDS']
