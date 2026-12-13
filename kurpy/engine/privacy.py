from kurpy.api.config import config
from kurpy.api.utils import is_saved_messages
from kurpy.storage.secrets import redact, redact_held


def hides_private_data(message) -> bool:
    return config.flag('core.mask_saved_messages') or not is_saved_messages(message)


def mask_code(message, code: str) -> str:
    return redact(code) if hides_private_data(message) else redact_held(code)


__all__ = ['hides_private_data', 'mask_code']
