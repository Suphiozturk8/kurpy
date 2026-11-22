import logging
import shutil
from pathlib import Path

from kurpy.i18n import t
from kurpy.system.directories import PACKAGE_DIR

logger = logging.getLogger(__name__)

CACHE_NAME = '__pycache__'


def clean_pycache(root: Path = PACKAGE_DIR) -> int:
    """Delete the bytecode caches of the Kurpy package.

    Only the package itself is cleaned, so virtual environments that live
    next to it keep their caches and start up quickly.
    """
    removed = 0
    for target in list(root.rglob(CACHE_NAME)):
        if not target.is_dir():
            continue
        try:
            shutil.rmtree(target)
            removed += 1
        except OSError:
            logger.warning(t('log.pycache_failed', path=target), exc_info=True)
    return removed
