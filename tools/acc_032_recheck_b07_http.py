# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 7 批:HTTP 那一層的量測(Flask test_client,不開瀏覽器、不起服務)。

一趟做完(全部在沙盒:HEAD 的 git archive 樹複本 + station.db 線上複本(sqlite backup API)+ 沙盒內自建帳號):
  14-2(第 93 條)    表上逐列【機械完成條件】:前 → 後兩個數字(Model 路;草稿版上做)
  14-3(第 94 條)    交易中途注故意失敗點(連線層注入:第 k 次寫某張表時丟例外)⇒ 逐張前後列數 / 逐格比
  14-4(第 96 條)    另存一次 ⇒ headcount +K、新版 group_id 逐格指向新 id、畫面 API 的群組與庫對得上
  15-1(第 98 條)    七個閘 × 四個角色;manager 兩條寫入路徑 + 回頭查 DB;每閘該過的角色各打一次
  15-2(第 99 條)    樂觀鎖 / fault_at / 表列端點存在 + 閘 + 打錯 method / 三支 Model 路 group 端點
  15-3(第 100 條)   流程端點逐行四角色;刪版三種碼;駁回三案;鎖定不帶 note
  15-4(第 101 條)   八個碼逐碼造;權限先於存在性的三案配對
  15-6a / 15-6a-1(第 104 / 105 條)匯出母體(C-885 枚舉器指到沙盒 app.py)逐支 viewer / manager / admin 各打一次

紅向:--patch IDMAP(14-4 ③:另存時把群組 id 對應那一段停掉)| NOGATE(15-6a-1 ⑤:母體任一支的閘拿掉)
     ⇒ 樹複本另拷一份、只改那一處(assert 真的改到),只重跑那一段。

