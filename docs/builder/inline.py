import html
import re
from urllib.parse import unquote

from .text import attr, esc, slug_unicode

_CODE = re.compile(r'`([^`]*)`')
_BOLD = re.compile(r'\*\*(.+?)\*\*')
_ITALIC = re.compile(r'(?<!\*)\*([^*\s][^*]*)\*(?!\*)')
_LINK = re.compile(r'\[([^\]]+)\]\(([^)\s]+)\)')
_SLOT = re.compile(r'\x00(\d+)\x01')
_SCHEME = re.compile(r'^[a-z][a-z0-9+.-]*:', re.IGNORECASE)


class InlineRenderer:
    def __init__(self, anchors: dict[str, str] | None = None, repo_url: str = ''):
        self.anchors = anchors or {}
        self.repo_url = repo_url.rstrip('/')
        self.unresolved: list[str] = []

    def __call__(self, text) -> str:
        slots: list[str] = []

        def stash(m: re.Match) -> str:
            slots.append(f'<code>{esc(m.group(1))}</code>')
            return f'\x00{len(slots) - 1}\x01'

        s = esc(_CODE.sub(stash, str(text)))
        s = _BOLD.sub(r'<strong>\1</strong>', s)
        s = _ITALIC.sub(r'<em>\1</em>', s)
        s = _LINK.sub(self._link, s)
        return _SLOT.sub(lambda m: slots[int(m.group(1))], s)

    def _link(self, m: re.Match) -> str:
        label, url = m.group(1), html.unescape(m.group(2))
        href, external = self._resolve(url)
        extra = ' target="_blank" rel="noopener noreferrer"' if external else ''
        return f'<a href="{attr(href)}"{extra}>{label}</a>'

    def _resolve(self, url: str) -> tuple[str, bool]:
        if _SCHEME.match(url):
            return url, url.lower().startswith(('http:', 'https:'))
        if url.startswith('#'):
            target = self.anchors.get(slug_unicode(unquote(url[1:])))
            if target is None:
                self.unresolved.append(url)
                return url, False
            return '#' + target, False
        if self.repo_url:
            return f'{self.repo_url}/blob/HEAD/{url.lstrip("./")}', True
        return url, False
