import logging
from types import SimpleNamespace

import pytest
import yaml
from pyrogram import errors

from conftest import run
from kurpy import app, main
from kurpy.i18n import get_language, set_language, t


@pytest.fixture(autouse=True)
def english():
    previous = get_language()
    set_language('en')
    yield
    set_language(previous)


def feed(monkeypatch, *answers):
    queue = list(answers)
    prompts = []

    async def fake_input(prompt, password=False):
        prompts.append(prompt)
        return queue.pop(0)

    monkeypatch.setattr(main, 'ainput', fake_input)
    return prompts


def test_api_id_comes_from_environment_and_must_be_a_number(monkeypatch):
    monkeypatch.setenv('KURPY_API_ID', '12345')
    assert main.get_api_id() == 12345
    monkeypatch.setenv('KURPY_API_ID', 'abc')
    with pytest.raises(main.SetupError):
        main.get_api_id()


def test_explain_failure_covers_known_errors():
    assert main.explain_failure(main.SetupError('boom')) == 'boom'
    assert main.explain_failure(errors.FloodWait(value=7)) == t('login.flood', seconds=7)
    assert main.explain_failure(errors.ApiIdInvalid()) == t(
        'failure.api_rejected', path=main.CONFIG_FILE
    )
    assert main.explain_failure(EOFError()) == t('failure.no_terminal')
    assert main.explain_failure(ConnectionResetError()) == t('failure.network')
    assert main.explain_failure(FileNotFoundError(2, 'missing', 'x')) is None
    assert main.explain_failure(RuntimeError()) is None


def test_invalid_config_is_reported_with_its_position(monkeypatch):
    def broken():
        yaml.safe_load('a: [1')

    monkeypatch.setattr(main.config, 'load', broken)
    with pytest.raises(main.SetupError) as raised:
        main.load_config()
    assert 'line' in str(raised.value).lower()


def test_invalid_log_level_falls_back_to_info(monkeypatch, caplog):
    previous = logging.root.level
    monkeypatch.setattr(main.config, 'get', lambda key, default=None: 'loud')
    try:
        main.configure_log_level()
        assert logging.root.level == logging.INFO
    finally:
        logging.root.setLevel(previous)
    assert any('LOUD' in record.getMessage() for record in caplog.records)


def test_language_choice_accepts_number_code_and_name(monkeypatch):
    feed(monkeypatch, '9', 'xx', '2')
    codes = list(main.LANGUAGE_NAMES)
    assert run(main.choose_language()) == codes[1]
    feed(monkeypatch, codes[0])
    assert run(main.choose_language()) == codes[0]
    feed(monkeypatch, main.LANGUAGE_NAMES[codes[1]].upper())
    assert run(main.choose_language()) == codes[1]


def test_api_credentials_are_validated_before_saving(monkeypatch):
    saved = {}
    monkeypatch.setattr(main.config, 'set', lambda key, value: saved.update({key: value}))
    feed(monkeypatch, 'abc', '0', ' 123 ', '  ', 'hash')
    run(main.ask_api_credentials())
    assert saved == {'core.api_id': 123, 'core.api_hash': 'hash'}


class LoginClient:
    def __init__(self, *outcomes, hint=None):
        self.outcomes = list(outcomes)
        self.hint = hint
        self.passwords = []

    async def send_phone_number_code(self, phone):
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return SimpleNamespace(phone_code_hash='hash')

    async def sign_in(self, phone, code_hash, code):
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    async def get_password_hint(self):
        return self.hint

    async def check_password(self, password):
        self.passwords.append(password)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome


def test_login_retries_wrong_phone_and_wrong_code(monkeypatch):
    client = LoginClient(
        errors.PhoneNumberInvalid(),
        'sent',
        errors.PhoneCodeInvalid(),
        SimpleNamespace(id=1),
    )
    feed(monkeypatch, 'bad', '+905551112233', '111', '222')
    run(main.sign_in_interactive(client))
    assert client.outcomes == []


def test_login_stops_on_expired_code_and_unknown_account(monkeypatch):
    feed(monkeypatch, '+90', '111')
    with pytest.raises(main.SetupError):
        run(main.sign_in_interactive(LoginClient('sent', errors.PhoneCodeExpired())))
    feed(monkeypatch, '+90', '111')
    with pytest.raises(main.SetupError):
        run(main.sign_in_interactive(LoginClient('sent', False)))


def test_login_asks_again_for_a_wrong_two_step_password(monkeypatch):
    client = LoginClient(
        'sent', errors.SessionPasswordNeeded(), errors.PasswordHashInvalid(), None, hint='pet'
    )
    feed(monkeypatch, '+90', '111', 'wrong', 'right')
    run(main.sign_in_interactive(client))
    assert client.passwords == ['wrong', 'right']


class Service:
    def __init__(self, order, name, fail=False):
        self.order, self.name, self.fail = order, name, fail
        self.is_connected = True

    async def stop(self):
        self.order.append(self.name)
        if self.fail:
            raise RuntimeError(self.name)


def test_shutdown_runs_every_step_even_when_one_fails(monkeypatch, caplog):
    order = []
    monkeypatch.setattr(main, 'scheduler', Service(order, 'scheduler', fail=True))
    monkeypatch.setattr(main, 'trigger_manager', Service(order, 'triggers'))
    monkeypatch.setattr(main, 'autodeleter', Service(order, 'autodelete'))
    monkeypatch.setattr(main, 'flush_pending', lambda: order.append('flush'))
    monkeypatch.setattr(main, 'clean_pycache', lambda: order.append('clean'))
    previous = app.client
    app.client = Service(order, 'client')
    try:
        run(main.shutdown())
    finally:
        app.client = previous
    assert order == ['scheduler', 'triggers', 'autodelete', 'client', 'flush', 'clean']
    assert any(t('log.stop_failed', name='scheduler') in r.getMessage() for r in caplog.records)


def test_shutdown_skips_a_client_that_never_connected(monkeypatch):
    order = []
    for name, attr in (('scheduler', 'scheduler'), ('triggers', 'trigger_manager')):
        monkeypatch.setattr(main, attr, Service(order, name))
    monkeypatch.setattr(main, 'autodeleter', Service(order, 'autodelete'))
    monkeypatch.setattr(main, 'flush_pending', lambda: None)
    monkeypatch.setattr(main, 'clean_pycache', lambda: None)
    client = Service(order, 'client')
    client.is_connected = None
    previous = app.client
    app.client = client
    try:
        run(main.shutdown())
    finally:
        app.client = previous
    assert 'client' not in order


def test_async_main_returns_exit_codes(monkeypatch):
    async def ok():
        return None

    async def setup_failure():
        raise main.SetupError('nope')

    async def crash():
        raise RuntimeError('bug')

    monkeypatch.setattr(main, 'run', ok)
    assert run(main.async_main()) == 0
    monkeypatch.setattr(main, 'run', setup_failure)
    assert run(main.async_main()) == 1
    monkeypatch.setattr(main, 'run', crash)
    assert run(main.async_main()) == 1
