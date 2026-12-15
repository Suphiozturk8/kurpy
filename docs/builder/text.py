import html
import re
import unicodedata

_TAG = re.compile(r'<[^>]+>')


def esc(value) -> str:
    return html.escape(str(value), quote=False)


def attr(value) -> str:
    return html.escape(str(value), quote=True)


def slug_ascii(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', str(text).lower()).strip('-')


def slug_unicode(text: str) -> str:
    s = unicodedata.normalize('NFC', str(text).strip().lower())
    s = s.replace('i\u0307', 'i')
    s = re.sub(r'[^\w\- ]', '', s)
    return s.replace(' ', '-')


def plain(markup: str) -> str:
    return re.sub(r'\s+', ' ', html.unescape(_TAG.sub('', markup))).strip()


def unique(base: str, seen: set[str]) -> str:
    ident, n = base, 2
    while ident in seen:
        ident = f'{base}-{n}'
        n += 1
    seen.add(ident)
    return ident
