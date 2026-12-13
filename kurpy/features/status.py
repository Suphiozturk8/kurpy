"""
name: status
origin: kurpy://builtin_module/status
priority: 625
"""

from kurpy.engine.status import report


def status():
    return report()


__all__ = ['status']
