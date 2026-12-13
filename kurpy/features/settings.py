"""
name: settings
origin: kurpy://builtin_module/settings
priority: 850
"""

import asyncio
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from time import perf_counter
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pyrogram import errors

import kurpy.api
from kurpy import app
from kurpy.api import config
from kurpy.api.config import DEFAULTS
from kurpy.api.messages import get_text
from kurpy.api.utils import is_own_message
from kurpy.engine import message_design, setting_links, settings_wizard
from kurpy.engine.ai_client import PROVIDERS
from kurpy.engine.autodelete import MAX_DELAY, MIN_DELAY
from kurpy.engine.eval_message import mask_output
from kurpy.engine.scheduler import scheduler
from kurpy.engine.utils import FALSE_WORDS, TRUE_WORDS
from kurpy.i18n import LANGUAGE_NAMES, is_supported, set_language, t

PROTECTED = ('core.api_id', 'core.api_hash', 'core.proxy')
WIZARD_TTL = 120.0
logger = logging.getLogger('kurpy.features.settings')
QUIT_WORDS = ('q', 'quit', 'cancel')
BACK_WORDS = ('b', 'back')


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(t('settings.expect_number'))
    return value


def _delay(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not MIN_DELAY <= value <= MAX_DELAY
    ):
        raise ValueError(t('settings.expect_delay', min=f'{MIN_DELAY:g}', max=f'{MAX_DELAY:g}'))
    return value


def _log_chat(value):
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    value = _text(value).strip()
    if value and not LOG_CHAT_RGX.match(value):
        raise ValueError(t('settings.expect_chat'))
    return value


def _timezone(value):
    value = _text(value).strip()
    if value:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            raise ValueError(t('settings.expect_timezone')) from None
    return value


def _boolean(value):
    if not isinstance(value, bool):
        raise ValueError(t('settings.expect_bool'))
    return value


def _language(value):
    if not is_supported(value):
        raise ValueError(t('settings.expect_choice', choices=', '.join(LANGUAGE_NAMES)))
    return value


def _level(value):
    value = str(value).upper()
    if value not in settings_wizard.LOG_LEVELS:
        raise ValueError(t('settings.expect_choice', choices=', '.join(settings_wizard.LOG_LEVELS)))
    return value


def _provider(value):
    value = str(value).lower()
    if value not in PROVIDERS:
        raise ValueError(t('settings.expect_choice', choices=', '.join(PROVIDERS)))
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


LOG_CHAT_RGX = re.compile(r'^(-?\d+|@?[A-Za-z][A-Za-z0-9_]{3,31})$')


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
    'core.mask_saved_messages': Setting(_boolean, 'bool'),
    'core.pretty_output': Setting(_boolean, 'bool'),
    'core.confirm_dangerous': Setting(_boolean, 'bool'),
    'core.max_output_kb': Setting(_number, 'number'),
    'core.shell_max_kb': Setting(_number, 'number'),
    'core.max_module_kb': Setting(_number, 'number'),
    'core.max_memory_mb': Setting(_number, 'number'),
    'core.persist_vars': Setting(_boolean, 'bool'),
    'core.disabled_modules': Setting(_string_list, 'list', needs_restart=True),
    'core.failure_digest_hours': Setting(_number, 'number'),
    'core.log_chat': Setting(_log_chat, 'text'),
    'core.flood_max_wait': Setting(_number, 'number'),
    'core.timezone': Setting(_timezone, 'text', apply=lambda _: scheduler.reschedule()),
    'core.help_auto_delete': Setting(_boolean, 'bool'),
    'core.help_delete_after': Setting(_delay, 'number'),
    'ai.provider': Setting(_provider, 'choice'),
    'ai.model': Setting(_text, 'text'),
    'ai.base_url': Setting(_url, 'text'),
    'ai.max_tokens': Setting(_number, 'number'),
    'ai.max_context': Setting(_number, 'number'),
    'ai.memory': Setting(_number, 'number'),
    'ai.stream': Setting(_boolean, 'bool'),
}

wizard: dict[int, dict] = {}
_tasks: set[asyncio.Task] = set()


def _current(key: str):
    value = config.get(key)
    return DEFAULTS[key] if value is None else value


def _item(key: str) -> str:
    if key in SETTINGS:
        return settings_wizard.render_item(key, _current(key))
    return f'{key} = {config.get(key)}'


def _listing() -> str:
    protected = {
        key: t('settings.hidden') if config.get(key) is not None else '-' for key in PROTECTED
    }
    return settings_wizard.render_overview(_current, protected)


@dataclass(frozen=True)
class Outcome:
    kind: str
    name: str
    value: Any = None
    reason: str = ''
    restart: bool = False

    @property
    def saved(self) -> bool:
        return self.kind in ('set', 'reset')


def _apply(key, value=None, reset: bool = False) -> Outcome:
    key = str(key)
    if key in PROTECTED:
        return Outcome('protected', key)
    if key not in SETTINGS:
        return Outcome('unknown', key)

    setting = SETTINGS.get(key)
    if reset:
        config.unset(key)
        if setting and setting.apply:
            setting.apply(DEFAULTS[key])
        return Outcome('reset', key)
    if value is None:
        return Outcome('item', key)

    if setting:
        try:
            value = setting.validate(value)
        except ValueError as e:
            return Outcome('invalid', key, reason=str(e))
    config.set(key, value)
    if setting and setting.apply:
        setting.apply(value)
    return Outcome('set', key, value, restart=bool(setting and setting.needs_restart))


