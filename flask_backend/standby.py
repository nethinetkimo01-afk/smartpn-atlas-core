# -*- coding: utf-8 -*-
"""standby.py —— 備援頁伺服器(只用標準庫,獨立行程,不 import app/database)。

  更新期間服務是停的:這支【佔著同一個埠】,別人連進來看到的是「系統更新中,約 N 分鐘」,不是連線被拒的錯誤頁。
  三層復原都失敗、服務起不來時:這支留在原地,顯示三句話的白話頁(服務起不來時也看得到)。
    --mode updating   系統更新中,約 N 分鐘
    --mode down       系統暫時無法使用 / 您不需要做任何處理 / 請聯繫相關人員
  ★畫面規矩:不出現例外堆疊、路徑、行程編號、英文錯誤;不叫使用者重開機、重按、清快取。
  ★自動恢復:頁面每 3 秒問一次健康頁,服務一回來就自己重新載入(session 金鑰有落檔,不必重新登入)。
  ★誰負責停它:更新流程在起真服務前殺它;serve.py / station.py 啟動時也會先殺它(update_common.standby_stop)。
用法:python standby.py --port 5140 --mode updating --minutes 3 --pidfile <path>"""
import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ap = argparse.ArgumentParser()
ap.add_argument('--port', type=int, required=True)
ap.add_argument('--mode', default='updating', choices=('updating', 'down'))
ap.add_argument('--minutes', type=int, default=3)
ap.add_argument('--pidfile', default='')
A = ap.parse_args()

PAGE = u'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SmartPN</title>
<style>body{margin:0;font-family:"Microsoft JhengHei","Segoe UI",Arial,sans-serif;background:#f4f6fa;color:#1f2a44;display:flex;min-height:100vh;align-items:center;justify-content:center}
.box{background:#fff;border:1px solid #d5dae3;border-radius:10px;padding:28px 32px;max-width:560px;width:calc(100% - 40px);box-shadow:0 2px 10px rgba(0,0,0,.06)}
h1{font-size:22px;margin:0 0 14px}p{font-size:17px;line-height:1.7;margin:6px 0}.sep{border-top:1px solid #e6e9ef;margin:16px 0}.sub{color:#51607f;font-size:15px}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:#e8a317;margin-right:8px;animation:b 1.2s infinite}@keyframes b{50%{opacity:.25}}</style></head>
<body><div class="box">@@BODY@@</div>
<script>(function(){function ok(){fetch('/api/health',{cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(j){if(j&&j.ok){location.reload();}}).catch(function(){});}
function st(){fetch('/api/update/notice',{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){var e=document.getElementById('updstep');if(e&&j&&j.step_label){e.textContent='目前步驟:'+j.step_label;}}).catch(function(){});}
setInterval(ok,3000);setInterval(st,2000);})();</script></body></html>'''

# 2-24 條 8:更新期間畫面要顯示現在在哪一步 —— 讀更新行程寫的結果檔(running 時的 step_label),只給步驟名稱,不給路徑 / 行程編號
RESULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'update_result.json')


def step_label():
    try:
        with open(RESULT, encoding='utf-8-sig') as f:
            r = json.load(f)
        return r.get('step_label') if r.get('running') else None
    except Exception:
        return None

UPD = u'''<h1><span class="dot"></span>系統更新中,約 %(m)d 分鐘</h1><p id="updstep">%(s)s</p><p>請稍候,完成後畫面會自動恢復。</p><p class="sub">不需要重新整理,也不需要重新登入。</p>
<div class="sep"></div>
<p>Hệ thống đang cập nhật, khoảng %(m)d phút.</p><p class="sub">Vui lòng chờ, màn hình sẽ tự khôi phục.</p>
<div class="sep"></div>
<p>The system is being updated (about %(m)d minutes).</p><p class="sub">Please wait. This page will recover by itself.</p>'''

DOWN = u'''<h1>系統暫時無法使用</h1><p>您不需要做任何處理。</p><p>請聯繫相關人員。</p>
<div class="sep"></div>
<p>Hệ thống tạm thời không sử dụng được.</p><p>Bạn không cần làm gì cả.</p><p>Vui lòng liên hệ người phụ trách.</p>
<div class="sep"></div>
<p>The system is temporarily unavailable.</p><p>No action is needed from you.</p><p>Please contact the responsible person.</p>'''


class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'

    def log_message(self, *a):
        pass

    def _send(self, code, ctype, body):
        b = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype + '; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Retry-After', '5')
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        lab = step_label() if A.mode == 'updating' else None
        info = {'ok': False, 'standby': A.mode, 'minutes': A.minutes, 'step_label': lab}
        path = self.path.split('?')[0]
        if path.startswith('/api/') or path.endswith('.js'):
            return self._send(503, 'application/json', json.dumps(info))
        body = (UPD % {'m': A.minutes, 's': ('目前步驟:' + lab) if lab else ''}) if A.mode == 'updating' else DOWN
        self._send(503, 'text/html', PAGE.replace('@@BODY@@', body))

    do_POST = do_PUT = do_DELETE = do_GET


if __name__ == '__main__':
    if A.pidfile:
        try:
            with open(A.pidfile, 'w') as f:
                f.write(str(os.getpid()))
        except OSError:
            pass
    try:
        ThreadingHTTPServer(('0.0.0.0', A.port), H).serve_forever()
    except OSError:
        sys.exit(2)
