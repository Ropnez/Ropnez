#!/usr/bin/env python3
"""Draws the images in assets/ for the GitHub profile README.

Text becomes glyph outlines, because GitHub does not load fonts inside images.
Everything is drawn 1:1 in pixels: cards are 410 wide, the wide images 824, and
the wide ones have a separate 410 version for phones.

    pip install fonttools
    python3 tools/build.py
"""
import html
import json
import math
import os
import random

from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets')
with open(os.path.join(ROOT, 'tools', 'icons.json')) as fh:
    ICONS = json.load(fh)  # 24x24 brand marks (Simple Icons, CC0)
with open(os.path.join(ROOT, 'tools', 'source.txt')) as fh:
    SOURCE = fh.read()  # C code from github.com/Ropnez/Minishell; the hero is written in it

ACC, CYAN, WHITE, TEXT, MUTED, DIM = '#00ff9c', '#00e5ff', '#f0f6fc', '#b4bfc9', '#8b949e', '#5b6673'
BG, SOFT, PALE = '#070b0e', '#0f6b4a', '#d2ffec'

# ── content ──────────────────────────────────────────────────────────────────

NAME = ('BURAK', 'YILMAZ')
ROLE = 'SAP & Software Developer'
HOST = 'burak@ropnez'

INFO = [
    [('role    ', ACC), ('SAP & Software Developer', WHITE)],
    [('school  ', ACC), ('42 Türkiye (Ecole 42)', TEXT)],
    [('daily   ', ACC), ('SAP BW, ABAP CDS, Python, TypeScript, C, C++, Linux', TEXT)],
    [('also    ', ACC), ('React, Next.js, Go, Docker', TEXT)],
    [('builds  ', ACC), ('web apps, mobile apps, AI assistants', TEXT)],
    [('base    ', ACC), ('Türkiye', TEXT)],
]
INFO_PHONE = [
    [('role    ', ACC), ('SAP & Software Developer', WHITE)],
    [('school  ', ACC), ('42 Türkiye (Ecole 42)', TEXT)],
    [('daily   ', ACC), ('SAP BW, ABAP CDS, Python,', TEXT)],
    [('        ', ACC), ('TypeScript, C, C++, Linux', TEXT)],
    [('also    ', ACC), ('React, Next.js, Go, Docker', TEXT)],
    [('builds  ', ACC), ('web, mobile, AI assistants', TEXT)],
    [('base    ', ACC), ('Türkiye', TEXT)],
]
TYPED = ['ls ~/builds ~/42', './bw-chatbot --ask', 'make && ./minishell']

# file, title, two description lines, tech, links to a public repo?
CARDS = [
    ('bw-chatbot', 'BW Chatbot', ('Ask SAP BW sales data a question in plain', 'language and get the answer back.'),
     'Python, Qdrant, LLM', False),
    ('blipnav', 'BlipNav', ('Real GPS navigation that looks like the', 'map in an open-world game.'),
     'TypeScript, React Native, Mapbox', False),
    ('esnaf-site', 'Esnaf Site', ('Shop owners build their own website from', 'their phone in ten minutes.'),
     'TypeScript, Next.js, PostgreSQL', False),
    ('tikir', 'Tıkır', ('Every subscription on one screen, with', 'the next charge and the total in lira.'),
     'TypeScript, iOS, Android, web', False),
    ('minishell', 'minishell', ('A small bash: parser, executor, pipes', 'and built-in commands.'), 'C', True),
    ('cub3d', 'cub3D', ('A first-person 3D maze, drawn one ray', 'per screen column.'), 'C, MiniLibX', True),
    ('philosophers', 'Philosophers', ('Five threads, five forks, and nobody', 'is allowed to starve.'),
     'C, threads, mutexes', True),
    ('push-swap', 'push_swap', ('Sorts numbers with two stacks in as few', 'moves as possible.'), 'C', True),
]


# ── drawing helpers ──────────────────────────────────────────────────────────

ADV = .6  # JetBrains Mono: every glyph is 0.6 em wide


class Font:
    def __init__(self, file, key):
        tt = TTFont(os.path.join(ROOT, 'tools', 'fonts', file))
        self.key, self.glyphs, self.cmap = key, tt.getGlyphSet(), tt.getBestCmap()

    def glyph(self, ch):
        if ord(ch) not in self.cmap:
            raise SystemExit(f'the font has no {ch!r}')
        return self.glyphs[self.cmap[ord(ch)]]

    def outline(self, ch):
        pen = SVGPathPen(self.glyphs, ntos=lambda v: str(round(v)))
        self.glyph(ch).draw(pen)
        return pen.getCommands()

    def covers(self, ch, x, y):
        pen = PointInsidePen(self.glyphs, (x, y))
        self.glyph(ch).draw(pen)
        return pen.getResult()


MONO = Font('JetBrainsMono-Regular.ttf', 'm')
BOLD = Font('JetBrainsMono-Bold.ttf', 'b')


