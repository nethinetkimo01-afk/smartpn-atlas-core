# -*- coding: utf-8 -*-
"""verify_segments.py —— 匯入自檢(夜間工單 1-4;★往後每次匯入都跑):
  ① ★逐段 × 逐分區 比筆數:撈回原始檔(本尊 header、換成 Excel 分區名)的列數 = 庫裡 model_ie_process 的列數;段合計對、分區不對 = 沒過
  ② 人填欄位逐格比對(只比規格上「手填」的欄,舊欄→新欄對照同 import_segment.KEYMAP,獨立重算一次,不讀匯入程式的結果):不符 0
  ③ 計算欄匯入 0 筆:standard_time、theory_operators、post_*_theory 全空;正常時間只出現在手填分區(YINGHUI 例外)
  ④ 導入版:每個有工序的 Model 版本名 = 舊系統導入,未核准
  ⑤ 兩套資料庫(工作樹版 / 10-08 版)逐表逐列內容相同(--other)
用法: python verify_segments.py --db <庫> [--backend <flask_backend>] [--other <另一顆庫>] [--out <json>]"""
import os, sys, json, re, io, csv, argparse, collections, sqlite3, hashlib

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
RAW = os.path.join(OUT, 'raw')
ap = argparse.ArgumentParser()
ap.add_argument('--db', required=True)
ap.add_argument('--backend', default=os.path.join(ROOT, 'flask_backend'))
ap.add_argument('--other', default='')
ap.add_argument('--out', default='')
a = ap.parse_args()
os.environ['ATLAS_DB'] = a.db
sys.path.insert(0, a.backend)
import database as d  # noqa: E402
CFG = json.load(open(os.path.join(OUT, '_遷移設定.json'), encoding='utf-8'))
L = lambda *p: json.load(open(os.path.join(RAW, *p), encoding='utf-8'))
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)
X = d._XLS.EXCEL_ZONE_COLS
ALIAS = {tuple(k): v for k, v in getattr(d, 'ZONE_ALIAS', {}).items()}
POSTKEY = d._POST_GROUP_KEY
RES = []


def ck(fid, name, ok, got=''):
    RES.append((fid, bool(ok), name, str(got)[:400]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:400]))
    sys.stdout.flush()


def canon(seg, z):
    return ALIAS.get((seg, z)) or ('其它直工' if z == '水蜘蛛' else z)


# 本尊 header(120 優先)
recs = L('ie_list.json')['records']
H = {}
for r in recs:
    det = L('header_%d' % r['id'], 'detail.json')['header']
    H[r['id']] = dict(name=TAIL.sub('', det.get('model_name') or r['model_name']).strip(), eolr=int(r['eolr']), arts=list(r['arts']))
excl = {h for h, v in H.items() if v['name'].upper().startswith(CFG['exclude_name_prefix'].upper())}
am = collections.defaultdict(set)
for h, v in H.items():
    if h not in excl:
        for x in v['arts']:
            am[x].add(v['name'])
o2m = {x for x, s in am.items() if len(s) > 1}
imp = {h: v for h, v in H.items() if h not in excl and [x for x in v['arts'] if x not in o2m]}
byname = collections.defaultdict(list)
for h in sorted(imp):
    byname[imp[h]['name']].append(h)


def rows(h, sg, e):
    c = L('header_%d' % h, 'cell_%s_e%d.json' % (sg, e))
    return [(z['zone'], x) for z in c['zones'] if z['zone'] != '_summary' for x in z['rows']]


chosen = {}
for nm, hs in byname.items():
    chosen[nm] = sorted(hs, key=lambda h: (0 if imp[h]['eolr'] == 120 else 1, h))[0]      # v2 條 2:120 優先,同 EOLR 先到先留 = header id 升冪(不挑列數最多)
