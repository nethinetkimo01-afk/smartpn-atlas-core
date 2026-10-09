# -*- coding: utf-8 -*-
"""舊系統(me129:5000)取資料 · 第一步:只撈【一款】試,把欄位列出來給中樞看。
  ★憑證只從環境變數 OLD_USER / OLD_PASS 讀,不寫進任何檔案、不印出來;
  ★除了登入那一個 POST(拿 session,不寫任何資料)之外,全部只用 GET;
  ★原樣存:回應的原始位元組直接寫檔,不轉格式、不挑欄、不補值。
用法: OLD_USER=… OLD_PASS=… python tools\\pull_old\\pull_old_trial.py [--base http://me129:5000] [--out DIR]"""
import os, sys, json, urllib.request, urllib.error, http.cookiejar, argparse, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ap = argparse.ArgumentParser()
ap.add_argument('--base', default='http://me129:5000')
ap.add_argument('--out', default=r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009\_試撈')
a = ap.parse_args()
U, P = os.environ.get('OLD_USER'), os.environ.get('OLD_PASS')
if not U or not P:
    print('沒有設環境變數 OLD_USER / OLD_PASS,停。'); sys.exit(2)
os.makedirs(a.out, exist_ok=True)
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
LOG = []


def get(path, name=None):
    req = urllib.request.Request(a.base + path, method='GET')
    t0 = time.time()
    try:
        with op.open(req, timeout=60) as r:
            raw = r.read(); st = r.status
    except urllib.error.HTTPError as e:
        raw = e.read(); st = e.code
    except Exception as e:
        LOG.append((path, 'ERR', repr(e)[:120])); print('  GET %-48s → 連線錯誤 %s' % (path, repr(e)[:100])); return None, None
    fn = name or (path.strip('/').replace('/', '_').replace('?', '_').replace('=', '-') + '.json')
    open(os.path.join(a.out, fn), 'wb').write(raw)          # 原樣:一個位元組都不改
    LOG.append((path, st, len(raw)))
    try:
        j = json.loads(raw.decode('utf-8'))
    except Exception:
        j = None
    print('  GET %-48s → %s  %d 位元組  %.1fs  → %s' % (path, st, len(raw), time.time() - t0, fn))
    return st, j


# ── 登入:唯一的 POST(只換取 session cookie,不寫任何業務資料)──
body = json.dumps({'username': U, 'password': P}).encode()
req = urllib.request.Request(a.base + '/api/login', data=body, headers={'Content-Type': 'application/json'}, method='POST')
try:
    with op.open(req, timeout=30) as r:
        lj = json.loads(r.read().decode('utf-8')); st = r.status
except urllib.error.HTTPError as e:
    lj = {'error': e.read().decode('utf-8', 'replace')[:100]}; st = e.code
print('登入:HTTP %s ok=%s role=%s must_change_password=%s' % (st, lj.get('ok'), (lj.get('user') or {}).get('role'), lj.get('must_change_password')))
if not lj.get('ok'):
    print('登入失敗,停。', lj.get('error')); sys.exit(1)
del P, body

def shape(j, depth=0, maxd=2):
    if isinstance(j, dict):
        return {k: (shape(v, depth + 1, maxd) if depth < maxd else type(v).__name__) for k, v in j.items()}
    if isinstance(j, list):
        return ['(%d 筆)' % len(j)] + ([shape(j[0], depth + 1, maxd)] if j and depth < maxd else [])
    return type(j).__name__ if j is not None else None

print('\n── 基本')
get('/api/health', 'health.json')
_, me = get('/api/me', 'me.json')
print('  me 欄位:', json.dumps(shape(me), ensure_ascii=False)[:300])
print('\n── 列表端點(看有哪些、各幾筆、欄位長什麼樣)')
cands = ['/api/ie/list_all', '/api/ie_model_list', '/api/models', '/api/arts', '/api/ie/assignments_by_user', '/api/users']
data = {}
for c in cands:
    st, j = get(c)
    data[c] = j
    if j is not None:
        print('     欄位:', json.dumps(shape(j), ensure_ascii=False)[:420])
# 挑一款:優先用 list_all 的第一筆 header
rows = None
for key in ('/api/ie/list_all', '/api/ie_model_list'):
    j = data.get(key)
    if isinstance(j, dict):
        for k in ('records', 'rows', 'list', 'headers', 'data', 'items', 'models'):
            if isinstance(j.get(k), list) and j[k]:
                rows = j[k]; break
    elif isinstance(j, list) and j:
        rows = j
    if rows: break
print('\n── 挑第一筆來試')
if not rows:
    print('  找不到列表筆數,停(把上面的欄位給中樞看)。'); sys.exit(0)
r0 = rows[0]
print('  第一筆內容(原樣):', json.dumps(r0, ensure_ascii=False)[:700])
hid = r0.get('id') or r0.get('header_id') or r0.get('model_id')
print('  拿來試的編號 =', hid)
print('\n── 這一款的工序明細等')
for p in ('/api/ie/%s/process' % hid, '/api/ie/detail/%s' % hid, '/api/ie/%s/sum' % hid, '/api/ie/%s/groups' % hid, '/api/ie/stages/%s' % hid):
    st, j = get(p)
    if j is not None:
        print('     欄位:', json.dumps(shape(j), ensure_ascii=False)[:600])
        if isinstance(j, dict):
            for k, v in j.items():
                if isinstance(v, list):
                    print('     └ %s: %d 筆' % (k, len(v)))
if isinstance(r0.get('model_id'), int):
    for p in ('/api/model/%s/ie' % r0['model_id'], '/api/model/%s/mp_eolr' % r0['model_id'], '/api/model/%s/arts' % r0['model_id']):
        get(p)
print('\n(試撈完。全部原樣存在:%s)' % a.out)
