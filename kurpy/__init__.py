import sys

if sys.version_info < (3, 12):
    raise SystemExit(
        'Kurpy için Python 3.12 veya daha yeni bir sürüm gerekir / '
        'Kurpy requires Python 3.12 or newer '
        f'({sys.version_info.major}.{sys.version_info.minor} found)'
    )

from pyrogram import Client

from kurpy.engine.context import Context
from kurpy.system.version import __version__


class App:
    client: Client
    ctx: Context

    def __init__(self):
        self.ctx = Context()


app = App()

# Imported last: kurpy.api needs `app` to exist while it is being imported.
from kurpy import api

__all__ = ['App', '__version__', 'api', 'app']
