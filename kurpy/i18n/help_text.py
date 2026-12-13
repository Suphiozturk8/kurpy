import html
from dataclasses import dataclass

import yaml

from kurpy.i18n import CATALOGS, LOCALES_DIR, get_language, t

OVERVIEW_HTML_LIMIT = 3600
MAX_SEARCH_RESULTS = 12


@dataclass(frozen=True)
class Parameter:
    name: str
    description: str


@dataclass(frozen=True)
class Entry:
    name: str
    usage: str
    description: str
    parameters: tuple[Parameter, ...] = ()
    examples: tuple[str, ...] = ()


@dataclass(frozen=True)
class Category:
    key: str
    title: str
    summary: str
    entries: tuple[Entry, ...] = ()


@dataclass(frozen=True)
class Content:
    intro: str
    categories: tuple[Category, ...]


def _parse_entry(raw: dict) -> Entry:
    return Entry(
        name=raw['name'],
        usage=raw['usage'],
        description=raw['description'],
        parameters=tuple(Parameter(p['name'], p['description']) for p in raw.get('parameters', ())),
        examples=tuple(raw.get('examples', ())),
    )


def _parse_content(raw: dict) -> Content:
    return Content(
        intro=raw['intro'],
        categories=tuple(
            Category(
                key=c['key'],
                title=c['title'],
                summary=c['summary'],
                entries=tuple(_parse_entry(e) for e in c['entries']),
            )
            for c in raw['categories']
        ),
    )


def _load_content() -> dict[str, Content]:
    content = {}
    for code in CATALOGS:
        with open(LOCALES_DIR / code / 'help.yml', encoding='utf-8') as file:
            content[code] = _parse_content(yaml.safe_load(file))
    return content


CONTENT = _load_content()


def _content() -> Content:
    return CONTENT[get_language()]


def categories() -> tuple[Category, ...]:
    return _content().categories


def group_name(entry: Entry) -> str:
    return entry.name.split('.')[0] or entry.name


def groups(category: Category) -> list[list[Entry]]:
    result: dict[str, list[Entry]] = {}
    for entry in category.entries:
        result.setdefault(group_name(entry), []).append(entry)
    return list(result.values())


def resolve(topic: str) -> tuple[str, object] | None:
    topic = topic.strip().lower()
    for category in categories():
        if category.key == topic:
            category_groups = groups(category)
            if len(category_groups) == 1:
                return 'group', category_groups[0]
            return 'category', category
    for category in categories():
        for entry in category.entries:
            if entry.name.lower() == topic:
                members = [e for e in category.entries if group_name(e) == topic]
                if len(members) > 1:
                    return 'group', members
                return 'entry', entry
    for category in categories():
        members = [e for e in category.entries if group_name(e).lower() == topic]
        if members:
            return 'group', members
    return None


def search(term: str) -> list[Entry]:
    words = term.lower().split()
    if not words:
        return []
    found: list[tuple[int, int, Entry]] = []
    for category in categories():
        for entry in category.entries:
            parts = [entry.name, entry.usage, entry.description]
            parts.extend(f'{p.name} {p.description}' for p in entry.parameters)
            if not all(word in ' '.join(parts).lower() for word in words):
                continue
            by_name = all(word in entry.name.lower() for word in words)
            found.append((0 if by_name else 1, len(found), entry))
    found.sort(key=lambda item: item[:2])
    return [entry for _, _, entry in found[:MAX_SEARCH_RESULTS]]


def _bold(text: str) -> str:
    return f'<b>{html.escape(text)}</b>'


def _code(text: str) -> str:
    return f'<code>{html.escape(text)}</code>'


def _bullet(text: str) -> str:
    return f'• {text}'


def _entry_html(entry: Entry) -> list[str]:
    lines = [_bold(entry.name), html.escape(entry.description), _code(entry.usage)]
    if entry.parameters:
        lines.append('')
        lines.extend(
            _bullet(f'{_code(p.name)} - {html.escape(p.description)}') for p in entry.parameters
        )
    if entry.examples:
        body = '\n'.join(html.escape(example) for example in entry.examples)
        lines.append('')
        lines.append(f'<pre language="python">{body}</pre>')
    return lines


def _summary_line(entry: Entry) -> str:
    return _bullet(f'{_code(entry.usage)} - {html.escape(entry.description)}')


def _group_examples(entries: list[Entry]) -> list[str]:
    examples = []
    for entry in entries:
        for example in entry.examples:
            if example not in examples:
                examples.append(example)
    return examples


def _compact_lines(category: Category) -> list[str]:
    names = ', '.join(_code(group[0].usage) for group in groups(category))
    return [html.escape(category.summary), names]


def overview_html() -> str:
    lines = [_bold(t('help.title')), html.escape(_content().intro), '']
    detailed = []
    for category in categories():
        detailed.append(_bold(category.title))
        detailed.extend(_summary_line(group[0]) for group in groups(category))
    if len('\n'.join(lines + detailed)) <= OVERVIEW_HTML_LIMIT:
        lines.extend(detailed)
    else:
        for category in categories():
            lines.append(_bold(category.title))
            lines.extend(_compact_lines(category))
    lines.append(
        t(
            'help.more_info',
            example=_code('help("topic")'),
            label=_bold(t('help.topics_label')),
            keys=', '.join(_code(c.key) for c in categories()),
        )
    )
    return '\n'.join(lines)


def category_html(category: Category) -> str:
    lines = [_bold(category.title), html.escape(category.summary), '']
    for group in groups(category):
        if len(group) == 1:
            lines.append(_summary_line(group[0]))
            continue
        lines.append(_bold(group_name(group[0])))
        lines.extend(_summary_line(entry) for entry in group)
    lines.append('')
    lines.append(t('help.group_hint', example=_code('help("topic")')))
    return '\n'.join(lines)


def group_html(entries: list[Entry]) -> str:
    lines = [_bold(group_name(entries[0])), html.escape(entries[0].description)]
    for entry in entries:
        lines.append('')
        lines.append(_code(entry.usage))
        if entry is not entries[0]:
            lines.append(html.escape(entry.description))
        lines.extend(
            _bullet(f'{_code(p.name)} - {html.escape(p.description)}') for p in entry.parameters
        )
    examples = _group_examples(entries)
    if examples:
        body = '\n'.join(html.escape(example) for example in examples)
        lines.append('')
        lines.append(f'<pre language="python">{body}</pre>')
    return '\n'.join(lines)


def entry_html(entry: Entry) -> str:
    return '\n'.join(_entry_html(entry))


def search_html(topic: str, entries: list[Entry]) -> str:
    lines = [_bold(t('help.search_title', topic=topic))]
    lines.extend(_summary_line(entry) for entry in entries)
    lines.append('')
    lines.append(t('help.group_hint', example=_code('help("topic")')))
    return '\n'.join(lines)


def not_found_html(topic: str) -> str:
    keys = ', '.join(_code(c.key) for c in categories())
    return t(
        'help.not_found',
        topic=_code(topic),
        keys=keys,
        example=_code('help()'),
        title=_bold(t('help.not_found_title')),
    )
