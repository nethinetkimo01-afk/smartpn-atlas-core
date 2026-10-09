# -*- coding: utf-8 -*-
"""演練用的「七月舊版」替身:只在演練機上跑。health 回 200;登入頁印三個免密碼帳號(跟 129 上看到的一樣)。"""
import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
PORT = int(os.environ.get('ATLAS_PORT') or 5000)
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith('/api/health'):
            b, t = json.dumps({'status': 'ok', 'old': True}).encode(), 'application/json'
        elif self.path.startswith('/login'):
            b, t = '<html><title>IE Management</title><body>SmartPN <button>tongcai</button><button>dianno</button><button>dacu</button></body></html>'.encode('utf-8'), 'text/html; charset=utf-8'
        else:
            b, t = b'old', 'text/plain'
        self.send_response(200); self.send_header('Content-Type', t); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
HTTPServer(('0.0.0.0', PORT), H).serve_forever()
