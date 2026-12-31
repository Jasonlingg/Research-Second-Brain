import json
from pathlib import Path
from uuid import uuid4

import pytest

from src.mcp.vault_notes import VaultNotes
from scripts.mcp.vault_preview import refresh, ROOT


def note(**changes):
    return dict(title='Encoder runtimes', summary='A private reading note',
                detail='Original source claims, still unreviewed', shared_at='2026-11-23', **changes)


def test_markdown_is_authoritative_and_updates_preserve_shared_date(tmp_path):
    notes = VaultNotes(tmp_path)
    saved = notes.save(note())
    path = Path(saved['path'])
    path.write_text(path.read_text().replace('Original source claims', 'Edited directly in Obsidian'))
    assert 'Edited directly' in notes.scan('Obsidian')['matches'][0]['note']['detail']
    with pytest.raises(ValueError, match='Stale'):
        notes.save(note(), saved['id'], saved['sha256'])
    current = notes.get(saved['id'])
    replacement = note()
    replacement['shared_at'] = '2099-01-01'
    updated = notes.save(replacement, saved['id'], current['sha256'])
    assert updated['note']['shared_at'] == '2026-11-23'
    assert updated['created_at'] == saved['created_at']


def test_search_ranks_partial_matches_and_filters(tmp_path):
    notes = VaultNotes(tmp_path)
    base = dict(summary='s', source_label='Paper')
    muon = notes.save(dict(base, title='Muon optimizer', detail='x ' * 200 + 'matrix orthogonalization', tags=['optimizers'],
                           shared_at='2026-11-01'))
    grpo = notes.save(dict(base, title='GRPO ties', detail='Mentions the Muon optimizer once.', shared_at='2026-12-01'))
    def ids(*args, **kw):
        return [r['id'] for r in notes.search(*args, **kw)['matches']]
    assert ids('what did I write about muon optimizer tricks') == [muon['id'], grpo['id']]
    assert ids('kubernetes') == []
    assert ids('muon', since='2026-11-15') == [grpo['id']]
    assert ids('', until='2026-11-15') == ids(tag='Optimizers') == [muon['id']]
    assert 'orthogonalization' in notes.search('orthogonalization')['matches'][0]['snippet']
    with pytest.raises(ValueError):
        notes.search('muon', since='last week')
    assert 'tags:' not in Path(grpo['path']).read_text()


def test_publication_is_exact_snapshot_and_private_edits_do_not_leak(tmp_path):
    notes = VaultNotes(tmp_path)
    saved = notes.save(note())
    assert notes.snapshot(public=True)[0]['entries'] == []
    notes.approve(saved['id'], saved['sha256'])
    approved = notes.snapshot(public=True)[0]
    path = Path(saved['path'])
    path.write_text(path.read_text().replace('Original source claims', 'NEW PRIVATE SECRET'))
    assert notes.snapshot(public=True)[0]['entries'] == approved['entries']
    assert 'NEW PRIVATE SECRET' in notes.snapshot()[0]['entries'][0]['detail']
    with pytest.raises(ValueError, match='changed'):
        notes.approve(saved['id'], saved['sha256'])
    current = notes.get(saved['id'])
    notes.approve(saved['id'], current['sha256'], revoke=True)
    assert notes.snapshot(public=True)[0]['entries'] == []


def test_approved_snapshot_can_be_revoked_after_private_file_deleted(tmp_path):
    notes = VaultNotes(tmp_path)
    saved = notes.save(note())
    notes.approve(saved['id'], saved['sha256'])
    Path(saved['path']).unlink()
    notes.approve(saved['id'], saved['sha256'], revoke=True)
    assert notes.snapshot(public=True)[0]['entries'] == []


def test_bad_note_does_not_discard_other_notes_and_symlinks_rejected(tmp_path):
    notes = VaultNotes(tmp_path)
    saved = notes.save(note())
    (tmp_path / ('note_' + 'a' * 32 + '.md')).symlink_to(saved['path'])
    scan = notes.scan()
    assert len(scan['matches']) == len(scan['errors']) == 1
    with pytest.raises(ValueError, match='ID'):
        notes.get('../escape')
    path = Path(saved['path'])
    path.write_text(path.read_text().replace('title: Encoder runtimes', 'title: first\ntitle: second'))
    with pytest.raises(ValueError, match='Duplicate'):
        notes.get(saved['id'])