def n(v):
    s = f'{v:.2f}'.rstrip('0').rstrip('.')
    return '0' if s in ('', '-0') else s


def rect(x, y, w, h, fill, r=0, extra=''):
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}"{f" rx={chr(34)}{r}{chr(34)}" if r else ""} fill="{fill}" {extra}/>'


def circle(x, y, r, fill, extra=''):
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{fill}" {extra}/>'


def line(d, color=ACC, w=1.6, extra=''):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" {extra}/>'


def icon(name, x, y, size, fill):
    return f'<path transform="translate({n(x)} {n(y)}) scale({size / 24:.4f})" d="{ICONS[name]}" fill="{fill}"/>'


class Doc:
    """One SVG file; every glyph is defined once and reused."""

    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.glyphs, self.extra, self.css, self.body = {}, '', [], []

    def add(self, *parts):
        self.body += parts

    def key(self, font, ch):
        k = f'{font.key}{ord(ch):x}'
        if k not in self.glyphs:
            self.glyphs[k] = font.outline(ch)
        return k

    def cells(self, items, size, fill, font=MONO, attrs=''):
        """Glyphs at free positions: items are (character, x, baseline)."""
        k, rows = size / 1000, {}
        for ch, x, y in items:
            rows.setdefault(y, []).append(f'<use href="#{self.key(font, ch)}" x="{round(x / k)}"/>')
        return f'<g fill="{fill}" {attrs}>' + ''.join(
            f'<g transform="translate(0 {n(y)}) scale({k:g} {-k:g})">{"".join(u)}</g>' for y, u in rows.items()) + '</g>'

    def text(self, s, x, y, size, fill, font=MONO, anchor='start', attrs=''):
        x -= {'start': 0, 'middle': .5, 'end': 1}[anchor] * len(s) * size * ADV
        return self.cells([(c, x + i * size * ADV, y) for i, c in enumerate(s) if c != ' '], size, fill, font, attrs)

    def spans(self, parts, x, y, size):
        out = []
        for part in parts:
            out.append(self.text(part[0], x, y, size, part[1], part[2] if len(part) > 2 else MONO))
            x += len(part[0]) * size * ADV
        return ''.join(out)

    def save(self, file):
        css = ''.join(self.css)
        if css:
            css = f'<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
        defs = ''.join(f'<path id="{k}" d="{d}"/>' for k, d in self.glyphs.items())
        out = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
               f'height="{self.h}" role="img"><title>{html.escape(self.title)}</title>{css}<defs>{defs}{self.extra}</defs>'
               f'{"".join(self.body)}</svg>\n')
        with open(os.path.join(OUT, file), 'w') as fh:
            fh.write(out)
        print(f'{file:22}{len(out) / 1024:6.1f} KB')


BLINK = '.cur{animation:blink 1.06s steps(1) infinite}@keyframes blink{50%{opacity:0}}'


# ── hero: the name, written in the source code of minishell ──────────────────

HERO_CSS = """
.rn{animation:fall linear infinite}@keyframes fall{from{transform:translateY(-260px)}to{transform:translateY(HEIGHTpx)}}
.sweep{animation:sweep 6s cubic-bezier(.5,0,.3,1) infinite}@keyframes sweep{0%,25%{transform:translateX(0)}80%,100%{transform:translateX(WIDTHpx)}}
.gr,.gc,.jit{animation:7s steps(1,end) 2.5s infinite}.gr,.gc{opacity:0}.gr{animation-name:gr}.gc{animation-name:gc}.jit{animation-name:jit}
@keyframes gr{0%{opacity:.6;transform:translate(-9px,0)}1%{transform:translate(6px,-2px)}2%{opacity:.6;transform:translate(-4px,2px)}3%{opacity:.55;transform:translate(10px,0)}4%{opacity:0}52%{opacity:.55;transform:translate(-6px,0)}53%,100%{opacity:0}}
@keyframes gc{0%{opacity:.6;transform:translate(9px,0)}1%{transform:translate(-6px,2px)}2%{opacity:.6;transform:translate(4px,-2px)}3%{opacity:.55;transform:translate(-10px,0)}4%{opacity:0}52%{opacity:.55;transform:translate(6px,0)}53%,100%{opacity:0}}
@keyframes jit{0%{transform:translate(4px,0)}1%{transform:translate(-3px,0)}2%{transform:translate(2px,0)}3%,100%{transform:none}}
"""


