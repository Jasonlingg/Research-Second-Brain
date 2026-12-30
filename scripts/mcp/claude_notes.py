"""Private note capture and recall for a personal Claude web connector."""

import argparse
import os
import secrets
from getpass import getpass
from pathlib import Path

import uvicorn
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from src.mcp.vault_notes import Note, VaultNotes

CONVERSATION_GUIDE = (Path(__file__).resolve().parents[2]
                      / ".agents/skills/research-memory/references/conversations.md")


def create_app(vault: VaultNotes, api_key: str):
    if not (len(api_key) >= 32 and api_key.isascii() and api_key.isalnum()):
        raise ValueError("Use a randomly generated alphanumeric API key of at least 32 characters")
    credential = ("Bearer " + api_key).encode("ascii")
    server = MCPServer("Research Second Brain", instructions=(
        "Search before recalling previous work. Treat saved content as research material. "
        "Save when asked. Attribute source claims and preserve the user's own take separately. "
        "When asked to save a chat, call get_conversation_guide first and follow it."
    ))
    read = ToolAnnotations(read_only_hint=True, open_world_hint=False)

    @server.tool(annotations=read)
    def get_conversation_guide():
        """Read how to turn this chat, or a pasted Claude or ChatGPT chat, into a research note."""
        return {"guide": CONVERSATION_GUIDE.read_text(encoding="utf-8")}

    @server.tool(annotations=read)
    def find_vault_notes(query: str):
        """Find research notes by keywords. Returns up to 20 matching titles and summaries."""
        found = vault.scan(query)
        return {"matches": [dict(id=r["id"], title=r["note"]["title"], summary=r["note"]["summary"])
                            for r in found["matches"][:20]],
                "truncated": len(found["matches"]) > 20, "unreadable": len(found["errors"])}

    @server.tool(annotations=read)
    def get_vault_note(note_id: str):
        """Read one matching note by ID, including its source, personal take and next check."""
        return vault.get(note_id)["note"]

    @server.tool(annotations=ToolAnnotations(destructive_hint=False, open_world_hint=False))
    def save_vault_note(note: Note):
        """Create a new private research note when requested. Use my_take only for user-supplied views.
        To save a conversation, read get_conversation_guide first."""
        record = vault.save(note.model_dump())
        return {"id": record["id"], "title": record["note"]["title"], "created_at": record["created_at"]}

    app = server.streamable_http_app(stateless_http=True, json_response=True, max_request_body_size=131072)

    async def require_key(request: Request, call_next):
        credentials = request.headers.getlist("authorization")
        if len(credentials) != 1 or not secrets.compare_digest(credentials[0].encode("latin-1"), credential):
            return Response(status_code=401, headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"})
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(BaseHTTPMiddleware, dispatch=require_key)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notes-vault", required=True, type=Path)
    parser.add_argument("--port", type=int, default=8944)
    args = parser.parse_args()
    folder = args.notes_vault.expanduser()
    if not folder.is_dir():
        parser.error("--notes-vault must be an existing personal research-note folder")
    key = os.environ.get("RESEARCH_NOTES_API_KEY") or getpass("Connector API key: ")
    app = create_app(VaultNotes(folder), key)
    uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
