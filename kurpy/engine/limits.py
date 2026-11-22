import asyncio
import os
import sys

from kurpy.api.config import config

try:
    import psutil
except ImportError:
    psutil = None

CHECK_INTERVAL = 0.5


def eval_timeout() -> float | None:
    """Return the configured evaluation time limit in seconds, or None for no limit."""
    return config.number('core.eval_timeout') or None


def current_rss_mb() -> float | None:
    if psutil is not None:
        try:
            return psutil.Process().memory_info().rss / (1024 * 1024)
        except psutil.Error:
            pass
    if sys.platform.startswith('linux'):
        try:
            with open('/proc/self/statm') as file:
                pages = int(file.read().split()[1])
            return pages * os.sysconf('SC_PAGE_SIZE') / (1024 * 1024)
        except (OSError, ValueError, IndexError):
            return None
    return None


class Watchdog:
    """Cancel a task when the memory use of the whole Kurpy process exceeds a limit."""

    def __init__(self, task: asyncio.Task, limit_mb: float):
        self.task = task
        self.limit_mb = limit_mb
        self.killed = False
        self._runner: asyncio.Task | None = None

    def start(self) -> None:
        if self.limit_mb > 0 and current_rss_mb() is not None:
            self._runner = asyncio.create_task(self._run())

    async def _run(self) -> None:
        while not self.task.done():
            await asyncio.sleep(CHECK_INTERVAL)
            rss = current_rss_mb()
            if rss is not None and rss > self.limit_mb:
                self.killed = True
                self.task.cancel()
                return

    def stop(self) -> None:
        if self._runner is not None:
            self._runner.cancel()
            self._runner = None