conn = sqlite3.connect(a.db, timeout=30)
conn.row_factory = sqlite3.Row
models = {r['display_name']: r['id'] for r in conn.execute("SELECT id, display_name FROM model WHERE created_by='migration'")}
ck('V0', '主檔:%d 個鞋型 ⇒ %d 個 Model(判重 Model+ART+EOLR;一個 ART 只掛一個 Model)' % (len(byname), len(models)), set(models) == set(byname))
multi = conn.execute("SELECT art FROM ob_articles WHERE model_id IS NOT NULL GROUP BY UPPER(TRIM(art)) HAVING COUNT(DISTINCT model_id)>1").fetchall()
ck('V0b', '沒有任何 ART 掛兩個 Model', not multi, [tuple(m) for m in multi][:3])
mip_cols = {r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)')}
tot_src = tot_db = 0
for sg in SEGS:
    exp = collections.Counter(); expcells = {}
    for nm, ch in chosen.items():
        for oz, x in rows(ch, sg, imp[ch]['eolr']):
            exp[canon(sg, oz)] += 1
    mids = tuple(models.values())
    got = collections.Counter(r[0] for r in conn.execute('SELECT zone FROM model_ie_process WHERE segment=? AND model_id IN (%s)' % ','.join('?' * len(mids)), (sg,) + mids))
    ck('Z-%s' % sg, '【%s】逐分區筆數:來源 %d 列 / 庫 %d 列;分區 %s' % (sg, sum(exp.values()), sum(got.values()), ' '.join('%s %d/%d' % (z, exp[z], got[z]) for z in sorted(set(exp) | set(got)))), exp == got, {z: (exp[z], got[z]) for z in set(exp) | set(got) if exp[z] != got[z]})
    tot_src += sum(exp.values()); tot_db += sum(got.values())
    # 逐格(規格手填欄)
    bad = checked = 0
    for nm, ch in chosen.items():
        mid = models[nm]
        src = sorted([(canon(sg, oz), x) for oz, x in rows(ch, sg, imp[ch]['eolr'])], key=lambda t: (t[0], t[1].get('seq') or 0, t[1]['id']))
        dbrows = conn.execute('SELECT * FROM model_ie_process WHERE model_id=? AND segment=? ORDER BY zone, id', (mid, sg)).fetchall()
        # 同分區內依(來源 seq, id)排;庫裡依 id 排(匯入就是照這個順序寫的)
        by_zone_src = collections.defaultdict(list)
        for z, x in src:
            by_zone_src[z].append(x)
        by_zone_db = collections.defaultdict(list)
        for r in dbrows:
            by_zone_db[r['zone']].append(r)
        for z, xs in by_zone_src.items():
            ds = by_zone_db.get(z, [])
            if len(xs) != len(ds):
                bad += 1; continue
            spec = X[(sg, z)]
            for x, r in zip(xs, ds):
                for n_, key, nat, f in spec:
                    if key == 'seq':
                        continue
                    col = (POSTKEY[key.split('::')[1]] + '_' + key.split('::')[2]) if key.startswith('post::') else key
                    if nat != '手填' and not (col == 'normal_time' and (sg, z) == ('cutting', 'YINGHUI')):
                        continue
                    oldmap = {'part_name': 'process_name', 'machine_type': 'equipment_type'}
                    oldk = oldmap.get(col, col)
                    if col.endswith('_actual') and col.startswith('post_') or col in ('machine_speed', 'machine_cut_time', 'machine_qty', 'row_eolr', 'bobbin_change_time', 'manual_time', 'clamp_change_time', 'machine_time'):
                        if r[col] is not None:
                            bad += 1                      # 舊系統沒有對應欄:庫裡必須是空
                        continue
                    if col == 'actual_operators':
                        pass
                    v = x.get(oldk)
                    if col in getattr(d, 'IE_IMPORT_NUM_COLS', ()):
                        v = d._import_num(v)[0]
                    elif v == '':
                        v = None
                    dv = r[col] if col in mip_cols else None
                    checked += 1
                    if not ((v is None and dv is None) or (v is not None and dv is not None and (v == dv or (isinstance(v, (int, float)) and abs(float(v) - float(dv)) < 1e-9)))):
                        bad += 1
    ck('C-%s' % sg, '【%s】人填欄位逐格(規格手填欄,%d 格)不符 = %d' % (sg, checked, bad), bad == 0, bad)
