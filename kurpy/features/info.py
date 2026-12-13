"""
name: info
origin: kurpy://builtin_module/info
priority: 630
"""

from kurpy import app
from kurpy.api import get_reply_message, resolve_chat
from kurpy.i18n import t


def _name(user) -> str:
    return ' '.join(part for part in (user.first_name, user.last_name) if part)


def _chat_lines(chat) -> list[str]:
    none = t('common.none')
    title = getattr(chat, 'title', None) or _name(chat) or none
    username = getattr(chat, 'username', None)
    lines = [
        t('info.chat', title=title, id=chat.id, type=chat.type.name.lower()),
        t('info.username', username=f'@{username}' if username else none),
    ]
    bio = getattr(chat, 'bio', None) or getattr(chat, 'description', None)
    if bio:
        lines.append(t('info.about', text=bio))
    members = getattr(chat, 'members_count', None)
    if members:
        lines.append(t('info.members', count=members))
    return lines


async def info(target=None):
    if target is not None:
        chat = await resolve_chat(target)
        if chat is None:
            return t('info.not_found', value=repr(target))
        return '\n'.join(_chat_lines(chat))
    message = app.ctx.msg
    if message is None:
        return t('error.message_only')
    source = await get_reply_message(message) or message
    none = t('common.none')

    lines = [
        t('info.message', id=source.id),
        t(
            'info.chat',
            title=source.chat.title or _name(source.chat) or none,
            id=source.chat.id,
            type=source.chat.type.name.lower(),
        ),
    ]
    sender = source.from_user
    if sender is not None:
        lines.append(t('info.user', name=_name(sender) or none, id=sender.id))
        lines.append(
            t('info.username', username=f'@{sender.username}' if sender.username else none)
        )
    elif source.sender_chat is not None:
        lines.append(
            t('info.user', name=source.sender_chat.title or none, id=source.sender_chat.id)
        )
    return '\n'.join(lines)


__all__ = ['info']
