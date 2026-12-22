"""Terima hanya webhook GitHub bertanda tangan untuk satu repo."""
import collections, hashlib, hmac, json, time, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

seen = collections.deque(maxlen=512)

class Hook(BaseHTTPRequestHandler):
    timeout = 8
    def log_message(self,*a):
        pass
    def reply(self,status):
        self.send_response(status)
        self.end_headers()
    def do_POST(self):
        if self.path != '/github-webhook/':
            return self.reply(404)
        try:
            n = int(self.headers.get('Content-Length','0'))
            if not 0 < n <= 5000000:
                return self.reply(413)
            raw = self.rfile.read(n)
            sig = 'sha256=' + hmac.new(secret,raw,hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig,self.headers.get('X-Hub-Signature-256','')):
                return self.reply(403)
            data = json.loads(raw)
            if data['repository']['full_name'].lower() != repo:
                return self.reply(403)
            event = self.headers['X-GitHub-Event']
            if event == 'ping' and 'zen' in data:
                print('PING OK')
                return self.reply(200)
            if event != 'push' or data.get('ref') != 'refs/heads/main' or data.get('deleted'):
                return self.reply(204)
            sha = data['after']
            if sig in seen:
                return self.reply(204)
            headers = {k:self.headers[k] for k in ['X-GitHub-Delivery','X-GitHub-Event','Content-Type','X-Hub-Signature-256']}
            req = urllib.request.Request('http://jenkins:8080/github-webhook/',raw,headers)
            with urllib.request.urlopen(req,timeout=7) as res:
                if res.status != 200 or res.url != req.full_url:
                    return self.reply(502)
            seen.append(sig)
            print('PUSH OK',sha)
            self.reply(200)
        except (KeyError,ValueError,TypeError,AttributeError):
            self.reply(400)
        except OSError:
            self.reply(502)

if __name__ == '__main__':
    path = Path('/dev/shm/kk.json')
    while not path.exists():
        time.sleep(.3)
    repo,key = json.loads(path.read_bytes())
    secret = key.encode()
    path.unlink()
    HTTPServer(('0.0.0.0',9000),Hook).serve_forever()
