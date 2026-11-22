"""
name: snippets
origin: kurpy://builtin_module/snippets
priority: 820
"""

import io
import zipfile
from pathlib import PurePosixPath

import kurpy.api
from kurpy import app
from kurpy.api import config, get_reply_message
from kurpy.api.code_tools import code_or_reply, run_code
from kurpy.engine import rich_output
from kurpy.i18n import t
from kurpy.storage import snippets as store
from kurpy.system.utils import is_valid_name

MAX_ARCHIVE_ENTRIES = 1000
MAX_UPLOAD_FACTOR = 8


class SnippetsObject:
    async def save(self, name: str | None = None, code: str | None = None) -> str:
        if not name:
            return t('snippets.name_needed')
        name = str(name)
        if not is_valid_name(name):
            return t('snippets.name_invalid', name=repr(name))
        code, error = await code_or_reply(code, app.ctx.msg, 'snippets.reply_or_code')
        if error:
            return error
        store.write(name, code)
        return t('snippets.saved', name=repr(name))

    async def run(self, name: str, *args, **kwargs):
        code = store.read(str(name))
        if code is None:
            return t('snippets.not_found', name=repr(name))
        return await run_code(code, app.ctx.msg, {'args': list(args), 'kwargs': kwargs})

    async def export(self, name: str | None = None):
        message = app.ctx.msg
        if message is None:
            return t('error.message_only')
        if name is None:
            names = store.names()
            if not names:
                return t('snippets.empty')
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
                for item in names:
                    archive.writestr(f'{item}.py', store.read(item) or '')
            data, filename = buffer.getvalue(), 'snippets.zip'
        else:
            code = store.read(str(name))
            if code is None:
                return t('snippets.not_found', name=repr(name))
            data, filename = code.encode('utf-8'), f'{name}.py'
        if not await rich_output.send_file(message, data, filename):
            return t('snippets.export_failed')
        return t('snippets.exported', name=filename)

    async def load(self, name: str | None = None):
        message = app.ctx.msg
        replied = await get_reply_message(message) if message else None
        if replied is None or not replied.document:
            return t('snippets.load_reply')
        file_name = replied.document.file_name or ''
        size = replied.document.file_size or 0
        max_bytes = int(config.number('core.max_module_kb') * 1024)
        if max_bytes and size > max_bytes * MAX_UPLOAD_FACTOR:
            return t('snippets.load_too_large')
        data = await app.client.download_media(replied, in_memory=True)
        raw = data.getvalue()
        entries: dict[str, str] = {}
        skipped: list[str] = []
        try:
            if file_name.endswith('.py'):
                entries[str(name) if name else file_name[:-3]] = raw.decode('utf-8')
            elif file_name.endswith('.zip'):
                with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                    infos = archive.infolist()[:MAX_ARCHIVE_ENTRIES]
                    skipped.extend(
                        PurePosixPath(extra.filename).name
                        for extra in archive.infolist()[MAX_ARCHIVE_ENTRIES:]
                        if not extra.is_dir()
                    )
                    for info in infos:
                        base = PurePosixPath(info.filename).name
                        if info.is_dir() or not base.endswith('.py'):
                            continue
                        if max_bytes and info.file_size > max_bytes:
                            skipped.append(base)
                            continue
                        entries[base[:-3]] = archive.read(info).decode('utf-8')
            else:
                return t('snippets.load_type')
        except (UnicodeDecodeError, zipfile.BadZipFile):
            return t('snippets.load_invalid')
        saved = []
        for item, code in entries.items():
            if not is_valid_name(item) or (max_bytes and len(code) > max_bytes):
                skipped.append(item)
                continue
            store.write(item, code)
            saved.append(item)
        if not saved:
            return t('snippets.load_none')
        text = t('snippets.loaded', count=len(saved), names=', '.join(saved))
        if skipped:
            text += '\n' + t('snippets.load_skipped', names=', '.join(skipped))
        return text

    def show(self, name: str) -> str:
        code = store.read(str(name))
        if code is None:
            return t('snippets.not_found', name=repr(name))
        return code.rstrip()

    def remove(self, name: str) -> str:
        if not store.delete(str(name)):
            return t('snippets.not_found', name=repr(name))
        return t('snippets.removed', name=repr(name))

    def __call__(self):
        return str(self)

    def __str__(self):
        names = store.names()
        if not names:
            return t('snippets.empty')
        items = '\n'.join(f'{index}. {name}' for index, name in enumerate(names, start=1))
        return t('snippets.list', items=items)

    def __iter__(self):
        return iter(store.names())

    def __contains__(self, name):
        return name in store.names()


kurpy.api.variables['snippets'] = SnippetsObject()

__all__ = []
