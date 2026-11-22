import base64
import json
from enum import Enum
from hashlib import sha256

from pyrogram.types import Message

from kurpy.api.messages import get_entities, get_text
from kurpy.storage.message_marks import content_hashes, pending_hashes


def get_content_hash(message: Message) -> str:
    entities = [
        json.dumps(
            [
                entity.type.name,
                entity.offset,
                entity.length,
                entity.url,
                entity.language,
                entity.custom_emoji_id,
            ]
        )
        for entity in get_entities(message)
    ]
    data = str(len(entities)) + '\n' + '\n'.join(entities) + get_text(message)
    return base64.b64encode(sha256(data.encode('utf-8')).digest()).decode('utf-8')


class ReactionsFixResult(Enum):
    """What to do with an edit update.

    Telegram also sends an edit update when someone reacts to a message, so an
    edit is only evaluated when the message content really changed.
    """

    IGNORE = 1
    EVALUATE = 2
    SHOW_WARNING = 3


def _key(message: Message) -> tuple[int, int]:
    return message.chat.id, message.id


def check_hash(message: Message) -> ReactionsFixResult:
    key = _key(message)
    saved_hash = pending_hashes.get(key) or content_hashes.get(key)
    if not saved_hash:
        return ReactionsFixResult.SHOW_WARNING
    if saved_hash == get_content_hash(message):
        return ReactionsFixResult.IGNORE
    return ReactionsFixResult.EVALUATE


def update_hash(message: Message | None, *, in_memory: bool = False) -> None:
    if not message:
        return
    key = _key(message)
    if in_memory:
        pending_hashes.put(key, get_content_hash(message))
    else:
        pending_hashes.discard(key)
        content_hashes.put(key, get_content_hash(message))


__all__ = ['ReactionsFixResult', 'check_hash', 'update_hash']
