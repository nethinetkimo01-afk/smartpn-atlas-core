# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 4 批:HTTP 那一層的量測(Flask test_client,不開瀏覽器、不起服務)。

一趟做完(全部在沙盒:HEAD 的 git archive 樹複本 + station.db 線上複本(sqlite backup API)+ 沙盒內自建帳號):
  造母體:站上通過帳 0 列、ie_review 0 列(2026-10-25 實得)⇒ 走產品自己的 API 造:
    M1:分派 → editor 送審 → manager 通過(=【通過版】A)→ editor 另存(=【沒通過過的版】B)
    M2:分派 → 送審 → 通過 → 反審核(=【曾通過】W)
    M1 的 header:header 路 /api/ie/review/submit(看鎖不鎖)→ 送得出去就 manager 通過(=盲區列)
  量:8-2-b W1~W4(碼)、8-2-b-2 K0~K8、K1a、8-3 兩條路、8-4-8-b-2 K1/K2/K5/K6/K7/K8、8-4-7c V8(舊名登不進去)

紅向(第 53 條 8-2-b-3 R01~R04):--patch R01|R02|R03|R04 ⇒ 樹複本另拷一份、只改那一處(assert 真的改到),同一趟量表重跑。

用法:python tools/acc_032_recheck_b04_http.py --out <json> [--patch Rxx]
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
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
LIVE = r'D:\smartpn-station\station.db'
PW = 'b04-http-2026'
USERS = {'admin': ('b04_admin', 'admin'), 'manager': ('b04_manager', 'manager'),
         'editor': ('b04_editor', 'data_entry'), 'viewer': ('b04_viewer', 'read_only')}
EOLR = 120

PATCH = {
    # (檔, 原句, 改成)  —— 規格 8-2-b-3 四案,逐字照那一行
    'R01': ('flask_backend/app.py', "            if s['approved_eolr']:\n                s['badge'], s['badge_date'] = 'approved',",
            "            if s.get('is_approved'):\n                s['badge'], s['badge_date'] = 'approved',"),
    'R02': ('flask_backend/app.py', "                    if _was is not None:\n                        s['badge'], s['badge_date'] = 'was_approved', _was",
            "                    if False:\n                        s['badge'], s['badge_date'] = 'was_approved', _was"),
    'R03': ('flask_backend/app.py', "                        s['badge'], s['badge_date'] = 'draft', None",
            "                        s['badge'], s['badge_date'] = 'approved', None"),
    'R04': ('flask_backend/app.py', "            s['can_delete'] = not db.model_stage_ever_approved(model_id, s['id'])\n",
            "            s['can_delete'] = not db.model_stage_ever_approved(model_id, s['id'])\n"
            "            if s.get('badge') == 'approved':\n"
            "                _rc = db.get_conn(); _rc.execute('UPDATE model_ie_stage SET is_approved=1 WHERE id=?', (s['id'],)); _rc.commit(); _rc.close()\n"),
}


