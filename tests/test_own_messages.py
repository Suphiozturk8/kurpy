from types import SimpleNamespace

import pytest

from kurpy.api.utils import is_own_message, outgoing_messages_filter


def _message(outgoing=False, is_self=None, forward=None, via=None, service=None):
    sender = None if is_self is None else SimpleNamespace(is_self=is_self)
    return SimpleNamespace(
        outgoing=outgoing,
        from_user=sender,
        forward_origin=forward,
        via_bot=via,
        service=service,
    )


@pytest.mark.parametrize(
    ('message', 'own'),
    [
        (_message(outgoing=True, is_self=True), True),
        (_message(outgoing=False, is_self=True), True),
        (_message(outgoing=True), True),
        (_message(outgoing=False, is_self=False), False),
        (_message(outgoing=False), False),
    ],
)
def test_own_messages_include_saved_messages(message, own):
    assert is_own_message(message) is own


def test_a_message_without_a_sender_field_still_works():
    assert is_own_message(SimpleNamespace(outgoing=True)) is True
    assert is_own_message(SimpleNamespace(outgoing=False)) is False


def test_the_code_filter_accepts_saved_messages_but_not_other_people():
    assert outgoing_messages_filter(_message(outgoing=False, is_self=True))
    assert outgoing_messages_filter(_message(outgoing=True, is_self=True))
    assert not outgoing_messages_filter(_message(outgoing=False, is_self=False))


@pytest.mark.parametrize('extra', [{'forward': object()}, {'via': object()}, {'service': object()}])
def test_the_code_filter_still_skips_forwards_bots_and_service_messages(extra):
    assert not outgoing_messages_filter(_message(outgoing=False, is_self=True, **extra))
