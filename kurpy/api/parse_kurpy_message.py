from dataclasses import dataclass

from pyrogram.types import Message

from kurpy.engine.titles import get_title_entity
from kurpy.api.messages import get_text
from kurpy.api.utils import Utf16CodepointsWrapper


@dataclass
class MessageParseResult:
    is_kurpy_message: bool
    code: str | None
    result: str | None


def parse_kurpy_message(message: Message) -> MessageParseResult:
    entity = get_title_entity(message)
    if not entity or entity.offset == 0:
        return MessageParseResult(False, None, None)
    text = Utf16CodepointsWrapper(get_text(message))
    code = text[: entity.offset].strip()
    result = text[entity.offset + entity.length :].strip()
    return MessageParseResult(True, code, result)


__all__ = ['MessageParseResult', 'parse_kurpy_message']
