#!/usr/bin/env python3
import html
import json
import re
from pathlib import Path

import yaml

DOCS = Path(__file__).resolve().parent
LOC = DOCS.parent / 'kurpy' / 'i18n' / 'locales'
UI = {
    'en': {
        'docs': 'Documentation',
        'search': 'Search',
        'none': 'No results.',
        'theme': 'Toggle theme',
        'copy': 'Copy',
        'copied': 'Copied',
        'menu': 'Menu',
        'cmd': 'Command',
        'sec': 'Section',
    },
    'tr': {
        'docs': 'Dokümantasyon',
        'search': 'Ara',
        'none': 'Sonuç yok.',
        'theme': 'Temayı değiştir',
        'copy': 'Kopyala',
        'copied': 'Kopyalandı',
        'menu': 'Menü',
        'cmd': 'Komut',
        'sec': 'Bölüm',
    },
}
LICENSE = {
    'en': (
        'License',
        '<p>MIT, derived from <a href="https://github.com/tm-a-t/TGPy">TGPy</a>. '
        'See <code>LICENSE</code>.</p>',
    ),
    'tr': (
        'Lisans',
        '<p>MIT, <a href="https://github.com/tm-a-t/TGPy">TGPy</a> projesinden türetilmiştir. '
        '<code>LICENSE</code> dosyasına bak.</p>',
    ),
}


def inline(s):
    out = []
    for i, part in enumerate(re.split(r'`([^`]*)`', str(s))):
        part = html.escape(part, quote=False)
        if i % 2:
            out.append(f'<code>{part}</code>')
            continue
        part = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', part)
        part = re.sub(r'(?<!\*)\*([^*\s][^*]*)\*(?!\*)', r'<i>\1</i>', part)
        part = re.sub(r'\[(.+?)\]\((.+?)\)', r'<a href="\2">\1</a>', part)
        out.append(part)
    return ''.join(out)


LIST = re.compile(r'(- |\d+\. )')


def blocks(md):
    out, lines, i = [], md.split('\n'), 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('```'):
            j = i + 1
            while not lines[j].startswith('```'):
                j += 1
            out.append('<pre><code>' + html.escape('\n'.join(lines[i + 1 : j])) + '</code></pre>')
            i = j + 1
        elif ln.startswith('|'):
            j = i
            while j < len(lines) and lines[j].startswith('|'):
                j += 1
            rows = [
                [c.strip() for c in r.strip().strip('|').split('|')]
                for r in lines[i:j]
                if not re.match(r'^\|[\s:|-]+\|$', r)
            ]
            head = ''.join(f'<th>{inline(c)}</th>' for c in rows[0])
            body = ''.join(
                '<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in rows[1:]
            )
            out.append(f'<div class="tw"><table><tr>{head}</tr>{body}</table></div>')
            i = j
        elif LIST.match(ln):
            tag, items = ('ul' if ln.startswith('- ') else 'ol'), []
            while i < len(lines) and (
                LIST.match(lines[i]) or (items and lines[i].startswith('  '))
            ):
                if LIST.match(lines[i]):
                    items.append(LIST.sub('', lines[i], count=1))
                else:
                    items[-1] += ' ' + lines[i].strip()
                i += 1
            out.append(f'<{tag}>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + f'</{tag}>')
        elif ln.startswith('> '):
            j = i
            while j < len(lines) and lines[j].startswith('>'):
                j += 1
            out.append(
                '<blockquote>'
                + inline(' '.join(x[1:].strip() for x in lines[i:j]))
                + '</blockquote>'
            )
            i = j
        elif ln.startswith('### '):
            out.append(f'<h3>{inline(ln[4:])}</h3>')
            i += 1
        elif ln.strip():
            j = i
            while (
                j < len(lines)
                and lines[j].strip()
                and not lines[j].startswith(('```', '|', '> ', '#'))
                and not LIST.match(lines[j])
            ):
                j += 1
            out.append(f'<p>{inline(" ".join(x.strip() for x in lines[i : max(j, i + 1)]))}</p>')
            i = max(j, i + 1)
        else:
            i += 1
    return ''.join(out)


def split(md):
    head, *parts = re.split(r'^## ', md, flags=re.M)
    intro = '\n'.join(x for x in head.split('\n')[1:] if not x.startswith('# '))
    return intro, [(p.split('\n', 1)[0].strip(), p.split('\n', 1)[1]) for p in parts]


def commands(lang):
    d = yaml.safe_load((LOC / lang / 'help.yml').read_text(encoding='utf-8'))
    cats, seen = [], set()
    for c in d['categories']:
        entries = []
        for e in c['entries']:
            eid = 'cmd-' + (
                re.sub(r'[^a-z0-9]+', '-', str(e['name']).lower()).strip('-') or 'symbol'
            )
            while eid in seen:
                eid += '-2'
            seen.add(eid)
            params = ''.join(
                f'<dt><code>{html.escape(str(x.get("name", "")))}</code></dt>'
                f'<dd>{inline(x.get("description", ""))}</dd>'
                for x in e.get('parameters') or []
            )
            ex = '\n'.join(map(str, e.get('examples') or []))
            entries.append(
                f'<article class="e" id="{eid}"><h4><code>{html.escape(str(e["usage"]))}</code>'
                f'<a class="pl" href="#{eid}" aria-label="link">#</a></h4>'
                f'<p>{inline(e["description"])}</p>'
                + (f'<dl>{params}</dl>' if params else '')
                + (f'<pre><code>{html.escape(ex)}</code></pre>' if ex else '')
                + '</article>'
            )
        cats.append(
            f'<div class="cat"><h3 id="c-{c["key"]}">{html.escape(c["title"])}'
            f'<small>{inline(c["summary"])}</small></h3>{"".join(entries)}</div>'
        )
    return f'<p>{inline(d["intro"])}</p>{"".join(cats)}'


def main():
    src = {
        lang: split((DOCS / 'src' / f'README.{lang}.md').read_text(encoding='utf-8'))
        for lang in ('en', 'tr')
    }
    data = {}
    for lang, (intro, secs) in src.items():
        out = []
        for i, (title, body) in enumerate(secs):
            en_title = src['en'][1][i][0]
            if en_title in ('Contents', 'License'):
                continue
            sid = re.sub(r'[^a-z0-9]+', '-', en_title.lower()).strip('-')
            out.append(
                [sid, title, commands(lang) if en_title == 'Command reference' else blocks(body)]
            )
        out.append(['license', *LICENSE[lang]])
        data[lang] = {
            'intro': blocks(intro),
            'sections': out,
            'ui': UI[lang],
            'cats': [
                [c['key'], c['title']]
                for c in yaml.safe_load((LOC / lang / 'help.yml').read_text(encoding='utf-8'))[
                    'categories'
                ]
            ],
        }
    payload = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    page = (DOCS / 'template.html').read_text(encoding='utf-8').replace('__DATA__', payload)
    (DOCS / 'index.html').write_text(page, encoding='utf-8')
    for lang in data:
        n = sum(c.count('class="e"') for _, _, c in data[lang]['sections'])
        print(f'{lang}: {len(data[lang]["sections"])} bölüm, {n} komut girdisi')
    print(f'index.html: {len(page) // 1024} KB')


if __name__ == '__main__':
    main()
