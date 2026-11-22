"""
name: variables
origin: kurpy://builtin_module/variables
priority: 960
"""

import asyncio
import builtins
import logging
import pickle
import sys

import kurpy.api
from kurpy.api.config import config
from kurpy.engine import post_eval, results
from kurpy.i18n import t
from kurpy.storage.jsonstore import write_atomic
from kurpy.system import flush
from kurpy.system.directories import DATA_DIR

logger = logging.getLogger('kurpy.features.variables')

VARS_FILE = DATA_DIR / 'vars.pkl'
PREVIEW_LENGTH = 40
SAVE_DELAY = 5.0
BASE_NAMES = set(kurpy.api.variables) | {'vars', 'Out'}

_save_handle = None


def _user_items() -> dict:
    return {
        name: value
        for name, value in kurpy.api.variables.items()
        if name not in BASE_NAMES and not name.startswith('_')
    }


def _size(value) -> str:
    try:
        size = sys.getsizeof(value)
    except TypeError:
        return '?'
    for unit in ('B', 'KB', 'MB'):
        if size < 1024:
            return f'{size:.0f} {unit}'
        size /= 1024
    return f'{size:.1f} GB'


def _preview(value) -> str:
    try:
        text = repr(value).replace('\n', ' ')
    except Exception:
        return '?'
    if len(text) > PREVIEW_LENGTH:
        text = text[:PREVIEW_LENGTH].rstrip() + '...'
    return text


def _write_file(items: dict) -> tuple[int, list[str]]:
    packed = {}
    skipped = []
    for name, value in items.items():
        try:
            packed[name] = pickle.dumps(value)
        except Exception:
            skipped.append(name)
    write_atomic(VARS_FILE, pickle.dumps(packed))
    return len(packed), skipped


def _read_file() -> tuple[int, list[str]]:
    packed = pickle.loads(VARS_FILE.read_bytes())
    loaded = 0
    skipped = []
    for name, data in packed.items():
        try:
            kurpy.api.variables[name] = pickle.loads(data)
            loaded += 1
        except Exception:
            skipped.append(name)
    return loaded, skipped


def _persist_enabled() -> bool:
    return config.flag('core.persist_vars')


def _do_autosave() -> None:
    global _save_handle
    if _save_handle is not None:
        _save_handle.cancel()
        _save_handle = None
    try:
        _write_file(_user_items())
    except OSError:
        logger.warning(t('log.vars_save_failed'), exc_info=True)


def _schedule_autosave() -> None:
    global _save_handle
    if not _persist_enabled() or _save_handle is not None:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    _save_handle = loop.call_later(SAVE_DELAY, _do_autosave)


def _flush_autosave() -> None:
    if _save_handle is not None:
        _do_autosave()


flush.register(_flush_autosave)


class VarsObject:
    def __call__(self, *args):
        if args:
            return builtins.vars(*args)
        return str(self)

    def remove(self, *names) -> str:
        if not names:
            return t('vars.name_needed')
        missing = [str(n) for n in names if str(n) not in _user_items()]
        if missing:
            return t('vars.not_found', name=repr(missing[0]))
        for name in names:
            kurpy.api.variables.pop(str(name), None)
        return t('vars.removed', count=len(names))

    def clear(self) -> str:
        items = _user_items()
        for name in items:
            kurpy.api.variables.pop(name, None)
        return t('vars.cleared', count=len(items))

    def save(self) -> str:
        try:
            saved, skipped = _write_file(_user_items())
        except OSError as e:
            return t('vars.save_failed', reason=e)
        text = t('vars.saved', count=saved)
        if skipped:
            text += '\n' + t('vars.skipped', names=', '.join(skipped))
        return text

    def load(self) -> str:
        if not VARS_FILE.exists():
            return t('vars.no_file')
        try:
            loaded, skipped = _read_file()
        except Exception as e:
            return t('vars.load_failed', reason=e)
        text = t('vars.loaded', count=loaded)
        if skipped:
            text += '\n' + t('vars.skipped', names=', '.join(skipped))
        return text

    def __str__(self):
        items = _user_items()
        if not items:
            return t('vars.empty')
        lines = [
            t(
                'vars.item',
                name=name,
                type=type(value).__name__,
                size=_size(value),
                preview=_preview(value),
            )
            for name, value in sorted(items.items())
        ]
        return t('vars.list', items='\n'.join(lines))

    def __iter__(self):
        return iter(sorted(_user_items()))

    def __len__(self):
        return len(_user_items())

    def __contains__(self, name):
        return name in _user_items()


class OutObject:
    def __getitem__(self, number):
        return results.get(number)

    def __call__(self, count: int = 10) -> str:
        items = results.entries()[-max(1, int(count)) :]
        if not items:
            return t('out.empty')
        lines = [f'{number}: {results.preview(value)}' for number, value in reversed(items)]
        return t('out.list', items='\n'.join(lines))

    def clear(self) -> str:
        results.clear()
        return t('out.cleared')

    def __len__(self):
        return len(results.entries())

    def __iter__(self):
        return iter(value for _, value in results.entries())

    def __str__(self):
        return self()


kurpy.api.variables['vars'] = VarsObject()
kurpy.api.variables['Out'] = OutObject()
post_eval.callbacks['vars'] = _schedule_autosave

if _persist_enabled() and VARS_FILE.exists():
    try:
        _read_file()
    except Exception:
        logger.warning(t('log.vars_load_failed'), exc_info=True)

__all__ = []
