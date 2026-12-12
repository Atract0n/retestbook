"""Render the README keyboard tour and example reports from the demo data."""

import html
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from retestbook.book import demo
from retestbook.reports import markdown, public_data, translate
from retestbook.terminal import width
from retestbook.ui import Desk
from retestbook.view import draw

COLOR = dict(faint='#a4b0bf', rule='#3a4858', text='#e1e6eb', bold='#f9f7f1',
             blue='#81d7ff', good='#51dda1', orange='#ff7747', warn='#f4c578', red='#ff856e',
             badge='#121419', tab='#0d1117', focus='#fff9ef', key='#ff915a')
FILL = dict(tab='#eeeae6', badge='#ff6834', focus='#374351')
SCENES = [
    ([], 'Findings'),
    (['2'], '2   Compare'),
    (['/', *'identity', 'enter'], '/   Search'),
    (['enter'], '↵   Inspect'),
    (['esc', 'c', ':', *'rep'], ':   Commands'),
]
PREVIEW_AT = '2026-12-12T12:00:00Z'


def frame(desk, cols, rows):
    for j, spans in enumerate(draw(desk, cols, rows).lines):
        for x, value, style in spans:
            sx, sy = 15 + x * 10, 80 + j * 23
            if style in FILL:
                yield (f'<rect x="{sx}" y="{sy-17}" width="{width(value)*10}" '
                       f'height="22" rx="3" fill="{FILL[style]}"/>')
            if style == 'rule':
                path = f'M{sx} {sy-6}h{len(value)*10}' if len(value) > 1 else f'M{sx+5} {sy-17}v23'
                yield f'<path d="{path}" stroke="#354253"/>'
                continue
            if not value.strip():
                continue
            sx += (len(value) - len(value.lstrip())) * 10
            value = value.strip()
            weight = 'bold' if style in ('bold', 'badge', 'tab', 'focus', 'key') else 'normal'
            yield (f'<text x="{sx}" y="{sy}" textLength="{width(value)*10}" '
                   f'lengthAdjust="spacingAndGlyphs" fill="{COLOR[style]}" '
                   f'font-weight="{weight}">{html.escape(value)}</text>')


def preview(book):
    desk = Desk(book)
    cols, rows = 119, 24
    w, h = cols * 10 + 30, rows * 23 + 75
    yield (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
           'role="img" aria-label="Keyboard tour. Compare rounds, filter, inspect and export.">')
    yield ('<style>.scene{opacity:0}.main{opacity:1}@media (prefers-reduced-motion:no-preference)'
           '{.scene{animation:show 20s linear infinite}@keyframes show{0%,19.99%{opacity:1}'
           '20%,100%{opacity:0}}}</style>')
    yield f'<rect width="{w}" height="{h}" rx="14" fill="#10151c"/>'
    yield '<g font-family="DejaVu Sans Mono,Consolas,monospace" font-size="16.5">'
    yield f'<path d="M0 46h{w}" stroke="#354253"/>'
    yield '<text x="27" y="30" fill="#8995a3">$ python -m retestbook demo</text>'
    for i, (keys, label) in enumerate(SCENES):
        for key in keys:
            desk.handle(key)
        cls = "scene main" if i == 0 else "scene"
        yield f'<g class="{cls}" style="animation-delay:{0 if i == 0 else -20+i*4}s">'
        yield f'<text x="{w-28}" y="30" fill="#ff7747" text-anchor="end">{label}</text>'
        yield from frame(desk, cols, rows)
        yield '</g>'
    yield '</g></svg>'


if __name__ == "__main__":
    docs = ROOT / "docs"
    with patch('retestbook.book.now', return_value=PREVIEW_AT), patch('retestbook.reports.now', return_value=PREVIEW_AT):
        book = demo()
        data = public_data(book, "round-1")
        for filename, lang in (("example.md", "en"), ("exemplo.md", "pt")):
            (docs / filename).write_text(markdown(data, translate(lang)), encoding="utf-8")
        tour = '\n'.join(preview(book)) + '\n'
        (docs / 'assets' / 'desk.svg').write_text(tour, encoding='utf-8')
        book.close()
