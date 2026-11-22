import dataclasses
import logging
import re
from collections.abc import Iterator
from contextvars import Context
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from textwrap import dedent, indent
from typing import Any, Union

import yaml
from yaml import YAMLError

from kurpy import app
from kurpy.engine.utils import format_traceback
from kurpy.api.config import config
from kurpy.api.kurpy_eval import kurpy_eval
from kurpy.i18n import t
from kurpy.storage.jsonstore import write_atomic
from kurpy.system.directories import FEATURES_DIR, MODULES_DIR
from kurpy.system.utils import FILENAME_PREFIX, is_valid_name

logger = logging.getLogger(__name__)


def get_module_filename(name: str | Path) -> Path:
    """Return the file of a user module. Raises ValueError for an unsafe name."""
    stem = str(name).removesuffix('.py')
    if not is_valid_name(stem):
        raise ValueError(t('modules.name_invalid', name=repr(stem)))
    return MODULES_DIR / f'{stem}.py'


def delete_module_file(name: str | Path):
    get_module_filename(name).unlink()


def get_module_names() -> Iterator[str]:
    for file in MODULES_DIR.iterdir():
        if file.suffix != '.py':
            continue
        yield file.stem


def get_std_modules() -> 'list[Module]':
    disabled_modules = config.get('core.disabled_modules') or []
    modules = []
    for file in FEATURES_DIR.iterdir():
        if file.suffix != '.py':
            continue
        mod_name = file.stem
        if mod_name not in disabled_modules:
            modules.append(Module.load(mod_name, str(file)))
    modules.sort(key=lambda mod: mod.priority)
    return modules


def get_user_modules() -> 'list[Module]':
    modules = []

    for mod_name in get_module_names():
        try:
            module = Module.load(mod_name)
        except Exception:
            logger.exception(t('log.module_load_failed', name=repr(mod_name)))
            continue
        modules.append(module)

    modules.sort(key=lambda mod: mod.priority)
    return modules


async def run_modules():
    for module in get_std_modules():
        await module.run()
    for module in get_user_modules():
        try:
            await module.run()
        except Exception:
            logger.error(t('log.module_run_failed', name=repr(module.name)))
            logger.error(format_traceback()[1])
            continue


DOCSTRING_RGX = re.compile(r'^\s*(?:\'\'\'(.*?)\'\'\'|"""(.*?)""")', re.DOTALL)
MODULE_TEMPLATE = '''
"""
{metadata}
"""
{code}
'''.strip()


def serialize_module(module: Union['Module', dict]) -> str:
    module_dict = dataclasses.asdict(module) if isinstance(module, Module) else module
    module_dict.pop('using_fallback_metadata', None)
    module_code = DOCSTRING_RGX.sub('', module_dict.pop('code')).strip()
    module_dict.update(module_dict.get('extra', {}))
    module_dict.pop('extra', None)
    module_str_metadata = yaml.safe_dump(module_dict).strip()
    return MODULE_TEMPLATE.format(
        metadata=indent(module_str_metadata, ' ' * 4),
        code=f'{module_code}\n',
    )


def deserialize_module(data: str, name: str, *, warn_on_no_metadata: bool = False) -> 'Module':
    docstring_match = DOCSTRING_RGX.search(data)
    module_dict: dict[str, Any] = {
        'name': name,
        'origin': f'{FILENAME_PREFIX}module/{name}',
        'priority': int(datetime.now(UTC).timestamp()),
    }
    if docstring_match:
        module_str_metadata = dedent(docstring_match.group(1) or docstring_match.group(2)).strip()
        try:
            metadata = yaml.safe_load(module_str_metadata)
        except YAMLError:
            metadata = None
        if isinstance(metadata, dict):
            module_dict.update(metadata)
        else:
            logger.error(t('log.module_metadata_failed', name=repr(name)))
            module_dict['using_fallback_metadata'] = True
    else:
        module_dict['using_fallback_metadata'] = True
        if warn_on_no_metadata:
            logger.warning(t('log.module_metadata_missing', name=repr(name)))
    module_dict['code'] = data
    field_names = {x.name for x in dataclasses.fields(Module)}
    extra_fields = set(module_dict.keys()) - field_names
    if extra_fields:
        module_dict['extra'] = module_dict.get('extra', {})
        for field_name in extra_fields:
            module_dict['extra'][field_name] = module_dict.pop(field_name)
    return Module(**module_dict)


@dataclass
class Module:
    name: str
    code: str
    origin: str
    priority: int
    once: bool = False
    extra: dict = dataclasses.field(default_factory=dict)
    using_fallback_metadata: bool = False

    @classmethod
    def load(cls, mod_name: str, filename: str | None = None) -> 'Module':
        if not filename:
            filename = get_module_filename(mod_name)
        with open(filename, encoding='utf-8') as f:
            module = deserialize_module(f.read(), mod_name, warn_on_no_metadata=True)
        if module.name != mod_name:
            raise ValueError(
                t('error.module_name_mismatch', expected=repr(mod_name), found=repr(module.name))
            )
        return module

    def save(self):
        write_atomic(get_module_filename(self.name), serialize_module(self).encode('utf-8'))

    async def run(self):
        logger.debug(t('log.module_running', name=repr(self.name)))
        eval_ctx = Context()
        eval_ctx.run(lambda: app.ctx._set_is_module(True))
        await kurpy_eval(
            self.code,
            filename=self.origin,
            wrap_stdio=False,
            ctx=eval_ctx,
        )
        if self.once:
            delete_module_file(self.name)
