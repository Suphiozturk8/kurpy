"""Keep the full docs sources (docs/src) and the docs site in step with the code and with each other."""

import importlib.util
import re
import tomllib

import pytest
import yaml

from conftest import PROJECT_ROOT
from kurpy.api.config import DEFAULTS
from kurpy.i18n import LOCALES_DIR

READMES = {
    'en': PROJECT_ROOT / 'docs' / 'src' / 'README.en.md',
    'tr': PROJECT_ROOT / 'docs' / 'src' / 'README.tr.md',
}
SHORT_READMES = {'en': PROJECT_ROOT / 'README.md', 'tr': PROJECT_ROOT / 'README.tr.md'}
LANGUAGE_LINKS = {'en': 'English | [Türkçe](README.tr.md)', 'tr': '[English](README.md) | Türkçe'}
ENVIRONMENT_VARIABLES = ('KURPY_API_ID', 'KURPY_API_HASH', 'KURPY_LANG', 'KURPY_DATA')


def _read(language: str) -> str:
    return READMES[language].read_text(encoding='utf-8')


@pytest.mark.parametrize('language', READMES)
def test_readme_starts_with_language_links(language):
    assert _read(language).splitlines()[0] == LANGUAGE_LINKS[language]


@pytest.mark.parametrize('language', READMES)
def test_readme_documents_every_setting_and_variable(language):
    text = _read(language)
    missing = [key for key in [*DEFAULTS, *ENVIRONMENT_VARIABLES] if f'`{key}`' not in text]
    assert missing == []


def test_documented_environment_variables_are_read_by_the_code():
    source = '\n'.join(
        path.read_text(encoding='utf-8') for path in PROJECT_ROOT.glob('kurpy/**/*.py')
    )
    assert all(f"'{name}'" in source for name in ENVIRONMENT_VARIABLES)


@pytest.mark.parametrize('language', READMES)
def test_readme_lists_every_command_of_the_builtin_help(language):
    text = _read(language)
    help_data = yaml.safe_load((LOCALES_DIR / language / 'help.yml').read_text(encoding='utf-8'))
    missing = [
        entry['usage']
        for category in help_data['categories']
        for entry in category['entries']
        if f'| `{entry["usage"]}` |' not in text
    ]
    assert missing == []


def _outline(text: str) -> dict[str, int]:
    return {
        'sections': len(re.findall(r'^#{2,3} ', text, re.MULTILINE)),
        'table rows': len(re.findall(r'^\| ', text, re.MULTILINE)),
        'code blocks': text.count('```'),
        'list items': len(re.findall(r'^(?:- |\d+\. )', text, re.MULTILINE)),
    }


def test_readmes_have_the_same_structure():
    assert _outline(_read('tr')) == _outline(_read('en'))


def test_readmes_state_the_supported_python_version():
    pyproject = tomllib.loads((PROJECT_ROOT / 'pyproject.toml').read_text(encoding='utf-8'))
    minimum = pyproject['project']['requires-python'].removeprefix('>=')
    for language in READMES:
        assert f'| Python | {minimum} ' in _read(language)


@pytest.mark.parametrize('language', SHORT_READMES)
def test_short_readme_links_to_the_docs_site(language):
    lines = SHORT_READMES[language].read_text(encoding='utf-8').splitlines()
    assert lines[0] == LANGUAGE_LINKS[language]
    assert any('github.io/kurpy' in line for line in lines)


@pytest.mark.parametrize('language', READMES)
def test_docs_site_lists_every_builtin_command(language):
    spec = importlib.util.spec_from_file_location('docs_build', PROJECT_ROOT / 'docs' / 'build.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    help_data = yaml.safe_load((LOCALES_DIR / language / 'help.yml').read_text(encoding='utf-8'))
    expected = sum(len(category['entries']) for category in help_data['categories'])
    assert module.commands(language).count('class="e"') == expected
