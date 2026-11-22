import re
import tokenize

from kurpy.api.utils import tokenize_string

TAG_RGX = re.compile(r'^#\s*(raw|file|saved)\s*$', re.IGNORECASE)


def parse(code: str) -> str | None:
    tokens = tokenize_string(code)
    if not tokens:
        return None
    for token in reversed(tokens):
        if token.type in (tokenize.ENDMARKER, tokenize.NL, tokenize.NEWLINE, tokenize.DEDENT):
            continue
        if token.type != tokenize.COMMENT:
            return None
        match = TAG_RGX.match(token.string.strip())
        return match.group(1).lower() if match else None
    return None


def chunks(text: str, size: int = 4000) -> list[str]:
    return [text[i : i + size] for i in range(0, len(text), size)] or ['']
