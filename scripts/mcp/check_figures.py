"""Render Markdown figures locally at phone and desktop widths for visual review."""
import argparse
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from build_demo import ROOT, note_markdown


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('note', type=Path)
    args = parser.parse_args()
    output = Path(tempfile.mkdtemp(prefix='note-figures-'))
    html = note_markdown(args.note.read_text(encoding='utf-8'))
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.route('https://notebook.invalid/', lambda r: r.fulfill(
            content_type='text/html',
            body='<meta charset="utf-8"><link rel="stylesheet" href="/styles.css">'
                 '<script defer src="/figures.js"></script><script defer src="/labs.js"></script><main class="note-copy">'
                 + html + '</main>'))
        for name in ('styles.css', 'figures.js', 'labs.js', 'figure.html'):
            page.route('https://notebook.invalid/' + name,
                       lambda r: r.fulfill(path=ROOT / 'web' / Path(r.request.url).name))
        for width in (390, 960):
            page.set_viewport_size({'width': width, 'height': 850})
            page.goto('https://notebook.invalid/')
            page.wait_for_function("""() => {
                const frames = [...document.querySelectorAll('.note-figure')];
                return (frames.length || document.querySelector(".lab")) && frames.every(f => f.offsetHeight > 8);
            }""", timeout=20000)
            if page.locator('.lab:not([data-ready])').count():
                raise ValueError('Invalid interactive lab configuration')
            if page.locator('.lab').evaluate_all('xs => xs.some(x => x.scrollWidth > x.clientWidth + 1)'):
                raise ValueError(f'Interactive lab overflows at {width}px')
            path = output / f'{width}.png'
            page.set_viewport_size({"width": width, "height": page.evaluate("document.body.scrollHeight")})
            page.wait_for_timeout(300)
            page.screenshot(path=path, full_page=True)
            print(path)
            for i, frame in enumerate(page.frames[1:], 1):
                if not frame.locator('main svg, main img, main .katex').count():
                    raise ValueError(f'Figure {i} failed at {width}px')
                if frame.locator('main').evaluate(
                    'm => m.scrollWidth > m.clientWidth + 1 || m.scrollHeight > innerHeight + 1'
                ):
                    raise ValueError(f'Figure {i} overflows at {width}px')
        browser.close()


if __name__ == '__main__':
    main()
