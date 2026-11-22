from pyrogram import enums
from pyrogram.types import Message, MessageEntity

from kurpy.api.messages import get_entities, get_text
from kurpy.api.utils import Utf16CodepointsWrapper
from kurpy.i18n import all_variants

TITLE_KEYS = ('title.result', 'title.running', 'title.error')
TITLE_TEXTS = {text for key in TITLE_KEYS for text in all_variants(key)}


def get_title_entity(message: Message) -> MessageEntity | None:
    """Find the bold Result/Running/Error title that Kurpy puts under the code block."""
    text = Utf16CodepointsWrapper(get_text(message))
    entities = get_entities(message)
    for entity in entities:
        if entity.type != enums.MessageEntityType.BOLD or entity.offset < 2:
            continue
        if text[entity.offset : entity.offset + entity.length] not in TITLE_TEXTS:
            continue
        if text[entity.offset - 2 : entity.offset] != '\n\n':
            continue
        for pre in entities:
            if (
                pre.type == enums.MessageEntityType.PRE
                and pre.offset == 0
                and pre.length == entity.offset - 2
            ):
                return entity
    return None
