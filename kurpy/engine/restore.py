import io
import re
import stat
import zipfile
from pathlib import PurePosixPath

import yaml

from kurpy.api import config
from kurpy.i18n import t
from kurpy.storage.jsonstore import write_atomic
from kurpy.system.directories import DATA_DIR

SKIPPED_DIRS = {'workdir', 'downloads', '__pycache__'}
SKIPPED_SUFFIXES = ('.session', '.session-journal', '.log', '.log.1')
SKIPPED_NAMES = {'secrets.json', 'vars.pkl'}
KEPT_CREDENTIALS = ('api_id', 'api_hash', 'proxy')
MAX_RESTORE_BYTES = 50 * 1024 * 1024
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_UNPACKED_BYTES = 100 * 1024 * 1024
MAX_ENTRIES = 2000
DRIVE_RGX = re.compile(r'^[A-Za-z]:')


def build_archive() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(DATA_DIR.rglob('*')):
            relative = path.relative_to(DATA_DIR)
            if not path.is_file() or SKIPPED_DIRS & set(relative.parts):
                continue
            if path.name.endswith(SKIPPED_SUFFIXES) or path.name in SKIPPED_NAMES:
                continue
            archive.write(path, relative.as_posix())
    return buffer.getvalue()


def _safe_path(name: str) -> PurePosixPath | None:
    path = PurePosixPath(name)
    if '\\' in name or DRIVE_RGX.match(name) or path.is_absolute():
        return None
    if '..' in path.parts or not path.parts:
        return None
    return path


def read_archive(data: bytes) -> tuple[list[tuple[PurePosixPath, bytes]], list[str]]:
    files: list[tuple[PurePosixPath, bytes]] = []
    skipped: list[str] = []
    total = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_UNPACKED_BYTES:
            raise ValueError('archive too large')
        for info in infos:
            if info.is_dir():
                continue
            path = _safe_path(info.filename)
            if (
                path is None
                or stat.S_ISLNK(info.external_attr >> 16)
                or SKIPPED_DIRS & set(path.parts)
                or path.name.endswith(SKIPPED_SUFFIXES)
                or path.name in SKIPPED_NAMES
                or info.file_size > MAX_FILE_BYTES
            ):
                skipped.append(info.filename)
                continue
            with archive.open(info) as file:
                content = file.read(MAX_FILE_BYTES + 1)
            if len(content) > MAX_FILE_BYTES:
                skipped.append(info.filename)
                continue
            total += len(content)
            if total > MAX_UNPACKED_BYTES:
                raise ValueError('archive too large')
            files.append((path, content))
    return files, skipped


def _restore_config(raw: bytes) -> bool:
    try:
        restored = yaml.safe_load(raw.decode('utf-8'))
    except (UnicodeDecodeError, yaml.YAMLError):
        return False
    if not isinstance(restored, dict):
        return False
    core = restored.get('core')
    if not isinstance(core, dict):
        core = restored['core'] = {}
    for key in KEPT_CREDENTIALS:
        current = config.get(f'core.{key}')
        if current is None:
            core.pop(key, None)
        else:
            core[key] = current
    config.set(None, restored)
    return True


def apply_restore(files: list[tuple[PurePosixPath, bytes]], skipped: list[str]) -> str:
    written = 0
    root = DATA_DIR.resolve()
    broken_config = False
    for path, content in files:
        if path.as_posix() == 'config.yml':
            if _restore_config(content):
                written += 1
            else:
                broken_config = True
            continue
        target = DATA_DIR.joinpath(*path.parts)
        if not target.resolve().is_relative_to(root):
            skipped.append(path.as_posix())
            continue
        write_atomic(target, content)
        written += 1
    lines = [t('restore.done', count=written)]
    if broken_config:
        lines.append(t('restore.config_invalid'))
    if skipped:
        lines.append(t('common.skipped', names=', '.join(skipped[:10])))
    return '\n'.join(lines)


__all__ = ['apply_restore', 'build_archive', 'read_archive']
