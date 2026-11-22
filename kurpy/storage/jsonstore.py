import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

from kurpy.i18n import t

logger = logging.getLogger(__name__)

PRIVATE_MODE = 0o600


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, PRIVATE_MODE)
    try:
        if sys.platform != 'win32':
            os.fchmod(descriptor, PRIVATE_MODE)
        with os.fdopen(descriptor, 'wb') as file:
            file.write(data)
        temp.replace(path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return default
    except (OSError, ValueError):
        backup = path.with_name(path.name + '.broken')
        try:
            path.replace(backup)
        except OSError:
            backup = path
        logger.warning(t('log.json_broken', path=path, backup=backup), exc_info=True)
        return default


def save_json(path: Path, data: Any) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2)
    write_atomic(path, text.encode('utf-8'))
