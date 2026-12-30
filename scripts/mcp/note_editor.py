"""Private loopback editor. No editor assets or API credentials enter Pages builds."""
import argparse
import json
import mimetypes
import secrets
import sys
import webbrowser
from urllib.parse import parse_qs, urlsplit

import httpx
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.mcp.admin_auth import GitHubLogin
from scripts.mcp.build_demo import note_pages
from src.mcp.auto_publish import AutoPublisher
from src.mcp.vault_notes import VaultNotes

EDITOR = Path(__file__).with_name('editor')
FIELDS = ('title', 'summary', 'detail', 'my_take', 'next_check')
ASSETS = {'/': EDITOR / 'index.html', '/editor.js': EDITOR / 'editor.js',
          '/editor.css': EDITOR / 'editor.css'}
for name in ('styles.css', 'labs.js', 'figures.js', 'figure.html', 'ridge.svg'):
    ASSETS['/' + name] = ROOT / 'web' / name


def editor_server(notes, port=0, publisher=None, login=None):
    key = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, value, status=200, mime='application/json'):
            data = value if isinstance(value, bytes) else json.dumps(value).encode()
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('X-Content-Type-Options', 'nosniff')
            if self.path.split('?')[0] in ('/', '/admin', '/admin/'):
                self.send_header('Content-Security-Policy', "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(data)

        def redirect(self, location, cookie=None):
            self.send_response(303)
            self.send_header('Location', location)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            if cookie:
                self.send_header('Set-Cookie', cookie)
            self.end_headers()

        def do_GET(self):
            if self.headers.get('Host') != host:
                return self.reply({}, 404)
            url = urlsplit(self.path)
            path = url.path
            if login:
                cookies = self.headers.get('Cookie')
                if path == '/signed-out':
                    return self.reply(b'Signed out. Close this tab.', mime='text/plain')
                if path == '/admin/login':
                    return self.redirect(*login.start())
                if path == '/admin/callback':
                    query = parse_qs(url.query)
                    try:
                        cookie = login.finish(cookies, query.get('state', [''])[0], query.get('code', [''])[0])
                    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
                        cookie = None
                    if not cookie:
                        return self.reply(b'GitHub sign-in failed or this account is not the owner.', 403, 'text/plain')
                    return self.redirect('/admin/', cookie)
                if path in ('/', '/admin', '/admin/'):
                    if not login.valid(cookies):
                        return self.redirect('/admin/login')
                    path = '/'
            elif path in ('/admin', '/admin/'):
                path = '/'
            asset = ASSETS.get(path)
            if not asset:
                return self.reply({}, 404)
            content = asset.read_bytes()
            if login and path == '/':
                content = content.replace(b'<body>', b'<body data-github>')
            self.reply(content, mime=mimetypes.guess_type(asset.name)[0])

        def do_POST(self):
            # Read the body before any refusal: closing with unread data can reset the connection.
            try:
                size = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                return self.reply({}, 400)
            if not 0 < size <= 512000:
                return self.reply({}, 413)
            body = self.rfile.read(size)
            cookies = self.headers.get('Cookie')
            if (self.headers.get('Host') != host or self.headers.get('Origin') != origin
                    or self.headers.get('Content-Type') != 'application/json'):
                return self.reply({}, 403)
            if login:
                if not login.valid(cookies):
                    return self.reply({'error': 'Session expired. Copy unsaved text and sign in again.'}, 403)
                if self.path == '/logout':
                    return self.redirect('/signed-out', login.logout(cookies))
            elif not secrets.compare_digest(self.headers.get('Authorization', '').encode(), ('Bearer ' + key).encode()):
                return self.reply({'error': 'Open the private editor link from your terminal.'}, 403)
            try:
                data = json.loads(body)
                if self.path == '/list':
                    scan = notes.scan()
                    return self.reply({'items': [{'id': r['id'], 'title': r['note']['title']}
                                                 for r in scan['matches']], 'invalid': len(scan['errors'])})
                identity = data['id']
                record = notes.get(identity)
                note = record['note']
                if self.path == '/read':
                    page = note_pages({'entries': [notes.public(record)]})[identity]
                    return self.reply({'fields': {k: note[k] for k in FIELDS}, 'html': page,
                                       'hash': record['sha256'], 'deploy': publisher is not None})
                if not data['hash'] or data['hash'] != record['sha256']:
                    return self.reply({'error': 'This note changed elsewhere. Copy your edits before reloading.'}, 409)
                if self.path == '/save':
                    fields = data['fields']
                    if set(fields) != set(FIELDS) or not all(isinstance(v, str) for v in fields.values()):
                        raise ValueError
                    note.update(fields)
                    if not all(note[k].strip() for k in ('title', 'summary', 'detail')):
                        raise ValueError
                    note['my_take'] = note['my_take'].strip() or None
                    note['my_take_basis'] = 'user_supplied' if note['my_take'] else 'not_provided'
                    note_pages({'entries': [notes.public(record)]})
                    saved = notes.save(note, identity, data['hash'])
                    return self.reply({'hash': saved['sha256']})
                if self.path == '/approve' and data.get('confirmed') is True:
                    notes.approve(identity, data['hash'])
                    return self.reply(publisher.publish(notes) if publisher else
                                      {'detail': 'Version approved locally. No deployment requested.'})
                self.reply({}, 404)
            except (TypeError, ValueError, KeyError, AttributeError, RecursionError):
                self.reply({'error': 'Check the title, summary, note length and figure syntax. Reload if the note changed.'}, 400)
            except OSError:
                self.reply({'error': 'Could not access the vault. Check the note and folder permissions.'}, 500)

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    host = f'127.0.0.1:{server.server_port}'
    origin = 'http://' + host
    if login:
        origin = login.origin
        host = urlsplit(origin).netloc
        return server, origin + '/admin/'
    return server, origin + '/#' + key


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--notes-vault', type=Path, required=True)
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--auto-publish', action='store_true')
    parser.add_argument('--open', action='store_true')
    parser.add_argument('--github-origin', help='Dedicated public HTTPS origin behind a reverse proxy')
    args = parser.parse_args()
    if args.github_origin and not args.port:
        parser.error('--github-origin requires a fixed --port for the proxy')
    login = GitHubLogin.configured(args.github_origin) if args.github_origin else None
    local_server, url = editor_server(VaultNotes(args.notes_vault), args.port,
                                     AutoPublisher(ROOT) if args.auto_publish else None, login)
    with local_server:
        print('Private editor link (keep it secret)', url, flush=True)
        if args.open:
            webbrowser.open(url)
        local_server.serve_forever()
