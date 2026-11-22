from kurpy.storage.jsonstore import load_json, save_json
from kurpy.system.directories import DATA_DIR

SECRETS_FILE = DATA_DIR / 'secrets.json'
MIN_REDACT_LENGTH = 6

_cache: dict[str, str] | None = None


def load() -> dict[str, str]:
    global _cache
    if _cache is None:
        data = load_json(SECRETS_FILE, {})
        _cache = (
            {k: v for k, v in data.items() if isinstance(v, str)} if isinstance(data, dict) else {}
        )
    return _cache


def save() -> None:
    save_json(SECRETS_FILE, load())


def names() -> list[str]:
    return sorted(load())


def get(name: str, default=None):
    return load().get(name, default)


def put(name: str, value: str) -> None:
    load()[name] = value
    save()


def delete(name: str) -> bool:
    if name not in load():
        return False
    del load()[name]
    save()
    return True


def reset_cache() -> None:
    global _cache
    _cache = None


def redact(text: str) -> str:
    if not text:
        return text
    for name, value in load().items():
        if len(value) >= MIN_REDACT_LENGTH and value in text:
            text = text.replace(value, f'<{name}>')
    return text
