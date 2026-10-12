# -*- coding: utf-8 -*-
"""import_old_ie.py —— 舊系統 IE 資料匯入新系統(規格 20261009舊系統遷移範圍與帳號 + 20261009_ART一對多Model的處置)。

  只讀 `舊系統資料_20261009\\raw\\` 的原樣檔,寫的是 --db 指的庫(預設 = 5140 庫的【複本】做演練;--apply 才寫真庫)。
  整批一個交易:任何一步丟例外 ⇒ 整批 rollback。匯入前備份由呼叫者做(--apply 會檢查 10 分鐘內有「匯入前」備份)。

  範圍:ie_list.json 的 121 筆 header(★102 筆清單外的不匯);排除設定檔指定名稱的 Model 全部(Jim 10:10 裁定跳過的那個鞋型)。
  轉換:鞋型名去掉「Target Output…」尾巴;去尾後同名 → 一個鞋型一個同名 Model;ART 全掛上去。
        同一個 ART 出現在 2 個以上【鞋型】⇒ 在每個 Model 底下都不建立(Jim 11:54 裁定);只在同一鞋型的 60/120 兩個 header 都有 ⇒ 正常。
  工序:★共用一份(本尊列)。同鞋型有多個 header 時:先取 EOLR=120(只有 60 取 60),同 EOLR 內【先到先留 = header id 升冪第一個】當本尊
        (規格書修正單_20261012_唯一值重複…_v2 條 1~3;Jim 2026-10-12 14:01/14:03 選甲;★不挑列數最多),
        走新系統自己的橋 materialize_model_ie_from_art;沒被選中的 header 的工序列只留在舊結構表 ie_process(原樣保存,不進 Model 本體,報告逐一列出)。
        合併組與人數、實際人數:分 EOLR 各存一份(本尊 header 的兩個 EOLR 視圖)。
  舊結構表(ob_header / ob_articles / ie_process):照 129 現場的形狀留一份(header 編號 = 100000 + 舊編號,可回溯);
        指派(ie_assignments)掛在這些 header 上,與舊系統逐 header 一一對應。
  帳號:15 個,預設密碼 = 帳號名、強制首次登入改密碼;舊密碼一個都不讀。
用法: python import_old_ie.py [--db <庫>] [--apply]"""
import os, sys, json, re, shutil, sqlite3, time, argparse, collections, glob

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
RAW = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009\raw'
OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
OFF = 100000
IMPORT_STAGE = '舊系統導入'
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)
CFG = json.load(open(os.path.join(OUT, '_遷移設定.json'), encoding='utf-8'))      # 帳號清單與裁定名單放資料中心,不進程式庫
EXPECT_ONE_TO_MANY = set(CFG['expect_one_to_many'])

ACCOUNTS = [tuple(x) for x in CFG['accounts']]      # (帳號名, 新角色, 顯示名稱或 None, 備註)


ap = argparse.ArgumentParser()
ap.add_argument('--db', default='')
ap.add_argument('--apply', action='store_true')
ap.add_argument('--tag', default='')
ap.add_argument('--backend', default=os.path.join(ROOT, 'flask_backend'), help='要用哪一版的 database.py(10-08 安裝版的 flask_backend 路徑)')
ap.add_argument('--src-db', default=r'D:\smartpn-station\station.db', help='演練時複製哪顆庫')
ap.add_argument('--backup-glob', default=r'D:\smartpn-station\backup\開發站動工前\*匯入前*.db')
a = ap.parse_args()
REAL = r'D:\smartpn-station\station.db'
if a.apply:
    DBP = a.db or REAL
    bks = [p for p in glob.glob(a.backup_glob) if time.time() - os.path.getmtime(p) < 600]
    assert bks, '找不到 10 分鐘內的「匯入前」整庫備份(先跑 python tools\\dev_backup.py 匯入前),不匯入'
else:
    DBP = os.path.join(os.environ.get('TEMP', '.'), '_import_dryrun.db')
    for p in (DBP, DBP + '-wal', DBP + '-shm'):
        if os.path.exists(p):
            os.remove(p)
    s = sqlite3.connect('file:' + a.src_db.replace('\\', '/') + '?mode=ro', uri=True)
    t = sqlite3.connect(DBP)
    s.backup(t); t.commit(); t.close(); s.close()
