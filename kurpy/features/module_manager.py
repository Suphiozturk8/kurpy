"""
name: module_manager
origin: kurpy://builtin_module/module_manager
priority: 800
"""

import asyncio
import difflib
import hashlib
import urllib.error
import urllib.request
from dataclasses import dataclass

from pyrogram.types import Message

import kurpy.api
from kurpy import app
from kurpy.api import (
    config,
    confirm,
    download_bytes,
    get_reply_message,
    get_text,
    parse_kurpy_message,
)
from kurpy.api.utils import is_own_message
from kurpy.engine import module_search, module_source, rich_output
from kurpy.engine.modules import (
    DOCSTRING_RGX,
    Module,
    delete_module_file,
    deserialize_module,
    get_module_names,
    get_user_modules,
    serialize_module,
)
from kurpy.i18n import t
from kurpy.system.utils import USER_AGENT, is_valid_name

DOWNLOAD_TIMEOUT = 20.0
PREVIEW_LINES = 12
DIFF_LINES = 30


@dataclass
class GetCodeResult:
    code: str | None = None
    name: str | None = None
    error: str | None = None
    do_eval: bool = False


async def _get_code() -> GetCodeResult:
    message = app.ctx.msg
    msg: Message | None = await get_reply_message(message) if message else None
    if msg is None:
        return GetCodeResult(error=t('modules.reply_or_code'))
    file_name = msg.document.file_name if msg.document else None
    if file_name and file_name.endswith('.py'):
        data, error = await download_bytes(msg, int(config.number('core.max_module_kb') * 1024))
        if error:
            return GetCodeResult(error=error)
        try:
            code = data.decode()
        except UnicodeDecodeError:
            return GetCodeResult(error=t('common.file_invalid'))
        return GetCodeResult(code, file_name.removesuffix('.py'), do_eval=True)
    message_data = parse_kurpy_message(msg)
    if message_data.is_kurpy_message:
        return GetCodeResult(message_data.code, do_eval=not is_own_message(msg))
    if text := get_text(msg):
        return GetCodeResult(text, do_eval=True)
    return GetCodeResult(error=t('error.no_code_in_reply'))


def _download(url: str) -> str:
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    limit = int(config.number('core.max_module_kb') * 1024)
    with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT) as reply:
        data = reply.read(limit + 1 if limit else -1)
    if limit and len(data) > limit:
        raise ValueError(url)
    return data.decode('utf-8')


async def _fetch_first(urls: list[str]) -> tuple[str, str] | None:
    for url in urls:
        try:
            return url, await asyncio.to_thread(_download, url)
        except (OSError, ValueError, urllib.error.URLError):
            continue
    return None


def _digest(code: str) -> str:
    return hashlib.sha256(code.encode('utf-8')).hexdigest()[:12]


def _preview(code: str) -> str:
    lines = code.strip().splitlines()
    shown = '\n'.join(lines[:PREVIEW_LINES])
    if len(lines) > PREVIEW_LINES:
        shown += '\n...'
    return shown


def _diff(old: str, new: str) -> str:
    old_lines = DOCSTRING_RGX.sub('', old).strip().splitlines()
    new_lines = DOCSTRING_RGX.sub('', new).strip().splitlines()
    lines = list(difflib.unified_diff(old_lines, new_lines, 'old', 'new', lineterm='', n=1))
    shown = '\n'.join(lines[:DIFF_LINES])
    if len(lines) > DIFF_LINES:
        shown += '\n...'
    return shown


async def _store_remote(name: str, code: str, url: str) -> str:
    module = deserialize_module(code, name)
    module.name = name
    module.extra['source'] = url
    module.extra['source_sha'] = _digest(code)
    module.save()
    await module.run()
    return module.name


