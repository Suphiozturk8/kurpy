import asyncio
import getpass
import logging
import os
import platform
import signal
import subprocess
import sys

import yaml
from pyrogram import Client, enums, errors

from kurpy import app
from kurpy.api import config
from kurpy.api.config import DEFAULTS
from kurpy.engine.autodelete import autodeleter
from kurpy.engine.handlers import add_handlers
from kurpy.engine.modules import run_modules
from kurpy.engine.scheduler import scheduler
from kurpy.engine.triggers import manager as trigger_manager
from kurpy.i18n import LANGUAGE_NAMES, is_supported, set_language, t
from kurpy.storage.message_marks import migrate_legacy_config
from kurpy.system.cleaner import clean_pycache
from kurpy.system.directories import (
    CONFIG_FILE,
    DATA_DIR,
    SESSION_FILE,
    SESSION_NAME,
    WORKDIR,
    create_data_dirs,
    restrict_permissions,
)
from kurpy.system.flush import flush_pending
from kurpy.system.logs import configure_logging
from kurpy.system.utils import run_cmd

logger = logging.getLogger(__name__)

API_ERRORS = (errors.ApiIdInvalid, errors.ApiIdPublishedFlood)


class SetupError(Exception):
    pass


async def ainput(prompt: str, password: bool = False) -> str:
    read = getpass.getpass if password else input
    return await asyncio.get_running_loop().run_in_executor(None, read, prompt)


def get_api_id() -> int | None:
    api_id = os.getenv('KURPY_API_ID') or config.get('core.api_id')
    if not api_id:
        return None
    try:
        return int(api_id)
    except (TypeError, ValueError) as e:
        raise SetupError(t('error.api_id_value', value=repr(api_id), path=CONFIG_FILE)) from e


def get_api_hash() -> str | None:
    return os.getenv('KURPY_API_HASH') or config.get('core.api_hash')


def detect_device_model() -> str | None:
    try:
        if sys.platform == 'linux':
            path = '/sys/devices/virtual/dmi/id/product_name'
            if os.path.isfile(path):
                with open(path) as f:
                    return f.read().strip()
        elif sys.platform == 'darwin':
            return run_cmd(['sysctl', '-n', 'hw.model'])
        elif sys.platform == 'win32':
            output = run_cmd(
                [
                    'powershell',
                    '-NoProfile',
                    '(Get-CimInstance Win32_ComputerSystem | '
                    'ForEach-Object { $_.Manufacturer + " " + $_.Model })',
                ]
            )
            return output or None
    except (OSError, subprocess.SubprocessError):
        logger.debug(t('log.device_model_failed'), exc_info=True)
    return None


def create_client() -> Client:
    api_id = get_api_id()
    api_hash = get_api_hash()
    if not (api_id and api_hash):
        raise SetupError(t('error.credentials_missing'))

    language = config.get('core.language') or DEFAULTS['core.language']
    return Client(
        SESSION_NAME,
        api_id=api_id,
        api_hash=api_hash,
        workdir=str(DATA_DIR),
        device_model=detect_device_model() or 'Kurpy',
        system_version=platform.platform(),
        lang_code=language,
        system_lang_code='tr-TR' if language == 'tr' else 'en-US',
        proxy=config.get('core.proxy'),
        parse_mode=enums.ParseMode.DISABLED,
    )


def _config_error_reason(error: Exception) -> str:
    mark = getattr(error, 'problem_mark', None)
    problem = getattr(error, 'problem', None)
    if mark is None or not problem:
        return str(error)
    return t('error.config_position', line=mark.line + 1, column=mark.column + 1, problem=problem)


def load_config() -> None:
    try:
        config.load()
    except (yaml.YAMLError, ValueError) as e:
        reason = _config_error_reason(e)
        raise SetupError(t('error.config_invalid', path=CONFIG_FILE, reason=reason)) from e


def configure_log_level() -> None:
    level = str(config.get('core.log_level') or DEFAULTS['core.log_level']).upper()
    try:
        logging.root.setLevel(level)
    except ValueError:
        logging.root.setLevel(logging.INFO)
        logger.warning(t('log.level_invalid', value=repr(level)))


async def choose_language() -> str:
    codes = list(LANGUAGE_NAMES)
    print('Dil seçin / Choose your language')
    for index, code in enumerate(codes, start=1):
        print(f'  {index}. {LANGUAGE_NAMES[code]}')
    while True:
        answer = (await ainput('> ')).strip().lower()
        if answer.isdigit() and 1 <= int(answer) <= len(codes):
            return codes[int(answer) - 1]
        if answer in codes:
            return answer
        for code, name in LANGUAGE_NAMES.items():
            if answer == name.lower():
                return code
        print('Geçersiz seçim / Invalid choice')


def configure_language() -> None:
    requested = os.getenv('KURPY_LANG') or config.get('core.language')
    if is_supported(requested):
        set_language(requested)
        if config.get('core.language') != requested:
            config.set('core.language', requested)
        return
    if requested:
        logger.warning(t('log.language_unsupported', value=repr(requested)))


