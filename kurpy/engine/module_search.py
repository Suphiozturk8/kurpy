import json
import urllib.parse
import urllib.request
from dataclasses import dataclass

from kurpy.system.utils import HTTP_TIMEOUT, USER_AGENT

API_URL = 'https://api.github.com/search/repositories'
TOPIC = 'kurpy-module'
MAX_RESULTS = 10
MAX_BYTES = 512 * 1024


@dataclass(frozen=True)
class Found:
    name: str
    stars: int
    description: str


def search_url(query: str | None) -> str:
    text = f'topic:{TOPIC}' + (f' {query.strip()}' if query and query.strip() else '')
    params = urllib.parse.urlencode(
        {'q': text, 'sort': 'stars', 'order': 'desc', 'per_page': MAX_RESULTS}
    )
    return f'{API_URL}?{params}'


def parse_results(data: object) -> list[Found]:
    items = data.get('items') if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError('unexpected reply')
    found = []
    for item in items[:MAX_RESULTS]:
        if not isinstance(item, dict) or not isinstance(item.get('full_name'), str):
            continue
        stars = item.get('stargazers_count')
        description = ' '.join(str(item.get('description') or '').split())[:120]
        found.append(Found(item['full_name'], stars if isinstance(stars, int) else 0, description))
    return found


def fetch(query: str | None) -> list[Found]:
    request = urllib.request.Request(
        search_url(query),
        headers={'User-Agent': USER_AGENT, 'Accept': 'application/vnd.github+json'},
    )
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as reply:
        return parse_results(json.loads(reply.read(MAX_BYTES).decode('utf-8')))
