"""
name: sysinfo
origin: kurpy://builtin_module/sysinfo
priority: 620
"""

import os
import platform
import shutil

from kurpy.api import get_running_version
from kurpy.engine.utils import uptime
from kurpy.i18n import t
from kurpy.system.directories import PROJECT_ROOT

GIB = 1024**3


def _memory() -> str:
    try:
        with open('/proc/meminfo') as f:
            values = {
                line.split(':')[0]: int(line.split()[1]) * 1024
                for line in f
                if line.split(':')[0] in ('MemTotal', 'MemAvailable')
            }
        total = values['MemTotal']
        used = total - values['MemAvailable']
    except (OSError, KeyError, ValueError, IndexError):
        return t('sysinfo.unknown')
    return f'{used / GIB:.1f} / {total / GIB:.1f} GB'


def _disk() -> str:
    try:
        usage = shutil.disk_usage(PROJECT_ROOT)
    except OSError:
        return t('sysinfo.unknown')
    return f'{usage.used / GIB:.1f} / {usage.total / GIB:.1f} GB'


def sysinfo():
    return t(
        'sysinfo.text',
        os=platform.platform(),
        python=platform.python_version(),
        version=get_running_version(),
        cpus=os.cpu_count() or t('sysinfo.unknown'),
        memory=_memory(),
        disk=_disk(),
        uptime=uptime(),
    )


__all__ = ['sysinfo']
