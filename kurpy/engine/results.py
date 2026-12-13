from collections import deque
from typing import Any

MAX_RESULTS = 100
PREVIEW_LENGTH = 60
MISSING = object()

_store: deque[tuple[int, Any]] = deque(maxlen=MAX_RESULTS)
_counter = 0


def record(variables: dict, result: Any, previous: Any = MISSING) -> None:
    global _counter
    if result is None:
        if previous is MISSING:
            variables.pop('_', None)
        else:
            variables['_'] = previous
        return
    _counter += 1
    _store.append((_counter, result))
    older = variables.get('__', MISSING)
    if previous is not MISSING:
        if older is not MISSING:
            variables['___'] = older
        variables['__'] = previous
    variables['_'] = result


def latest(index: int = 1) -> Any:
    if isinstance(index, bool) or not isinstance(index, int) or index < 1:
        raise IndexError(index)
    items = list(_store)
    if index > len(items):
        raise IndexError(index)
    return items[-index][1]


def get(number: int) -> Any:
    if isinstance(number, bool) or not isinstance(number, int):
        raise KeyError(number)
    if number < 0:
        try:
            return latest(-number)
        except IndexError:
            raise KeyError(number) from None
    for stored_number, value in _store:
        if stored_number == number:
            return value
    raise KeyError(number)


def entries() -> list[tuple[int, Any]]:
    return list(_store)


def preview(value: Any, length: int = PREVIEW_LENGTH) -> str:
    try:
        text = repr(value).replace('\n', ' ')
    except Exception:
        return '?'
    if len(text) > length:
        text = text[:length].rstrip() + '...'
    return text


def clear() -> None:
    _store.clear()
