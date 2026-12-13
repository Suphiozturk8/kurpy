"""
name: at
origin: kurpy://builtin_module/at
priority: 915
"""

import uuid

import kurpy.api
from kurpy import app
from kurpy.api.code_tools import code_or_reply
from kurpy.engine.scheduler import scheduler, timezone
from kurpy.engine.scheduler import format_moment
from kurpy.engine.when import PastTimeError, parse_when
from kurpy.i18n import t


def _jobs() -> list:
    return sorted((job for job in scheduler.jobs.values() if job.once), key=lambda j: j.next_run)


class AtObject:
    async def add(self, when=None, code: str | None = None) -> str:
        if when is None:
            return str(self)
        try:
            timestamp = parse_when(when, tz=timezone())
        except PastTimeError:
            return t('at.past', value=repr(when))
        except ValueError:
            return t('at.when_invalid', value=repr(when))
        message = app.ctx.msg
        code, error = await code_or_reply(code, message, 'common.reply_or_code')
        if error:
            return error
        name = f'at-{uuid.uuid4().hex[:6]}'
        scheduler.add_once(name, timestamp, code, message.chat.id if message else None)
        return t('at.added', name=name, when=format_moment(timestamp, timezone()))

    def cancel(self, name: str) -> str:
        job = scheduler.jobs.get(str(name))
        if job is None or not job.once:
            return t('at.not_found', name=repr(name))
        scheduler.remove(job.name)
        return t('at.cancelled', name=repr(name))

    async def __call__(self, when=None, code: str | None = None) -> str:
        return await self.add(when, code)

    def __str__(self):
        jobs = _jobs()
        if not jobs:
            return t('at.empty')
        items = [
            t('at.item', index=index, name=job.name, when=format_moment(job.next_run, timezone()))
            for index, job in enumerate(jobs, start=1)
        ]
        return t('at.list', items='\n'.join(items))


kurpy.api.variables['at'] = AtObject()

__all__ = []
