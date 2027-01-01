"""Build the public static walkthrough; never read personal Envoy stores."""

import argparse
import json
import os
import re
from html import escape
from string import Template
from urllib.parse import urlparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def note_figure(language, lines):
    """Render a compact flow or count comparison, preserving unknown blocks as text."""
    if language == 'lab':
        raw = '\n'.join(lines)
        return f'<div class="lab" data-lab="{escape(raw)}">Enable JavaScript for this figure.</div>'
    if language == 'system':
        raw = '\n'.join(lines)
        spec = json.loads(raw)
        routes = spec.get('routes') if isinstance(spec, dict) else None
        if not isinstance(routes, list) or not 2 <= len(routes) <= 6:
            raise ValueError("Expected two to six system routes")
        for route in routes:
            if not isinstance(route, dict) or not all(
                isinstance(route.get(k), str) and route[k].strip() and len(route[k]) <= limit
                for k, limit in [('choice', 32), ('input', 48), ('action', 48),
                                 ('output', 48), ('why', 350)]
            ) or type(route.get('loop', False)) is not bool:
                raise ValueError("Invalid system route")
        return f'<div class="system-view" data-system="{escape(raw)}"></div>'
    if language in {'math', 'katex', 'mermaid', 'vega-lite', 'svg'}:
        source = escape('\n'.join(lines))
        return f'<pre class="note-code" data-figure="{language}"><code>{source}</code></pre>'
    if language == 'flow' and 2 <= len(lines) <= 12 and all(line.strip() for line in lines):
        steps = ''.join('<li><span>' + escape(line) + '</span></li>' for line in lines)
        return '<ol class="note-flow">' + steps + '</ol>'
    if language == 'bars' and 1 <= len(lines) <= 12:
        rows = []
        for line in lines:
            match = re.fullmatch(r'(.+?)\s*\|\s*([0-9]{1,9})/([0-9]{1,9})', line)
            if not match:
                break
            label, value, total = match.groups()
            if not 0 <= int(value) <= int(total) or not int(total):
                break
            width = 100 * int(value) / int(total)
            rows.append(f'<div class="score"><span>{escape(label)}</span><strong>{value}/{total}</strong></div>'
                        f'<div class="meter"><span style="width:{width:.3f}%"></span></div>')
        else:
            return '<div class="note-bars">' + ''.join(rows) + '</div>'
    return '<pre class="note-code"><code>' + escape('\n'.join(lines)) + '</code></pre>'


def note_markdown(text):
    """Render the note format: paragraphs, headings, bullets, bold and inline code.

    Escape all source HTML. Keeping this small subset preserves the dependency-free
    public build; source links are rendered separately from checked URL fields.
    """
    def inline(value):
        value = escape(value)
        value = re.sub(r'\*\*([^*\n]+)\*\*', r'<strong>\1</strong>', value)
        return re.sub(r'`([^`\n]+)`', r'<code>\1</code>', value)

    blocks, paragraph, bullets = [], [], []
    code = None

    def flush():
        if paragraph:
            blocks.append('<p>' + inline(' '.join(paragraph)) + '</p>')
            paragraph.clear()
        if bullets:
            blocks.append('<ul>' + ''.join('<li>' + inline(b) + '</li>' for b in bullets) + '</ul>')
            bullets.clear()

    for line in text.splitlines():
        if line.startswith('```'):
            flush()
            if code is None:
                language = line[3:].strip()
                code = []
            else:
                blocks.append(note_figure(language, code))
                code = None
            continue
        if code is not None:
            code.append(line)
            continue
        heading = re.fullmatch(r'(#{1,4})\s+(.+)', line)
        if heading:
            flush()
            level = max(2, len(heading[1]))
            blocks.append(f'<h{level}>' + inline(heading[2]) + f'</h{level}>')
        elif line.startswith('- '):
            if paragraph:
                flush()
            bullets.append(line[2:])
        elif not line.strip():
            flush()
        else:
            if bullets:
                flush()
            paragraph.append(line.strip())
    if code is not None:
        blocks.append('<pre class="note-code"><code>' + escape('\n'.join(code)) + '</code></pre>')
    flush()
    html = '\n'.join(blocks)
    return html


def study_data() -> str:
    """Extract the frozen JSON text without changing its saved bytes."""
    original = (ROOT / "release/qasper-agent-study/studio.html").read_text()
    marker = '<script id="envoybench-data" type="application/json">'
    return original.split(marker, 1)[1].split("</script>", 1)[0]


def study_html() -> str:
    """Use the current viewer with an external, read-only snapshot."""
    template = (ROOT / "benchmarks/envoybench/demo.html").read_text()
    marker = "</head>"
    if template.count(marker) != 1:
        raise ValueError("Studio template must have one head element")
    archive = '<section class="section" id="archive"'
    heading = '<h1 id="archive-heading">QASPER agent results</h1>'
    if template.count(archive) != 1 or template.count(heading) != 1:
        raise ValueError("Studio template must have one results section")
    # The public page explains the study first; the local Studio stays a plain tool.
    story = (ROOT / "web/qasper-story.html").read_text()
    template = template.replace(heading, heading.replace("h1", "h2"), 1)
    template = template.replace(archive, story + archive, 1)
    return template.replace(marker,
        '<meta name="envoybench-snapshot" content="data.json">\n' + marker, 1)