os.environ['ATLAS_DB'] = DBP
sys.path.insert(0, a.backend)
import database as d  # noqa: E402
assert os.path.abspath(d.DB_PATH) == os.path.abspath(DBP), (d.DB_PATH, DBP)
L = lambda *p: json.load(open(os.path.join(RAW, *p), encoding='utf-8'))
T0 = time.time()
REPORT = {'db': DBP, 'apply': a.apply}

# ── 1 讀來源、算範圍 ──
recs = L('ie_list.json')['records']
assert len(recs) == 121, len(recs)
H = {}
for r in recs:
    det = L('header_%d' % r['id'], 'detail.json')['header']
    nm = TAIL.sub('', det.get('model_name') or r['model_name']).strip()
    H[r['id']] = dict(id=r['id'], name=nm, eolr=int(r['eolr']), arts=list(r['arts']), season=r.get('season'),
                      material=r.get('material'), category=det.get('category'), run=det.get('run'))
excl_1609 = [h for h, v in H.items() if v['name'].upper().startswith(CFG['exclude_name_prefix'].upper())]
kept = {h: v for h, v in H.items() if h not in excl_1609}
REPORT['header_total'] = len(H)
REPORT['excluded_1609_headers'] = sorted(excl_1609)
art_models = collections.defaultdict(set)
for h, v in kept.items():
    for x in v['arts']:
        art_models[x].add(v['name'])
one_to_many = {x for x, s in art_models.items() if len(s) > 1}
assert one_to_many == EXPECT_ONE_TO_MANY, ('一對多的 ART 與裁定名單不同,停', sorted(one_to_many ^ EXPECT_ONE_TO_MANY))
REPORT['one_to_many_arts'] = sorted(one_to_many)
skipped_headers, imp = [], {}
for h, v in kept.items():
    v['arts_kept'] = [x for x in v['arts'] if x not in one_to_many]
    if not v['arts_kept']:
        skipped_headers.append(h)
    else:
        imp[h] = v
REPORT['skipped_headers_all_arts_excluded'] = sorted(skipped_headers)
# ★唯一值(Model + ART + EOLR)重複 → 先到先留、後到不匯(v2 條 1;Jim 2026-10-12 13:56)。先到 = header id 升冪(條 2)。
#   不合併、不覆蓋;ART 全被擋光的 header 整個不匯。逐筆記進報告(哪個 ART、保留哪個 header、不匯哪個)。
_seen, uq_dup_arts = {}, []
for h in sorted(imp):
    v = imp[h]
    _kept = []
    for x in v['arts_kept']:
        k_ = (v['name'], x.strip().upper(), v['eolr'])
        if k_ in _seen:
            uq_dup_arts.append({'model': v['name'], 'art': x, 'eolr': v['eolr'], 'kept_header': _seen[k_], 'skipped_header': h})
        else:
            _seen[k_] = h
            _kept.append(x)
    v['arts_kept'] = _kept
dup_headers_skipped = [h for h in sorted(imp) if not imp[h]['arts_kept']]
for h in dup_headers_skipped:
    del imp[h]
REPORT['unique_dup_arts'] = uq_dup_arts
REPORT['unique_dup_headers_skipped_whole'] = dup_headers_skipped
by_name = collections.defaultdict(list)
for h, v in sorted(imp.items()):
    by_name[v['name']].append(h)


def cell(h, sg, e):
    c = L('header_%d' % h, 'cell_%s_e%d.json' % (sg, e))
    return [x for z in c['zones'] if z['zone'] != '_summary' for x in z['rows']]


def is_yinghui_blank(sg, x):
    nt = x.get('normal_time')
    return (sg == 'cutting' and x.get('zone') == 'YINGHUI' and nt in (None, '')
            and x.get('standard_time') not in (None, ''))


def nrows(h):
    return sum(len(cell(h, sg, imp[h]['eolr'])) for sg in SEGS)


