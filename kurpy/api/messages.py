from pyrogram import enums, errors, raw, types

from kurpy import app
from kurpy.api.flood import with_flood_wait
from kurpy.api.utils import Utf16CodepointsWrapper
from kurpy.i18n import t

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


async def download_bytes(message: types.Message, limit: int = 0) -> tuple[bytes | None, str | None]:
    size = getattr(message.document, 'file_size', None) or 0
    if limit and size > limit:
        return None, t('common.file_too_large')
    try:
        data = await app.client.download_media(message, in_memory=True)
    except (errors.RPCError, OSError):
        return None, t('common.download_failed')
    if data is None:
        return None, t('common.download_failed')
    return data.getvalue(), None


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

    async def call():
        return await client.invoke(
            raw.functions.messages.EditMessage(
                peer=await client.resolve_peer(message.chat.id),
                id=message.id,
                message=text,
                entities=raw_entities or None,
                no_webpage=True,
            )
        )

    result = await with_flood_wait(call)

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


async def edit_html(message: types.Message, text: str) -> types.Message:
    return await with_flood_wait(
        lambda: app.client.edit_message_text(
            message.chat.id,
            message.id,
            text,
            parse_mode=enums.ParseMode.HTML,
            link_preview_options=NO_LINK_PREVIEW,
        )
    )


async def respond(
    message: types.Message,
    text: str,
    *,
    entities: list[types.MessageEntity] | None = None,
    parse_mode: enums.ParseMode | None = None,
) -> types.Message:
    return await with_flood_wait(
        lambda: app.client.send_message(
            message.chat.id,
            text,
            parse_mode=parse_mode,
            entities=entities,
            message_thread_id=message.message_thread_id,
            link_preview_options=NO_LINK_PREVIEW,
        )
    )


__all__ = [
    'NO_LINK_PREVIEW',
    'get_text',
    'get_entities',
    'get_text_limit',
    'get_reply_message',
    'download_bytes',
    'extract_code',
    'edit_text',
    'edit_html',
    'respond',
]
