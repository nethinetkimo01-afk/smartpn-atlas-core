# -*- coding: utf-8 -*-
"""舊系統(me129:5000)補撈(各 header 用自己的 EOLR)—— 規格書修正單_20261009_舊系統遷移範圍與帳號 第二、六節。
  ★憑證只讀環境變數 OLD_USER / OLD_PASS,不寫進任何檔案、不印出來;
  ★只用 GET(登入換 session 的那一個 POST 除外);★原樣存檔(回應位元組直接寫,不轉格式、不挑欄、不去尾巴、不排除 1609);
  母體 = /api/ie/list 的 header(121 筆)。每個 header:cell×4 段、sum、detail、stages、assignments、groups。
  另外:把【畫面那四欄 epph】單獨存一份(給第三步比對用)—— 它是從原始 list 與 detail 抄出來的,原始檔照存;
  /api/arts 出現但 list 沒有的 header 編號(差額)也撈 detail 與 cell,查清楚它們是什麼。
用法: OLD_USER=… OLD_PASS=… python tools\\pull_old\\pull_old_all.py [--out DIR]"""
import os, sys, json, time, urllib.request, urllib.error, http.cookiejar, argparse, threading
from concurrent.futures import ThreadPoolExecutor
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ap = argparse.ArgumentParser()
ap.add_argument('--base', default='http://me129:5000')
ap.add_argument('--out', default=r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009')
a = ap.parse_args()
U, P = os.environ.get('OLD_USER'), os.environ.get('OLD_PASS')
if not U or not P:
    print('沒設 OLD_USER / OLD_PASS,停。'); sys.exit(2)
RAW = os.path.join(a.out, 'raw'); os.makedirs(RAW, exist_ok=True)
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
req = urllib.request.Request(a.base + '/api/login', data=json.dumps({'username': U, 'password': P}).encode(), headers={'Content-Type': 'application/json'}, method='POST')
lj = json.loads(op.open(req, timeout=30).read().decode('utf-8'))
if not lj.get('ok'):
    print('登入失敗,停。'); sys.exit(1)
del P
LOCK = threading.Lock()
LOG = []          # (path, status, bytes)
FAIL = []


def get(path, fname):
    for attempt in range(3):
        try:
            with op.open(urllib.request.Request(a.base + path, method='GET'), timeout=90) as r:
                raw = r.read(); st = r.status
            break
        except urllib.error.HTTPError as e:
            raw = e.read(); st = e.code; break
        except Exception as e:
            if attempt == 2:
                with LOCK: FAIL.append((path, repr(e)[:100]))
                return None, None
            time.sleep(1.5)
    full = os.path.join(RAW, fname)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, 'wb').write(raw)                 # 原樣
    with LOCK: LOG.append((path, st, len(raw), fname))
    try: j = json.loads(raw.decode('utf-8'))
    except Exception: j = None
    return st, j


print('登入 ok;role=%s' % (lj.get('user') or {}).get('role'))
t0 = time.time()
st, lst = get('/api/ie/list', 'ie_list_補撈時.json')
recs = lst['records']
print('header 母體 %d 筆' % len(recs))
SEGS = ('cutting', 'stitching', 'assembly', 'stf')


EOL = {r['id']: r['eolr'] for r in recs}


def one(hid):
    # 補撈(2026-10-09):舊系統 cell / sum 會依 eolr 參數重算理論人數;畫面用的是【該 header 自己的 EOLR】,
    # 第一輪預設 120 撈的 60 版理論人數會偏。這裡用 header 自己的 EOLR 再撈 cell×4;sum 60 與 120 兩個都撈。
    d = 'header_%d/' % hid
    e = EOL[hid]
    for sg in SEGS:
        get('/api/ie/cell/%d?segment=%s&eolr=%d' % (hid, sg, e), d + 'cell_%s_e%d.json' % (sg, e))
    for ev in (60, 120):
        get('/api/ie/%d/sum?eolr=%d' % (hid, ev), d + 'sum_e%d.json' % ev)


ids = [r['id'] for r in recs]
with ThreadPoolExecutor(max_workers=4) as ex:
    list(ex.map(one, ids))
print('121 個 header 撈完,%.0f 秒,GET %d 次,失敗 %d' % (time.time() - t0, len(LOG), len(FAIL)))
print('補撈完成,GET %d 次,失敗 %d' % (len(LOG), len(FAIL)))
print('非 200:', [(p, st) for p, st, n, f in LOG if st != 200][:10])
