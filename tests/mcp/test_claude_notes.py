import json

from starlette.testclient import TestClient

from scripts.mcp import claude_notes
from scripts.mcp.claude_notes import create_app
from src.mcp.vault_notes import VaultNotes


def test_private_connector_roundtrip(tmp_path):
    key = "a" * 48
    vault = VaultNotes(tmp_path)
    headers = {"Accept": "application/json, text/event-stream"}
    with TestClient(create_app(vault, key), base_url="http://127.0.0.1:8944", headers=headers) as client:
        def rpc(method, params=None):
            return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})

        assert rpc("tools/list").status_code == 401
        client.headers["Authorization"] = "Bearer wrong"
        assert rpc("tools/list").status_code == 401
        client.headers["Authorization"] = "Bearer " + key
        assert {t["name"] for t in rpc("tools/list").json()["result"]["tools"]} == {
            "get_conversation_guide", "find_vault_notes", "get_vault_note", "save_vault_note"}

        def call(name, **arguments):
            result = rpc("tools/call", {"name": name, "arguments": arguments}).json()["result"]
            assert not result.get("isError"), result
            return json.loads(result["content"][0]["text"])

        note = dict(title="Batching", summary="Paper reading", detail="Batch eight passages.")
        saved = call("save_vault_note", note=note)
        assert call("find_vault_notes", query="Batching")["matches"][0]["id"] == saved["id"]
        assert call("get_vault_note", note_id=saved["id"])["detail"] == note["detail"]
        assert "my_take" in call("get_conversation_guide")["guide"]
        chat = dict(title="Why tied rewards stall GRPO", summary="From a chat", detail="## Still unsure\n\nGroup size.",
                    my_take="i think the reward is too strict", my_take_basis="user_supplied",
                    status="Conversation note · unreviewed", capture_basis="Pasted ChatGPT chat")
        assert call("get_vault_note", note_id=call("save_vault_note", note=chat)["id"])["my_take"] == chat["my_take"]
        invented = rpc("tools/call", {"name": "save_vault_note", "arguments": {
            "note": {**chat, "my_take_basis": "not_provided"}}}).json()
        assert invented.get("error") or invented["result"]["isError"]
        assert len(vault.scan()["matches"]) == 2
        assert not vault.snapshot(public=True)[0]["entries"]

        # Saving the same source twice returns the first note instead of adding another.
        paper = dict(title="Muon", summary="Optimizer", detail="Orthogonalizes updates.", tags=["Optimizers", "deep learning"],
                     source_url="https://arxiv.org/abs/2502.16982", my_take="worth trying", my_take_basis="user_supplied")
        first = call("save_vault_note", note=paper)
        retry = {**paper, "title": "Muon again", "detail": "New detail.", "source_url": paper["source_url"] + "/"}
        blocked = call("save_vault_note", note=retry)
        assert blocked["saved"] is False and blocked["existing"][0]["id"] == first["id"]
        assert len(vault.scan()["matches"]) == 3
        # An update needs the current hash and cannot silently drop the user's take or tags.
        stale = rpc("tools/call", {"name": "save_vault_note", "arguments": {
            "note": retry, "note_id": first["id"], "expected_sha256": "0" * 64}}).json()
        assert stale.get("error") or stale["result"]["isError"]
        without = {k: v for k, v in retry.items() if k not in ("my_take", "my_take_basis", "tags")}
        assert call("save_vault_note", note=without, note_id=first["id"],
                    expected_sha256=call("get_vault_note", note_id=first["id"])["sha256"])["updated"]
        current = call("get_vault_note", note_id=first["id"])
        assert (current["detail"], current["my_take"], current["tags"]) == (
            "New detail.", "worth trying", ["optimizers", "deep-learning"])
        assert call("save_vault_note", note=retry, allow_duplicate=True)["saved"]
        assert len(vault.scan()["matches"]) == 4

        assert {m["title"] for m in call("find_vault_notes", tag="deep learning")["matches"]} == {"Muon again"}
        del client.headers["Authorization"]
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/mcp").status_code == 401 and client.get("/health/notes").status_code == 401


def test_check_says_which_part_is_down(monkeypatch):
    up = set()
    monkeypatch.setattr(claude_notes, "reachable", lambda url: url in up)
    local, public = "http://127.0.0.1:8944/health", "https://x.example/health"
    assert "not running" in claude_notes.diagnose(8944, "https://x.example/mcp")[1]
    up.add(local)
    assert "cloudflared" in claude_notes.diagnose(8944, "https://x.example/mcp")[1]
    up.add(public)
    assert claude_notes.diagnose(8944, "https://x.example/mcp")[0]
