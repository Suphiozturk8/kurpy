import json
import re
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass

ANTHROPIC_VERSION = '2023-06-01'
BASE_URLS = {
    'anthropic': 'https://api.anthropic.com',
    'openai': 'https://api.openai.com/v1',
    'gemini': 'https://generativelanguage.googleapis.com/v1beta/openai',
    'ollama': 'http://localhost:11434/v1',
}
KEY_NAMES = {
    'anthropic': 'ANTHROPIC_API_KEY',
    'openai': 'OPENAI_API_KEY',
    'gemini': 'GEMINI_API_KEY',
    'ollama': None,
}
PROVIDERS = tuple(BASE_URLS)
REQUEST_TIMEOUT = 90.0
CODE_BLOCK_RGX = re.compile(r'```(?:python|py)?[ \t]*\n(.*?)```', re.DOTALL | re.IGNORECASE)


@dataclass(frozen=True)
class Provider:
    name: str
    model: str | None
    base_url: str
    max_tokens: int

    @property
    def key_name(self) -> str | None:
        return KEY_NAMES.get(self.name, KEY_NAMES['openai'])


def _request(
    provider: Provider, key: str, system: str, messages: list[dict], stream: bool
) -> urllib.request.Request:
    if provider.name == 'anthropic':
        url = f'{provider.base_url}/v1/messages'
        headers = {'x-api-key': key, 'anthropic-version': ANTHROPIC_VERSION}
        payload = {
            'model': provider.model,
            'max_tokens': provider.max_tokens,
            'system': system,
            'messages': messages,
        }
    else:
        url = f'{provider.base_url}/chat/completions'
        headers = {'Authorization': f'Bearer {key}'} if key else {}
        payload = {
            'model': provider.model,
            'max_tokens': provider.max_tokens,
            'messages': [{'role': 'system', 'content': system}, *messages],
        }
    if stream:
        payload['stream'] = True
    return urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json', **headers},
        method='POST',
    )


def complete(provider: Provider, key: str, system: str, messages: list[dict]) -> str:
    request = _request(provider, key, system, messages, stream=False)
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as reply:
        data = json.loads(reply.read().decode('utf-8'))
    if provider.name == 'anthropic':
        blocks = data.get('content') or []
        return ''.join(b.get('text', '') for b in blocks if b.get('type') == 'text')
    return data['choices'][0]['message']['content'] or ''


def models_request(provider: Provider, key: str) -> urllib.request.Request:
    if provider.name == 'anthropic':
        url = f'{provider.base_url}/v1/models?limit=100'
        headers = {'x-api-key': key, 'anthropic-version': ANTHROPIC_VERSION}
    elif provider.name == 'gemini':
        url = f'{provider.base_url.removesuffix("/openai")}/models?pageSize=200'
        headers = {'x-goog-api-key': key}
    else:
        url = f'{provider.base_url}/models'
        headers = {'Authorization': f'Bearer {key}'} if key else {}
    return urllib.request.Request(url, headers=headers)


def parse_models(provider_name: str, data: dict) -> list[str]:
    if provider_name == 'gemini':
        return [
            str(item['name']).removeprefix('models/')
            for item in data['models']
            if 'generateContent' in item.get('supportedGenerationMethods', [])
        ]
    return [str(item['id']) for item in data['data']]


def models(provider: Provider, key: str) -> list[str]:
    with urllib.request.urlopen(models_request(provider, key), timeout=REQUEST_TIMEOUT) as reply:
        return parse_models(provider.name, json.loads(reply.read().decode('utf-8')))


def _delta(provider_name: str, event: dict) -> str:
    if provider_name == 'anthropic':
        delta = event.get('delta') or {}
        if event.get('type') == 'content_block_delta' and delta.get('type') == 'text_delta':
            return delta.get('text') or ''
        return ''
    choices = event.get('choices') or []
    delta = (choices[0].get('delta') or {}) if choices else {}
    return delta.get('content') or ''


def stream(provider: Provider, key: str, system: str, messages: list[dict]) -> Iterator[str]:
    request = _request(provider, key, system, messages, stream=True)
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as reply:
        for raw in reply:
            line = raw.decode('utf-8', errors='replace').strip()
            if not line.startswith('data:'):
                continue
            data = line[5:].strip()
            if data == '[DONE]':
                break
            if not data:
                continue
            text = _delta(provider.name, json.loads(data))
            if text:
                yield text


def needs_model(provider: str, model) -> bool:
    return provider != 'anthropic' and not model


def extract_code(answer: str) -> str | None:
    match = CODE_BLOCK_RGX.search(answer)
    code = match.group(1).strip() if match else ''
    return code or None


__all__ = [
    'BASE_URLS',
    'KEY_NAMES',
    'PROVIDERS',
    'Provider',
    'complete',
    'extract_code',
    'models',
    'models_request',
    'parse_models',
    'needs_model',
    'stream',
]
