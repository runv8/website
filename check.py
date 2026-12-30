#!/usr/bin/env python3
"""Check a built site.

This finds leftovers that slipped into the built site by accident (broken links,
build-machine paths, unexpected email addresses and the like). It is not a
defence against anyone writing things on purpose to get past it.

Usage: check.py <site-dir>

Checks:
  - every internal reference points at a file inside the site, and every
    #anchor at an id that exists. References are read from HTML and SVG
    attributes (href, src, srcset, xlink:href, url(...) in any attribute), from
    <style> blocks, from CSS files and from manifest.json. Absolute URLs on the
    site's own host count as internal;
  - the output has no build-machine paths, source map references, generator
    tags or ISO timestamps;
  - the only email-like string is one known line of third-party-notices.txt;
  - the files the host needs (404.html, _headers, ...) are there.

Exit status is 0 when everything passes.
"""
import hashlib
import html
import json
import os
import posixpath
import re
import sys
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit

HOST = 'runv8.dev'
BASE = 'https://' + HOST + '/'
DEFAULT_PORT = {'http': 80, 'https': 443}
REQUIRED = ['index.html', '404.html', 'docs/index.html', 'docs/404.html', '_headers',
            'LICENSE.txt', 'third-party-notices.txt', 'fonts/OFL.txt']
BINARY = ('.woff2', '.png')

EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
# The paths of the deploy guide that are under /var/ (docs/content/deploy.md): the default
# places of k3s and CRI-O. A path that is found is allowed only when it begins with one of
# these and ends there: at white space, a tag, a quotation mark or the end of the file (in
# the search data, also at an escaped line break), after at most the punctuation of a sentence.
ALLOWED_PATH = re.compile(rb'(?:/var/lib/rancher/k3s/agent/etc/containerd/config-v3\.toml\.d/runv8\.toml'
                          rb'|/var/lib/rancher/k3s/agent/containerd/io\.containerd\.snapshotter\.v1\.overlayfs'
                          rb'|/var/lib/rancher(?:/k3s/?)?'
                          rb'|/var/lib/containers'
                          rb'|/var/run(?:/crio/exits)?)(?=\)?[.,]?\)?(?:[\s<"]|\\n|\Z))')
# The one line that may hold an email-like string, by file: the SHA-256 of the whole line.
EMAIL_LINES = {'third-party-notices.txt': '56cf217c303ba47c266a34951e8b84fef21e3de476bd7d36af85f5ba2c2255af'}
LEAKS = [
    ('build-machine path', rb'(?<![\w.~-])/(?:home|tmp|root|opt|Users|mnt|workspace|var)/'),
    ('sourceMappingURL', rb'sourceMappingURL'),
    ('generator meta tag', rb'(?is)<meta\b[^>]*?\bname\s*=\s*["\']?\s*generator\b'),
    ('ISO timestamp', rb'\b\d{4}-\d\d-\d\d[T ]\d\d:\d\d'),
    ('clock time', rb'\b\d\d:\d\d:\d\d\b'),
]
CSS_URL = re.compile(r'url\(\s*(?:"([^"]*)"|\'([^\']*)\'|([^)\s"\']*))\s*\)', re.I)


def css_urls(text):
    return [next(g for g in m.groups() if g is not None) for m in CSS_URL.finditer(text)]