def head():
    return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def tree():
    t = os.path.join(BOX, 'b04_tree_' + head())
    if not os.path.isfile(os.path.join(t, 'flask_backend', 'app.py')):
        tar = os.path.join(BOX, 'b04_tree.tar')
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
    while os.path.exists(os.path.join(BOX, 'b04_red_%s_%d' % (case, n))):      # 舊的不刪(唯讀檔刪不掉),另開一份
        n += 1
    t = os.path.join(BOX, 'b04_red_%s_%d' % (case, n))
    shutil.copytree(base, t)
    rel, a, b = PATCH[case]
    p = os.path.join(t, rel)
    src = io.open(p, encoding='utf-8', newline='').read()
    if '\r\n' in src:                       # app.py 是 CRLF:原句與改句的換行跟著檔
        a, b = a.replace('\n', '\r\n'), b.replace('\n', '\r\n')
    n = src.count(a)
    assert n == 1, '%s:原句在 %s 命中 %d 處(要恰好 1)' % (case, rel, n)
    new = src.replace(a, b)
    assert new != src
    io.open(p, 'w', encoding='utf-8', newline='').write(new)
    assert sha(p) != sha(os.path.join(base, rel))
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--patch')
    a = ap.parse_args()
    live_sha0 = sha(LIVE)
    root = red_tree(a.patch) if a.patch else tree()
    tag = a.patch or 'main'
    sbx = os.path.join(BOX, 'b04_http_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(sbx + ext):
            os.remove(sbx + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(sbx)
    s0.backup(d0)
    d0.close()
    s0.close()
    os.environ.update({'ATLAS_DB': sbx, 'SKIP_SCHEMA_GUARD': '1',
                       'ATLAS_BACKUP_DIR': os.path.join(BOX, 'b04_http_bk'), 'ATLAS_BACKUP_SHARE': os.path.join(BOX, 'b04_http_share')})
    os.environ.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    for d in ('b04_http_bk', 'b04_http_share'):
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
    uid = {}
    for role, (u, r) in USERS.items():
        x = db.create_user(u, u, r, PW)
        assert x.get('ok'), x
    from app import app
    app.config['TESTING'] = True
    out = {'head': head(), 'tree': root, 'patch': a.patch, 'sandbox': sbx, 'steps': [], 'm': {}}

    def q(sql, *args):
        cc = sqlite3.connect(sbx)
        cc.row_factory = sqlite3.Row
        try:
            return [dict(x) for x in cc.execute(sql, args)]
        finally:
            cc.close()

    for role, (u, r) in USERS.items():
        uid[role] = q('SELECT id FROM sys_users WHERE username=?', u)[0]['id']
    cli = {}
    for role, (u, r) in USERS.items():
        cl = app.test_client()
        rr = cl.post('/api/login', json={'username': u, 'password': PW})
        assert rr.status_code == 200 and (rr.get_json() or {}).get('ok'), (role, rr.status_code)
        cli[role] = cl

    def call(role, method, url, body=None):
        rr = getattr(cli[role], method)(url, json=body) if body is not None else getattr(cli[role], method)(url)
        try:
            j = rr.get_json()
        except Exception:
            j = None
        out['steps'].append({'who': role, 'call': '%s %s' % (method.upper(), url), 'body': body, 'http': rr.status_code,
                             'resp': (json.dumps(j, ensure_ascii=False)[:300] if j is not None else rr.get_data(as_text=True)[:200])})
        return rr.status_code, (j or {})

    # ── 候選 Model:有版本、有 header、有工序列 ──
    cands = q("SELECT m.id AS mid, (SELECT MIN(s.id) FROM model_ie_stage s WHERE s.model_id=m.id) AS sid,"
              " (SELECT MIN(a.header_id) FROM ob_articles a WHERE a.model_id=m.id) AS hid"
              " FROM model m WHERE EXISTS(SELECT 1 FROM model_ie_stage s WHERE s.model_id=m.id)"
              " AND EXISTS(SELECT 1 FROM ob_articles a WHERE a.model_id=m.id AND a.header_id IS NOT NULL"
              "            AND TRIM(COALESCE(a.art,''))<>'')"
              " ORDER BY m.id")
    # 指派前置條件(assign_block_for_model)要 model_key 非空;5140 複本 96 個 Model 的 model_key 全是 ''(2026-10-25 實得)
    # ⇒ 只在沙盒複本補前 6 個候選的 model_key(不是產品行為的一部分,據實記)
    cands = cands[:6]
    cc = sqlite3.connect(sbx)
    for cnd in cands:
        cc.execute("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", ('B04_M%d' % cnd['mid'], cnd['mid']))
    cc.commit()
    cc.close()
    out['沙盒補 model_key 的 Model'] = [cnd['mid'] for cnd in cands]
    out['候選 Model 數'] = len(cands)
    assert len(cands) >= 2, '母體不成立:有版本又有 header 的 Model 只有 %d 個' % len(cands)

    def approve_flow(mid, sid):
        st, j = call('manager', 'post', '/api/model/%d/assign' % mid, {'user_id': uid['editor']})
        st, j = call('editor', 'post', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': EOLR})
        rid = q("SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", sid)
        if not rid:
            return None, 'submit 沒建出 pending:%s %s' % (st, j)
        rid = rid[0]['id']
        st, j = call('manager', 'post', '/api/ie/review/%d/approve' % rid, {})
        if j.get('need_lock_confirm') or j.get('need_confirm'):
            st, j = call('manager', 'post', '/api/ie/review/%d/approve' % rid, {'confirm': True, 'confirm_other': True})
        ok = bool(q('SELECT 1 FROM model_ie_stage_approved WHERE model_id=? AND stage_id=?', mid, sid))
        return rid, ('通過帳有那一列' if ok else '通過帳沒有那一列:%s %s' % (st, j))

    picked = None
    for cnd in cands:
        rid1, why1 = approve_flow(cnd['mid'], cnd['sid'])
        if rid1 and why1 == '通過帳有那一列':
            picked = cnd
            break
        out.setdefault('造母體試過不成的', []).append({'mid': cnd['mid'], 'why': why1})
        if len(out['造母體試過不成的']) >= 6:
            break
    if not picked:
        io.open(a.out + '.fail.json', 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    assert picked, '母體不成立:6 個候選都通過不了(步驟見 %s.fail.json)' % a.out
    M1, A, H1 = picked['mid'], picked['sid'], picked['hid']
    appr = q('SELECT model_id, eolr, stage_id, approved_at FROM model_ie_stage_approved WHERE model_id=?', M1)
    A_AT = [x for x in appr if x['stage_id'] == A][0]['approved_at']
    st, j = call('editor', 'post', '/api/model/%d/ie_stages' % M1, {'stage_name': 'B04對照組草稿', 'source_stage_id': A})
    B = j.get('stage_id')
    assert st == 200 and B, '另存沒成:%s %s' % (st, j)
    out['m']['M1'] = {'model': M1, '通過版 A': A, 'A approved_at': A_AT, '另存 B': B, 'header': H1, '通過帳': appr}

    # M2:通過 → 反審核
    W = M2 = RW = None
    for cnd in cands:
        if cnd['mid'] == M1:
            continue
        rid2, why2 = approve_flow(cnd['mid'], cnd['sid'])
        if rid2 and why2 == '通過帳有那一列':
            M2, W, RW = cnd['mid'], cnd['sid'], rid2
            break
    assert M2, '母體不成立:找不到第二個通過得了的 Model'
    before_rows = q('SELECT * FROM ie_review ORDER BY id')
    st, j = call('manager', 'post', '/api/ie/review/%d/unapprove' % RW, {})
    after_rows = q('SELECT * FROM ie_review ORDER BY id')
    out['m']['M2'] = {'model': M2, '曾通過 W': W, 'review_id': RW, '反審核': {'http': st, 'resp': j},
                      '通過帳還有 W': bool(q('SELECT 1 FROM model_ie_stage_approved WHERE stage_id=?', W))}
    bmap = {r['id']: r for r in before_rows}
    changed = [r['id'] for r in after_rows if r['id'] in bmap and r != bmap[r['id']]]
    added = [r for r in after_rows if r['id'] not in bmap]
    keys = ['id', 'status', 'reviewed_by', 'reviewed_at', 'stage_name']
    out['m']['K6(8-4-8-b-2)'] = {'反審核前列數': len(before_rows), '反審核後列數': len(after_rows),
                                 '被改的列': changed, '多出來的列 status': [r['status'] for r in added],
                                 'W 那一列 前': {k: bmap.get(RW, {}).get(k) for k in keys},
                                 'W 那一列 後': {k: ([r for r in after_rows if r['id'] == RW] or [{}])[0].get(k) for k in keys}}

    # ── 8-3:Model 路(鎖著的 M1×EOLR,editor 送審新版 B)/ header 路(M1 的 header)──
    lock_rows = q('SELECT * FROM model_ie_stage_approved WHERE model_id=? AND eolr=?', M1, EOLR)
    st, j = call('editor', 'post', '/api/model/%d/review/submit' % M1, {'stage_id': B, 'eolr': EOLR})
    pend_b = q("SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending'", B)
    out['m']['8-3 Model 路'] = {'M1×%d 通過帳列數(鎖著)' % EOLR: len(lock_rows), 'http': st, 'resp': j, '送出去了(pending 列)': len(pend_b)}
    if pend_b:      # 送出去了就撤回,免得擋到 header 路那一道【同鞋型已有 pending】
        call('editor', 'post', '/api/model/%d/review/withdraw' % M1, {})
    st0, j0 = call('manager', 'post', '/api/ie/%d/assign' % H1, {'user_id': uid['editor']})
    pend0 = q("SELECT COUNT(*) n FROM ie_review WHERE header_id=? AND status='pending'", H1)[0]['n']
    st, j = call('editor', 'post', '/api/ie/review/submit', {'header_id': H1, 'stage_id': None})
    pend_h = q("SELECT id FROM ie_review WHERE header_id=? AND status='pending' AND model_stage_id IS NULL", H1)
    out['m']['8-3 header 路'] = {'送審前 pending': pend0, 'http': st, 'resp': j, '送出去了(model_stage_id 空的 pending)': len(pend_h)}
    blind_rid = None
    if pend_h:
        blind_rid = pend_h[0]['id']
        st, j = call('manager', 'post', '/api/ie/review/%d/approve' % blind_rid, {})
        if j.get('need_lock_confirm') or j.get('need_confirm'):
            call('manager', 'post', '/api/ie/review/%d/approve' % blind_rid, {'confirm': True, 'confirm_other': True})
    out['m']['盲區列'] = {'review_id': blind_rid,
                       'status': (q('SELECT status FROM ie_review WHERE id=?', blind_rid) or [{}])[0].get('status') if blind_rid else None}

    # ── 8-2-b-2 K0~K8 / K1a(徽章那一支)──
    def stages(mid, eolr=None, role='editor'):
        st, j = call(role, 'get', '/api/model/%d/ie_stages' % mid + ('?eolr=%d' % eolr if eolr is not None else ''))
        return {int(s['id']): s for s in (j.get('stages') or [])}
    s1 = stages(M1, EOLR)
    s1n = stages(M1)
    s2 = stages(M2, EOLR)
    K = {}
    K['K0'] = {'got': 'M1 %d 通過版 %d / 對照組 %d;M2 %d 曾通過 %d' % (M1, A, B, M2, W), 'ok': A in s1 and B in s1 and W in s2}
    K['K1'] = {'got': s1.get(A, {}).get('badge'), 'ok': s1.get(A, {}).get('badge') == 'approved'}
    K['K1a'] = {'got': s1n.get(A, {}).get('badge'), 'ok': s1n.get(A, {}).get('badge') == 'approved'}
    K['K2'] = {'got': 'badge_date %r / 通過帳 approved_at %r' % (s1.get(A, {}).get('badge_date'), A_AT),
               'ok': s1.get(A, {}).get('badge') == 'approved' and str(s1.get(A, {}).get('badge_date'))[:10] == str(A_AT)[:10]}
    K['K3'] = {'got': 'badge %r / badge_date %r' % (s1.get(B, {}).get('badge'), s1.get(B, {}).get('badge_date')),
               'ok': s1.get(B, {}).get('badge') == 'draft' and not s1.get(B, {}).get('badge_date')}
    K['K4'] = {'got': s2.get(W, {}).get('badge'), 'ok': s2.get(W, {}).get('badge') == 'was_approved'}
    K['K5'] = {'got': s2.get(W, {}).get('badge_date'), 'ok': bool(s2.get(W, {}).get('badge_date'))}
    seen = {}
    for mid in (M1, M2):
        for sid, s in stages(mid, EOLR).items():
            seen.setdefault(s.get('badge'), []).append('%d:%d' % (mid, sid))
    K['K6'] = {'got': {k: len(v) for k, v in seen.items()}, 'ok': all(seen.get(k) for k in ('approved', 'was_approved', 'draft'))}
    greens = {sid: s.get('approved_eolr') for sid, s in s1.items()}
    K['K7'] = {'got': greens, 'ok': greens.get(A) is True and all(v is False for k, v in greens.items() if k != A)}
    dirty = q('SELECT id, is_approved, approved_at FROM model_ie_stage WHERE COALESCE(is_approved,0)<>0 OR approved_at IS NOT NULL')
    K['K8'] = {'got': '%d 列 / 全表 %d 列' % (len(dirty), q('SELECT COUNT(*) n FROM model_ie_stage')[0]['n']), 'ok': len(dirty) == 0}
    out['8-2-b-2'] = K

    # ── 8-4-8-b-2(審核記錄那一份 approval_void)──
    st, j = call('manager', 'get', '/api/ie/review/history')
    revs = j.get('reviews') or []
    appr_rows = [r for r in revs if r.get('status') == 'approved']
    cur = [r for r in appr_rows if r.get('model_stage_id') == A]
    void = [r for r in appr_rows if r.get('model_stage_id') == W]
    blind = [r for r in appr_rows if r.get('model_stage_id') is None]
    out['8-4-8-b-2'] = {
        'K1 現在還是通過版那一列 approval_void': [r.get('approval_void') for r in cur],
        'K2 已經不是那一列 approval_void': [r.get('approval_void') for r in void],
        'K5 動作欄 status(反審核後)': [r.get('status') for r in void],
        'K7 True/False 各幾次': {'True': sum(1 for r in revs if r.get('approval_void') is True),
                                 'False': sum(1 for r in revs if r.get('approval_void') is False)},
        'K8 盲區(model_stage_id 空的 approved 列)': {'列數': len(blind), 'approval_void': [r.get('approval_void') for r in blind]},
        '全部列數': len(revs)}

    # ── 8-4-7c V8:舊名登不進去 ──
    v8 = {}
    for u in ('s7ed', 's7mgr', 's7adm'):
        cl = app.test_client()
        rr = cl.post('/api/login', json={'username': u, 'password': PW})
        v8[u] = {'http': rr.status_code, 'ok': (rr.get_json() or {}).get('ok')}
    out['8-4-7c V8'] = v8

    out['真庫 sha256 不變'] = sha(LIVE) == live_sha0
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % a.out)
    for k, v in K.items():
        print('%s %s %s' % (k, '過' if v['ok'] else '★不合', v['got']))
    return 0


OUT_ON_FAIL = {}

if __name__ == '__main__':
    try:
        sys.exit(main())
    except AssertionError as e:
        print('BAD(母體或前提不成立):%s' % e)
        sys.exit(3)
