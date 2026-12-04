#!/usr/bin/env python3
"""MenuMarkup 0.1 reference parser. Usage: python3 menumarkup.py file.menu  -> JSON on stdout.

Copyright (c) 2026 The PlainTextMenus Authors. MIT License (see LICENSE).
"""
import json, re, sys

DIRECTIVE = re.compile(r'^@([a-z][a-z0-9-]*):\s*(.*)$')
HEADING = re.compile(r'^(#{1,3})\s+(.+)$')
# Price leader: 3+ dots, or the single ellipsis character, with spaces around it (spec §6).
# The negative lookahead picks the LAST leader on the line.
_LEAD = r'(?:\.{3,}|\u2026+)'
LEADER = re.compile(rf'\s{_LEAD}\s+(?!.*\s{_LEAD}\s)')
# Item marker: hyphen, en dash or em dash, then a space (spec §6). Hyphen is canonical.
ITEM = re.compile(r'^[-\u2013\u2014] ')
TAGS = re.compile(r'(?<!\\)\[([^\]]*)\]')
# A range may use a hyphen, en dash or em dash (spec §7); parsers normalize it to a hyphen.
PRICE_TOKEN = re.compile(r'^(?:MP|[+]?[$€£¥]?\d+(?:\.\d{1,2})?(?:[-–—]\d+(?:\.\d{1,2})?)?\+?)$')

# @hours grammar (spec §5.3)
_DAY = r'(?:Mo|Tu|We|Th|Fr|Sa|Su)'   # two-letter days, as in OpenStreetMap opening_hours
_DAYS = rf'(?:Daily|{_DAY}(?:-{_DAY})?(?:,\s*{_DAY}(?:-{_DAY})?)*)'
_TIME = r'(?:[01]\d|2[0-4]):[0-5]\d'
_RANGES = rf'{_TIME}-{_TIME}(?:,\s*{_TIME}-{_TIME})*'
_WINDOW = rf'{_DAYS}\s+(?:{_RANGES}|closed)'
HOURS = re.compile(rf'^(?:varies|{_WINDOW}(?:\s*;\s*{_WINDOW})*)$')


class ParseError(Exception):
    pass


def unescape(text):
    """Spec §10: a backslash makes the next character literal."""
    return re.sub(r'\\(.)', r'\1', text)


def parse_tags(text):
    tags = []
    for group in TAGS.findall(text):
        tags += [t.strip().lower() for t in re.split(r'[,\s]+', group) if t.strip()]
    return TAGS.sub('', text).strip(), tags


def parse_price(raw, lineno):
    cols = [c.strip() for c in raw.split('|')]
    for c in cols:
        if not PRICE_TOKEN.match(c):
            raise ParseError(f'line {lineno}: bad price "{c}"')
    cols = [re.sub('[\u2013\u2014]', '-', c) for c in cols]
    return cols if len(cols) > 1 else cols[0]


def parse_entry(body, lineno):
    """'Name ... price [tags]' -> dict with name, price?, tags."""
    body, tags = parse_tags(body)
    m = LEADER.search(body)
    entry = {}
    if m:
        entry['name'] = body[:m.start()].strip()
        entry['price'] = parse_price(body[m.end():].strip(), lineno)
    else:
        entry['name'] = body.strip()
    entry['name'] = unescape(entry['name'])
    if tags:
        entry['tags'] = tags
    return entry


# Spaces that look like spaces but aren't (spec §3): no-break, figure and narrow no-break.
# Text copied from websites often contains them, so they count as ordinary spaces.
LOOKALIKE_SPACES = re.compile('[\u00a0\u2007\u202f]')


