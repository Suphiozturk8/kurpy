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
    'core.mask_saved_messages': False,
    'core.pretty_output': True,
    'core.confirm_dangerous': True,
    'core.max_output_kb': 1024,
    'core.shell_max_kb': 2048,
    'core.max_module_kb': 256,
    'core.max_memory_mb': 0,
    'core.persist_vars': False,
    'core.disabled_modules': [],
    'core.failure_digest_hours': 0,
    'core.log_chat': '',
    'core.flood_max_wait': 60,
    'core.timezone': '',
    'core.help_auto_delete': True,
    'core.help_delete_after': 60,
    'ai.provider': 'anthropic',
    'ai.model': 'claude-sonnet-5-5',
    'ai.base_url': '',
    'ai.max_tokens': 1500,
    'ai.max_context': 6000,
    'ai.memory': 0,
    'ai.stream': False,
}


class Config:
    __data: dict

    def __init__(self):
        self.__data = {}

    def get(self, key: str | None, default: JSON = None) -> JSON:
        return dot_get(self.__data, key or '', default)

    def number(self, key: str, default: float | None = None) -> float:
        value = self.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            return DEFAULTS[key] if default is None else default
        return value

    def flag(self, key: str) -> bool:
        value = self.get(key)
        return bool(DEFAULTS[key] if value is None else value)

    def set(self, key: str | None, value: JSON):
        if not key:
            if not isinstance(value, dict):
                raise ValueError(t('error.config_not_mapping'))
            self.__data = value
            self.save()
            return
        path, _, key = key.rpartition('.')
        last_obj = dot_get(self.__data, path, create=True)
        if not isinstance(last_obj, dict):
            raise ValueError(t('error.not_a_dict', path=path))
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
