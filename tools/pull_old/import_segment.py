# -*- coding: utf-8 -*-
"""import_segment.py —— 舊系統 IE 工序明細【一段一批】匯入(夜間工單 1-4 / Jim 2026-10-09 16:46 分批規矩)。

  規矩(逐條有依據;★沒有依據的欄不匯、列進「規格缺」,不猜):
   1 只匯「規格書查得到依據」的欄位與分區:欄清單與「手填/公式」性質取自 `10_SPEC_欄位.csv`(= `IE規格書_Jim版.xlsx` 四頁籤,
     程式讀 Excel 並與 CSV 逐欄核對);舊欄→新欄對照見 KEYMAP(每一條帶依據字串)。
   2 只匯手填欄,公式欄一筆都不匯(20261009導入版與匯入判準 三 條5、條6;CLAUDE.md D-25)。標準時間、理論人數、生產目標全是公式 ⇒ 不匯。
   3 重匯前先清掉【該段】上一次匯的導入資料(model_ie_process / row_actual / 合併組 / 舊結構表 ie_process 該段),不堆疊。
   4 60/120:一律取 120 那一版當本尊;只有 60 的用 60(20261009_60_120取版與標時處置 二);人數分 EOLR 各存一份(同一個 header 的兩個 EOLR 視圖)。
   5 分區名:舊名經 `ZONE_ALIAS`(主流→針車主流、支流→針車支流、成型主區→成型主流)換成 Excel 的名字;舊 `水蜘蛛` 區 → `其它直工`
     (規格書修正單_20261004 第 8 條:「其它直工:只填實際人數(水蜘蛛、配色員在這裡)」)。
   6 一個交易;逐段×逐分區比筆數、逐格比對、計算欄 0 筆,任一不過 ⇒ 例外 ⇒ 整批回滾。
用法: python import_segment.py --segment cutting [--db <庫>] [--backend <flask_backend>] [--apply] [--masters]"""
import os, sys, json, re, io, csv, glob, time, argparse, sqlite3, collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
RAW = os.path.join(OUT, 'raw')
SPEC_CSV = r'D:\smartpn-datacenter\DC\1_規格\M1_IE\10_SPEC_欄位.csv'
OFF = 100000
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)

ap = argparse.ArgumentParser()
ap.add_argument('--segment', required=True, choices=SEGS)
ap.add_argument('--db', default='')
ap.add_argument('--backend', default=os.path.join(ROOT, 'flask_backend'))
ap.add_argument('--src-db', default=r'D:\smartpn-station\station.db')
ap.add_argument('--backup-glob', default=r'D:\smartpn-station\backup\開發站動工前\*匯入前*.db')
ap.add_argument('--apply', action='store_true')
ap.add_argument('--masters', action='store_true', help='同一個交易順便補主檔:季度/材料類(model_art_info,有這張表才補)')
ap.add_argument('--tag', default='')
a = ap.parse_args()
SEG = a.segment
if a.apply:
    DBP = a.db
    assert DBP, '--apply 要指定 --db'
    bks = [p for p in glob.glob(a.backup_glob) if time.time() - os.path.getmtime(p) < 900]
    assert bks, '找不到 15 分鐘內的整庫備份(%s),不匯入' % a.backup_glob
else:
    DBP = os.path.join(os.environ.get('TEMP', '.'), '_import_seg_dryrun.db')
    for p in (DBP, DBP + '-wal', DBP + '-shm'):
        if os.path.exists(p):
            os.remove(p)
    s = sqlite3.connect('file:' + (a.db or a.src_db).replace('\\', '/') + '?mode=ro', uri=True)
    t = sqlite3.connect(DBP)
    s.backup(t); t.commit(); t.close(); s.close()
os.environ['ATLAS_DB'] = DBP
sys.path.insert(0, a.backend)
import database as d  # noqa: E402
assert os.path.abspath(d.DB_PATH) == os.path.abspath(DBP), (d.DB_PATH, DBP)
CFG = json.load(open(os.path.join(OUT, '_遷移設定.json'), encoding='utf-8'))
L = lambda *p: json.load(open(os.path.join(RAW, *p), encoding='utf-8'))
T0 = time.time()
REPORT = {'segment': SEG, 'db': DBP, 'apply': a.apply, 'basis': {}}

