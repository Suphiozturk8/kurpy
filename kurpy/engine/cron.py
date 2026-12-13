import re
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo

MONTH_NAMES = {
    name: index
    for index, name in enumerate(
        ('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'),
        start=1,
    )
}
DAY_NAMES = {
    name: index for index, name in enumerate(('sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'))
}
ALIASES = {
    '@hourly': '0 * * * *',
    '@daily': '0 0 * * *',
    '@midnight': '0 0 * * *',
    '@weekly': '0 0 * * 0',
    '@monthly': '0 0 1 * *',
    '@yearly': '0 0 1 1 *',
    '@annually': '0 0 1 1 *',
}
DAILY_WORDS = r'(?:daily|every\s+day|her\s+g(?:ü|u)n|g(?:ü|u)nl(?:ü|u)k)'
WEEKDAY_WORDS = r'(?:weekdays?|hafta\s+i(?:ç|c)i)'
WEEKEND_WORDS = r'(?:weekends?|hafta\s+sonu)'
TIME_RGX = r'(\d{1,2}):(\d{2})'
FRIENDLY = (
    (re.compile(rf'^(?:{DAILY_WORDS}\s+)?{TIME_RGX}$'), '*'),
    (re.compile(rf'^{WEEKDAY_WORDS}\s+{TIME_RGX}$'), '1-5'),
    (re.compile(rf'^{WEEKEND_WORDS}\s+{TIME_RGX}$'), '0,6'),
)
HOURLY_RGX = re.compile(r'^(?:hourly|saatlik)$')
SEARCH_YEARS = 9


@dataclass(frozen=True)
class CronSpec:
    minutes: frozenset
    hours: frozenset
    days: frozenset
    months: frozenset
    weekdays: frozenset
    days_any: bool
    weekdays_any: bool


def _number(text: str, names: dict | None) -> int:
    text = text.strip().lower()
    if names and text in names:
        return names[text]
    if not text.isdigit():
        raise ValueError(text)
    return int(text)


def _field(text: str, low: int, high: int, names: dict | None = None) -> frozenset:
    values: set[int] = set()
    for part in text.split(','):
        step = 1
        has_step = '/' in part
        if has_step:
            part, step_text = part.split('/', 1)
            if not step_text.isdigit() or int(step_text) < 1:
                raise ValueError(text)
            step = int(step_text)
        if part == '*':
            start, end = low, high
        elif '-' in part:
            first, last = part.split('-', 1)
            start, end = _number(first, names), _number(last, names)
        else:
            start = _number(part, names)
            end = high if has_step else start
        if start < low or end > high or start > end:
            raise ValueError(text)
        values.update(range(start, end + 1, step))
    return frozenset(values)


def normalize(text: str) -> str | None:
    value = ' '.join(str(text).strip().lower().split())
    if value in ALIASES:
        return ALIASES[value]
    if HOURLY_RGX.match(value):
        return '0 * * * *'
    for pattern, weekdays in FRIENDLY:
        match = pattern.match(value)
        if match:
            hour, minute = int(match.group(1)), int(match.group(2))
            return f'{minute} {hour} * * {weekdays}'
    if len(value.split()) == 5:
        return value
    return None


def parse(text: str) -> CronSpec:
    normalized = normalize(text)
    if normalized is None:
        raise ValueError(str(text))
    minute, hour, day, month, weekday = normalized.split()
    weekdays = _field(weekday, 0, 7, DAY_NAMES)
    weekdays = frozenset(0 if value == 7 else value for value in weekdays)
    return CronSpec(
        minutes=_field(minute, 0, 59),
        hours=_field(hour, 0, 23),
        days=_field(day, 1, 31),
        months=_field(month, 1, 12, MONTH_NAMES),
        weekdays=weekdays,
        days_any=day.startswith('*'),
        weekdays_any=weekday.startswith('*'),
    )


def _day_matches(spec: CronSpec, moment: datetime) -> bool:
    in_days = moment.day in spec.days
    in_weekdays = (moment.isoweekday() % 7) in spec.weekdays
    if spec.days_any and spec.weekdays_any:
        return True
    if spec.days_any:
        return in_weekdays
    if spec.weekdays_any:
        return in_days
    return in_days or in_weekdays


def next_after(spec: CronSpec, moment: datetime) -> datetime:
    current = moment.replace(second=0, microsecond=0) + timedelta(minutes=1)
    last_year = current.year + SEARCH_YEARS
    while current.year <= last_year:
        if current.month not in spec.months:
            year = current.year + (1 if current.month == 12 else 0)
            month = 1 if current.month == 12 else current.month + 1
            current = current.replace(year=year, month=month, day=1, hour=0, minute=0)
            continue
        if not _day_matches(spec, current):
            current = (current + timedelta(days=1)).replace(hour=0, minute=0)
            continue
        if current.hour not in spec.hours:
            current = (current + timedelta(hours=1)).replace(minute=0)
            continue
        if current.minute not in spec.minutes:
            current += timedelta(minutes=1)
            continue
        return current
    raise ValueError(f'no matching time within {SEARCH_YEARS} years')


def next_run(text: str, after: float | None = None, tz: tzinfo | None = None) -> float:
    spec = parse(text)
    base = datetime.fromtimestamp(after, tz) if after is not None else datetime.now(tz)
    return next_after(spec, base).timestamp()
