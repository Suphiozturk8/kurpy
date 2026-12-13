from collections.abc import Callable

from kurpy.api.config import config
from kurpy.engine import ai_client

LINKS: tuple[tuple[str, Callable[[object], bool], str], ...] = (
    (
        'ai.provider',
        lambda value: ai_client.needs_model(str(value), config.get('ai.model')),
        'ai.model',
    ),
    ('core.help_auto_delete', lambda value: value is True, 'core.help_delete_after'),
)


def follow_ups(key: str, value: object) -> list[str]:
    return [target for source, needed, target in LINKS if source == key and needed(value)]


def next_key(queue: list[str], key: str | None = None, value: object = None) -> str | None:
    if key is not None:
        queue[:0] = [target for target in follow_ups(key, value) if target not in queue]
    return queue.pop(0) if queue else None


__all__ = ['LINKS', 'follow_ups', 'next_key']
