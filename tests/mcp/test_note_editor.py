from threading import Thread

import httpx

from scripts.mcp.note_editor import editor_server
from src.mcp.vault_notes import VaultNotes


def test_private_editor_authorization_and_exact_version(tmp_path):
    vault = VaultNotes(tmp_path)
    record = vault.save(dict(title="Example", summary="Summary", detail="Body", source_label="Original"))
    identity = record["id"]
    server, url = editor_server(vault)
    with server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            origin = f"http://127.0.0.1:{server.server_port}"
            with httpx.Client(base_url=origin, trust_env=False) as client:
                client.headers["Origin"] = origin
                assert client.post("/list", json={}).status_code == 403
                assert client.get("/research.json").status_code == 404
                client.headers["Authorization"] = "Bearer " + url.split("#")[1]
                for headers in ({"Origin": "https://example.org"}, {"Host": "example.org"}):
                    assert client.post("/list", json={}, headers=headers).status_code == 403
                before = client.post("/read", json={"id": identity}).json()
                change = dict(id=identity, hash=before["hash"], fields=dict(before["fields"], title="New", my_take="Mine"))
                saved = client.post("/save", json=change).json()
                assert vault.get(identity)["note"]["source_label"] == "Original"
                assert vault.get(identity)["note"]["my_take_basis"] == "user_supplied"
                assert client.post("/save", json=change).status_code == 409
                assert client.post("/approve", json=dict(change, confirmed=True)).status_code == 409
                assert not vault.snapshot(public=True)[0]["entries"]
                approve = dict(id=identity, hash=saved["hash"])
                assert client.post("/approve", json=approve).status_code == 404
                assert client.post("/approve", json=dict(approve, confirmed=True)).status_code == 200
                assert vault.snapshot(public=True)[0]["entries"][0]["title"] == "New"
        finally:
            server.shutdown()


def test_remote_editor_requires_github_owner_and_revokes_cookie(tmp_path):
    from urllib.parse import parse_qs, urlsplit

    from scripts.mcp.admin_auth import GitHubLogin

    owner = 42
    github_id = 7

    def github(request):
        if request.url.host == 'github.com':
            assert b'code_verifier=' in request.content
            return httpx.Response(200, json={'access_token': 'temporary'})
        assert request.url == 'https://api.github.com/user'
        assert request.headers['Authorization'] == 'Bearer temporary'
        return httpx.Response(200, json={'id': github_id})

    origin = 'https://notes.example.org'
    login = GitHubLogin(origin, 'client', 'secret', owner, httpx.MockTransport(github))
    server, url = editor_server(VaultNotes(tmp_path), login=login)
    assert url == origin + '/admin/'
    with server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with httpx.Client(base_url=f'http://127.0.0.1:{server.server_port}', trust_env=False,
                              headers={'Host': 'notes.example.org', 'Origin': origin}) as client:
                assert client.get('/admin/').headers['location'] == '/admin/login'
                assert client.post('/list', json={}).status_code == 403

                def attempt(expected):
                    start = client.get('/admin/login')
                    params = parse_qs(urlsplit(start.headers['location']).query)
                    assert params['code_challenge_method'] == ['S256']
                    headers = {'Cookie': start.headers['set-cookie'].split(';')[0]}
                    path = '/admin/callback?code=test&state=' + params['state'][0]
                    assert client.get(path).status_code == 403
                    response = client.get(path, headers=headers)
                    assert response.status_code == expected
                    assert client.get(path, headers=headers).status_code == 403
                    return response

                attempt(403)
                github_id = owner
                login_response = attempt(303)
                cookie = login_response.headers['set-cookie']
                assert 'Secure' in cookie and 'HttpOnly' in cookie
                client.headers['Cookie'] = cookie.split(';')[0]
                assert 'data-github' in client.get('/admin/').text
                assert client.post('/list', json={}).status_code == 200
                assert client.post('/save', json={}, headers={'Origin':'https://other.example'}).status_code == 403
                assert client.post('/logout', json={}).status_code == 303
                assert client.post('/list', json={}).status_code == 403
        finally:
            server.shutdown()
