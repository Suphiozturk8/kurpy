import re
import urllib.parse
from pathlib import PurePosixPath

from kurpy.engine.modules import deserialize_module
from kurpy.system.utils import is_valid_name

RAW_HOST = 'https://raw.githubusercontent.com'
RAW_URL = RAW_HOST + '/{owner}/{repo}/{ref}/{path}'
REPO_RGX = re.compile(r'^([\w.\-]+)/([\w.\-]+)(?:@([\w.\-]+))?(?:/(.+\.py))?$')
BLOB_RGX = re.compile(r'^https://github\.com/([^/]+)/([^/]+)/blob/(.+)$')
LOOPBACK_HOSTS = ('127.0.0.1', 'localhost', '::1')
GENERIC_FILE = 'module'


def candidate_urls(source: str) -> list[str]:
    source = source.strip()
    if source.startswith(('http://', 'https://')):
        parsed = urllib.parse.urlparse(source)
        if parsed.scheme == 'http' and parsed.hostname not in LOOPBACK_HOSTS:
            raise ValueError(source)
        blob = BLOB_RGX.match(source)
        if blob:
            owner, repo, rest = blob.groups()
            return [f'{RAW_HOST}/{owner}/{repo}/{rest}']
        return [source]
    match = REPO_RGX.match(source)
    if not match:
        raise ValueError(source)
    owner, repo, ref, path = match.groups()
    ref = ref or 'HEAD'
    if path:
        return [RAW_URL.format(owner=owner, repo=repo, ref=ref, path=path)]
    return [
        RAW_URL.format(owner=owner, repo=repo, ref=ref, path=f'{repo}.py'),
        RAW_URL.format(owner=owner, repo=repo, ref=ref, path=f'{GENERIC_FILE}.py'),
    ]


def name_from_url(url: str) -> str:
    return PurePosixPath(urllib.parse.urlparse(url).path).stem


def install_name(code: str, url: str, source: str) -> str:
    fallback = name_from_url(url)
    match = REPO_RGX.match(source.strip())
    if fallback == GENERIC_FILE and match:
        fallback = match.group(2)
    declared = deserialize_module(code, fallback).name
    return declared if isinstance(declared, str) and is_valid_name(declared) else fallback


__all__ = ['candidate_urls', 'install_name', 'name_from_url']
