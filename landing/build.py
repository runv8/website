#!/usr/bin/env python3
"""Build the landing page (index.html) and the site-wide 404 page (404.html).

Usage: build.py <output-dir>

index.html is src/index.html with the hero drawing (an inline SVG) and
src/sections.html put in. 404.html is made from index.html, so the two share
the logo, the fonts, the colours and the navigation links.

The only inputs are the files in this directory: no network, no clock.
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1100, 800
R = 80          # centre to vertex of a grid cell
DRAW = 73       # the hexagon drawn in it
DX = math.sqrt(3) * R
DY = 1.5 * R
X0 = 340        # where the wires start


def centre(row, col):
    x = (330 if row % 2 == 0 else 330 - DX / 2) + col * DX
    return x, 40 + row * DY


def hexagon(r):
    return ' '.join('%.1f,%.1f' % (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))
                    for a in (-90, -30, 30, 90, 150, 210))


# The cells requests arrive at: (row, col), where the wire starts, seconds per trip, delay.
ACTIVE = [((2, 4), 330, 3.6, 0.0), ((3, 3), 400, 2.8, 1.1), ((5, 5), 470, 4.4, 0.5)]


def wire(row, col, y0):
    cx, cy = centre(row, col)
    end = cx - DRAW * math.cos(math.radians(30))
    if abs(y0 - cy) < 1:
        return 'M%d,%d H%.1f' % (X0, y0, end)
    bend = end - 330
    return 'M%d,%d H%.1f C%.1f,%d %.1f,%d %.1f,%d H%.1f' % (
        X0, y0, bend, bend + 90, y0, bend + 80, cy, bend + 170, cy, end)


def motif(on):
    c = ' c' if on else ''
    return ('<path class="bar" d="M-36,-30 H-12"/><circle class="dot" cx="14" cy="-30" r="9"/>'
            '<circle class="dot%s" cx="-2" cy="2" r="9"/><circle class="dot" cx="30" cy="2" r="9"/>'
            '<circle class="dot" cx="-18" cy="34" r="9"/><circle class="dot%s" cx="14" cy="34" r="9"/>' % (c, c))


def hero():
    on = {a[0]: a for a in ACTIVE}
    out = ['<svg class="hero-art" viewBox="0 0 %d %d" preserveAspectRatio="xMaxYMid slice" aria-hidden="true" focusable="false">' % (W, H),
           '<defs>',
           '<radialGradient id="glow"><stop offset="0" stop-color="#1f8f6c" stop-opacity=".85"/><stop offset="1" stop-color="#0b3a3f" stop-opacity=".9"/></radialGradient>',
           '<linearGradient id="wire" gradientUnits="userSpaceOnUse" x1="340" y1="0" x2="540" y2="0"><stop offset="0" stop-color="#5eeab4" stop-opacity="0"/><stop offset="1" stop-color="#5eeab4" stop-opacity=".85"/></linearGradient>',
           '<linearGradient id="fade" gradientUnits="userSpaceOnUse" x1="170" y1="0" x2="560" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>',
           '<mask id="in" maskUnits="userSpaceOnUse" x="0" y="0" width="%d" height="%d"><rect width="%d" height="%d" fill="url(#fade)"/></mask>' % (W, H, W, H),
           '<g id="cell"><polygon class="edge" points="%s"/>%s</g>' % (hexagon(DRAW), motif(False)),
           '</defs>',
           '<g class="cell" mask="url(#in)">']
    for row in range(7):
        for col in range(7):
            if (row, col) in on:
                continue
            x, y = centre(row, col)
            if x - R > W:
                continue
            out.append('<use href="#cell" x="%.1f" y="%.1f"/>' % (x, y))
    out.append('</g>')
    for (row, col), y0, dur, wait in ACTIVE:
        out.append('<path class="wire" d="%s"/>' % wire(row, col, y0))
    for (row, col), y0, dur, wait in ACTIVE:
        x, y = centre(row, col)
        style = '--d:%.1fs;--w:%.1fs' % (dur, wait)
        out.append('<g class="cell on" transform="translate(%.1f %.1f)" style="%s"><polygon class="halo" points="%s"/>'
                   '<polygon class="edge" points="%s"/>%s</g>' % (x, y, style, hexagon(DRAW + 6), hexagon(DRAW), motif(True)))
    for (row, col), y0, dur, wait in ACTIVE:
        x, y = centre(row, col)
        out.append('<rect class="pkt" x="-13" y="-4.500" width="26" height="9" rx="4.500" style="--d:%.1fs;--w:%.1fs;offset-path:path(\'%s\')"/>'
                   % (dur, wait, wire(row, col, y0)))
    out.append('</svg>')
    return '\n'.join(out)


def landing():
    page = open(os.path.join(HERE, 'src', 'index.html'), encoding='utf-8').read()
    sections = open(os.path.join(HERE, 'src', 'sections.html'), encoding='utf-8').read()
    assert page.count('<!--HERO-->') == 1
    assert page.count('<!--SECTIONS-->') == 1
    return page.replace('<!--HERO-->', hero()).replace('<!--SECTIONS-->', sections)


def not_found(s):
    """The 404 page, made from the landing page s (its icon, fonts, colours, logo and links)."""
    def grab(pattern, flags=0, count=1):
        """The matches of pattern in the landing page; exactly count of them, or the build fails."""
        found = re.findall(pattern, s, flags)
        if len(found) != count:
            sys.exit('build.py: expected %d match(es) of %r in src/index.html, found %d' % (count, pattern, len(found)))
        return found[0] if count == 1 else found

    icon = grab(r'<link rel="icon"[^>]*>')
    faces = grab(r'@font-face\s*\{[^}]*\}', count=2)  # Red Hat Text and Red Hat Mono
    sans = grab(r'--sans:[^;]*;')
    mono = grab(r'--mono:[^;]*;')
    preload = grab(r'<link rel="preload"[^>]*>')
    brand = grab(r'<a class="brand".*?</a>', re.S)
    links = grab(r'<nav class="links".*?</nav>', re.S)
    faces_css = chr(10).join(faces)
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found · runv8</title>
<meta name="robots" content="noindex">
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#06182a">
{icon}
{preload}
<style>
{faces_css}
:root{{--bg:#06182a;--card:#0a2238;--border:#173a55;--mint:#5eeab4;--text:#e8f1f6;--muted:#9bb2c2;
  {sans}
  {mono}}}
*{{box-sizing:border-box}}
body{{margin:0;min-height:100vh;display:flex;flex-direction:column;background:linear-gradient(180deg,#051524,var(--bg));color:var(--text);font-family:var(--sans);line-height:1.6}}
a{{color:inherit}}
.wrap{{max-width:1120px;margin:0 auto;padding:0 24px;width:100%}}
.nav .wrap{{display:flex;align-items:center;justify-content:space-between;height:72px}}
.brand{{display:flex;align-items:center;gap:10px;text-decoration:none;font-weight:700;font-size:1.25rem;letter-spacing:-.01em}}
.brand svg{{width:30px;height:30px}}
.links{{display:flex;gap:6px;align-items:center}}
.links a{{text-decoration:none;color:var(--muted);font-weight:600;font-size:.95rem;padding:8px 12px;border-radius:8px}}
.links a:hover,.links a:focus-visible{{color:var(--text);background:rgba(94,234,180,.08)}}
main{{flex:1;display:flex;align-items:center}}
.code{{font-family:var(--mono);font-size:.8rem;color:var(--mint)}}
h1{{font-size:clamp(2rem,5vw,3.2rem);line-height:1.1;letter-spacing:-.03em;font-weight:800;margin:12px 0 12px}}
p{{color:var(--muted);margin:0 0 28px}}
.cta{{display:flex;flex-wrap:wrap;gap:12px}}
.btn{{display:inline-flex;text-decoration:none;font-weight:700;padding:12px 20px;border-radius:12px;border:1px solid transparent}}
.btn.primary{{background:var(--mint);color:#04231a}}
.btn.ghost{{border-color:var(--border);background:rgba(10,34,56,.6)}}
.btn:hover{{border-color:rgba(94,234,180,.5)}}
@media (max-width:520px){{.links a{{padding:8px 8px}}}}
</style>
</head>
<body>
<header class="nav"><div class="wrap">
    {brand}
    {links}
</div></header>
<main><div class="wrap">
  <div class="code">404</div>
  <h1>Page not found</h1>
  <p>The page you are looking for does not exist or has moved.</p>
  <div class="cta"><a class="btn primary" href="/">Back to the home page</a><a class="btn ghost" href="/docs/">Read the docs</a></div>
</div></main>
</body>
</html>
'''


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    index = landing()
    for name, text in (('index.html', index), ('404.html', not_found(index))):
        with open(os.path.join(out, name), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


if __name__ == '__main__':
    main()
