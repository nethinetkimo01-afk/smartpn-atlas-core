# -*- coding: utf-8 -*-
"""舊系統唯讀探路:登入(唯一 POST,只換 session)後,只對命令列給的路徑做 GET;原樣存檔、印出欄位長相。
憑證只讀環境變數 OLD_USER / OLD_PASS。用法:python probe_get.py /api/xxx /api/yyy ..."""
import os, sys, json, urllib.request, urllib.error, http.cookiejar, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BASE = os.environ.get('OLD_BASE', 'http://me129:5000'); OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009\_試撈'
U, P = os.environ.get('OLD_USER'), os.environ.get('OLD_PASS')
if not U or not P: print('沒設 OLD_USER/OLD_PASS'); sys.exit(2)
cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
r = op.open(urllib.request.Request(BASE + '/api/login', data=json.dumps({'username': U, 'password': P}).encode(), headers={'Content-Type': 'application/json'}, method='POST'), timeout=30)
assert json.loads(r.read().decode()).get('ok'); del P
def shape(j, d=0, m=2):
    if isinstance(j, dict): return {k: (shape(v, d + 1, m) if d < m else type(v).__name__) for k, v in j.items()}
    if isinstance(j, list): return ['(%d 筆)' % len(j)] + ([shape(j[0], d + 1, m)] if j and d < m else [])
    return type(j).__name__
for p in sys.argv[1:]:
    try:
        with op.open(urllib.request.Request(BASE + p, method='GET'), timeout=60) as r: raw = r.read(); st = r.status
    except urllib.error.HTTPError as e: raw = e.read(); st = e.code
    fn = p.strip('/').replace('/', '_').replace('?', '_').replace('=', '-').replace('&', '_') + '.json'
    open(os.path.join(OUT, fn), 'wb').write(raw)
    try: j = json.loads(raw.decode('utf-8'))
    except Exception: j = None
    print('GET %s → %s %d 位元組 → %s' % (p, st, len(raw), fn))
    if j is not None:
        print('   欄位:', json.dumps(shape(j), ensure_ascii=False)[:900])
        if isinstance(j, dict):
            for k, v in j.items():
                if isinstance(v, list): print('   └ %s: %d 筆' % (k, len(v)))