# ── 規格:欄清單與性質(Excel = 10_SPEC_欄位.csv,逐欄核對)──
X = d._XLS.EXCEL_ZONE_COLS            # {(segment, zone): [(欄名, key, 性質, 公式), ...]}
csv_rows = list(csv.DictReader(io.open(SPEC_CSV, encoding='utf-8-sig')))
by_csv = collections.defaultdict(list)
for r in csv_rows:
    by_csv[(r['segment'], r['分區'])].append((''.join(r['欄位名'].split()), r['性質']))
_OVERLAY = {(sg_, nz_) for sg_, nz_, _c in getattr(d._XLS, 'EXTRA_ZONES', ())}      # 修正單覆蓋層(品包):xlsx 本來就沒有(v2 條 2-4:不是規格缺),csv 也不該有
for k, cols in X.items():
    if k in _OVERLAY:
        assert k not in by_csv, ('覆蓋層分區不該出現在 10_SPEC_欄位.csv', k)
        continue
    got = [(''.join(n.split()), nat) for n, key, nat, f in cols]
    assert by_csv[k] == got, ('10_SPEC_欄位.csv 與程式讀到的 Excel 不一致,停', k)
ALIAS = {tuple(k): v for k, v in getattr(d, 'ZONE_ALIAS', {}).items()}
POSTKEY = d._POST_GROUP_KEY

# ── 舊欄 → 新欄 對照(★每條帶依據;沒有依據的欄不在這裡 ⇒ 不匯)──
B_SPEC = '10_SPEC.md'
KEYMAP = {
    'process_name':   ('process_name',   '10_SPEC_欄位.csv「流程」手填;10_SPEC 2-1 #2 流程名稱;舊欄同名(遷移範圍與帳號 三 條5「工序名稱」)'),
    'part_name':      ('process_name',   '舊系統匯入程式 flask_backend/ie_import_cutting.py L113~L140:process_name = Excel 第 4 欄(部件名稱)、part_name = 第 2 欄(材料類別)的承接值;10_SPEC 2-2 #3/#4;Jim 16:31「部件欄…要取舊系統的部件名稱欄」'),
    'mat_cat':        ('mat_cat',        '10_SPEC 2-2 #1 材料類別 手工;遷移範圍與帳號 三 條5「材料類別」;舊欄同名'),
    'layers_per_cut': ('layers_per_cut', '10_SPEC 2-2 #5 層數 手工;舊欄同名'),
    'qty_per_pair':   ('qty_per_pair',   '10_SPEC 2-2 #6 片數/雙 手工;舊欄同名'),
    'cut_per_hour':   ('cut_per_hour',   '10_SPEC 2-2 #7 標準刀數/H 手工;舊欄同名'),
    'interlock_cut':  ('interlock_cut',  '10_SPEC 2-2 #8 連刀;舊欄同名'),
    'allowance_pct':  ('allowance_pct',  '10_SPEC 2-1 #5 / 2-2 #9 寬放率% 手工;舊欄同名'),
    'actual_operators': ('actual_operators', '10_SPEC 2-1 #9 / 2-2 #14 實際人數 手工;遷移範圍與帳號 三 條5「實際人數」;舊欄同名(分 EOLR 存於 model_ie_row_actual)'),
    'normal_time':    ('normal_time',    '10_SPEC_欄位.csv「正常時間」:該分區性質=手填 才匯;修正單_20261004 第 3/6/7 條;Jim 2026-10-09 16:38「正常時間是欄位名(手工輸入)」'),
    'machine_type':   ('equipment_type', 'F-169/M036:equipment_type 改名 machine_type(database.py L6373 註記);10_SPEC 2-1 #10 所用工具/機器名稱'),
}
for grp, col in POSTKEY.items():
    KEYMAP[col + '_std'] = (col + '_std', '10_SPEC_欄位.csv 後製「%s_標準時間」手填(裁斷機);舊欄同名' % grp)
REPORT['basis'] = {k: v[1] for k, v in KEYMAP.items()}
YINGHUI_NT = ('cutting', 'YINGHUI')       # Jim 16:38 #4:YINGHUI 區匯正常時間(舊資料沒有值,實得 0 列)


def canon_zone(seg, z):
    if (seg, z) in ALIAS:
        return ALIAS[(seg, z)]
    if z == '水蜘蛛':
        return '其它直工'
    return z


