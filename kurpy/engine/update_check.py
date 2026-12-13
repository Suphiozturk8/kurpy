import re
import urllib.request

from kurpy.system.utils import HTTP_TIMEOUT, USER_AGENT

VERSION_URL = 'https://raw.githubusercontent.com/Suphiozturk8/kurpy/HEAD/kurpy/system/version.py'
VERSION_RGX = re.compile(r"__version__\s*=\s*['\"]([^'\"]+)['\"]")
NUMBER_RGX = re.compile(r'^\d+(?:\.\d+)*$')
MAX_BYTES = 4096


def parse_version(text: str) -> str:
    match = VERSION_RGX.search(text)
    if match is None or not NUMBER_RGX.match(match.group(1)):
        raise ValueError(text[:80])
    return match.group(1)


def is_newer(latest: str, current: str) -> bool:
    def numbers(value: str) -> list[int]:
        parts = [int(part) for part in value.split('.')]
        while parts and parts[-1] == 0:
            parts.pop()
        return parts

    return numbers(latest) > numbers(current)


def fetch_latest() -> str:
    request = urllib.request.Request(VERSION_URL, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as reply:
        return parse_version(reply.read(MAX_BYTES).decode('utf-8', errors='replace'))


__all__ = ['fetch_latest', 'is_newer', 'parse_version']
