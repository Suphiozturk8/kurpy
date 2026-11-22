from contextvars import Context

from pyrogram.types import Message

import kurpy.api
from kurpy.api.messages import extract_code, get_reply_message
from kurpy.api.parse_kurpy_message import parse_kurpy_message
from kurpy.i18n import t


async def get_reply_code(message: Message | None) -> tuple[Message | None, str | None]:
    replied = await get_reply_message(message) if message else None
    if replied is None:
        return None, None
    parsed = parse_kurpy_message(replied)
    code = parsed.code if parsed.is_kurpy_message else extract_code(replied, 'python')
    return replied, code or None


async def code_or_reply(
    code, message: Message | None, reply_key: str
) -> tuple[str | None, str | None]:
    """Return (code, None) from the argument or the replied message, or (None, error)."""
    if code is not None:
        return str(code), None
    replied, found = await get_reply_code(message)
    if replied is None:
        return None, t(reply_key)
    if not found:
        return None, t('error.no_code_in_reply')
    return found, None


async def run_code(
    code: str,
    message: Message | None,
    extra_variables: dict | None = None,
    *,
    ctx: Context | None = None,
) -> str | None:
    """Run code and return its printed output and result as one text."""
    result = await kurpy.api.kurpy_eval(
        code, None, ctx=ctx, context_message=message, extra_variables=extra_variables
    )
    output = (result.output or '').rstrip()
    value = '' if result.result is None else str(result.result)
    return '\n'.join(part for part in (output, value) if part) or None


__all__ = ['code_or_reply', 'get_reply_code', 'run_code']