# ── 2 開寫:一個交易 ──
conn = d.get_conn()
conn.execute('BEGIN')
try:
    # 2.1 帳號
    uid = {}
    for un, role, dn, note in ACCOUNTS:
        conn.execute("INSERT INTO sys_users (username, display_name, role, password_hash, active, must_change_password, created_by, updated_at) "
                     "VALUES (?,?,?,?,1,1,'migration',datetime('now'))", (un, dn or un, role, d._hash_pw(un)))
        uid[un] = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        conn.execute("INSERT INTO activity_log(category,actor,actor_role,action,target,result,detail) VALUES (?,?,?,?,?,?,?)",
                     ('account', '系統(舊資料遷移)', 'system', '遷移建立帳號', un, '成功',
                      '角色=%s;%s;首次登入強制改密碼;舊系統密碼未讀取' % (role, note or '一般')))
    REPORT['accounts'] = len(uid)
    # 2.2 主檔:Model / 舊結構 header / ART
    # ★只匯人填的欄位(規格 20261009導入版與匯入判準 三):舊結構表也一樣,計算欄(tct / theory_operators / formula / value_type)
    #   與狀態欄(flag / is_locked / source_sheet / group_info / id / stage)一律不搬,讓新系統自己算;群組另走 model_ie_process_group。
    leg_cols = {r[1] for r in conn.execute('PRAGMA table_info(ie_process)')} & set(d.IE_IMPORT_COLS)
    model_id, n_art, n_hdr, n_leg = {}, 0, 0, 0
    leg_rows = {}                                   # h -> [(legacy_id, old_row_id, seg, row)]
    yh_blank = {}                                   # h -> 被留空的 YINGHUI 標時格數
    yh_post_rows = {}                               # h -> 被留空後段標時的 YINGHUI 列數(Model 本體)
    for nm, hs in by_name.items():
        # ★規格書修正單_20261012_Model欄匯空值_規格缺1結案(Jim 2026-10-12 15:07『原始資料 Model 列都是空的,你該匯入空值』):
        #   Model 欄(model_key)匯【空值】,鞋名只放 display_name;★不得把鞋名或任何推導值塞進 Model 欄。manager 之後在 Model 管理逐筆補。
        #   一個鞋名仍是一個 model 列(IE 本體的歸屬節點,以 id 為鍵);model_key 空字串可有多筆(M060 部分唯一索引只管非空)。
        key = ''
        conn.execute("INSERT INTO model (model_key, display_name, created_by) VALUES (?,?,?)", (key, nm, 'migration'))
        mid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        model_id[nm] = mid
        for h in hs:
            v = imp[h]
            hn = OFF + h
            conn.execute("INSERT INTO ob_header(id, model_name, season, material, category, eolr, run, created_at, updated_at) "
                         "VALUES (?,?,?,?,?,?,?,datetime('now'),datetime('now'))",
                         (hn, nm, v['season'], v['material'], v['category'], v['eolr'], v['run']))
            n_hdr += 1
            for x in v['arts_kept']:
                conn.execute('INSERT INTO ob_articles(header_id, art, model_id) VALUES (?,?,?)', (hn, x, mid))
                n_art += 1
    REPORT['models'] = len(model_id); REPORT['headers_imported'] = n_hdr; REPORT['art_rows'] = n_art
    # 2.3 指派(掛在舊結構 header 上)
    n_as = 0
    for h in imp:
        for asg in L('header_%d' % h, 'assignments.json').get('assignments', []):
            if asg['username'] not in uid:
                raise RuntimeError('指派指到不在 15 個帳號裡的人:%r' % asg['username'])
            conn.execute('INSERT OR IGNORE INTO ie_assignments(header_id, user_id) VALUES (?,?)', (OFF + h, uid[asg['username']]))
            n_as += 1
    REPORT['assignments'] = n_as
    # 2.4 工序:舊結構表 ie_process(每個 header 一份,art = 該 header 第一個保留的 ART)
    for h, v in imp.items():
        hn = OFF + h
        art0 = v['arts_kept'][0]
        sid = None
        rows_all = []
        for sg in SEGS:
            rows = cell(h, sg, v['eolr'])
            if rows and sid is None:
                sid = conn.execute('INSERT INTO ie_stage(header_id, stage_name, is_approved) VALUES (?,?,0)', (hn, IMPORT_STAGE)).lastrowid
            for x in rows:
                dd = {k: val for k, val in x.items() if k in leg_cols and k != 'id'}
                # ★規格 20261009_60_120取版與標時處置 三:裁斷段 YINGHUI 區的標時在舊系統是 Excel 用機台參數算好的,新系統沒有那些參數 ⇒
                #   沒有正常時間的列,標時【算不出來 ⇒ 留空】:不補 0、不沿用舊值、不推算(有正常時間的列照常匯入)
                if is_yinghui_blank(sg, x):
                    dd['standard_time'] = None
                    yh_blank[h] = yh_blank.get(h, 0) + 1
                dd.update({'header_id': hn, 'art': art0, 'segment': sg, 'stage_id': sid})
                for k in list(dd):
                    if isinstance(dd[k], (dict, list)):
                        dd[k] = json.dumps(dd[k], ensure_ascii=False)
                ks = list(dd)
                conn.execute('INSERT INTO ie_process (%s) VALUES (%s)' % (','.join(ks), ','.join('?' * len(ks))), [dd[k] for k in ks])
                lid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
                rows_all.append((lid, x['id'], sg, x))
                n_leg += 1
        leg_rows[h] = rows_all
    REPORT['legacy_process_rows'] = n_leg
    # 2.5 每個鞋型選本尊 header,走新系統的橋導成 Model 工序本體;再補實際人數(第二個 EOLR 視圖)與合併組
    plan, n_model_rows, n_grp, n_hc, n_act2, dropped = [], 0, 0, 0, 0, []
    uq_groups = []
    for nm, hs in by_name.items():
        mid = model_id[nm]
        # ★規格 20261009_60_120取版與標時處置 二:一律取 120 那一版當本尊(Jim 16:14),不取列數最多的、不合併兩邊;
        #   只有 60 沒有 120 ⇒ 用 60。同一個 EOLR 內有好幾個 header(舊系統重複建過)⇒ 先到先留:header id 升冪第一個(v2 條 2;不挑列數最多)。
        cand = sorted(hs, key=lambda h: (0 if imp[h]['eolr'] == 120 else 1, h))
        ch = cand[0]
        for o in cand[1:]:
            if imp[o]['eolr'] == imp[ch]['eolr']:
                uq_groups.append({'model': nm, 'kept_header': ch, 'kept_rows': len(leg_rows[ch]), 'skipped_header': o, 'skipped_rows': len(leg_rows[o]),
                                  'eolr': imp[ch]['eolr']})
        for o in cand[1:]:
            if leg_rows[o]:
                dropped.append({'model': nm, 'header': o, 'eolr': imp[o]['eolr'], 'rows': len(leg_rows[o]), 'kept_header': ch,
                                'kept_rows': len(leg_rows[ch])})
        if not leg_rows[ch]:
            plan.append({'model': nm, 'chosen': ch, 'rows': 0}); continue
        art0 = imp[ch]['arts_kept'][0]
        mat = d.materialize_model_ie_from_art(conn, mid, OFF + ch, art0, user='migration')
        # 導入版(規格 四):版本來源標「舊系統導入」,草稿,不核准、不鎖定
        conn.execute("UPDATE model_ie_stage SET stage_name=?, created_by=?, is_approved=0 WHERE model_id=?", (IMPORT_STAGE, IMPORT_STAGE, mid))
        # ★YINGHUI 區的後段標時(post_*_std):新系統這一區(雷射機型)的畫面沒有後段欄、也算不出來,但區合計會吃進這些值 ⇒
        #   「各列相加 ≠ 區合計」(實測 37 個鞋型 152 格)。依 Jim 16:14「算不出來的留空」同一條:Model 工序本體這一區的後段標時留空,
        #   舊結構表與原始檔原樣保留(日後機台參數補進來、這一區算得出來時再補匯)。
        _yh = conn.execute("UPDATE model_ie_process SET post_marking_std=NULL, post_skiving_std=NULL, post_attach_std=NULL, post_edge_std=NULL, "
                           "post_heat_std=NULL, post_polish_std=NULL WHERE model_id=? AND segment='cutting' AND zone='YINGHUI' AND "
                           "(post_marking_std IS NOT NULL OR post_skiving_std IS NOT NULL OR post_attach_std IS NOT NULL OR post_edge_std IS NOT NULL "
                           "OR post_heat_std IS NOT NULL OR post_polish_std IS NOT NULL)", (mid,)).rowcount
        yh_post_rows[ch] = _yh
        if mat.get('imported', 0) != len(leg_rows[ch]):
            raise RuntimeError('橋導入列數不符:%s 舊 %d 新 %s' % (nm, len(leg_rows[ch]), mat))
        n_model_rows += mat['imported']
        # 舊列(依 segment,zone,seq,id 排)與新列(依 id)一一對應:橋就是照這個順序一列一列寫的
        order = sorted(leg_rows[ch], key=lambda t: (t[2], t[3].get('zone') or '', t[3].get('seq') or 0, t[0]))
        newrows = conn.execute('SELECT id, segment, zone, seq FROM model_ie_process WHERE model_id=? ORDER BY id', (mid,)).fetchall()
        assert len(order) == len(newrows), (nm, len(order), len(newrows))
        e_own = imp[ch]['eolr']
        idmap = {}
        for (lid, oid, sg, x), nr in zip(order, newrows):
            assert nr['segment'] == sg and nr['zone'] == x.get('zone'), (nm, sg, x.get('zone'), tuple(nr))
            idmap[oid] = (nr['id'], nr['seq'], sg, x.get('zone'))
        views = [(e_own, lambda sg, e=e_own: cell(ch, sg, e))]
        if e_own != 120:                            # 舊系統預設視圖是 120:本尊 header 是 60 時,多一份 120 視圖
            views.append((120, lambda sg: [x for z in L('header_%d' % ch, 'cell_%s.json' % sg)['zones'] if z['zone'] != '_summary' for x in z['rows']]))
        groups = {}                                  # (segment, zone, 舊 group_id) -> {'seqs':[], 'hc':{eolr:val}, 'note'}
        for ev, getter in views:
            for sg in SEGS:
                for x in getter(sg):
                    nid = idmap.get(x['id'])
                    if not nid:
                        continue
                    if ev != e_own and x.get('actual_operators') is not None:
                        d.row_actual_set(conn, nid[0], ev, x['actual_operators'], 'migration'); n_act2 += 1
                    gi = x.get('group_info')
                    if isinstance(gi, str):
                        try: gi = json.loads(gi)
                        except Exception: gi = None
                    if isinstance(gi, dict) and gi.get('group_id') is not None:
                        g = groups.setdefault((sg, x.get('zone'), gi['group_id']), {'seqs': [], 'hc': {}, 'note': gi.get('note') or ''})
                        if ev == e_own and nid[1] not in g['seqs']:
                            g['seqs'].append(nid[1])
                        g['hc'][ev] = gi.get('headcount')
        sid_m = conn.execute('SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id LIMIT 1', (mid,)).fetchone()[0]
        grp_ids = {}
        for (sg, zn, gid), g in groups.items():
            seqs = sorted(g['seqs'])
            if len(seqs) < 2:
                continue                              # 只有一道的「群」不是合併
            conn.execute('INSERT INTO model_ie_process_group(model_id, stage_id, segment, zone, seqs, note, created_by) VALUES (?,?,?,?,?,?,?)',
                         (mid, sid_m, sg, zn, json.dumps(seqs), g['note'], 'migration'))
            ngid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
            grp_ids[(sg, zn, tuple(seqs))] = ngid
            n_grp += 1
            for ev, hcv in g['hc'].items():
                if hcv is not None:
                    conn.execute("INSERT INTO model_ie_group_headcount(group_id, eolr, headcount, updated_by, updated_at) VALUES (?,?,?,?,datetime('now'))",
                                 (ngid, ev, hcv, 'migration')); n_hc += 1
        # 本尊以外、EOLR 不同的 header(例如本尊 120、另有 60):它的【人數】照樣存(分 EOLR 各存一份,規則不變)。
        #   工序列是兩套不同的,只有「分區+序號+工序名」一模一樣、且兩邊各只有一列的才對得上;對不上的人數不匯(逐一計數,不自行推算)。
        ksrc = collections.defaultdict(list)
        for (lid, oid, sg, x) in order:
            ksrc[(sg, x.get('zone'), x.get('seq'), (x.get('process_name') or '').strip())].append(idmap[oid])
        info_o = []
        for o in cand[1:]:
            e_o = imp[o]['eolr']
            if e_o == e_own or not leg_rows[o]:
                continue
            ko = collections.defaultdict(list)
            for (lid, oid, sg, x) in leg_rows[o]:
                ko[(sg, x.get('zone'), x.get('seq'), (x.get('process_name') or '').strip())].append(x)
            matched = unmatched = act_ok = act_lost = 0
            go = {}
            for k, xs in ko.items():
                tgt = ksrc.get(k)
                for x in xs:
                    ok_ = bool(tgt) and len(tgt) == 1 and len(xs) == 1
                    if ok_:
                        matched += 1
                    else:
                        unmatched += 1
                    if x.get('actual_operators') is not None:
                        if ok_:
                            d.row_actual_set(conn, tgt[0][0], e_o, x['actual_operators'], 'migration'); act_ok += 1; n_act2 += 1
                        else:
                            act_lost += 1
                    gi = x.get('group_info')
                    if isinstance(gi, str):
                        try: gi = json.loads(gi)
                        except Exception: gi = None
                    if isinstance(gi, dict) and gi.get('group_id') is not None:
                        gg = go.setdefault((k[0], k[1], gi['group_id']), {'seqs': [], 'hc': gi.get('headcount'), 'note': gi.get('note') or '', 'all': True})
                        if ok_:
                            gg['seqs'].append(tgt[0][1])
                        else:
                            gg['all'] = False
            g_ok = g_lost = 0
            for (sg, zn, gid), gg in go.items():
                sq = tuple(sorted(set(gg['seqs'])))
                if not gg['all'] or len(sq) < 2 or gg['hc'] is None:
                    g_lost += 1; continue
                ngid = grp_ids.get((sg, zn, sq))
                if ngid is None:
                    conn.execute('INSERT INTO model_ie_process_group(model_id, stage_id, segment, zone, seqs, note, created_by) VALUES (?,?,?,?,?,?,?)',
                                 (mid, sid_m, sg, zn, json.dumps(list(sq)), gg['note'], 'migration'))
                    ngid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
                    grp_ids[(sg, zn, sq)] = ngid; n_grp += 1
                conn.execute("INSERT OR REPLACE INTO model_ie_group_headcount(group_id, eolr, headcount, updated_by, updated_at) VALUES (?,?,?,?,datetime('now'))",
                             (ngid, e_o, gg['hc'], 'migration')); n_hc += 1; g_ok += 1
            info_o.append({'header': o, 'eolr': e_o, 'rows': len(leg_rows[o]), 'rows_matched': matched, 'rows_extra_not_imported': unmatched,
                           'actual_mapped': act_ok, 'actual_not_mapped': act_lost, 'groups_mapped': g_ok, 'groups_not_mapped': g_lost})
        plan.append({'model': nm, 'chosen': ch, 'chosen_eolr': e_own, 'rows': mat['imported'], 'reseq': mat.get('reseq'), 'other_eolr': info_o})
    REPORT['yinghui_post_std_blanked_rows'] = sum(yh_post_rows.values())
    REPORT['yinghui_post_std_blanked_by_header'] = yh_post_rows
    REPORT['yinghui_blank_cells_by_header'] = yh_blank
    REPORT['yinghui_blank_cells_total'] = sum(yh_blank.values())
    REPORT['yinghui_blank_cells_in_model_body'] = sum(v for h, v in yh_blank.items() if h in {p_['chosen'] for p_ in plan})
    REPORT.update({'model_process_rows': n_model_rows, 'groups': n_grp, 'group_headcounts': n_hc, 'actual_other_eolr': n_act2,
                   'dropped_row_sets': dropped, 'plan': plan, 'unique_dup_groups': uq_groups})
    # 2.6 結構自檢(任一不過 ⇒ 例外 ⇒ 整批回滾)
    bad = conn.execute("SELECT art, COUNT(DISTINCT model_id) n FROM ob_articles WHERE model_id IS NOT NULL GROUP BY UPPER(TRIM(art)) HAVING n>1").fetchall()
    assert not bad, ('有 ART 掛兩個 Model', [tuple(b) for b in bad][:5])
    for ar in EXPECT_ONE_TO_MANY:
        assert not conn.execute('SELECT 1 FROM ob_articles WHERE art=?', (ar,)).fetchone(), ('一對多 ART 不該存在', ar)
    assert not conn.execute("SELECT 1 FROM ob_header WHERE UPPER(model_name) LIKE ?", (CFG['exclude_name_prefix'].upper() + '%',)).fetchone()
    assert not conn.execute("SELECT 1 FROM model WHERE UPPER(model_key) LIKE '%TARGET OUTPUT%'").fetchone()
    assert not conn.execute("SELECT 1 FROM model WHERE created_by='migration' AND TRIM(model_key)<>''").fetchone(), 'Model 欄必須全空(不得把鞋名塞進 Model 欄)'
    pw_bad = conn.execute("SELECT username FROM sys_users WHERE created_by='migration' AND must_change_password<>1").fetchall()
    assert not pw_bad
    if a.apply:
        conn.commit()
    else:
        conn.commit()                                # 演練複本也提交(為了後面對帳要讀);複本之後可丟
except BaseException:
    conn.rollback()
    conn.close()
    raise
conn.close()
REPORT['elapsed_s'] = round(time.time() - T0, 1)
json.dump(REPORT, open(os.path.join(OUT, '匯入結果_%s.json' % (a.tag or ('正式' if a.apply else '演練'))), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in REPORT.items() if k not in ('plan', 'dropped_row_sets')}, ensure_ascii=False, indent=1))
print('被選為本尊的 header 數 %d;沒被選中而工序列只留舊結構表的 %d 個' % (len(REPORT['plan']), len(REPORT['dropped_row_sets'])))
