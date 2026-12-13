import logging
import sys
from collections.abc import Callable, Iterable
from logging.handlers import RotatingFileHandler

from kurpy.storage.secrets import MIN_REDACT_LENGTH, redact
from kurpy.system.directories import DATA_DIR

LOG_FILE = DATA_DIR / 'kurpy.log'
LOG_FORMAT = '[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s'
LOG_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'
MAX_BYTES = 512 * 1024
TAIL_BYTES = 128 * 1024
REDACTED = '<hidden>'

SensitiveValues = Callable[[], Iterable[str | None]]


class RedactingFormatter(logging.Formatter):
    def __init__(self, sensitive_values: SensitiveValues = lambda: ()):
        super().__init__(LOG_FORMAT, LOG_DATE_FORMAT)
        self._sensitive_values = sensitive_values

    def format(self, record: logging.LogRecord) -> str:
        text = redact(super().format(record))
        for value in self._sensitive_values():
            if value and len(value) >= MIN_REDACT_LENGTH:
                text = text.replace(value, REDACTED)
        return text


class ConsoleFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return not getattr(record, 'file_only', False)


def configure_logging(sensitive_values: SensitiveValues = lambda: ()) -> None:
    formatter = RedactingFormatter(sensitive_values)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    logging.getLogger('pyrogram').setLevel(logging.WARNING)
    handler_types = {type(handler) for handler in root.handlers}
    if logging.StreamHandler not in handler_types:
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(formatter)
        console.addFilter(ConsoleFilter())
        root.addHandler(console)
    if RotatingFileHandler not in handler_types:
        file_handler = RotatingFileHandler(
            LOG_FILE, maxBytes=MAX_BYTES, backupCount=1, encoding='utf-8'
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)


def read_tail(lines: int) -> str:
    with open(LOG_FILE, 'rb') as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - TAIL_BYTES))
        data = f.read()
    text = data.decode('utf-8', errors='replace')
    return '\n'.join(text.splitlines()[-lines:])
