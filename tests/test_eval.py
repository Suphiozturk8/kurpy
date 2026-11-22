import pytest

import kurpy.api
from conftest import run
from kurpy.api import config
from kurpy.api.parse_code import parse_code
from kurpy.engine import results
from kurpy.engine.context import OutputLimitExceeded
from kurpy.engine.utils import format_traceback
from kurpy.system.directories import PACKAGE_DIR


def test_last_expression_is_the_result(evaluate):
    result = evaluate('x = 2\nx ** 10')
    assert result.result == 1024
    assert not result.output


def test_print_output_is_captured(evaluate):
    result = evaluate('print("hello")\nprint("world", file=__import__("sys").stderr)')
    assert result.output == 'world\nhello\n'
    assert result.result is None


def test_variables_persist_between_runs(evaluate):
    evaluate('kept_value = [1, 2]')
    assert evaluate('kept_value + [3]').result == [1, 2, 3]
    kurpy.api.variables.pop('kept_value')


def test_trailing_semicolon_hides_the_result(evaluate):
    assert evaluate('1 + 1;').result is None


def test_return_and_await_work_at_top_level(evaluate):
    assert evaluate('import asyncio\nawait asyncio.sleep(0)\nreturn 5').result == 5
    assert evaluate('async def three():\n    return 3\nthree().await').result == 3
    assert evaluate('async def four():\n    return 4\nfour()').result == 4


def test_builtin_transformers(evaluate):
    assert evaluate('from math import *\nround(pi, 2)').result == 3.14
    assert evaluate('print(“hi”)').output == 'hi\n'
    assert evaluate('1 + 1').result == 2


def test_syntax_errors_are_raised(evaluate):
    with pytest.raises(SyntaxError):
        evaluate('def broken(:')


def test_tracebacks_hide_kurpy_frames(evaluate):
    with pytest.raises(ZeroDivisionError):
        try:
            evaluate('value = 1\nvalue / 0')
        except ZeroDivisionError:
            short, full = format_traceback()
            raise
    assert 'ZeroDivisionError' in short
    assert 'value / 0' in short
    assert str(PACKAGE_DIR) not in full


def test_missing_module_gets_a_pip_hint(evaluate):
    with pytest.raises(ModuleNotFoundError):
        try:
            evaluate('import kurpy_missing_package_x')
        except ModuleNotFoundError:
            short, _ = format_traceback()
            raise
    assert 'pip("kurpy_missing_package_x")' in short


def test_output_limit_stops_the_code(evaluate):
    config.set('core.max_output_kb', 1)
    try:
        with pytest.raises(OutputLimitExceeded):
            evaluate('print("x" * 5000)')
    finally:
        config.unset('core.max_output_kb')


@pytest.mark.parametrize(
    ('text', 'is_code'),
    [
        ('hello world', False),
        ('merhaba', False),
        ('5', False),
        ('ok?', False),
        ('print("x")', True),
        ('2 ** 10', True),
        ('x = 1', True),
        ('help', False),
    ],
)
def test_plain_text_is_not_treated_as_code(text, is_code):
    assert run(parse_code(text)).is_code is is_code


def test_parse_code_flags():
    parsed = run(parse_code('orig.text;', ignore_simple=False))
    assert parsed.uses_orig and parsed.quiet
    assert not run(parse_code('1 + 1  # done', ignore_simple=False)).quiet


def test_result_history():
    results.clear()
    variables: dict = {}
    results.record(variables, 'first')
    results.record(variables, 'second', 'first')
    results.record(variables, None, 'second')
    assert variables['_'] == 'second'
    assert results.get(1) == 'first'
    assert results.get(-1) == 'second'
    assert results.latest(2) == 'first'
    with pytest.raises(KeyError):
        results.get(99)
    with pytest.raises(IndexError):
        results.latest(0)
    results.clear()
