# Research Second Brain

A personal second brain for ML experiments: keep paper evidence, results and
the decisions between them accessible to your assistant across sessions.

## Use it

From the repository root, with Python 3.10 or newer:

```bash
python -m pip install -e '.[mcp,vault]'
```

Configure your MCP client to launch:

```bash
python /absolute/path/to/rlm-explorer/scripts/mcp/research_justification_mcp.py
```

See [client configuration](../docs/RESEARCH_JUSTIFICATIONS.md#connect-an-mcp-client).
Core tools need no GPU or model key. New paper searches use the public network;
optional Nemotron calls require explicit configuration. Training dependencies,
QASPER corpus downloads and Studio are not required to start this server.

## Connect from Claude on the web

Run the private connector on the Mac that holds your research notes. Use the
same personal note folder as your local MCP. Generate a dedicated 64-character
hex key in your password manager and paste it at the hidden terminal prompt.

```bash
python -m scripts.mcp.claude_notes --notes-vault "/path/to/Research Notes"
```

For a temporary test, run this in another terminal with Cloudflare's
`cloudflared` installed. The proxy rewrites the upstream Host for the MCP
server's loopback host check.

```bash
cloudflared tunnel --url http://127.0.0.1:8944 --http-host-header 127.0.0.1:8944
```

In [Claude connectors](https://claude.ai/settings/connectors), add a custom
web connector with the printed HTTPS URL followed by `/mcp`. Choose **API key**
and **Authorization: Bearer**, then paste the dedicated key. Enable the connector
in a chat and ask it to save a private reading note. In a fresh chat, search
for its subject and ask Claude to open the result. The connector searches,
reads and creates drafts. Publishing uses the existing owner approval flow.

To keep a chat, say “save this chat as a research note”. For a ChatGPT
conversation, paste the useful part into Claude and ask the same thing. Claude
follows the [conversation guide](../.agents/skills/research-memory/references/conversations.md):
your messages can become My take, and unchecked AI claims are listed as unsure.

Keep the Mac awake and both processes running during the test. Stopping the
tunnel closes the public URL. A new temporary tunnel gets a new hostname.
Check what is broken with the link from `cloudflared`:

```bash
python -m scripts.mcp.claude_notes --check https://your-link.trycloudflare.com
```

It says whether the connector or the tunnel is down. Request times and status
codes go to `~/.envoy/research-second-brain/connector.log`; keys, queries and
note text are never logged. Saving a note with an existing source link or title
returns that note instead of adding a duplicate.

To rotate credentials, restart the connector with a new key and update Claude.

## What it does

- Find previous work in curated history, saved records and explicitly imported notes.
- Discover arXiv papers and inspect bounded text passages.
- Link questions, findings, measurements and decisions, preserving revisions.
- Refresh linked Obsidian notes after successful MCP saves.

### arXiv tools included

The same server includes paper search and reading; no separate arXiv MCP
installation is needed. Ask your assistant to search papers, open a result,
find relevant passages and save a source-linked research note.

| Tool | Purpose |
| --- | --- |
| `search_papers` | Discover papers by query, with optional date filters. |
| `get_citations` | Find references or citing papers when available. |
| `open_paper` | Fetch and cache version-pinned paper text from an arXiv ID or link. |
| `find_evidence` | Search passages in papers already opened. |
| `get_passage` | Read surrounding text with exact offsets. |

Discovery and uncached downloads need internet access. These tools need no
GPU, model API key or Docker. The host assistant interprets passages and
explicitly saves notes; finding a quotation does not prove that it supports a
claim. Model-powered Qwen investigation is a separate optional configuration.

The `review_research_memory` MCP prompt guides the host assistant through a
source-checking pass. It returns instructions, not an automatically executed
review. The resulting draft separates observations, hypotheses, conflicts and
next checks; nothing is saved automatically. Select the prompt in your MCP client
and supply a research question. The host assistant retrieves records and checks
their sources; the server does not run an automatic background review.

Review instructions request at most five records, ten source chunks and 600
output words. These are host instructions, not enforced request or token limits.
Save a proposed experiment with `save_experiment_brief` as `agent_authored`,
retaining source references, a hypothesis, budget and decision criteria. A draft
may have missing fields. Freezing a complete plan does not authorize execution;
budget fields declare limits rather than enforcing spending. After a real run,
use `record_experiment_result` against the frozen plan. Never record an expected
outcome as a measurement. Recall and review quality have not been established
through independent human evaluation.

## Research memory skill

The repo includes [`research-memory`](../.agents/skills/research-memory/SKILL.md)
for the host assistant: capture a paper, post or supplied screenshot as an
unreviewed source-linked note, then retrieve it for a later experiment.
In a client that discovers `.agents/skills`, invoke `$research-memory`.
Other clients can load the instructions manually or install them using their
own skill mechanism. Installing the Python package or connecting MCP alone does
not install a client skill. The MCP supplies storage and tools; the skill guides
how the assistant uses them. General websites use the host's browsing tools.

Example: “Use research-memory to save this post about encoder runtimes, including
what applies to our paper extractor and what still needs checking.” Later ask:
“What did we save about encoder runtimes?” Private notes stay outside Git.

## Edit a note in the browser

Run this from your checkout on your own computer.

```bash
python scripts/mcp/note_editor.py --notes-vault "/path/to/Research Notes" --open
```

The server listens only on loopback. Anyone with the private launch link and
access to that local server can edit, so keep the link private. Stop the server
with Ctrl+C to invalidate it. No editor files ship to GitHub Pages.

Pick a note, click **Edit**, and type between the protected figure blocks.
The editor autosaves to Obsidian after a short pause. **Preview** waits for
the save and renders the saved Markdown. If another app changed the note,
copy your edits before reloading. Approval captures only the reviewed version.
Add `--auto-publish` at launch to enable **Publish this version** after confirmation.
That pushes the approved feed, including other previously approved notes.

### Open the editor from another device

The public `/admin/` page is a sign-in link. The editor runs on the machine
that holds your notes. Keep that machine awake. Use a dedicated HTTPS hostname
for the editor, separate from the public blog and any other apps.

1. Point a trusted HTTPS reverse proxy or tunnel at `127.0.0.1:8943`. Preserve
   the external Host header, disable caching and avoid logging callback query
   strings. Use request limits and rate limiting at the proxy. Never forward
   the private preview server or the plain local editor.
2. [Register a GitHub OAuth app](https://github.com/settings/applications/new)
   with homepage `https://editor.example.org` and callback
   `https://editor.example.org/admin/callback`. Replace that example hostname
   everywhere. No repository permission is needed for sign-in.
3. Supply `ADMIN_GITHUB_CLIENT_ID` and `ADMIN_GITHUB_CLIENT_SECRET` only in
   the editor process environment. Set `ADMIN_GITHUB_USER_ID` to your numeric
   GitHub user ID if different from this notebook's owner (105073210).
   Keep secrets out of Git, Pages, client JavaScript and chat.
4. Start the editor in GitHub mode.

```bash
python scripts/mcp/note_editor.py --notes-vault "/path/to/Research Notes" \
  --github-origin https://editor.example.org --port 8943
```

5. Set the GitHub Actions repository **variable** `NOTEBOOK_ADMIN_ORIGIN` to
   the same HTTPS origin without a trailing slash. Run the Pages workflow.
   Visit the blog’s `/admin/` path. With no variable the page stays inactive.

GitHub mode disables local bearer-link authentication. Only the allowed account
receives an eight-hour session. Sign out or restart the server to revoke it.
The GitHub login token is used only to identify you. Publishing still uses
the host’s Git credentials and requires explicit approval and `--auto-publish`
for a push. Do not reuse a proxy port for an unauthenticated service.

## Add a post without editing the frontend

1. Ask your assistant to save a paper or idea with `research-memory`. It writes
   a private Markdown note in your configured Obsidian folder.
2. Review the note in Obsidian or the local preview. Add your own take if you
   have one; it is optional.
3. Explicitly approve that note for publication. With auto-publishing enabled
   below, approval updates the public feed and triggers deployment.

Every post uses the same layout. The feed creates cards from published note
data, and the build generates a separate page using one shared template.
There is no HTML file to write for each post. Saving or editing a private note
does not publish it; edits to a published note need approval again.

For layout changes, the shared pieces are `postCard()` and `postPreview()` in
[`web/research.js`](../web/research.js), the article template
[`web/note.html`](../web/note.html), and [`web/styles.css`](../web/styles.css).
The Markdown renderer and page generator live in
[`scripts/mcp/build_demo.py`](../scripts/mcp/build_demo.py). No frontend framework
or JavaScript build tool is required.

### Illustrate a research note

Use the MCP prompt `visualize_research` with a paper excerpt or experiment results
in `material`. In a tools-only client, ask “Call `get_visualization_guide` and
illustrate how these agents pass evidence between them.” Both use the same
Pixel Notebook templates as the local research-memory skill. The connected
assistant drafts the figure. Neither operation runs a model on the server,
reads your vault, saves a note or publishes anything.

To keep the draft, ask the assistant to save the Markdown in the note’s
`detail` field through `save_vault_note` with a configured notes vault.
Interactive controls appear in the notebook website. Keep a static diagram
beside the interactive block for Markdown readers.

### Add a flow or chart to a post

The library card shows the first fenced Mermaid, Vega-Lite or `svg` figure. SVGs require a `viewBox`, a descriptive `<title>` and inline shapes. They render as static images. See the [visual templates and browser checks](../.agents/skills/research-memory/references/visuals.md). In the Markdown body,
use `flow` for a sequence (one step per line) or `bars` for measured counts
(one label and fraction per line). For example:

```flow
Collect trajectories
Replay actions
Review evidence
```

```bars
Base Qwen | 18/40
Fine-tuned v5 | 39/40
```

The site renders up to 12 steps or bars per block. Other formats stay visible
as plain text. Use `related_notes` for links to other vault posts.

For more complex figures, use these fenced blocks in the article body:

```math
L = -\sum_i y_i \log p_i
```

```mermaid
flowchart LR
  Collect --> Train --> Evaluate
```

```vega-lite
{
  "data": {"values": [{"step": 1, "loss": 2}, {"step": 2, "loss": 1}]},
  "mark": "line",
  "encoding": {
    "x": {"field": "step", "type": "quantitative"},
    "y": {"field": "loss", "type": "quantitative"}
  }
}
```

These examples use illustrative data. Include measured values and units in
experiment posts. Each figure loads its renderer from jsDelivr in a sandboxed
frame, including in local previews. Use inline chart data. If the library is
unavailable or the syntax fails, readers can still see the original block.

## Obsidian

### Use Markdown as the research-note store

Configure the MCP with a dedicated folder inside your personal vault:

```bash
python scripts/mcp/research_justification_mcp.py \
  --notes-vault '/path/to/personal-vault/Research Notes'
```

`save_vault_note` writes YAML frontmatter and a Markdown body directly there.
`find_vault_notes` reads current files; `get_vault_note` returns the contents and
hash needed for an edit. Edits made in Obsidian are visible without reimporting.
Only this explicitly selected folder is scanned, not the rest of your vault.
Missing dates stay unknown. Structured experiment records still use JSON.

For a blog-style post, source explanation stays in `summary`/`detail`. An optional
`my_take` holds the user's actual view, with `my_take_basis: user_supplied`;
leave it empty when the user has not formed an opinion. `related_notes` holds
existing note IDs. The preview links selected notes; public export omits links
to unapproved notes. The capture skill asks at most one useful opinion question
and never requires an opinion before saving. No thinking-history workflow is required.

Run the private preview watcher in one terminal and the localhost server in another:

```bash
python scripts/mcp/vault_preview.py --notes-vault '/path/to/personal-vault/Research Notes' --watch
python -m http.server 8935 --bind 127.0.0.1 --directory out/private-notes-preview
```

The watcher checks every three seconds, rebuilds after changes and reloads the
preview's index. It runs on your computer, which must stay awake. Invalid notes
leave the previous preview intact and report an error. The preview contains
private content: never deploy it or serve it on a public interface.

To publish, first read the exact note with `get_vault_note`. Only at the user's
explicit request, call `approve_vault_note` with its current SHA-256. Approval
captures that version; later edits remain private until approved again. Export:

```bash
python scripts/mcp/vault_preview.py --notes-vault '/path/to/personal-vault/Research Notes' \
  --approved-output out/approved-research.json
```

Inspect this public-only file before replacing `web/research.json` and running
the usual build/deployment. Export replaces the selection; it does not merge
in existing JSON experiment entries. Approval and export do not deploy. Revoke
with `approve_vault_note(..., revoke=true)`, then export and redeploy to remove a
published note; old deployments, caches and Git history may retain old copies.
Deleting a private file does not automatically retract an approved snapshot.

### Deploy automatically after publication approval

For an operator who owns the GitHub repository, opt in at server startup:

```bash
python scripts/mcp/research_justification_mcp.py \
  --notes-vault '/path/to/personal-vault/Research Notes' \
  --auto-publish --publish-repo /path/to/Research-Second-Brain
```

Only `approve_vault_note` (including explicit revocation) runs this hook. Saving,
reading and searching remain private. The hook clones `origin/main` into a
temporary directory, commits only `web/research.json`, then pushes normally.
It uses the operator's existing Git credentials; it never stages local work.
Your local branch is not moved; pull the generated feed commit before a later
manual push if necessary. A competing remote push fails safely without force.
It retains existing experiment entries, updates approved vault-note snapshots,
and removes revoked vault notes. A migrated note replaces its matching legacy
entry when its `origin_record_id` identifies that entry.

The operation has a 60-second Git budget and makes no paid model calls. Failures
leave approval saved and return a deployment failure; repeat the same approval
to retry. A successful push triggers GitHub Pages but does not confirm the site
is live. Check the Actions run before claiming deployment success. This option
grants any caller permitted to use the approval tool the ability to publish;
keep this MCP connection private. Reconnect the client after enabling the flag.

### Existing experiment reading view

```bash
python scripts/mcp/export_research_vault.py
```

Open `out/envoy-research-vault` as a vault and start at `Home.md`. Add `--refresh`
for an existing export. Keep annotations in `My Notes`, outside generated
folders. Personal notes can be explicitly imported; later edits do not automatically sync. See
[refresh and backups](../docs/EXPERIMENT_MODE.md#browse-the-research-history-in-obsidian).

Private records and caches live outside Git, normally under `~/.envoy/`.
Generated exports are ignored under `out/`. The curated atlas reads selected
tracked case-study artifacts; it does not import training runners or launch jobs.

## Code and checks

| Start here | Responsibility |
| --- | --- |
| [`research_justification_mcp.py`](../scripts/mcp/research_justification_mcp.py) | Current server entry point and memory-review prompt. |
| [`experiment_mode_extended_mcp.py`](../scripts/mcp/experiment_mode_extended_mcp.py) | Question, experiment, decision and source tools. |
| [`ml_experiment_store.py`](../src/mcp/ml_experiment_store.py) | Versioned records and evidence receipts. |
| [`experiment_atlas.py`](../src/mcp/experiment_atlas.py) | Bounded reads of selected historical artifacts. |
| [`export_research_vault.py`](../scripts/mcp/export_research_vault.py) | Generated Obsidian view. |

```bash
python -m pip install 'pytest>=8,<9'
python -m pytest -c pytest-mcp.ini
```

Run from the repository root. This suite uses fake sources/transports and needs
no QASPER download, GPU, model weights or paid endpoint. Optional reader/harness
integration is also tested in the [case-study suite](../case-study/README.md).

## Limits

Recall uses word overlap, including observation text. A PyTorch ranker and Qwen memory workers are not
integrated. Source hashes and exact quotes establish provenance, not semantic
support. The small [paired MCP pilot](../docs/RESEARCH_MCP_PAIRED_PILOT_20261026.md)
did not establish an advantage over web research plus Markdown notes.

## Import existing notes

Preview selected Markdown or JSON files before saving them:

```bash
python scripts/mcp/import_memory.py preview \
  --source-root /path/to/research --file notes/lora.md --file results/batching.json
```

Apply the same selection with its preview hash, or enable the equivalent MCP
tools using `--import-root`. Imports become unreviewed, source-linked drafts,
not verified measurements. See [import instructions and limits](../docs/MEMORY_IMPORT.md).

## Preview the public walkthrough

The public site is a recorded example, not a web client for private MCP records.
Its research feed is a reviewed snapshot in `web/research.json`. Generate a
private preview from explicitly selected MCP records (repeat `--experiment-id`
or use `--atlas-id` for published experiment history):

```bash
python scripts/mcp/publish_research.py --store-root /path/to/mcp/records preview \
  --experiment-id experiment_ID --output out/public-review/preview.json
python scripts/mcp/publish_research.py review out/public-review/preview.json
```

Inspect and edit the `public` section, including dates, source links and any
private text. Keep `sources` unchanged. Run `review` again after edits; its hash
binds the exact preview being published. Then explicitly publish:

```bash
python scripts/mcp/publish_research.py --store-root /path/to/mcp/records publish \
  out/public-review/preview.json --review-sha256 REVIEW_HASH
```

Repeat `--store-root` when selected records live in multiple stores. The publisher
checks the selected sources have not changed and writes only the public section;
the review hash proves exact selection, not privacy or factual correctness.
It replaces the feed with the selected entries, not an automatic merge. The
static builder reads that feed, never the private store or vault. New MCP saves
do not automatically publish; removing an entry requires rebuilding/redeploying.
Every feed entry gets a separate `notes/<record-id>/` page during the build.
All pages use `web/note.html`; titles, content, dates and source links come from
the reviewed feed. Adding another selected note requires no new HTML file.
The generated pages work without JavaScript and retain stable record-based URLs.
Previously published content can remain in Git history and browser caches.
Build it locally without dependencies or model calls:

```bash
python -I -S scripts/mcp/build_demo.py
python -m http.server 8927 --bind 127.0.0.1 --directory out/envoy-site
```

Open `http://127.0.0.1:8927`. The output directory must be new or empty; use
`--output` with another directory for a fresh build. The builder copies only
explicit public demo inputs. The viewer fetches a separate `case-study/data.json`
extracted unchanged from the frozen report; the historical HTML stays intact.
