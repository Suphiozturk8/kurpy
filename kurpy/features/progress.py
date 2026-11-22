"""
name: progress
origin: kurpy://builtin_module/progress
priority: 675
"""

import time

BAR_WIDTH = 20
MIN_INTERVAL = 1.0

_states: dict[str, dict] = {}


def _bar(current, total, label: str) -> str:
    if total:
        fraction = min(max(current / total, 0.0), 1.0)
        filled = int(BAR_WIDTH * fraction)
        bar = '#' * filled + '-' * (BAR_WIDTH - filled)
        body = f'[{bar}] {int(fraction * 100):3d}% ({current}/{total})'
    else:
        body = str(current)
    return f'{label} {body}'.strip()


def progress(current, total=None, label: str = ''):
    label = str(label)
    state = _states.setdefault(label, {'percent': -1, 'time': 0.0})
    final = bool(total) and current >= total
    now = time.monotonic()
    if total:
        percent = int(100 * min(max(current / total, 0.0), 1.0))
        due = percent != state['percent'] or final
    else:
        percent = -1
        due = now - state['time'] >= MIN_INTERVAL
    if not due:
        return
    state.update(percent=percent, time=now)
    print('\r' + _bar(current, total, label), end='\n' if final else '', flush=True)
    if final:
        _states.pop(label, None)


class Track:
    def __init__(self, iterable, label: str = '', total=None):
        self._iterable = iterable
        self._label = label
        if total is None:
            try:
                total = len(iterable)
            except TypeError:
                total = None
        self._total = total

    def __iter__(self):
        progress(0, self._total, self._label)
        for count, item in enumerate(self._iterable, start=1):
            yield item
            progress(count, self._total, self._label)

    async def __aiter__(self):
        count = 0
        progress(0, self._total, self._label)
        if hasattr(self._iterable, '__aiter__'):
            async for item in self._iterable:
                yield item
                count += 1
                progress(count, self._total, self._label)
        else:
            for item in self._iterable:
                yield item
                count += 1
                progress(count, self._total, self._label)

    def __len__(self):
        if self._total is None:
            raise TypeError('object has no len()')
        return self._total


track = Track


def progress_callback(label: str = ''):
    async def callback(current, total=None, *args):
        progress(current, total, label)

    return callback


__all__ = ['progress', 'track', 'progress_callback']
