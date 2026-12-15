import json
import re

from . import commands, config, readme
from .inline import InlineRenderer
from .markdown import MarkdownRenderer
from .text import attr, esc, plain, slug_ascii, slug_unicode


class BuildError(Exception):
    pass


def _read_readmes() -> dict[str, readme.Readme]:
    docs = {}
    for lang in config.LANGS:
        path = config.SRC_DIR / f'README.{lang}.md'
        if not path.exists():
            raise BuildError(f'README not found: {path}')
        docs[lang] = readme.parse(path.read_text(encoding='utf-8'))
    counts = {lang: len(doc.sections) for lang, doc in docs.items()}
    if len(set(counts.values())) != 1:
        raise BuildError(f'The READMEs have different section counts: {counts}')
    return docs


def _plan(docs: dict[str, readme.Readme]) -> list[dict]:
    plan = []
    for index, section in enumerate(docs['en'].sections):
        sid = slug_ascii(section.title)
        if sid in config.SKIPPED_SECTIONS:
            continue
        h3 = tuple(slug_ascii(t) for t in readme.h3_titles(section.body))
        for lang, doc in docs.items():
            if len(readme.h3_titles(doc.sections[index].body)) != len(h3):
                raise BuildError(f'Section "{section.title}" has different ### headings in {lang}')
        plan.append({'index': index, 'id': sid, 'h3': h3})
    return plan


def _anchors(doc: readme.Readme, plan: list[dict]) -> dict[str, str]:
    anchors = {}
    for item in plan:
        section = doc.sections[item['index']]
        anchors[slug_unicode(section.title)] = item['id']
        titles = readme.h3_titles(section.body)
        for title, ident in zip(titles, item['h3'], strict=True):
            anchors[slug_unicode(title)] = ident
    return anchors


def _group_nav(items: list[dict], ui: dict) -> list[dict]:
    buckets: dict[str, list[dict]] = {key: [] for key in config.GROUP_ORDER}
    for item in items:
        buckets[config.SECTION_GROUP.get(item['id'], 'more')].append(item)
    groups = [{'title': ui['groups'][key], 'items': buckets[key]} for key in config.GROUP_ORDER]
    return [g for g in groups if g['items']]


def _hero_actions(ui: dict, ids: set[str]) -> str:
    buttons = []
    if 'installation' in ids:
        label = esc(ui['get_started'])
        buttons.append(f'<a class="btn btn--primary" href="#installation">{label}</a>')
    repo = attr(config.REPO_URL)
    attrs = f'href="{repo}" target="_blank" rel="noopener noreferrer"'
    buttons.append(f'<a class="btn" {attrs}>GitHub</a>')
    return f'<div class="hero-actions">{"".join(buttons)}</div>'


def _check_links(lang: str, article: str, warnings: list[str]) -> None:
    all_ids = re.findall(r'\sid="([^"]+)"', article)
    ids = set(all_ids)
    if len(all_ids) != len(ids):
        warnings.append(f'[{lang}] {len(all_ids) - len(ids)} duplicate id(s)')
    for target in sorted(set(re.findall(r'href="#([^"]+)"', article)) - ids):
        warnings.append(f'[{lang}] #{target} does not exist on the page')


def _section_html(sid: str, title: str, body: str, ui: dict) -> str:
    link = f'<a class="anchor" href="#{sid}" aria-label="{attr(ui["link"])}">#</a>'
    head = f'<h2>{esc(title)}{link}</h2>'
    return f'<section id="{sid}" class="doc-section" data-spy>{head}{body}</section>'


def _command_section(lang, section, md, inline, ui, used_ids):
    help_path = config.LOCALES_DIR / lang / 'help.yml'
    if not help_path.exists():
        raise BuildError(f'help.yml not found: {help_path}')
    ref = commands.build(help_path, inline, ui, used_ids)
    note, _ = md.render(section.body)
    body = ref.intro + note + ref.overview + ref.body
    children = [{'id': c.id, 'title': c.title} for c in ref.categories]
    return body, children, ref.search, ref.count


