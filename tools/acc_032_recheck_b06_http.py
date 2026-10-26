# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 6 批:HTTP 那一層的量測(Flask test_client,不開瀏覽器、不起服務)。

一趟做完(全部在沙盒:HEAD 的 git archive 樹複本 + station.db 線上複本(sqlite backup API)+ 沙盒內自建帳號):
  8-4-19(第 76 條)Q3~Q7:三個 header 分派給 editor;H1 鎖住(= 現在是鎖定版)、H2 / H3 鎖過又解鎖(= 曾經鎖過);
           四個角色 × 五案(a 假 id / a′ H1 上不存在的 stage / b / c / c)、對照組 GET、活路 DELETE、四張表前後快照
  8-4-20(第 77 條)㈡㈢ / S6~S8:四個角色 POST /api/model/999999/add_art + GET /api/models + 整庫前後快照;另存那一支四個角色
  8-4-21(第 78 條)T7~T9 / G-212:鎖定 / 解鎖兩支(假 id)四個角色、對照組 GET、四張表快照;manager 解鎖不存在的 header
  8-4-22(第 80 條)U7~U9 / 【五】②:舊路刪版(假 id)四個角色、對照組、四張表快照;真打那條路由的碼(取自 8-4-19)
  9-4(第 79 條)7-2 / 7-3 / 7-4 / 7-5 / 7-7 / 7-8(7-1 / 7-6 要真畫面,在 probe)
  9-4-a(第 82 條)① model_review_precheck 逐型(沙盒複本上清格)
  11-d(第 85 條)①~⑥:列表 API 的 EOLR vs ob_header.eolr;backfill_ie_version 在沙盒跑一次再量、清空再比

紅向:--patch R1|R2|R3|R4|R5|N2(8-4-19【六】)⇒ 樹複本另拷一份、只改那一處(assert 真的改到),只重跑 8-4-19 那一段。