用法:python tools/acc_032_recheck_b07_http.py --out <json> [--patch IDMAP|NOGATE]
5140 本體、產品樹、DC 的 3_過程 一律不寫;收尾回頭實查真庫 sha256 沒變。
★本支沒有寫死的端點清單:端點一律從沙盒 app.py 的 @app.route 機械枚舉(15-6a ③)。
"""
import argparse
import ast
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b05_http as HT      # noqa: E402  只借 routes / mask_code
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
LIVE = r'D:\smartpn-station\station.db'
TOOLS = os.path.join(DC, '3_過程', '工具')
PW = __import__('secrets').token_urlsafe(18)          # 沙盒自建帳號的密碼:每趟隨機,不落檔(往來 041)
USERS = {'admin': ('b07_admin', 'admin'), 'manager': ('b07_manager', 'manager'),
         'editor': ('b07_editor', 'data_entry'), 'viewer': ('b07_viewer', 'read_only'),
         'editor2': ('b07_editor2', 'data_entry')}
ROLES = ('editor', 'manager', 'admin', 'viewer')
E = 120
SEG = 'stitching'
FAKE = 999999
GATE_RE = re.compile(r'\b(_require_\w+|_can_edit_ie|_unit_allowed\w*)\s*\(')

# 紅向:(檔, 原句, 改成)
PATCH = {
    # 14-4 ③:另存時 headcount 的 group_id 不經 gid_map 重對應(= 停掉 id 對應那一段)
    'IDMAP': ('flask_backend/database.py', "(gid_map[h['group_id']], h['eolr'], h['headcount'],",
              "(h['group_id'], h['eolr'], h['headcount'],"),
}


def head():
    return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def tree():
    t = os.path.join(BOX, 'b07_tree_' + head())
    if not os.path.isfile(os.path.join(t, 'flask_backend', 'app.py')):
        tar = os.path.join(BOX, 'b07_tree.tar')
        r = subprocess.run(['git', 'archive', '--format=tar', '-o', tar, 'HEAD'], cwd=ROOT)
        if r.returncode != 0:
            raise SystemExit('git archive 失敗')
        os.makedirs(t, exist_ok=True)
        with tarfile.open(tar) as tf:
            tf.extractall(t)
        os.remove(tar)
    return t


def red_tree(case, nogate_route=None):
    base = tree()
    n = 1
    while os.path.exists(os.path.join(BOX, 'b07_red_%s_%d' % (case, n))):
        n += 1
    t = os.path.join(BOX, 'b07_red_%s_%d' % (case, n))
    shutil.copytree(base, t)
    if case == 'NOGATE':
        rel = 'flask_backend/app.py'
        p = os.path.join(t, rel)
        src = io.open(p, encoding='utf-8', newline='').read()
        nl = '\r\n' if '\r\n' in src else '\n'
        L = src.split(nl)
        rs = [r for r in HT.routes(src.replace('\r\n', '\n')) if r['path'] == nogate_route]
        assert rs, 'NOGATE:找不到 %s' % nogate_route
        r = rs[0]
        live = HT.mask_code(src.replace('\r\n', '\n')).split('\n')
        hit = [k for k in range(r['start'], r['end']) if GATE_RE.search(live[k])]
        assert hit, 'NOGATE:%s 本體沒有閘可拿' % nogate_route
        for k in hit:                                         # 那一支本體裡每一處閘呼叫都改成不呼叫
            L[k] = GATE_RE.sub(lambda m: '(lambda *a, **k: None)(', L[k])
        new = nl.join(L)
        assert new != src
        io.open(p, 'w', encoding='utf-8', newline='').write(new)
        assert sha(p) != sha(os.path.join(base, rel)), '破壞沒下成功'
        return t, rel, sha(os.path.join(base, rel)), sha(p), [k + 1 for k in hit]
    rel, a, b = PATCH[case]
    p = os.path.join(t, rel)
    src = io.open(p, encoding='utf-8', newline='').read()
    k = src.count(a)
    assert k == 1, '%s:原句命中 %d 處(要恰好 1)' % (case, k)
    new = src.replace(a, b)
    io.open(p, 'w', encoding='utf-8', newline='').write(new)
    assert sha(p) != sha(os.path.join(base, rel)), '破壞沒下成功'
    return t, rel, sha(os.path.join(base, rel)), sha(p), None


class Fault:
    """連線層注入的故意失敗點:第 nth 次執行命中 pat 的 SQL 時丟例外(只在本行程、只在沙盒)。"""
    pat, nth, seen, fired = None, 0, 0, None

    @classmethod
    def arm(cls, pat, nth=1):
        cls.pat, cls.nth, cls.seen, cls.fired = re.compile(pat, re.I | re.S), nth, 0, None

    @classmethod
    def off(cls):
        cls.pat = None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--patch')
    a = ap.parse_args()
    live_sha0 = sha(LIVE)
    red = None
    root0 = tree()
    nogate_route = None
    if a.patch == 'NOGATE':
        scan0 = export_scan(os.path.join(root0, 'flask_backend', 'app.py'), 'b07_scan_base.json')
        nogate_route = sorted(r['route'] for r in scan0['rows'] if r['guards'])[0]
    if a.patch:
        root, rel, s0_, s1_, lines = red_tree(a.patch, nogate_route)
        red = {'case': a.patch, 'file': rel, 'sha 改前': s0_, 'sha 改後': s1_, '破壞真的下成功': s0_ != s1_,
               '拿掉閘的那一支': nogate_route, '改的行': lines}
    else:
        root = root0
    tag = a.patch or 'main'
    sbx = os.path.join(BOX, 'b07_http_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(sbx + ext):
            os.remove(sbx + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(sbx)
    s0.backup(d0)
    d0.close()
    s0.close()
    os.environ.update({'ATLAS_DB': sbx, 'SKIP_SCHEMA_GUARD': '1', 'ATLAS_ALLOW_FAULT_INJECT': '1',
                       'ATLAS_BACKUP_DIR': os.path.join(BOX, 'b07_http_bk'), 'ATLAS_BACKUP_SHARE': os.path.join(BOX, 'b07_http_share')})
    for d in ('b07_http_bk', 'b07_http_share'):
        os.makedirs(os.path.join(BOX, d), exist_ok=True)
    sys.path.insert(0, os.path.join(root, 'flask_backend'))
    sys.path.insert(0, root)
    import database as db
    import migrate
    assert os.path.abspath(db.DB_PATH).lower() == os.path.abspath(sbx).lower(), '沙盒閂沒關上:%s' % db.DB_PATH
    assert os.path.abspath(db.__file__).lower().startswith(os.path.abspath(root).lower()), db.__file__
    db.init_db()
    c = sqlite3.connect(sbx)
    migrate.apply_all(c, verbose=False)
    c.commit()
    c.close()
    for role, (u, r) in USERS.items():
        x = db.create_user(u, u, r, PW)
        assert x.get('ok'), x

    # ── 連線層注入(Fault):換掉 database.get_conn,連線用 sqlite3.Connection 子類,execute 先過 Fault ──
    class FConn(sqlite3.Connection):
        def execute(self, sql, *args):
            if Fault.pat is not None and Fault.pat.search(sql or ''):
                Fault.seen += 1
                if Fault.seen == Fault.nth:
                    Fault.fired = sql.strip()[:120]
                    raise sqlite3.OperationalError('B07 故意失敗點(第 %d 次:%s)' % (Fault.seen, sql.strip()[:60]))
            return super().execute(sql, *args)

    _orig_get_conn = db.get_conn

    def get_conn():
        conn = sqlite3.connect(db.DB_PATH, factory=FConn)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON')
        conn.execute('PRAGMA journal_mode = WAL')
        conn.execute('PRAGMA synchronous = NORMAL')
        conn.execute('PRAGMA busy_timeout = 15000')
        return conn
    db.get_conn = get_conn

    from app import app
    app.config['TESTING'] = True
    out = {'head': head(), 'tree': root, 'patch': a.patch, 'red': red, 'sandbox': sbx, 'steps': [],
           'get_conn 本體與注入版相同(除 factory)': _orig_get_conn.__code__.co_consts == get_conn.__code__.co_consts}
    _OUT['out'], _OUT['path'] = out, a.out

    def q(sql, *args):
        cc = sqlite3.connect(sbx)
        cc.row_factory = sqlite3.Row
        try:
            return [dict(x) for x in cc.execute(sql, args)]
        finally:
            cc.close()

    def one(sql, *args):
        r = q(sql, *args)
        return list(r[0].values())[0] if r else None

    def xq(sql, *args):
        cc = sqlite3.connect(sbx)
        try:
            cur = cc.execute(sql, args)
            cc.commit()
            return cur.rowcount
        finally:
            cc.close()

    def tables():
        return [r['name'] for r in q("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]

    def snap(names=None):
        s = {}
        cc = sqlite3.connect(sbx)
        try:
            for t in names or tables():
                rows = cc.execute('SELECT * FROM "%s"' % t).fetchall()
                s[t] = (len(rows), hashlib.sha256(repr(sorted(map(repr, rows))).encode('utf-8')).hexdigest()[:16])
        finally:
            cc.close()
        return s

    def snapdiff(s1, s2):
        return sorted(t for t in set(s1) | set(s2) if s1.get(t) != s2.get(t))

    uid = {role: q('SELECT id FROM sys_users WHERE username=?', u)[0]['id'] for role, (u, r) in USERS.items()}
    cli = {}
    for role, (u, r) in USERS.items():
        cl = app.test_client()
        rr = cl.post('/api/login', json={'username': u, 'password': PW})
        assert rr.status_code == 200 and (rr.get_json() or {}).get('ok'), (role, rr.status_code)
        cli[role] = cl
    cli['anon'] = app.test_client()

    def call(role, method, url, body=None, log=True, raw=False):
        fn = getattr(cli[role], method.lower())
        rr = fn(url, json=body) if body is not None else fn(url)
        try:
            j = rr.get_json(silent=True)
        except Exception:
            j = None
        if log:
            out['steps'].append({'who': role, 'call': '%s %s' % (method.upper(), url), 'body': body, 'http': rr.status_code,
                                 'resp': (json.dumps(j, ensure_ascii=False)[:300] if j is not None else rr.get_data()[:200].decode('utf-8', 'replace'))})
        if raw:
            return rr
        return rr.status_code, (j if isinstance(j, dict) else {'_raw': j, '_text': rr.get_data()[:400].decode('utf-8', 'replace')})

    # ── 母體:Model 39 那一型(有工序 / 群組 / 人數 / post 值的那一版)——撈法寫死在 SQL,不寫死 id ──
    cand = q("SELECT s.model_id AS mid, s.id AS sid,"
             " (SELECT COUNT(*) FROM model_ie_process p WHERE p.stage_id=s.id) AS n,"
             " (SELECT COUNT(*) FROM model_ie_process_group g WHERE g.stage_id=s.id) AS m,"
             " (SELECT COUNT(*) FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.stage_id=s.id) AS k,"
             " (SELECT COUNT(*) FROM model_ie_post_value v JOIN model_ie_process p ON p.id=v.row_id WHERE p.stage_id=s.id) AS pv"
             " FROM model_ie_stage s WHERE EXISTS(SELECT 1 FROM ob_articles a WHERE a.model_id=s.model_id AND a.header_id IS NOT NULL)"
             " ORDER BY m DESC, pv DESC, s.id LIMIT 4")
    assert cand and cand[0]['m'] > 0 and cand[0]['k'] > 0, '母體不成立:%s' % cand
    M, S = cand[0]['mid'], cand[0]['sid']
    M2 = cand[1]['mid']
    m3 = q('SELECT model_id mid, COUNT(DISTINCT header_id) nh FROM ob_articles WHERE header_id IS NOT NULL AND model_id NOT IN (?, ?)'
           ' GROUP BY model_id HAVING nh >= 3 ORDER BY model_id LIMIT 1', M, M2)
    assert m3, '母體不成立:找不到有 >= 3 個 header 的 Model(移轉 / 分派那幾列用)'
    M3 = m3[0]['mid']
    xq("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B07_M%d' % M3, M3)
    for mm in (M, M2):
        xq("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B07_M%d' % mm, mm)
    for role in ('editor', 'editor2'):
        for mm in (M, M2, M3):
            call('manager', 'post', '/api/model/%d/assign' % mm, {'user_id': uid[role]})
    out['母體'] = {'候選': cand, 'M': M, 'S': S, 'M2': M2,
                 'editor 分派到 M': bool(db.user_is_assigned_model(M, uid['editor'])),
                 'editor2 分派到 M': bool(db.user_is_assigned_model(M, uid['editor2']))}

    def cnt(sid):
        return {'N 工序': one('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', sid),
                'M 群組': one('SELECT COUNT(*) FROM model_ie_process_group WHERE stage_id=?', sid),
                'K 人數': one('SELECT COUNT(*) FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.stage_id=?', sid),
                'post 值': one('SELECT COUNT(*) FROM model_ie_post_value v JOIN model_ie_process p ON p.id=v.row_id WHERE p.stage_id=?', sid)}

    def mtot(mid):
        return {'N 工序': one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', mid),
                'M 群組': one('SELECT COUNT(*) FROM model_ie_process_group WHERE model_id=?', mid),
                'K 人數': one('SELECT COUNT(*) FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.model_id=?', mid)}

    def stage_rows(sid, cols='zone, seq, part_name, standard_time, normal_time, allowance_pct, actual_operators, eolr, segment'):
        return q('SELECT %s FROM model_ie_process WHERE stage_id=? ORDER BY eolr, segment, zone, seq' % cols, sid)

    def stage_groups(sid):
        return q('SELECT g.eolr, g.segment, g.zone, g.seqs, g.note, h.eolr AS h_eolr, h.headcount FROM model_ie_process_group g'
                 ' LEFT JOIN model_ie_group_headcount h ON h.group_id=g.id WHERE g.stage_id=? ORDER BY g.segment, g.zone, g.seqs, g.eolr, h.eolr', sid)

    def stage_fp(sid):
        return hashlib.sha256(json.dumps([stage_rows(sid), stage_groups(sid),
                                          q('SELECT p.zone, p.seq, p.eolr, p.segment, v.post_op_id, v.std, v.act FROM model_ie_post_value v'
                                            ' JOIN model_ie_process p ON p.id=v.row_id WHERE p.stage_id=? ORDER BY 1,2,3,4,5', sid)],
                                         ensure_ascii=False, default=str).encode('utf-8')).hexdigest()[:16]

    def sheet(role, mid, sid, seg=SEG, eolr=E):
        st, j = call(role, 'get', '/api/model/%d/ie?eolr=%d&segment=%s&stage_id=%d' % (mid, eolr, seg, sid), log=False)
        return j

    # 選一個分區:該版 E / SEG 底下道數 >= 4、且有群組的
    zc = q('SELECT zone, COUNT(*) n FROM model_ie_process WHERE stage_id=? AND eolr IN (0, ?) AND segment=? GROUP BY zone ORDER BY n DESC', S, E, SEG)
    gz = {r['zone'] for r in q('SELECT DISTINCT zone FROM model_ie_process_group WHERE stage_id=? AND segment=?', S, SEG)}
    Z = next((r['zone'] for r in zc if r['n'] >= 4 and r['zone'] in gz), zc[0]['zone'])
    out['母體']['分區'] = {'Z': Z, '各分區道數': zc, '有群組的分區': sorted(gz)}

    if a.patch == 'IDMAP':
        R = {}
        b = cnt(S)
        st, j = call('editor', 'post', '/api/model/%d/ie_stages' % M, {'stage_name': 'B07紅向IDMAP', 'stage_id': S})
        D = j.get('stage_id')
        R['另存回應'] = {'http': st, 'resp': j}
        R['來源版前'] = b
        R['新版'] = cnt(D) if D else None
        if D:
            R['新版 headcount 指向舊群組 id 的列數'] = one('SELECT COUNT(*) FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id'
                                                 ' WHERE g.stage_id=? ', S) - b['K 人數']
            R['新版群組沒有人數列的群組數'] = one('SELECT COUNT(*) FROM model_ie_process_group g WHERE g.stage_id=? AND NOT EXISTS'
                                         '(SELECT 1 FROM model_ie_group_headcount h WHERE h.group_id=g.id)', D)
        out['14-4'] = R
        return fin(out, a, live_sha0)

    if a.patch == 'NOGATE':
        out['15-6a-1'] = export_probe(root, call, q, red['拿掉閘的那一支'])
        return fin(out, a, live_sha0)

    # ═════════════════ 14-4(第 96 條)+ 14-2【另存新檔】:另存一次 ═════════════════
    T3 = ['model_ie_process', 'model_ie_process_group', 'model_ie_group_headcount']
    R4 = {}
    b_s, b_tot = cnt(S), mtot(M)
    fp_s0 = stage_fp(S)
    st, j = call('editor', 'post', '/api/model/%d/ie_stages' % M, {'stage_name': 'B07草稿', 'stage_id': S})
    D = j.get('stage_id')
    assert D, '另存失敗:%s %s' % (st, j)
    R4['另存回應'] = {'http': st, 'resp': j}
    R4['來源版 前'] = b_s
    R4['新版 後'] = cnt(D)
    R4['Model 三張表合計 前 / 後'] = [b_tot, mtot(M)]
    R4['來源版 後'] = cnt(S)
    # ㈡ 新版每一列的 group_id 逐格指向新 id
    hc_new = q('SELECT h.group_id, g.stage_id FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.stage_id=?', D)
    old_gids = {r['id'] for r in q('SELECT id FROM model_ie_process_group WHERE stage_id=?', S)}
    R4['新版 headcount 逐格指向新群組'] = {'列數': len(hc_new), '指向舊版群組 id 的': sum(1 for r in hc_new if r['group_id'] in old_gids),
                                   '指向新版群組 id 的': sum(1 for r in hc_new if r['group_id'] not in old_gids)}
    pv_new = q('SELECT v.row_id FROM model_ie_post_value v JOIN model_ie_process p ON p.id=v.row_id WHERE p.stage_id=?', D)
    R4['新版 post 值 row_id 都指向新版列'] = len(pv_new)
    # ㈢ 畫面 API 上的群組與庫對得上(editor 讀新版那一張)
    shv = sheet('editor', M, D)
    api_groups = []
    for zz in (shv.get('zones') or []):
        for g in (zz.get('groups') or []):
            api_groups.append((zz.get('zone'), json.dumps(g.get('seqs') if isinstance(g, dict) else g, ensure_ascii=False)))
    R4['畫面 API sheet 的鍵'] = sorted(shv.keys()) if isinstance(shv, dict) else None
    R4['畫面 API sheet 第一個分區的鍵'] = sorted((shv.get('zones') or [{}])[0].keys()) if isinstance(shv, dict) and shv.get('zones') else None
    R4['畫面 API 群組(段 %s、EOLR %d)' % (SEG, E)] = api_groups[:50]
    R4['庫裡群組(段 %s、EOLR %d 或 0)' % (SEG, E)] = q('SELECT g.id, g.zone, g.seqs, g.eolr, (SELECT headcount FROM model_ie_group_headcount h WHERE h.group_id=g.id AND h.eolr=?) hc'
                                                  ' FROM model_ie_process_group g WHERE g.stage_id=? AND g.segment=? AND g.eolr IN (0, ?) ORDER BY g.zone, g.seqs', E, D, SEG, E)
    out['14-4'] = R4

    # ═════════════════ 14-2(第 93 條)逐列 ═════════════════
    T = {}
    # 新版改一格 → 舊版三張表一字不動;版本切換讀到舊版的值
    r0 = q('SELECT zone, seq, normal_time FROM model_ie_process WHERE stage_id=? AND eolr IN (0, ?) AND segment=? AND zone=? ORDER BY seq LIMIT 1', D, E, SEG, Z)[0]
    newv = round((r0['normal_time'] or 10) + 1.25, 2)
    st, j = call('editor', 'put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': r0['seq'], 'normal_time': newv, 'stage_id': D})
    T['另存新檔'] = {'來源版 N/M/K 前': [b_s[k] for k in ('N 工序', 'M 群組', 'K 人數')],
                 'Model 合計 N/M/K 前 → 後': [[b_tot[k] for k in b_tot], [R4['Model 三張表合計 前 / 後'][1][k] for k in b_tot]],
                 '新版改一格': {'http': st, 'ok': j.get('ok'), '值': [r0['normal_time'], newv]},
                 '舊版三張表 + post 值指紋 前 / 後': [fp_s0, stage_fp(S)]}
    sv_old, sv_new = sheet('viewer', M, S), sheet('editor', M, S)

    def cell_in(sh, zone, seq, key='normal_time'):
        for zz in (sh.get('zones') or []):
            if zz.get('zone') == zone:
                for rr in zz.get('rows') or []:
                    if rr.get('seq') == seq:
                        return rr.get(key)
        return '找不到'
    T['版本切換'] = {'editor 切到舊版 S 讀到': cell_in(sheet('editor', M, S), Z, r0['seq']), '舊值': r0['normal_time'],
                 'editor 切到新版 D 讀到': cell_in(sheet('editor', M, D), Z, r0['seq']), '新值': newv}

    def zrows(sid, zone=Z):
        return q('SELECT id, seq, part_name, normal_time, standard_time, actual_operators,'
                 ' (SELECT a.actual_operators FROM model_ie_row_actual a WHERE a.row_id=p.id AND a.eolr=60) AS act60,'
                 ' (SELECT a.actual_operators FROM model_ie_row_actual a WHERE a.row_id=p.id AND a.eolr=120) AS act120'
                 ' FROM model_ie_process p WHERE stage_id=? AND eolr IN (0, ?) AND segment=? AND zone=? ORDER BY seq', sid, E, SEG, zone)

    def aos(rows):
        return [(r['seq'], r['actual_operators'], r['act60'], r['act120']) for r in rows]

    def zone_mp(sid, zone=Z):
        for zz in (sheet('editor', M, sid).get('zones') or []):
            if zz.get('zone') == zone:
                return zz.get('zone_mp')
        return '找不到'
    # 新增道:插在第 1 道下方
    z0 = zrows(D)
    st, j = call('editor', 'post', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'after_seq': z0[0]['seq'], 'stage_id': D})
    z1 = zrows(D)
    new_ids = [r['id'] for r in z1 if r['id'] not in {x['id'] for x in z0}]
    T['新增道'] = {'http': st, 'resp': {k: j.get(k) for k in ('ok', 'error', 'seq', 'new_seq')}, 'N 前 / 後': [len(z0), len(z1)],
                '新那一道的 seq': [r['seq'] for r in z1 if r['id'] in new_ids], '第 1 道 seq': z0[0]['seq'],
                'seq 連續無洞': [r['seq'] for r in z1] == list(range(1, len(z1) + 1)), 'seq 列': [r['seq'] for r in z1]}
    # 刪除道:刪一道有值的(第 3 道),量無殘影(逐格比)+ 分區小計
    z1 = zrows(D)
    vict = next((r for r in z1[2:] if (r['standard_time'] or r['normal_time'])), z1[-1])
    mp0 = zone_mp(D)
    st, j = call('editor', 'delete', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': vict['seq'], 'stage_id': D})
    z2 = zrows(D)
    exp = [dict(r) for r in z1 if r['id'] != vict['id']]
    for i, r in enumerate(exp):
        r['seq'] = i + 1
    T['刪除道'] = {'http': st, 'ok': j.get('ok'), 'N 前 / 後': [len(z1), len(z2)], '刪的那一道': vict,
                '那一道的 id 還在': any(r['id'] == vict['id'] for r in z2),
                '其餘各道逐格(扣 id / seq 重排)與刪之前相同': [{k: r[k] for k in r if k != 'id'} for r in z2] == [{k: r[k] for k in r if k != 'id'} for r in exp],
                '分區小計 zone_mp 前 / 後': [mp0, zone_mp(D)]}
    # 合併 / 解除合併
    zz = zrows(D)
    seqs = [zz[0]['seq'], zz[1]['seq']]
    ao0 = aos(zz)
    g0 = one('SELECT COUNT(*) FROM model_ie_process_group WHERE stage_id=?', D)
    h0 = one('SELECT COUNT(*) FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.stage_id=?', D)
    mpz0 = zone_mp(D)
    st, j = call('editor', 'post', '/api/model/%d/ie_group' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seqs': seqs, 'headcount': 3, 'stage_id': D})
    gid = j.get('group_id') or j.get('id')
    g1 = one('SELECT COUNT(*) FROM model_ie_process_group WHERE stage_id=?', D)
    h1 = one('SELECT COUNT(*) FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.stage_id=?', D)
    eolrs_in_model = sorted({r['eolr'] for r in q('SELECT DISTINCT eolr FROM model_ie_process WHERE model_id=? AND stage_id=?', M, D)})
    T['合併實際人數'] = {'http': st, 'resp': {k: j.get(k) for k in ('ok', 'error', 'group_id', 'id')}, 'group 前 / 後': [g0, g1], 'headcount 前 / 後': [h0, h1],
                    '這一版的 EOLR 數': eolrs_in_model, '分區小計 zone_mp 前 / 後': [mpz0, zone_mp(D)]}
    if not gid:
        nr = q('SELECT id FROM model_ie_process_group WHERE stage_id=? ORDER BY id DESC LIMIT 1', D)
        gid = nr[0]['id'] if nr else None
    st, j = call('editor', 'delete', '/api/model/%d/ie_group/%d' % (M, gid or FAKE))
    g2 = one('SELECT COUNT(*) FROM model_ie_process_group WHERE stage_id=?', D)
    h2 = one('SELECT COUNT(*) FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.stage_id=?', D)
    ao2 = aos(zrows(D))
    T['解除合併'] = {'http': st, 'ok': j.get('ok'), 'group_id': gid, 'group 前 / 後': [g1, g2], 'headcount 前 / 後': [h1, h2],
                 '各道 actual_operators 合併前 = 解除後(逐格)': ao0 == ao2}
    # 對照組:故意動一格 actual_operators ⇒ 那一列的尺必須翻不合
    xq('UPDATE model_ie_process SET actual_operators=COALESCE(actual_operators,0)+1 WHERE stage_id=? AND eolr IN (0, ?) AND segment=? AND zone=? AND seq=?', D, E, SEG, Z, zz[0]['seq'])
    ao3 = aos(zrows(D))
    T['解除合併 · 對照組(故意動一格)'] = {'尺的結果(應為 False)': ao0 == ao3, '破壞真的下成功': ao3 != ao2}
    xq('UPDATE model_ie_process SET actual_operators=actual_operators-1 WHERE stage_id=? AND eolr IN (0, ?) AND segment=? AND zone=? AND seq=?', D, E, SEG, Z, zz[0]['seq'])
    # 批次存檔:fault_at
    zz = zrows(D)
    rows5 = [{'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 900 + i, 'normal_time': 1.5 + i} for i in range(5)]
    f0 = snap(T3)
    st, j = call('editor', 'post', '/api/model/%d/ie_rows' % M, {'eolr': E, 'segment': SEG, 'rows': rows5, 'fault_at': 3, 'stage_id': D})
    T['批次存檔'] = {'fault_at=3 http': st, 'resp': {k: j.get(k) for k in ('ok', 'rolled_back', 'error')}, '三張表前後異動': snapdiff(f0, snap(T3)),
                 'seq 900~904 那幾道在庫裡的列數': one('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=? AND seq>=900', D)}
    st, j = call('editor', 'post', '/api/model/%d/ie_rows' % M, {'eolr': E, 'segment': SEG, 'rows': rows5, 'stage_id': D})
    T['批次存檔']['對照:不帶 fault_at'] = {'http': st, 'ok': j.get('ok'), 'saved': j.get('saved'), 'error': j.get('error'),
                                    'seq 900~904 列數': one('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=? AND seq>=900', D)}
    for i in range(5):
        call('editor', 'delete', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 900, 'stage_id': D}, log=False)
    # post 值寫入:唯一鍵擋重複
    pv = q('SELECT v.id, v.row_id, v.post_op_id FROM model_ie_post_value v JOIN model_ie_process p ON p.id=v.row_id WHERE p.stage_id=? LIMIT 1', D)
    if pv:
        try:
            xq('INSERT INTO model_ie_post_value(row_id, post_op_id, std) VALUES(?,?,1)', pv[0]['row_id'], pv[0]['post_op_id'])
            dup = '插得進去(唯一鍵沒擋)'
        except sqlite3.IntegrityError as ex:
            dup = 'IntegrityError:%s' % ex
        T['post 值寫入'] = {'同 (row_id, post_op_id) 再插一列': dup,
                        '唯一鍵': [x for x in q("SELECT sql FROM sqlite_master WHERE name='model_ie_post_value'")[0]['sql'].split(',') if 'UNIQUE' in x]}
    else:
        T['post 值寫入'] = {'母體': 0}
    # post 清單增刪(原列)/(取代列):POST 新增第 7 組、DELETE 停用
    sch0 = hashlib.sha256(json.dumps(q("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name"), ensure_ascii=False).encode()).hexdigest()[:16]
    po0 = one('SELECT COUNT(*) FROM model_post_op WHERE model_id=?', M)
    st, j = call('editor', 'post', '/api/model/%d/post_ops' % M, {'segment': SEG, 'zone': Z, 'name_zh': 'B07第七組'})
    po1 = one('SELECT COUNT(*) FROM model_post_op WHERE model_id=?', M)
    sch1 = hashlib.sha256(json.dumps(q("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name"), ensure_ascii=False).encode()).hexdigest()[:16]
    pid = j.get('post_op_id') or j.get('id')
    st2, j2 = call('editor', 'delete', '/api/model/%d/post_ops' % M, {'post_op_id': pid, 'segment': SEG, 'zone': Z})
    T['post 清單增刪'] = {'POST 新增一組 http': st, 'resp': {k: j.get(k) for k in ('ok', 'error', 'post_op_id', 'id')}, 'model_post_op 前 / 後': [po0, po1],
                      'schema 指紋 前 / 後': [sch0, sch1], 'DELETE http': st2, 'DELETE resp': {k: j2.get(k) for k in ('ok', 'error')},
                      'active 現值': q('SELECT active FROM model_post_op WHERE id=?', pid) if pid else None,
                      '四角色 POST / DELETE': {role: [call(role, 'post', '/api/model/%d/post_ops' % M, {'segment': SEG, 'zone': Z, 'name_zh': 'B07_%s' % role}, log=False)[0],
                                                  call(role, 'delete', '/api/model/%d/post_ops' % M, {'post_op_id': FAKE}, log=False)[0]] for role in ROLES}}
    # 排序道:端點與 15-2 那把尺
    T['排序道'] = {'函式名含 reorder/resequence/move_row/sort 的端點': None}     # 判定段從原始碼掃
    zz = zrows(D)
    order = [r['seq'] for r in zz][::-1]
    before = [(r['seq'], r['part_name'], r['normal_time']) for r in zz]
    st, j = call('editor', 'post', '/api/model/%d/ie_rows/reorder' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'order': order, 'stage_id': D})
    after = [(r['seq'], r['part_name'], r['normal_time']) for r in zrows(D)]
    T['排序道']['真打 reorder(整區倒過來)'] = {'http': st, 'ok': j.get('ok'), 'error': j.get('error'), 'seq 連續無洞': [x[0] for x in after] == list(range(1, len(after) + 1)),
                                         '各道的值跟著自己走': [x[1:] for x in after] == [x[1:] for x in before][::-1]}
    # 分區匯入:從 M2 同名分區接到 D 的 Z 後面
    srcz = q('SELECT zone, COUNT(*) n FROM model_ie_process p WHERE model_id=? AND eolr IN (0, ?) AND segment=? AND stage_id=(SELECT MIN(id) FROM model_ie_stage WHERE model_id=?) GROUP BY zone', M2, E, SEG, M2)
    zi = next((r['zone'] for r in srcz if r['zone'] == Z), None) or (srcz[0]['zone'] if srcz else Z)
    x0 = zrows(D, zi)
    st, j = call('editor', 'post', '/api/model/%d/ie_import_zone' % M, {'eolr': E, 'segment': SEG, 'zone': zi, 'source_model_id': M2, 'stage_id': D})
    x1 = zrows(D, zi)
    T['分區匯入'] = {'http': st, 'resp': {k: j.get(k) for k in ('ok', 'error', 'imported', 'n', 'from', 'to', 'message')}, '分區': zi,
                 '來源 M2 該分區道數 Y': next((r['n'] for r in srcz if r['zone'] == zi), None), 'X 前 / 後': [len(x0), len(x1)],
                 '原本 X 列一字不動': [{k: r[k] for k in r} for r in x1[:len(x0)]] == [{k: r[k] for k in r} for r in x0]}
    # 送審 / 駁回 / 通過鎖定 / 一版一通過 / 新版通過舊版失效
    rv0 = one('SELECT COUNT(*) FROM ie_review')
    st, j = call('editor', 'post', '/api/model/%d/review/submit' % M, {'stage_id': D, 'eolr': E})
    pend = q("SELECT id, status, model_stage_id FROM ie_review WHERE model_stage_id=? AND status='pending'", D)
    T['送審'] = {'http': st, 'ok': j.get('ok'), 'ie_review 前 / 後': [rv0, one('SELECT COUNT(*) FROM ie_review')], 'pending 列(這一版)': len(pend)}
    rid = pend[0]['id'] if pend else FAKE
    rj = {}
    for nm, reason in (('空字串', ''), ('只有空白', '   '), ('對照:填了原因', 'B07 駁回原因')):
        st, j = call('manager', 'post', '/api/ie/review/%d/reject' % rid, {'reason': reason})
        rj[nm] = {'http': st, 'ok': j.get('ok'), 'error': j.get('error'), 'status 現值': one('SELECT status FROM ie_review WHERE id=?', rid),
                  'reject_reason 現值': one('SELECT reject_reason FROM ie_review WHERE id=?', rid)}
    rj['全庫 rejected 列數 / reject_reason 非空列數'] = [one("SELECT COUNT(*) FROM ie_review WHERE status='rejected'"),
                                                one("SELECT COUNT(*) FROM ie_review WHERE status='rejected' AND TRIM(COALESCE(reject_reason,''))<>''")]
    T['駁回'] = rj
    # 通過鎖定(第一次:舊版 S 沒鎖過)→ 再另存 D2 送審通過(新版通過舊版失效)
    hids = [r['header_id'] for r in q('SELECT DISTINCT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL', M)]

    def lockstate():
        return {'ie_stage is_approved=1(這個 Model 的 header)': one('SELECT COUNT(*) FROM ie_stage WHERE is_approved=1 AND header_id IN (%s)' % ','.join(map(str, hids)) if hids else 'SELECT 0'),
                'lock_history(這個 Model 的 header)': one('SELECT COUNT(*) FROM lock_history WHERE header_id IN (%s)' % ','.join(map(str, hids)) if hids else 'SELECT 0'),
                'model_ie_stage is_approved=1': q('SELECT id FROM model_ie_stage WHERE model_id=? AND is_approved=1', M),
                'model_ie_stage_approved': q('SELECT * FROM model_ie_stage_approved WHERE model_id=?', M),
                'pending(這個 Model)': one("SELECT COUNT(*) FROM ie_review WHERE status='pending' AND (model_stage_id IN (SELECT id FROM model_ie_stage WHERE model_id=?))", M)}

    def submit_approve(sid):
        call('editor', 'post', '/api/model/%d/review/submit' % M, {'stage_id': sid, 'eolr': E})
        p = q("SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", sid)
        if not p:
            return None, None
        r_ = p[0]['id']
        st_, j_ = call('manager', 'post', '/api/ie/review/%d/approve' % r_, {})
        if (j_ or {}).get('need_lock_confirm') or (j_ or {}).get('need_confirm'):
            st_, j_ = call('manager', 'post', '/api/ie/review/%d/approve' % r_, {'confirm': True, 'confirm_other': True})
        return r_, {'http': st_, 'ok': (j_ or {}).get('ok'), 'error': (j_ or {}).get('error')}
    L0 = lockstate()
    rA, resA = submit_approve(D)
    L1 = lockstate()
    T['通過鎖定'] = {'review': rA, '核准回應': resA, '前': L0, '後': L1, '那一筆 review 現值': one('SELECT status FROM ie_review WHERE id=?', rA) if rA else None}
    st, j = call('editor', 'post', '/api/model/%d/ie_stages' % M, {'stage_name': 'B07草稿2', 'stage_id': D})
    D2 = j.get('stage_id')
    rB, resB = submit_approve(D2) if D2 else (None, None)
    L2 = lockstate()
    T['新版通過舊版失效'] = {'D2': D2, 'review': rB, '核准回應': resB, '前': L1, '後': L2,
                       'D 現在 is_approved': one('SELECT is_approved FROM model_ie_stage WHERE id=?', D),
                       'D2 現在 is_approved': one('SELECT is_approved FROM model_ie_stage WHERE id=?', D2) if D2 else None}
    T['一版一通過'] = {'全庫 每個 Model×EOLR 的通過版數(model_ie_stage_approved)': q('SELECT model_id, eolr, COUNT(*) n FROM model_ie_stage_approved GROUP BY model_id, eolr HAVING n > 1'),
                    'model_ie_stage is_approved=1 的 Model 數 > 1 版的': q('SELECT model_id, COUNT(*) n FROM model_ie_stage WHERE is_approved=1 GROUP BY model_id HAVING n > 1'),
                    'header 路 ie_stage is_approved=1 > 1 版的 header': q('SELECT header_id, COUNT(*) n FROM ie_stage WHERE is_approved=1 GROUP BY header_id HAVING n > 1')}
    # 新增鞋型 / 新增 Model / 新增 ART / 批次移轉 / 分派 / 改名 / 刪除 Model
    hb0 = one('SELECT COUNT(*) FROM ob_header')
    st, j = call('manager', 'post', '/api/ie/create_record', {'art': 'B07ART1', 'model_name': 'B07鞋名', 'eolr': 120})
    hb1 = one('SELECT COUNT(*) FROM ob_header')
    T['新增鞋型'] = {'http': st, 'resp': {k: j.get(k) for k in ('ok', 'error', 'header_id', 'id')}, 'ob_header 前 / 後': [hb0, hb1],
                 '該鞋名下 Model 數': one("SELECT COUNT(DISTINCT a.model_id) FROM ob_articles a JOIN ob_header h ON h.id=a.header_id WHERE h.model_name='B07鞋名'")}
    mb0 = one('SELECT COUNT(*) FROM model')
    st, j = call('manager', 'post', '/api/model/create', {'model_key': 'B07_NEWM', 'display_name': 'B07鞋名'})
    NM = j.get('model_id') or j.get('id')
    lst = call('manager', 'get', '/api/ie_model_list', log=False)[1]
    rowsl = lst.get('models') if isinstance(lst, dict) else lst
    T['新增 Model'] = {'http': st, 'resp': {k: j.get(k) for k in ('ok', 'error', 'model_id', 'id')}, 'model 前 / 後': [mb0, one('SELECT COUNT(*) FROM model')],
                     '列表 API 那一塊': [r for r in (rowsl or []) if isinstance(r, dict) and r.get('model_id') == NM][:3] if NM else None,
                     '列表 API 型別': type(lst).__name__, '列表 API 鍵': (sorted(lst.keys())[:20] if isinstance(lst, dict) else None)}
    p0 = one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', NM) if NM else None
    st, j = call('manager', 'post', '/api/model/%d/add_art' % (NM or FAKE), {'art': 'B07ART_FIRST', 'eolr': E})
    p1 = one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', NM) if NM else None
    st2, j2 = call('manager', 'post', '/api/model/%d/add_art' % (NM or FAKE), {'art': 'B07ART_SECOND', 'eolr': E})
    p2 = one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', NM) if NM else None
    T['新增 ART'] = {'第一個 http': st, 'resp': {k: j.get(k) for k in ('ok', 'error', 'imported', 'materialized', 'n_rows')}, 'model_ie_process 0 → ?': [p0, p1],
                   '第二個 http': st2, 'resp2': {k: j2.get(k) for k in ('ok', 'error')}, '第二個前 / 後': [p1, p2],
                   '有 IE 內容又沒掛 Model 的 ART(母體)': one("SELECT COUNT(*) FROM ob_articles WHERE model_id IS NULL")}
    # 批次移轉:把 M2 的一個 ART 搬到 NM
    art_m3 = q('SELECT art, header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL ORDER BY id LIMIT 1', M3)
    a0 = [one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', M3), one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', NM)]
    st, j = call('manager', 'post', '/api/ie/transfer_art', {'items': [{'art': art_m3[0]['art'], 'header_id': art_m3[0]['header_id']}], 'to_model_id': NM})
    a1 = [one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', M3), one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', NM)]
    T['批次移轉 ART'] = {'http': st, 'resp': {k: j.get(k) for k in ('ok', 'error', 'code', 'moved')}, '來源 M3 / 目標 NM 的 model_ie_process 前': a0, '後': a1,
                     'ART 現在掛的 Model': one('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', art_m3[0]['art'], art_m3[0]['header_id'])}
    # 分派 Model:editor 端「我的」(assignments_by_user)出現 / 消失
    hM3 = [r['header_id'] for r in q('SELECT DISTINCT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL', M3)]
    mine0 = call('editor', 'get', '/api/ie/assignments_by_user?user_id=%d' % uid['editor'], log=False)[1].get('header_ids') or []
    for h in hM3:
        call('manager', 'post', '/api/ie/%d/unassign' % h, {'user_id': uid['editor']})
    mine1 = call('editor', 'get', '/api/ie/assignments_by_user?user_id=%d' % uid['editor'], log=False)[1].get('header_ids') or []
    call('manager', 'post', '/api/model/%d/assign' % M3, {'user_id': uid['editor']})
    mine2 = call('editor', 'get', '/api/ie/assignments_by_user?user_id=%d' % uid['editor'], log=False)[1].get('header_ids') or []
    T['分派 Model'] = {'M3 的 header': hM3, '分派中 → 取消後 → 再分派(M3 的 header 在不在 editor 的「我的」)':
                     [sorted(set(hM3) & set(mine0)), sorted(set(hM3) & set(mine1)), sorted(set(hM3) & set(mine2))],
                     'editor 有沒有 Model 層取消分派的端點(源碼掃)': None}
    # Model 管理(改名)
    pm0 = one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', M3)
    fpm = hashlib.sha256(json.dumps(q('SELECT * FROM model_ie_process WHERE model_id=? ORDER BY id', M3), default=str).encode()).hexdigest()[:16]
    st, j = call('manager', 'put', '/api/model/%d' % M3, {'display_name': 'B07改名'})
    T['Model 管理(改名)'] = {'http': st, 'ok': j.get('ok'), 'error': j.get('error'), 'model_ie_process 前 / 後': [pm0, one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', M3)],
                         '逐格指紋 前 / 後': [fpm, hashlib.sha256(json.dumps(q('SELECT * FROM model_ie_process WHERE model_id=? ORDER BY id', M3), default=str).encode()).hexdigest()[:16]],
                         'display_name 現值': one('SELECT display_name FROM model WHERE id=?', M3)}
    # 刪除 Model:NM(有 ART 歸屬、有工序)/ M(有鎖定版)/ 一個空 Model
    st, j = call('manager', 'post', '/api/model/create', {'model_key': 'B07_EMPTY', 'display_name': 'B07空'})
    EM = j.get('model_id') or j.get('id')
    dm = {}
    for nm, mid in (('NM(有 ART、有工序)', NM), ('M(有鎖定版)', M), ('EM(空)', EM)):
        b0 = [one('SELECT COUNT(*) FROM model'), one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', mid)]
        st, j = call('manager', 'delete', '/api/model/%d' % (mid or FAKE))
        dm[nm] = {'http': st, 'ok': j.get('ok'), 'error': j.get('error'), 'model 列數 / 該 Model 工序 前': b0,
                  '後': [one('SELECT COUNT(*) FROM model'), one('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', mid)]}
    dm['全庫孤兒列(model_ie_process / 群組 / stage 指向不存在的 model)'] = [
        one('SELECT COUNT(*) FROM model_ie_process p WHERE NOT EXISTS(SELECT 1 FROM model m WHERE m.id=p.model_id)'),
        one('SELECT COUNT(*) FROM model_ie_process_group p WHERE NOT EXISTS(SELECT 1 FROM model m WHERE m.id=p.model_id)'),
        one('SELECT COUNT(*) FROM model_ie_stage p WHERE NOT EXISTS(SELECT 1 FROM model m WHERE m.id=p.model_id)')]
    T['刪除 Model'] = dm
    # 產能導出:匯出檔列數(畫面那一半在 probe)
    rr = call('manager', 'get', '/api/ie/export/capacity', raw=True)
    blob = rr.get_data()
    nrows = None
    if blob[:2] == b'PK':
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True)
        nrows = {ws.title: ws.max_row for ws in wb.worksheets}
    T['產能導出'] = {'manager http': rr.status_code, 'bytes': len(blob), '是 xlsx': blob[:2] == b'PK', '各分頁列數(含表頭)': nrows,
                 'viewer http': call('viewer', 'get', '/api/ie/export/capacity', raw=True).status_code}
    out['14-2'] = T

    # ═════════════════ 14-3(第 94 條)注故意失敗點 ═════════════════
    F = {}

    def fault_case(name, pat, nth, fn, tabs):
        s1 = snap(tabs)
        Fault.arm(pat, nth)
        try:
            res = fn()
        except Exception as ex:
            res = ('例外', type(ex).__name__, str(ex)[:200])
        fired = Fault.fired
        Fault.off()
        s2 = snap(tabs)
        F[name] = {'故意失敗點真的觸發': fired, '回應': res, '逐張前後(列數, 指紋)': {t: [s1[t], s2[t]] for t in tabs}, '有異動的表': snapdiff(s1, s2)}

    # 另存:三張表各輪一次(第 1 次 INSERT 那張表就炸)
    sv = lambda nm: (lambda: call('editor', 'post', '/api/model/%d/ie_stages' % M2, {'stage_name': nm, 'stage_id': q('SELECT MIN(id) i FROM model_ie_stage WHERE model_id=?', M2)[0]['i']}))
    T4 = ['model_ie_stage', 'model_ie_process', 'model_ie_process_group', 'model_ie_group_headcount', 'model_ie_post_value']
    fault_case('另存 · 第 1 張(model_ie_process)寫到第 2 列時失敗', r'INSERT INTO model_ie_process\s*\(', 2, sv('B07F1'), T4)
    fault_case('另存 · 第 2 張(model_ie_process_group)第 1 列失敗', r'INSERT INTO model_ie_process_group', 1, sv('B07F2'), T4)
    fault_case('另存 · 第 3 張(model_ie_group_headcount)第 1 列失敗', r'INSERT INTO model_ie_group_headcount', 1, sv('B07F3'), T4)
    F['另存 · 對照組(不注)'] = {}
    c0 = mtot(M2)
    st, j = sv('B07F0')()
    F['另存 · 對照組(不注)'] = {'http': st, 'ok': j.get('ok'), 'Model 合計 前 / 後': [c0, mtot(M2)]}
    # 合併:群組表寫進去之後、人數表寫的時候失敗
    Dm2 = j.get('stage_id')
    F['另存 · 對照組(不注)']['新版'] = cnt(Dm2) if Dm2 else None
    F['另存 · 對照組(不注)']['resp'] = {k: j.get(k) for k in ('ok', 'error', 'stage_id', 'copied_rows')}
    zm2s = q('SELECT zone, MIN(seq) a, MAX(seq) b FROM model_ie_process WHERE stage_id=? AND eolr IN (0, ?) AND segment=? GROUP BY zone HAVING COUNT(*)>=2 LIMIT 1', Dm2, E, SEG)
    assert zm2s, '合併的母體不成立:M2 另存出的版 %s 在 %s 沒有 >= 2 道的分區(%s)' % (Dm2, SEG, F['另存 · 對照組(不注)'])
    zm2 = zm2s[0]
    T2 = ['model_ie_process_group', 'model_ie_group_headcount', 'model_ie_process', 'model_ie_row_actual']
    fault_case('合併 · 人數表寫入時失敗', r'(INSERT|REPLACE|UPSERT).*model_ie_group_headcount|INSERT INTO model_ie_group_headcount', 1,
               lambda: call('editor', 'post', '/api/model/%d/ie_group' % M2, {'eolr': E, 'segment': SEG, 'zone': zm2['zone'], 'seqs': [zm2['a'], zm2['a'] + 1], 'headcount': 2, 'stage_id': Dm2}), T2)
    st, j = call('editor', 'post', '/api/model/%d/ie_group' % M2, {'eolr': E, 'segment': SEG, 'zone': zm2['zone'], 'seqs': [zm2['a'], zm2['a'] + 1], 'headcount': 2, 'stage_id': Dm2})
    g2id = j.get('group_id') or j.get('id') or (q('SELECT id FROM model_ie_process_group WHERE stage_id=? ORDER BY id DESC LIMIT 1', Dm2)[0]['id'])
    F['合併 · 對照組(不注)'] = {'http': st, 'ok': j.get('ok'), 'group_id': g2id}
    aoA = q('SELECT seq, actual_operators FROM model_ie_process WHERE stage_id=? ORDER BY eolr, segment, zone, seq', Dm2)
    fault_case('解除合併 · 第 2 張表刪除時失敗', r'DELETE FROM model_ie_process_group', 1,
               lambda: call('editor', 'delete', '/api/model/%d/ie_group/%d' % (M2, g2id)), T2)
    F['解除合併 · actual_operators 逐格(注之前 = 注之後)'] = aoA == q('SELECT seq, actual_operators FROM model_ie_process WHERE stage_id=? ORDER BY eolr, segment, zone, seq', Dm2)
    # 批次存檔:fault_at(15-2 ② 也用這一案)
    T1 = ['model_ie_process']
    fault_case('批次存檔 · fault_at=3(產品自己的注入點)', r'^$', 1,
               lambda: call('editor', 'post', '/api/model/%d/ie_rows' % M2, {'eolr': E, 'segment': SEG, 'stage_id': Dm2,
                                                                         'rows': [{'eolr': E, 'segment': SEG, 'zone': zm2['zone'], 'seq': 800 + i, 'normal_time': 2 + i} for i in range(5)], 'fault_at': 3}), T1)
    # 通過鎖定:ie_stage 寫進去之後、lock_history / ie_review 那一步失敗
    TL = ['ie_stage', 'lock_history', 'ie_review', 'model_ie_stage', 'model_ie_stage_approved']
    call('editor', 'post', '/api/model/%d/review/submit' % M2, {'stage_id': Dm2, 'eolr': E})
    rp = q("SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", Dm2)
    rpid = rp[0]['id'] if rp else FAKE

    def appr():
        st_, j_ = call('manager', 'post', '/api/ie/review/%d/approve' % rpid, {'confirm': True, 'confirm_other': True})
        return st_, {k: j_.get(k) for k in ('ok', 'error', 'need_lock_confirm')}
    fault_case('通過鎖定 · 結掉 pending(UPDATE ie_review)時失敗', r'UPDATE ie_review SET status', 1, appr, TL)
    F['通過鎖定 · 注完之後那一筆 review 狀態'] = one('SELECT status FROM ie_review WHERE id=?', rpid)
    fault_case('通過鎖定 · 寫 lock_history 時失敗', r'INSERT INTO lock_history', 1, appr, TL)
    # 新版通過:換一個 Model(M 已有通過版 D2)⇒ 另存 D3、送審、核准時注在 model_ie_stage_approved
    st, j = call('editor', 'post', '/api/model/%d/ie_stages' % M, {'stage_name': 'B07草稿3', 'stage_id': D2 or D})
    D3 = j.get('stage_id')
    call('editor', 'post', '/api/model/%d/review/submit' % M, {'stage_id': D3, 'eolr': E})
    rp3 = q("SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", D3)
    rp3id = rp3[0]['id'] if rp3 else FAKE
    fault_case('新版通過 · 舊版轉 0 / 記通過版那一步失敗', r'(INSERT|UPDATE|REPLACE|DELETE)[^;]*model_ie_stage_approved', 1,
               lambda: (lambda r_: (r_[0], {k: r_[1].get(k) for k in ('ok', 'error')}))(call('manager', 'post', '/api/ie/review/%d/approve' % rp3id, {'confirm': True, 'confirm_other': True})), TL)
    F['新版通過 · 注完之後那一筆 review 狀態'] = one('SELECT status FROM ie_review WHERE id=?', rp3id)
    out['14-3'] = F

    # 後面幾段要一份乾淨草稿(D4)與一份待審(D5);鎖定版取 model_ie_stage_approved 現值
    base_ = q('SELECT stage_id FROM model_ie_stage_approved WHERE model_id=? AND eolr=?', M, E)
    LOCKED = base_[0]['stage_id'] if base_ else None
    D4 = call('editor', 'post', '/api/model/%d/ie_stages' % M, {'stage_name': 'B07草稿4', 'stage_id': LOCKED or D})[1].get('stage_id')
    D5 = call('editor', 'post', '/api/model/%d/ie_stages' % M, {'stage_name': 'B07草稿5', 'stage_id': LOCKED or D})[1].get('stage_id')
    assert D4 and D5, '草稿 D4 / D5 另存失敗'
    call('editor', 'post', '/api/model/%d/review/submit' % M, {'stage_id': D5, 'eolr': E})
    out['後段用的版本'] = {'D4 草稿': D4, 'D5 待審': D5, 'D5 pending 列': one("SELECT COUNT(*) FROM ie_review WHERE model_stage_id=? AND status='pending'", D5),
                       '鎖定版(model_ie_stage_approved)': LOCKED}

    # ═════════════════ 15-1(第 98 條)七個閘 × 四角色 ═════════════════
    G = {}
    src = io.open(os.path.join(root, 'flask_backend', 'app.py'), encoding='utf-8').read().replace('\r\n', '\n')
    RT = route_gates(src)
    G['母體:路由數'] = len(RT)
    hD = hids[0] if hids else FAKE
    for h in hids:
        call('manager', 'post', '/api/ie/%d/assign' % h, {'user_id': uid['editor']}, log=False)
    # 每個閘挑一支「只掛它一道角色閘」的端點(機械挑:gates 恰好是它 / 它 + 分派閘),打四角色
    picks = {}
    for gname in ('_require_login', '_require_manager', '_require_submitter', '_require_editplus', '_can_edit_ie', '_require_model_assigned', '_unit_allowed'):
        cands = [r for r in RT if gname in r['gates'] and not r['path'].count('<path')]
        picks[gname] = [{'path': r['path'], 'methods': r['methods'], 'gates': r['gates'], 'def': r['def']} for r in cands][:40]
    G['各閘掛在哪幾支(機械枚舉)'] = {k: [(x['path'], x['methods'], x['gates']) for x in v] for k, v in picks.items()}
    PROBE = {
        '_require_manager': ('get', '/api/ie/stages/%d/lock_history' % hD, None),
        '_require_submitter': ('post', '/api/model/%d/review/withdraw' % M, {}),
        '_require_editplus': None,
        '_can_edit_ie': ('post', '/api/ie/cell/add_row', {'header_id': hD, 'segment': SEG, 'zone': Z, 'process_name': 'B07', 'stage_id': None}),
        '_require_model_assigned': ('put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 1, 'normal_time': None, 'stage_id': D4}),
        '_unit_allowed': ('get', '/api/ie/export/capacity', None),
        '_require_login': ('get', '/api/models', None),
    }
    ep = [x for x in picks['_require_editplus']]
    if ep:
        x = ep[0]
        PROBE['_require_editplus'] = (x['methods'][0].lower(), re.sub(r'<int:\w+>', str(M), x['path']), {} if x['methods'][0] != 'GET' else None)
    gate4 = {}
    for gname, pr in PROBE.items():
        if not pr:
            gate4[gname] = '母體裡沒有掛它的端點'
            continue
        m_, u_, b_ = pr
        gate4[gname] = {'打的端點': '%s %s' % (m_.upper(), u_), '四角色': {role: call(role, m_, u_, b_)[0] for role in ROLES},
                        '未登入': call('anon', m_, u_, b_)[0]}
    # _unit_allowed(逐人開關):viewer 設一份不含 export 的權限矩陣 ⇒ 再打一次;再開 export ⇒ 再打一次;復原
    col = [r['name'] for r in q('PRAGMA table_info(sys_users)')]
    if 'permissions' in col:
        xq("UPDATE sys_users SET permissions='[]' WHERE id=?", uid['viewer'])
        off = call('viewer', 'get', '/api/ie/export/capacity')[0]
        xq("UPDATE sys_users SET permissions=? WHERE id=?", json.dumps(['export']), uid['viewer'])
        on = call('viewer', 'get', '/api/ie/export/capacity')[0]
        xq('UPDATE sys_users SET permissions=NULL WHERE id=?', uid['viewer'])
        gate4['_unit_allowed · 逐人開關(viewer)'] = {'矩陣 = []': off, "矩陣 = ['export']": on, 'permissions 欄': True}
    else:
        gate4['_unit_allowed · 逐人開關(viewer)'] = {'permissions 欄': False}
    # _require_model_assigned:沒分派的 editor(editor2 取消 M 的分派)⇒ 403
    for h in hids:
        call('manager', 'post', '/api/ie/%d/unassign' % h, {'user_id': uid['editor2']}, log=False)
    gate4['_require_model_assigned · 沒分派的 editor2'] = call('editor2', 'put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 1, 'normal_time': 5.5, 'stage_id': D4})
    call('manager', 'post', '/api/model/%d/assign' % M, {'user_id': uid['editor2']}, log=False)
    G['① 七閘 × 四角色'] = gate4
    # ③ 動態量呼叫點(ast:活碼裡真的 Call 到)
    G['③ ast 呼叫點'] = {g: ast_calls(src, g) for g in ('_require_editor', '_require_manager', '_require_submitter')}
    # ④ manager 兩條寫入路徑 + 回頭查 DB
    sA = snap(['ie_process', 'model_ie_process'])
    G['④ manager 兩條寫入路徑'] = {
        'header 路 POST /api/ie/cell/add_row': call('manager', 'post', '/api/ie/cell/add_row', {'header_id': hD, 'segment': SEG, 'zone': Z, 'process_name': 'B07mgr'})[0],
        'header 路 POST /api/ie/cell/save': call('manager', 'post', '/api/ie/cell/save', {'cell_id': 1, 'field': 'normal_time', 'value': 9})[0],
        'Model 路 PUT /api/model/M/ie_row': call('manager', 'put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 1, 'normal_time': 77.7, 'stage_id': D4})[0],
        'Model 路 POST /api/model/M/ie_rows': call('manager', 'post', '/api/model/%d/ie_rows' % M, {'eolr': E, 'segment': SEG, 'rows': [{'zone': Z, 'seq': 1, 'normal_time': 77.7}], 'stage_id': D4})[0],
        '回頭查 DB 兩張工序表異動': snapdiff(sA, snap(['ie_process', 'model_ie_process']))}
    out['15-1'] = G

    # ═════════════════ 15-2(第 99 條)═════════════════
    W = {}
    rws = sheet('editor', M, D4)
    rv = None
    for zz_ in rws.get('zones') or []:
        if zz_.get('zone') == Z:
            for rr_ in zz_.get('rows') or []:
                rv = {'seq': rr_.get('seq'), 'row_version': rr_.get('row_version'), 'normal_time': rr_.get('normal_time'), 'keys': sorted(rr_.keys())[:60]}
                break
    W['A 讀到的那一道'] = rv
    if rv and rv.get('row_version') is not None:
        sB = call('editor2', 'put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': rv['seq'], 'normal_time': 11.11, 'base_row_version': rv['row_version'], 'stage_id': D4})
        dbB = one('SELECT normal_time FROM model_ie_process WHERE stage_id=? AND eolr IN (0, ?) AND segment=? AND zone=? AND seq=?', D4, E, SEG, Z, rv['seq'])
        sA_ = call('editor', 'put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': rv['seq'], 'normal_time': 22.22, 'base_row_version': rv['row_version'], 'stage_id': D4})
        dbA = one('SELECT normal_time FROM model_ie_process WHERE stage_id=? AND eolr IN (0, ?) AND segment=? AND zone=? AND seq=?', D4, E, SEG, Z, rv['seq'])
        nv = None
        for zz_ in sheet('editor', M, D4).get('zones') or []:
            if zz_.get('zone') == Z:
                nv = next((x.get('row_version') for x in zz_.get('rows') or [] if x.get('seq') == rv['seq']), None)
        sC = call('editor', 'put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': rv['seq'], 'normal_time': 33.33, 'base_row_version': nv, 'stage_id': D4})
        dbC = one('SELECT normal_time FROM model_ie_process WHERE stage_id=? AND eolr IN (0, ?) AND segment=? AND zone=? AND seq=?', D4, E, SEG, Z, rv['seq'])
        W['① 樂觀鎖'] = {'B 用同一個 version 存': [sB[0], sB[1].get('ok')], 'DB 之後': dbB, 'A 用舊 version 存': [sA_[0], sA_[1].get('ok'), sA_[1].get('error')],
                       'DB 之後(應仍是 B 的值)': dbA, 'A 改用新 version': [sC[0], sC[1].get('ok')], 'DB 之後(應是 A 的新值)': dbC, '新 version': nv}
    else:
        W['① 樂觀鎖'] = {'讀不到 row_version': rv}
    W['② fault_at'] = F.get('批次存檔 · fault_at=3(產品自己的注入點)')
    n0 = one('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', D4)
    st, j = call('editor', 'post', '/api/model/%d/ie_rows' % M, {'eolr': E, 'segment': SEG, 'stage_id': D4,
                                                              'rows': [{'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 700 + i, 'normal_time': 3 + i} for i in range(5)]})
    W['② 對照:不帶 fault_at'] = {'http': st, 'ok': j.get('ok'), 'error': j.get('error'), '列數 前 / 後': [n0, one('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', D4)]}
    # ③ 端點存在 + 閘 + 打錯 method
    url_map = {}
    for rule in app.url_map.iter_rules():
        url_map.setdefault(rule.rule, set()).update(m for m in rule.methods if m not in ('HEAD', 'OPTIONS'))
    W['url_map'] = {k: sorted(v) for k, v in url_map.items() if k.startswith('/api/ie/cell') or k.startswith('/api/model/') or k in ('/api/ie/create_record', '/api/ie/transfer_art', '/api/ie/export/capacity')}
    W['路由閘(ast / 活碼)'] = [r for r in RT if r['path'].startswith('/api/ie/cell') or r['path'].startswith('/api/model/') or r['path'] in ('/api/ie/create_record', '/api/ie/transfer_art', '/api/ie/export/capacity')]
    wrong = {}
    for path, ms in W['url_map'].items():
        u_ = re.sub(r'<int:\w+>', str(M), path)
        bad = next((m for m in ('PATCH', 'PUT', 'DELETE', 'POST', 'GET') if m not in ms), None)
        if bad:
            wrong[path] = [bad, call('editor', bad.lower(), u_, {} if bad != 'GET' else None, log=False)[0]]
    W['③ 打錯 method'] = wrong
    W['⑤ Model 路三支 group 端點(editor 打)'] = {
        'POST ie_group': call('editor', 'post', '/api/model/%d/ie_group' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seqs': [1, 2], 'headcount': 2, 'stage_id': D4})[0],
        'PATCH ie_group/<gid>': call('editor', 'patch', '/api/model/%d/ie_group/%d' % (M, FAKE), {'eolr': E, 'headcount': 3})[0],
        'DELETE ie_group/<gid>': call('editor', 'delete', '/api/model/%d/ie_group/%d' % (M, FAKE))[0]}
    out['15-2'] = W

    # ═════════════════ 15-3(第 100 條)流程端點逐行四角色 ═════════════════
    P = {}
    hX = hids[-1] if hids else FAKE
    stX = q('SELECT id FROM ie_stage WHERE header_id=? ORDER BY id LIMIT 1', hX)
    sX = stX[0]['id'] if stX else FAKE
    LINES = [
        ('送審 /api/ie/review/submit', 'post', '/api/ie/review/submit', {'header_id': hX}),
        ('送審 /api/model/<id>/review/submit', 'post', '/api/model/%d/review/submit' % M, {'stage_id': D4, 'eolr': E}),
        ('撤回 /api/ie/review/withdraw', 'post', '/api/ie/review/withdraw', {'header_id': hX}),
        ('佇列 /api/ie/review/queue', 'get', '/api/ie/review/queue', None),
        ('歷史 /api/ie/review/history', 'get', '/api/ie/review/history', None),
        ('通過 /api/ie/review/<id>/approve', 'post', '/api/ie/review/%d/approve' % FAKE, {}),
        ('駁回 /api/ie/review/<id>/reject', 'post', '/api/ie/review/%d/reject' % FAKE, {'reason': 'x'}),
        ('鎖定 /api/ie/stages/<h>/<s>/approve', 'post', '/api/ie/stages/%d/%d/approve' % (FAKE, FAKE), {}),
        ('解鎖 /api/ie/stages/<h>/unlock', 'post', '/api/ie/stages/%d/unlock' % FAKE, {}),
        ('鎖定歷史 /api/ie/stages/<h>/lock_history', 'get', '/api/ie/stages/%d/lock_history' % hX, None),
        ('刪版本 /api/ie/stages/<h>/<s>/delete', 'post', '/api/ie/stages/%d/%d/delete' % (FAKE, FAKE), {}),
        ('建版本 /api/ie/stages/<h>', 'post', '/api/ie/stages/%d' % hX, {'stage_name': 'B07_%s'}),
        ('分區匯入 /api/ie/import/search', 'get', '/api/ie/import/search?q=a', None),
        ('分區匯入 /api/ie/import/zones', 'get', '/api/ie/import/zones?header_id=%d' % hX, None),
        ('分區匯入 /api/ie/import/apply', 'post', '/api/ie/import/apply', {}),
    ]
    rowsP = {}
    for nm, m_, u_, b_ in LINES:
        rowsP[nm] = {}
        for role in ROLES:
            bb = dict(b_, stage_name='B07_%s' % role) if (b_ and 'stage_name' in b_) else b_
            st_, j_ = call(role, m_, u_, bb)
            rowsP[nm][role] = [st_, (j_.get('error') or '')[:60]]
    P['① 逐行四角色'] = rowsP
    P['① 路由閘(ast / 活碼)'] = [r for r in RT if r['path'].startswith('/api/ie/review') or r['path'].startswith('/api/ie/stages') or r['path'].startswith('/api/ie/import')
                              or r['path'] in ('/api/model/<int:model_id>/review/submit',)]
    # ② 刪版本三種:角色閘 / 不存在 / 現行鎖定版 / 曾鎖過 / 至少留一版
    hdr = q("SELECT s.header_id hid, COUNT(*) n FROM ie_stage s GROUP BY s.header_id HAVING n >= 1 ORDER BY s.header_id LIMIT 6")
    dcases = {}
    if hdr:
        h1 = hdr[0]['hid']
        for role in ('editor',):
            call('manager', 'post', '/api/ie/%d/assign' % h1, {'user_id': uid['editor']}, log=False)
        sts = q('SELECT id, is_approved FROM ie_stage WHERE header_id=? ORDER BY id', h1)
        dcases['母體 header'] = {'header_id': h1, '版本': sts, 'lock_history': one('SELECT COUNT(*) FROM lock_history WHERE header_id=?', h1)}
        dcases['角色閘擋(manager / admin / viewer 打真的那一版)'] = {role: call(role, 'post', '/api/ie/stages/%d/%d/delete' % (h1, sts[0]['id']), {})[0] for role in ('manager', 'admin', 'viewer')}
        dcases['那一版不存在(editor,已分派的 header 上打不存在的 stage)'] = call('editor', 'post', '/api/ie/stages/%d/%d/delete' % (h1, FAKE), {})
        dcases['那一版不存在(editor,假 header 假 stage)'] = call('editor', 'post', '/api/ie/stages/%d/%d/delete' % (FAKE, FAKE), {})
        dcases['至少留一版(只有一版時刪它)'] = call('editor', 'post', '/api/ie/stages/%d/%d/delete' % (h1, sts[0]['id']), {}) if len(sts) == 1 else '這個 header 不只一版:%d' % len(sts)
        # 鎖定版 / 曾鎖過:用 M 的 header(lock_model 走 set_stage_approved 寫在 header 的 ie_stage 上)
        ap = q('SELECT s.id, s.header_id, s.is_approved, (SELECT COUNT(*) FROM lock_history l WHERE l.stage_id=s.id) lh FROM ie_stage s WHERE s.header_id IN (%s) ORDER BY s.id' % ','.join(map(str, hids))) if hids else []
        dcases['M 的 header 版本(鎖定狀態)'] = ap
        cur = next((r for r in ap if r['is_approved'] == 1), None)
        ever = next((r for r in ap if r['is_approved'] == 0 and r['lh'] > 0), None)
        dcases['現行鎖定版'] = call('editor', 'post', '/api/ie/stages/%d/%d/delete' % (cur['header_id'], cur['id']), {}) if cur else '母體 0'
        dcases['曾經鎖定過'] = call('editor', 'post', '/api/ie/stages/%d/%d/delete' % (ever['header_id'], ever['id']), {}) if ever else '母體 0'
        # 上面 h1 不在任何 Model 底下(分派不上)⇒ 換 M3 的 header(editor 已分派)重做「不存在 / 曾鎖過 / 至少留一版」
        h3s = q('SELECT DISTINCT a.header_id h, (SELECT COUNT(*) FROM ie_stage s WHERE s.header_id=a.header_id) ns FROM ob_articles a WHERE a.model_id=? AND a.header_id IS NOT NULL ORDER BY a.header_id', M3)
        mine_ = set(call('editor', 'get', '/api/ie/assignments_by_user?user_id=%d' % uid['editor'], log=False)[1].get('header_ids') or [])
        dcases['M3 的 header(版本數 / editor 有沒有分派)'] = [(r['h'], r['ns'], r['h'] in mine_) for r in h3s]
        ok3 = [r for r in h3s if r['h'] in mine_]
        if ok3:
            hA = ok3[0]['h']
            dcases['那一版不存在(editor,已分派的 M3 header 上打不存在的 stage)'] = call('editor', 'post', '/api/ie/stages/%d/%d/delete' % (hA, FAKE), {})
            one_ = next((r for r in ok3 if r['ns'] == 1), None)
            if not one_:
                hz = ok3[-1]['h']
                if one('SELECT COUNT(*) FROM ie_stage WHERE header_id=?', hz) == 0:
                    call('editor', 'post', '/api/ie/stages/%d' % hz, {'stage_name': 'B07唯一版'})
                one_ = {'h': hz, 'ns': one('SELECT COUNT(*) FROM ie_stage WHERE header_id=?', hz)}
            s1 = q('SELECT id, is_approved FROM ie_stage WHERE header_id=? ORDER BY id', one_['h'])
            dcases['至少留一版(M3 header 只有一版時刪它)'] = {'header': one_['h'], '版本': s1,
                                                    '結果': call('editor', 'post', '/api/ie/stages/%d/%d/delete' % (one_['h'], s1[0]['id']), {}) if len(s1) == 1 else '不只一版'}
            hB = ok3[1]['h'] if len(ok3) > 1 else hA
            if one('SELECT COUNT(*) FROM ie_stage WHERE header_id=?', hB) < 2:
                call('editor', 'post', '/api/ie/stages/%d' % hB, {'stage_name': 'B07第二版'})
            sB_ = q('SELECT id FROM ie_stage WHERE header_id=? ORDER BY id DESC', hB)
            ap1 = call('manager', 'post', '/api/ie/stages/%d/%d/approve' % (hB, sB_[0]['id']), {})
            un1 = call('manager', 'post', '/api/ie/stages/%d/unlock' % hB, {})
            dcases['曾經鎖定過(M3 header:鎖 → 解鎖 → editor 刪)'] = {'header': hB, 'stage': sB_[0]['id'], '鎖': [ap1[0], ap1[1].get('ok')], '解鎖': [un1[0], un1[1].get('ok')],
                                                           '現在 is_approved / lock_history': [one('SELECT is_approved FROM ie_stage WHERE id=?', sB_[0]['id']),
                                                                                               one('SELECT COUNT(*) FROM lock_history WHERE stage_id=?', sB_[0]['id'])],
                                                           '結果': call('editor', 'post', '/api/ie/stages/%d/%d/delete' % (hB, sB_[0]['id']), {})}
    P['② 刪版本'] = dcases
    # ④ 駁回三案(用 14-2 那一段的實得;這裡再對一筆新的 pending 各打一次)
    P['④ 駁回'] = T.get('駁回')
    # ⑤ 鎖定不帶 note
    P['⑤ 鎖定不帶 note(header 路 approve stage)'] = {role: call(role, 'post', '/api/ie/stages/%d/%d/approve' % (hX, sX), {})[0] for role in ('manager', 'admin')}
    P['⑤ 鎖定 · lock_history 這一 header 前後'] = one('SELECT COUNT(*) FROM lock_history WHERE header_id=?', hX)
    out['15-3'] = P

    # ═════════════════ 15-4(第 101 條)═════════════════
    C = {}
    C['401 API(未登入打 /api/models)'] = call('anon', 'get', '/api/models')[0]
    rr = call('anon', 'get', '/ie-list', raw=True)
    C['401 頁面(未登入打 /ie-list)'] = [rr.status_code, rr.headers.get('Location')]
    C['403 角色不足(viewer PUT ie_row)'] = call('viewer', 'put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 1, 'normal_time': 5})[0]
    C['404 資源不存在(GET /api/ie/detail/999999)'] = call('editor', 'get', '/api/ie/detail/%d' % FAKE)[0]
    C['405 method 不允許(GET /api/model/M/ie_rows)'] = call('editor', 'get', '/api/model/%d/ie_rows' % M)[0]
    C['405 method 不允許(PATCH /api/model/M/ie_rows)'] = call('editor', 'patch', '/api/model/%d/ie_rows' % M, {})[0]
    C['409 動鎖定版(editor PUT 鎖定版 LOCKED)'] = call('editor', 'put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 1, 'normal_time': 5, 'stage_id': LOCKED})
    C['409 動待審版(editor PUT 待審的 D5)'] = call('editor', 'put', '/api/model/%d/ie_row' % M, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 1, 'normal_time': 5, 'stage_id': D5})
    C['409 樂觀鎖衝突'] = W.get('① 樂觀鎖', {}).get('A 用舊 version 存')
    C['400 參數錯誤(PUT ie_row normal_time=-5)'] = call('editor', 'put', '/api/model/%d/ie_row' % M2, {'eolr': E, 'segment': SEG, 'zone': zm2['zone'], 'seq': zm2['a'], 'normal_time': -5, 'stage_id': Dm2})
    C['500'] = '量不到:沙盒裡造不出伺服器錯誤(不改產品碼)'
    pair = {}
    pair['PUT /api/model/<id>/ie_row'] = {'㈠ viewer + 不存在的 Model': call('viewer', 'put', '/api/model/%d/ie_row' % FAKE, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 1})[0],
                                          '㈡ viewer + 存在的 Model': call('viewer', 'put', '/api/model/%d/ie_row' % M2, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 1})[0],
                                          '㈢ editor + 不存在的 Model': call('editor', 'put', '/api/model/%d/ie_row' % FAKE, {'eolr': E, 'segment': SEG, 'zone': Z, 'seq': 1})}
    pair['POST /api/ie/review/<id>/approve'] = {'㈠ viewer + 不存在': call('viewer', 'post', '/api/ie/review/%d/approve' % FAKE, {})[0],
                                                '㈡ viewer + 存在': call('viewer', 'post', '/api/ie/review/%d/approve' % (rid or FAKE), {})[0],
                                                '㈢ manager + 不存在': call('manager', 'post', '/api/ie/review/%d/approve' % FAKE, {})}
    pair['DELETE /api/model/<id>'] = {'㈠ viewer + 不存在': call('viewer', 'delete', '/api/model/%d' % FAKE)[0],
                                      '㈡ viewer + 存在': call('viewer', 'delete', '/api/model/%d' % M2)[0],
                                      '㈢ manager + 不存在': call('manager', 'delete', '/api/model/%d' % FAKE)}
    C['② 權限先於存在性'] = pair
    out['15-4'] = C

    # ═════════════════ 15-6a / 15-6a-1(第 104 / 105 條)═════════════════
    out['15-6a-1'] = export_probe(root, call, q, None)
    return fin(out, a, live_sha0)


def route_gates(src):
    live = HT.mask_code(src).split('\n')
    out = []
    for r in HT.routes(src):
        gates = sorted({m.group(1) for k in range(r['start'], r['end']) for m in GATE_RE.finditer(live[k])})
        out.append({'path': r['path'], 'methods': r['methods'], 'def': r['def'], 'line': r['start'], 'gates': gates})
    return out


def ast_calls(src, name):
    tree_ = ast.parse(src)
    n = 0
    for nd in ast.walk(tree_):
        if isinstance(nd, ast.Call) and isinstance(nd.func, ast.Name) and nd.func.id == name:
            n += 1
    return n


def export_scan(app_py, outname):
    p = os.path.join(BOX, outname)
    if os.path.exists(p):
        os.remove(p)
    r = subprocess.run([sys.executable, os.path.join(TOOLS, '_c885_export_gate_scan.py')], capture_output=True, encoding='utf-8', errors='replace',
                       env=dict(os.environ, C885_APP=app_py, C885_SCAN_OUT=p))
    if r.returncode not in (0, 1) or not os.path.exists(p):
        raise SystemExit('枚舉器跑不起來 rc=%s %s' % (r.returncode, (r.stderr or '')[-400:]))
    d = json.load(io.open(p, encoding='utf-8'))
    d['_rc'] = r.returncode
    return d


def export_probe(root, call, q, red_route):
    """15-6a-1:母體 = C-885 枚舉器(指到沙盒 app.py)當場算;逐支 viewer / manager / admin 各打一次。
    參數不寫死:路徑參數填資料庫撈到的真值;viewer 拿 400 時依函式本體 request.args.get 的鍵名補合法值再打一次。"""
    app_py = os.path.join(root, 'flask_backend', 'app.py')
    scan = export_scan(app_py, 'b07_scan_%s.json' % ('red' if red_route else 'main'))
    rows = scan['rows']
    R = {'母體支數': len(rows), '沒閘的支數': [r['route'] for r in rows if not r['guards']], '枚舉器 rc': scan['_rc'],
         '母體': [(r['route'], r.get('methods'), r['guards']) for r in rows], '紅向拿掉閘的那一支': red_route}
    if red_route:
        return R
    src = io.open(app_py, encoding='utf-8').read().replace('\r\n', '\n')
    RT = {r['path']: r for r in HT.routes(src)}
    L = src.split('\n')
    hid = q('SELECT MIN(id) i FROM ob_header')[0]['i']
    tout = os.path.join(root, 'flask_backend', 'test_output')
    os.makedirs(tout, exist_ok=True)
    probe = os.path.join(tout, '_b07_duizhaozu.txt')
    io.open(probe, 'wb').write(b'b07 probe\n')
    # 合法參數值:unit 取產品自己的 db.ALLOCATION_UNITS;month 取 C-902 已證過回 200 的那一個(15-6a-1 ③「用合法參數」)
    import database as db
    legal = {'unit': list(getattr(db, 'ALLOCATION_UNITS', None) or [])[:3], 'month': ['2026-06']}
    per = []
    for r in rows:
        route = r['route']
        meth = (r.get('methods') or ['GET'])[0]
        url = re.sub(r'<int:\w+>', str(hid), route).replace('<path:filename>', os.path.basename(probe))
        info = RT.get(route)
        keys = sorted(set(re.findall(r"request\.args\.get\(\s*'(\w+)'", '\n'.join(L[info['start']:info['end']])))) if info else []
        qs = '&'.join('%s=%s' % (k, legal[k][0]) for k in keys if legal.get(k))
        res = {}
        for role in ('viewer', 'manager', 'admin'):
            st, j = call(role, meth.lower(), url + (('?' + qs) if qs and meth == 'GET' else ''), {} if meth == 'POST' else None, log=False)
            res[role] = [st, (j.get('error') or '')[:50] if isinstance(j, dict) else '']
        per.append({'route': route, 'method': meth, '帶的參數': qs, '函式本體讀的 query 鍵': keys, '結果': res})
    os.remove(probe)
    R['③④ 逐支'] = per
    return R


def fin(out, a, live_sha0):
    out['真庫 sha256 不變'] = sha(LIVE) == live_sha0
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % a.out)
    return 0


_OUT = {}

if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as _ex:
        import traceback
        if _OUT.get('out') is not None:
            _OUT['out']['程式錯(這一趟沒跑完)'] = traceback.format_exc()[-1500:]
            io.open(_OUT['path'] + '.crash.json', 'w', encoding='utf-8').write(json.dumps(_OUT['out'], ensure_ascii=False, indent=1, default=str))
            print('沒跑完,已落半份 %s.crash.json' % _OUT['path'])
        raise
