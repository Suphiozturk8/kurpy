import logging
import time

from pyrogram import enums

from kurpy import app
from kurpy.api.flood import with_flood_wait
from kurpy.i18n import t
from kurpy.storage.jsonstore import load_json, save_json
from kurpy.system.directories import DATA_DIR

logger = logging.getLogger(__name__)

AWAY_FILE = DATA_DIR / 'away.json'
DEFAULT_COOLDOWN = 3600.0
MAX_TEXT = 1000
MAX_REMEMBERED = 1000


class Away:
    def __init__(self):
        self.enabled = False
        self.text = ''
        self.until: float | None = None
        self.cooldown = DEFAULT_COOLDOWN
        self.count = 0
        self.replied: dict[int, float] = {}

    def load(self) -> None:
        data = load_json(AWAY_FILE, {})
        if not isinstance(data, dict):
            return
        self.enabled = bool(data.get('enabled', False))
        self.text = str(data.get('text', ''))
        until = data.get('until')
        self.until = float(until) if isinstance(until, int | float) else None
        cooldown = data.get('cooldown')
        self.cooldown = float(cooldown) if isinstance(cooldown, int | float) else DEFAULT_COOLDOWN

    def save(self) -> None:
        data = {
            'enabled': self.enabled,
            'text': self.text,
            'until': self.until,
            'cooldown': self.cooldown,
        }
        try:
            save_json(AWAY_FILE, data)
        except OSError:
            logger.warning(t('log.away_save_failed'), exc_info=True)

    def turn_on(self, text: str, duration: float | None, cooldown: float, now: float | None = None):
        now = time.time() if now is None else now
        self.enabled = True
        self.text = text[:MAX_TEXT]
        self.until = now + duration if duration else None
        self.cooldown = cooldown
        self.count = 0
        self.replied.clear()
        self.save()

    def turn_off(self) -> None:
        self.enabled = False
        self.until = None
        self.save()

    def active(self, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        if self.enabled and self.until is not None and now >= self.until:
            self.turn_off()
        return self.enabled

    def should_reply(self, message, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        chat = getattr(message, 'chat', None)
        sender = getattr(message, 'from_user', None)
        if chat is None or sender is None or not self.active(now):
            return False
        if chat.type != enums.ChatType.PRIVATE:
            return False
        if getattr(sender, 'is_bot', False) or getattr(sender, 'is_self', False):
            return False
        last = self.replied.get(chat.id)
        return last is None or now - last >= self.cooldown

    async def handle(self, message) -> bool:
        if not self.should_reply(message):
            return False
        if len(self.replied) >= MAX_REMEMBERED:
            self.replied.clear()
        self.replied[message.chat.id] = time.time()
        await with_flood_wait(lambda: app.client.send_message(message.chat.id, self.text))
        self.count += 1
        return True


away = Away()

__all__ = ['DEFAULT_COOLDOWN', 'Away', 'away']
