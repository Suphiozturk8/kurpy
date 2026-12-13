"""
name: alias
origin: kurpy://builtin_module/alias
priority: 900
"""

import builtins
import contextvars
import keyword
import logging

import kurpy.api
from kurpy import app
from kurpy.api import confirm
from kurpy.api.code_tools import code_or_reply, run_code
from kurpy.i18n import t
from kurpy.storage import aliases as store

logger = logging.getLogger('kurpy.features.alias')

MAX_DEPTH = 5
RESERVED_NAMES = ('args', 'msg', 'orig', 'ctx', 'client', 'exc')
DEPTH = contextvars.ContextVar('alias_depth', default=0)
registered: set[str] = set()


class AliasFunction:
    def __init__(self, name: str, code: str):
        self.name = name
        self.code = code

    async def __call__(self, *args):
        depth = DEPTH.get()
        if depth >= MAX_DEPTH:
            return t('alias.too_deep', name=self.name)
        token = DEPTH.set(depth + 1)
        try:
            return await run_code(self.code, app.ctx.msg, {'args': list(args)})
        finally:
            DEPTH.reset(token)


def _is_reserved(name: str) -> bool:
    if name in registered:
        return False
    return (
        keyword.iskeyword(name)
        or name in RESERVED_NAMES
        or hasattr(builtins, name)
        or name in kurpy.api.variables
        or name in kurpy.api.constants
    )


def _register(name: str, code: str) -> None:
    kurpy.api.variables[name] = AliasFunction(name, code)
    registered.add(name)


class AliasObject:
    async def add(self, name: str | None = None, code: str | None = None) -> str:
        if not name:
            return t('alias.name_needed')
        name = str(name)
        if not name.isidentifier() or keyword.iskeyword(name):
            return t('alias.name_invalid', name=repr(name))
        if _is_reserved(name):
            return t('alias.name_reserved', name=repr(name))
        code, error = await code_or_reply(code, app.ctx.msg, 'common.reply_or_code')
        if error:
            return error

        async def proceed():
            aliases = store.load()
            aliases[name] = code
            store.save(aliases)
            _register(name, code)
            return t('alias.added', name=name)

        current = store.load().get(name)
        if current is not None and current != code:
            pending = confirm.guard(t('confirm.replace_alias', name=repr(name)), proceed)
            if pending:
                return pending
        return await proceed()

    def remove(self, name: str) -> str:
        name = str(name)
        aliases = store.load()
        if name not in aliases:
            return t('alias.not_found', name=repr(name))
        del aliases[name]
        store.save(aliases)
        if name in registered:
            registered.discard(name)
            kurpy.api.variables.pop(name, None)
        return t('alias.removed', name=repr(name))

    def show(self, name: str) -> str:
        code = store.load().get(str(name))
        if code is None:
            return t('alias.not_found', name=repr(name))
        return code.rstrip()

    def __call__(self):
        return str(self)

    def __str__(self):
        aliases = store.load()
        if not aliases:
            return t('alias.empty')
        return t('alias.list', items='\n'.join(f'{name}()' for name in sorted(aliases)))

    def __iter__(self):
        return iter(sorted(store.load()))

    def __contains__(self, name):
        return name in store.load()


for _name, _code in store.load().items():
    if _is_reserved(_name):
        logger.warning(t('log.alias_conflict', name=repr(_name)))
    else:
        _register(_name, _code)

kurpy.api.variables['alias'] = AliasObject()

__all__ = []