def hero(file, w, h, size, x0, lines, inner, outer, role_size):
    d = Doc(w, h, f'Burak Yılmaz, {ROLE}')
    d.css.append(HERO_CSS.replace('HEIGHT', str(h + 20)).replace('WIDTH', str(w * 2)) + BLINK)
    k = size / 1000

    def inside(x, y):
        for word, base in zip(NAME, lines):
            i = math.floor((x - x0) / (size * ADV))
            if 0 <= i < len(word) and base - size * .78 < y < base + size * .03:
                return BOLD.covers(word[i], (x - x0 - i * size * ADV) / k, (base - y) / k)
        return False

    def code(cell, lead, keep, start):
        out, i, y = [], start, lead
        while y < h + lead:
            x = -1.0
            while x < w:
                ch = SOURCE[i % len(SOURCE)]
                if ch != ' ' and keep(x, y, cell * ADV, cell):
                    out.append((ch, x, y))
                i, x = i + 1, x + cell * ADV
            y += lead
        return out

    def touches(x, y, cw, ch):
        return any(inside(x + cw * a, y - ch * b) for a, b in ((.5, .35), (.1, .1), (.9, .1), (.1, .7), (.9, .7)))

    def clear(x, y, cw, ch):
        return not all(inside(x + cw * a, y - ch * b) for a, b in ((.1, .1), (.9, .7), (.5, .35)))

    letters = ''.join(f'<path transform="translate({n(x0 + i * size * ADV)} {y}) scale({k:g} {-k:g})" d="{BOLD.outline(c)}"/>'
                      for word, y in zip(NAME, lines) for i, c in enumerate(word))
    d.extra += (f'<g id="nm">{letters}</g><clipPath id="in">{letters}</clipPath><clipPath id="fr"><rect width="{w}" height="{h}" rx="12"/></clipPath>'
                f'<linearGradient id="sw"><stop offset="0" stop-color="{ACC}" stop-opacity="0"/><stop offset=".8" stop-color="{ACC}" stop-opacity=".75"/>'
                f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                f'<linearGradient id="fd" x2="0" y2="1"><stop offset="0" stop-color="{BG}"/><stop offset=".22" stop-color="{BG}" stop-opacity="0"/>'
                f'<stop offset=".72" stop-color="{BG}" stop-opacity="0"/><stop offset=".95" stop-color="{BG}"/></linearGradient>')

    rnd, rain, x = random.Random(5), [], 0.0
    while x < w:
        drop, rows = [], rnd.randint(7, 14)
        for i in range(rows):
            drop.append((rnd.choice('0123456789abcdef{}();*&'), x, (i + 1) * outer * 1.3, .1 + .75 * (i / rows) ** 2))
        body = ''.join(d.cells([(c, a, b)], outer, ACC, attrs=f'opacity="{o:.2f}"') for c, a, b, o in drop[:-1])
        body += d.cells([drop[-1][:3]], outer, '#fff')
        rain.append(f'<g class="rn" style="animation-duration:{rnd.uniform(4.5, 10):.1f}s;animation-delay:-{rnd.uniform(0, 10):.1f}s">{body}</g>')
        x += outer * ADV * rnd.choice((3, 4, 5))

    ry = h - 26
    d.add('<g clip-path="url(#fr)">', rect(0, 0, w, h, BG),
          d.cells(code(outer, outer * 1.3, clear, 0), outer, '#0c4a34'), ''.join(rain), rect(0, 0, w, h, 'url(#fd)'),
          f'<g class="jit"><use href="#nm" fill="#04140e" stroke="{ACC}" stroke-opacity=".16" stroke-width="{n(16 / k / 12)}"/>'
          f'<use href="#nm" fill="{ACC}" fill-opacity=".14"/>'
          f'<g clip-path="url(#in)">{d.cells(code(inner, inner * 1.08, touches, 1700), inner, PALE, BOLD)}'
          f'{rect(-w, 0, w * .7, h, "url(#sw)", 0, """class="sweep" """)}</g>'
          f'<use href="#nm" fill="none" stroke="{ACC}" stroke-width="{n(1.6 / k)}"/></g>',
          f'<use href="#nm" class="gr" fill="#ff2a4f"/><use href="#nm" class="gc" fill="{CYAN}"/>',
          d.spans([('> ', ACC, BOLD), (ROLE, WHITE, BOLD)], x0 + 2, ry, role_size),
          rect(x0 + 2 + (len(ROLE) + 2) * role_size * ADV + 4, ry - role_size * .82, role_size * ADV, role_size * 1.06, ACC, 0, 'class="cur"'))
    d.add('</g>', rect(.5, .5, w - 1, h - 1, 'none', 11.5, f'stroke="{ACC}" stroke-opacity=".4"'))
    d.save(file)


# ── neofetch ─────────────────────────────────────────────────────────────────

def stepped(attr, frames, total, fmt=n):
    times = sorted(frames)
    return (f'<animate attributeName="{attr}" dur="{n(total)}s" repeatCount="indefinite" calcMode="discrete" '
            f'values="{";".join(fmt(frames[t]) for t in times)}" keyTimes="{";".join(f"{t / total:.5f}" for t in times)}"/>')


