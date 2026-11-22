"""
name: help
origin: kurpy://builtin_module/help
priority: 650
"""

from pyrogram import enums, errors

import kurpy.api
from kurpy import app
from kurpy.api.messages import NO_LINK_PREVIEW
from kurpy.engine import reactions_fix
from kurpy.i18n import help_text, t


async def help(topic: str | None = None):
    message = app.ctx.msg
    if message is None:
        return t('error.message_only')

    if not topic:
        text = help_text.overview_html()
    else:
        resolved = help_text.resolve(str(topic))
        if resolved is None:
            text = help_text.not_found_html(str(topic))
        else:
            kind, target = resolved
            text = {
                'entry': help_text.entry_html,
                'group': help_text.group_html,
                'category': help_text.category_html,
            }[kind](target)

    app.ctx.is_manual_output = True
    await kurpy.api.cancel_initial_edit(message)
    try:
        edited = await app.client.edit_message_text(
            message.chat.id,
            message.id,
            text,
            parse_mode=enums.ParseMode.HTML,
            link_preview_options=NO_LINK_PREVIEW,
        )
    except errors.MessageNotModified:
        return None
    reactions_fix.update_hash(edited, in_memory=False)
    return None


__all__ = ['help']
