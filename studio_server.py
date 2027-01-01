#!/usr/bin/env python3
"""YouTube helper. Run: python3 studio_server.py https://YOURNAME.github.io"""
import json, subprocess, sys, tempfile, pathlib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

PORT = 8765
APP = pathlib.Path(__file__).with_name('index.html')
ALLOWED = {f'http://localhost:{PORT}'} | {f'https://{urlparse(a).netloc.lower()}' for a in sys.argv[1:]}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, kind='application/json', code=200):
        if not isinstance(body, bytes): body = body.encode()
        self.send_response(code)
        if self.headers.get('Origin') in ALLOWED:
            self.send_header('Access-Control-Allow-Origin', self.headers['Origin'])
            self.send_header('Access-Control-Allow-Headers', 'X-Studio')
            self.send_header('Access-Control-Allow-Private-Network', 'true')
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def local(self):
        return self.headers.get('Host') == f'localhost:{PORT}' and self.headers.get('Origin', f'http://localhost:{PORT}') in ALLOWED
    def do_OPTIONS(self):
        self.send('', code=200 if self.local() else 403)
    def do_GET(self):
        if self.path == '/' and self.local(): self.send(APP.read_bytes(), 'text/html; charset=utf-8')
        else: self.send('{}', code=404)
    def do_POST(self):
        if self.path == '/yt' and self.local() and self.headers.get('X-Studio'):
            data = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length', 0)), 10000)) or b'{}')
            self.youtube(data.get('url', ''))
        else: self.send('{}', code=404)
    def youtube(self, url):
        u = urlparse(url)
        if u.scheme != 'https' or u.hostname not in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtu.be'):
            return self.send('Paste a full https YouTube link.', 'text/plain', 400)
        with tempfile.TemporaryDirectory() as tmp:
            try:
                r = subprocess.run(['yt-dlp', '--ignore-config', '--no-playlist', '-f', 'bestaudio[ext=m4a]/bestaudio', '--match-filter', 'duration<1800',
                                    '-o', tmp + '/a.%(ext)s', '--', url], capture_output=True, text=True, timeout=240)
                files = list(pathlib.Path(tmp).glob('a.*'))
                if not files: return self.send(r.stderr[-300:] or 'No audio (videos must be under 30 minutes).', 'text/plain', 500)
                self.send(files[0].read_bytes(), 'application/octet-stream')
            except FileNotFoundError:
                self.send('yt-dlp is not installed. Run: brew install yt-dlp deno', 'text/plain', 500)
            except subprocess.TimeoutExpired:
                self.send('The download took too long.', 'text/plain', 500)

print('YouTube helper running. Press Control-C to quit.')
ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
