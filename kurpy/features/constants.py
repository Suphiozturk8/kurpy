"""
name: constants
origin: kurpy://builtin_module/constants
priority: 100
"""

import kurpy.api
from kurpy import app

kurpy.api.constants['ctx'] = app.ctx
kurpy.api.constants['client'] = app.client
kurpy.api.constants['exc'] = None

__all__ = []
