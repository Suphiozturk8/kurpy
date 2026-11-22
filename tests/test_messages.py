from types import SimpleNamespace

import pytest
from pyrogram import enums
from pyrogram.types import MessageEntity

from conftest import run
from kurpy.api.parse_kurpy_message import parse_kurpy_message
from kurpy.api.targets import LINK_RGX, parse_ref
from kurpy.api.utils import Utf16CodepointsWrapper
from kurpy.engine import message_design, output_tags, reactions_fix
from kurpy.engine.reactions_fix import ReactionsFixResult
from kurpy.i18n import get_language, set_language


def _message(text, entities=None, message_id=1):
    return SimpleNamespace(
        id=message_id,
        chat=SimpleNamespace(id=10),
        text=text,
        caption=None,
        entities=entities,
        caption_entities=None,
    )


def test_utf16_length_and_slicing():
    text = Utf16CodepointsWrapper('a\U0001f600b')
    assert len(text) == 4
    assert text[1:3] == '\U0001f600'
    assert text[-1] == 'b'
    with pytest.raises(IndexError):
        text[4]


@pytest.mark.parametrize(
    ('code', 'tag'),
    [
        ('print(1)\n# raw', 'raw'),
        ('print(1)\n#FILE\n\n', 'file'),
        ('print(1)  # saved', 'saved'),
        ('print(1)\n# just a comment', None),
        ('# raw\nprint(1)', None),
        ('print(1)', None),
    ],
)
def test_output_tags(code, tag):
    assert output_tags.parse(code) == tag


def test_output_chunks():
    assert output_tags.chunks('abcdef', 4) == ['abcd', 'ef']
    assert output_tags.chunks('') == ['']


@pytest.fixture
def captured_edit(monkeypatch):
    edits = []

    async def fake_edit_text(message, text, entities=None):
        edits.append((text, entities))
        return _message(text, entities, message.id)

    monkeypatch.setattr(message_design, 'edit_text', fake_edit_text)
    monkeypatch.setattr(reactions_fix, 'update_hash', lambda *args, **kwargs: None)
    previous = get_language()
    set_language('en')
    yield edits
    set_language(previous)


def test_edit_message_layout(captured_edit):
    run(message_design.edit_message(_message('x'), '\U0001f600 + 1\n', '42', elapsed=0.5))
    text, entities = captured_edit[0]
    assert text == '\U0001f600 + 1\n\nResult\n42\nTime: 0.500 s'
    kinds = {entity.type: (entity.offset, entity.length) for entity in entities}
    assert kinds[enums.MessageEntityType.PRE] == (0, 6)
    assert kinds[enums.MessageEntityType.BOLD] == (8, 6)
    assert kinds[enums.MessageEntityType.CODE] == (15, 2)


def test_error_title_and_empty_result(captured_edit):
    run(message_design.edit_message(_message('x'), '1/0', None, traceback='ZeroDivisionError'))
    run(message_design.edit_message(_message('x'), 'x = 1', None))
    assert captured_edit[0][0] == '1/0\n\nError\nZeroDivisionError'
    assert captured_edit[1][0] == 'x = 1\n\nResult\nNone'


def test_edited_message_is_recognised(captured_edit):
    run(message_design.edit_message(_message('x'), 'print(5)', '', output='5'))
    text, entities = captured_edit[0]
    parsed = parse_kurpy_message(_message(text, entities))
    assert parsed.is_kurpy_message
    assert parsed.code == 'print(5)'
    assert parsed.result == '5'
    assert not parse_kurpy_message(_message('print(5)')).is_kurpy_message


def test_reaction_edits_are_ignored():
    entity = MessageEntity(type=enums.MessageEntityType.BOLD, offset=0, length=2)
    message = _message('hi there', [entity], message_id=777)
    assert reactions_fix.check_hash(message) is ReactionsFixResult.SHOW_WARNING
    reactions_fix.update_hash(message)
    assert reactions_fix.check_hash(message) is ReactionsFixResult.IGNORE
    assert (
        reactions_fix.check_hash(_message('changed', [entity], 777)) is ReactionsFixResult.EVALUATE
    )


@pytest.mark.parametrize(
    ('value', 'ref'),
    [
        (None, None),
        (True, None),
        (123, 123),
        ('-100123', -100123),
        ('@User', 'User'),
        ('https://t.me/channel', 'channel'),
        ('self', 'me'),
        ('  ', None),
    ],
)
def test_parse_ref(value, ref):
    assert parse_ref(value) == ref


@pytest.mark.parametrize(
    ('link', 'groups'),
    [
        ('https://t.me/c/123/45', ('c/', '123', '45')),
        ('t.me/channel/45', (None, 'channel', '45')),
        ('https://t.me/group/12/45?single', (None, 'group', '45')),
    ],
)
def test_message_links(link, groups):
    assert LINK_RGX.match(link).groups() == groups
