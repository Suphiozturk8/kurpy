"""
name: every
origin: kurpy://builtin_module/every
priority: 910
"""

import time
from datetime import datetime

import kurpy.api
from kurpy import app
from kurpy.api.code_tools import code_or_reply
from kurpy.engine.scheduler import (
    MIN_INTERVAL,
    format_span,
    parse_schedule,
    scheduler,
)
from kurpy.i18n import t
from kurpy.system.utils import is_valid_name

TIME_FORMAT = '%Y-%m-%d %H:%M:%S'


def _schedule(job) -> str:
    return job.cron if job.cron else format_span(job.interval)


def _state(job) -> str:
    return t('every.state_active') if job.enabled else t('every.state_paused')


def _next(job) -> str:
    if not job.enabled:
        return t('every.none')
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
        replaced = scheduler.add(name, seconds, code, cron_text, chat_id)
        key = 'every.replaced' if replaced else 'every.added'
        return t(key, name=repr(name), interval=cron_text or format_span(seconds))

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
        last = (
            datetime.fromtimestamp(job.last_run).strftime(TIME_FORMAT)
            if job.last_run
            else t('every.none')
        )
        return t(
            'every.show',
            name=job.name,
            state=_state(job),
            interval=_schedule(job),
            next=_next(job),
            runs=job.runs,
            last=last,
            error=job.last_error or t('every.none'),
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
        if not scheduler.jobs:
            return t('every.empty')
        items = [
            t(
                'every.item',
                index=index,
                name=job.name,
                interval=_schedule(job),
                state=_state(job),
                next=_next(job),
            )
            for index, job in enumerate(scheduler.jobs.values(), start=1)
        ]
        return t('every.list', items='\n'.join(items))

    def __iter__(self):
        return iter(list(scheduler.jobs))

    def __contains__(self, name):
        return name in scheduler.jobs


scheduler.start()
kurpy.api.variables['every'] = EveryObject()

__all__ = []