async def ask_phone_code(client: Client, phone_number: str) -> tuple[str, str]:
    while True:
        try:
            sent_code = await client.send_phone_number_code(phone_number)
            return phone_number, sent_code.phone_code_hash
        except errors.PhoneNumberInvalid:
            print(t('login.phone_invalid'))
            phone_number = await ainput(t('login.phone_prompt'))


async def sign_in_interactive(client: Client) -> None:
    phone_number = await ainput(t('login.phone_prompt'))
    phone_number, code_hash = await ask_phone_code(client, phone_number)
    print(t('login.code_sent'))

    while True:
        code = await ainput(t('login.code_prompt'))
        try:
            result = await client.sign_in(phone_number, code_hash, code)
        except errors.PhoneCodeInvalid:
            print(t('login.code_invalid'))
            continue
        except errors.PhoneCodeExpired as e:
            raise SetupError(t('login.code_expired')) from e
        except errors.SessionPasswordNeeded:
            await sign_in_with_password(client)
            return
        if result is False or not hasattr(result, 'id'):
            raise SetupError(t('login.no_account'))
        return


async def sign_in_with_password(client: Client) -> None:
    hint = await client.get_password_hint()
    if hint:
        print(t('login.password_hint', hint=hint))
    while True:
        password = await ainput(t('login.password_prompt'), password=True)
        try:
            await client.check_password(password)
            return
        except errors.PasswordHashInvalid:
            print(t('login.password_invalid'))


async def ask_api_credentials() -> None:
    while True:
        api_id = (await ainput(t('setup.api_id_prompt'))).strip()
        if api_id.isdigit() and int(api_id) > 0:
            break
        print(t('setup.api_id_invalid'))
    while True:
        api_hash = (await ainput(t('setup.api_hash_prompt'))).strip()
        if api_hash:
            break
        print(t('setup.api_hash_empty'))
    config.set('core.api_id', int(api_id))
    config.set('core.api_hash', api_hash)


async def initial_setup() -> None:
    if not is_supported(config.get('core.language')):
        config.set('core.language', await choose_language())
    set_language(config.get('core.language'))
    print()
    print(t('setup.welcome'))
    print()
    print(t('setup.step1_title'))
    print(t('setup.step1_body'))
    print()

    while True:
        await ask_api_credentials()
        client = create_client()
        try:
            print()
            print(t('setup.step2_title'))
            await client.connect()
            await sign_in_interactive(client)
            break
        except API_ERRORS:
            print(t('setup.api_wrong'))
        finally:
            if client.is_connected:
                await client.disconnect()

    print(t('setup.login_success'))


async def ensure_logged_in() -> None:
    if not (get_api_id() and get_api_hash()):
        await initial_setup()
        return
    client = create_client()
    try:
        if not await client.connect():
            print(t('setup.login_required'))
            await sign_in_interactive(client)
            print(t('setup.login_success'))
    finally:
        if client.is_connected:
            await client.disconnect()


def explain_failure(error: Exception) -> str | None:
    if isinstance(error, SetupError):
        return str(error)
    if isinstance(error, API_ERRORS):
        return t('failure.api_rejected', path=CONFIG_FILE)
    if isinstance(error, errors.FloodWait):
        return t('login.flood', seconds=error.value)
    if isinstance(error, errors.Unauthorized):
        return t('failure.session_invalid', path=SESSION_FILE)
    if isinstance(error, EOFError):
        return t('failure.no_terminal')
    if isinstance(error, OSError) and error.filename is None:
        return t('failure.network')
    return None


async def wait_for_stop_signal() -> None:
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for stop_signal in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(stop_signal, stop_event.set)
        except (NotImplementedError, RuntimeError, ValueError):
            logger.debug(t('log.signal_failed', name=stop_signal.name), exc_info=True)
    await stop_event.wait()


async def run() -> None:
    create_data_dirs()
    configure_logging(lambda: (get_api_hash(),))
    os.chdir(WORKDIR)

    load_config()
    migrate_legacy_config(config)
    configure_language()
    configure_log_level()

    await ensure_logged_in()
    restrict_permissions(DATA_DIR)

    logger.info(t('log.starting'))
    app.client = create_client()
    add_handlers()
    try:
        await app.client.start()
        logger.info(t('log.loading_modules'))
        await run_modules()
        logger.info(t('log.running'))
        await wait_for_stop_signal()
    finally:
        await shutdown()


async def shutdown() -> None:
    logger.info(t('log.stopping'))
    for name, service in (
        ('scheduler', scheduler),
        ('triggers', trigger_manager),
        ('autodelete', autodeleter),
        ('client', app.client),
    ):
        try:
            if service is not app.client or app.client.is_connected:
                await service.stop()
        except Exception:
            logger.exception(t('log.stop_failed', name=name))
    flush_pending()
    clean_pycache()


async def async_main() -> int:
    try:
        await run()
    except Exception as error:
        reason = explain_failure(error)
        if reason is None:
            logger.exception(t('log.start_failed', reason=t('failure.unexpected')))
        else:
            logger.error(t('log.start_failed', reason=reason))
            logger.debug(t('log.error_details'), exc_info=True)
        return 1
    return 0


def main():
    try:
        sys.exit(asyncio.run(async_main()))
    except KeyboardInterrupt:
        sys.exit(0)
