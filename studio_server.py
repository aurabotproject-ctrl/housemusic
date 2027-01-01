#!/usr/bin/env python3
"""Run: python3 studio_server.py  (keep deep-house-studio.html in the same folder)"""
import json, secrets, socket, subprocess, tempfile, pathlib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

PORT, TOKEN = 8765, secrets.token_urlsafe(8)
APP = pathlib.Path(__file__).with_name('deep-house-studio.html')
state, cmds = {}, []
REMOTE = '''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Studio remote</title>
<style>body{font:18px system-ui;margin:14px;background:#f5f6fb}button{font:inherit;padding:18px;border:0;border-radius:14px;background:#fff;width:100%}
.on{background:#181b33;color:#fff}.t{display:grid;grid-template-columns:2fr 1fr;gap:8px;margin:8px 0}input{width:100%;height:40px}</style>
<button id="p">Play / Stop</button><div id="l">Connecting…</div>Volume<input id="vol" type="range" max="1" step="0.01">Filter<input id="filt" type="range" min="200" max="16000">
<script>const k=location.search,send=c=>fetch('/cmd'+k,{method:'POST',body:JSON.stringify(c)});let last='';
p.onclick=()=>send({a:'play'});for(const e of [vol,filt])e.oninput=()=>send({a:e.id,v:e.value});
setInterval(async()=>{const s=await(await fetch('/state'+k)).json(),j=JSON.stringify(s.tracks);p.className=s.playing?'on':'';if(j==last||!s.tracks)return;last=j;l.innerHTML='';
s.tracks.forEach((t,i)=>{const d=l.appendChild(document.createElement('div'));d.className='t';for(const[a,txt,on]of[['mute',t.name+(t.mute?' (muted)':''),!t.mute],['solo','Solo',t.solo]]){
const b=d.appendChild(document.createElement('button'));b.textContent=txt;b.className=on?'on':'';if(a=='solo'&&!i)b.hidden=true;b.onclick=()=>send({a,i})}})},700)</script>'''

def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1)); return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        s.close()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, kind='application/json', code=200):
        if not isinstance(body, bytes): body = body.encode()
        self.send_response(code); self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def local(self):
        return self.client_address[0] == '127.0.0.1' and self.headers.get('Host') == f'localhost:{PORT}'
    def paired(self):
        return parse_qs(urlparse(self.path).query).get('k') == [TOKEN]
    def do_GET(self):
        p = urlparse(self.path).path
        if p == '/' and self.local(): self.send(APP.read_bytes(), 'text/html; charset=utf-8')
        elif p == '/remote' and self.paired(): self.send(REMOTE, 'text/html; charset=utf-8')
        elif p == '/state' and self.paired(): self.send(json.dumps(state))
        else: self.send('{}', code=404)
    def do_POST(self):
        global state, cmds
        p = urlparse(self.path).path
        data = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length', 0)), 100000)) or b'{}')
        trusted = self.local() and self.headers.get('X-Studio')
        if p == '/cmd' and self.paired(): cmds.append(data); self.send('{}')
        elif p == '/poll' and trusted:
            state, out, cmds = data, cmds, []
            self.send(json.dumps({'url': f'http://{lan_ip()}:{PORT}/remote?k={TOKEN}', 'cmds': out}))
        elif p == '/yt' and trusted: self.youtube(data.get('url', ''))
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

print(f'Open http://localhost:{PORT} in Chrome. Press Control-C to quit.')
ThreadingHTTPServer(('0.0.0.0', PORT), H).serve_forever()