def prompt(d, x, y, size, uid):
    """An idle prompt that keeps typing and erasing the commands in TYPED."""
    cw, rnd = size * ADV, random.Random(3)
    head = [(HOST, ACC, BOLD), (':', TEXT), ('~', CYAN, BOLD), ('$ ', TEXT)]
    sx = x + sum(len(p[0]) for p in head) * cw
    t, cursor, clips, lines = 0.0, {0.0: sx}, [{0.0: 0} for _ in TYPED], []
    for i, cmd in enumerate(TYPED):
        t += .8
        for j in range(len(cmd)):
            t += rnd.uniform(.05, .13)
            clips[i][t], cursor[t] = (j + 1) * cw + 1, sx + (j + 1) * cw
        t += 2
        clips[i][t], cursor[t] = 0, sx
    for i, cmd in enumerate(TYPED):
        d.extra += f'<clipPath id="{uid}{i}"><rect x="{n(sx)}" y="{n(y - size)}" width="0" height="{n(size * 1.5)}">{stepped("width", clips[i], t)}</rect></clipPath>'
        lines.append(f'<g clip-path="url(#{uid}{i})">{d.text(cmd, sx, y, size, WHITE)}</g>')
    return (d.spans(head, x, y, size) + ''.join(lines)
            + f'<rect class="cur" x="{n(sx)}" y="{n(y - size * .88)}" width="{n(cw)}" height="{n(size * 1.16)}" fill="{ACC}">{stepped("x", cursor, t)}</rect>')


def neofetch(file, w, h, size, lh, info, logo, ix, iy):
    d = Doc(w, h, 'neofetch: ' + '; '.join(' '.join(''.join(p[0] for p in row).split()) for row in info))
    lx, ly, ls = logo
    d.css.append(BLINK + f'.sh{{animation:sh 5s ease-in-out infinite}}@keyframes sh{{0%,20%{{transform:translateY(0)}}75%,100%{{transform:translateY({n(ls * 2.4)}px)}}}}')
    d.extra += (f'<clipPath id="fr"><rect width="{w}" height="{h}" rx="12"/></clipPath>'
                f'<clipPath id="lg"><path transform="translate({lx} {ly}) scale({ls / 24:.4f})" d="{ICONS["42"]}"/></clipPath>'
                f'<linearGradient id="sg" x2="0" y2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity="0"/><stop offset=".9" stop-color="{CYAN}" stop-opacity=".8"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient>'
                f'<radialGradient id="top" cx=".5" cy="0" r="1"><stop offset="0" stop-color="{ACC}" stop-opacity=".07"/><stop offset="1" stop-color="{ACC}" stop-opacity="0"/></radialGradient>')
    cell, chars, i = 9, [], 600
    for r in range(int(ls / 10) + 2):
        for c in range(int(ls / (cell * ADV)) + 1):
            if SOURCE[i] != ' ':
                chars.append((SOURCE[i], lx + c * cell * ADV, ly + r * 10))
            i += 1
    d.add('<g clip-path="url(#fr)">', rect(0, 0, w, h, BG), rect(0, 0, w, h, 'url(#top)'), rect(0, 0, w, 34, '#10161c'), rect(0, 34, w, 1, '#1d2730'),
          circle(20, 17, 5.5, '#ff5f57'), circle(39, 17, 5.5, '#febc2e'), circle(58, 17, 5.5, '#28c840'),
          d.text(f'{HOST}: ~', w / 2, 21.5, 13, MUTED, MONO, 'middle'),
          d.spans([(HOST, ACC, BOLD), (':', TEXT), ('~', CYAN, BOLD), ('$ ', TEXT), ('neofetch', WHITE)], 20, 62, size),
          f'<g clip-path="url(#lg)">{rect(lx, ly, ls, ls, ACC, 0, """fill-opacity=".3" """)}{d.cells(chars, cell, ACC, BOLD)}'
          f'{rect(lx, ly - ls * .9, ls, ls * .9, "url(#sg)", 0, """class="sh" """)}</g>',
          f'<path transform="translate({lx} {ly}) scale({ls / 24:.4f})" d="{ICONS["42"]}" fill="none" stroke="{ACC}" stroke-width="{n(1.5 * 24 / ls)}"/>',
          d.spans([('burak', ACC, BOLD), ('@', TEXT), ('ropnez', ACC, BOLD)], ix, iy, size), line(f'M{ix} {iy + 10}h{n(len(HOST) * size * ADV)}', DIM, 1.2))
    for r, row in enumerate(info):
        d.add(d.spans([(row[0][0], ACC, BOLD)] + row[1:], ix, iy + 12 + (r + 1) * lh, size))
    by = iy + 12 + len(info) * lh + 14
    for c, col in enumerate(('#0f3d2c', SOFT, '#00b56f', ACC, PALE, CYAN, '#ff2a4f')):
        d.add(rect(ix + c * 26, by, 26, 14, col))
    d.add(prompt(d, 20, h - 20, size, 'p'), '</g>', rect(.5, .5, w - 1, h - 1, 'none', 11.5, f'stroke="{ACC}" stroke-opacity=".4"'))
    d.save(file)


# ── cards: each one is a small program running in a pane (art area 16,26 – 394,152) ──

