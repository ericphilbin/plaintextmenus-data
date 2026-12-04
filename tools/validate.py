#!/usr/bin/env python3
"""Check every menu in this repository before it can be merged.

    python3 tools/validate.py            # check everything
    python3 tools/validate.py --strict   # treat warnings as errors

Errors block a pull request. Warnings are shown but don't block.
Inside GitHub Actions, problems are also shown inline on the pull request.

Copyright (c) 2026 The PlainTextMenus Authors. MIT License.
"""
import argparse
import datetime
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import menumarkup  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
MENUS = 'menus'
SUPPORTED_VERSIONS = {'0.1'}
SLUG = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
COUNTRY = re.compile(r'^[a-z]{2}$')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
LINE_NO = re.compile(r'^line (\d+): ')


class Report:
    def __init__(self):
        self.errors = 0
        self.warnings = 0
        self.annotate = os.environ.get('GITHUB_ACTIONS') == 'true'

    def add(self, level, rel, msg, line=None):
        if level == 'error':
            self.errors += 1
        else:
            self.warnings += 1
        where = f'{rel}:{line}' if line else str(rel)
        print(f'{level.upper():7} {where}: {msg}')
        if self.annotate:
            loc = f'file={rel}' + (f',line={line}' if line else '')
            print(f'::{level} {loc}::{msg}')


def check_path(rel, report):
    """menus/<country>/<region>/<city>/<restaurant>.menu, all lowercase slugs."""
    parts = rel.parts
    if parts[0] != MENUS:
        report.add('error', rel, f'menus must be inside the {MENUS}/ folder')
        return
    if len(parts) != 5:
        report.add('error', rel, f'expected {MENUS}/<country>/<region>/<city>/<restaurant>.menu')
        return
    country, region, city, name = parts[1], parts[2], parts[3], rel.stem
    if not COUNTRY.match(country):
        report.add('error', rel, f'country "{country}" should be a 2-letter lowercase code, e.g. "us"')
    for label, seg in (('region', region), ('city', city), ('file name', name)):
        if not SLUG.match(seg):
            report.add('error', rel, f'{label} "{seg}" should be lowercase letters, digits and hyphens, '
                                     f'e.g. "{re.sub(r"[^a-z0-9]+", "-", seg.lower()).strip("-")}"')


DASHES = {'\u2013': 'an en dash (–)', '\u2014': 'an em dash (—)'}
ENTRY = re.compile(r'^(?:[-\u2013\u2014] |\s+[+*] )')   # item, add-on or choice line


PRICE_AT_END = re.compile(r'\s[$\u20ac\u00a3]?\d+(?:\.\d{1,2})?\+?(?:\s*\|\s*[$\u20ac\u00a3]?\d+(?:\.\d{1,2})?)*\s*(?:\[[^\]]*\]\s*)*$')
OTHER_LINE = re.compile(r'^(?:@[a-z]|#|> |//)')


def check_style(source, rel, report):
    """Things the spec accepts but that are probably mistakes or non-canonical: warn, don't block."""
    after_item = None   # name of the item whose lines we are in, if any
    for n, line in enumerate(source.splitlines(), 1):
        if menumarkup.LOOKALIKE_SPACES.search(line):
            report.add('warning', rel, 'contains a non-breaking space (often copied from a website); '
                                       'replace it with a regular space', n)
            line = menumarkup.LOOKALIKE_SPACES.sub(' ', line)
        if line[:1] in DASHES and line[1:2] == ' ':
            report.add('warning', rel, f'item starts with {DASHES[line[0]]}; use a hyphen (-)', n)
        if ENTRY.match(line) and re.search(r'\s\u2026+\s', line):
            report.add('warning', rel, 'use three dots (...) instead of the … character', n)
        if ENTRY.match(line) and re.search(r'\d[\u2013\u2014]\d', ''.join(menumarkup.LEADER.split(line)[1:])):
            report.add('warning', rel, 'use a hyphen (-) in price ranges, e.g. 4.95-7.95', n)
        if ENTRY.match(line) and not menumarkup.LEADER.search(line) and PRICE_AT_END.search(line):
            report.add('warning', rel, 'this looks like a price, but there is no " ... " before it, '
                                       'so it will be read as part of the name', n)

        # Unindented text straight after an item describes the section, not the item.
        if not line.strip():
            after_item = None
        elif menumarkup.ITEM.match(line):
            after_item = menumarkup.LEADER.split(line[2:])[0].strip()
        elif line[:1] in ' \t' or line.startswith('//'):
            pass
        elif OTHER_LINE.match(line):
            after_item = None
        else:
            if after_item:
                report.add('warning', rel, f'this line is not indented, so it describes the section instead of '
                                           f'"{after_item}"; indent it to describe the item', n)
            after_item = None


