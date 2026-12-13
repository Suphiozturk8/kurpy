import re
import time
from datetime import datetime, timedelta, tzinfo

from kurpy.engine.scheduler import parse_interval

CLOCK_RGX = re.compile(r'^(\d{1,2}):(\d{2})$')
DATE_RGX = re.compile(r'^(\d{4})-(\d{1,2})-(\d{1,2})[ t](\d{1,2}):(\d{2})$')
DAY_WORDS = {'today': 0, 'bugün': 0, 'bugun': 0, 'tomorrow': 1, 'yarın': 1, 'yarin': 1}


class PastTimeError(ValueError):
    pass


def parse_when(value, now: float | None = None, tz: tzinfo | None = None) -> float:
    now = time.time() if now is None else now
    text = ' '.join(str(value).lower().split())
    try:
        return now + parse_interval(text)
    except ValueError:
        pass
    moment = datetime.fromtimestamp(now, tz)
    day, _, clock = text.rpartition(' ')
    try:
        if day in DAY_WORDS and (match := CLOCK_RGX.match(clock)):
            target = moment.replace(
                hour=int(match[1]), minute=int(match[2]), second=0, microsecond=0
            ) + timedelta(days=DAY_WORDS[day])
        elif match := CLOCK_RGX.match(text):
            target = moment.replace(
                hour=int(match[1]), minute=int(match[2]), second=0, microsecond=0
            )
            if target.timestamp() <= now:
                target += timedelta(days=1)
        elif match := DATE_RGX.match(text):
            year, month, date, hour, minute = (int(part) for part in match.groups())
            target = datetime(year, month, date, hour, minute, tzinfo=tz)
        else:
            raise ValueError(str(value))
    except OverflowError as error:
        raise ValueError(str(value)) from error
    timestamp = target.timestamp()
    if timestamp <= now:
        raise PastTimeError(str(value))
    return timestamp


__all__ = ['PastTimeError', 'parse_when']