def _describe(outcome: Outcome) -> str:
    if outcome.kind == 'item':
        return _item(outcome.name)
    if outcome.kind == 'invalid':
        return t('settings.invalid', name=outcome.name, reason=outcome.reason)
    if outcome.kind == 'set':
        text = t('settings.set', name=outcome.name, value=outcome.value)
        return text + t('settings.restart_needed') if outcome.restart else text
    if outcome.kind == 'reset':
        return t('settings.reset', name=outcome.name)
    if outcome.kind == 'protected':
        return t('settings.protected', name=outcome.name)
    return t('settings.unknown', name=outcome.name)


def _parse_for_kind(kind: str, raw: str):
    if kind == 'bool':
        word = raw.strip().lower()
        if word in (*TRUE_WORDS, '1'):
            return True
        if word in (*FALSE_WORDS, '0'):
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
    return settings_wizard.render_listing(_current)


def _prompt(key: str) -> str:
    return settings_wizard.render_prompt(key, SETTINGS[key].kind, _current(key), DEFAULTS[key])


def _code_of(message) -> str:
    parsed = kurpy.api.parse_kurpy_message(message)
    return parsed.code if parsed.is_kurpy_message else get_text(message)


def _spawn(coroutine) -> None:
    task = asyncio.get_running_loop().create_task(coroutine)
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


def _begin(message, **state) -> dict:
    session = {
        'chat': message.chat.id,
        'message': message,
        'code': _code_of(message),
        'started': perf_counter(),
        'expires': time.time() + WIZARD_TTL,
        'changes': [],
        **state,
    }
    if previous := wizard.pop(session['chat'], None):
        _spawn(_finish(previous))
    wizard[session['chat']] = session
    _spawn(_watch(session))
    return session


async def _render(session: dict, screen: str) -> None:
    message = session['message']
    await kurpy.api.cancel_initial_edit(message)
    try:
        await message_design.edit_message(
            message, session['code'], output=mask_output(message, screen), is_running=True
        )
    except errors.RPCError:
        logger.warning(t('log.settings_block_lost'), exc_info=True)
        wizard.pop(session['chat'], None)


async def _close(session: dict, note: str = '') -> None:
    if wizard.get(session['chat']) is not session:
        return
    wizard.pop(session['chat'], None)
    await _finish(session, note)


async def _finish(session: dict, note: str = '') -> None:
    lines = [*session['changes'], note]
    result = '\n'.join(line for line in lines if line) or t('settings.edit_cancelled')
    message = session['message']
    try:
        await message_design.edit_message(
            message,
            session['code'],
            mask_output(message, result),
            elapsed=perf_counter() - session['started'],
        )
    except errors.RPCError:
        logger.warning(t('log.settings_block_lost'), exc_info=True)


async def _watch(session: dict) -> None:
    while wizard.get(session['chat']) is session:
        delay = session['expires'] - time.time()
        if delay <= 0:
            await _close(session, t('settings.edit_timeout'))
            return
        await asyncio.sleep(delay)


async def _discard(message) -> None:
    try:
        await message.delete()
    except errors.RPCError:
        logger.warning(t('log.settings_delete_failed'), exc_info=True)


def _after(session: dict, outcome: Outcome, key=None, value=None) -> str | None:
    described = _describe(outcome)
    session['changes'].append(described)
    following = setting_links.next_key(session.setdefault('queue', []), key, value)
    if following is not None:
        session['key'] = following
        return f'{described}\n\n{_prompt(following)}'
    if session.get('direct'):
        return None
    session.update(stage='pick')
    session.pop('key', None)
    return f'{described}\n\n{_edit_listing()}'


def _answer(session: dict, text: str) -> str | None:
    word = text.lower()
    if word in QUIT_WORDS:
        return None
    if session['stage'] == 'pick':
        key, matches = settings_wizard.resolve(text)
        if key is None:
            return settings_wizard.unknown_pick(text, matches)
        session.update(stage='value', key=key, queue=[])
        return _prompt(key)
    if word in BACK_WORDS:
        if session.get('direct'):
            return None
        session.update(stage='pick')
        session.pop('key', None)
        return _edit_listing()
    key = session['key']
    setting = SETTINGS[key]
    if text == '-':
        return _after(session, _apply(key, reset=True))
    try:
        value = setting.validate(_parse_for_kind(setting.kind, text))
    except ValueError as e:
        return t('settings.invalid', name=key, reason=e)
    return _after(session, _apply(key, value), key, value)


async def wizard_hook(message, is_edit: bool):
    session = wizard.get(message.chat.id)
    if is_edit or session is None or not is_own_message(message):
        return None
    if session['expires'] < time.time():
        return None
    text = get_text(message).strip()
    if not text:
        return None
    session['expires'] = time.time() + WIZARD_TTL
    screen = _answer(session, text)
    await _discard(message)
    if screen is None:
        await _close(session)
    else:
        await _render(session, screen)
    return False


class SettingsObject:
    def __call__(self, key: str | None = None, value=None, reset: bool = False):
        if key is None:
            return _listing()
        outcome = _apply(key, value, reset)
        message = app.ctx.msg
        if not outcome.saved or reset or value is None or message is None:
            return _describe(outcome)
        queue: list[str] = []
        following = setting_links.next_key(queue, outcome.name, outcome.value)
        if following is None:
            return _describe(outcome)
        described = _describe(outcome)
        session = _begin(
            message, stage='value', key=following, queue=queue, direct=True, changes=[described]
        )
        app.ctx.is_manual_output = True
        _spawn(_render(session, f'{described}\n\n{_prompt(following)}'))
        return None

    async def edit(self):
        message = app.ctx.msg
        if message is None:
            return t('error.message_only')
        session = _begin(message, stage='pick')
        app.ctx.is_manual_output = True
        await _render(session, _edit_listing())
        return None

    def __str__(self):
        return _listing()


kurpy.api.variables['settings'] = SettingsObject()
kurpy.api.exec_hooks.add('settings_wizard', wizard_hook)

__all__ = []
