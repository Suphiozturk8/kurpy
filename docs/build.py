#!/usr/bin/env python3
import sys

from builder import config
from builder.site import BuildError, build_data, render_page


def main() -> int:
    try:
        data, warnings = build_data()
        page = render_page(data)
    except BuildError as err:
        print(f'Error: {err}', file=sys.stderr)
        return 1

    config.OUTPUT_FILE.write_text(page, encoding='utf-8')

    for lang, info in data['langs'].items():
        summary = info['summary']
        print(f'{lang}: {summary["sections"]} sections, {summary["commands"]} commands')
    for warning in warnings:
        print(f'Warning: {warning}', file=sys.stderr)
    print(f'{config.OUTPUT_FILE}: {len(page.encode("utf-8")) // 1024} KB')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
