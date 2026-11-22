"""
name: client_fixes
origin: kurpy://builtin_module/client_fixes
priority: 800
"""

import re

import kurpy.api

DOUBLE_QUOTE_RE = re.compile('[\u201c\u201d]')
SINGLE_QUOTE_RE = re.compile('[\u2018\u2019]')
NO_BREAK_SPACE = '\u00a0'

# iOS keyboards insert typographic quotes and Android ones no-break spaces.
kurpy.api.code_transformers.add(
    'apple_fix', lambda x: DOUBLE_QUOTE_RE.sub('"', SINGLE_QUOTE_RE.sub("'", x))
)
kurpy.api.code_transformers.add('android_fix', lambda x: x.replace(NO_BREAK_SPACE, ' '))

__all__ = []
