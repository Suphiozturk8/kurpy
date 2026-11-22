"""
name: log_viewer
origin: kurpy://builtin_module/log_viewer
priority: 830
"""

from kurpy.i18n import t
from kurpy.system.logs import read_tail

MAX_LINES = 5000


def log(lines: int = 20):
    try:
        lines = int(lines)
    except (TypeError, ValueError):
        lines = 0
    if not 1 <= lines <= MAX_LINES:
        return t('logs.invalid', max=MAX_LINES)
    try:
        text = read_tail(lines)
    except FileNotFoundError:
        return t('logs.empty')
    except OSError as e:
        return t('logs.read_failed', reason=e)
    return text or t('logs.empty')


__all__ = ['log']
