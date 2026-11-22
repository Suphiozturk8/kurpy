"""
name: files
origin: kurpy://builtin_module/files
priority: 645
"""

import os
from pathlib import Path

import kurpy.api
from kurpy import app
from kurpy.api import confirm, get_reply_message, resolve_chat, resolve_message
from kurpy.api.workspace import workspace
from kurpy.i18n import t
from kurpy.system.directories import DATA_DIR

DOWNLOADS_DIR = DATA_DIR / 'downloads'


def _progress(label: str):
    return kurpy.api.variables['progress_callback'](label)


async def upload(path: str, caption: str | None = None, delete: bool = False, chat=None):
    message = app.ctx.msg
    if chat is None:
        if message is None:
            return t('error.message_only')
        chat_id, thread = message.chat.id, message.message_thread_id
    else:
        found = await resolve_chat(chat)
        if found is None:
            return t('info.not_found', value=repr(chat))
        chat_id = found.id
        same = message is not None and message.chat.id == chat_id
        thread = message.message_thread_id if same else None
    path = str(workspace.resolve(path))
    if not os.path.exists(path):
        return t('files.missing', path=path)
    if not os.path.isfile(path):
        return t('files.not_file', path=path)
    await app.client.send_document(
        chat_id,
        path,
        caption=caption,
        message_thread_id=thread,
        progress=_progress(t('files.uploading')),
    )
    if not delete:
        return None
    try:
        os.remove(path)
    except OSError as e:
        return t('files.delete_failed', path=path, reason=e)
    return t('files.uploaded_deleted', path=path)


async def download(target=None, name: str | None = None):
    message = app.ctx.msg
    if target is None:
        if message is None:
            return t('error.message_only')
        source = await get_reply_message(message)
        if source is None:
            return t('files.reply_needed')
    else:
        source = await resolve_message(target, message)
        if source is None:
            return t('files.message_not_found', value=repr(target))
    if not source.media:
        return t('files.no_media')
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    file_name = str(DOWNLOADS_DIR) + os.sep
    if name:
        safe = Path(str(name)).name
        if not safe:
            return t('files.name_invalid', value=repr(name))
        file_name = str(DOWNLOADS_DIR / safe)
    path = await app.client.download_media(
        source,
        file_name=file_name,
        progress=_progress(t('files.downloading')),
    )
    if not path:
        return t('files.download_failed')
    return t('files.downloaded', path=path)


SIZE_UNITS = ('B', 'KB', 'MB', 'GB')


def _format_size(size: float) -> str:
    for unit in SIZE_UNITS[:-1]:
        if size < 1024:
            return f'{size:.0f} {unit}' if unit == 'B' else f'{size:.1f} {unit}'
        size /= 1024
    return f'{size:.1f} {SIZE_UNITS[-1]}'


def _downloaded_files() -> list[Path]:
    if not DOWNLOADS_DIR.is_dir():
        return []
    files = [path for path in DOWNLOADS_DIR.iterdir() if path.is_file()]
    return sorted(files, key=lambda path: path.stat().st_mtime, reverse=True)


def _find_download(ref) -> Path | None:
    files = _downloaded_files()
    if isinstance(ref, int) and not isinstance(ref, bool):
        return files[ref - 1] if 1 <= ref <= len(files) else None
    name = str(ref)
    return next((path for path in files if path.name == name), None)


class DownloadsObject:
    def __call__(self):
        files = _downloaded_files()
        if not files:
            return t('downloads.empty')
        items = '\n'.join(
            t(
                'downloads.item',
                index=index,
                name=path.name,
                size=_format_size(path.stat().st_size),
            )
            for index, path in enumerate(files, start=1)
        )
        return t('downloads.list', items=items)

    def remove(self, ref):
        path = _find_download(ref)
        if path is None:
            return t('downloads.invalid', value=repr(ref))
        try:
            path.unlink()
        except OSError as e:
            return t('files.delete_failed', path=path.name, reason=e)
        return t('downloads.removed', name=path.name)

    def clear(self):
        if _downloaded_files():

            async def again():
                return self.clear()

            pending = confirm.guard(t('confirm.downloads', count=len(self)), again)
            if pending:
                return pending
        removed = 0
        for path in _downloaded_files():
            try:
                path.unlink()
            except OSError as e:
                return t('files.delete_failed', path=path.name, reason=e)
            removed += 1
        return t('downloads.cleared', count=removed)

    def __getitem__(self, ref):
        path = _find_download(ref)
        if path is None:
            raise KeyError(ref)
        return str(path)

    def __iter__(self):
        return (path.name for path in _downloaded_files())

    def __len__(self):
        return len(_downloaded_files())

    def __str__(self):
        return self()


kurpy.api.variables['downloads'] = DownloadsObject()

__all__ = ['download', 'upload']