def note_pages(snapshot=None) -> dict[str, str]:
    """Render every selected public record using one shared template."""
    if snapshot is None:
        snapshot = json.loads((ROOT / "web/research.json").read_text())
    template = Template((ROOT / "web/note.html").read_text())
    pages = {}
    public_by_id = {r["id"]: r for r in snapshot["entries"] if isinstance(r["id"], str)}
    for entry in snapshot["entries"]:
        identity = entry["id"]
        if not isinstance(identity, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", identity):
            raise ValueError("Unsafe public note ID")
        if identity in pages:
            raise ValueError("Duplicate public note ID")
        fields = {key: escape(entry[key], quote=True) for key in
                  ("title", "summary", "status", "source_label")}
        fields["date"] = escape(entry["date"] or "Date not recorded")
        fields["kind"] = "Experiment journal" if entry["kind"] == "Experiment" else "Reading notes"
        fields['my_take'] = ('<section class="personal-take"><h2>My take</h2>'
                             + note_markdown(entry['my_take']) + '</section>') if entry.get('my_take') else ''
        related = [public_by_id[i] for i in entry.get('related_notes', []) if i in public_by_id and i != identity]
        fields['related'] = ('<section class="related-posts"><h2>Related reading</h2><ul>'
                             + ''.join('<li><a href="../' + escape(r['id'], quote=True) + '/">'
                                       + escape(r['title']) + '</a></li>' for r in related)
                             + '</ul></section>') if related else ''
        for key in ("detail", "next_check"):
            fields[key] = note_markdown(entry[key])
        url = entry.get("source_url")
        if url == "case-study/":
            url = "../../case-study/"
        elif url:
            parsed = urlparse(url)
            if parsed.scheme != "https" or not parsed.netloc:
                raise ValueError("Public source URL must be HTTPS")
        fields["source"] = ('<p><a href="' + escape(url, quote=True) + '">'
                            + fields["source_label"] + '</a></p>') if url else (
                                '<p>' + fields["source_label"] + '</p>')
        fields["receipt"] = ('<details><summary>Memory record</summary><code>'
                             + escape(entry["memory_id"]) + '</code></details>') if entry.get("memory_id") else ""
        pages[identity] = template.substitute(fields)
    return pages


def build(output: Path, *, snapshot=None) -> None:
    output = output.resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError("Output must be a new or empty directory")
    pages = note_pages(snapshot)
    output.mkdir(parents=True, exist_ok=True)
    for name in ("ridge.svg", "city-live.svg", "beach.jpg", "favicon.svg", "favicon.ico", "figure.html", "figures.js", "labs.js", "mcp-demo.js", "index.html", "styles.css", "app.js", "research.json", "research.js"):
        shutil.copyfile(ROOT / "web" / name, output / name)
    if snapshot is not None:
        (output / "research.json").write_text(json.dumps(snapshot, ensure_ascii=False))
    entries = json.loads((output / "research.json").read_text())["entries"]
    links = "".join(
        f'<article class="dispatch"><h3><a href="notes/{entry["id"]}/">{escape(entry["title"])}</a></h3>'
        f'<p>{escape(entry["summary"])}</p></article>'
        for entry in sorted(entries, key=lambda item: item["date"] or "", reverse=True)
    )
    index = output / "index.html"
    index.write_text(index.read_text().replace("<!--note-index-->", links))
    for identity, html in pages.items():
        directory = output / "notes" / identity
        directory.mkdir(parents=True)
        (directory / "index.html").write_text(html)
    admin = os.getenv("NOTEBOOK_ADMIN_ORIGIN", "")
    if admin and not re.fullmatch(r"https://[a-z0-9.-]+(?::[0-9]+)?", admin):
        raise ValueError("NOTEBOOK_ADMIN_ORIGIN must be a dedicated HTTPS origin")
    link = (f'<a href="{admin}/admin/">Continue with GitHub</a>' if admin else
            '<p>Remote editing has not been configured.</p>')
    (output / "admin").mkdir()
    (output / "admin/index.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="robots" content="noindex"><meta name="referrer" content="no-referrer">'
        '<title>Private editor · Research Second Brain</title><link rel="stylesheet" href="../styles.css">'
        '<main class="note-page"><article><a class="wordmark" href="../">Research Second Brain</a>'
        '<h1>Private editor</h1>' + link + '</article></main></html>')
    (output / "about").mkdir()
    shutil.copyfile(ROOT / "web/about.html", output / "about/index.html")
    demo = ROOT / "release/hackathon-research-mcp/demo.json"
    shutil.copyfile(demo, output / "demo.json")
    study = output / "case-study"
    study.mkdir()
    (study / "index.html").write_text(study_html())
    (study / "data.json").write_text(study_data())
    shutil.copyfile(ROOT / "release/qasper-agent-study/rl.html", study / "rl.html")
    # Keep the previous RL and recorded-demo URLs usable.
    shutil.copyfile(study / "rl.html", output / "rl.html")
    legacy = output / "research-mcp"
    legacy.mkdir()
    shutil.copyfile(demo, legacy / "demo.json")
    shutil.copyfile(ROOT / "web/recorded.html", legacy / "index.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "out/envoy-site")
    args = parser.parse_args()
    try:
        build(args.output)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"Built static Envoy demo: {args.output.resolve()}")
