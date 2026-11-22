import yaml

from kurpy.i18n import t
from kurpy.storage.jsonstore import write_atomic
from kurpy.system.directories import CONFIG_FILE
from kurpy.system.utils import JSON, dot_get

DEFAULTS: dict[str, JSON] = {
    'core.language': 'tr',
    'core.log_level': 'INFO',
    'core.initial_edit_delay': 0,
    'core.eval_timeout': 0,
    'core.shell_timeout': 60,
    'core.mask_phone': True,
    'core.pretty_output': True,
    'core.confirm_dangerous': True,
    'core.max_output_kb': 1024,
    'core.shell_max_kb': 2048,
    'core.max_module_kb': 256,
    'core.max_memory_mb': 0,
    'core.persist_vars': False,
    'core.disabled_modules': [],
    'ai.provider': 'anthropic',
    'ai.model': 'claude-sonnet-5-5',
    'ai.base_url': '',
    'ai.max_tokens': 1500,
    'ai.max_context': 6000,
}


class Config:
    __data: dict

    def __init__(self):
        self.__data = {}

    def get(self, key: str | None, default: JSON = None) -> JSON:
        return dot_get(self.__data, key or '', default)

    def number(self, key: str, default: float | None = None) -> float:
        """Return a non-negative number, or the default when unset or invalid."""
        value = self.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            return DEFAULTS[key] if default is None else default
        return value

    def flag(self, key: str) -> bool:
        value = self.get(key)
        return bool(DEFAULTS[key] if value is None else value)

    def set(self, key: str | None, value: JSON):
        if not key:
            self.__data = value
            self.save()
            return
        path, _, key = key.rpartition('.')
        last_obj = dot_get(self.__data, path, create=True)
        last_obj[key] = value
        self.save()

    def unset(self, key: str):
        if not key:
            raise ValueError(t('error.root_key_unsettable'))
        path, _, key = key.rpartition('.')
        last_obj = dot_get(self.__data, path, {})
        if not isinstance(last_obj, dict) or key not in last_obj:
            return
        del last_obj[key]
        self.save()

    def load(self):
        """Read config.yml. Raises yaml.YAMLError or ValueError if it is invalid."""
        try:
            with open(CONFIG_FILE, encoding='utf-8') as file:
                data = yaml.safe_load(file)
        except FileNotFoundError:
            data = None
        if data is not None and not isinstance(data, dict):
            raise ValueError(t('error.config_not_mapping'))
        self.__data = data or {}

    def save(self):
        text = yaml.safe_dump(self.__data, allow_unicode=True)
        write_atomic(CONFIG_FILE, text.encode('utf-8'))


config = Config()

__all__ = ['DEFAULTS', 'config']
