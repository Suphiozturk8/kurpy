"""
name: help
origin: kurpy://builtin_module/help
priority: 650
"""

import html

from pyrogram import errors

import kurpy.api
from kurpy import app
from kurpy.api import config, get_text
from kurpy.api.config import DEFAULTS
from kurpy.api.messages import edit_html
from kurpy.engine import reactions_fix
from kurpy.engine.autodelete import (
    MAX_DELAY,
    MIN_DELAY,
    autodeleter,
    parse_delay,
    text_digest,
)
from kurpy.engine.scheduler import format_span
from kurpy.engine.utils import FALSE_WORDS, TRUE_WORDS
from kurpy.i18n import help_text, t


def auto_delete_enabled() -> bool:
    return config.flag('core.help_auto_delete')


def default_delay() -> float:
    seconds = config.number('core.help_delete_after')
    return min(max(seconds, MIN_DELAY), MAX_DELAY)


def resolve_delay(delete=None) -> float | None:
    if delete is None:
        return default_delay() if auto_delete_enabled() else None
    if isinstance(delete, bool):
        return default_delay() if delete else None
    word = str(delete).strip().lower()
    if word in FALSE_WORDS:
        return None
    if word in TRUE_WORDS:
        return default_delay()
    return parse_delay(delete)


def _invalid(value) -> str:
    return t('help.timer_invalid', value=repr(value), min=f'{MIN_DELAY:g}', max=f'{MAX_DELAY:g}')


def _state() -> str:
    return t('common.on' if auto_delete_enabled() else 'common.off')


def _render(topic) -> str:
    if not topic:
        return help_text.overview_html()
    topic = str(topic)
    resolved = help_text.resolve(topic)
    if resolved is not None:
        kind, target = resolved
        return {
            'entry': help_text.entry_html,
            'group': help_text.group_html,
            'category': help_text.category_html,
        }[kind](target)
    found = help_text.search(topic)
    if found:
        return help_text.search_html(topic, found)
    return help_text.not_found_html(topic)


def _with_notice(text: str, delay: float | None) -> str:
    if delay is None:
        return text
    notice = html.escape(t('help.delete_notice', delay=format_span(delay)))
    return f'{text}\n\n<i>{notice}</i>'


class HelpObject:
    async def __call__(self, topic: str | None = None, delete=None):
        message = app.ctx.msg
        if message is None:
            return t('error.message_only')
        try:
            delay = resolve_delay(delete)
        except ValueError:
            return _invalid(delete)

        text = _with_notice(_render(topic), delay)
        app.ctx.is_manual_output = True
        await kurpy.api.cancel_initial_edit(message)
        edited = None
        try:
            edited = await edit_html(message, text)
        except errors.MessageNotModified:
            pass
        else:
            reactions_fix.update_hash(edited, in_memory=False)
        if delay is not None:
            shown = edited if edited is not None else message
            autodeleter.schedule(message.chat.id, message.id, delay, text_digest(get_text(shown)))
        return None

    def timer(self, value=None, reset: bool = False) -> str:
        if reset:
            config.unset('core.help_auto_delete')
            config.unset('core.help_delete_after')
            return t('help.timer_reset', state=_state(), delay=format_span(default_delay()))
        if value is None:
            return t(
                'help.timer_status',
                state=_state(),
                delay=format_span(default_delay()),
                default=format_span(DEFAULTS['core.help_delete_after']),
            )
        word = str(value).strip().lower()
        if isinstance(value, bool) or word in TRUE_WORDS or word in FALSE_WORDS:
            enabled = value if isinstance(value, bool) else word in TRUE_WORDS
            config.set('core.help_auto_delete', enabled)
            key = 'help.timer_on' if enabled else 'help.timer_off'
            return t(key, delay=format_span(default_delay()))
        try:
            seconds = parse_delay(value)
        except ValueError:
            return _invalid(value)
        config.set('core.help_delete_after', int(seconds) if seconds.is_integer() else seconds)
        return t('help.timer_delay_set', delay=format_span(seconds), state=_state())


autodeleter.start()
kurpy.api.variables['help'] = HelpObject()

__all__ = []
