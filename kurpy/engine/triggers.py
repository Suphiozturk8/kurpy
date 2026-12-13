import asyncio
import re
import time
from contextvars import Context
from dataclasses import dataclass

from pyrogram import enums

import kurpy.api
from kurpy import app
from kurpy.api.messages import get_text
from kurpy.api.utils import Utf16CodepointsWrapper
from kurpy.engine.limits import eval_timeout
from kurpy.engine.registry import PersistentRegistry
from kurpy.system.directories import DATA_DIR

TRIGGERS_FILE = DATA_DIR / 'triggers.json'
MAX_TEXT_LENGTH = 4096
INCOMING_KINDS = ('message', 'mention', 'reply')
MEDIA_KINDS = (
    'photo',
    'video',
    'document',
    'audio',
    'voice',
    'sticker',
    'animation',
    'video_note',
)


@dataclass
class Trigger:
    name: str
    kind: str
    code: str
    pattern: str | None = None
    chat: str | int | None = None
    cooldown: float = 1.0
    user: str | int | None = None
    media: str | None = None
    enabled: bool = True
    runs: int = 0
    failures: int = 0
    last_run: float | None = None
    last_error: str | None = None


def _entity_matches(wanted, entity) -> bool:
    if entity is None:
        return False
    if isinstance(wanted, int):
        return entity.id == wanted
    text = str(wanted).lstrip('@').lower()
    username = (getattr(entity, 'username', None) or '').lower()
    return text == username or text == str(entity.id)


def _replies_to_me(message) -> bool:
    replied = getattr(message, 'reply_to_message', None)
    return replied is not None and bool(getattr(replied, 'outgoing', False))


def _names_me(message) -> bool:
    me = getattr(app.client, 'me', None)
    username = (getattr(me, 'username', None) or '').lower()
    my_id = getattr(me, 'id', None)
    entities = getattr(message, 'entities', None) or getattr(message, 'caption_entities', None)
    text = Utf16CodepointsWrapper(get_text(message))
    for entity in entities or []:
        if entity.type == enums.MessageEntityType.TEXT_MENTION:
            if my_id is not None and getattr(entity.user, 'id', None) == my_id:
                return True
        elif entity.type == enums.MessageEntityType.MENTION and username:
            named = str(text[entity.offset : entity.offset + entity.length])
            if named.lstrip('@').lower() == username:
                return True
    return False


def match_trigger(trigger: Trigger, message):
    if trigger.chat is not None and not _entity_matches(trigger.chat, message.chat):
        return None
    if trigger.user is not None and not _entity_matches(
        trigger.user, getattr(message, 'from_user', None)
    ):
        return None
    if trigger.media is not None and (
        trigger.media not in MEDIA_KINDS or getattr(message, trigger.media, None) is None
    ):
        return None
    if trigger.kind == 'message':
        text = get_text(message)[:MAX_TEXT_LENGTH]
        if not text or not trigger.pattern:
            return None
        return re.search(trigger.pattern, text, re.IGNORECASE | re.DOTALL)
    if trigger.kind == 'edited':
        if not trigger.pattern:
            return True
        text = get_text(message)[:MAX_TEXT_LENGTH]
        return re.search(trigger.pattern, text, re.IGNORECASE | re.DOTALL) if text else None
    if trigger.kind == 'mention':
        if not getattr(message, 'mentioned', False):
            return None
        return True if not _replies_to_me(message) or _names_me(message) else None
    if trigger.kind == 'reply':
        return True if _replies_to_me(message) else None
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
        self._last: dict[object, float] = {}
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

    def _start(
        self, trigger: Trigger, message, match, chat_id, extra=None, key=None
    ) -> asyncio.Task | None:
        now = time.time()
        waiting = trigger.name if key is None else (trigger.name, key)
        if now - self._last.get(waiting, 0.0) < trigger.cooldown:
            return None
        self._last[waiting] = now
        task = asyncio.create_task(self._execute(trigger, message, match, chat_id, extra))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    async def dispatch(self, message, event: str = 'message') -> list[asyncio.Task]:
        kinds = INCOMING_KINDS if event == 'message' else (event,)
        started = []
        for trigger in list(self.triggers.values()):
            if not trigger.enabled or trigger.kind not in kinds:
                continue
            match = match_trigger(trigger, message)
            if match and (task := self._start(trigger, message, match, message.chat.id)):
                started.append(task)
        return started

    async def dispatch_update(
        self, kind: str, chat, user=None, variables=None, key=None
    ) -> list[asyncio.Task]:
        started = []
        for trigger in list(self.triggers.values()):
            if not trigger.enabled or trigger.kind != kind:
                continue
            if trigger.chat is not None and not _entity_matches(trigger.chat, chat):
                continue
            if trigger.user is not None and not _entity_matches(trigger.user, user):
                continue
            if task := self._start(trigger, None, True, chat.id, variables, key):
                started.append(task)
        return started

    async def _execute(self, trigger: Trigger, message, match, chat_id, extra=None) -> None:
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
                        'chat': chat_id,
                        **(extra or {}),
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