def art_bw_chatbot(d):
    d.css.append('.b{transform-box:fill-box;transform-origin:0 50%;animation:b 7s cubic-bezier(.2,.8,.2,1) infinite}'
                 '@keyframes b{0%,10%{transform:scaleX(0)}28%,94%{transform:none}100%{transform:scaleX(0)}}')
    out = [d.spans([('> ', ACC, BOLD), ('what sold best this month?', WHITE)], 24, 50, 14)]
    for i, (name, w) in enumerate((('product A', 128), ('product B', 262), ('product C', 176), ('product D', 84))):
        y, top = 78 + i * 21, w == 262
        out.append(d.text(name, 24, y, 13, CYAN if top else TEXT, BOLD if top else MONO))
        out.append(f'<g class="b" style="animation-delay:{i * .12 - 3:.2f}s">'
                   + ''.join(rect(108 + c * 10.5, y - 11, 8.5, 13, CYAN if top else SOFT) for c in range(int(w / 10.5))) + '</g>')
    return ''.join(out)


def art_blipnav(d):
    route = 'M42 112H160Q166 112 166 106V80Q166 74 172 74H284Q290 74 290 68V50Q290 44 296 44H352'
    d.css.append(f'.nav{{offset-path:path("{route}");offset-rotate:auto;offset-distance:46%;animation:nav 9s ease-in-out -4s infinite}}'
                 '@keyframes nav{0%,4%{offset-distance:0%}88%,100%{offset-distance:100%}}'
                 '.rad{transform-origin:205px 88px;animation:rad 5s linear infinite}@keyframes rad{to{transform:rotate(360deg)}}'
                 '.bl{animation:bl 5s linear infinite}@keyframes bl{0%{opacity:1}60%,96%{opacity:.25}}')
    grid = ''.join(f'M{x} -40V200' for x in range(-20, 460, 62)) + ''.join(f'M-40 {y}H460' for y in (6, 44, 74, 112, 150))
    sweep = ''.join(f'<path d="M205 88L{n(205 + 240 * math.cos(math.radians(-a)))} {n(88 + 240 * math.sin(math.radians(-a)))}'
                    f'A240 240 0 0 0 {n(205 + 240 * math.cos(math.radians(-a - 5)))} {n(88 + 240 * math.sin(math.radians(-a - 5)))}z" '
                    f'fill="{ACC}" opacity="{.26 * (1 - a / 75) ** 1.5:.3f}"/>'.replace('0 0 0 ', '0 0 0 ') for a in range(0, 75, 5))
    blips = ''.join(circle(x, y, 4.5, ACC, f'class="bl" style="animation-delay:-{5 - (math.degrees(math.atan2(y - 88, x - 205)) % 360) / 72:.2f}s"')
                    for x, y in ((112, 58), (254, 128), (338, 98), (70, 138)))
    return ('<g transform="translate(0 16) rotate(-5 205 72)">' + line(grid, '#0f5038', 9) + line(grid, '#081511', 6.5) + '</g>'
            + ''.join(circle(205, 88, r, 'none', f'stroke="{ACC}" stroke-opacity=".28"') for r in (34, 72, 112, 156))
            + line('M205 20V156M16 88H394', ACC, 1, 'opacity=".22"') + f'<g class="rad">{sweep}</g>'
            + '<g transform="translate(0 16) rotate(-5 205 72)">' + line(route, CYAN, 4.5, 'stroke-linecap="round"')
            + circle(352, 44, 9, 'none', f'stroke="{CYAN}" stroke-width="2"') + circle(352, 44, 3.5, CYAN)
            + f'<path class="nav" d="M13 0-9-9-4 0-9 9z" fill="#fff" stroke="{BG}" stroke-width="2.5" stroke-linejoin="round"/></g>' + blips)


def art_esnaf_site(d):
    d.css.append('.p{animation:p 8s steps(1) infinite}@keyframes p{0%{opacity:0}8%,94%{opacity:1}}'
                 '.fl{animation:fl .8s linear infinite}@keyframes fl{to{stroke-dashoffset:-12}}')

    def pop(i, s):
        return f'<g class="p" style="animation-delay:{i * .5 - 5:.1f}s">{s}</g>'
    out = [rect(40, 34, 76, 150, BG, 11, f'stroke="{ACC}" stroke-width="1.8"'), line('M68 41H88', ACC, 2.4, 'stroke-linecap="round"')]
    for i, word in enumerate(('name', 'photo', 'price', 'hours')):
        y = 66 + i * 23
        out += [d.text(word, 49, y, 12, TEXT), rect(94, y - 9, 11, 11, 'none', 2, f'stroke="{SOFT}" stroke-width="1.4"'),
                pop(i, rect(96.5, y - 6.5, 6, 6, CYAN))]
    out += [line('M126 92H170', CYAN, 3, 'class="fl" stroke-dasharray="6 6"'), line('M172 85l8 7-8 7', CYAN, 2.4)]
    out.append(rect(192, 38, 186, 130, '#081511', 4, f'stroke="{ACC}" stroke-width="1.8"'))
    s = 186 / 9
    out.append(pop(0, ''.join(f'<path d="M{n(192 + i * s)} 38h{n(s)}v15a{n(s / 2)} {n(s / 2)} 0 0 1-{n(s)} 0z" fill="{ACC if i % 2 == 0 else "#0b2e21"}" '
                              f'stroke="{ACC}" stroke-width="1.2"/>' for i in range(9))))
    for i in range(3):
        x = 204 + i * 56
        out.append(pop(1, rect(x, 78, 48, 40, '#0b2e21', 2, f'stroke="{ACC}" stroke-width="1.4"')
                       + line(f'M{x + 6} 112l12-16 9 10 6-6 9 12z', ACC, 1.4) + circle(x + 37, 88, 3.4, ACC)))
        out.append(pop(2, rect(x, 125, 20 + i * 4, 5, CYAN)))
    out.append(pop(3, d.text('open 09-19', 204, 146, 12, PALE)))
    return ''.join(out)


