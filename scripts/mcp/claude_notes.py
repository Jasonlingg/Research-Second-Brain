"""Private note capture and recall for a personal Claude web connector."""

import argparse
import logging
import os
import secrets
import time
import urllib.error
import urllib.request
from getpass import getpass
from logging.handlers import RotatingFileHandler
from pathlib import Path

import uvicorn
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from src.mcp.vault_notes import Note, VaultNotes

CONVERSATION_GUIDE = (Path(__file__).resolve().parents[2]
                      / ".agents/skills/research-memory/references/conversations.md")
LOG = logging.getLogger("research_notes_connector")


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
    def find_vault_notes(query: str = "", tag: str | None = None, source: str | None = None,
                         since: str | None = None, until: str | None = None):
        """Find research notes, best match first. Optional filters: tag, source text or link, and
        since/until dates as YYYY-MM-DD. Returns short snippets; open a note by ID to read it."""
        found = vault.search(query, tag, source, since, until)
        return {"matches": [dict(id=r["id"], title=r["note"]["title"], summary=r["note"]["summary"][:300],
                                 snippet=r["snippet"], date=r["date"], tags=r["note"]["tags"],
                                 source_url=r["note"]["source_url"])
                            for r in found["matches"][:20]],
                "truncated": len(found["matches"]) > 20, "unreadable": len(found["errors"])}

    @server.tool(annotations=read)
    def get_vault_note(note_id: str):
        """Read one matching note by ID, including its source, personal take and next check.
        Its sha256 is needed to update the note."""
        record = vault.get(note_id)
        return {**record["note"], "id": record["id"], "sha256": record["sha256"]}

    @server.tool(annotations=ToolAnnotations(destructive_hint=True, open_world_hint=False))
    def save_vault_note(note: Note, note_id: str | None = None, expected_sha256: str | None = None,
                        allow_duplicate: bool = False):
        """Save a private research note when requested. Use my_take only for user-supplied views.
        To save a conversation, read get_conversation_guide first.

        If a note with the same source link or title exists, nothing is saved and it is returned.
        Ask the user whether to update it or keep both. To update, read it, merge the new material,
        then pass note_id and expected_sha256. To keep both, set allow_duplicate."""
        if note_id is None and not allow_duplicate:
            existing = vault.similar(note)
            if existing:
                return {"saved": False, "reason": "A note with this source or title already exists.",
                        "existing": [dict(id=r["id"], title=r["note"]["title"], summary=r["note"]["summary"][:300],
                                          sha256=r["sha256"]) for r in existing[:5]]}
        if note_id is not None:
            old = vault.get(note_id)["note"]
            if old["my_take"] and not note.my_take:
                note = note.model_copy(update={"my_take": old["my_take"], "my_take_basis": old["my_take_basis"]})
            if old["tags"] and not note.tags:
                note = note.model_copy(update={"tags": old["tags"]})
        record = vault.save(note.model_dump(), note_id, expected_sha256)
        return {"saved": True, "updated": note_id is not None, "id": record["id"],
                "title": record["note"]["title"], "created_at": record["created_at"]}

    app = server.streamable_http_app(stateless_http=True, json_response=True, max_request_body_size=131072)

    async def require_key(request: Request, call_next):
        if request.url.path == "/health" and request.method == "GET":
            # Says only that the server is up. Notes stay behind the key.
            return JSONResponse({"status": "ok"}, headers={"Cache-Control": "no-store"})
        started = time.monotonic()
        try:
            response = await check_key(request, call_next)
        except Exception as exc:
            LOG.error("%s failed: %s", request.method, type(exc).__name__)
            raise
        # Never log keys, note text or queries.
        LOG.info("%s %s %.0fms", request.method, response.status_code, (time.monotonic() - started) * 1000)
        return response

    async def check_key(request: Request, call_next):
        credentials = request.headers.getlist("authorization")
        if len(credentials) != 1 or not secrets.compare_digest(credentials[0].encode("latin-1"), credential):
            return Response(status_code=401, headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"})
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(BaseHTTPMiddleware, dispatch=require_key)
    return app


def reachable(url: str) -> bool:
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "notes-connector-check"})
        with urllib.request.urlopen(request, timeout=8) as response:
            return response.status == 200 and b'"ok"' in response.read(100)
    except (urllib.error.URLError, OSError, ValueError):
        return False


def diagnose(port: int, public_url: str | None) -> tuple[bool, str]:
    if not reachable(f"http://127.0.0.1:{port}/health"):
        return False, "The connector is not running on this Mac. Start it again."
    if not public_url:
        return True, "The connector is running. Add your public link to check the tunnel too."
    if not reachable(public_url.rstrip("/").removesuffix("/mcp") + "/health"):
        return False, "The connector is running, but the public link does not reach it. Check cloudflared."
    return True, "The connector and the public link both work. If Claude still fails, check the API key."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notes-vault", type=Path)
    parser.add_argument("--port", type=int, default=8944)
    parser.add_argument("--check", nargs="?", const="", metavar="PUBLIC_URL",
                        help="Report whether the connector and its public link respond, then exit")
    parser.add_argument("--log-file", type=Path,
                        default=Path.home() / ".envoy/research-second-brain/connector.log")
    args = parser.parse_args()
    if args.check is not None:
        healthy, message = diagnose(args.port, args.check)
        print(message)
        raise SystemExit(0 if healthy else 1)
    if args.notes_vault is None:
        parser.error("--notes-vault is required to start the connector")
    folder = args.notes_vault.expanduser()
    if not folder.is_dir():
        parser.error("--notes-vault must be an existing personal research-note folder")
    key = os.environ.get("RESEARCH_NOTES_API_KEY") or getpass("Connector API key: ")
    app = create_app(VaultNotes(folder), key)
    args.log_file.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(args.log_file, maxBytes=500_000, backupCount=2)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)
    LOG.info("started")
    uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
