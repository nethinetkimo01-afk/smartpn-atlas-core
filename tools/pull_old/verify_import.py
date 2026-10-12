# -*- coding: utf-8 -*-
"""匯入後驗收(規格 20261009導入版與匯入判準 五):唯一判準 = 工序完全導入。
  (a) 每個 header 每一段的工序列數與來源完全相同(_summary 偽列不算):舊結構表 ie_process 與 Model 本體 model_ie_process 各驗一次
  (b) 逐格比對人填欄位:【全部】匯入的工序列、每個人填欄位,值與來源相同(不是只抽 30)
  (c) 不比對段層人數(不讀 get_model_mp_derived)
  (d) 計算欄沒有從舊系統搬來:舊結構表 tct / theory_operators / formula / value_type 必須全是空;新系統 post_*_theory 全空
  (e) 導入版:每個有工序的 Model 的版本名 = 舊系統導入、未核准、未鎖定
用法: python verify_import.py --db <庫> --plan <匯入結果_xxx.json> --out <驗收結果.json>"""
import os, sys, json, re, argparse, collections, sqlite3
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ap = argparse.ArgumentParser()
ap.add_argument('--db', required=True); ap.add_argument('--plan', required=True); ap.add_argument('--out', required=True)
a = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
RAW = os.path.join(OUT, 'raw')
os.environ['ATLAS_DB'] = a.db
sys.path.insert(0, os.environ.get('IMPORT_BACKEND') or os.path.join(ROOT, 'flask_backend'))
import database as d  # noqa: E402
L = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))
plan = json.load(open(a.plan, encoding='utf-8'))
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)
OFF = 100000
HUMAN = [c for c in d.IE_IMPORT_COLS]
NUM = set(d.IE_IMPORT_NUM_COLS)
conn = d.get_conn()
conn.row_factory = sqlite3.Row
leg_cols = {r[1] for r in conn.execute('PRAGMA table_info(ie_process)')}
mod_cols = {r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)')}
res = {'a_rows': {}, 'mismatch_cells': [], 'mismatch_rows': []}
src_total = leg_total = mod_total = 0
miss_leg, miss_mod = [], []
cells_checked = cells_bad = 0
yh_cells = {'legacy': 0, 'model': 0, 'post_std_model': 0}
chosen = {p['model']: p['chosen'] for p in plan['plan']}
recs = {r['id']: r for r in L(RAW, 'ie_list.json')['records']}
imported_hdrs = []
for h, r in recs.items():
    if h in plan['excluded_1609_headers'] or h in plan['skipped_headers_all_arts_excluded']:
        continue
    imported_hdrs.append(h)


def src_rows(h, e):
    out = []
    for sg in SEGS:
        c = L(RAW, 'header_%d' % h, 'cell_%s_e%d.json' % (sg, e))
        out += [(sg, z['zone'], x) for z in c['zones'] if z['zone'] != '_summary' for x in z['rows']]
    return out


def norm(col, v):
    if col in NUM:
        nv, chg, bad = d._import_num(v)
        return nv
    return None if v == '' else v


def yh_blank(sg, x):
    """規格 20261009_60_120取版與標時處置:裁斷段 YINGHUI 區沒有正常時間的列,標時算不出來 ⇒ 匯入時留空(預期值 = 空)。"""
    return (sg == 'cutting' and x.get('zone') == 'YINGHUI' and x.get('normal_time') in (None, '')
            and x.get('standard_time') not in (None, ''))


def eq(x, y):
    if x is None or y is None:
        return x is None and y is None
    try:
        return abs(float(x) - float(y)) <= 1e-9
    except (TypeError, ValueError):
        return x == y