def test_private_preview_rebuilds_and_does_not_touch_public_feed(tmp_path):
    import shutil
    notes = VaultNotes(tmp_path)
    saved = notes.save(note())
    output = ROOT / 'out' / ('test-vault-' + uuid4().hex)
    before = (ROOT / 'web/research.json').read_bytes()
    try:
        assert refresh(notes, output) == 'updated'
        assert refresh(notes, output) == 'unchanged'
        assert (output / 'notes' / saved['id'] / 'index.html').exists()
        Path(saved['path']).write_text(Path(saved['path']).read_text().replace('Original source claims', 'Direct edit'))
        assert refresh(notes, output) == 'updated'
        assert 'Direct edit' in (output / 'research.json').read_text()
        assert (ROOT / 'web/research.json').read_bytes() == before
        assert 'preview-revision.json' in (output / 'index.html').read_text()
        with pytest.raises(ValueError, match='ignored out'):
            refresh(notes, ROOT / 'web')
    finally:
        shutil.rmtree(output, ignore_errors=True)


def test_mcp_saves_recalls_and_approves_markdown(tmp_path):
    import asyncio
    from mcp import Client
    from scripts.mcp.research_justification_mcp import create_server
    from tests.arxiv_fakes import make_library
    from tests.mcp.test_arxiv_research_mcp import FakeDiscovery
    from src.mcp.ml_experiment_store import ExperimentStore
    library, _ = make_library(tmp_path / 'library', {})
    store = ExperimentStore(tmp_path / 'records')
    folder = tmp_path / 'notes'
    class Publisher:
        calls = 0

        def publish(self, notes):
            self.calls += 1
            assert notes.snapshot(public=True)[0]['entries']
            return {'status': 'pushed', 'commit': 'test-only'}

    publisher = Publisher()

    async def run():
        async with Client(create_server(store, library, FakeDiscovery(), notes_vault=folder,
                                       auto_publisher=publisher)) as client:
            saved = await client.call_tool('save_vault_note', {'note': note()})
            assert not saved.is_error
            record = saved.structured_content
            assert Path(record['path']).is_file()
            Path(record['path']).write_text(Path(record['path']).read_text().replace('Original source claims', 'Direct Obsidian edit'))
            found = await client.call_tool('find_vault_notes', {'query': 'Obsidian'})
            assert found.structured_content['matches'][0]['id'] == record['id']
            current = await client.call_tool('get_vault_note', {'note_id': record['id']})
            assert 'Direct Obsidian edit' in current.structured_content['note']['detail']
            assert publisher.calls == 0
            approved = await client.call_tool('approve_vault_note', {'note_id': record['id'], 'expected_sha256': current.structured_content['sha256']})
            assert not approved.is_error
            assert publisher.calls == 1
            assert approved.structured_content['deployment']['status'] == 'pushed'
            assert VaultNotes(folder).snapshot(public=True)[0]['entries'][0]['id'] == record['id']
    asyncio.run(run())


def test_personal_take_is_optional_and_related_private_ids_do_not_publish(tmp_path):
    notes = VaultNotes(tmp_path)
    private = notes.save(note())
    with pytest.raises(ValueError, match='user-supplied'):
        notes.save(note(my_take='An invented opinion'))
    post = notes.save(note(my_take='I want to test this on my data', my_take_basis='user_supplied', related_notes=[private['id']]))
    notes.approve(post['id'], post['sha256'])
    public = notes.snapshot(public=True)[0]
    assert public['entries'][0]['my_take'] == 'I want to test this on my data'
    assert public['entries'][0]['related_notes'] == []
    assert private['id'] not in json.dumps(public)
    notes.approve(private['id'], private['sha256'])
    assert notes.snapshot(public=True)[0]['entries'][0]['related_notes'] == [private['id']]
