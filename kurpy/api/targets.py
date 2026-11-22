import re

from pyrogram import errors

from kurpy import app

LINK_RGX = re.compile(r'^(?:https?://)?t\.me/(c/)?([^/?#]+)/(?:\d+/)?(\d+)/?(?:\?.*)?$')
SELF_NAMES = ('me', 'self')
LOOKUP_ERRORS = (errors.RPCError, ValueError, KeyError)


def parse_ref(target) -> int | str | None:
    if target is None or isinstance(target, bool):
        return None
    if isinstance(target, int):
        return target
    text = str(target).strip().removeprefix('https://').removeprefix('http://')
    text = text.removeprefix('t.me/').strip('/').lstrip('@')
    if not text:
        return None
    if text.lower() in SELF_NAMES:
        return 'me'
    try:
        return int(text)
    except ValueError:
        return text


async def resolve_chat(target):
    ref = parse_ref(target)
    if ref is None:
        return None
    try:
        return await app.client.get_chat(ref)
    except LOOKUP_ERRORS:
        return None


async def resolve_message(target, message=None):
    if hasattr(target, 'chat') and hasattr(target, 'id'):
        return target
    if isinstance(target, int) and not isinstance(target, bool):
        return await _fetch(message.chat.id, target) if message else None
    match = LINK_RGX.match(str(target).strip())
    if match is None:
        return None
    private, owner, number = match.groups()
    chat = int(f'-100{owner}') if private and owner.isdigit() else parse_ref(owner)
    return await _fetch(chat, int(number))


async def _fetch(chat, message_id: int):
    try:
        found = await app.client.get_messages(chat, message_id)
    except LOOKUP_ERRORS:
        return None
    if found is None or getattr(found, 'empty', False):
        return None
    return found


__all__ = ['parse_ref', 'resolve_chat', 'resolve_message']