def _plain_section(section, item, md):
    body, headings = md.render(section.body, item['h3'])
    records = [{'id': h.id, 't': h.title, 'k': 'sec', 'x': section.title} for h in headings]
    return body, [], records


def _build_language(lang: str, doc: readme.Readme, plan: list[dict], warnings: list[str]) -> dict:
    ui = config.UI[lang]
    used_ids = {'intro', *(item['id'] for item in plan)}
    inline = InlineRenderer(_anchors(doc, plan), config.REPO_URL)
    md = MarkdownRenderer(inline, ui, used_ids)

    intro_html, _ = md.render(doc.intro)
    lead, end, rest = intro_html.partition('</p>')
    hero = f'{lead}{end}{_hero_actions(ui, used_ids)}{rest}'
    name = esc(config.SITE_NAME)
    parts = [f'<section id="intro" class="hero" data-spy><h1>{name}</h1>{hero}</section>']
    nav_items, search, commands_count = [], [], 0

    for item in plan:
        section = doc.sections[item['index']]
        sid = item['id']
        if sid == config.COMMAND_SECTION:
            body, children, records, commands_count = _command_section(
                lang, section, md, inline, ui, used_ids
            )
        else:
            body, children, records = _plain_section(section, item, md)

        first = re.search(r'<p[^>]*>(.*?)</p>', body)
        summary = plain(first.group(1))[:140] if first else ''
        search.append({'id': sid, 't': section.title, 'k': 'sec', 'x': summary})
        search.extend(records)
        nav_items.append({'id': sid, 'title': section.title, 'children': children})
        parts.append(_section_html(sid, section.title, body, ui))

    article = ''.join(parts)
    warnings.extend(
        f'[{lang}] section "{item["id"]}" is not in config.SECTION_GROUP'
        for item in plan
        if item['id'] not in config.SECTION_GROUP
    )
    warnings.extend(f'[{lang}] unresolved link: {url}' for url in sorted(set(inline.unresolved)))
    _check_links(lang, article, warnings)

    search.sort(key=lambda r: r['k'] != 'sec')
    return {
        'ui': ui,
        'article': article,
        'nav': _group_nav(nav_items, ui),
        'search': search,
        'summary': {'sections': len(plan), 'commands': commands_count},
        'description': plain(intro_html.split('</p>')[0]),
    }


def build_data() -> tuple[dict, list[str]]:
    docs, warnings = _read_readmes(), []
    plan = _plan(docs)
    langs = {}
    for lang in config.LANGS:
        langs[lang] = _build_language(lang, docs[lang], plan, warnings)
    return {'site': config.SITE_NAME, 'default': config.DEFAULT_LANG, 'langs': langs}, warnings


_STYLE = re.compile(r'<link rel="stylesheet" href="([^"]+)">')
_SCRIPT = re.compile(r'<script src="([^"]+)"></script>')


def _read_asset(rel: str) -> str:
    path = config.WEB_DIR / rel
    if not path.exists():
        raise BuildError(f'The template refers to a missing file: {path}')
    return path.read_text(encoding='utf-8').strip()


def render_page(data: dict) -> str:
    page = (config.WEB_DIR / 'index.html').read_text(encoding='utf-8')
    page = _STYLE.sub(lambda m: f'<style>\n{_read_asset(m.group(1))}\n</style>', page)
    page = _SCRIPT.sub(lambda m: f'<script>\n{_read_asset(m.group(1))}\n</script>', page)
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    description = data['langs'][data['default']]['description']
    replacements = {
        '{{DESCRIPTION}}': attr(description),
        '{{SITE_NAME}}': esc(config.SITE_NAME),
        '{{REPO_URL}}': attr(config.REPO_URL),
    }
    for key, value in replacements.items():
        page = page.replace(key, value)
    return page.replace('{{DATA}}', payload)
