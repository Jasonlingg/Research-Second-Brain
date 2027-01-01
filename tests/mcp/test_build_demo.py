"""The public demo ships only explicit public inputs and keeps saved evidence intact."""

import json
from html import escape

import pytest

from scripts.mcp import build_demo
from scripts.mcp.build_demo import ROOT, build, study_html, study_data, note_pages


def test_note_markdown_has_structure_without_executable_source_html():
    from scripts.mcp.build_demo import note_markdown
    rendered = note_markdown('## Patterns\n\n### Router\n\nA **decision** happens here.\n\n- First\n- Second\n\n<script>alert(1)</script>')
    assert '<h2>Patterns</h2>' in rendered
    assert '<h3>Router</h3>' in rendered
    assert '<strong>decision</strong>' in rendered
    assert '<ul><li>First</li><li>Second</li></ul>' in rendered
    assert '<script>' not in rendered
    assert '&lt;script&gt;' in rendered


def test_public_site_keeps_saved_receipts_and_study_data(tmp_path):
    output = tmp_path / "site"
    build(output)
    assert (output / "demo.json").read_bytes() == (
        ROOT / "release/hackathon-research-mcp/demo.json").read_bytes()
    assert (output / "research.json").read_bytes() == (ROOT / "web/research.json").read_bytes()
    homepage = (output / "index.html").read_text()
    for entry in json.loads((output / "research.json").read_text())["entries"]:
        assert escape(entry["title"]) in homepage
        assert f'notes/{entry["id"]}/' in homepage
    assert 'id="recorded-demo"' not in homepage
    assert 'src="app.js"' not in homepage
    assert 'href="about/"' in homepage
    assert 'href="../research-mcp/"' in (output / "about/index.html").read_text()
    recorded = (output / "research-mcp/index.html").read_text()
    assert 'id="recorded-demo"' in recorded
    assert 'src="../app.js"' in recorded
    assert 'http-equiv="refresh"' not in recorded
    rendered = (output / "case-study/index.html").read_text()
    original = (ROOT / "release/qasper-agent-study/studio.html").read_text()
    marker = '<script id="envoybench-data" type="application/json">'
    assert (output / "case-study/data.json").read_text() == (
        original.split(marker)[1].split("</script>")[0])
    assert (output / "case-study/data.json").read_text() == study_data()
    assert marker not in rendered
    assert '<meta name="envoybench-snapshot" content="data.json">' in rendered
    assert len(rendered.encode()) < 200_000
    assert rendered.count('<h1') == 1 and rendered.index('id="story-title"') < rendered.index('id="archive"')
    assert rendered == study_html()
    assert (output / "case-study/rl.html").read_bytes() == (output / "rl.html").read_bytes()
    expected_notes = {f"notes/{entry['id']}/index.html" for entry in
                      json.loads((ROOT / 'web/research.json').read_text())['entries']}
    assert {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()} == {
        "ridge.svg", "city-live.svg", "beach.jpg", "favicon.svg", "favicon.ico", "figure.html", "figures.js", "labs.js", "mcp-demo.js", "index.html", "about/index.html", "admin/index.html", "styles.css", "app.js", "research.json", "research.js", "demo.json", "case-study/index.html",
        "case-study/rl.html", "case-study/data.json", "rl.html", "research-mcp/index.html", "research-mcp/demo.json",
    } | expected_notes
    for identity, page in note_pages().items():
        assert (output / 'notes' / identity / 'index.html').read_text() == page


def test_builder_does_not_overwrite_an_existing_directory(tmp_path):
    personal = tmp_path / "note.txt"
    personal.write_text("Keep this")
    with pytest.raises(ValueError, match="empty directory"):
        build(tmp_path)
    assert personal.read_text() == "Keep this"


def test_new_records_get_pages_and_content_is_escaped(tmp_path, monkeypatch):
    web = tmp_path / 'web'
    web.mkdir()
    (web / 'note.html').write_bytes((ROOT / 'web/note.html').read_bytes())
    entry = json.loads((ROOT / 'web/research.json').read_text())['entries'][0]
    entry.update(id='new-note', title='<script>alert(1)</script>',
                 detail='Untrusted <img src=x onerror=alert(1)>',
                 source_url='https://example.com/?a="b"')
    (web / 'research.json').write_text(json.dumps({'entries': [entry]}))
    monkeypatch.setattr(build_demo, 'ROOT', tmp_path)
    pages = note_pages()
    assert set(pages) == {'new-note'}
    assert '<script>' not in pages['new-note']
    assert escape(entry['title']) in pages['new-note']
    assert '&lt;img' in pages['new-note']
    assert '&quot;b&quot;' in pages['new-note']
    for bad_id in ('../escape', 'x/y', '', 'a' * 101):
        entry['id'] = bad_id
        (web / 'research.json').write_text(json.dumps({'entries': [entry]}))
        with pytest.raises(ValueError, match='Unsafe'):
            note_pages()
    entry.update(id='safe', source_url='javascript:alert(1)')
    (web / 'research.json').write_text(json.dumps({'entries': [entry]}))
    with pytest.raises(ValueError, match='HTTPS'):
        note_pages()


