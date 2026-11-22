"""
name: settings
origin: kurpy://builtin_module/settings
priority: 850
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import kurpy.api
from kurpy import app
from kurpy.api import config
from kurpy.api.config import DEFAULTS
from kurpy.api.messages import edit_text, get_text
from kurpy.engine import reactions_fix
from kurpy.i18n import LANGUAGE_NAMES, is_supported, set_language, t

LOG_LEVELS = ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')
PROVIDERS = ('anthropic', 'openai')
PROTECTED = ('core.api_id', 'core.api_hash', 'core.proxy')
WIZARD_TTL = 120.0
TRUE_WORDS = ('true', 'yes', 'on', '1', 'evet', 'acik', 'açık')
FALSE_WORDS = ('false', 'no', 'off', '0', 'hayir', 'hayır', 'kapali', 'kapalı')
QUIT_WORDS = ('q', 'quit', 'cancel')


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(t('settings.expect_number'))
    return value


def _boolean(value):
    if not isinstance(value, bool):
        raise ValueError(t('settings.expect_bool'))
    return value


def _language(value):
    if not is_supported(value):
        raise ValueError(t('settings.expect_language', choices=', '.join(LANGUAGE_NAMES)))
    return value


def _level(value):
    value = str(value).upper()
    if value not in LOG_LEVELS:
        raise ValueError(t('settings.expect_level'))
    return value


def _provider(value):
    value = str(value).lower()
    if value not in PROVIDERS:
        raise ValueError(t('settings.expect_provider'))
    return value


def _text(value):
    if not isinstance(value, str):
        raise ValueError(t('settings.expect_text'))
    return value


def _string_list(value):
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(t('settings.expect_list'))
    return value


def _url(value):
    value = _text(value).strip()
    if value and not value.startswith(('http://', 'https://')):
        raise ValueError(t('settings.expect_url'))
    return value


@dataclass(frozen=True)
class Setting:
    validate: Callable[[Any], Any]
    kind: str
    apply: Callable[[Any], None] | None = None
    needs_restart: bool = False


SETTINGS = {
    'core.language': Setting(_language, 'choice', apply=set_language),
    'core.log_level': Setting(_level, 'choice', apply=logging.root.setLevel),
    'core.initial_edit_delay': Setting(_number, 'number'),
    'core.eval_timeout': Setting(_number, 'number'),
    'core.shell_timeout': Setting(_number, 'number'),
    'core.mask_phone': Setting(_boolean, 'bool'),
    'core.pretty_output': Setting(_boolean, 'bool'),
    'core.confirm_dangerous': Setting(_boolean, 'bool'),
    'core.max_output_kb': Setting(_number, 'number'),
    'core.shell_max_kb': Setting(_number, 'number'),
    'core.max_module_kb': Setting(_number, 'number'),
    'core.max_memory_mb': Setting(_number, 'number'),
    'core.persist_vars': Setting(_boolean, 'bool'),
    'core.disabled_modules': Setting(_string_list, 'list', needs_restart=True),
    'ai.provider': Setting(_provider, 'choice'),
    'ai.model': Setting(_text, 'text'),
    'ai.base_url': Setting(_url, 'text'),
    'ai.max_tokens': Setting(_number, 'number'),
    'ai.max_context': Setting(_number, 'number'),
}

wizard: dict[int, dict] = {}


def _current(key: str):
    value = config.get(key)
    return DEFAULTS[key] if value is None else value


def _item(key: str) -> str:
    if key in SETTINGS:
        return t('settings.item', name=key, value=_current(key), default=DEFAULTS[key])
    return t('settings.item', name=key, value=config.get(key), default='-')


def _listing() -> str:
    items = [_item(key) for key in SETTINGS]
    for key in PROTECTED:
        shown = t('settings.hidden') if config.get(key) is not None else '-'
        items.append(f'{key} = {shown}')
    return t('settings.list', items='\n'.join(items))


def _change(key: str, value=None, reset: bool = False):
    key = str(key)
    if key in PROTECTED:
        return t('settings.protected', name=key)
    if key.startswith('core.') and key not in SETTINGS:
        return t('settings.unknown', name=key)

    setting = SETTINGS.get(key)
    if reset:
        config.unset(key)
        if setting and setting.apply:
            setting.apply(DEFAULTS[key])
        return t('settings.reset', name=key)
    if value is None:
        return _item(key)

    if setting:
        try:
            value = setting.validate(value)
        except ValueError as e:
            return t('settings.invalid', name=key, reason=e)
    config.set(key, value)
    if setting and setting.apply:
        setting.apply(value)
    text = t('settings.set', name=key, value=value)
    if setting and setting.needs_restart:
        text += t('settings.restart_needed')
    return text


def _parse_for_kind(kind: str, raw: str):
    if kind == 'bool':
        word = raw.strip().lower()
        if word in TRUE_WORDS:
            return True
        if word in FALSE_WORDS:
            return False
        raise ValueError(t('settings.expect_bool'))
    if kind == 'number':
        try:
            number = float(raw.replace(',', '.'))
        except ValueError:
            raise ValueError(t('settings.expect_number')) from None
        return int(number) if number.is_integer() else number
    if kind == 'list':
        return [part.strip() for part in raw.split(',') if part.strip()]
    return raw.strip()


def _edit_listing() -> str:
    lines = [f'{index}. {key} = {_current(key)}' for index, key in enumerate(SETTINGS, start=1)]
    return t('settings.edit_pick', items='\n'.join(lines))


class SettingsObject:
    def __call__(self, key: str | None = None, value=None, reset: bool = False):
        if key is None:
            return _listing()
        return _change(key, value, reset)

    def edit(self):
        message = app.ctx.msg
        if message is None:
            return t('error.message_only')
        wizard[message.chat.id] = {
            'stage': 'pick',
            'expires': time.time() + WIZARD_TTL,
        }
        return _edit_listing()

    def __str__(self):
        return _listing()


async def _answer(message, text: str) -> bool:
    edited = await edit_text(message, text)
    reactions_fix.update_hash(edited, in_memory=False)
    return False


async def wizard_hook(message, is_edit: bool):
    state = wizard.get(message.chat.id)
    if is_edit or state is None or not message.outgoing:
        return None
    if state['expires'] < time.time():
        wizard.pop(message.chat.id, None)
        return None
    text = get_text(message).strip()
    if text.lower() in QUIT_WORDS:
        wizard.pop(message.chat.id, None)
        return await _answer(message, t('settings.edit_cancelled'))
    keys = list(SETTINGS)
    if state['stage'] == 'pick':
        if not text.isdigit() or not 1 <= int(text) <= len(keys):
            wizard.pop(message.chat.id, None)
            return None
        key = keys[int(text) - 1]
        state.update(stage='value', key=key, expires=time.time() + WIZARD_TTL)
        return await _answer(
            message,
            t(
                'settings.edit_prompt',
                name=key,
                value=_current(key),
                default=DEFAULTS[key],
                kind=t(f'settings.kind_{SETTINGS[key].kind}'),
            ),
        )
    key = state['key']
    setting = SETTINGS[key]
    if text == '-':
        wizard.pop(message.chat.id, None)
        return await _answer(message, _change(key, reset=True))
    try:
        value = setting.validate(_parse_for_kind(setting.kind, text))
    except ValueError as e:
        return await _answer(message, t('settings.invalid', name=key, reason=e))
    wizard.pop(message.chat.id, None)
    return await _answer(message, _change(key, value))


kurpy.api.variables['settings'] = SettingsObject()
kurpy.api.exec_hooks.add('settings_wizard', wizard_hook)

__all__ = []