def check_menu(path, rel, report, seen):
    raw = path.read_bytes()
    try:
        source = raw.decode('utf-8')
    except UnicodeDecodeError:
        report.add('error', rel, 'file is not UTF-8 text')
        return
    if source.startswith('﻿'):
        report.add('warning', rel, 'remove the byte-order mark at the start of the file')
        source = source[1:]
    if '\r' in source:
        report.add('warning', rel, 'use Unix line endings (LF), not Windows (CRLF)')
    if source and not source.endswith('\n'):
        report.add('warning', rel, 'file should end with a newline')

    check_style(source, rel, report)
    try:
        doc = menumarkup.parse(source)
    except menumarkup.ParseError as e:
        msg = str(e)
        m = LINE_NO.match(msg)
        report.add('error', rel, LINE_NO.sub('', msg), int(m.group(1)) if m else None)
        return

    meta = doc['meta']
    if doc['menumarkup'] not in SUPPORTED_VERSIONS:
        report.add('error', rel, f'@menumarkup version {doc["menumarkup"]} is not supported '
                                 f'(use {", ".join(sorted(SUPPORTED_VERSIONS))})', 1)
    if not meta.get('name'):
        report.add('error', rel, '@name is required')

    updated = meta.get('updated')
    if not updated:
        report.add('error', rel, '@updated is required: the date you checked this menu, e.g. 2026-12-03')
    elif not DATE.match(updated):
        report.add('error', rel, f'@updated "{updated}" should be a date like 2026-12-03')
    else:
        try:
            day = datetime.date.fromisoformat(updated)
        except ValueError:
            report.add('error', rel, f'@updated "{updated}" is not a real date')
        else:
            if day > datetime.date.today() + datetime.timedelta(days=1):
                report.add('error', rel, f'@updated {updated} is in the future')

    if not meta.get('source'):
        report.add('warning', rel, '@source is recommended: photo, website or in-person')
    if not meta.get('address') and not meta.get('x-location'):
        report.add('warning', rel, '@address is recommended (or @x-location for food trucks)')
    if not any(s['items'] for m in doc['menus'] for s in m['sections']):
        report.add('error', rel, 'menu has no items')

    key = (rel.parent, (meta.get('name') or '').strip().lower())
    if key[1] and key in seen:
        report.add('warning', rel, f'same restaurant name as {seen[key]}; is this a duplicate?')
    seen.setdefault(key, rel)


def validate(root=ROOT):
    report = Report()
    seen = {}
    count = 0
    for path in sorted(root.rglob('*.menu')):
        rel = path.relative_to(root)
        if any(p.startswith('.') for p in rel.parts):
            continue
        count += 1
        check_path(rel, report)
        check_menu(path, rel, report, seen)
    # Files in menus/ that the site would silently skip
    for path in sorted((root / MENUS).rglob('*')):
        rel = path.relative_to(root)
        if path.is_file() and path.suffix != '.menu' and path.name != '.gitkeep' \
                and not any(p.startswith('.') for p in rel.parts[1:-1]):
            stem = re.sub(r'\.txt$', '', rel.name)
            hint = f'rename it to {stem}.menu' if not stem.endswith('.menu') else f'rename it to {stem}'
            report.add('error', rel, f'only .menu files belong in {MENUS}/; {hint}'.rstrip('; '))
    return count, report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--strict', action='store_true', help='fail on warnings too')
    args = ap.parse_args()
    count, report = validate()
    print(f'\nChecked {count} menus: {report.errors} errors, {report.warnings} warnings')
    sys.exit(1 if report.errors or (args.strict and report.warnings) else 0)


if __name__ == '__main__':
    main()
