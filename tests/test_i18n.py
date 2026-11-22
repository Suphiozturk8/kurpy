import ast
import string

import pytest
import yaml

from conftest import PROJECT_ROOT
from kurpy.i18n import CATALOGS, DEFAULT_LANGUAGE, LOCALES_DIR

LANGUAGES = sorted(CATALOGS)


def _placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def _key_constants(node: ast.AST) -> list[str]:
    """Return the keys an expression can give: a literal, or both branches of `a if c else b`."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.IfExp):
        return _key_constants(node.body) + _key_constants(node.orelse)
    return []


def _keys_used_in_code() -> set[str]:
    """Collect message keys passed to t() and to helpers that call t() for the caller."""
    keys: set[str] = set()
    for path in (PROJECT_ROOT / 'kurpy').rglob('*.py'):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        assigned: dict[str, list[ast.AST]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                target = node.targets[0]
                if isinstance(target, ast.Name):
                    assigned.setdefault(target.id, []).append(node.value)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, 'id', getattr(node.func, 'attr', None))
            arguments = []
            if name == 't' and node.args:
                arguments.append(node.args[0])
            elif name == 'code_or_reply' and len(node.args) == 3:
                arguments.append(node.args[2])
            arguments += [k.value for k in node.keywords if k.arg and k.arg.endswith('_key')]
            for argument in arguments:
                values = (
                    assigned.get(argument.id, []) if isinstance(argument, ast.Name) else [argument]
                )
                for value in values:
                    keys.update(_key_constants(value))
    return keys


def test_catalogs_have_the_same_keys():
    reference = set(CATALOGS[DEFAULT_LANGUAGE])
    for language in LANGUAGES:
        assert set(CATALOGS[language]) == reference, language


@pytest.mark.parametrize('language', LANGUAGES)
def test_placeholders_match_the_default_language(language):
    for key, text in CATALOGS[DEFAULT_LANGUAGE].items():
        assert _placeholders(CATALOGS[language][key]) == _placeholders(text), key


def test_every_key_used_in_code_exists():
    missing = sorted(key for key in _keys_used_in_code() if key not in CATALOGS[DEFAULT_LANGUAGE])
    assert missing == []


def test_dynamic_setting_kind_keys_exist():
    for kind in ('bool', 'number', 'list', 'choice', 'text'):
        assert f'settings.kind_{kind}' in CATALOGS[DEFAULT_LANGUAGE]


def _help(language: str) -> dict:
    return yaml.safe_load((LOCALES_DIR / language / 'help.yml').read_text(encoding='utf-8'))


def _outline(language: str) -> list[tuple]:
    return [
        (
            category['key'],
            entry['name'],
            len(entry.get('parameters', [])),
            len(entry.get('examples', [])),
        )
        for category in _help(language)['categories']
        for entry in category['entries']
    ]


@pytest.mark.parametrize('language', LANGUAGES)
def test_help_files_describe_the_same_commands(language):
    assert _outline(language) == _outline(DEFAULT_LANGUAGE)


def test_no_unused_keys():
    used = _keys_used_in_code()
    unused = sorted(
        key
        for key in CATALOGS[DEFAULT_LANGUAGE]
        if key not in used and key != 'language.name' and not key.startswith('settings.kind_')
    )
    assert unused == []
