import asyncio
import re
import time
from contextvars import Context
from dataclasses import dataclass

from kurpy.api.code_tools import run_code
from kurpy.engine import cron
from kurpy.engine.limits import eval_timeout
from kurpy.engine.registry import PersistentRegistry
from kurpy.i18n import t
from kurpy.system.directories import DATA_DIR

JOBS_FILE = DATA_DIR / 'jobs.json'
MIN_INTERVAL = 5.0
TICK_SECONDS = 1.0
INTERVAL_RGX = re.compile(r'(\d+(?:\.\d+)?)\s*([smhd]?)')
UNIT_SECONDS = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}


@dataclass
class Job:
    name: str
    code: str
    interval: float
    next_run: float
    enabled: bool = True
    runs: int = 0
    failures: int = 0
    last_run: float | None = None
    last_error: str | None = None
    cron: str | None = None
    chat_id: int | None = None

    @property
    def chat(self) -> int | str:
        return 'me' if self.chat_id is None else self.chat_id


def parse_interval(value) -> float:
    if isinstance(value, bool):
        raise ValueError(str(value))
    if isinstance(value, (int, float)):
        seconds = float(value)
    else:
        match = INTERVAL_RGX.fullmatch(str(value).strip().lower())
        if not match:
            raise ValueError(str(value))
        seconds = float(match.group(1)) * UNIT_SECONDS[match.group(2) or 's']
    if seconds < MIN_INTERVAL:
        raise ValueError(str(value))
    return seconds


def parse_schedule(value) -> tuple[float, str | None]:
    try:
        return parse_interval(value), None
    except ValueError:
        pass
    if isinstance(value, str):
        normalized = cron.normalize(value)
        if normalized is not None:
            cron.next_run(normalized)
            return 0.0, normalized
    raise ValueError(str(value))


def next_time(job: 'Job', after: float) -> float:
    if job.cron:
        return cron.next_run(job.cron, after)
    return after + job.interval


def format_span(seconds: float) -> str:
    seconds = max(0.0, seconds)
    if seconds < 60:
        return t('unit.seconds', value=round(seconds))
    if seconds < 3600:
        return t('unit.minutes', value=round(seconds / 60))
    if seconds < 86400:
        return t('unit.hours', value=f'{seconds / 3600:.1f}'.rstrip('0').rstrip('.'))
    return t('unit.days', value=f'{seconds / 86400:.1f}'.rstrip('0').rstrip('.'))


class Scheduler(PersistentRegistry[Job]):
    def __init__(self):
        super().__init__(
            JOBS_FILE,
            Job,
            invalid_key='log.job_invalid',
            save_failed_key='log.jobs_save_failed',
            failed_key='every.failed',
            auto_paused_key='every.auto_paused',
            notify_failed_key='log.job_notify_failed',
            log_failed_key='log.job_failed',
        )
        self._loop_task: asyncio.Task | None = None
        self._tasks: set[asyncio.Task] = set()
        self._running: set[str] = set()

    @property
    def jobs(self) -> dict[str, Job]:
        return self.items

    def add(
        self,
        name: str,
        interval: float,
        code: str,
        cron_text: str | None = None,
        chat_id: int | None = None,
    ) -> bool:
        job = Job(
            name=name,
            code=code,
            interval=interval,
            next_run=0.0,
            cron=cron_text,
            chat_id=chat_id,
        )
        job.next_run = next_time(job, time.time())
        return self._put(job)

    def set_enabled(self, name: str, enabled: bool) -> bool:
        job = self._set_enabled(name, enabled)
        if job is None:
            return False
        if enabled:
            job.next_run = min(job.next_run, next_time(job, time.time()))
        self.save()
        return True

    def start(self) -> None:
        if self._loop_task and not self._loop_task.done():
            return
        self.load()
        self._loop_task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        tasks = [self._loop_task, *self._tasks]
        for task in tasks:
            if task:
                task.cancel()
        await asyncio.gather(*[task for task in tasks if task], return_exceptions=True)
        self._loop_task = None
        self._tasks.clear()
        self._running.clear()
        self.save()

    async def _loop(self) -> None:
        while True:
            now = time.time()
            for job in list(self.jobs.values()):
                if job.enabled and job.name not in self._running and job.next_run <= now:
                    self._running.add(job.name)
                    task = asyncio.create_task(self._execute(job))
                    self._tasks.add(task)
                    task.add_done_callback(self._tasks.discard)
            await asyncio.sleep(TICK_SECONDS)

    async def run_once(self, job: Job) -> str | None:
        return await run_code(job.code, None, {'chat': job.chat}, ctx=Context())

    async def _execute(self, job: Job) -> None:
        started = time.time()
        job.next_run = next_time(job, started)
        try:
            await asyncio.wait_for(self.run_once(job), eval_timeout())
            self.record_success(job)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            await self.record_failure(job, error)
        finally:
            job.runs += 1
            job.last_run = started
            self._running.discard(job.name)
            self.save()


scheduler = Scheduler()