class Page(HTMLParser):
    """The ids and the references of an HTML or SVG file."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.refs = set(), []
        self._style = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        if tag == 'a' and 'name' in a:
            self.ids.add(a['name'])
        for k in ('href', 'xlink:href', 'src', 'poster'):
            if a.get(k) is not None:
                self.refs.append(a[k])
        if a.get('srcset'):
            self.refs += [p.strip().split()[0] for p in a['srcset'].split(',') if p.strip()]
        for v in a.values():
            if v:
                self.refs += css_urls(v)
        self._style = tag == 'style'

    def handle_endtag(self, tag):
        if tag == 'style':
            self._style = False

    def handle_data(self, data):
        if self._style:
            self.refs += css_urls(data)


def _raise(error):
    raise error


def files(root):
    for d, _, names in os.walk(root, onerror=_raise):
        for n in sorted(names):
            p = os.path.join(d, n)
            yield p, os.path.relpath(p, root).replace(os.sep, '/')


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def resolve(real_root, url_path):
    """(file, None) for a URL path that names a file inside the site, else (None, reason)."""
    parts = unquote(url_path).lstrip('/').split('/')
    if '..' in parts or any('\0' in x for x in parts):
        return None, 'path leaves the site'
    cand = os.path.join(real_root, *parts)
    if os.path.isdir(cand):
        cand = os.path.join(cand, 'index.html')
    real = os.path.realpath(cand)
    if real != real_root and not real.startswith(real_root + os.sep):
        return None, 'path leaves the site'
    return (real, None) if os.path.isfile(real) else (None, 'no such file')


def check_links(root, problems):
    real_root = os.path.realpath(root)
    pages = {}
    for p, rel in files(root):
        if rel.endswith(('.html', '.svg')):
            pg = Page()
            pg.feed(read(p))
            pages[os.path.realpath(p)] = (rel, pg)
    count = 0

    def check(source, url, base):
        nonlocal count
        url = url.strip()
        if not url or url.startswith(('mailto:', 'data:', 'javascript:', 'tel:')):
            return
        u = urlsplit(urljoin(base, url))
        if u.scheme not in DEFAULT_PORT or (u.hostname or '').lower() != HOST:
            return  # not this site: not fetched
        try:
            port = u.port
        except ValueError:
            port = -1
        if port not in (None, DEFAULT_PORT[u.scheme]):
            problems.append('broken reference in %s: %s (port not allowed)' % (source, url))
            return
        count += 1
        target, why = resolve(real_root, u.path)
        if target is None:
            problems.append('broken reference in %s: %s (%s)' % (source, url, why))
        elif u.fragment and target in pages and unquote(u.fragment) not in pages[target][1].ids:
            problems.append('broken reference in %s: %s (no such anchor)' % (source, url))

    for rel, pg in sorted(pages.values(), key=lambda x: x[0]):
        base = BASE + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
        for ref in pg.refs:
            check(rel, ref, base)
    for p, rel in files(root):
        base = BASE + rel
        if rel.endswith('.css'):
            for ref in css_urls(read(p)):
                check(rel, ref, base)
        elif posixpath.basename(rel) == 'manifest.json':
            m = json.loads(read(p))
            for ref in [m.get('start_url'), m.get('scope')] + [i['src'] for i in m.get('icons', [])]:
                if ref:
                    check(rel, ref, base)
    return len(pages), count


def check_leaks(root, problems):
    emails = known = 0  # email-like strings in the site; times the known line appears
    for p, rel in files(root):
        if rel.endswith('.map'):
            problems.append('source map shipped: ' + rel)
        if rel.endswith(BINARY):
            continue
        with open(p, 'rb') as f:
            data = f.read()
        for name, pat in LEAKS:
            if any(not ALLOWED_PATH.match(data, m.start()) for m in re.finditer(pat, data)):
                problems.append('%s in %s' % (name, rel))
        # Email addresses are looked for in the text as a browser shows it (&#64; is @).
        text = html.unescape(data.decode('utf-8', 'replace'))
        emails += len(EMAIL.findall(text))
        known += sum(1 for line in text.split('\n')
                     if EMAIL.search(line) and hashlib.sha256(line.encode()).hexdigest() == EMAIL_LINES.get(rel))
    if emails != 1 or known != 1:
        problems.append('email-like strings: %d in the site, the known line %d times (expected 1 and 1)' % (emails, known))


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        print('usage: check.py <site-dir>', file=sys.stderr)
        return 2
    root = os.path.abspath(sys.argv[1])
    problems = []
    for rel in REQUIRED:
        if not os.path.isfile(os.path.join(root, rel)):
            problems.append('missing file: ' + rel)
    pages, refs = check_links(root, problems)
    check_leaks(root, problems)
    total = sum(1 for _ in files(root))
    print('check: %d files, %d html/svg files, %d internal references' % (total, pages, refs))
    for p in problems:
        print('check: FAIL ' + p)
    print('check: %d problem(s)' % len(problems))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
