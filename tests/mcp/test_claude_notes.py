import json

from starlette.testclient import TestClient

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
