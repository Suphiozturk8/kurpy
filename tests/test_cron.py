from datetime import datetime

import pytest

from kurpy.engine import cron


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('@daily', '0 0 * * *'),
        ('@hourly', '0 * * * *'),
        ('hourly', '0 * * * *'),
        ('saatlik', '0 * * * *'),
        ('09:30', '30 9 * * *'),
        ('daily 09:30', '30 9 * * *'),
        ('every day 9:05', '5 9 * * *'),
        ('her gün 09:00', '0 9 * * *'),
        ('her gun 09:00', '0 9 * * *'),
        ('weekdays 08:30', '30 8 * * 1-5'),
        ('hafta içi 08:30', '30 8 * * 1-5'),
        ('hafta sonu 10:00', '0 10 * * 0,6'),
        ('  0  9 * *   1-5 ', '0 9 * * 1-5'),
        ('not a schedule', None),
        ('* * *', None),
    ],
)
def test_normalize(text, expected):
    assert cron.normalize(text) == expected


@pytest.mark.parametrize(
    'text', ['61 * * * *', '* 24 * * *', '* * 0 * *', '*/0 * * * *', 'a b c d e', '5-1 * * * *']
)
def test_parse_rejects_invalid_fields(text):
    with pytest.raises(ValueError):
        cron.parse(text)


def test_parse_names_and_sunday_alias():
    spec = cron.parse('0 12 * jan,feb sun,7')
    assert spec.months == {1, 2}
    assert spec.weekdays == {0}


@pytest.mark.parametrize(
    ('expression', 'start', 'expected'),
    [
        ('*/15 * * * *', datetime(2026, 1, 5, 10, 7), datetime(2026, 1, 5, 10, 15)),
        ('0 9 * * 1-5', datetime(2026, 1, 9, 10, 0), datetime(2026, 1, 12, 9, 0)),
        ('0 0 1 * *', datetime(2026, 1, 31, 23, 59), datetime(2026, 2, 1, 0, 0)),
        ('0 0 29 2 *', datetime(2026, 3, 1), datetime(2028, 2, 29, 0, 0)),
        ('30 8 * * *', datetime(2026, 12, 31, 9, 0), datetime(2027, 1, 1, 8, 30)),
    ],
)
def test_next_after(expression, start, expected):
    assert cron.next_after(cron.parse(expression), start) == expected


def test_day_of_month_or_weekday_matches_like_cron():
    spec = cron.parse('0 0 15 * 1')
    # 2026-06-08 is a Monday, before the 15th: the weekday wins.
    assert cron.next_after(spec, datetime(2026, 6, 7, 12)) == datetime(2026, 6, 8)
    # Tuesday 2026-06-09: the next match is Monday 06-15, which is also the 15th.
    assert cron.next_after(spec, datetime(2026, 6, 9)) == datetime(2026, 6, 15)


def test_next_run_uses_timestamps():
    start = datetime(2026, 1, 5, 10, 7).timestamp()
    assert cron.next_run('*/15 * * * *', start) == datetime(2026, 1, 5, 10, 15).timestamp()