class ModulesObject:
    async def add(
        self,
        name: str | None = None,
        code: str | None = None,
        *,
        do_eval: bool | None = None,
    ) -> str:
        if name is not None:
            name = str(name)

        if code is None:
            code_res = await _get_code()
            if code_res.error:
                return code_res.error
            do_eval = code_res.do_eval if do_eval is None else do_eval
            code = code_res.code
            name = name or code_res.name
        elif do_eval is None:
            do_eval = False

        module = deserialize_module(code, name)
        name = module.name

        if not name:
            return t('modules.name_unknown')

        if not is_valid_name(name):
            return t('modules.name_invalid', name=repr(name))

        async def proceed():
            target = module
            if name in self and target.using_fallback_metadata:
                target = self[name]
                target.code = code
            target.save()

            if do_eval:
                await target.run()

            key = 'modules.added_and_run' if do_eval else 'modules.added'
            return t(key, name=repr(target.name))

        if name in self:
            old = DOCSTRING_RGX.sub('', self[name].code).strip()
            if old != DOCSTRING_RGX.sub('', code).strip():
                pending = confirm.guard(t('confirm.replace_module', name=repr(name)), proceed)
                if pending:
                    return pending
        return await proceed()

    async def install(self, source: str | None = None, name: str | None = None):
        if not source:
            return t('modules.install_usage')
        try:
            urls = module_source.candidate_urls(str(source))
        except ValueError:
            return t('modules.install_invalid', source=repr(source))
        fetched = await _fetch_first(urls)
        if fetched is None:
            return t('modules.install_download_failed', source=repr(source))
        url, code = fetched
        module_name = str(name) if name else module_source.install_name(code, url, str(source))
        if not is_valid_name(module_name):
            return t('modules.name_invalid', name=repr(module_name))

        async def proceed():
            installed = await _store_remote(module_name, code, url)
            return t('modules.installed', name=repr(installed))

        pending = confirm.guard(
            t(
                'confirm.install',
                name=module_name,
                url=url,
                sha=_digest(code),
                preview=_preview(code),
            ),
            proceed,
            always=True,
        )
        return pending if pending else await proceed()

    async def update(self, name: str | None = None):
        changes = []
        for module in get_user_modules():
            source = module.extra.get('source')
            if not source or (name is not None and module.name != str(name)):
                continue
            fetched = await _fetch_first([source])
            if fetched is None:
                continue
            _, code = fetched
            if _digest(code) != module.extra.get('source_sha'):
                changes.append((module.name, source, code, _diff(module.code, code)))
        if not changes:
            return t('modules.update_none')

        async def proceed():
            for module_name, source, code, _ in changes:
                await _store_remote(module_name, code, source)
            return t('modules.updated', names=', '.join(c[0] for c in changes))

        pending = confirm.guard(
            t(
                'confirm.update',
                names=', '.join(f'{n} ({_digest(c)})' for n, _, c, _ in changes),
                diff='\n\n'.join(f'# {n}\n{d}' for n, _, _, d in changes),
            ),
            proceed,
            always=True,
        )
        return pending if pending else await proceed()

    async def search(self, query: str | None = None) -> str:
        try:
            found = await asyncio.to_thread(module_search.fetch, query)
        except (OSError, ValueError) as e:
            return t('modules.search_failed', reason=e)
        if not found:
            return t('modules.search_empty')
        items = '\n'.join(
            t(
                'modules.search_item',
                index=index,
                name=item.name,
                stars=item.stars,
                description=item.description or '-',
            )
            for index, item in enumerate(found, start=1)
        )
        return t('modules.search_list', items=items)

    async def share(self, name: str) -> str | None:
        message = app.ctx.msg
        if message is None:
            return t('error.message_only')
        if name not in self:
            return t('modules.not_found', name=repr(name))
        module = self[name]
        data = serialize_module(module).encode('utf-8')
        if not await rich_output.send_file(message, data, f'{module.name}.py'):
            return t('modules.share_failed', name=repr(name))
        return None

    def remove(self, name) -> str:
        try:
            delete_module_file(name)
        except (FileNotFoundError, ValueError):
            return t('modules.not_found', name=repr(name))
        return t('modules.removed', name=repr(name))

    def __call__(self):
        return str(self)

    def __str__(self):
        lst = '\n'.join(f'{idx + 1}. {mod.name}' for idx, mod in enumerate(get_user_modules()))
        if not lst:
            return t('modules.empty')
        return t('modules.list', items=lst)

    def __iter__(self):
        return (mod.name for mod in get_user_modules())

    def __getitem__(self, mod_name):
        return Module.load(mod_name)

    def __contains__(self, mod_name):
        return mod_name in get_module_names()


kurpy.api.variables['modules'] = ModulesObject()

__all__ = []
