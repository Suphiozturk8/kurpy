import asyncio
import logging
import sys
from contextvars import Context
from dataclasses import dataclass
from typing import Any

from pyrogram import errors
from pyrogram.types import Message

import kurpy.api
from kurpy import app
from kurpy.engine import message_design, results
from kurpy.engine.initial_edit import cancel_initial_edit
from kurpy.engine.meval import meval
from kurpy.api.messages import get_reply_message
from kurpy.api.parse_code import parse_code
from kurpy.i18n import t
from kurpy.system.utils import FILENAME_PREFIX, numid

variables: dict[str, Any] = {}
constants: dict[str, Any] = {}


@dataclass
class EvalResult:
    result: Any
    output: str | None


logger = logging.getLogger(__name__)


class Flusher:
    _code: str
    _message: Message | None
    _flushed_output: str
    _flush_timer: asyncio.Task[None] | None
    _finished: bool
    _flush_requested: bool

    def __init__(self, code: str, message: Message | None):
        self._code = code
        self._message = message
        self._flushed_output = ''
        self._flush_timer = None
        self._finished = False
        self._flush_requested = False

    async def _flush_and_wait(self, no_wait: bool):
        if self._message is None:
            return

        await cancel_initial_edit(self._message)

        await message_design.edit_message(
            self._message,
            self._code,
            output=self._flushed_output,
            is_running=True,
        )

        if not no_wait:
            await asyncio.sleep(3)

            self._flush_timer = None
            if self._flush_requested:
                self._flush_requested = False
                self.flush()
        else:
            self._flush_timer = None

    def flush(self, no_wait: bool = False):
        if not self._message or self._finished or app.ctx.is_manual_output:
            return

        if app.ctx._output is None or self._flushed_output == app.ctx._output:
            return

        if self._flush_timer is None:
            self._flushed_output = app.ctx._output

            self._flush_timer = asyncio.create_task(self._flush_and_wait(no_wait))
        else:
            self._flush_requested = True

    async def flush_now(self):
        if self._flush_timer:
            self._flush_timer.cancel()
            self._flush_timer = None

        self._flush_requested = False
        self.flush(no_wait=True)
        if self._flush_timer is not None:
            try:
                await self._flush_timer
            except errors.RPCError as error:
                logger.warning(t('log.edit_failed', reason=error))

    def finish(self):
        if self._flush_timer:
            self._flush_timer.cancel()
            self._flush_timer = None

        self._finished = True


async def _kurpy_eval(
    code: str,
    message: Message | None = None,
    *,
    filename: str | None = None,
    wrap_stdio: bool = True,
    context_message: Message | None = None,
    extra_variables: dict[str, Any] | None = None,
) -> EvalResult:
    parsed = await parse_code(code, ignore_simple=False)
    if not parsed.is_code:
        raise parsed.exc or ValueError(t('error.invalid_code'))

    flusher = Flusher(code, message)

    if wrap_stdio:
        app.ctx._init_stdio(flusher.flush)
    owner = message or context_message
    kwargs = {**(extra_variables or {}), 'msg': owner}
    if owner:
        app.ctx._set_msg(owner)
    if not filename:
        if owner:
            filename = f'{FILENAME_PREFIX}message/{owner.chat.id}/{owner.id}'
        else:
            filename = f'{FILENAME_PREFIX}eval/{numid()}'
    if parsed.uses_orig:
        if owner:
            kwargs['orig'] = await get_reply_message(owner)
        else:
            kwargs['orig'] = None

    snapshot = dict(kurpy.api.variables)

    try:
        new_variables, result = await meval(
            parsed,
            filename,
            kurpy.api.variables,
            **{**kurpy.api.constants, **kwargs},
        )
    except asyncio.CancelledError:
        flusher.finish()
        raise
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        await flusher.flush_now()
        flusher.finish()

    if '__all__' in new_variables:
        new_variables = {k: v for k, v in new_variables.items() if k in new_variables['__all__']}
    new_variables = {
        name: value
        for name, value in new_variables.items()
        if name not in snapshot or snapshot[name] is not value
    }

    previous = kurpy.api.variables.get('_', results.MISSING)
    kurpy.api.variables.update(new_variables)

    if parsed.quiet:
        result = None

    if message is not None:
        results.record(kurpy.api.variables, result, previous)

    return EvalResult(
        result=result,
        output=app.ctx._output,
    )


async def kurpy_eval(
    code: str,
    message: Message | None = None,
    *,
    filename: str | None = None,
    wrap_stdio: bool = True,
    ctx: Context | None = None,
    context_message: Message | None = None,
    extra_variables: dict[str, Any] | None = None,
) -> EvalResult:
    return await asyncio.create_task(
        _kurpy_eval(
            code,
            message,
            filename=filename,
            wrap_stdio=wrap_stdio,
            context_message=context_message,
            extra_variables=extra_variables,
        ),
        context=ctx,
    )


__all__ = ['variables', 'constants', 'EvalResult', 'kurpy_eval']