for h in imported_hdrs:
    e = int(recs[h]['eolr'])
    det = L(RAW, 'header_%d' % h, 'detail.json')['header']
    nm = TAIL.sub('', det.get('model_name') or recs[h]['model_name']).strip()
    sr = src_rows(h, e)
    src_total += len(sr)
    per_seg_src = collections.Counter(sg for sg, z, x in sr)
    # 舊結構表
    lr = conn.execute('SELECT * FROM ie_process WHERE header_id=? ORDER BY segment, zone, seq, id', (OFF + h,)).fetchall()
    leg_total += len(lr)
    per_seg_leg = collections.Counter(r['segment'] for r in lr)
    ok_leg = all(per_seg_leg[s] == per_seg_src[s] for s in SEGS)
    if not ok_leg:
        miss_leg.append((h, dict(per_seg_src), dict(per_seg_leg)))
    # 逐格(舊結構表)
    srt = sorted(sr, key=lambda t: (t[0], t[1] or '', t[2].get('seq') or 0, t[2]['id']))
    for (sg, zn, x), row in zip(srt, lr):
        for c in HUMAN:
            if c not in leg_cols or c not in x:
                continue
            cells_checked += 1
            exp = None if (c == 'standard_time' and yh_blank(sg, x)) else x.get(c)
            if c == 'standard_time' and yh_blank(sg, x):
                yh_cells['legacy'] += 1
            if not eq(norm(c, exp), norm(c, row[c])):
                cells_bad += 1
                if len(res['mismatch_cells']) < 20:
                    res['mismatch_cells'].append(('legacy', h, sg, zn, x.get('seq'), c, x.get(c), row[c]))
    res['a_rows'][h] = {'src': dict(per_seg_src), 'legacy': dict(per_seg_leg)}
    # Model 本體(只有本尊 header)
    mid = conn.execute("SELECT id FROM model WHERE display_name=? AND created_by='migration'", (nm,)).fetchone()
    if chosen.get(nm) == h and sr:
        mid = mid['id']
        mr = conn.execute('SELECT * FROM model_ie_process WHERE model_id=? ORDER BY id', (mid,)).fetchall()
        mod_total += len(mr)
        per_seg_mod = collections.Counter(r['segment'] for r in mr)
        if not all(per_seg_mod[s] == per_seg_src[s] for s in SEGS):
            miss_mod.append((h, dict(per_seg_src), dict(per_seg_mod)))
        for (sg, zn, x), row in zip(srt, mr):
            if row['segment'] != sg or row['zone'] != zn:
                res['mismatch_rows'].append((h, sg, zn, x.get('seq'), row['segment'], row['zone'])); continue
            for c in HUMAN:
                if c not in mod_cols or c not in x or c == 'seq':
                    continue
                v = row[c]
                if c == 'actual_operators':        # 實際人數:本尊那一版存在 model_ie_row_actual
                    ra = conn.execute('SELECT actual_operators FROM model_ie_row_actual WHERE row_id=? AND eolr=?', (row['id'], e)).fetchone()
                    v = ra[0] if ra else None
                cells_checked += 1
                exp = None if (c == 'standard_time' and yh_blank(sg, x)) else x.get(c)
                if sg == 'cutting' and zn == 'YINGHUI' and c.startswith('post_') and c.endswith('_std'):
                    if x.get(c) not in (None, ''):
                        yh_cells['post_std_model'] += 1
                    exp = None                       # Model 本體這一區的後段標時留空(舊結構表與原始檔保留)
                if c == 'standard_time' and yh_blank(sg, x):
                    yh_cells['model'] += 1
                    if v is not None:
                        res.setdefault('yinghui_not_blank', []).append((h, x.get('seq')))
                if not eq(norm(c, exp), norm(c, v)):
                    cells_bad += 1
                    if len(res['mismatch_cells']) < 20:
                        res['mismatch_cells'].append(('model', h, sg, zn, x.get('seq'), c, x.get(c), v))
            if x.get('seq') != row['seq']:
                res.setdefault('seq_changed', []).append((h, sg, zn, x.get('seq'), row['seq']))
res['yinghui_blank_cells'] = yh_cells
res.update({'headers_checked': len(imported_hdrs), 'src_rows_total': src_total, 'legacy_rows_total': leg_total, 'model_rows_total': mod_total,
            'legacy_count_mismatch_headers': miss_leg, 'model_count_mismatch_headers': miss_mod,
            'cells_checked': cells_checked, 'cells_bad': cells_bad})
# (d) 計算欄沒有搬
res['d_computed_in_legacy'] = {c: conn.execute('SELECT COUNT(*) FROM ie_process WHERE header_id>=? AND %s IS NOT NULL AND %s<>\'\'' % (c, c), (OFF,)).fetchone()[0]
                               for c in ('tct', 'theory_operators', 'formula', 'value_type', 'flag') if c in leg_cols}
res['d_post_theory_nonnull'] = sum(conn.execute('SELECT COUNT(*) FROM model_ie_process WHERE %s IS NOT NULL' % c).fetchone()[0]
                                   for c in mod_cols if c.endswith('_theory'))
# (e) 導入版
st = conn.execute("SELECT s.model_id, s.stage_name, s.is_approved FROM model_ie_stage s WHERE s.created_by=?", ('舊系統導入',)).fetchall()
res['e_import_stages'] = len(st)
res['e_not_import_name'] = sum(1 for s in st if s['stage_name'] != '舊系統導入')
res['e_approved'] = sum(1 for s in st if s['is_approved'])
res['e_locked_or_approved_rows'] = conn.execute("SELECT COUNT(*) FROM model_ie_stage_approved").fetchone()[0] if conn.execute("select 1 from sqlite_master where name='model_ie_stage_approved'").fetchone() else None
json.dump(res, open(os.path.join(OUT, a.out), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k not in ('a_rows', 'mismatch_cells', 'seq_changed', 'mismatch_rows')}, ensure_ascii=False, indent=1, default=str))
print('逐格不符前 5:', res['mismatch_cells'][:5], ' 列對不上:', res['mismatch_rows'][:3], ' seq 被重編:', len(res.get('seq_changed', [])))
