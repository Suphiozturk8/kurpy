import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = PACKAGE_DIR.parent
REPO_ROOT = PROJECT_ROOT if (PROJECT_ROOT / '.git').exists() else None

if env_kurpy_data := os.getenv('KURPY_DATA'):
    DATA_DIR = Path(env_kurpy_data).absolute()
    os.environ['KURPY_DATA'] = str(DATA_DIR)
else:
    DATA_DIR = PROJECT_ROOT / 'data'
FEATURES_DIR = PACKAGE_DIR / 'features'
MODULES_DIR = DATA_DIR / 'modules'
WORKDIR = DATA_DIR / 'workdir'

CONFIG_FILE = DATA_DIR / 'config.yml'
SESSION_NAME = 'kurpy'
SESSION_FILE = DATA_DIR / f'{SESSION_NAME}.session'


def create_data_dirs() -> None:
    DATA_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    MODULES_DIR.mkdir(exist_ok=True)
    WORKDIR.mkdir(exist_ok=True)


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
]
