from collections.abc import Callable

from kurpy.api.config import DEFAULTS
from kurpy.engine.ai_client import PROVIDERS
from kurpy.engine.autodelete import MAX_DELAY, MIN_DELAY
from kurpy.i18n import LANGUAGE_NAMES, t

LOG_LEVELS = ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')

GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        'general',
        (
            'core.language',
            'core.log_level',
            'core.timezone',
            'core.persist_vars',
            'core.disabled_modules',
        ),
    ),
    (
        'limits',
        (
            'core.initial_edit_delay',
            'core.eval_timeout',
            'core.shell_timeout',
            'core.max_output_kb',
            'core.shell_max_kb',
            'core.max_module_kb',
            'core.max_memory_mb',
            'core.flood_max_wait',
        ),
    ),
    ('privacy', ('core.mask_phone', 'core.mask_saved_messages', 'core.confirm_dangerous')),
    ('output', ('core.pretty_output', 'core.help_auto_delete', 'core.help_delete_after')),
    ('notices', ('core.log_chat', 'core.failure_digest_hours')),
    (
        'ai',
        (
            'ai.provider',
            'ai.model',
            'ai.base_url',
            'ai.max_tokens',
            'ai.max_context',
            'ai.memory',
            'ai.stream',
        ),
    ),
)

CHOICES: dict[str, tuple[str, ...]] = {
    'core.language': tuple(LANGUAGE_NAMES),
    'core.log_level': LOG_LEVELS,
    'ai.provider': tuple(PROVIDERS),
}
RANGES: dict[str, tuple[float, float]] = {'core.help_delete_after': (MIN_DELAY, MAX_DELAY)}


def ordered_keys() -> tuple[str, ...]:
    return tuple(key for _, keys in GROUPS for key in keys)


def resolve(text: str) -> tuple[str | None, list[str]]:
    keys = ordered_keys()
    word = text.strip().lower()
    if word.isascii() and word.isdigit():
        number = int(word)
        return (keys[number - 1], []) if 1 <= number <= len(keys) else (None, [])
    if word in keys:
        return word, []
    found = [key for key in keys if word and word in key]
    if len(found) == 1:
        return found[0], []
    return None, found


def show(value: object) -> object:
    return t('settings.empty') if value == '' else value


def value_hint(key: str, kind: str) -> str:
    if key in CHOICES:
        return t('settings.hint_choices', choices=', '.join(CHOICES[key]))
    if key in RANGES:
        low, high = RANGES[key]
        return t('settings.hint_range', min=f'{low:g}', max=f'{high:g}')
    return t(f'settings.kind_{kind}')


def render_prompt(key: str, kind: str, value: object, default: object) -> str:
    return t(
        'settings.edit_prompt',
        name=key,
        description=t(f'settings.desc.{key}'),
        value=show(value),
        default=show(default),
        hint=value_hint(key, kind),
    )


def _groups(current: Callable[[str], object], line: Callable[[int, str, object], str]) -> str:
    blocks = []
    number = 0
    for group, keys in GROUPS:
        lines = [t(f'settings.group_{group}')]
        for key in keys:
            number += 1
            lines.append(line(number, key, current(key)))
        blocks.append('\n'.join(lines))
    return '\n\n'.join(blocks)


def render_listing(current: Callable[[str], object]) -> str:
    def line(number: int, key: str, value: object) -> str:
        return f'{number}. {key} = {show(value)} - {t(f"settings.desc.{key}")}'

    return t('settings.edit_pick', items=_groups(current, line))


def render_item(key: str, value: object) -> str:
    value = show(value)
    text = f'{key} = {value} - {t(f"settings.desc.{key}")}'
    default = show(DEFAULTS[key])
    if value != default:
        text += f' ({t("settings.was", default=default)})'
    return text


def render_overview(current: Callable[[str], object], protected: dict[str, str]) -> str:
    def line(_: int, key: str, value: object) -> str:
        return render_item(key, value)

    lines = '\n'.join(f'{key} = {value}' for key, value in protected.items())
    items = f'{_groups(current, line)}\n\n{t("settings.group_protected")}\n{lines}'
    return t('settings.list', items=items)


def unknown_pick(text: str, matches: list[str]) -> str:
    if matches:
        return t('settings.edit_ambiguous', matches=', '.join(matches))
    return t('settings.edit_unknown', text=text, count=len(ordered_keys()))


__all__ = [
    'CHOICES',
    'GROUPS',
    'LOG_LEVELS',
    'RANGES',
    'ordered_keys',
    'render_item',
    'render_listing',
    'render_overview',
    'render_prompt',
    'resolve',
    'show',
    'unknown_pick',
    'value_hint',
]
