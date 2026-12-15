import re
from dataclasses import dataclass

_LANG_SWITCH = re.compile(r'README(\.\w+)?\.md')


@dataclass(frozen=True)
class Section:
    title: str
    body: str


@dataclass(frozen=True)
class Readme:
    intro: str
    sections: list[Section]


def _split(md: str) -> tuple[list[str], list[tuple[str, list[str]]]]:
    head: list[str] = []
    parts: list[tuple[str, list[str]]] = []
    fenced = False
    for ln in md.split('\n'):
        if ln.startswith('```'):
            fenced = not fenced
        if not fenced and ln.startswith('## '):
            parts.append((ln[3:].strip(), []))
        else:
            (parts[-1][1] if parts else head).append(ln)
    return head, parts


def parse(md: str) -> Readme:
    head, parts = _split(md)
    if head and _LANG_SWITCH.search(head[0]):
        head = head[1:]
    intro = '\n'.join(ln for ln in head if not ln.startswith('# '))
    return Readme(intro, [Section(title, '\n'.join(body)) for title, body in parts])


def h3_titles(body: str) -> list[str]:
    titles, fenced = [], False
    for ln in body.split('\n'):
        if ln.startswith('```'):
            fenced = not fenced
        elif not fenced and ln.startswith('### '):
            titles.append(ln[4:].strip())
    return titles
