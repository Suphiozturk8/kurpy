import itertools
import re
import subprocess
from pathlib import Path
from typing import Any

from kurpy.i18n import t

type JSON = bool | int | float | str | list[JSON] | dict[str, JSON] | None

UNDEFINED = object()
NAME_RGX = re.compile(r'[\w\-]+')
FILENAME_PREFIX = 'kurpy://'

_id_counter = itertools.count(1)


def is_valid_name(name: str) -> bool:
    return bool(NAME_RGX.fullmatch(name))


def run_cmd(args: list[str], cwd: Path | None = None) -> str:
    """Run a command and return its stripped standard output.

    Raises subprocess.CalledProcessError, carrying stderr, on a non-zero exit code.
    """
    result = subprocess.run(
        args,
        capture_output=True,
        cwd=cwd,
        check=True,
        encoding='utf-8',
        errors='replace',
    )
    return result.stdout.strip()


def dot_get(obj: dict, key: str, default: Any = UNDEFINED, *, create: bool = False) -> Any:
    if not key:
        return obj
    current = obj
    parts = key.split('.')
    last = len(parts) - 1
    for index, part in enumerate(parts):
        child = current.get(part, UNDEFINED)
        if child is UNDEFINED:
            if create:
                child = current[part] = {}
            elif default is UNDEFINED:
                raise KeyError(key)
            else:
                return default
        if index != last and not isinstance(child, dict):
            raise ValueError(t('error.not_a_dict', path='.'.join(parts[: index + 1])))
        current = child
    return current


def numid() -> str:
    return f'{next(_id_counter):08d}'


__all__ = [
    'FILENAME_PREFIX',
    'JSON',
    'UNDEFINED',
    'dot_get',
    'is_valid_name',
    'numid',
    'run_cmd',
]
