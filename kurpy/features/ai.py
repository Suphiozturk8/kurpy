"""
name: ai
origin: kurpy://builtin_module/ai
priority: 870
"""

import asyncio
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

from kurpy import app
from kurpy.api import config, get_reply_message, get_text
from kurpy.api.config import DEFAULTS
from kurpy.engine.utils import last_traceback
from kurpy.i18n import t
from kurpy.storage import history as history_store
from kurpy.storage import secrets as secret_store

ANTHROPIC_URL = 'https://api.anthropic.com'
ANTHROPIC_VERSION = '2023-06-01'
OPENAI_URL = 'https://api.openai.com/v1'
KEY_NAMES = {'anthropic': 'ANTHROPIC_API_KEY', 'openai': 'OPENAI_API_KEY'}
REQUEST_TIMEOUT = 90.0


@dataclass(frozen=True)
class Provider:
    name: str
    model: str
    base_url: str
    max_tokens: int

    @property
    def key_name(self) -> str:
        return KEY_NAMES.get(self.name, KEY_NAMES['openai'])


def _provider() -> Provider:
    name = str(config.get('ai.provider') or DEFAULTS['ai.provider']).lower()
    base = str(config.get('ai.base_url') or '')
    if not base:
        base = ANTHROPIC_URL if name == 'anthropic' else OPENAI_URL
    return Provider(
        name=name,
        model=str(config.get('ai.model') or DEFAULTS['ai.model']),
        base_url=base.rstrip('/'),
        max_tokens=int(config.number('ai.max_tokens')) or DEFAULTS['ai.max_tokens'],
    )


def _api_key(provider: Provider) -> str | None:
    return secret_store.get(provider.key_name) or os.environ.get(provider.key_name)


def _post(url: str, headers: dict, payload: dict) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json', **headers},
        method='POST',
    )
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as reply:
        return json.loads(reply.read().decode('utf-8'))


def _complete_sync(provider: Provider, key: str, system: str, prompt: str) -> str:
    if provider.name == 'anthropic':
        data = _post(
            f'{provider.base_url}/v1/messages',
            {'x-api-key': key, 'anthropic-version': ANTHROPIC_VERSION},
            {
                'model': provider.model,
                'max_tokens': provider.max_tokens,
                'system': system,
                'messages': [{'role': 'user', 'content': prompt}],
            },
        )
        blocks = data.get('content') or []
        return ''.join(b.get('text', '') for b in blocks if b.get('type') == 'text')
    data = _post(
        f'{provider.base_url}/chat/completions',
        {'Authorization': f'Bearer {key}'},
        {
            'model': provider.model,
            'max_tokens': provider.max_tokens,
            'messages': [
                {'role': 'system', 'content': system},
                {'role': 'user', 'content': prompt},
            ],
        },
    )
    return data['choices'][0]['message']['content']


async def _complete(prompt: str) -> str:
    provider = _provider()
    key = _api_key(provider)
    if not key:
        return t('ai.no_key', name=provider.key_name)
    prompt = secret_store.redact(prompt)
    try:
        answer = await asyncio.to_thread(_complete_sync, provider, key, t('ai.system'), prompt)
    except urllib.error.HTTPError as e:
        details = e.read().decode('utf-8', errors='replace')[:300]
        return t('ai.http_error', status=e.code, details=details)
    except (urllib.error.URLError, OSError) as e:
        return t('ai.network_error', reason=e)
    except (KeyError, IndexError, TypeError, ValueError):
        return t('ai.bad_response')
    return answer.strip() or t('ai.empty_answer')


def _clip(text: str) -> str:
    limit = int(config.number('ai.max_context'))
    return text[:limit] if limit else text


async def ask(question=None):
    message = app.ctx.msg
    replied = await get_reply_message(message) if message else None
    context = _clip(get_text(replied)) if replied else ''
    if not question and not context:
        return t('ai.usage')
    prompt = t('ai.context_prompt', context=context) + '\n\n' if context else ''
    prompt += str(question) if question else t('ai.default_question')
    return await _complete(prompt)


async def fix():
    full = last_traceback['full']
    failed = next((e for e in history_store.entries() if not e['ok']), None)
    if not full or failed is None:
        return t('ai.nothing_to_fix')
    return await _complete(t('ai.fix_prompt', code=failed['code'], error=full))


__all__ = ['ask', 'fix']
