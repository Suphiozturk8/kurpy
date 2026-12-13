"""
name: secrets
origin: kurpy://builtin_module/secrets
priority: 835
"""

import logging
import secrets as stdlib_secrets

from pyrogram import errors

import kurpy.api
from kurpy import app
from kurpy.api import confirm
from kurpy.api.messages import respond
from kurpy.api.module_proxy import CallableModule
from kurpy.i18n import t
from kurpy.storage import secrets as store

logger = logging.getLogger('kurpy.features.secrets')


class SecretsObject(CallableModule):
    async def set(self, name: str | None = None, value=None):
        if not name or value is None:
            return t('secrets.usage')
        name = str(name)
        if not name.isidentifier():
            return t('secrets.name_invalid', name=repr(name))
        value = str(value)
        message = app.ctx.msg

        async def proceed():
            store.put(name, value)
            store.release(name)
            if message is not None and not await self._delete(message):
                return t('secrets.delete_failed', name=name)
            return t('secrets.saved', name=name)

        current = store.get(name)
        if current is not None and current != value:
            store.hold(name, value, confirm.TTL_SECONDS + 5)
            question = confirm.guard(t('confirm.replace_secret', name=repr(name)), proceed)
            if question:
                return question
            store.release(name)
        store.put(name, value)
        if message is None:
            return t('secrets.saved', name=name)
        app.ctx.is_manual_output = True
        if await self._delete(message):
            await respond(message, t('secrets.saved', name=name))
        else:
            await respond(message, t('secrets.delete_failed', name=name))
        return None

    async def _delete(self, message) -> bool:
        try:
            await message.delete()
        except errors.RPCError:
            logger.warning(t('log.secret_delete_failed'), exc_info=True)
            return False
        return True

    def get(self, name: str, default=None):
        return store.get(str(name), default)

    def remove(self, name: str) -> str:
        if not store.delete(str(name)):
            return t('secrets.not_found', name=repr(name))
        return t('secrets.removed', name=repr(name))

    def __getitem__(self, name):
        value = store.get(str(name))
        if value is None:
            raise KeyError(name)
        return value

    def __getattr__(self, name):
        value = store.get(name) if not name.startswith('__') else None
        if value is not None:
            return value
        return super().__getattr__(name)

    def __contains__(self, name):
        return name in store.names()

    def __iter__(self):
        return iter(store.names())

    def __call__(self):
        return str(self)

    def __str__(self):
        names = store.names()
        if not names:
            return t('secrets.empty')
        return t('secrets.list', items='\n'.join(f'{i}. {n}' for i, n in enumerate(names, 1)))


kurpy.api.variables['secrets'] = SecretsObject(stdlib_secrets)

__all__ = []