def art_tikir(d):
    d.css.append('.day{animation:' + 'day 15.5s steps(1) infinite}@keyframes day{'
                 + ''.join(f'{n(i * 100 / 31)}%{{transform:translate({(i % 7) * 22}px,{(i // 7) * 22}px)}}' for i in range(31)) + '}'
                 '.pay{animation:pay 2s ease-in-out infinite}@keyframes pay{50%{opacity:.55}}')
    out, due = [], {4, 11, 12, 20, 27}
    for i in range(31):
        x, y = 28 + (i % 7) * 22, 40 + (i // 7) * 22
        out.append(rect(x, y, 17, 17, CYAN if i in due else '#0c2f22', 2, f'class="pay" style="animation-delay:-{i * .3:.1f}s"' if i in due else ''))
    out.append(f'<g class="day">{rect(26, 38, 21, 21, "none", 3, f"""stroke="{WHITE}" stroke-width="2" """)}</g>')
    for i, (cur, w) in enumerate((('TRY', 9), ('USD', 5), ('EUR', 7))):
        y = 54 + i * 23
        out.append(d.text(cur, 206, y, 14, ACC, BOLD))
        out += [rect(242 + c * 9.5, y - 11, 7.5, 12, SOFT) for c in range(w)]
    out += [line('M206 110H384', SOFT, 1.4), d.text('total', 206, 132, 14, WHITE, BOLD), d.text('in TRY', 384, 132, 14, CYAN, BOLD, 'end')]
    return ''.join(out)


def art_minishell(d):
    """What the pipeline really does: list files, keep the .c ones, count them."""
    files = ['main.c', 'README', 'exec.c', 'Makefile', 'parser.c']
    d.css.append('.o{animation:o 8s steps(1) infinite}@keyframes o{0%{opacity:0}4%,95%{opacity:1}}')
    out = [d.text('ls', 28, 50, 15, WHITE, BOLD), d.text('grep .c', 158, 50, 15, WHITE, BOLD), d.text('wc -l', 314, 50, 15, WHITE, BOLD)]
    out += [d.text('|', x, 51, 19, CYAN, BOLD) for x in (124, 276)]
    hit = 0
    for i, f in enumerate(files):
        keep = f.endswith('.c')
        out.append(f'<g class="o" style="animation-delay:{i * .35 - 5:.2f}s">{d.text(f, 28, 76 + i * 17, 13, ACC if keep else DIM)}</g>')
        if keep:
            out.append(f'<g class="o" style="animation-delay:{i * .35 - 4.7:.2f}s">{d.text(f, 158, 76 + hit * 17, 13, ACC)}</g>')
            hit += 1
    out.append(f'<g class="o" style="animation-delay:-2.9s">{d.text(str(hit), 314, 124, 62, CYAN, BOLD)}</g>')
    return ''.join(out)


def art_cub3d(d):
    """A real raycaster: one full turn, rendered in advance as a strip of dithered frames."""
    grid = ['1111111111', '1000100001', '1000001001', '1010000001', '1000001001', '1001000001', '1111111111']
    px, py, cols, frames, cw, view_w = 4.7, 3.5, 54, 40, 7, 378
    fov = math.radians(68)

    def cast(a):
        dx, dy = math.cos(a) or 1e-9, math.sin(a) or 1e-9
        mx, my, sx, sy = int(px), int(py), (1 if dx > 0 else -1), (1 if dy > 0 else -1)
        ddx, ddy = abs(1 / dx), abs(1 / dy)
        tx, ty = (mx + 1 - px if dx > 0 else px - mx) * ddx, (my + 1 - py if dy > 0 else py - my) * ddy
        while True:
            if tx < ty:
                dist, tx, mx, side = tx, tx + ddx, mx + sx, 0
            else:
                dist, ty, my, side = ty, ty + ddy, my + sy, 1
            if grid[my][mx] == '1':
                return dist, side

    # four fills from solid to sparse, like the shade blocks of a text screen
    dots = [[(0, 0), (3, 0), (0, 3), (3, 3)], [(0, 0), (3, 3)], [(0, 0)]]
    d.extra += '<clipPath id="vw"><rect x="16" y="26" width="378" height="126"/></clipPath>'
    for i, on in enumerate(dots):
        d.extra += (f'<pattern id="q{i + 1}" width="6" height="6" patternUnits="userSpaceOnUse">'
                    + ''.join(rect(a, b, 2.2, 2.2, ACC) for a, b in on) + '</pattern>')
    fills = ['#00b872', 'url(#q1)', 'url(#q2)', 'url(#q3)']
    film = []
    for f in range(frames):
        a, paths = 2 * math.pi * f / frames, ['', '', '', '']
        for c in range(cols):
            off = math.atan((2 * (c + .5) / cols - 1) * math.tan(fov / 2))
            dist, side = cast(a + off)
            half = min(63, max(6, round(88 / (dist * math.cos(off)) / 3) * 3))
            shade = min(3, (0 if dist < 1.5 else 1 if dist < 3 else 2) + side)
            paths[shade] += f'M{f * view_w + c * cw} {63 - half}h{cw}v{half * 2}h-{cw}z'
        film += [f'<path d="{p}" fill="{fl}"/>' for p, fl in zip(paths, fills) if p]
    floor = ''.join(line(f'M16 {y}H394', ACC, 1, f'opacity="{o}"') for y, o in ((104, .1), (112, .16), (123, .22), (138, .3)))
    d.css.append(f'.film{{animation:film 10s steps({frames}) infinite}}@keyframes film{{to{{transform:translateX({-frames * view_w}px)}}}}'
                 f'.look{{transform:translate(OX,OY);animation:look 10s steps({frames}) infinite}}'
                 '@keyframes look{from{transform:translate(OX,OY)}to{transform:translate(OX,OY) rotate(360deg)}}'
                 .replace('OX', f'{26 + px * 7}px').replace('OY', f'{n(36 + py * 7)}px'))
    out = [f'<g clip-path="url(#vw)">{floor}<g transform="translate(16 26)"><g class="film">{"".join(film)}</g></g></g>',
           rect(21, 31, 79, 58, BG, 2, f'stroke="{ACC}" stroke-opacity=".6"')]
    for y, row in enumerate(grid):
        out += [rect(26 + x * 7, 36 + y * 7, 6, 6, SOFT) for x, v in enumerate(row) if v == '1']
    out.append(f'<g class="look"><path d="M0 0 14-9V9z" fill="{CYAN}" opacity=".5"/>{circle(0, 0, 2.8, CYAN)}</g>')
    return ''.join(out)


def art_philosophers(d):
    """Thread timeline; the schedule never lets two neighbours eat at once."""
    slot, order = 34, ('eat', 'sleep', 'think', 'eat', 'sleep')
    for p in range(5):
        eating = [i for i in range(5) if order[(p - i) % 5] == 'eat']
        assert len(eating) == 2 and (eating[0] - eating[1]) % 5 not in (1, 4)
    d.css.append(f'.tl{{animation:tl 7s linear infinite}}@keyframes tl{{to{{transform:translateX({-5 * slot}px)}}}}')
    d.extra += '<clipPath id="vw"><rect x="48" y="26" width="340" height="126"/></clipPath>'
    bars = []
    for i in range(5):
        for p in range(16):
            what, x, y = order[(p - i) % 5], 48 + p * slot, 36 + i * 18
            style = {'eat': (CYAN, ''), 'sleep': (SOFT, ''), 'think': ('none', f'stroke="{SOFT}" stroke-width="1.4"')}[what]
            bars.append(rect(x + 1, y, slot - 3, 13, style[0], 1, style[1]))
    names = ''.join(d.text(str(i + 1), 28, 47 + i * 18, 13, ACC, BOLD) for i in range(5))
    legend = ''
    for x, word, c in ((48, 'eat', CYAN), (112, 'sleep', SOFT), (192, 'think', 'none')):
        legend += rect(x, 135, 10, 10, c, 1, f'stroke="{SOFT}" stroke-width="1.4"' if c == 'none' else '') + d.text(word, x + 16, 144.5, 12.5, TEXT)
    return (names + f'<g clip-path="url(#vw)"><g class="tl">{"".join(bars)}</g></g>' + line('M218 30V126', WHITE, 1.4)
            + legend + d.text('0 died', 388, 144.5, 12.5, ACC, BOLD, 'end'))


def art_push_swap(d):
    """Replays a real run: radix sort of 16 numbers with only pb, pa and ra."""
    a, b, states = [9, 4, 14, 1, 11, 6, 15, 3, 8, 12, 0, 13, 5, 10, 2, 7], [], []

    def snap():
        states.append({v: (s, len(st) - 1 - i) for s, st in ((0, a), (1, b)) for i, v in enumerate(st)})
    snap()
    for bit in range(4):
        for _ in range(len(a)):
            if a[0] >> bit & 1:
                a.append(a.pop(0))
            else:
                b.insert(0, a.pop(0))
            snap()
        while b:
            a.insert(0, b.pop(0))
            snap()
    assert a == sorted(a)
    out, last = [d.text('a', 28, 148, 14, ACC, BOLD), d.text('b', 214, 148, 14, ACC, BOLD), line('M46 146H196M232 146H382', SOFT, 1.6)], len(states) - 1

    def move(p):
        return f'translate({p[0] * 186}px,{-p[1] * 7.1:g}px)'
    for v in range(16):
        w, c = 14 + v * 8.6, v / 15
        steps = ''.join(f'{n(3 + 84 * f / last)}%{{transform:{move(st[v])}}}' for f, st in enumerate(states)
                        if not (0 < f < last and states[f - 1][v] == st[v] == states[f + 1][v]))
        d.css.append(f'@keyframes s{v}{{0%{{transform:{move(states[0][v])}}}{steps}98%{{transform:{move(states[-1][v])}}}100%{{transform:{move(states[0][v])}}}}}')
        col = f'#{0:02x}{round(107 + (229 - 107) * c):02x}{round(74 + (255 - 74) * c):02x}'
        out.append(rect(121 - w / 2, 137, w, 5.6, col, 0, f'style="transform:{move(states[-1][v])};animation:s{v} 20s linear -3s infinite"'))
    return ''.join(out)


def card(file, title, lines, tech, linked):
    w, h, top, bottom = 410, 242, 14, 226
    d = Doc(w, h, f'{title}: {" ".join(lines)} {tech}.')
    art = globals()['art_' + file.replace('-', '_')](d)
    d.extra += '<clipPath id="art"><rect x="11" y="16" width="388" height="138"/></clipPath>'
    d.add(rect(0, 0, w, h, BG, 10), f'<g clip-path="url(#art)">{art}</g>', rect(10, 154, 390, 1, ACC, 0, 'opacity=".3"'),
          rect(10, top, 390, bottom - top, 'none', 3, f'stroke="{ACC}" stroke-opacity=".55" stroke-width="1.4"'))

    # titles sit in the border, the way terminal programs draw their panes
    def tab(s, x, y, size, color, font, end=False):
        tw = len(s) * size * ADV
        x -= tw if end else 0
        return rect(x - 7, y - size, tw + 14, size * 1.5, BG) + d.text(s, x, y, size, color, font)
    d.add(tab(title, 28, top + 6, 17, WHITE, BOLD), tab(tech, 28, bottom + 4.5, 13, ACC, MONO))
    if linked:
        d.add(tab('open ↗', 382, top + 5, 13.5, CYAN, BOLD, True))
    d.add(d.text(lines[0], 22, 180, 14, TEXT), d.text(lines[1], 22, 200, 14, TEXT))
    d.save(f'{file}.svg')


# ── links and footer ─────────────────────────────────────────────────────────

def button(file, label, glyph, primary):
    w = round(len(label) * 14 * ADV + 52)
    fill, ink = (ACC, '#03100b') if primary else (BG, WHITE)
    d = Doc(w, 40, label)
    d.add(rect(.7, .7, w - 1.4, 38.6, fill, 4, f'stroke="{ACC}" stroke-opacity=".6" stroke-width="1.4"'),
          glyph(ink if primary else ACC), d.text(label, 39, 25, 14, ink, BOLD))
    d.save(f'{file}.svg')


def footer(file, w):
    d = Doc(w, 50, 'exit')
    d.css.append(BLINK)
    d.add(rect(.5, .5, w - 1, 49, BG, 10, f'stroke="{ACC}" stroke-opacity=".4"'),
          d.spans([(HOST, ACC, BOLD), (':', TEXT), ('~', CYAN, BOLD), ('$ ', TEXT), ('exit', WHITE)], 20, 30, 15),
          rect(20 + 20 * 9 + 4, 16, 9, 18, ACC, 0, 'class="cur"'), d.text('0x2A', w - 20, 30, 14, DIM, MONO, 'end'))
    d.save(file)


def main():
    os.makedirs(OUT, exist_ok=True)
    hero('hero.svg', 824, 452, 206, 41, (196, 372), 10, 13, 20)
    hero('hero-phone.svg', 410, 300, 104, 18, (118, 210), 7.2, 11, 16.5)
    neofetch('neofetch.svg', 824, 336, 15, 25, INFO, (46, 92, 176), 262, 98)
    neofetch('neofetch-phone.svg', 410, 471, 13.3, 23, INFO_PHONE, (135, 76, 140), 20, 226)
    for c in CARDS:
        card(*c)

    def envelope(c):
        return (f'<g fill="none" stroke="{c}" stroke-width="2" stroke-linejoin="round"><rect x="14" y="13" width="18" height="14" rx="2.5"/>'
                '<path d="m15 15.5 8 6 8-6"/></g>')
    button('linkedin', 'LinkedIn', lambda c: icon('linkedin', 14, 11, 18, c), True)
    button('email', 'Email', envelope, False)
    footer('footer.svg', 824)
    footer('footer-phone.svg', 410)


if __name__ == '__main__':
    main()
