"""
name: 'on'
origin: kurpy://builtin_module/on
priority: 915
"""

import re

import kurpy.api
from kurpy import app
from kurpy.api import confirm
from kurpy.api.code_tools import code_or_reply
from kurpy.engine.scheduler import format_last_run
from kurpy.engine.triggers import MEDIA_KINDS, Trigger, manager
from kurpy.i18n import t
from kurpy.system.utils import is_valid_name


manager.load()


def _label(trigger: Trigger) -> str:
    if trigger.kind in ('message', 'edited') and trigger.pattern:
        return f'{trigger.kind} /{trigger.pattern}/'
    return trigger.kind


def _state(trigger: Trigger) -> str:
    return t('every.state_active') if trigger.enabled else t('every.state_paused')


DEFINITION_FIELDS = ('kind', 'code', 'pattern', 'chat', 'cooldown', 'user', 'media')


class OnObject:
    async def _add(
        self, kind, name, code, pattern=None, chat=None, cooldown=1.0, user=None, media=None
    ):
        if not name:
            return t('on.name_needed')
        name = str(name)
        if not is_valid_name(name):
            return t('on.name_invalid', name=repr(name))
        if kind == 'message' and not pattern:
            return t('on.pattern_needed')
        if kind in ('message', 'edited') and pattern:
            try:
                re.compile(str(pattern))
            except re.error as e:
                return t('on.pattern_invalid', reason=e)
        try:
            cooldown = float(cooldown)
        except (TypeError, ValueError):
            cooldown = -1.0
        if cooldown < 0:
            return t('on.cooldown_invalid')
        if media is not None:
            media = str(media).lower()
            if media not in MEDIA_KINDS:
                return t('on.media_invalid', value=repr(media), choices=', '.join(MEDIA_KINDS))
        code, error = await code_or_reply(code, app.ctx.msg, 'error.code_or_reply')
        if error:
            return error
        trigger = Trigger(
            name=name,
            kind=kind,
            code=code,
            pattern=str(pattern) if pattern else None,
            chat=chat,
            cooldown=cooldown,
            user=user,
            media=media,
        )

        async def proceed():
            replaced = manager.add(trigger)
            return t('on.replaced' if replaced else 'on.added', name=repr(name))

        current = manager.triggers.get(name)
        if current is not None and any(
            getattr(current, field) != getattr(trigger, field) for field in DEFINITION_FIELDS
        ):
            pending = confirm.guard(t('confirm.replace_trigger', name=repr(name)), proceed)
            if pending:
                return pending
        return await proceed()

    async def message(
        self, name=None, pattern=None, code=None, chat=None, cooldown=1.0, user=None, media=None
    ):
        return await self._add('message', name, code, pattern, chat, cooldown, user, media)

    async def mention(self, name=None, code=None, chat=None, cooldown=1.0, user=None, media=None):
        return await self._add('mention', name, code, None, chat, cooldown, user, media)

    async def reply(self, name=None, code=None, chat=None, cooldown=1.0, user=None, media=None):
        return await self._add('reply', name, code, None, chat, cooldown, user, media)

    async def edited(
        self, name=None, code=None, pattern=None, chat=None, cooldown=1.0, user=None, media=None
    ):
        return await self._add('edited', name, code, pattern, chat, cooldown, user, media)

    async def deleted(self, name=None, code=None, chat=None, cooldown=1.0):
        return await self._add('deleted', name, code, None, chat, cooldown)

    async def joined(self, name=None, code=None, chat=None, cooldown=1.0, user=None):
        return await self._add('joined', name, code, None, chat, cooldown, user)

    def remove(self, name: str) -> str:
        if not manager.remove(str(name)):
            return t('on.not_found', name=repr(name))
        return t('on.removed', name=repr(name))

    def pause(self, name: str) -> str:
        if not manager.set_enabled(str(name), False):
            return t('on.not_found', name=repr(name))
        return t('on.paused', name=repr(name))

    def resume(self, name: str) -> str:
        if not manager.set_enabled(str(name), True):
            return t('on.not_found', name=repr(name))
        return t('on.resumed', name=repr(name))

    def show(self, name: str) -> str:
        trigger = manager.triggers.get(str(name))
        if trigger is None:
            return t('on.not_found', name=repr(name))
        return t(
            'on.show',
            name=trigger.name,
            kind=_label(trigger),
            state=_state(trigger),
            chat=trigger.chat if trigger.chat is not None else t('on.any_chat'),
            user=trigger.user if trigger.user is not None else t('on.any_user'),
            media=trigger.media if trigger.media is not None else t('on.any_media'),
            runs=trigger.runs,
            last=format_last_run(trigger.last_run),
            error=trigger.last_error or t('common.none'),
            code=trigger.code.rstrip(),
        )

    def __call__(self):
        return str(self)

    def __str__(self):
        if not manager.triggers:
            return t('on.empty')
        items = [
            t(
                'on.item',
                index=index,
                name=trigger.name,
                kind=_label(trigger),
                state=_state(trigger),
            )
            for index, trigger in enumerate(manager.triggers.values(), start=1)
        ]
        return t('on.list', items='\n'.join(items))

    def __iter__(self):
        return iter(list(manager.triggers))

    def __contains__(self, name):
        return name in manager.triggers


kurpy.api.variables['on'] = OnObject()

__all__ = []
