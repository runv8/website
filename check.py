#!/usr/bin/env python3
"""Check a built site.

Usage: check.py [site-dir]        (default: public/ next to this file)

Checks:
  - every internal reference (links, scripts, images, fonts, icons) points at a
    file that exists, and every #anchor at an id that exists;
  - the output has no absolute build paths, source map references, generator
    tags or ISO timestamps;
  - the only email-like string is the one in third-party-notices.txt;
  - the files the host needs (404.html, _headers, ...) are there.

Exit status is 0 when everything passes.
"""
import json
import os
import re
import sys
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlparse

HOST = 'runv8.dev'
BASE = 'https://' + HOST + '/'
REQUIRED = ['index.html', '404.html', 'docs/index.html', 'docs/404.html', '_headers',
            'LICENSE.txt', 'third-party-notices.txt', 'fonts/OFL.txt']
BINARY = ('.woff2', '.png')

EMAIL = re.compile(rb'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
LEAKS = [
    ('absolute path /home/', rb'/home/'),
    ('absolute path /tmp/', rb'/tmp/'),
    ('sourceMappingURL', rb'sourceMappingURL'),
    ('generator meta tag', rb'<meta\s+name="?generator'),
    ('ISO timestamp', rb'\b\d{4}-\d\d-\d\d[T ]\d\d:\d\d'),
    ('clock time', rb'\b\d\d:\d\d:\d\d\b'),
]
# Files that may hold an email-like string, with how many.
EMAIL_ALLOWED = {'third-party-notices.txt': 1}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.refs = set(), []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        if tag == 'a' and 'name' in a:
            self.ids.add(a['name'])
        for k in ('href', 'src', 'poster'):
            if a.get(k) is not None:
                self.refs.append(a[k])
        if a.get('srcset'):
            self.refs += [p.strip().split()[0] for p in a['srcset'].split(',')]


def files(root):
    for d, _, names in os.walk(root):
        for n in sorted(names):
            p = os.path.join(d, n)
            yield p, os.path.relpath(p, root).replace(os.sep, '/')


def resolve(root, path):
    """The file a URL path serves, or None."""
    cand = os.path.join(root, unquote(path).lstrip('/'))
    if os.path.isdir(cand):
        cand = os.path.join(cand, 'index.html')
    return cand if os.path.isfile(cand) else None


def check_links(root, problems):
    pages = {}
    for p, rel in files(root):
        if rel.endswith('.html'):
            pg = Page()
            pg.feed(open(p, encoding='utf-8').read())
            pages[rel] = pg
    n = 0

    def check(source, url, base):
        nonlocal n
        url = url.strip()
        if not url or url.startswith(('mailto:', 'data:', 'javascript:', 'tel:')):
            return
        u = urlparse(urljoin(base, url))
        if u.netloc != HOST:
            return  # external: not fetched
        n += 1
        target = resolve(root, u.path)
        if target is None:
            problems.append('broken link in %s: %s (no such file)' % (source, url))
        elif u.fragment and target.endswith('.html'):
            pg = pages.get(os.path.relpath(target, root).replace(os.sep, '/'))
            if pg is None or unquote(u.fragment) not in pg.ids:
                problems.append('broken link in %s: %s (no such anchor)' % (source, url))

    for rel, pg in sorted(pages.items()):
        base = BASE + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
        for ref in pg.refs:
            check(rel, ref, base)
    for p, rel in files(root):
        base = BASE + rel
        if rel.endswith('.css'):
            for m in re.finditer(r'url\(\s*[\'"]?([^)\'"]+)', open(p, encoding='utf-8').read()):
                check(rel, m.group(1), base)
        elif rel.endswith('manifest.json'):
            m = json.load(open(p, encoding='utf-8'))
            for ref in [m.get('start_url'), m.get('scope')] + [i['src'] for i in m.get('icons', [])]:
                if ref:
                    check(rel, ref, base)
    return len(pages), n


def check_leaks(root, problems):
    emails = {}
    for p, rel in files(root):
        if rel.endswith(BINARY):
            continue
        data = open(p, 'rb').read()
        for name, pat in LEAKS:
            if re.search(pat, data):
                problems.append('%s in %s' % (name, rel))
        count = len(EMAIL.findall(data))
        if count:
            emails[rel] = count
    if emails != EMAIL_ALLOWED:
        problems.append('email-like strings: found %s, expected %s' % (emails, EMAIL_ALLOWED))
    for p, rel in files(root):
        if rel.endswith('.map'):
            problems.append('source map shipped: ' + rel)


def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else
                           os.path.join(os.path.dirname(os.path.abspath(__file__)), 'public'))
    if not os.path.isdir(root):
        print('check.py: no such directory: ' + root, file=sys.stderr)
        return 2
    problems = []
    for rel in REQUIRED:
        if not os.path.isfile(os.path.join(root, rel)):
            problems.append('missing file: ' + rel)
    pages, refs = check_links(root, problems)
    check_leaks(root, problems)
    total = sum(1 for _ in files(root))
    print('%d files, %d html pages, %d internal references checked' % (total, pages, refs))
    for p in problems:
        print('FAIL ' + p)
    print('%d problem(s)' % len(problems))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
