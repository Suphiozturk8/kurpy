import sys
import traceback

from kurpy.i18n import t
from kurpy.system.directories import PACKAGE_DIR
from kurpy.system.utils import FILENAME_PREFIX

INTERNAL_PREFIXES = (str(PACKAGE_DIR), f'{FILENAME_PREFIX}builtin_module/')

last_traceback: dict[str, str | None] = {'full': None}


def _is_internal(frame: traceback.FrameSummary) -> bool:
    return frame.filename.startswith(INTERNAL_PREFIXES)


def _strip_internal(te: traceback.TracebackException) -> None:
    te.stack = traceback.StackSummary.from_list(
        [frame for frame in te.stack if not _is_internal(frame)]
    )
    for inner in (te.__cause__, te.__context__):
        if inner is not None:
            _strip_internal(inner)


def _hint(exc_value: BaseException) -> str:
    if isinstance(exc_value, ModuleNotFoundError) and exc_value.name:
        package = exc_value.name.split('.')[0]
        return t('hint.module_missing', name=package)
    return ''


def format_traceback() -> tuple[str, str]:
    _, exc_value, exc_traceback = sys.exc_info()
    last_traceback['full'] = ''.join(
        traceback.TracebackException(type(exc_value), exc_value, exc_traceback).format()
    )
    te = traceback.TracebackException(type(exc_value), exc_value, exc_traceback, compact=True)
    _strip_internal(te)
    short = ''.join(te.format_exception_only())
    user_frames = [f for f in te.stack if f.filename.startswith(FILENAME_PREFIX)]
    if user_frames:
        frame = user_frames[-1]
        where = t('error.at_line', line=frame.lineno, text=(frame.line or '').strip())
        short = where.rstrip() + '\n' + short
    full = ''.join(te.format())
    hint = _hint(exc_value)
    if hint:
        short = short.rstrip() + '\n' + hint + '\n'
        full = full.rstrip() + '\n' + hint + '\n'
    return short, full


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return t('duration.seconds', value=f'{seconds:.3f}')
    minutes, rest = divmod(seconds, 60)
    return t('duration.minutes', minutes=int(minutes), seconds=f'{rest:.1f}')
