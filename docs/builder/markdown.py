import re
from dataclasses import dataclass

from .highlight import highlight
from .inline import InlineRenderer
from .text import attr, esc, slug_unicode, unique

_LIST = re.compile(r'(- |\d+\. )')
_TABLE_SEP = re.compile(r'^\|[\s:|-]+\|$')
_CELL_SPLIT = re.compile(r'(?<!\\)\|')
_PLAIN_LANGS = {'', 'text', 'txt', 'plain'}


@dataclass(frozen=True)
class Heading:
    id: str
    title: str


def code_block(code: str, lang: str, ui: dict, *, bare: bool | None = None) -> str:
    lang = lang.lower()
    if bare is None:
        bare = lang in _PLAIN_LANGS
    label = '' if lang in _PLAIN_LANGS else f'<span class="code-lang">{esc(lang)}</span>'
    done, text = attr(ui['copied']), esc(ui['copy'])
    button = f'<button type="button" class="code-copy" data-done="{done}">{text}</button>'
    head = f'<div class="code-head">{label}{button}</div>'
    body = f'<pre><code>{highlight(code, lang)}</code></pre>'
    cls = 'code code--bare' if bare else 'code'
    return f'<div class="{cls}">{head}{body}</div>'


def _cells(row: str) -> list[str]:
    parts = _CELL_SPLIT.split(row.strip().strip('|'))
    return [p.strip().replace('\\|', '|') for p in parts]


class MarkdownRenderer:
    def __init__(self, inline: InlineRenderer, ui: dict, used_ids: set[str]):
        self.inline = inline
        self.ui = ui
        self.used_ids = used_ids

    def render(self, md: str, heading_ids: tuple[str, ...] = ()) -> tuple[str, list[Heading]]:
        lines, i, out, headings = md.split('\n'), 0, [], []
        while i < len(lines):
            ln = lines[i]
            if ln.startswith('```'):
                i = self._fence(lines, i, out)
            elif ln.startswith('|'):
                i = self._table(lines, i, out)
            elif _LIST.match(ln):
                i = self._list(lines, i, out)
            elif ln.startswith('>'):
                i = self._quote(lines, i, out)
            elif ln.startswith('### '):
                self._heading(ln, heading_ids, headings, out)
                i += 1
            elif ln.strip():
                i = self._paragraph(lines, i, out)
            else:
                i += 1
        return ''.join(out), headings

    def _heading(self, line, heading_ids, headings, out) -> None:
        title = line[4:].strip()
        n = len(headings)
        base = heading_ids[n] if n < len(heading_ids) else slug_unicode(title)
        ident = unique(base, self.used_ids)
        headings.append(Heading(ident, title))
        label = attr(self.ui['link'])
        link = f'<a class="anchor" href="#{ident}" aria-label="{label}">#</a>'
        out.append(f'<h3 id="{ident}">{self.inline(title)}{link}</h3>')

    def _fence(self, lines, i, out) -> int:
        info = lines[i][3:].strip()
        lang = info.split()[0] if info else ''
        j = i + 1
        while j < len(lines) and not lines[j].startswith('```'):
            j += 1
        out.append(code_block('\n'.join(lines[i + 1 : j]), lang, self.ui))
        return j + 1

    def _row(self, cells: list[str], tag: str) -> str:
        return '<tr>' + ''.join(f'<{tag}>{self.inline(c)}</{tag}>' for c in cells) + '</tr>'

    def _table(self, lines, i, out) -> int:
        j = i
        while j < len(lines) and lines[j].startswith('|'):
            j += 1
        rows = [_cells(r) for r in lines[i:j] if not _TABLE_SEP.match(r.strip())]
        head = self._row(rows[0], 'th').replace('<th>', '<th scope="col">')
        body = ''.join(self._row(r, 'td') for r in rows[1:])
        table = f'<table><thead>{head}</thead><tbody>{body}</tbody></table>'
        out.append(f'<div class="table-wrap">{table}</div>')
        return j

    def _list(self, lines, i, out) -> int:
        tag = 'ul' if lines[i].startswith('- ') else 'ol'
        items: list[str] = []
        while i < len(lines) and (_LIST.match(lines[i]) or (items and lines[i].startswith('  '))):
            if _LIST.match(lines[i]):
                items.append(_LIST.sub('', lines[i], count=1))
            else:
                items[-1] += ' ' + lines[i].strip()
            i += 1
        body = ''.join(f'<li>{self.inline(x)}</li>' for x in items)
        out.append(f'<{tag}>{body}</{tag}>')
        return i

    def _quote(self, lines, i, out) -> int:
        j = i
        while j < len(lines) and lines[j].startswith('>'):
            j += 1
        text = ' '.join(x[1:].strip() for x in lines[i:j])
        out.append(f'<blockquote class="callout">{self.inline(text)}</blockquote>')
        return j

    def _paragraph(self, lines, i, out) -> int:
        j = i
        while (
            j < len(lines)
            and lines[j].strip()
            and not lines[j].startswith(('```', '|', '>', '#'))
            and not _LIST.match(lines[j])
        ):
            j += 1
        j = max(j, i + 1)
        out.append(f'<p>{self.inline(" ".join(x.strip() for x in lines[i:j]))}</p>')
        return j
