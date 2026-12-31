"""Bake note figures into a built site so visitors need no third-party scripts."""
import argparse
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

FIGURE = re.compile(r'<pre class="note-code" data-figure="([a-z-]+)"><code>.*?</code></pre>', re.S)


def render(site):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 500, 'height': 900}, device_scale_factor=2)
        for asset in ('figure.html', 'figures.js'):
            page.route('https://notebook.invalid/' + asset,
                       lambda r: r.fulfill(path=site / Path(r.request.url).name))
        page.route('https://notebook.invalid/', lambda r: r.fulfill(
            content_type='text/html', body='<meta charset="utf-8"><style>body{margin:0;background:#ddecff}iframe{width:100%;border:0;display:block}</style>'
            '<script defer src="/figures.js"></script>' + markup))
        for note in sorted(site.glob('notes/*/index.html')):
            html = note.read_text()
            matches = list(FIGURE.finditer(html))
            if not matches:
                continue
            cover = False
            for i, match in enumerate(matches):
                markup = match[0]
                page.goto('https://notebook.invalid/')
                page.wait_for_function("""() => {
                    const f = document.querySelector('iframe');
                    return f && f.style.height && f.offsetHeight > 8;
                }""", timeout=20000)
                frame = page.locator('iframe')
                kind = match[1]
                content = frame.content_frame
                if not content.locator('main svg, main img, main .katex').count():
                    raise ValueError(f'Failed to render {note} figure {i}')
                if content.locator('main').evaluate(
                    'm => m.scrollWidth > m.clientWidth + 1 || m.scrollHeight > innerHeight + 1'
                ):
                    raise ValueError(f'Clipped figure in {note} at {i}')
                name = f'figure-{i}.png'
                if not cover and kind in ('mermaid', 'svg', 'vega-lite'):
                    name = 'cover.png'
                    cover = True
                frame.screenshot(path=note.parent / name)
                label = {'mermaid': 'Diagram', 'svg': 'Illustration', 'vega-lite': 'Chart'}.get(kind, 'Equation')
                html = html.replace(match[0], f'<img class="print-figure" src="{name}" alt="{label}">'
                                    f'<details><summary>View {label.lower()} source</summary>'
                                    + match[0].replace('data-figure=', 'data-source=') + '</details>', 1)
            note.write_text(html)
        index = site / 'index.html'
        index.write_text(index.read_text().replace('<body>', '<body data-static-figures>'))
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('site', type=Path)
    render(parser.parse_args().site)
