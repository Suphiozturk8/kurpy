"""
name: ai
origin: kurpy://builtin_module/ai
priority: 870
"""

import asyncio
import os
import threading
import urllib.error

import kurpy.api
from kurpy import app
from kurpy.api import config, confirm, get_reply_message, get_text
from kurpy.api.code_tools import run_code
from kurpy.api.config import DEFAULTS
from kurpy.engine import ai_client
from kurpy.engine.ai_client import Provider
from kurpy.engine.eval_message import OUTPUT_FILE_THRESHOLD
from kurpy.engine.utils import last_traceback
from kurpy.i18n import t
from kurpy.storage import history as history_store
from kurpy.storage import secrets as secret_store

NO_CHAT = 0
CODE_PREVIEW = 1500
CONFIRM_ROOM = 200

_memory: dict[int, list[tuple[str, str]]] = {}


def _provider() -> Provider:
    name = str(config.get('ai.provider') or DEFAULTS['ai.provider']).lower()
    model = config.get('ai.model')
    if not model and name == 'anthropic':
        model = DEFAULTS['ai.model']
    base = str(config.get('ai.base_url') or '') or ai_client.BASE_URLS.get(
        name, ai_client.BASE_URLS['openai']
    )
    return Provider(
        name=name,
        model=str(model) if model else None,
        base_url=base.rstrip('/'),
        max_tokens=int(config.number('ai.max_tokens')) or DEFAULTS['ai.max_tokens'],
    )


def _api_key(provider: Provider) -> str | None:
    name = provider.key_name
    if name is None:
        return ''
    return secret_store.get(name) or os.environ.get(name) or None


def _chat_id() -> int:
    message = app.ctx.msg
    return message.chat.id if message else NO_CHAT


def _history(chat: int) -> list[dict]:
    limit = int(config.number('ai.memory'))
    if not limit:
        return []
    messages = []
    for question, answer in _memory.get(chat, [])[-limit:]:
        messages.append({'role': 'user', 'content': question})
        messages.append({'role': 'assistant', 'content': answer})
    return messages


def _remember(chat: int, question: str, answer: str) -> None:
    limit = int(config.number('ai.memory'))
    if not limit:
        _memory.pop(chat, None)
        return
    _memory.setdefault(chat, []).append((question, answer))
    del _memory[chat][:-limit]


async def _stream(provider: Provider, key: str, messages: list[dict]) -> str:
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()
    stop = threading.Event()

    def worker() -> None:
        try:
            for piece in ai_client.stream(provider, key, t('ai.system'), messages):
                if stop.is_set():
                    return
                loop.call_soon_threadsafe(queue.put_nowait, piece)
            loop.call_soon_threadsafe(queue.put_nowait, None)
        except Exception as error:
            loop.call_soon_threadsafe(queue.put_nowait, error)

    task = asyncio.create_task(asyncio.to_thread(worker))
    parts: list[str] = []
    try:
        while (item := await queue.get()) is not None:
            if isinstance(item, Exception):
                raise item
            parts.append(item)
            print(item, end='')
    finally:
        stop.set()
        if task.done():
            await task
    return ''.join(parts)


def _failure(error: Exception) -> str:
    if isinstance(error, urllib.error.HTTPError):
        details = error.read().decode('utf-8', errors='replace')[:300]
        return t('ai.http_error', status=error.code, details=details)
    if isinstance(error, OSError):
        return t('ai.network_error', reason=getattr(error, 'reason', None) or error)
    return t('ai.bad_response')


async def _complete(prompt: str, chat: int = NO_CHAT, *, allow_stream: bool = True):
    provider = _provider()
    if provider.model is None:
        return t('ai.model_needed', provider=provider.name), ''
    key = _api_key(provider)
    if key is None:
        return t('ai.no_key', name=provider.key_name), ''
    prompt = secret_store.redact(prompt)
    messages = [*_history(chat), {'role': 'user', 'content': prompt}]
    try:
        if allow_stream and config.flag('ai.stream'):
            answer = await _stream(provider, key, messages)
        else:
            answer = await asyncio.to_thread(
                ai_client.complete, provider, key, t('ai.system'), messages
            )
    except (urllib.error.URLError, OSError, KeyError, IndexError, TypeError, ValueError) as e:
        return _failure(e), ''
    answer = answer.strip()
    if not answer:
        return t('ai.empty_answer'), ''
    _remember(chat, prompt, answer)
    streamed = allow_stream and config.flag('ai.stream')
    return (None if streamed else answer), answer


def _clip(text: str) -> str:
    limit = int(config.number('ai.max_context'))
    return text[:limit] if limit else text


class AskObject:
    async def __call__(self, question=None):
        message = app.ctx.msg
        replied = await get_reply_message(message) if message else None
        context = _clip(get_text(replied)) if replied else ''
        if not question and not context:
            return t('ai.usage')
        prompt = t('ai.context_prompt', context=context) + '\n\n' if context else ''
        prompt += str(question) if question else t('ai.default_question')
        shown, _ = await _complete(prompt, _chat_id())
        return shown

    def reset(self) -> str:
        _memory.pop(_chat_id(), None)
        return t('ai.memory_cleared')

    async def models(self) -> str:
        provider = _provider()
        key = _api_key(provider)
        if key is None:
            return t('ai.no_key', name=provider.key_name)
        try:
            names = await asyncio.to_thread(ai_client.models, provider, key)
        except (urllib.error.URLError, OSError, KeyError, IndexError, TypeError, ValueError) as e:
            return _failure(e)
        if not names:
            return t('ai.models_none', provider=provider.name)
        items = '\n'.join(
            f'{name}{t("ai.models_current") if name == provider.model else ""}' for name in names
        )
        return t('ai.models_list', provider=provider.name, items=items)


async def fix(apply: bool = False):
    full = last_traceback['full']
    failed = next((e for e in history_store.entries() if not e['ok']), None)
    if not full or failed is None:
        return t('ai.nothing_to_fix')
    if apply and app.ctx.msg is None:
        return t('error.message_only')
    prompt = t('ai.fix_prompt', code=failed['code'], error=full)
    if apply:
        prompt += '\n\n' + t('ai.fix_apply_hint')
    shown, answer = await _complete(prompt, allow_stream=not apply)
    if not apply or not answer:
        return shown
    code = ai_client.extract_code(answer)
    if code is None:
        return f'{shown}\n\n{t("ai.fix_no_code")}'

    async def proceed():
        token = confirm.confirmed.set(False)
        try:
            return await run_code(code, app.ctx.msg)
        finally:
            confirm.confirmed.reset(token)

    visible = len(shown) + CONFIRM_ROOM <= OUTPUT_FILE_THRESHOLD
    question = (
        t('ai.fix_confirm_short') if visible else t('ai.fix_confirm', code=code[:CODE_PREVIEW])
    )
    pending = confirm.guard(question, proceed, always=True)
    return f'{shown}\n\n{pending}' if pending else await proceed()


kurpy.api.variables['ask'] = AskObject()

__all__ = ['fix']
