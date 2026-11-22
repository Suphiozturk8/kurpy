from kurpy.system.directories import DATA_DIR
from kurpy.storage.jsonstore import load_json, save_json

ALIASES_FILE = DATA_DIR / 'aliases.json'


def load() -> dict[str, str]:
    data = load_json(ALIASES_FILE, {})
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items()}


def save(aliases: dict[str, str]) -> None:
    save_json(ALIASES_FILE, aliases)
