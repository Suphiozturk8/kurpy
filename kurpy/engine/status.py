from kurpy import app
from kurpy.api import get_running_version
from kurpy.engine.autodelete import autodeleter
from kurpy.engine.away import away
from kurpy.engine.limits import current_rss_mb
from kurpy.engine.scheduler import scheduler
from kurpy.engine.triggers import manager as trigger_manager
from kurpy.engine.utils import last_traceback, uptime
from kurpy.i18n import t

ERROR_LENGTH = 100


def _count(items) -> str:
    items = list(items)
    if not items:
        return t('common.none')
    active = sum(1 for item in items if item.enabled)
    return t('status.count', active=active, paused=len(items) - active)


def _last_error() -> str:
    lines = [line for line in (last_traceback['full'] or '').splitlines() if line.strip()]
    return lines[-1].strip()[:ERROR_LENGTH] if lines else t('common.none')


def report() -> str:
    memory = current_rss_mb()
    connected = getattr(app.client, 'is_connected', None)
    jobs = [job for job in scheduler.jobs.values() if not job.once]
    once = [job for job in scheduler.jobs.values() if job.once]
    return t(
        'status.text',
        version=get_running_version(),
        uptime=uptime(),
        connection=t('status.connected' if connected else 'status.disconnected'),
        memory=f'{memory:.0f} MB' if memory else t('sysinfo.unknown'),
        jobs=_count(jobs),
        once=len(once) or t('common.none'),
        triggers=_count(trigger_manager.triggers.values()),
        away=t('common.on' if away.active() else 'common.off'),
        pending=len(autodeleter.items) or t('common.none'),
        error=_last_error(),
    )


__all__ = ['report']
