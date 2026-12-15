from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = DOCS_DIR / 'src'
WEB_DIR = DOCS_DIR / 'web'
LOCALES_DIR = DOCS_DIR.parent / 'kurpy' / 'i18n' / 'locales'
OUTPUT_FILE = DOCS_DIR / 'index.html'

SITE_NAME = 'Kurpy'
REPO_URL = 'https://github.com/Suphiozturk8/kurpy'
LANGS = ('tr', 'en')
DEFAULT_LANG = 'en'

COMMAND_SECTION = 'command-reference'
SKIPPED_SECTIONS = {'contents'}

SECTION_GROUP = {
    'what-it-does': 'start',
    'requirements': 'start',
    'installation': 'start',
    'first-run': 'start',
    'running-in-the-background': 'start',
    'usage': 'guide',
    'command-reference': 'guide',
    'writing-modules': 'guide',
    'configuration': 'reference',
    'data-folder': 'reference',
    'security-notes': 'reference',
    'project-structure': 'reference',
    'troubleshooting': 'more',
    'contributing': 'more',
    'license': 'more',
}
GROUP_ORDER = ('start', 'guide', 'reference', 'more')

UI = {
    'en': {
        'docs': 'Documentation',
        'search': 'Search',
        'search_placeholder': 'Search the documentation…',
        'none': 'No results.',
        'theme': 'Toggle theme',
        'copy': 'Copy',
        'copied': 'Copied',
        'menu': 'Menu',
        'cmd': 'Command',
        'sec': 'Section',
        'nav_label': 'Documentation navigation',
        'skip': 'Skip to content',
        'link': 'Link to this section',
        'back_to_top': 'Back to top',
        'github': 'View on GitHub',
        'get_started': 'Get started',
        'commands_n': '{n} commands',
        'footer': 'Released under the MIT license.',
        'hint_move': 'to navigate',
        'hint_open': 'to open',
        'hint_close': 'to close',
        'groups': {
            'start': 'Getting started',
            'guide': 'Guide',
            'reference': 'Reference',
            'more': 'More',
        },
    },
    'tr': {
        'docs': 'Dokümantasyon',
        'search': 'Ara',
        'search_placeholder': 'Dokümantasyonda ara…',
        'none': 'Sonuç yok.',
        'theme': 'Temayı değiştir',
        'copy': 'Kopyala',
        'copied': 'Kopyalandı',
        'menu': 'Menü',
        'cmd': 'Komut',
        'sec': 'Bölüm',
        'nav_label': 'Dokümantasyon gezintisi',
        'skip': 'İçeriğe geç',
        'link': 'Bu bölümün bağlantısı',
        'back_to_top': 'Yukarı çık',
        'github': "GitHub'da görüntüle",
        'get_started': 'Başla',
        'commands_n': '{n} komut',
        'footer': 'MIT lisansı ile yayımlanır.',
        'hint_move': 'gezin',
        'hint_open': 'aç',
        'hint_close': 'kapat',
        'groups': {
            'start': 'Başlarken',
            'guide': 'Rehber',
            'reference': 'Başvuru',
            'more': 'Diğer',
        },
    },
}
