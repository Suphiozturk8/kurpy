from pathlib import Path

import yaml

LOCALES_DIR = Path(__file__).parent / 'locales'
DEFAULT_LANGUAGE = 'tr'
NAME_KEY = 'language.name'


def _load_catalogs() -> dict[str, dict[str, str]]:
    catalogs = {}
    for path in sorted(LOCALES_DIR.glob('*/messages.yml')):
        with open(path, encoding='utf-8') as file:
            catalogs[path.parent.name] = yaml.safe_load(file)
    return dict(sorted(catalogs.items(), key=lambda item: item[0] != DEFAULT_LANGUAGE))


CATALOGS: dict[str, dict[str, str]] = _load_catalogs()
LANGUAGE_NAMES = {code: catalog[NAME_KEY] for code, catalog in CATALOGS.items()}

_current_language = DEFAULT_LANGUAGE


def is_supported(code: object) -> bool:
    return isinstance(code, str) and code in CATALOGS


def set_language(code: str) -> None:
    if not is_supported(code):
        raise ValueError(f'Unsupported language: {code!r}')
    global _current_language
    _current_language = code


def get_language() -> str:
    return _current_language


def t(key: str, **values) -> str:
    text = CATALOGS[_current_language].get(key)
    if text is None:
        text = CATALOGS[DEFAULT_LANGUAGE][key]
    return text.format(**values) if values else text


def all_variants(key: str) -> tuple[str, ...]:
    return tuple(catalog[key] for catalog in CATALOGS.values())
