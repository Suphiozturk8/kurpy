"""
name: history
origin: kurpy://builtin_module/history
priority: 810
"""

import kurpy.api
from kurpy import app
from kurpy.api.code_tools import run_code
from kurpy.i18n import t
from kurpy.storage import history as store

LIST_SIZE = 10
PREVIEW_LENGTH = 60


def _preview(code: str) -> str:
    first = code.splitlines()[0]
    if len(first) > PREVIEW_LENGTH or '\n' in code:
        first = first[:PREVIEW_LENGTH].rstrip() + '...'
    return first


def _line(index: int, item: dict) -> str:
    return f'{index}. {_preview(item["code"])}' + ('' if item['ok'] else t('history.failed_mark'))


class HistoryObject:
    def list(self, count: int = LIST_SIZE) -> str:
        items = store.entries()[: max(1, int(count))]
        if not items:
            return t('history.empty')
        lines = [_line(index, item) for index, item in enumerate(items, start=1)]
        return t('history.list', items='\n'.join(lines))

    def search(self, query: str | None = None) -> str:
        if not query or not str(query).strip():
            return t('history.search_usage')
        word = str(query).strip().lower()
        hits = [
            _line(index, item)
            for index, item in enumerate(store.entries(), start=1)
            if word in item['code'].lower()
        ]
        if not hits:
            return t('history.search_none', query=repr(str(query)))
        return t('history.search_list', query=repr(str(query)), items='\n'.join(hits[:LIST_SIZE]))

    async def run(self, index: int = 1):
        items = store.entries()
        try:
            position = int(index)
            item = items[position - 1] if position >= 1 else None
        except (TypeError, ValueError, IndexError):
            item = None
        if item is None:
            return t('history.invalid', value=repr(index))
        return await run_code(item['code'], app.ctx.msg)

    def clear(self) -> str:
        store.clear()
        return t('history.cleared')

    def __call__(self, count: int = LIST_SIZE) -> str:
        return self.list(count)

    def __str__(self):
        return self.list()


kurpy.api.variables['history'] = HistoryObject()

__all__ = []
