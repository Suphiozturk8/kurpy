import ast
import logging
from collections.abc import Awaitable, Callable, Iterator
from typing import Literal

from pyrogram.types import Message

from kurpy.api.utils import try_await
from kurpy.i18n import t

logger = logging.getLogger(__name__)

CodeTransformerRet = str
CodeTransformerFunc = Callable[[str], CodeTransformerRet | Awaitable[CodeTransformerRet]]
AstTransformerRet = ast.AST
AstTransformerFunc = Callable[[ast.AST], AstTransformerRet | Awaitable[AstTransformerRet]]
ExecHookRet = Message | bool | None
ExecHookFunc = Callable[[Message, bool], ExecHookRet | Awaitable[ExecHookRet]]


class _TransformerStore[TF]:
    def __init__(self):
        self._by_name = {}
        self._names = []

    def __iter__(self) -> Iterator[tuple[str, TF]]:
        for name in self._names:
            yield name, self._by_name[name]

    def __repr__(self):
        return f'TransformerStore({dict(self)!r})'

    def __len__(self):
        return len(self._names)

    def __getitem__(self, item: str | int) -> TF | tuple[str, TF]:
        if isinstance(item, int):
            return self._names[item], self._by_name[self._names[item]]
        elif isinstance(item, str):
            return self._by_name[item]
        else:
            raise TypeError(t('error.expected_str_or_int', type=type(item)))

    def __setitem__(self, key: str | int, value: TF | tuple[str, TF]):
        if isinstance(key, int) and isinstance(value, tuple):
            old_name = self._names[key]
            if value[0] != old_name and value[0] in self._by_name:
                raise ValueError(t('error.transformer_exists', name=value[0]))
            self._names[key] = value[0]
            del self._by_name[old_name]
            self._by_name[value[0]] = value[1]
        elif isinstance(key, str) and callable(value):
            if key not in self._by_name:
                self._names.append(key)
            self._by_name[key] = value
        else:
            raise TypeError(t('error.transformer_syntax'))

    def add(self, name: str, func: TF):
        self[name] = func

    def append(self, val: tuple[str, TF]):
        return self.add(*val)

    def remove(self, key: str | int):
        if isinstance(key, str):
            del self._by_name[key]
            self._names.remove(key)
        elif isinstance(key, int):
            del self._by_name[self._names[key]]
            del self._names[key]
        else:
            raise TypeError(t('error.expected_str_or_int', type=type(key)))

    def __delitem__(self, key: str | int):
        self.remove(key)


class CodeTransformerStore(_TransformerStore[CodeTransformerFunc]):
    async def apply(self, code: str) -> str:
        for _, transformer in reversed(self):
            try:
                code = await try_await(transformer, code)
            except Exception:
                logger.exception(t('log.code_transformer_failed', name=transformer))
                raise
        return code


class AstTransformerStore(_TransformerStore[AstTransformerFunc | type[ast.NodeTransformer]]):
    async def apply(self, tree: ast.AST) -> ast.AST:
        for _, transformer in reversed(self):
            try:
                if isinstance(transformer, type) and issubclass(transformer, ast.NodeTransformer):
                    tree = transformer().visit(tree)
                else:
                    tree = await try_await(transformer, tree)
            except Exception:
                logger.exception(t('log.ast_transformer_failed', name=transformer))
                raise
        return tree


class ExecHookStore(_TransformerStore[ExecHookFunc]):
    async def apply(self, message: Message, *, is_edit: bool) -> Message | Literal[False]:
        res = True
        for _, hook in self:
            try:
                hook_ret = await try_await(hook, message, is_edit)
                if isinstance(hook_ret, Message):
                    message = hook_ret
                elif hook_ret is False:
                    res = False
            except Exception:
                logger.exception(t('log.exec_hook_failed', name=hook))
                raise
        if res:
            return message
        return False


code_transformers = CodeTransformerStore()
ast_transformers = AstTransformerStore()
exec_hooks = ExecHookStore()

__all__ = [
    'CodeTransformerFunc',
    'AstTransformerFunc',
    'ExecHookFunc',
    'code_transformers',
    'ast_transformers',
    'exec_hooks',
]
