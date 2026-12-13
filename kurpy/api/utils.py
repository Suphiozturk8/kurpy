import getpass
import inspect
import os
import socket
import subprocess
import tokenize
from io import BytesIO

from pyrogram import filters
from pyrogram.types import Message

from kurpy import app
from kurpy.i18n import t
from kurpy.system.directories import REPO_ROOT
from kurpy.system.utils import run_cmd
from kurpy.system.version import __version__


def _get_git_commit() -> str | None:
    if not REPO_ROOT:
        return None
    try:
        return run_cmd(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO_ROOT)
    except (subprocess.CalledProcessError, OSError):
        return None


def _format_version(commit: str | None) -> str:
    return f'{__version__} ({commit})' if commit else __version__


_RUNNING_COMMIT = _get_git_commit()


def get_installed_version() -> str:
    return _format_version(_get_git_commit())


def get_running_version() -> str:
    return _format_version(_RUNNING_COMMIT)


def get_user():
    try:
        return getpass.getuser()
    except (KeyError, OSError):
        return str(os.getuid()) if hasattr(os, 'getuid') else 'unknown'


def get_hostname():
    return socket.gethostname()


async def try_await(func, *args, **kwargs):
    res = func(*args, **kwargs)
    if inspect.isawaitable(res):
        res = await res
    return res


def is_own_message(message: Message) -> bool:
    sender = getattr(message, 'from_user', None)
    return bool(message.outgoing or (sender is not None and sender.is_self))


def is_saved_messages(message: Message) -> bool:
    my_id = getattr(getattr(app.client, 'me', None), 'id', None)
    return my_id is not None and message.chat.id == my_id


def outgoing_messages_filter(message: Message) -> bool:
    return bool(
        is_own_message(message)
        and not message.forward_origin
        and not message.via_bot
        and not message.service
    )


async def _outgoing_messages_check(_, __, message: Message) -> bool:
    return outgoing_messages_filter(message)


outgoing_messages = filters.create(_outgoing_messages_check, 'OutgoingMessages')


def tokenize_string(s: str) -> list[tokenize.TokenInfo] | None:
    try:
        return list(tokenize.tokenize(BytesIO(s.encode('utf-8')).readline))
    except (IndentationError, tokenize.TokenError):
        return None


def untokenize_to_string(tokens: list[tokenize.TokenInfo]) -> str:
    return tokenize.untokenize(tokens).decode('utf-8')


class Utf16CodepointsWrapper(str):
    def __len__(self):
        return len(self.encode('utf-16-le')) // 2

    def __getitem__(self, item):
        data = self.encode('utf-16-le')
        count = len(data) // 2
        if isinstance(item, slice):
            start, stop, step = item.indices(count)
            if step == 1:
                chunk = data[start * 2 : max(start, stop) * 2]
            else:
                chunk = b''.join(data[i * 2 : i * 2 + 2] for i in range(start, stop, step))
        elif isinstance(item, int):
            position = item + count if item < 0 else item
            if not 0 <= position < count:
                raise IndexError(t('error.index_out_of_range', index=item))
            chunk = data[position * 2 : position * 2 + 2]
        else:
            raise TypeError(t('error.unsupported_type', type=type(item)))
        return chunk.decode('utf-16-le', errors='replace')


__all__ = [
    'get_installed_version',
    'get_running_version',
    'get_user',
    'get_hostname',
    'try_await',
    'outgoing_messages_filter',
    'outgoing_messages',
    'tokenize_string',
    'untokenize_to_string',
    'Utf16CodepointsWrapper',
]