def test_patterns_remain_readable_sections_with_code_blocks():
    from scripts.mcp.build_demo import note_markdown
    rendered = note_markdown('## Patterns\n\n### One\n\nFirst.\n\n```text\n[A] -> [B]\n```\n\n### Two\n\nSecond.\n\n```text\n<script>\n```\n\n## Context\n\nKeep this outside.')
    assert 'gallery' not in rendered
    assert rendered.count('<h3>') == 2
    assert rendered.count('class="note-code"') == 2
    assert '[A] -&gt; [B]' in rendered
    assert '&lt;script&gt;' in rendered
    assert '<script>' not in rendered
    assert rendered.index('<h3>Two</h3>') < rendered.index('<h2>Context</h2>')
    assert 'note-gallery' not in note_markdown('### One\n\nText\n\n### Two\n\nMore text')


def test_post_take_and_related_links_render_only_selected_records():
    import copy
    entry = copy.deepcopy(json.loads((ROOT / 'web/research.json').read_text())['entries'][0])
    other = dict(entry, id='related-public-note', title='Related public paper')
    entry.update(my_take='My **actual** opinion <script>bad()</script>', related_notes=['related-public-note', 'private-not-selected'])
    page = note_pages({'entries': [entry, other]})[entry['id']]
    assert '<h2>My take</h2>' in page
    assert '<strong>actual</strong>' in page
    assert '<script>bad()' not in page
    assert '../related-public-note/' in page
    assert 'private-not-selected' not in page
    assert '<h2>My take</h2>' not in note_pages({'entries': [other]})[other['id']]


def test_custom_svg_is_escaped_before_isolated_image_rendering():
    source = '<svg onload="alert(1)"><title>Mask</title></svg>'
    rendered = build_demo.note_markdown(f'```svg\n{source}\n```')
    assert 'data-figure="svg"' in rendered
    assert escape(source) in rendered
    assert '<svg' not in rendered


def test_interactive_routes_escape_labels_and_reject_incomplete_paths():
    route = dict(choice='A', input='<script>x</script>', action='Inspect', output='Evidence', why='Example')
    def render(routes):
        return build_demo.note_figure('system', [json.dumps({'routes': routes})])
    assert '<script>' not in render([route, dict(route, choice='B')])
    with pytest.raises(ValueError):
        render([route, {}])
    with pytest.raises(ValueError):
        render([route, dict(route, loop='false')])


def test_public_flow_counts_match_the_recorded_study():
    import re
    entries = json.loads((ROOT / 'web/research.json').read_text())['entries']
    expected = {'qasper-agent-base-v5': [18, 39], 'reader-rl-pilot': [31, 9]}
    for item in entries:
        if item['id'] in expected:
            chart = json.loads(re.search(r'```vega-lite\n(.*?)\n```', item['detail'], re.S)[1])
            counts = [row['n'] for row in chart['data']['values']]
            assert counts == expected.pop(item['id'])
            assert chart['usermeta']['flow'].get('total', sum(counts)) == 40
    assert not expected


def test_lab_examples_pass_through_the_markdown_renderer_as_inert_data():
    import re
    from html import unescape

    guide = (ROOT / '.agents/skills/research-memory/references/visuals.md').read_text()
    rendered = build_demo.note_markdown(guide)
    examples = [json.loads(unescape(raw)) for raw in re.findall(r'data-lab="([^"]+)"', rendered)]
    assert {example['kind'] for example in examples} == {
        'parameters', 'tensor', 'queue', 'loop', 'architecture', 'timeline',
        'power', 'orthogonalize', 'results'
    }
    payload = json.dumps({'title': '"><script>alert(1)</script>'})
    assert '<script>' not in build_demo.note_figure('lab', [payload])


def test_admin_page_only_links_to_the_configured_https_origin(tmp_path, monkeypatch):
    monkeypatch.setenv('NOTEBOOK_ADMIN_ORIGIN', 'https://editor.example.org')
    build(tmp_path / 'site')
    page = (tmp_path / 'site/admin/index.html').read_text()
    assert 'href="https://editor.example.org/admin/"' in page
    assert 'editor.js' not in page
    monkeypatch.setenv('NOTEBOOK_ADMIN_ORIGIN', 'javascript:alert(1)')
    with pytest.raises(ValueError):
        build(tmp_path / 'unsafe')
