"""Shared test setup.

Kurpy reads KURPY_DATA when it is imported, so the temporary data folder is
set before anything from kurpy is imported.
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ['KURPY_DATA'] = tempfile.mkdtemp(prefix='kurpy-tests-')

import pytest

import kurpy.api
from kurpy import app
from kurpy.api import config
from kurpy.engine import context as eval_context
from kurpy.system.directories import create_data_dirs

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class FakeClient:
    """The few Telegram client calls the tested code makes, recorded in memory."""

    def __init__(self):
        self.me = SimpleNamespace(phone_number='905551112233', is_premium=False)
        self.sent: list[tuple] = []
        self.deleted: list[tuple] = []
        self.history: list = []

    async def send_message(self, chat_id, text, **kwargs):
        self.sent.append(('message', chat_id, text))

    async def send_document(self, chat_id, document, **kwargs):
        self.sent.append(('document', chat_id, kwargs.get('file_name')))

    async def delete_messages(self, chat_id, message_ids):
        self.deleted.append((chat_id, list(message_ids)))
        return len(message_ids)

    async def get_chat_history(self, chat_id, limit=0, **kwargs):
        for message in self.history[:limit]:
            yield message

    async def get_messages(self, chat_id, message_id):
        return None

    async def get_chat(self, chat_id):
        return SimpleNamespace(id=chat_id)


_loop = asyncio.new_event_loop()


def run(coro):
    """Run a coroutine on the loop the features were loaded on.

    pytest replaces sys.stdout with its own capture object at every test
    phase. Kurpy's stream, which sends print() inside evaluated code to a
    per-run buffer, is put back for the duration of the call.
    """
    saved = sys.stdout, sys.stderr
    sys.stdout = eval_context._ContextIOStream(eval_context._stdout_wrapper, saved[0])
    sys.stderr = eval_context._ContextIOStream(eval_context._stderr_wrapper, saved[1])
    try:
        return _loop.run_until_complete(coro)
    finally:
        sys.stdout, sys.stderr = saved


def _load_features():
    from kurpy.engine.modules import run_modules

    create_data_dirs()
    config.load()
    app.client = FakeClient()
    run(run_modules())


_load_features()


@pytest.fixture
def client():
    fake = FakeClient()
    previous = app.client
    app.client = fake
    kurpy.api.constants['client'] = fake
    yield fake
    app.client = previous
    kurpy.api.constants['client'] = previous


@pytest.fixture
def evaluate():
    """Evaluate code the way a message is evaluated, without a message."""

    def _evaluate(code: str):
        return run(kurpy.api.kurpy_eval(code, None))

    return _evaluate


def pytest_sessionfinish(session, exitstatus):
    from kurpy.engine.scheduler import scheduler
    from kurpy.engine.triggers import manager

    run(scheduler.stop())
    run(manager.stop())
    _loop.close()
