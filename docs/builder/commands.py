from dataclasses import dataclass
from pathlib import Path

import yaml

from .inline import InlineRenderer
from .markdown import code_block
from .text import attr, esc, plain, slug_ascii, unique


@dataclass(frozen=True)
class Category:
    id: str
    title: str
    summary: str
    count: int


@dataclass(frozen=True)
class CommandRef:
    intro: str
    overview: str
    body: str
    categories: list[Category]
    search: list[dict]
    count: int


def _param(p: dict, inline: InlineRenderer) -> str:
    name, description = esc(p.get('name', '')), inline(p.get('description', ''))
    return f'<dt><code>{name}</code></dt><dd>{description}</dd>'


def _entry(e: dict, cat_title: str, inline: InlineRenderer, ui: dict, used_ids: set[str]):
    ident = unique('cmd-' + (slug_ascii(e['name']) or 'symbol'), used_ids)
    params = e.get('parameters') or []
    examples = '\n'.join(map(str, e.get('examples') or []))
    description = inline(e['description'])

    link = f'<a class="anchor" href="#{ident}" aria-label="{attr(ui["link"])}">#</a>'
    parts = [
        f'<article class="cmd" id="{ident}">',
        f'<h4 class="cmd-usage"><code>{esc(e["usage"])}</code>{link}</h4>',
        f'<p class="cmd-desc">{description}</p>',
    ]
    if params:
        items = ''.join(_param(p, inline) for p in params)
        parts.append(f'<dl class="cmd-params">{items}</dl>')
    if examples:
        parts.append(code_block(examples, 'python', ui, bare=True))
    parts.append('</article>')

    names = ' '.join(str(p.get('name', '')) for p in params)
    record = {
        'id': ident,
        't': str(e['usage']),
        'k': 'cmd',
        'x': f'{plain(description)} {names}'.strip(),
        'g': cat_title,
    }
    return ''.join(parts), record


def _category(c: dict, entries: list[str], inline: InlineRenderer, ui: dict) -> str:
    cid = f'c-{c["key"]}'
    count = esc(ui['commands_n'].format(n=len(entries)))
    link = f'<a class="anchor" href="#{cid}" aria-label="{attr(ui["link"])}">#</a>'
    head = f'<h3 id="{cid}" data-spy>{esc(c["title"])}{link}</h3>'
    summary = f'<p>{inline(c["summary"])} <span class="cat-count">· {count}</span></p>'
    header = f'<header class="cat-head">{head}{summary}</header>'
    return f'<section class="cat" aria-labelledby="{cid}">{header}{"".join(entries)}</section>'


def _card(c: dict, count: int, inline: InlineRenderer, ui: dict) -> str:
    label = esc(ui['commands_n'].format(n=count))
    title, summary = esc(c['title']), inline(c['summary'])
    anchor = f'<a class="cat-card" href="#c-{c["key"]}">'
    return f'{anchor}<strong>{title}</strong><span>{summary}</span><small>{label}</small></a>'


def build(path: Path, inline: InlineRenderer, ui: dict, used_ids: set[str]) -> CommandRef:
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    categories: list[Category] = []
    sections: list[str] = []
    cards: list[str] = []
    search: list[dict] = []

    for c in data['categories']:
        used_ids.add(f'c-{c["key"]}')
        rendered = [_entry(e, c['title'], inline, ui, used_ids) for e in c['entries']]
        entries = [html for html, _ in rendered]
        search.extend(record for _, record in rendered)
        categories.append(Category(f'c-{c["key"]}', c['title'], c['summary'], len(entries)))
        sections.append(_category(c, entries, inline, ui))
        cards.append(_card(c, len(entries), inline, ui))

    intro = f'<p class="lead">{inline(data["intro"])}</p>' if data.get('intro') else ''
    return CommandRef(
        intro=intro,
        overview=f'<div class="cat-grid">{"".join(cards)}</div>',
        body=''.join(sections),
        categories=categories,
        search=search,
        count=sum(c.count for c in categories),
    )
