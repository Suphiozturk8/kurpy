import os
import sys
from collections.abc import Mapping
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = PACKAGE_DIR.parent
REPO_ROOT = PROJECT_ROOT if (PROJECT_ROOT / '.git').exists() else None


def default_data_dir(project_root: Path, platform: str, environ: Mapping[str, str], home: Path):
    if (project_root / 'pyproject.toml').is_file():
        return project_root / 'data'
    if platform == 'win32':
        base = Path(environ.get('APPDATA') or home / 'AppData' / 'Roaming')
    elif platform == 'darwin':
        base = home / 'Library' / 'Application Support'
    else:
        base = Path(environ.get('XDG_DATA_HOME') or home / '.local' / 'share')
    return base / 'kurpy'


if env_kurpy_data := os.getenv('KURPY_DATA'):
    DATA_DIR = Path(env_kurpy_data).absolute()
    os.environ['KURPY_DATA'] = str(DATA_DIR)
else:
    DATA_DIR = default_data_dir(PROJECT_ROOT, sys.platform, os.environ, Path.home())
FEATURES_DIR = PACKAGE_DIR / 'features'
MODULES_DIR = DATA_DIR / 'modules'
WORKDIR = DATA_DIR / 'workdir'

CONFIG_FILE = DATA_DIR / 'config.yml'
SESSION_NAME = 'kurpy'
SESSION_FILE = DATA_DIR / f'{SESSION_NAME}.session'


def restrict_permissions(directory: Path) -> None:
    if sys.platform == 'win32':
        return
    try:
        directory.chmod(0o700)
        for path in directory.glob('*.session*'):
            if path.is_file():
                path.chmod(0o600)
    except OSError:
        pass


def create_data_dirs() -> None:
    DATA_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    MODULES_DIR.mkdir(exist_ok=True)
    WORKDIR.mkdir(exist_ok=True)
    restrict_permissions(DATA_DIR)


__all__ = [
    'CONFIG_FILE',
    'DATA_DIR',
    'FEATURES_DIR',
    'MODULES_DIR',
    'PACKAGE_DIR',
    'PROJECT_ROOT',
    'REPO_ROOT',
    'SESSION_FILE',
    'SESSION_NAME',
    'WORKDIR',
    'create_data_dirs',
    'default_data_dir',
    'restrict_permissions',
]
