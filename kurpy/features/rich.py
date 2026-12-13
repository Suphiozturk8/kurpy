"""
name: rich
origin: kurpy://builtin_module/rich
priority: 670
"""

from kurpy import app
from kurpy.engine import rich_output
from kurpy.engine.utils import last_traceback
from kurpy.i18n import t

TRACE_TEXT_LIMIT = 3000
TRACE_INLINE_LIMIT = 2000


async def show(value):
    message = app.ctx.msg
    if message is None:
        return t('error.message_only')
    rendered = await rich_output.render(value, message)
    return rendered.text


def _pyplot():
    try:
        import matplotlib

        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    return plt


async def plot(*args, title=None, **kwargs):
    message = app.ctx.msg
    if message is None:
        return t('error.message_only')
    plt = _pyplot()
    if plt is None:
        return t('rich.matplotlib_missing')
    if args:
        figure = plt.figure()
        plt.plot(*args, **kwargs)
    elif plt.get_fignums():
        figure = plt.gcf()
    else:
        return t('rich.no_figure')
    if title:
        plt.title(str(title))
    rendered = await rich_output.render(figure, message)
    return rendered.text


async def trace(file: bool | None = None):
    full = last_traceback['full']
    if not full:
        return t('trace.empty')
    message = app.ctx.msg
    if message is None or file is False:
        return full
    if file is None and len(full) <= TRACE_INLINE_LIMIT:
        return full
    if await rich_output.send_file(message, full.encode('utf-8'), 'traceback.txt'):
        return t('trace.sent')
    return full[-TRACE_TEXT_LIMIT:]


__all__ = ['plot', 'show', 'trace']