ck('Z-all', '四段合計:來源 %d 列 = 庫 %d 列' % (tot_src, tot_db), tot_src == tot_db)
nz = {}
for c in ('standard_time', 'theory_operators', 'post_marking_theory', 'post_skiving_theory', 'post_attach_theory', 'post_edge_theory', 'post_heat_theory', 'post_polish_theory'):
    if c in mip_cols:
        nz[c] = conn.execute("SELECT COUNT(*) FROM model_ie_process WHERE updated_by='舊系統導入' AND %s IS NOT NULL" % c).fetchone()[0]
ck('N0', '計算欄匯入 0 筆:%s' % nz, all(v == 0 for v in nz.values()), nz)
ntz = conn.execute("SELECT segment, zone, COUNT(*) FROM model_ie_process WHERE updated_by='舊系統導入' AND normal_time IS NOT NULL GROUP BY segment, zone").fetchall()
formula_nt = [(r[0], r[1], r[2]) for r in ntz if any(k == 'normal_time' and nat == '公式' for n_, k, nat, f in X.get((r[0], r[1]), [])) and (r[0], r[1]) != ('cutting', 'YINGHUI')]
ck('N1', '公式分區(裁斷機/ATOM/EMMA/Laser/電腦針車)的正常時間匯入 0 筆', not formula_nt, formula_nt)
lg = conn.execute("SELECT COUNT(*) FROM ie_process WHERE header_id>=?", (100000,)).fetchone()[0]
ck('N2', '舊結構表 ie_process 沒有舊系統搬來的工序(%d 列;計算欄 tct/theory_operators/formula 不得入庫)' % lg, lg == 0, lg)
st = conn.execute("SELECT s.stage_name, s.is_approved FROM model_ie_stage s WHERE s.model_id IN (SELECT model_id FROM model_ie_process WHERE updated_by='舊系統導入') AND s.created_by='舊系統導入'").fetchall()
ck('G0', '導入版:%d 個版本,名稱全是「舊系統導入」、未核准' % len(st), st and all(r[0] == '舊系統導入' and not r[1] for r in st))
if a.other:
    o = sqlite3.connect(a.other, timeout=30)

    def dig(c, q):
        h = hashlib.sha256(); n = 0
        for r in c.execute(q):
            h.update(repr(tuple(r)).encode('utf-8')); n += 1
        return n, h.hexdigest()[:12]
    Q = {'model': "select display_name from model where created_by='migration' order by display_name",
         'model_ie_process': "select m.display_name,p.segment,p.zone,p.seq,p.part_name,p.mat_cat,p.process_name,p.normal_time,p.allowance_pct,p.layers_per_cut,p.qty_per_pair,p.cut_per_hour,p.interlock_cut,p.machine_type,p.post_marking_std,p.post_skiving_std,p.post_attach_std,p.post_edge_std,p.post_heat_std,p.post_polish_std from model_ie_process p join model m on m.id=p.model_id where p.updated_by='舊系統導入' order by 1,2,3,4,p.id",
         'row_actual': "select m.display_name,p.segment,p.zone,p.seq,a.eolr,a.actual_operators from model_ie_row_actual a join model_ie_process p on p.id=a.row_id join model m on m.id=p.model_id where p.updated_by='舊系統導入' order by 1,2,3,4,5",
         'groups': "select m.display_name,g.segment,g.zone,g.seqs,h.eolr,h.headcount from model_ie_process_group g join model m on m.id=g.model_id left join model_ie_group_headcount h on h.group_id=g.id where g.created_by='migration' order by 1,2,3,4,5"}
    for k, q in Q.items():
        x, y = dig(conn, q), dig(o, q)
        ck('B-%s' % k, '兩套相同:%s(%d 列)' % (k, x[0]), x == y, (x, y))
bad = [r for r in RES if not r[1]]
print('=' * 60)
print('匯入自檢:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
if a.out:
    json.dump([{'id': r[0], 'ok': r[1], 'name': r[2], 'got': r[3]} for r in RES], open(os.path.join(OUT, a.out), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
sys.exit(1 if bad else 0)
