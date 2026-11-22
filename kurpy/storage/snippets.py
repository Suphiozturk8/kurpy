from pathlib import Path

from kurpy.storage.jsonstore import write_atomic
from kurpy.system.directories import DATA_DIR
from kurpy.system.utils import is_valid_name

SNIPPETS_DIR = DATA_DIR / 'snippets'


def _path(name: str) -> Path | None:
    """Return the snippet file, or None if the name could leave the snippets folder."""
    return SNIPPETS_DIR / f'{name}.py' if is_valid_name(name) else None


def names() -> list[str]:
    if not SNIPPETS_DIR.exists():
        return []
    return sorted(p.stem for p in SNIPPETS_DIR.glob('*.py'))


def read(name: str) -> str | None:
    path = _path(name)
    if path is None:
        return None
    try:
        return path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return None


def write(name: str, code: str) -> None:
    path = _path(name)
    if path is None:
        raise ValueError(name)
    write_atomic(path, code.encode('utf-8'))


def delete(name: str) -> bool:
    path = _path(name)
    if path is None:
        return False
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    return True
