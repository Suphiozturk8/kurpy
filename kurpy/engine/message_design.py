import html
import sys
import traceback as tb

from pyrogram import enums, errors, types

from kurpy.engine import reactions_fix
from kurpy.engine.utils import format_duration, last_traceback
from kurpy.api.messages import edit_text, get_text_limit, respond
from kurpy.api.utils import Utf16CodepointsWrapper
from kurpy.i18n import t

EXPANDABLE_QUOTE_LINES = 6
ERROR_MESSAGE_LIMIT = 3800


def _utf16_len(text: str) -> int:
    return len(Utf16CodepointsWrapper(text))


def _body(result: str | None, output: str, traceback: str) -> str:
    parts = [result, output, traceback]
    if not result and (output or traceback):
        parts = parts[1:]
    return '\n'.join(str(part).rstrip() for part in parts if str(part).strip())


async def edit_message(
    message: types.Message,
    code: str,
    result: str | None = '',
    traceback: str = '',
    output: str = '',
    is_running: bool = False,
    elapsed: float | None = None,
) -> types.Message:
    """Rewrite a code message as: code block, bold title, quoted output, duration."""
    body = _body(result, output, traceback)

    entity_type = enums.MessageEntityType
    code_text = code.strip()
    if is_running:
        title = t('title.running')
    elif traceback and not result:
        title = t('title.error')
    else:
        title = t('title.result')

    text = f'{code_text}\n\n{title}'
    specs: list[tuple[enums.MessageEntityType, int, int, dict]] = [
        (entity_type.PRE, 0, _utf16_len(code_text), {'language': 'python'}),
        (entity_type.BOLD, _utf16_len(code_text + '\n\n'), _utf16_len(title), {}),
    ]

    if body:
        offset = _utf16_len(text + '\n')
        length = _utf16_len(body)
        text += '\n' + body
        expandable = body.count('\n') + 1 >= EXPANDABLE_QUOTE_LINES
        specs.append((entity_type.BLOCKQUOTE, offset, length, {'expandable': expandable}))
        specs.append((entity_type.CODE, offset, length, {}))

    if elapsed is not None and not is_running:
        duration_line = t('label.duration', value=format_duration(elapsed))
        offset = _utf16_len(text + '\n')
        text += '\n' + duration_line
        specs.append((entity_type.ITALIC, offset, _utf16_len(duration_line), {}))

    limit = get_text_limit(message)
    if len(text) > limit:
        text = text[: limit - 1] + '…'
    limit_units = _utf16_len(text)

    entities: list[types.MessageEntity] = []
    for kind, offset, length, extra in sorted(specs, key=lambda x: (x[1], -x[2])):
        if offset >= limit_units:
            continue
        entities.append(
            types.MessageEntity(
                type=kind,
                offset=offset,
                length=min(length, limit_units - offset),
                **extra,
            )
        )

    try:
        edited = await edit_text(message, text, entities)
    except errors.MessageNotModified:
        return message

    reactions_fix.update_hash(edited, in_memory=False)
    return edited


async def send_error(message: types.Message) -> None:
    """Report an internal error that happened while handling a message."""
    exc = ''.join(tb.format_exception(*sys.exc_info()))
    last_traceback['full'] = exc
    note = ''
    if len(exc) > ERROR_MESSAGE_LIMIT:
        exc = '…' + exc[-ERROR_MESSAGE_LIMIT:]
        note = f'\n\n{html.escape(t("note.error_truncated"))}'
    await respond(
        message,
        f'<b>{html.escape(t("title.error"))}</b>\n\n<pre>{html.escape(exc)}</pre>{note}',
        parse_mode=enums.ParseMode.HTML,
    )


__all__ = ['edit_message', 'send_error']
