import re

import pytest
import yaml

from conftest import PROJECT_ROOT
from kurpy.api import config
from kurpy.api.config import DEFAULTS
from kurpy.system.directories import CONFIG_FILE


@pytest.fixture
def saved_config():
    backup = CONFIG_FILE.read_bytes() if CONFIG_FILE.exists() else None
    data = config.get(None)
    yield
    config.set(None, data)
    if backup is None:
        CONFIG_FILE.unlink(missing_ok=True)
    else:
        CONFIG_FILE.write_bytes(backup)


@pytest.mark.parametrize('value', [None, 'abc', '10', -5, True, [1]])
def test_number_falls_back_to_default_for_invalid_values(saved_config, value):
    config.set('core.max_output_kb', value)
    assert config.number('core.max_output_kb') == DEFAULTS['core.max_output_kb']
    assert config.number('core.max_output_kb', 7) == 7


def test_number_and_flag_read_valid_values(saved_config):
    config.set('core.eval_timeout', 2.5)
    config.set('core.mask_phone', False)
    assert config.number('core.eval_timeout') == 2.5
    assert config.flag('core.mask_phone') is False
    config.unset('core.mask_phone')
    assert config.flag('core.mask_phone') is True


def test_set_and_unset_nested_keys(saved_config):
    config.set('plugin.section.value', 3)
    assert config.get('plugin.section.value') == 3
    config.unset('plugin.section.value')
    assert config.get('plugin.section.value') is None
    config.unset('plugin.missing.value')
    config.set('plugin.text', 'abc')
    config.unset('plugin.text.inner')
    assert config.get('plugin.text') == 'abc'
    with pytest.raises(ValueError):
        config.unset('')


def test_load_round_trip(saved_config):
    config.set('core.language', 'en')
    config.load()
    assert config.get('core.language') == 'en'
    assert yaml.safe_load(CONFIG_FILE.read_text(encoding='utf-8'))['core']['language'] == 'en'


@pytest.mark.parametrize(
    ('text', 'error'), [('- a\n- b\n', ValueError), ('core: [unclosed\n', yaml.YAMLError)]
)
def test_load_rejects_invalid_files(saved_config, text, error):
    CONFIG_FILE.write_text(text, encoding='utf-8')
    with pytest.raises(error):
        config.load()


def test_settings_feature_covers_every_default():
    source = (PROJECT_ROOT / 'kurpy/features/settings.py').read_text(encoding='utf-8')
    keys = set(re.findall(r"'((?:core|ai)\.[a-z_]+)': Setting\(", source))
    assert keys == set(DEFAULTS)


def test_set_rejects_paths_that_would_corrupt_the_data(saved_config):
    config.set('plugin.text', 'abc')
    with pytest.raises(ValueError):
        config.set('plugin.text.inner', 1)
    with pytest.raises(ValueError):
        config.set('plugin.text.inner.deeper', 1)
    with pytest.raises(ValueError):
        config.set(None, 'not a mapping')
    assert config.get('plugin.text') == 'abc'
    assert isinstance(config.get(None), dict)
