from pyrogram import enums, raw, types

from kurpy import app
from kurpy.api.utils import Utf16CodepointsWrapper

NO_LINK_PREVIEW = types.LinkPreviewOptions(is_disabled=True)

TEXT_LIMIT = 4096
CAPTION_LIMIT = 1024
PREMIUM_CAPTION_LIMIT = 2048


def get_text(message: types.Message) -> str:
    return str(message.text or message.caption or '')


def get_entities(message: types.Message) -> list[types.MessageEntity]:
    return message.entities or message.caption_entities or []


def is_caption_message(message: types.Message) -> bool:
    return message.text is None


def get_text_limit(message: types.Message) -> int:
    if not is_caption_message(message):
        return TEXT_LIMIT
    me = getattr(app.client, 'me', None)
    if me is not None and me.is_premium:
        return PREMIUM_CAPTION_LIMIT
    return CAPTION_LIMIT


async def get_reply_message(message: types.Message) -> types.Message | None:
    if message.reply_to_message is not None:
        return message.reply_to_message
    if not message.reply_to_message_id:
        return None
    replied = await app.client.get_messages(message.chat.id, message.reply_to_message_id)
    if replied is None or replied.empty:
        return None
    return replied


def extract_code(message: types.Message, pre_language: str) -> str | None:
    text = Utf16CodepointsWrapper(get_text(message))
    entities = [
        entity for entity in get_entities(message) if entity.type == enums.MessageEntityType.PRE
    ]
    entities.sort(key=lambda e: (e.language or '').lower() != pre_language)
    if entities:
        entity = entities[0]
        return text[entity.offset : entity.offset + entity.length]
    return str(text) or None


async def edit_text(
    message: types.Message,
    text: str,
    entities: list[types.MessageEntity] | None = None,
) -> types.Message:
    client = app.client
    raw_entities = []
    for entity in entities or []:
        entity._client = client
        raw_entities.append(await entity.write())

    result = await client.invoke(
        raw.functions.messages.EditMessage(
            peer=await client.resolve_peer(message.chat.id),
            id=message.id,
            message=text,
            entities=raw_entities or None,
            no_webpage=True,
        )
    )

    # Short update types carry no list of updates; keep the old message then.
    for update in getattr(result, 'updates', ()):
        if isinstance(
            update,
            (raw.types.UpdateEditMessage, raw.types.UpdateEditChannelMessage),
        ):
            return await types.Message._parse(
                client,
                update.message,
                {user.id: user for user in result.users},
                {chat.id: chat for chat in result.chats},
            )
    return message


async def respond(
    message: types.Message,
    text: str,
    *,
    entities: list[types.MessageEntity] | None = None,
    parse_mode: enums.ParseMode | None = None,
) -> types.Message:
    return await app.client.send_message(
        message.chat.id,
        text,
        parse_mode=parse_mode,
        entities=entities,
        message_thread_id=message.message_thread_id,
        link_preview_options=NO_LINK_PREVIEW,
    )


__all__ = [
    'NO_LINK_PREVIEW',
    'get_text',
    'get_entities',
    'get_text_limit',
    'get_reply_message',
    'extract_code',
    'edit_text',
    'respond',
]