用法:python tools/acc_032_recheck_b06_http.py --out <json> [--patch R1|...|N2]
5140 本體、產品樹、DC 的 3_過程 一律不寫;收尾回頭實查真庫 sha256 沒變。
"""
import argparse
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
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
LIVE = r'D:\smartpn-station\station.db'
PW = 'b06-http-2026'
USERS = {'admin': ('b06_admin', 'admin'), 'manager': ('b06_manager', 'manager'),
         'editor': ('b06_editor', 'data_entry'), 'viewer': ('b06_viewer', 'read_only'),
         'editor2': ('b06_editor2', 'data_entry')}
ROLES = ('editor', 'manager', 'admin', 'viewer')
EOLR = 120
FAKE = 999999

_BLK5 = ("        if ie_stage_ever_approved(stage_id, header_id, conn=conn):\n"
         "            return {'ok': False, 'code': 409, 'ever_approved': True,\n"
         "                    'error': '「%s」已經鎖定過，不能刪除（解鎖之後也一樣）'\n"
         "                             % (srow['stage_name'] or stage_id)}\n")
_LAST1 = ("            return {'ok': False, 'code': 409,\n"
          "                    'error': '至少需保留一個版本，不能刪除', 'last_one': True}\n")
# (檔, 原句, 改成) —— 8-4-19【六】R1~R5 + 陰性二,逐字照那一行
PATCH = {
    'R1': ('flask_backend/app.py',
           "    res = db.delete_ie_stage(stage_id, header_id, u.get('username') if u else '')\n"
           "    return jsonify(res), (200 if res.get('ok') else int(res.get('code', 400)))\n",
           "    return jsonify(db.delete_ie_stage(stage_id, header_id, u.get('username') if u else ''))\n"),
    'R2': ('flask_backend/database.py', _BLK5, ''),
    'R3': ('flask_backend/database.py',
           "        r = c.execute('SELECT 1 FROM lock_history WHERE header_id=? AND stage_id=? LIMIT 1',\n",
           "        r = c.execute('SELECT 1 FROM ie_stage WHERE header_id=? AND id=? AND is_approved=1 LIMIT 1',\n"),
    'R4': ('flask_backend/database.py', None, None),          # 兩處一起改(拿掉 + 插到 last_one 之後),見 red_tree
    'R5': ('flask_backend/app.py',
           "    #   ★★業務規則那一層(通過過的版本 ⇒ 409)★在 db.delete_ie_stage() 裡,★本刀 0 位元。\n"
           "    err = _require_stage_deleter()\n    if err: return err\n",
           "    #   ★★業務規則那一層(通過過的版本 ⇒ 409)★在 db.delete_ie_stage() 裡,★本刀 0 位元。\n"),
    'N2': ('flask_backend/database.py', '    """版本控制 Step 3: 刪除版本（含保護）。\n', '    """版本控制 Step 3: 刪除版本（含保護）!\n'),
}


def head():
    return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def tree():
    t = os.path.join(BOX, 'b06_tree_' + head())
    if not os.path.isfile(os.path.join(t, 'flask_backend', 'app.py')):
        tar = os.path.join(BOX, 'b06_tree.tar')
        r = subprocess.run(['git', 'archive', '--format=tar', '-o', tar, 'HEAD'], cwd=ROOT)
        if r.returncode != 0:
            raise SystemExit('git archive 失敗')
        os.makedirs(t, exist_ok=True)
        with tarfile.open(tar) as tf:
            tf.extractall(t)
        os.remove(tar)
    return t


def red_tree(case):
    base = tree()
    n = 1
    while os.path.exists(os.path.join(BOX, 'b06_red_%s_%d' % (case, n))):      # 舊的不刪(雲端同步占著),另開一份
        n += 1
    t = os.path.join(BOX, 'b06_red_%s_%d' % (case, n))
    shutil.copytree(base, t)
    rel, a, b = PATCH[case]
    p = os.path.join(t, rel)
    src = io.open(p, encoding='utf-8', newline='').read()
    nl = (lambda s: s.replace('\n', '\r\n')) if '\r\n' in src else (lambda s: s)       # 跟著檔的換行(git archive 樹是 CRLF)
    a, b = (nl(a) if a else a), (nl(b) if b is not None else b)
    if case == 'R4':
        b5, l1 = nl(_BLK5), nl(_LAST1)
        assert src.count(b5) == 1 and src.count(l1) == 1, 'R4:原句命中數不對'
        new = src.replace(b5, '').replace(l1, l1 + b5)
    else:
        k = src.count(a)
        assert k == 1, '%s:原句在 %s 命中 %d 處(要恰好 1)' % (case, rel, k)
        new = src.replace(a, b)
    assert new != src
    io.open(p, 'w', encoding='utf-8', newline='').write(new)
    assert sha(p) != sha(os.path.join(base, rel)), '破壞沒下成功'
    return t, sha(os.path.join(base, rel)), sha(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--patch')
    a = ap.parse_args()
    live_sha0 = sha(LIVE)
    red = None
    if a.patch:
        root, s0_, s1_ = red_tree(a.patch)
        red = {'case': a.patch, 'file': PATCH[a.patch][0], 'sha 改前': s0_, 'sha 改後': s1_, '破壞真的下成功': s0_ != s1_}
    else:
        root = tree()
    tag = a.patch or 'main'
    sbx = os.path.join(BOX, 'b06_http_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(sbx + ext):
            os.remove(sbx + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(sbx)
    s0.backup(d0)
    d0.close()
    s0.close()
    os.environ.update({'ATLAS_DB': sbx, 'SKIP_SCHEMA_GUARD': '1', 'ATLAS_ALLOW_FAULT_INJECT': '1',
                       'ATLAS_BACKUP_DIR': os.path.join(BOX, 'b06_http_bk'), 'ATLAS_BACKUP_SHARE': os.path.join(BOX, 'b06_http_share')})
    for d in ('b06_http_bk', 'b06_http_share'):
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
    from app import app
    app.config['TESTING'] = True
    out = {'head': head(), 'tree': root, 'patch': a.patch, 'red': red, 'sandbox': sbx, 'steps': []}

    def q(sql, *args):
        cc = sqlite3.connect(sbx)
        cc.row_factory = sqlite3.Row
        try:
            return [dict(x) for x in cc.execute(sql, args)]
        finally:
            cc.close()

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
        """逐表:列數 + 全表內容 sha256(逐列逐格)。"""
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

    def call(role, method, url, body=None, log=True):
        fn = getattr(cli[role], method.lower())
        rr = fn(url, json=body) if body is not None else fn(url)
        try:
            j = rr.get_json()
        except Exception:
            j = None
        if log:
            out['steps'].append({'who': role, 'call': '%s %s' % (method.upper(), url), 'body': body, 'http': rr.status_code,
                                 'resp': (json.dumps(j, ensure_ascii=False)[:300] if j is not None else rr.get_data(as_text=True)[:200])})
        return rr.status_code, (j if isinstance(j, dict) else {'_raw': j, '_text': rr.get_data(as_text=True)[:400]})

    T4 = ['ie_stage', 'ie_process', 'ie_process_group', 'lock_history']

    # ═════════════════ 8-4-19(第 76 條)═════════════════
    # 三個 header:有 ie_stage、有 Model 與 ART(才分派得了);model_key 空的在沙盒補(同第 4 / 5 批)
    hs = q("SELECT s.header_id AS hid, MIN(s.id) AS sid, (SELECT MIN(a.model_id) FROM ob_articles a WHERE a.header_id=s.header_id"
           " AND a.model_id IS NOT NULL AND TRIM(COALESCE(a.art,''))<>'') AS mid FROM ie_stage s GROUP BY s.header_id"
           " HAVING mid IS NOT NULL ORDER BY s.header_id")
    for h in hs[:6]:
        xq("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B06_M%d' % h['mid'], h['mid'])
    assert len(hs) >= 3, '母體不成立:有 ie_stage 又有 Model+ART 的 header 只有 %d 個' % len(hs)
    H = hs[:3]
    S = {}
    S['分派'] = [call('manager', 'post', '/api/ie/%d/assign' % h['hid'], {'user_id': uid['editor']}) for h in H]
    S['editor 被分派的 header'] = sorted(set(db.get_assigned_header_ids(uid['editor'])) & {h['hid'] for h in H})
    S['鎖 H1'] = call('manager', 'post', '/api/ie/stages/%d/%d/approve' % (H[0]['hid'], H[0]['sid']), {})
    for h in H[1:]:
        S['鎖 H%d' % (H.index(h) + 1)] = call('manager', 'post', '/api/ie/stages/%d/%d/approve' % (h['hid'], h['sid']), {})
        S['解鎖 H%d' % (H.index(h) + 1)] = call('manager', 'post', '/api/ie/stages/%d/unlock' % h['hid'], {})
    S['母體'] = [{'H': i + 1, 'header_id': h['hid'], 'stage_id': h['sid'], 'model_id': h['mid'],
                 'is_approved': q('SELECT is_approved FROM ie_stage WHERE id=?', h['sid'])[0]['is_approved'],
                 '同 header 版本數': q('SELECT COUNT(*) n FROM ie_stage WHERE header_id=?', h['hid'])[0]['n'],
                 'lock_history 列數': q('SELECT COUNT(*) n FROM lock_history WHERE header_id=? AND stage_id=?', h['hid'], h['sid'])[0]['n']}
                for i, h in enumerate(H)]
    cases = [('a 假 id', FAKE, FAKE), ("a′ H1 上不存在的 stage", H[0]['hid'], FAKE), ('b 鎖定版 H1', H[0]['hid'], H[0]['sid']),
             ('c 曾鎖過 H2', H[1]['hid'], H[1]['sid']), ('c 曾鎖過 H3', H[2]['hid'], H[2]['sid'])]
    t0 = snap(T4)
    all0 = snap()
    Q = {}
    for role in ROLES:
        for nm, hh, ss in cases:
            st, j = call(role, 'post', '/api/ie/stages/%d/%d/delete' % (hh, ss), {})
            Q['%s|%s' % (role, nm)] = {'http': st, 'ok': j.get('ok'), 'code': j.get('code'), 'error': j.get('error'),
                                       'ever_approved': j.get('ever_approved'), 'locked': j.get('locked'), 'last_one': j.get('last_one')}
    S['Q3 Q4 逐格'] = Q
    S['Q5 對照組 GET /api/ie/stages/H1'] = {role: call(role, 'get', '/api/ie/stages/%d' % H[0]['hid'])[0] for role in ROLES}
    S['Q6 活路 DELETE /api/model/999999/ie_stages/999999'] = {
        role: (lambda r: {'http': r[0], 'error': r[1].get('error')})(call(role, 'delete', '/api/model/%d/ie_stages/%d' % (FAKE, FAKE))) for role in ROLES}
    S['Q7 四張表前後'] = {'前': t0, '後': snap(T4), '異動': snapdiff(t0, snap(T4))}
    S['Q7 整庫異動的表'] = snapdiff(all0, snap())
    out['8-4-19'] = S
    if a.patch:          # 紅向只重跑 8-4-19
        out['真庫 sha256 不變'] = sha(LIVE) == live_sha0
        io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
        print('落檔 %s' % a.out)
        return 0

    # ═════════════════ 8-4-21 / 8-4-22(第 78 / 80 條)層二 ═════════════════
    T4b = ['ie_stage', 'lock_history', 'model_ie_stage', 'ie_review']
    t1 = snap(T4b)
    L = {}
    for role in ROLES:
        L['%s|approve(假 id)' % role] = (lambda r: {'http': r[0], 'error': r[1].get('error')})(
            call(role, 'post', '/api/ie/stages/%d/%d/approve' % (FAKE, FAKE), {}))
        L['%s|unlock(假 id)' % role] = (lambda r: {'http': r[0], 'error': r[1].get('error'), 'ok': r[1].get('ok')})(
            call(role, 'post', '/api/ie/stages/%d/unlock' % FAKE, {}))
        L['%s|舊路 delete(假 id)' % role] = (lambda r: {'http': r[0], 'error': r[1].get('error')})(
            call(role, 'post', '/api/ie/stages/%d/%d/delete' % (FAKE, FAKE), {}))
        L['%s|對照組 GET /api/ie/stages/HA' % role] = call(role, 'get', '/api/ie/stages/%d' % H[1]['hid'])[0]
    L['四張表前後'] = {'前': t1, '後': snap(T4b), '異動': snapdiff(t1, snap(T4b))}
    # G-212:unlock_stage 對不存在的 header ⇒ 命中 0 列 而 仍回 200(manager = 唯一過得了閘的角色)
    cc = sqlite3.connect(sbx)
    ch0 = cc.total_changes
    cc.close()
    L['G-212 unlock 不存在 header(manager)'] = {'http': L['manager|unlock(假 id)']['http'], 'ok': L['manager|unlock(假 id)']['ok'],
                                               'ie_stage 該 header 列數': q('SELECT COUNT(*) n FROM ie_stage WHERE header_id=?', FAKE)[0]['n']}
    out['8-4-21/22 層二'] = L

    # ═════════════════ 8-4-20(第 77 條)═════════════════
    G = {}
    all1 = snap()
    for role in ROLES:
        G['%s|POST add_art 999999' % role] = (lambda r: {'http': r[0], 'error': r[1].get('error'), 'ok': r[1].get('ok')})(
            call(role, 'post', '/api/model/%d/add_art' % FAKE, {'art': 'B06ART'}))
        G['%s|GET /api/models' % role] = call(role, 'get', '/api/models')[0]
    G['整庫前後異動的表'] = snapdiff(all1, snap())
    # S6 / S7 / S8:另存那一支;Model 先分派給 editor(否則 editor 被分派閘擋)
    mdl = q("SELECT m.id AS mid, (SELECT MIN(s.id) FROM model_ie_stage s WHERE s.model_id=m.id) AS sid FROM model m"
            " WHERE EXISTS(SELECT 1 FROM model_ie_stage s WHERE s.model_id=m.id)"
            " AND EXISTS(SELECT 1 FROM ob_articles a WHERE a.model_id=m.id AND a.header_id IS NOT NULL AND TRIM(COALESCE(a.art,''))<>'')"
            " AND EXISTS(SELECT 1 FROM model_ie_process p WHERE p.model_id=m.id) ORDER BY m.id")
    for m in mdl[:8]:
        xq("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B06_M%d' % m['mid'], m['mid'])
    MX = mdl[0]
    G['S 分派'] = call('manager', 'post', '/api/model/%d/assign' % MX['mid'], {'user_id': uid['editor']})
    ie0 = snap(['ie_stage'])
    for role in ROLES:
        G['%s|S6 POST ie_stages' % role] = (lambda r: {'http': r[0], 'error': r[1].get('error'), 'ok': r[1].get('ok')})(
            call(role, 'post', '/api/model/%d/ie_stages' % MX['mid'], {'stage_name': 'B06另存', 'source_stage_id': MX['sid']}))
        G['%s|S7 GET ie_stages' % role] = call(role, 'get', '/api/model/%d/ie_stages' % MX['mid'])[0]
    G['S8 ie_stage 前後'] = {'前': ie0, '後': snap(['ie_stage']), '異動': snapdiff(ie0, snap(['ie_stage']))}
    G['S model'] = MX
    out['8-4-20'] = G

    # ═════════════════ 9-4(第 79 條)7-2 / 7-3 / 7-4 / 7-5 / 7-7 / 7-8 ═════════════════
    E = {}
    # 要有針車段填了正常時間的列(站複本:第 1、2 顆 Model 的非裁斷段正常時間都空,2026-10-25 實得)
    nt = {r['model_id'] for r in q("SELECT DISTINCT model_id FROM model_ie_process WHERE segment='stitching' AND normal_time IS NOT NULL")}
    M2 = next(m for m in mdl[1:] if m['mid'] in nt)
    xq("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B06_M%d' % M2['mid'], M2['mid'])
    E['受測 Model'] = M2
    call('manager', 'post', '/api/model/%d/assign' % M2['mid'], {'user_id': uid['editor']})
    E['editor2 分派(同一顆)'] = call('manager', 'post', '/api/model/%d/assign' % M2['mid'], {'user_id': uid['editor2']})
    E['兩個 editor 都被分派'] = {k: bool(db.user_is_assigned_model(M2['mid'], uid[k])) for k in ('editor', 'editor2')}
    def rows_of(jj, seg_):
        rs = []
        for zz in (jj.get('zones') or []):
            for r in zz.get('rows') or []:
                r = dict(r)
                r.setdefault('zone', zz.get('zone'))
                r['segment'] = seg_
                rs.append(r)
        return rs

    rows, st, seg = [], None, None
    for seg in ('stitching', 'assembly'):
        st, j = call('editor', 'get', '/api/model/%d/ie?eolr=%d&segment=%s' % (M2['mid'], EOLR, seg), log=False)
        rows = [r for r in rows_of(j, seg) if r.get('normal_time') not in (None, '') and r.get('zone') not in ('水蜘蛛',)
                and r.get('seq') is not None]
        if rows:
            break
    E['取數'] = {'http': st, 'segment': seg, '可用列數': len(rows), 'stage_id': j.get('stage_id')}
    if rows:
        r0 = rows[0]
        key = {'eolr': EOLR, 'segment': seg, 'zone': r0['zone'], 'seq': r0['seq']}
        E['受測那一道'] = dict(key, normal_time=r0.get('normal_time'), row_version=r0.get('row_version'))

        def dbrow():
            rr = q('SELECT normal_time, updated_by, updated_at FROM model_ie_process WHERE model_id=? AND segment=? AND zone=? AND seq=?',
                   M2['mid'], key['segment'], key['zone'], key['seq'])
            return rr
        # 7-3 負數 / 文字 / 全形數字 / 超長字串
        bad = {}
        for nm, v in (('負數', -5), ('文字', 'abc'), ('全形數字', '１２'), ('超長字串', '9' * 5000)):
            p0 = snap(['model_ie_process'])
            stt, jj = call('editor', 'put', '/api/model/%d/ie_row' % M2['mid'], dict(key, normal_time=v))
            bad[nm] = {'http': stt, 'ok': jj.get('ok'), 'error': (jj.get('error') or jj.get('_text') or '')[:200],
                       '像堆疊': bool(re.search(r'Traceback|File "|line \d+|Error:', str(jj.get('error') or jj.get('_text') or ''))),
                       'model_ie_process 異動': snapdiff(p0, snap(['model_ie_process']))}
        E['7-3'] = bad
        # 7-4 兩個 editor 同改同一列(base_row_version 樂觀鎖)
        st1, j1 = call('editor', 'get', '/api/model/%d/ie?eolr=%d&segment=%s' % (M2['mid'], EOLR, key['segment']), log=False)
        rv = next((r.get('row_version') for r in rows_of(j1, seg) if r.get('zone') == key['zone'] and r.get('seq') == key['seq']), None)
        nv0 = r0.get('normal_time')
        a1 = call('editor', 'put', '/api/model/%d/ie_row' % M2['mid'], dict(key, normal_time=float(nv0) + 1, base_row_version=rv))
        after1 = dbrow()
        a2 = call('editor2', 'put', '/api/model/%d/ie_row' % M2['mid'], dict(key, normal_time=float(nv0) + 2, base_row_version=rv))
        after2 = dbrow()
        E['7-4'] = {'base_row_version': rv, 'editor 第一發': {'http': a1[0], 'ok': a1[1].get('ok')},
                    'editor2 第二發(同一個 base)': {'http': a2[0], 'ok': a2[1].get('ok'), 'conflict': a2[1].get('conflict'), 'error': a2[1].get('error')},
                    '第一發後 DB': after1, '第二發後 DB': after2}
        # 7-7 連點兩次存檔(同一包打兩次)⇒ 只寫一次、DB 不得兩筆
        cnt0 = q('SELECT COUNT(*) n FROM model_ie_process WHERE model_id=?', M2['mid'])[0]['n']
        log0 = q('SELECT COUNT(*) n FROM ie_edit_log')[0]['n'] if 'ie_edit_log' in tables() else None
        b1 = call('editor', 'put', '/api/model/%d/ie_row' % M2['mid'], dict(key, normal_time=float(nv0) + 3))
        b2 = call('editor', 'put', '/api/model/%d/ie_row' % M2['mid'], dict(key, normal_time=float(nv0) + 3))
        E['7-7'] = {'兩發': [b1[0], b2[0]], 'model_ie_process 列數 前 / 後': [cnt0, q('SELECT COUNT(*) n FROM model_ie_process WHERE model_id=?', M2['mid'])[0]['n']],
                    '同一道的列數': len(dbrow()), 'ie_edit_log 前 / 後': [log0, q('SELECT COUNT(*) n FROM ie_edit_log')[0]['n'] if log0 is not None else None]}
        # 7-5 存檔中途斷線(fault_at=N,整批存檔)⇒ DB 0 列變動
        rows2 = [dict(eolr=EOLR, segment=key['segment'], zone=r['zone'], seq=r['seq'], normal_time=float(r['normal_time']) + 7)
                 for r in rows[:3]]
        p5 = snap()
        f = call('editor', 'post', '/api/model/%d/ie_rows' % M2['mid'], {'eolr': EOLR, 'segment': key['segment'], 'rows': rows2, 'fault_at': 2})
        E['7-5'] = {'http': f[0], 'ok': f[1].get('ok'), 'error': (f[1].get('error') or '')[:200], '整庫異動的表': snapdiff(p5, snap()),
                    '列數': len(rows2)}
        # 7-2 必填未填就送審 ⇒ 擋下並指名哪一格(沙盒清掉那一道的正常時間)
        xq('UPDATE model_ie_process SET normal_time=NULL WHERE model_id=? AND segment=? AND zone=? AND seq=?',
           M2['mid'], key['segment'], key['zone'], key['seq'])
        s2 = call('editor', 'post', '/api/model/%d/review/submit' % M2['mid'], {'stage_id': M2['sid'], 'eolr': EOLR})
        E['7-2'] = {'http': s2[0], 'ok': s2[1].get('ok'), 'error': (s2[1].get('error') or '')[:300], 'missing': s2[1].get('missing'),
                    'pending 建出': bool(q("SELECT 1 FROM ie_review WHERE model_stage_id=? AND status='pending'", M2['sid'])),
                    '清掉的那一格': '%s/%s/第 %s 道 正常時間' % (key['segment'], key['zone'], key['seq'])}
        xq('UPDATE model_ie_process SET normal_time=? WHERE model_id=? AND segment=? AND zone=? AND seq=?',
           float(nv0) + 3, M2['mid'], key['segment'], key['zone'], key['seq'])
        # 7-8 版本在另一 session 被鎖定(送審 → 通過)而 editor 還開著 ⇒ 409、DB 值沒變
        sb = call('editor', 'post', '/api/model/%d/review/submit' % M2['mid'], {'stage_id': M2['sid'], 'eolr': EOLR})
        rid = q("SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", M2['sid'])
        ap_ = None
        if rid:
            ap_ = call('manager', 'post', '/api/ie/review/%d/approve' % rid[0]['id'], {})
            if ap_[1].get('need_lock_confirm') or ap_[1].get('need_confirm'):
                ap_ = call('manager', 'post', '/api/ie/review/%d/approve' % rid[0]['id'], {'confirm': True, 'confirm_other': True})
        locked = bool(q('SELECT 1 FROM model_ie_stage_approved WHERE model_id=? AND stage_id=?', M2['mid'], M2['sid']))
        d0_ = dbrow()
        w = call('editor', 'put', '/api/model/%d/ie_row' % M2['mid'], dict(key, normal_time=float(nv0) + 9, stage_id=M2['sid']))
        E['7-8'] = {'送審': sb[0], '通過': (ap_ or [None])[0], '通過帳有那一列(= 鎖定)': locked,
                    'editor 存檔': {'http': w[0], 'ok': w[1].get('ok'), 'error': (w[1].get('error') or '')[:200]},
                    'DB 前': d0_, 'DB 後': dbrow()}
        # 7-1 標時填 0 ⇒ 生產目標顯示「—」,不除以 0、不填 0(API 那一層;畫面在 probe)
        z = call('editor', 'get', '/api/model/%d/ie?eolr=%d&segment=stitching' % (M2['mid'], EOLR), log=False)
        E['7-1 API 一列的欄名'] = sorted({k for r in rows_of(z[1], 'stitching')[:1] for k in r.keys()})
    out['9-4'] = E

    # ═════════════════ 9-4-a(第 82 條)① model_review_precheck 逐型 ═════════════════
    P = {}
    cand = q("SELECT model_id FROM model_ie_process WHERE zone='裁斷機' AND model_id IN (SELECT model_id FROM model_ie_process"
             " WHERE normal_time IS NOT NULL AND segment<>'cutting') GROUP BY model_id ORDER BY model_id")
    # 站複本沒有任何一顆 Model 的基線 precheck 是 0 缺(很多道本來就沒填完)⇒ 改成比【清掉那一格之後多出來的缺】
    PRE_M = cand[0]['model_id'] if cand else None
    P['母體:有裁斷機列又有非裁斷段正常時間的 Model'] = PRE_M
    if PRE_M:
        sid = db._model_active_stage(db.get_conn(), PRE_M, None)
        P['stage_id'] = sid
        base = db.model_review_precheck(PRE_M)[0]
        P['基線缺幾格'] = len(base)
        bkey = {(m['segment'], m['zone'], m['seq'], tuple(m['fields'])) for m in base}

        def one(where, sets):
            bk = q('SELECT * FROM model_ie_process WHERE model_id=? AND stage_id=? AND %s' % where, PRE_M, sid)
            # 基線就缺的那一道不算(清掉它看不出差別)
            bk = [r for r in bk if (r['segment'], r['zone'], r['seq']) not in {(k[0], k[1], k[2]) for k in bkey}]
            if not bk:
                return {'母體': 0}
            r = bk[0]
            xq('UPDATE model_ie_process SET %s WHERE id=?' % sets, r['id'])
            m, w_ = db.model_review_precheck(PRE_M)
            cols_ = re.findall(r'(\w+)\s*=', sets)
            xq('UPDATE model_ie_process SET %s WHERE id=?' % ', '.join('%s=?' % k for k in cols_), *[r[k] for k in cols_], r['id'])
            back = db.model_review_precheck(PRE_M)[0]
            new = [x for x in m if (x['segment'], x['zone'], x['seq'], tuple(x['fields'])) not in bkey]
            return {'列': {'zone': r['zone'], 'seq': r['seq'], 'segment': r['segment']}, '擋': bool(new), 'missing(多出來的)': new[:2],
                    'warnings': w_, '還原後回到基線': len(back) == len(base), '原值': {k: r[k] for k in cols_}}
        for k, lab in (('layers_per_cut', '層數'), ('qty_per_pair', '片數'), ('cut_per_hour', '標準刀數'), ('interlock_cut', '連刀')):
            P['B 裁斷機 抽掉 %s(%s)' % (lab, k)] = one("zone='裁斷機'", '%s=NULL' % k)
        P['其餘結構 抽掉 正常時間'] = one("zone NOT IN ('裁斷機','裁斷手工','水蜘蛛') AND normal_time IS NOT NULL AND segment<>'cutting'", 'normal_time=NULL')
        # 站複本 0 列水蜘蛛 ⇒ 沙盒在同一版的針車段補一列全空的水蜘蛛(只有鍵)
        nseq = q("SELECT COALESCE(MAX(seq),0)+1 n FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='stitching' AND zone='水蜘蛛'", PRE_M, sid)[0]['n']
        xq("INSERT INTO model_ie_process (model_id, eolr, segment, zone, seq, stage_id) VALUES (?,0,'stitching','水蜘蛛',?,?)", PRE_M, nseq, sid)
        m_ws, _ = db.model_review_precheck(PRE_M)
        new_ws = [x for x in m_ws if (x['segment'], x['zone'], x['seq'], tuple(x['fields'])) not in bkey]
        P['水蜘蛛 整列全空'] = {'沙盒補的列': {'zone': '水蜘蛛', 'seq': nseq}, '擋': bool(new_ws), 'missing(多出來的)': new_ws[:2],
                           '補進去的列真的在': True}
        xq("DELETE FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='stitching' AND zone='水蜘蛛' AND seq=?", PRE_M, sid, nseq)
        for k, lab in (('process_name', '名稱欄'), ('actual_operators', '實際人數'), ('part_name', '部件名稱'), ('machine', '機器'),
                       ('remark', '備註'), ('post_marking_std', 'post')):
            # 先找有值的列(清空才有意義);整版沒有任何一列有值 ⇒ 改用針車段第一列(本來就空 = 已是清空狀態,據實記)
            r1 = one("zone NOT IN ('水蜘蛛') AND %s IS NOT NULL AND TRIM(CAST(%s AS TEXT))<>''" % (k, k), '%s=NULL' % k)
            if r1.get('母體') == 0:
                r1 = one("zone NOT IN ('水蜘蛛') AND segment='stitching'", '%s=NULL' % k)
                r1['註'] = '整版沒有一列這一欄有值,用本來就空的列(= 清空狀態)'
            P['非必填 清空 %s(%s)' % (lab, k)] = r1
    out['9-4-a'] = P

    # ═════════════════ 11-d(第 85 條)═════════════════
    D = {}
    st, j = call('manager', 'get', '/api/ie/list_all', log=False)
    recs = j.get('records') or []
    hdr = {r['id']: r for r in q('SELECT id, eolr, model_name FROM ob_header')}
    D['列表 API 筆數'] = len(recs)
    D['列表欄名'] = sorted(recs[0].keys()) if recs else []
    D['① EOLR != ob_header.eolr 的列'] = [(r.get('id'), r.get('eolr'), hdr.get(r.get('id'), {}).get('eolr')) for r in recs
                                          if r.get('id') in hdr and r.get('eolr') != hdr[r['id']]['eolr']][:10]
    D['① 有 header 可比的列'] = sum(1 for r in recs if r.get('id') in hdr)
    D['① 鞋名內「(N Prs」與 eolr 欄矛盾的 header'] = [h for h, r in hdr.items()
                                                    if re.search(r'\((\d+)\s*Prs', r['model_name'] or '') and
                                                    int(re.search(r'\((\d+)\s*Prs', r['model_name']).group(1)) != (r['eolr'] or 0)][:20]
    D['ie_version 列數(站複本)'] = q('SELECT COUNT(*) n FROM ie_version')[0]['n']
    D['ob_header 含 Target Output'] = q("SELECT COUNT(*) n FROM ob_header WHERE model_name LIKE '%Target Output%'")[0]['n']
    D['header 47 / 140 在不在'] = [h for h in (47, 140) if h in hdr]
    # 沙盒跑一次 backfill(產品碼裡沒有任何呼叫點,見判定段)再量 ②③⑤⑥
    ob0 = snap(['ob_header'])
    cc = sqlite3.connect(sbx)
    cc.row_factory = sqlite3.Row
    bf = db.backfill_ie_version(cc)
    cc.commit()
    cc.close()
    D['backfill 回傳'] = bf
    D['② display_name 含 Target Output'] = q("SELECT COUNT(*) n FROM ie_version WHERE display_name LIKE '%Target Output%'")[0]['n']
    D['③ 同 display_name 多筆的組數'] = q('SELECT COUNT(*) n FROM (SELECT display_name FROM ie_version GROUP BY display_name HAVING COUNT(*)>1)')[0]['n']
    D['④ needs_review=1 的 header'] = [r['header_id'] for r in q('SELECT header_id FROM ie_version WHERE needs_review=1')]
    D['⑤ ob_header 前後異動'] = snapdiff(ob0, snap(['ob_header']))
    xq('DELETE FROM ie_version')
    D['⑥ 清空 ie_version 後 ob_header 異動'] = snapdiff(ob0, snap(['ob_header']))
    D['⑥ 清空後 ie_version 列數'] = q('SELECT COUNT(*) n FROM ie_version')[0]['n']
    out['11-d'] = D

    out['真庫 sha256 不變'] = sha(LIVE) == live_sha0
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % a.out)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except AssertionError as e:
        print('BAD(母體或前提不成立):%s' % e)
        sys.exit(3)
