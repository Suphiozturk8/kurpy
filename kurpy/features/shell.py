"""
name: shell
origin: kurpy://builtin_module/shell
priority: 610
"""

import logging
import re

from kurpy.api import confirm
from kurpy.api.workspace import run_shell, shell_timeout
from kurpy.i18n import t

logger = logging.getLogger(__name__)
FILE_ONLY = {'file_only': True}

DANGEROUS_PATTERNS = (
    r'\brm\s+(-\S*[rf]\S*|--recursive|--force)',
    r'\b(rmdir|rd|del)\s+/[sq]',
    r'\bformat\s+[a-z]:',
    r'\bmkfs',
    r'\bdd\s+.*\bof=',
    r'\b(shutdown|reboot|poweroff|halt)\b',
    r'\bch(mod|own)\s+(-\S*R|--recursive)',
    r'\bgit\s+(push\s+.*(-f\b|--force)|reset\s+--hard|clean\s+-\S*f)',
    r'\bkill(all)?\s+(-9\s+)?-1\b|\bkillall\b',
    r':\(\)\s*\{',
    r'>\s*/dev/(sd|nvme|disk)',
    r'\b(drop|truncate)\s+(table|database)\b',
)
DANGEROUS_RGX = re.compile('|'.join(DANGEROUS_PATTERNS), re.IGNORECASE)


def is_dangerous(command: str) -> bool:
    return bool(DANGEROUS_RGX.search(command))


async def sh(command: str, timeout: float | None = None):
    command = str(command).strip()
    if not command:
        return t('sh.empty')
    if is_dangerous(command):
        logger.warning(t('log.shell_dangerous', command=command[:200]), extra=FILE_ONLY)
        pending = confirm.guard(
            t('confirm.sh', command=command[:200]), lambda: sh(command, timeout)
        )
        if pending:
            return pending
    logger.debug(t('log.shell_command', command=command[:200]), extra=FILE_ONLY)
    limit = shell_timeout(timeout)
    try:
        result = await run_shell(command, limit)
    except OSError as e:
        return t('sh.start_failed', reason=e)
    return result.describe(limit)


__all__ = ['sh']
