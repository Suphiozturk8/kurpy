import logging
import re

from kurpy.i18n import t
from kurpy.storage.jsonstore import load_json, save_json
from kurpy.system.directories import DATA_DIR

logger = logging.getLogger(__name__)

HISTORY_FILE = DATA_DIR / 'history.json'
MAX_ENTRIES = 50
MAX_CODE_LENGTH = 4000
SENSITIVE_RGX = re.compile(r'\bsecrets\s*\.\s*set\s*\(')

_entries: list[dict] | None = None


def _load() -> list[dict]:
    global _entries
    if _entries is None:
        data = load_json(HISTORY_FILE, [])
        if not isinstance(data, list):
            data = []
        _entries = [e for e in data if isinstance(e, dict) and 'code' in e]
    return _entries


def _save() -> None:
    try:
        save_json(HISTORY_FILE, _load())
    except OSError:
        logger.warning(t('log.history_save_failed'), exc_info=True)


def entries() -> list[dict]:
    return list(reversed(_load()))


def add(code: str, ok: bool) -> None:
    code = code.strip()
    if not code or code.startswith('history') or SENSITIVE_RGX.search(code):
        return
    items = _load()
    items.append({'code': code[:MAX_CODE_LENGTH], 'ok': ok})
    del items[:-MAX_ENTRIES]
    _save()


def clear() -> None:
    _load().clear()
    _save()