def parse(text):
    text = LOOKALIKE_SPACES.sub(' ', text)
    doc = {'menumarkup': None, 'meta': {}, 'notes': [], 'menus': []}
    scope = doc                     # where directives / notes / description attach
    menu = section = item = None
    sizes = None                    # size labels for the items that follow (spec §5.2)
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('//'):
            continue
        indented = line[0] in ' \t'
        s = line.strip()

        if indented:
            if item is None:
                # No item above: an indented line describes the section or menu it sits under (spec §3).
                if scope is doc:
                    raise ParseError(f'line {n}: indented line before the first heading')
                if s.startswith(('+ ', '* ')):
                    raise ParseError(f'line {n}: add-on or option with no item above it')
                scope.setdefault('description', []).append(unescape(s))
                continue
            if s.startswith('+ '):
                item.setdefault('addons', []).append(parse_entry(s[2:], n))
            elif s.startswith('* '):
                groups = item.setdefault('options', [])
                if not groups or groups[-1].get('_closed'):
                    label = None
                    desc = item.get('description', [])
                    if desc and desc[-1].endswith(':'):
                        label = desc.pop()[:-1]
                    groups.append({'label': label, 'choices': []})
                groups[-1]['choices'].append(parse_entry(s[2:], n))
            else:
                if item.get('options'):
                    item['options'][-1]['_closed'] = True
                item.setdefault('description', []).append(unescape(s))
            continue

        if item is not None and item.get('options'):
            item['options'][-1]['_closed'] = True

        if m := DIRECTIVE.match(s):
            key, val = m.groups()
            if key == 'hours' and not HOURS.match(val):
                hint = ('days are two letters: Mo Tu We Th Fr Sa Su'
                        if re.search(r'\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b', val, re.I)
                        else 'e.g. "Mo-Fr 11:00-15:00; Sa,Su 09:00-14:00"')
                raise ParseError(f'line {n}: bad @hours "{val}" ({hint})')
            if scope is doc and key == 'menumarkup':
                doc['menumarkup'] = val
            elif scope is doc:
                doc['meta'][key] = val
            elif key == 'sizes' and scope is section:
                # Positional: applies to the items after this line, until the next @sizes
                # or the end of the section. Recorded on each item, not on the section.
                sizes = [v.strip() for v in val.split('|')]
            else:
                if key == 'sizes':
                    val = [v.strip() for v in val.split('|')]
                elif key == 'price':
                    val = parse_price(val, n)
                scope.setdefault('attrs', {})[key] = val
        elif m := HEADING.match(s):
            level, title = len(m.group(1)), m.group(2).strip()
            node = {'title': title}
            if level == 1:
                menu = node; node['sections'] = []; doc['menus'].append(node); section = None
            else:
                if menu is None:
                    menu = {'title': None, 'sections': []}; doc['menus'].append(menu)
                node['level'] = level; node['items'] = []
                menu['sections'].append(node); section = node
                sizes = menu.get('attrs', {}).get('sizes')   # a menu-level @sizes covers every section
            scope, item = node, None
        elif s.startswith('> '):
            scope.setdefault('notes', []).append(unescape(s[2:]))
        elif ITEM.match(s):
            if section is None:
                raise ParseError(f'line {n}: item outside a section')
            item = parse_entry(s[2:], n)
            if sizes:
                item['sizes'] = list(sizes)
            section['items'].append(item)
        else:
            if scope is doc:
                raise ParseError(f'line {n}: text before first heading')
            scope.setdefault('description', []).append(unescape(s))
            item = None

    def clean(o):
        if isinstance(o, dict):
            o.pop('_closed', None)
            if 'description' in o:
                o['description'] = ' '.join(o['description'])
                if not o['description']:
                    del o['description']
            for v in o.values():
                clean(v)
        elif isinstance(o, list):
            for v in o:
                clean(v)
    clean(doc)
    if not doc['menumarkup']:
        raise ParseError('missing @menumarkup version directive')
    if 'hours' not in doc['meta']:
        raise ParseError('missing @hours in the header (use "varies" if the hours change)')
    return doc


if __name__ == '__main__':
    try:
        print(json.dumps(parse(open(sys.argv[1], encoding='utf-8').read()), indent=2, ensure_ascii=False))
    except ParseError as e:
        sys.exit(f'error: {e}')
