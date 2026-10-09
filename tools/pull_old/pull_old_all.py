# -*- coding: utf-8 -*-
"""舊系統(me129:5000)全撈 —— 規格書修正單_20261009_舊系統遷移範圍與帳號 第二、六節。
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
st, lst = get('/api/ie/list', 'ie_list.json')
recs = lst['records']
print('header 母體 %d 筆' % len(recs))
get('/api/arts', 'arts.json'); get('/api/models', 'models.json'); get('/api/health', 'health.json'); get('/api/me', 'me.json')
for mid in sorted({am['model_id'] for r in recs for am in r.get('art_models', []) if am.get('model_id')}):
    get('/api/model/%d/arts' % mid, 'model_%d_arts.json' % mid)
SEGS = ('cutting', 'stitching', 'assembly', 'stf')


def one(hid):
    d = 'header_%d/' % hid
    for sg in SEGS:
        get('/api/ie/cell/%d?segment=%s' % (hid, sg), d + 'cell_%s.json' % sg)
    get('/api/ie/%d/sum' % hid, d + 'sum.json')
    get('/api/ie/detail/%d' % hid, d + 'detail.json')
    get('/api/ie/stages/%d' % hid, d + 'stages.json')
    get('/api/ie/%d/assignments' % hid, d + 'assignments.json')
    get('/api/ie/%d/groups' % hid, d + 'groups.json')


ids = [r['id'] for r in recs]
with ThreadPoolExecutor(max_workers=4) as ex:
    list(ex.map(one, ids))
print('121 個 header 撈完,%.0f 秒,GET %d 次,失敗 %d' % (time.time() - t0, len(LOG), len(FAIL)))
# 差額:/api/arts 的 header 編號 vs list
try:
    arts = json.load(open(os.path.join(RAW, 'arts.json'), encoding='utf-8'))['arts']
    extra = sorted({x['header_id'] for x in arts} - set(ids))
    print('/api/arts 有、list 沒有的 header 編號:%d 個' % len(extra))
    def one_extra(hid):
        get('/api/ie/detail/%d' % hid, 'extra_header_%d/detail.json' % hid)
        get('/api/ie/cell/%d?segment=cutting' % hid, 'extra_header_%d/cell_cutting.json' % hid)
        get('/api/ie/%d/assignments' % hid, 'extra_header_%d/assignments.json' % hid)
    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(one_extra, extra))
except Exception as e:
    print('差額撈取失敗:', repr(e)[:150])
# 畫面那四欄(epph)單獨存一份(從原始 list 抄,另附 detail.epph 對照)
ep = []
for r in recs:
    row = {'header_id': r['id'], 'model_name': r['model_name'], 'eolr': r['eolr'], 'source': r.get('source'),
           'list_cutting': r.get('cutting'), 'list_stitching': r.get('stitching'), 'list_assembly': r.get('assembly'), 'list_stock': r.get('stock')}
    try:
        dj = json.load(open(os.path.join(RAW, 'header_%d' % r['id'], 'detail.json'), encoding='utf-8'))
        e = (dj.get('header') or {}).get('epph') or {}
        row.update({'epph_cutting': e.get('cutting'), 'epph_stitching': e.get('stitching'), 'epph_assembly': e.get('assembly'), 'epph_stock': e.get('stock')})
    except Exception:
        pass
    ep.append(row)
json.dump(ep, open(os.path.join(a.out, 'epph四欄_畫面原值.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump({'pulled_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'base': a.base, 'get_count': len(LOG), 'failed': FAIL,
           'non200': [(p, s) for p, s, n, f in LOG if s != 200]}, open(os.path.join(a.out, '撈取記錄.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('非 200 的請求:', [(p, s) for p, s, n, f in LOG if s != 200][:20])
print('失敗:', FAIL[:10])
print('完成。原樣存在:', a.out)
