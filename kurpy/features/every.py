"""
name: every
origin: kurpy://builtin_module/every
priority: 910
"""

import re
import time

import kurpy.api
from kurpy import app
from kurpy.api import confirm
from kurpy.api.code_tools import code_or_reply
from kurpy.engine.scheduler import (
    MIN_INTERVAL,
    format_last_run,
    format_span,
    parse_schedule,
    scheduler,
)
from kurpy.i18n import t
from kurpy.system.utils import is_valid_name


DAILY_RGX = re.compile(r'^(\d{1,2}) (\d{1,2}) \* \* \*$')


def _describe(seconds: float, cron: str | None) -> str:
    if not cron:
        return format_span(seconds)
    daily = DAILY_RGX.match(cron)
    if daily:
        return t('every.when_daily', time=f'{int(daily[2]):02d}:{int(daily[1]):02d}')
    return t('every.when_cron', expr=cron)


def _schedule(job) -> str:
    return _describe(job.interval, job.cron)


def _listed(job) -> str:
    if job.cron:
        return _schedule(job)
    return t('every.when_every', span=_schedule(job))


def _state(job) -> str:
    return t('every.state_active') if job.enabled else t('every.state_paused')


def _next(job) -> str:
    if not job.enabled:
        return t('common.none')
    if job.next_run <= time.time():
        return t('every.now')
    return format_span(job.next_run - time.time())


class EveryObject:
    async def add(
        self,
        name: str | None = None,
        interval=None,
        code: str | None = None,
    ) -> str:
        if not name:
            return t('every.name_needed')
        name = str(name)
        if not is_valid_name(name):
            return t('every.name_invalid', name=repr(name))
        try:
            seconds, cron_text = parse_schedule(interval)
        except ValueError:
            return t('every.interval_invalid', value=repr(interval), min=f'{MIN_INTERVAL:g}')
        message = app.ctx.msg
        code, error = await code_or_reply(code, message, 'every.reply_or_code')
        if error:
            return error
        chat_id = message.chat.id if message else None

        async def proceed():
            replaced = scheduler.add(name, seconds, code, cron_text, chat_id)
            key = 'every.replaced' if replaced else 'every.added'
            return t(key, name=repr(name), interval=_describe(seconds, cron_text))

        current = scheduler.jobs.get(name)
        if current is not None and (current.interval, current.cron or None, current.code) != (
            seconds,
            cron_text or None,
            code,
        ):
            pending = confirm.guard(t('confirm.replace_job', name=repr(name)), proceed)
            if pending:
                return pending
        return await proceed()

    def remove(self, name: str) -> str:
        if not scheduler.remove(str(name)):
            return t('every.not_found', name=repr(name))
        return t('every.removed', name=repr(name))

    def pause(self, name: str) -> str:
        if not scheduler.set_enabled(str(name), False):
            return t('every.not_found', name=repr(name))
        return t('every.paused', name=repr(name))

    def resume(self, name: str) -> str:
        if not scheduler.set_enabled(str(name), True):
            return t('every.not_found', name=repr(name))
        return t('every.resumed', name=repr(name))

    def show(self, name: str) -> str:
        job = scheduler.jobs.get(str(name))
        if job is None:
            return t('every.not_found', name=repr(name))
        return t(
            'every.show',
            name=job.name,
            state=_state(job),
            interval=_schedule(job),
            next=_next(job),
            runs=job.runs,
            last=format_last_run(job.last_run),
            error=job.last_error or t('common.none'),
            code=job.code.rstrip(),
        )

    async def run(self, name: str):
        job = scheduler.jobs.get(str(name))
        if job is None:
            return t('every.not_found', name=repr(name))
        return await scheduler.run_once(job)

    def __call__(self):
        return str(self)

    def __str__(self):
        recurring = [job for job in scheduler.jobs.values() if not job.once]
        if not recurring:
            return t('every.empty')
        items = [
            t(
                'every.item',
                index=index,
                name=job.name,
                interval=_listed(job),
                state=_state(job),
                next=_next(job),
            )
            for index, job in enumerate(recurring, start=1)
        ]
        return t('every.list', items='\n'.join(items))

    def __iter__(self):
        return iter(list(scheduler.jobs))

    def __contains__(self, name):
        return name in scheduler.jobs


scheduler.start()
kurpy.api.variables['every'] = EveryObject()

__all__ = []
