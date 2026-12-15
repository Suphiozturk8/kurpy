import keyword
import re

from .text import esc

_PY_CONSTANTS = frozenset(['True', 'False', 'None', 'self', 'cls'])
_PY_KEYWORDS = frozenset(keyword.kwlist) - _PY_CONSTANTS

_DQ = r'"(?:\\.|[^"\\\n])*"'
_SQ = r"'(?:\\.|[^'\\\n])*'"
_DQ3 = r'"""[\s\S]*?"""'
_SQ3 = r"'''[\s\S]*?'''"
_PY_STRING = r'(?P<s>[rRbBuUfF]{0,2}(?:' + '|'.join([_DQ3, _SQ3, _DQ, _SQ]) + '))'
_PY_PARTS = [
    r'(?P<c>\#[^\n]*)',
    _PY_STRING,
    r'(?P<n>\b\d[\d_]*(?:\.\d+)?\b)',
    r'(?P<w>[^\W\d]\w*)',
]
_PY = re.compile('|'.join(_PY_PARTS))

_SH_PARTS = [
    r'(?P<c>(?:(?<=\s)|^)\#[^\n]*)',
    r'(?P<s>"(?:\\.|[^"\\])*"|' + r"'[^']*')",
    r'(?P<v>\$\{[^}]*\}|\$\w+)',
    r'(?P<o>(?<=\s)--?[A-Za-z][\w-]*)',
    r'(?P<w>[\w./~-]+)',
]
_SH = re.compile('|'.join(_SH_PARTS), re.MULTILINE)

_ALIASES = {'py': 'python', 'python3': 'python', 'sh': 'bash', 'shell': 'bash', 'console': 'bash'}


def _span(cls: str | None, text: str) -> str:
    return f'<span class="tk-{cls}">{esc(text)}</span>' if cls else esc(text)


def _python(code: str) -> str:
    out, pos, prev = [], 0, ''
    for m in _PY.finditer(code):
        out.append(esc(code[pos : m.start()]))
        pos, text, kind = m.end(), m.group(), m.lastgroup
        cls = kind if kind in ('c', 's', 'n') else None
        if kind == 'w':
            if text in _PY_KEYWORDS:
                cls = 'k'
            elif text in _PY_CONSTANTS:
                cls = 'b'
            elif prev in ('def', 'class') or code[pos : pos + 1] == '(':
                cls = 'f'
            prev = text
        out.append(_span(cls, text))
    out.append(esc(code[pos:]))
    return ''.join(out)


def _bash(code: str) -> str:
    out, pos = [], 0
    for m in _SH.finditer(code):
        out.append(esc(code[pos : m.start()]))
        pos, text, kind = m.end(), m.group(), m.lastgroup
        cls = kind if kind in ('c', 's', 'v', 'o') else None
        if kind == 'w':
            line = code[code.rfind('\n', 0, m.start()) + 1 : m.start()].strip()
            if not line or line.endswith(('|', '&&', ';', '$', 'sudo')):
                cls = 'f'
        out.append(_span(cls, text))
    out.append(esc(code[pos:]))
    return ''.join(out)


def highlight(code: str, lang: str = '') -> str:
    lang = _ALIASES.get(lang.lower(), lang.lower())
    if lang == 'python':
        return _python(code)
    if lang == 'bash':
        return _bash(code)
    return esc(code)
