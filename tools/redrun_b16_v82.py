# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 16 批 第 158 條 §8-2 版本:HTTP 那一層的量表(Flask test_client,不開瀏覽器、不起服務)。

驗收欄(照抄原文 10_SPEC 8-2【驗收】)逐件:
  S1 草稿:editor 改 / 刪 / 另存 三件全過
  S2 送審中:四角色逐角色試(editor / manager / viewer / admin),皆不可改(HTTP 非 2xx 且那一格庫值沒變);四個角色都要試到
  S3 通過:改 ❌ / 刪 ❌,而 manager 解得開(反審核 200 ok,解開後 editor 改得動)
  S4 另存新檔時 editor 自己命名:存進去的名字 = 他打的字(不是系統流水號)
  S5 三張表翻倍:另存前 N/M/K → 後 2N/2M/2K,逐表各數一次,K > 0
  S6 在新版改一格之後,舊版三張表逐格相同(逐格比,不是比列數),且新版真的變了
三張表 = model_ie_process / model_ie_process_group / model_ie_post_value(同 acc_032_recheck_b04_probe.count3 / snap 那一份口徑)。
沙盒 = HEAD git archive 樹複本 + station.db 線上複本 + 沙盒自建帳號;破壞案 --patch 用 acc_032_recheck_b04_http.red_tree(逐字替換恰好 1 處)。
用法:python tools\\redrun_b16_v82.py --out <json> [--patch V82_xxx]
"""
import argparse
import io
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b04_http as H   # noqa: E402

H.BOX = os.path.join(r'D:\smartpn-station\沙盒', 'redrun', 'b16', 'v82')
os.makedirs(H.BOX, exist_ok=True)
PW = 'b16-v82-2026'
USERS = {'editor': ('b16_editor', 'data_entry'), 'manager': ('b16_manager', 'manager'),
         'viewer': ('b16_viewer', 'read_only'), 'admin': ('b16_admin', 'admin')}
EOLR = 120
MID = 3        # Model 3:只有 1 版、三張表都有列(查 · 已實作退回第 4 批 seg04 實得 131 / 38 / 6)

H.PATCH.update({
    # ① 草稿態刪不掉:刪版的判準改成永遠擋
    'V82_NODEL': ('flask_backend/database.py', '        if model_stage_ever_approved(model_id, stage_id, conn=conn):\n            return {\'ok\': False, \'code\': 409,',
                  '        if True:\n            return {\'ok\': False, \'code\': 409,'),
    # ② 送審中改得動:待審凍結那一道拿掉
    'V82_PENDOK': ('flask_backend/database.py', "        st = model_review_state(model_id, conn)\n        if st['status'] != 'pending':\n            return None\n        who = st['submitted_by']",
                   "        st = model_review_state(model_id, conn)\n        if True:\n            return None\n        who = st['submitted_by']"),
    # ③ 通過態改得動:凍結入口拿掉鎖定那一半
    'V82_LOCKOK': ('flask_backend/database.py', '        return (_model_locked_error(model_id, conn, stage_id, _staged=True, eolr=eolr)\n                or _model_pending_error(model_id, conn))',
                   '        return (None\n                or _model_pending_error(model_id, conn))'),
    # ④ 另存名字變系統流水號:不讀 editor 打的字
    'V82_SERIAL': ('flask_backend/database.py', "        name = (stage_name or '').strip()\n        if not name:\n            from datetime import datetime as _dt",
                   "        name = ''\n        if not name:\n            from datetime import datetime as _dt"),
    # ⑤ 第三張表(post 值)不複製 ⇒ K 不翻倍
    'V82_NOPV': ('flask_backend/database.py', "            if id_map:\n                pcols = [r[1] for r in",
                 "            if False:\n                pcols = [r[1] for r in"),
    # ⑥ 新版改一格,舊版跟著變:改一格那一支寫進哪一版改成【這個 Model 最早那一版】(= 舊版)
    'V82_SHARED': ('flask_backend/app.py', "        #   讀的時候看 v2、寫的時候沒帶（落到有效版本 v1），是這支功能最貴的失敗形狀。\n        stage_id=_stage_arg(d)))",
                   "        #   讀的時候看 v2、寫的時候沒帶（落到有效版本 v1），是這支功能最貴的失敗形狀。\n"
                   "        stage_id=min(int(s['id']) for s in db.get_model_ie_stages(model_id))))"),
})


def q(db, sql, *a):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    try:
        return [dict(x) for x in c.execute(sql, a)]
    finally:
        c.close()


def count3(db, mid):
    return {'model_ie_process': q(db, 'SELECT COUNT(*) n FROM model_ie_process WHERE model_id=?', mid)[0]['n'],
            'model_ie_process_group': q(db, 'SELECT COUNT(*) n FROM model_ie_process_group WHERE model_id=?', mid)[0]['n'],
            'model_ie_post_value': q(db, 'SELECT COUNT(*) n FROM model_ie_post_value v JOIN model_ie_process p ON p.id=v.row_id WHERE p.model_id=?', mid)[0]['n']}


CELL_SKIP = ('stage_id', 'created_at', 'updated_at', 'updated_by', 'created_by')    # 一版的身分欄與時間戳,不是格內容
SKIP = ('id', 'stage_id', 'updated_at', 'row_version', 'created_at', 'updated_by', 'created_by', 'row_id')


def snap(db, sid):
    out = {}
    for t, order in (('model_ie_process', 'segment, zone, seq, eolr, id'), ('model_ie_process_group', 'segment, zone, seqs, eolr, id')):
        cols = [c['name'] for c in q(db, 'PRAGMA table_info(%s)' % t) if c['name'] not in ('id',)]
        out[t] = q(db, 'SELECT %s FROM %s WHERE stage_id=? ORDER BY %s' % (','.join(cols), t, order), sid)
    out['model_ie_post_value'] = q(db, 'SELECT p.segment, p.zone, p.seq, p.eolr, v.* FROM model_ie_post_value v'
                                       ' JOIN model_ie_process p ON p.id=v.row_id WHERE p.stage_id=? ORDER BY 1,2,3,4, v.id', sid)
    for t in out:
        for r in out[t]:
            r.pop('id', None)
            r.pop('row_id', None)
    return out


def celldiff(a, b):
    """逐表逐列逐格比(含 id 以外每一欄);回 {表: [(列號, 欄, 前, 後)…](各最多 5 筆)};列數不同也記。"""
    d = {}
    for t in a:
        if len(a[t]) != len(b.get(t, [])):
            d[t] = ['列數 %d → %d' % (len(a[t]), len(b.get(t, [])))]
        for i, (r0, r1) in enumerate(zip(a[t], b.get(t, []))):
            for k in r0:
                if k in CELL_SKIP:
                    continue
                if r0[k] != r1.get(k):
                    d.setdefault(t, []).append((i, k, r0[k], r1.get(k)))
        if t in d:
            d[t] = d[t][:5]
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--patch')
    a = ap.parse_args()
    live0 = H.sha(H.LIVE)
    root = H.red_tree(a.patch) if a.patch else H.tree()
    sbx = os.path.join(H.BOX, 'v82_%s.db' % (a.patch or 'main'))
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(sbx + ext):
            os.remove(sbx + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % H.LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(sbx)
    s0.backup(d0)
    d0.close()
    s0.close()
    os.environ.update({'ATLAS_DB': sbx, 'SKIP_SCHEMA_GUARD': '1',
                       'ATLAS_BACKUP_DIR': os.path.join(H.BOX, 'bk'), 'ATLAS_BACKUP_SHARE': os.path.join(H.BOX, 'share')})
    os.environ.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    for d in ('bk', 'share'):
        os.makedirs(os.path.join(H.BOX, d), exist_ok=True)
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
    out = {'head': H.head(), 'tree': root, 'patch': a.patch, 'sandbox': sbx, 'steps': [], 'S': {}}
    uid = {role: q(sbx, 'SELECT id FROM sys_users WHERE username=?', u)[0]['id'] for role, (u, r) in USERS.items()}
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

    stg = q(sbx, 'SELECT id, stage_name FROM model_ie_stage WHERE model_id=? ORDER BY id', MID)
    assert len(stg) == 1, '母體不成立:Model %d 有 %d 版(要 1 版,2N 才量得出來)' % (MID, len(stg))
    A = stg[0]['id']
    c = sqlite3.connect(sbx)
    c.execute("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", ('B16_M%d' % MID, MID))
    c.commit()
    c.close()
    out['沙盒補 model_key'] = MID
    st, j = call('manager', 'post', '/api/model/%d/assign' % MID, {'user_id': uid['editor']})
    assert st == 200, '分派沒成:%s %s' % (st, j)

    def cell(sid):
        r = q(sbx, "SELECT id, eolr, segment, zone, seq, standard_time FROM model_ie_process WHERE model_id=? AND stage_id=?"
                   " ORDER BY segment, zone, seq, id LIMIT 1", MID, sid)
        return r[0] if r else None

    def put_cell(role, sid, val):
        r0 = cell(sid)
        st, j = call(role, 'put', '/api/model/%d/ie_row' % MID, {'eolr': EOLR, 'segment': r0['segment'], 'zone': r0['zone'],
                                                              'seq': r0['seq'], 'standard_time': val, 'stage_id': sid})
        r1 = q(sbx, 'SELECT standard_time FROM model_ie_process WHERE id=?', r0['id'])[0]
        return st, j, r0['standard_time'], r1['standard_time']

    # ── S4 / S5:另存(editor 自己打名字)──
    typed = 'B16 我自己取的名字'
    cnt0 = count3(sbx, MID)
    snapA0 = snap(sbx, A)
    st, j = call('editor', 'post', '/api/model/%d/ie_stages' % MID, {'stage_name': typed, 'stage_id': A})
    B = j.get('stage_id')
    nmB = (q(sbx, 'SELECT stage_name FROM model_ie_stage WHERE id=?', B) or [{}])[0].get('stage_name') if B else None
    cnt1 = count3(sbx, MID)
    out['S']['S4'] = {'ok': bool(B) and nmB == typed, 'got': '另存 HTTP %s,新版 %s;打的字 %r / 存進去的名字 %r' % (st, B, typed, nmB)}
    per = {t: (cnt0[t], cnt1[t], cnt1[t] == 2 * cnt0[t]) for t in cnt0}
    out['S']['S5'] = {'ok': bool(B) and all(v[2] for v in per.values()) and all(cnt0[t] > 0 for t in cnt0),
                      'got': '逐表 另存前 → 後(是不是 2 倍):%s' % per}
    assert B, '另存沒成,後面量不下去:%s %s' % (st, j)

    # ── S1 草稿:改 / 刪 / 另存 ──
    st1, j1, v0, v1 = put_cell('editor', B, 987.6)
    snapA1 = snap(sbx, A)
    dA = celldiff(snapA0, snapA1)
    dB = celldiff(snapA1, snap(sbx, B))
    st, jc = call('editor', 'post', '/api/model/%d/ie_stages' % MID, {'stage_name': 'B16 刪除用', 'stage_id': A})
    C = jc.get('stage_id')
    std, jd = call('editor', 'delete', '/api/model/%d/ie_stages/%d' % (MID, C)) if C else (None, {})
    gone = C is not None and not q(sbx, 'SELECT 1 FROM model_ie_stage WHERE id=?', C)
    out['S']['S1'] = {'ok': st1 == 200 and v1 == 987.6 and bool(B) and std == 200 and gone,
                      'got': '改:editor PUT 新版 %s 一格 HTTP %s,庫值 %r → %r;另存:新版 %s;刪:另一份草稿 %s DELETE HTTP %s %s,刪掉了 %s'
                             % (B, st1, v0, v1, B, C, std, json.dumps(jd, ensure_ascii=False)[:120], gone)}
    # ── S6:新版改一格後,舊版三張表逐格相同 ──
    out['S']['S6'] = {'ok': not dA and bool(dB), 'got': '舊版 %s 三張表 改前 vs 改後 逐格不同處 %s;新版 %s 與舊版不同處 %s(證明那一格真的存進新版)'
                                                       % (A, dA or '0', B, dB or '0')}

    # ── S2 送審中:四角色逐角色試 ──
    st, j = call('editor', 'post', '/api/model/%d/review/submit' % MID, {'stage_id': B, 'eolr': EOLR})
    pend = q(sbx, "SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending'", B)
    tried = {}
    for role in ('editor', 'manager', 'viewer', 'admin'):
        s_, j_, a_, b_ = put_cell(role, B, 111.1)
        tried[role] = {'http': s_, '庫值 前→後': (a_, b_), '擋下': (s_ < 200 or s_ >= 300) and a_ == b_}
    out['S']['S2'] = {'ok': bool(pend) and len(tried) == 4 and all(v['擋下'] for v in tried.values()),
                      'got': '送審 HTTP %s,pending %d 列;逐角色(試了 %d 個):%s' % (st, len(pend), len(tried), tried)}

    # ── S3 通過:改 ❌ / 刪 ❌ / manager 解得開 ──
    s3 = {}
    if pend:
        rid = pend[0]['id']
        st, j = call('manager', 'post', '/api/ie/review/%d/approve' % rid, {})
        if j.get('need_lock_confirm') or j.get('need_confirm'):
            st, j = call('manager', 'post', '/api/ie/review/%d/approve' % rid, {'confirm': True, 'confirm_other': True})
        apprd = bool(q(sbx, 'SELECT 1 FROM model_ie_stage_approved WHERE model_id=? AND stage_id=?', MID, B))
        s_, j_, a_, b_ = put_cell('editor', B, 222.2)
        sd, jd2 = call('editor', 'delete', '/api/model/%d/ie_stages/%d' % (MID, B))
        still = bool(q(sbx, 'SELECT 1 FROM model_ie_stage WHERE id=?', B))
        su, ju = call('manager', 'post', '/api/ie/review/%d/unapprove' % rid, {})
        unl = not q(sbx, 'SELECT 1 FROM model_ie_stage_approved WHERE model_id=? AND stage_id=?', MID, B)
        s2_, j2_, a2_, b2_ = put_cell('editor', B, 333.3)
        s3 = {'通過帳有那一列': apprd, '改': (s_, a_, b_), '刪': (sd, still), '反審核': (su, ju.get('ok'), unl), '解開後再改': (s2_, a2_, b2_)}
        out['S']['S3'] = {'ok': apprd and not (200 <= s_ < 300) and a_ == b_ and not (200 <= sd < 300) and still
                          and su == 200 and ju.get('ok') is True and unl and s2_ == 200 and b2_ == 333.3,
                          'got': '通過帳有那一列 %s;通過後 editor 改一格 HTTP %s 庫值 %r → %r;刪那一版 HTTP %s(還在 %s);manager 反審核 HTTP %s ok=%s 通過帳清掉 %s;解開後 editor 改 HTTP %s 庫值 %r → %r'
                                 % (apprd, s_, a_, b_, sd, still, su, ju.get('ok'), unl, s2_, a2_, b2_)}
    else:
        out['S']['S3'] = {'ok': False, 'got': '沒有 pending 可審(送審沒成),通過態造不出來'}
    out['真庫 sha256 不變'] = H.sha(H.LIVE) == live0
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    for k in sorted(out['S']):
        print('%s %s %s' % (k, '過' if out['S'][k]['ok'] else '★不合', out['S'][k]['got'][:400]))
    return 0 if out['真庫 sha256 不變'] else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except AssertionError as e:
        print('BAD(母體或前提不成立):%s' % e)
        sys.exit(3)
