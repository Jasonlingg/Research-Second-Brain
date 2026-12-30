"""Single-owner GitHub OAuth. Keep GitHub credentials and session state server-side."""
import base64
import hashlib
import os
import re
import secrets
import threading
import time
from http.cookies import CookieError, SimpleCookie
from urllib.parse import urlencode, urlsplit

import httpx


def https_origin(url):
    parsed = urlsplit(url)
    if not re.fullmatch(r'https://[a-z0-9.-]+(?::[0-9]+)?', url) or not parsed.hostname:
        raise ValueError('Expected an HTTPS origin with no path or trailing slash')
    return url


class GitHubLogin:
    def __init__(self, origin, client_id, secret, owner=105073210, transport=None):
        self.origin = https_origin(origin)
        if not client_id or not secret or owner <= 0:
            raise ValueError('Missing GitHub OAuth configuration')
        self.client_id, self.secret, self.owner = client_id, secret, owner
        self.transport = transport
        self.callback = origin + '/admin/callback'
        self.pending = {}
        self.sessions = {}
        self.lock = threading.Lock()

    @classmethod
    def configured(cls, origin):
        return cls(origin, os.environ['ADMIN_GITHUB_CLIENT_ID'],
                   os.environ['ADMIN_GITHUB_CLIENT_SECRET'],
                   int(os.getenv('ADMIN_GITHUB_USER_ID', '105073210')))

    @staticmethod
    def cookie(name, value, seconds):
        return f'__Host-{name}={value}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age={seconds}'

    @staticmethod
    def read(header, name):
        jar = SimpleCookie()
        try:
            jar.load(header or '')
        except (CookieError, ValueError):
            return ''
        key = '__Host-' + name
        return jar[key].value if key in jar else ''

    def start(self):
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        with self.lock:
            self.pending = {k: v for k, v in self.pending.items() if v[0] > time.monotonic()}
            if len(self.pending) >= 256:
                self.pending.pop(next(iter(self.pending)))
            self.pending[state] = (time.monotonic() + 600, verifier)
        url = 'https://github.com/login/oauth/authorize?' + urlencode(dict(
            client_id=self.client_id, redirect_uri=self.callback, state=state, scope='',
            code_challenge=challenge, code_challenge_method='S256'))
        return url, self.cookie('login', state, 600)

    def finish(self, cookies, state, code):
        if not code or not state or self.read(cookies, 'login') != state:
            return None
        with self.lock:
            pending = self.pending.pop(state, None)
        if not pending or pending[0] <= time.monotonic():
            return None
        with httpx.Client(transport=self.transport, timeout=10, trust_env=False,
                          headers={'Accept': 'application/json'}) as client:
            token = client.post('https://github.com/login/oauth/access_token', data=dict(
                client_id=self.client_id, client_secret=self.secret, code=code,
                redirect_uri=self.callback, code_verifier=pending[1])).raise_for_status().json()
            user = client.get('https://api.github.com/user', headers={
                'Authorization': 'Bearer ' + token['access_token']}).raise_for_status().json()
        if user.get('id') != self.owner:
            return None
        sid = secrets.token_urlsafe(32)
        with self.lock:
            self.sessions = {k: v for k, v in self.sessions.items() if v > time.monotonic()}
            self.sessions[sid] = time.monotonic() + 28800
        return self.cookie('session', sid, 28800)

    def valid(self, cookies):
        with self.lock:
            return self.sessions.get(self.read(cookies, 'session'), 0) > time.monotonic()

    def logout(self, cookies):
        with self.lock:
            self.sessions.pop(self.read(cookies, 'session'), None)
        return self.cookie('session', '', 0)
