"""
name: web
origin: kurpy://builtin_module/web
priority: 685
"""

import asyncio
import io
import json as json_lib
import urllib.error
import urllib.parse
import urllib.request

import kurpy.api
from kurpy import app
from kurpy.engine import rich_output
from kurpy.i18n import get_language, t
from kurpy.system.utils import USER_AGENT

MAX_BYTES = 20 * 1024 * 1024
DEFAULT_TIMEOUT = 20.0
TRANSLATE_URL = 'https://translate.googleapis.com/translate_a/single'
SHORTEN_URL = 'https://clck.ru/--'


class Response:
    def __init__(self, status: int, headers: dict, content: bytes, url: str):
        self.status = status
        self.headers = headers
        self.content = content
        self.url = url

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 400

    @property
    def text(self) -> str:
        charset = 'utf-8'
        content_type = self.headers.get('Content-Type', '')
        if 'charset=' in content_type:
            charset = content_type.split('charset=')[-1].split(';')[0].strip()
        try:
            return self.content.decode(charset, errors='replace')
        except LookupError:
            return self.content.decode('utf-8', errors='replace')

    def json(self):
        return json_lib.loads(self.text)

    def __repr__(self):
        return f'<Response {self.status} {self.url}>'


def _perform(method: str, url: str, headers: dict, body, timeout: float) -> Response:
    scheme = urllib.parse.urlparse(url).scheme
    if scheme not in ('http', 'https'):
        raise ValueError(t('http.scheme', url=url))
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            data = reply.read(MAX_BYTES + 1)
            response = Response(reply.status, dict(reply.headers), data, reply.geturl())
    except urllib.error.HTTPError as error:
        data = error.read(MAX_BYTES + 1)
        response = Response(error.code, dict(error.headers), data, url)
    if len(response.content) > MAX_BYTES:
        raise ValueError(t('http.too_large', mb=MAX_BYTES // (1024 * 1024)))
    return response


class HttpObject:
    async def request(
        self,
        method: str,
        url: str,
        *,
        params: dict | None = None,
        json=None,
        data=None,
        headers: dict | None = None,
        timeout: float | None = None,
    ) -> Response:
        url = str(url)
        if params:
            separator = '&' if '?' in url else '?'
            url += separator + urllib.parse.urlencode(params)
        sent_headers = {'User-Agent': USER_AGENT, **(headers or {})}
        body = None
        if json is not None:
            body = json_lib.dumps(json).encode('utf-8')
            sent_headers.setdefault('Content-Type', 'application/json')
        elif isinstance(data, dict):
            body = urllib.parse.urlencode(data).encode('utf-8')
            sent_headers.setdefault('Content-Type', 'application/x-www-form-urlencoded')
        elif isinstance(data, str):
            body = data.encode('utf-8')
        elif isinstance(data, (bytes, bytearray)):
            body = bytes(data)
        return await asyncio.to_thread(
            _perform,
            method.upper(),
            url,
            sent_headers,
            body,
            float(timeout or DEFAULT_TIMEOUT),
        )

    async def get(self, url, **kwargs):
        return await self.request('GET', url, **kwargs)

    async def post(self, url, **kwargs):
        return await self.request('POST', url, **kwargs)

    async def put(self, url, **kwargs):
        return await self.request('PUT', url, **kwargs)

    async def delete(self, url, **kwargs):
        return await self.request('DELETE', url, **kwargs)


http = HttpObject()


def _unreachable(error: OSError) -> str:
    return t('http.network_error', reason=getattr(error, 'reason', None) or error)


async def fetch(url, **kwargs):
    try:
        response = await http.get(url, **kwargs)
    except OSError as error:
        return _unreachable(error)
    if 'json' in response.headers.get('Content-Type', '').lower():
        try:
            return json_lib.dumps(response.json(), indent=2, ensure_ascii=False)
        except ValueError:
            pass
    return response.text


async def tr(text, to: str | None = None, source: str = 'auto'):
    target = to or get_language()
    try:
        response = await http.get(
            TRANSLATE_URL,
            params={'client': 'gtx', 'sl': source, 'tl': target, 'dt': 't', 'q': str(text)},
        )
    except OSError as error:
        return _unreachable(error)
    if not response.ok:
        return t('tr.failed', status=response.status)
    try:
        parts = response.json()[0]
        return ''.join(part[0] for part in parts if part and part[0])
    except (ValueError, IndexError, TypeError):
        return t('tr.failed', status=response.status)


async def short(url):
    url = str(url)
    if not url.startswith(('http://', 'https://')):
        return t('short.invalid', url=repr(url))
    try:
        response = await http.get(SHORTEN_URL, params={'url': url})
    except OSError as error:
        return _unreachable(error)
    if not response.ok or not response.text.startswith('http'):
        return t('short.failed', status=response.status)
    return response.text.strip()


async def qr(text):
    message = app.ctx.msg
    if message is None:
        return t('error.message_only')
    try:
        import qrcode
    except ImportError:
        return t('qr.missing')
    image = qrcode.make(str(text))
    buffer = io.BytesIO()
    image.save(buffer)
    rendered = await rich_output.render(buffer.getvalue(), message)
    return rendered.text


kurpy.api.variables['http'] = http

__all__ = ['fetch', 'qr', 'short', 'tr']
