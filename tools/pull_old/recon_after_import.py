# -*- coding: utf-8 -*-
"""匯入後逐格對帳資料:從【已匯入的庫】(不是複本重算)讀每個 header 對應的 Model 在新系統算出的四段人數,
輸出 匯入後_重算結果.json(格式同 重算結果_新系統.json,給 build_diff_xlsx.py 出差異表與驗收 (c) 用)。
  本尊 header(工序列進了 Model 本體)→ 有 derived;同鞋型但工序列沒進本體的 header → 不可比(why 說明);沒有工序 → 不可比。
  另外:本尊是 60 的 header,也有 120 視圖(實際人數/合併組有搬) → 另比一次 120(輸出在 second_view)。
用法: python recon_after_import.py --db <庫> --plan <匯入結果_xxx.json> [--out 匯入後_重算結果.json]"""
import os, sys, json, re, argparse, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ap = argparse.ArgumentParser()
ap.add_argument('--db', required=True)
ap.add_argument('--plan', required=True)
ap.add_argument('--out', default='匯入後_重算結果.json')
a = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
RAW = os.path.join(OUT, 'raw')
os.environ['ATLAS_DB'] = a.db
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as d  # noqa: E402
assert os.path.abspath(d.DB_PATH) == os.path.abspath(a.db)
L = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))
plan = json.load(open(a.plan, encoding='utf-8'))
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)
conn = d.get_conn()
res = {}
second = {}
chosen = {p['model']: p['chosen'] for p in plan['plan']}
recs = L(RAW, 'ie_list.json')['records']
one = set(plan['one_to_many_arts'])
for r in recs:
    h = r['id']
    if h in plan['excluded_1609_headers']:
        continue
    det = L(RAW, 'header_%d' % h, 'detail.json')['header']
    nm = TAIL.sub('', det.get('model_name') or r['model_name']).strip()
    e = int(r['eolr'])
    info = {'model_name': nm}
    if h in plan['skipped_headers_all_arts_excluded']:
        info['why'] = '因 ART 一對多整個不匯入(這個 header 的 ART 全是被裁定刪除的那 10 個)'
        res[h] = info; continue
    m = conn.execute("SELECT id FROM model WHERE display_name=? AND created_by='migration'", (nm,)).fetchone()
    if not m:
        info['why'] = '新系統找不到同名 Model(不該發生)'; res[h] = info; continue
    mid = m['id']
    info['model_id'] = mid
    if chosen.get(nm) != h:
        info['why'] = '同鞋型另有工序列更多的 header(%s)當本尊;這個 header 的工序列只留在舊結構表,不進 Model 本體' % chosen.get(nm)
        res[h] = info; continue
    n = conn.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (mid,)).fetchone()[0]
    if not n:
        res[h] = info; continue
    der = d.get_model_mp_derived(mid, e)
    info['derived'] = {'theory': der['theory'], 'actual': der['actual'], 'seg': {sg: der.get(sg) for sg in SEGS},
                       'total_mp': der.get('total_mp'), 'total_mp_actual': der.get('total_mp_actual')}
    info['new_rows'] = n
    res[h] = info
    if e == 60:
        d2 = d.get_model_mp_derived(mid, 120)
        second[h] = {'theory': d2['theory'], 'actual': d2['actual'], 'seg': {sg: d2.get(sg) for sg in SEGS}}
conn.close()
json.dump({'db': a.db, 'built_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'headers': res, 'second_view_120': second},
          open(os.path.join(OUT, a.out), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('header %d;有算出人數 %d;不可比(含沒工序/工序列沒進本體/整個不匯入)%d;60 本尊另有 120 視圖 %d'
      % (len(res), sum(1 for v in res.values() if v.get('derived')), sum(1 for v in res.values() if not v.get('derived')), len(second)))
