"""
name: away
origin: kurpy://builtin_module/away
priority: 916
"""

import time

import kurpy.api
from kurpy.engine.away import DEFAULT_COOLDOWN, away
from kurpy.engine.scheduler import format_span, parse_interval, timezone
from kurpy.engine.scheduler import format_moment
from kurpy.i18n import t


def _until() -> str:
    if away.until is None:
        return t('away.until_never')
    return t('away.until_time', time=format_moment(away.until, timezone()))


class AwayObject:
    def on(self, text: str | None = None, duration=None, cooldown=None) -> str:
        if not text or not str(text).strip():
            return t('away.text_needed')
        try:
            seconds = parse_interval(duration) if duration is not None else None
        except ValueError:
            return t('away.invalid', value=repr(duration))
        try:
            wait = parse_interval(cooldown) if cooldown is not None else DEFAULT_COOLDOWN
        except ValueError:
            return t('away.invalid', value=repr(cooldown))
        away.turn_on(str(text).strip(), seconds, wait, time.time())
        return t('away.enabled', until=_until(), cooldown=format_span(wait))

    def off(self) -> str:
        away.turn_off()
        return t('away.disabled')

    def __call__(self) -> str:
        return str(self)

    def __str__(self):
        if not away.active():
            return t('away.status_off')
        return t(
            'away.status_on',
            until=_until(),
            text=away.text,
            cooldown=format_span(away.cooldown),
            count=away.count,
        )


away.load()
kurpy.api.variables['away'] = AwayObject()

__all__ = []
