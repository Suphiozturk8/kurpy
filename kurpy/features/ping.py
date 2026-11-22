"""
name: ping
origin: kurpy://builtin_module/ping
priority: 600
"""

from kurpy.api import get_hostname, get_running_version, get_user
from kurpy.i18n import t


def ping():
    return t(
        'ping.text',
        user=get_user(),
        host=get_hostname(),
        version=get_running_version(),
    )


__all__ = ['ping']
