import asyncio
import re
import time
from contextvars import Context
from dataclasses import dataclass

import kurpy.api
from kurpy.api.messages import get_text
from kurpy.engine.limits import eval_timeout
from kurpy.engine.registry import PersistentRegistry
from kurpy.system.directories import DATA_DIR

TRIGGERS_FILE = DATA_DIR / 'triggers.json'
MAX_TEXT_LENGTH = 4096


@dataclass
class Trigger:
    name: str
    kind: str
    code: str
    pattern: str | None = None
    chat: str | int | None = None
    cooldown: float = 1.0
    enabled: bool = True
    runs: int = 0
    failures: int = 0
    last_run: float | None = None
    last_error: str | None = None


def _chat_matches(wanted, chat) -> bool:
    if chat is None:
        return False
    if isinstance(wanted, int):
        return chat.id == wanted
    text = str(wanted).lstrip('@').lower()
    username = (getattr(chat, 'username', None) or '').lower()
    return text == username or text == str(chat.id)


def match_trigger(trigger: Trigger, message):
    if trigger.chat is not None and not _chat_matches(trigger.chat, message.chat):
        return None
    if trigger.kind == 'message':
        text = get_text(message)[:MAX_TEXT_LENGTH]
        if not text or not trigger.pattern:
            return None
        return re.search(trigger.pattern, text, re.IGNORECASE | re.DOTALL)
    if trigger.kind == 'mention':
        return True if getattr(message, 'mentioned', False) else None
    if trigger.kind == 'reply':
        replied = getattr(message, 'reply_to_message', None)
        return True if replied is not None and getattr(replied, 'outgoing', False) else None
    return None


class TriggerManager(PersistentRegistry[Trigger]):
    def __init__(self):
        super().__init__(
            TRIGGERS_FILE,
            Trigger,
            invalid_key='log.trigger_invalid',
            save_failed_key='log.triggers_save_failed',
            failed_key='on.failed',
            auto_paused_key='on.auto_paused',
            notify_failed_key='log.trigger_notify_failed',
            log_failed_key='log.trigger_failed',
        )
        self._last: dict[str, float] = {}
        self._tasks: set[asyncio.Task] = set()

    @property
    def triggers(self) -> dict[str, Trigger]:
        return self.items

    def add(self, trigger: Trigger) -> bool:
        return self._put(trigger)

    def set_enabled(self, name: str, enabled: bool) -> bool:
        if self._set_enabled(name, enabled) is None:
            return False
        self.save()
        return True

    async def dispatch(self, message) -> list[asyncio.Task]:
        started = []
        for trigger in list(self.triggers.values()):
            if not trigger.enabled:
                continue
            match = match_trigger(trigger, message)
            if not match:
                continue
            now = time.time()
            if now - self._last.get(trigger.name, 0.0) < trigger.cooldown:
                continue
            self._last[trigger.name] = now
            task = asyncio.create_task(self._execute(trigger, message, match))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
            started.append(task)
        return started

    async def _execute(self, trigger: Trigger, message, match) -> None:
        started = time.time()
        try:
            await asyncio.wait_for(
                kurpy.api.kurpy_eval(
                    trigger.code,
                    None,
                    ctx=Context(),
                    context_message=message,
                    extra_variables={
                        'match': match if isinstance(match, re.Match) else None,
                        'trigger': trigger.name,
                        'chat': message.chat.id,
                    },
                ),
                eval_timeout(),
            )
            self.record_success(trigger)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            await self.record_failure(trigger, error)
        finally:
            trigger.runs += 1
            trigger.last_run = started
            self.save()

    async def stop(self) -> None:
        for task in list(self._tasks):
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()


manager = TriggerManager()