# ── 範圍(與前次相同的判準)──
recs = L('ie_list.json')['records']
H = {}
for r in recs:
    det = L('header_%d' % r['id'], 'detail.json')['header']
    nm = TAIL.sub('', det.get('model_name') or r['model_name']).strip()
    H[r['id']] = dict(id=r['id'], name=nm, eolr=int(r['eolr']), arts=list(r['arts']), season=r.get('season'), material=r.get('material'))
excl = {h for h, v in H.items() if v['name'].upper().startswith(CFG['exclude_name_prefix'].upper())}
art_models = collections.defaultdict(set)
for h, v in H.items():
    if h not in excl:
        for x in v['arts']:
            art_models[x].add(v['name'])
one_to_many = {x for x, s in art_models.items() if len(s) > 1}
assert one_to_many == set(CFG['expect_one_to_many']), '一對多 ART 與裁定名單不同,停'
imp = {}
for h, v in H.items():
    if h in excl:
        continue
    v['arts_kept'] = [x for x in v['arts'] if x not in one_to_many]
    if v['arts_kept']:
        imp[h] = v


def cell_rows(h, sg, e):
    c = L('header_%d' % h, 'cell_%s_e%d.json' % (sg, e))
    return [(z['zone'], x) for z in c['zones'] if z['zone'] != '_summary' for x in z['rows']]


def total_rows(h):
    return sum(len(cell_rows(h, sg, imp[h]['eolr'])) for sg in SEGS)


by_name = collections.defaultdict(list)
for h in sorted(imp):
    by_name[imp[h]['name']].append(h)
chosen = {}
for nm, hs in by_name.items():
    cand = sorted(hs, key=lambda h: (0 if imp[h]['eolr'] == 120 else 1, h))      # v2 條 2:120 優先,同 EOLR 先到先留 = header id 升冪(不挑列數最多)
    chosen[nm] = cand[0]

