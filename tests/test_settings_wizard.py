import pytest

from kurpy.api.config import DEFAULTS
from kurpy.engine import setting_links, settings_wizard
from kurpy.i18n import CATALOGS, t

LANGUAGES = sorted(CATALOGS)


def test_groups_cover_every_setting_once():
    keys = settings_wizard.ordered_keys()
    assert len(keys) == len(set(keys))
    assert set(keys) == set(DEFAULTS)


@pytest.mark.parametrize('language', LANGUAGES)
def test_every_setting_and_group_is_described(language):
    catalog = CATALOGS[language]
    for group, keys in settings_wizard.GROUPS:
        assert f'settings.group_{group}' in catalog
        for key in keys:
            assert f'settings.desc.{key}' in catalog


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('1', 'core.language'),
        ('28', 'ai.stream'),
        (' 3 ', 'core.timezone'),
        ('ai.model', 'ai.model'),
        ('AI.MODEL', 'ai.model'),
        ('model', 'ai.model'),
        ('stream', 'ai.stream'),
        ('language', 'core.language'),
    ],
)
def test_resolve_finds_one_setting(text, expected):
    assert settings_wizard.resolve(text) == (expected, [])


@pytest.mark.parametrize('text', ['0', '29', '999', '²', 'nope', '', '  '])
def test_resolve_rejects_unknown_picks(text):
    assert settings_wizard.resolve(text) == (None, [])


def test_resolve_reports_ambiguous_names():
    key, matches = settings_wizard.resolve('timeout')
    assert key is None
    assert matches == ['core.eval_timeout', 'core.shell_timeout']


def test_unknown_pick_messages():
    ambiguous = settings_wizard.unknown_pick('timeout', ['core.eval_timeout', 'core.shell_timeout'])
    assert 'core.eval_timeout, core.shell_timeout' in ambiguous
    unknown = settings_wizard.unknown_pick('zzz', [])
    assert 'zzz' in unknown
    assert '28' in unknown


def test_listing_is_grouped_and_numbered():
    text = settings_wizard.render_listing(lambda key: DEFAULTS[key])
    lines = text.splitlines()
    assert t('settings.group_general') in lines
    assert t('settings.group_ai') in lines
    numbered = [line for line in lines if line.split('.', 1)[0].isdigit()]
    assert [line.split('.', 1)[0] for line in numbered] == [str(n) for n in range(1, 29)]
    assert t('settings.desc.core.language') in text
    assert len(text) < 3000


def test_listing_shows_empty_values_in_words():
    text = settings_wizard.render_listing(lambda key: DEFAULTS[key])
    assert f'core.log_chat = {t("settings.empty")} - ' in text


def test_prompt_lists_choices_and_ranges():
    language = settings_wizard.render_prompt('core.language', 'choice', 'tr', 'tr')
    assert 'tr, en' in language
    level = settings_wizard.render_prompt('core.log_level', 'choice', 'INFO', 'INFO')
    assert 'DEBUG, INFO, WARNING, ERROR, CRITICAL' in level
    provider = settings_wizard.render_prompt('ai.provider', 'choice', 'gemini', 'anthropic')
    assert 'anthropic' in provider
    assert 'ollama' in provider
    delay = settings_wizard.render_prompt('core.help_delete_after', 'number', 60, 60)
    assert '5' in delay
    assert '86400' in delay


def test_prompt_shows_description_current_and_default():
    prompt = settings_wizard.render_prompt('ai.memory', 'number', 4, 0)
    assert 'ai.memory' in prompt
    assert t('settings.desc.ai.memory') in prompt
    assert '4' in prompt
    assert t('settings.kind_number') in prompt


def test_choices_and_ranges_name_real_settings():
    keys = set(settings_wizard.ordered_keys())
    assert set(settings_wizard.CHOICES) <= keys
    assert set(settings_wizard.RANGES) <= keys


def test_linked_settings_are_real_settings():
    keys = set(settings_wizard.ordered_keys())
    for source, _, target in setting_links.LINKS:
        assert {source, target} <= keys


def test_overview_is_grouped_with_descriptions_and_marks_changes():
    def current(key):
        return 15 if key == 'core.eval_timeout' else DEFAULTS[key]

    text = settings_wizard.render_overview(current, {'core.api_id': 'x', 'core.proxy': '-'})
    lines = text.splitlines()
    assert t('settings.group_general') in lines
    assert t('settings.group_protected') in lines
    assert t('settings.desc.core.language') in text
    assert f'core.log_chat = {t("settings.empty")} - ' in text
    assert 'core.api_id = x' in lines
    changed = [line for line in lines if line.startswith('core.eval_timeout')]
    assert changed[0].endswith(f'({t("settings.was", default=0)})')
    untouched = [line for line in lines if line.startswith('core.shell_timeout')]
    assert t('settings.was', default=60) not in untouched[0]