conn = d.get_conn()
conn.execute('BEGIN')
try:
    models = {r['display_name']: r['id'] for r in conn.execute("SELECT id, display_name FROM model WHERE created_by='migration'")}
    miss = [nm for nm in by_name if nm not in models]
    assert not miss, ('主檔裡找不到這些鞋型的 Model(先做主檔),停', miss[:5])
    mids = tuple(models.values())
    qm = ','.join('?' * len(mids))
    # ── 3 清掉該段上一次的導入資料 ──
    old_ids = [r[0] for r in conn.execute('SELECT id FROM model_ie_process WHERE segment=? AND model_id IN (%s)' % qm, (SEG,) + mids)]
    n_clear = len(old_ids)
    for i in range(0, len(old_ids), 500):
        part = old_ids[i:i + 500]
        conn.execute('DELETE FROM model_ie_row_actual WHERE row_id IN (%s)' % ','.join('?' * len(part)), part)
        for t in ('model_ie_post_value', 'model_ie_post_actual'):
            try:
                conn.execute('DELETE FROM %s WHERE row_id IN (%s)' % (t, ','.join('?' * len(part))), part)
            except sqlite3.OperationalError:
                pass
    conn.execute('DELETE FROM model_ie_process WHERE segment=? AND model_id IN (%s)' % qm, (SEG,) + mids)
    gids = [r[0] for r in conn.execute("SELECT id FROM model_ie_process_group WHERE segment=? AND created_by='migration' AND model_id IN (%s)" % qm, (SEG,) + mids)]
    for i in range(0, len(gids), 500):
        part = gids[i:i + 500]
        conn.execute('DELETE FROM model_ie_group_headcount WHERE group_id IN (%s)' % ','.join('?' * len(part)), part)
        conn.execute('DELETE FROM model_ie_process_group WHERE id IN (%s)' % ','.join('?' * len(part)), part)
    n_leg_clear = conn.execute('DELETE FROM ie_process WHERE segment=? AND header_id>=?', (SEG, OFF)).rowcount
    REPORT['cleared'] = {'model_ie_process': n_clear, 'groups': len(gids), 'ie_process_舊結構': n_leg_clear}
    # ── 4 逐 Model 匯入該段 ──
    mip_cols = {r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)')}
    exp_count = collections.Counter()          # (新分區) -> 應有列數
    ins_count = collections.Counter()
    src_by_zone = collections.Counter()        # (舊分區) -> 來源列數(本尊 header)
    cell_chk = []                              # (row_id, {col: expected})
    unmapped = collections.defaultdict(collections.Counter)   # (新分區, 舊欄) -> 有值列數(沒有去處,不匯)
    blank_spec = collections.defaultdict(collections.Counter)  # (新分區, 新欄) -> 列數(規格有欄、舊系統沒有對應欄)
    n_rows = n_grp = n_hc = n_act2 = n_reseq = models_done = 0
    nonspec_zone = collections.Counter()
    post_reports = []                          # 中樞 1620 條 8:逐 Model 的 post 組導入報告(不得靜默)
    for nm, ch in chosen.items():
        mid = models[nm]
        e_own = imp[ch]['eolr']
        rows = cell_rows(ch, SEG, e_own)
        if not rows:
            continue
        models_done += 1
        sid = d._model_ensure_stage(conn, mid, '舊系統導入')
        conn.execute("UPDATE model_ie_stage SET stage_name=?, created_by=?, is_approved=0 WHERE id=?", ('舊系統導入', '舊系統導入', sid))
        used = collections.defaultdict(set)
        idmap = {}
        post_imp = []                              # (新列 id, 段, 分區, 舊列資料) ⇒ 條 8:依有值的 post 組自動建組 + 逐格對帳
        # 同分區依 seq 排,序號衝突順延(seq 是渲染層列序,10_SPEC 2-2 註:同分區 seq 在真庫已重複,存欄位等於把錯的鍵固化)
        ordered = sorted(rows, key=lambda t: (t[0], t[1].get('seq') or 0, t[1]['id']))
        for oz, x in ordered:
            src_by_zone[oz] += 1
            nz = canon_zone(SEG, oz)
            spec = X.get((SEG, nz))
            if spec is None:
                nonspec_zone[(oz, nz)] += 1
                continue
            exp_count[nz] += 1
            vals = {}
            keys_in_zone = {key: (nat, f) for n_, key, nat, f in spec}
            for n_, key, nat, f in spec:
                if key == 'seq':
                    continue
                if key.startswith('post::'):
                    grp, kind = key.split('::')[1], key.split('::')[2]
                    newcol = POSTKEY[grp] + '_' + kind
                else:
                    newcol = key
                if nat != '手填' and not (newcol == 'normal_time' and (SEG, nz) == YINGHUI_NT):
                    continue                                   # 公式欄:一筆都不匯
                oldkey = KEYMAP[newcol][0] if newcol in KEYMAP else None
                if oldkey is None:
                    blank_spec[(nz, newcol)][oz] += 1          # 規格有這欄、舊系統沒有對應欄
                    continue
                v = x.get(oldkey)
                if newcol in getattr(d, 'IE_IMPORT_NUM_COLS', ()):
                    v, chg, bad = d._import_num(v)
                elif v == '':
                    v = None
                if newcol == 'interlock_cut' and v is not None:
                    v = int(v)
                vals[newcol] = v
            # 舊欄有值、但沒有去處(規格該區沒有這一欄 / 是公式欄 / 舊欄沒有依據)
            for ok in ('part_name', 'mat_cat', 'equipment_type', 'layers_per_cut', 'qty_per_pair', 'cut_per_hour', 'interlock_cut', 'normal_time',
                       'standard_time', 'theory_operators', 'tct', 'formula', 'value_type', 'flag', 'source_sheet', 'allowance_pct'):
                if x.get(ok) not in (None, '', 0, 0.0):
                    dest = [nc for nc, (o, _b) in KEYMAP.items() if o == ok and nc in vals]
                    if not dest:
                        unmapped[(nz, ok)][oz] += 1
            for ok in [k for k in x if k.startswith('post_') and k.endswith('_std') and x.get(k) not in (None, '', 0, 0.0)]:
                if ok not in vals:
                    unmapped[(nz, ok)][oz] += 1
            # seq
            s = x.get('seq') or 0
            try:
                s = int(s)
            except (TypeError, ValueError):
                s = 0
            pool = used[nz]
            if s <= 0 or s in pool:
                s = (max(pool) + 1) if pool else 1
                while s in pool:
                    s += 1
                n_reseq += 1
            pool.add(s)
            dyn = [c for c in vals if c in mip_cols]
            cols = ['model_id', 'eolr', 'segment', 'zone', 'seq', 'stage_id', 'updated_by'] + dyn + ['updated_at']
            params = [mid, d.CANON_EOLR, SEG, nz, s, sid, '舊系統導入'] + [vals[c] for c in dyn]
            ph = ','.join(['?'] * (7 + len(dyn)) + ["datetime('now')"])
            conn.execute('INSERT INTO model_ie_process (%s) VALUES (%s)' % (','.join(cols), ph), params)
            rid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
            ins_count[nz] += 1
            n_rows += 1
            idmap[x['id']] = (rid, s, nz)
            post_imp.append((rid, SEG, nz, x))
            cell_chk.append((rid, {c: vals[c] for c in vals if c in mip_cols}))
            if vals.get('actual_operators') is not None:
                d.row_actual_set(conn, rid, e_own, vals['actual_operators'], '舊系統導入')
        # 第二個 EOLR 視圖(本尊是 60 時,舊系統預設視圖 120)與合併組
        views = [(e_own, rows)]
        if e_own != 120:
            c2 = L('header_%d' % ch, 'cell_%s.json' % SEG)
            views.append((120, [(z['zone'], x) for z in c2['zones'] if z['zone'] != '_summary' for x in z['rows']]))
        groups = {}
        for ev, rws in views:
            for oz, x in rws:
                nid = idmap.get(x['id'])
                if not nid:
                    continue
                if ev != e_own and x.get('actual_operators') not in (None, ''):
                    d.row_actual_set(conn, nid[0], ev, d._import_num(x['actual_operators'])[0], '舊系統導入'); n_act2 += 1
                gi = x.get('group_info')
                if isinstance(gi, str):
                    try: gi = json.loads(gi)
                    except Exception: gi = None
                if isinstance(gi, dict) and gi.get('group_id') is not None:
                    g = groups.setdefault((nid[2], gi['group_id']), {'seqs': [], 'hc': {}, 'note': gi.get('note') or ''})
                    if ev == e_own and nid[1] not in g['seqs']:
                        g['seqs'].append(nid[1])
                    g['hc'][ev] = gi.get('headcount')
        for (nz, gid), g in groups.items():
            seqs = sorted(g['seqs'])
            if len(seqs) < 2:
                continue
            conn.execute('INSERT INTO model_ie_process_group(model_id, stage_id, segment, zone, seqs, note, created_by) VALUES (?,?,?,?,?,?,?)',
                         (mid, sid, SEG, nz, json.dumps(seqs), g['note'], 'migration'))
            ngid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
            n_grp += 1
            for ev, hcv in g['hc'].items():
                if hcv is not None:
                    conn.execute("INSERT INTO model_ie_group_headcount(group_id, eolr, headcount, updated_by, updated_at) VALUES (?,?,?,?,datetime('now'))", (ngid, ev, hcv, 'migration')); n_hc += 1
        # ★中樞 20261010_1620 條 8(C-1393):本段重匯會清掉該段舊的 post 長表值,所以必須在這裡把『有值的 post 組』重新建起來並逐格對帳——
        #   不做的話 post 組在、值全沒了(畫面看起來空白,而來源有值)。只建有值的組、created_by='import';對帳不符 ⇒ PostImportMismatch ⇒ 整批回滾。
        if SEG == 'cutting' and post_imp:
            pr = d._import_post_groups(conn, mid, post_imp, '舊系統導入', imp[ch]['arts_kept'][0])
            pr['model'] = nm
            post_reports.append(pr)
    # ── 主檔補欄:季度/材料類(遷移範圍與帳號 二 類 A)──
    n_info = 0
    if a.masters and conn.execute("SELECT 1 FROM sqlite_master WHERE name='model_art_info'").fetchone():
        for nm, hs in by_name.items():
            mid = models[nm]
            for h in hs:
                v = imp[h]
                for art in v['arts_kept']:
                    conn.execute("INSERT INTO model_art_info(model_id, art, season, material, updated_at, updated_by) VALUES (?,?,?,?,datetime('now'),?) "
                                 "ON CONFLICT(model_id, art) DO UPDATE SET season=COALESCE(excluded.season, model_art_info.season), "
                                 "material=COALESCE(excluded.material, model_art_info.material), updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                                 (mid, art, v['season'] or None, v['material'] or None, '舊系統導入'))
                    n_info += 1
    # ── 6 驗收(任一不過 ⇒ 例外 ⇒ 整批回滾)──
    got = collections.Counter(r[0] for r in conn.execute('SELECT zone FROM model_ie_process WHERE segment=? AND model_id IN (%s)' % qm, (SEG,) + mids))
    assert got == ins_count == exp_count, ('逐分區筆數對不上', dict(got), dict(ins_count), dict(exp_count))
    assert not nonspec_zone, ('有舊分區在規格(Excel)裡找不到對應分區 ⇒ 不匯、停', dict(nonspec_zone))
    assert sum(src_by_zone.values()) == n_rows, ('來源列數與匯入列數不同', sum(src_by_zone.values()), n_rows)
    bad = 0
    for rid, exp in cell_chk:
        row = conn.execute('SELECT * FROM model_ie_process WHERE id=?', (rid,)).fetchone()
        for c, v in exp.items():
            if not ((row[c] is None and v is None) or (row[c] is not None and v is not None and (row[c] == v or (isinstance(v, (int, float)) and abs(float(row[c]) - float(v)) < 1e-9)))):
                bad += 1
    assert bad == 0, ('人填欄位不符', bad)
    computed = {}
    for c in ('standard_time', 'theory_operators', 'post_marking_theory', 'post_skiving_theory', 'post_attach_theory', 'post_edge_theory', 'post_heat_theory', 'post_polish_theory'):
        if c in mip_cols:
            computed[c] = conn.execute('SELECT COUNT(*) FROM model_ie_process WHERE segment=? AND model_id IN (%s) AND %s IS NOT NULL' % (qm, c), (SEG,) + mids).fetchone()[0]
    nt_bad = conn.execute("SELECT zone, COUNT(*) FROM model_ie_process WHERE segment=? AND model_id IN (%s) AND normal_time IS NOT NULL GROUP BY zone" % qm, (SEG,) + mids).fetchall()
    handfill_nt = {z for (s_, z), cols in X.items() if s_ == SEG and any(key == 'normal_time' and nat == '手填' for n_, key, nat, f in cols)} | {YINGHUI_NT[1] if SEG == YINGHUI_NT[0] else ''}
    nt_in_formula_zone = [(z, n) for z, n in nt_bad if z not in handfill_nt]
    assert all(v == 0 for v in computed.values()), ('計算欄有值,不該匯', computed)
    assert not nt_in_formula_zone, ('公式分區的正常時間有值,不該匯', nt_in_formula_zone)
    conn.commit()
except BaseException:
    conn.rollback(); conn.close(); raise
conn.close()
REPORT.update({'rows_imported': n_rows, 'by_zone': dict(ins_count), 'expected_by_zone': dict(exp_count), 'source_by_old_zone': dict(src_by_zone),
               'seq_renumbered': n_reseq, 'groups': n_grp, 'group_headcounts': n_hc, 'actual_second_view': n_act2, 'cells_checked_rows': len(cell_chk), 'cells_bad': bad,
               'computed_cols_nonnull': computed, 'masters_info_rows': n_info,
               'unmapped_values_not_imported': {'%s|%s' % k: dict(v) for k, v in unmapped.items()},
               'spec_cols_no_old_field': {'%s|%s' % k: sum(v.values()) for k, v in blank_spec.items()},
               'post_groups_by_model': post_reports,
               'post_cells_source': sum(r['cells_source'] for r in post_reports), 'post_cells_visible': sum(r['cells_visible'] for r in post_reports),
               'models_with_rows': models_done, 'elapsed_s': round(time.time() - T0, 1)})
fn = os.path.join(OUT, '匯入批次_%s_%s.json' % (SEG, a.tag or ('正式' if a.apply else '演練')))
json.dump(REPORT, open(fn, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in REPORT.items() if k not in ('basis', 'unmapped_values_not_imported', 'spec_cols_no_old_field')}, ensure_ascii=False, indent=1))
print('規格有欄、舊系統無對應欄(留空):', {k: v for k, v in REPORT['spec_cols_no_old_field'].items()})
print('舊欄有值、沒有去處(不匯):', {k: sum(v.values()) for k, v in REPORT['unmapped_values_not_imported'].items()})
