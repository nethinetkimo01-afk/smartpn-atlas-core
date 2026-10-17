# -*- coding: utf-8 -*-
"""合併群組跟著道序號位移(規格書修正單_20261013_合併群組位移缺陷與群組per_EOLR 條 1;Jim 2026-10-13)。
  判準是【成員身分不變】:群組裡的每個成員,位移前後指向的是同一道(用道名認),不是「seqs 數字沒變」。
  一 插道:在群組之前 / 群組之中 / 群組之後插
  二 刪道:刪群組之前的 / 群組之後的 ⇒ 群組成員身分不變
  三 刪的那一道在合併群裡 ⇒ (工單 20261013 第一項,Jim 11:45)【不跳框、直接刪】,同一交易:該群解除合併、剩餘各道恢復顯示自己原本的實際人數、再刪這一道;
     ★不自動重算任何人數;逐格比對剩餘各道的實際人數 = 合併前原值
  四 排序道(reorder):有群組時能排、群組跟著
  五 紅向:拿掉同步(`_shift_group_seqs` 變空操作)→ 一、二的案例必須翻紅;解除合併後人數對不上原值(把成員的實際人數清掉)→ 三必須翻紅
隔離:臨時庫 + 隔離 serve.py。  python test_group_shift.py"""
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PW = 'gsh2026xyz'
SEG, ZONE = 'stitching', '電腦針車'
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def judge(name, target, base_obs, red_rows, mech=None):
    v = RF.judge(name, target, base_obs, red_rows, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('紅向框架判有效:' + name, v.counted, v.why)


def swap(mod, attr, new):
    """monkeypatch 式破壞 + 機制層:換完必須真的不是原物件。回 (原物件, 機制錯誤或 None)。"""
    orig = getattr(mod, attr)
    setattr(mod, attr, new)
    return orig, (None if getattr(mod, attr) is not orig else '%s 沒被換掉' % attr)


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def q(P, sql, *a):
    c = sqlite3.connect(P)
    try:
        return c.execute(sql, a).fetchall()
    finally:
        c.close()


def build(P, n=10, groups=((3, 4), (7, 8))):
    """建 1 個 Model、一個分區 n 道(道名 P1..Pn),並建合併群。回 (db, model_id, stage_id)。"""
    os.environ['ATLAS_DB'] = P
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    import database as db
    import migrate
    db.DB_PATH = P
    db.init_db()
    c = sqlite3.connect(P); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    M = db.create_model('GSH-1', '位移鞋', 'mgr')['model_id']
    rA = db.add_art_to_model(M, 'GSH-A', 60, 'mgr')
    uid = q(P, "select id from sys_users where username='ed'")[0][0]
    db.assign_model_to_user(M, uid)
    sid = None
    for i in range(1, n + 1):
        r = db.upsert_model_ie_row(M, 120, SEG, ZONE, i, part_name='P%d' % i, normal_time=10 + i, allowance_pct=10,
                                   actual_operators=(i % 3) + 1, user='ed', stage_id=sid)      # 每道自己的實際人數(原值)
        assert r.get('ok'), r
        sid = r.get('stage_id') or sid
    sid = sid or q(P, 'select id from model_ie_stage where model_id=?', M)[0][0]
    for gs in groups:
        r = db.model_save_ie_group(M, 120, SEG, ZONE, list(gs), 3, stage_id=sid, user='ed')
        assert r.get('ok'), r
    return db, M, sid


def ac_map(P, M, sid, eolr=120):
    """{道名: 該版實際人數}(讀 model_ie_row_actual,就是畫面各道自己那格的值)"""
    return {n: a for n, a in q(P, 'select p.part_name, a.actual_operators from model_ie_process p left join model_ie_row_actual a '
                               'on a.row_id=p.id and a.eolr=? where p.model_id=? and p.stage_id=? and p.segment=? and p.zone=?', eolr, M, sid, SEG, ZONE)}


def names(P, M, sid):
    """{seq: 道名}"""
    return {s: n for s, n in q(P, "select seq, part_name from model_ie_process where model_id=? and stage_id=? and segment=? and zone=?", M, sid, SEG, ZONE)}


def group_members(P, M, sid):
    """[(群組 id, [道名...])] 依群組 id 排序;道名由群組 seqs 對照目前的 seq→名。"""
    nm = names(P, M, sid)
    out = []
    for gid, s in q(P, 'select id, seqs from model_ie_process_group where model_id=? and stage_id=? and segment=? and zone=? order by id', M, sid, SEG, ZONE):
        out.append((gid, [nm.get(x, '?%d' % x) for x in _j.loads(s)]))
    return out


def snapshot(P, M, sid):
    return group_members(P, M, sid)


def suite(tag, P, db, M, sid, expect_green=True):
    """一、二、三、四 的案例。回 [(名稱, ok)]。"""
    out = []
    base = snapshot(P, M, sid)
    out.append(('前提:兩個群組成員是 P3,P4 與 P7,P8', [m for _g, m in base] == [['P3', 'P4'], ['P7', 'P8']]))
    # 一-1 在群組之前插(after_seq=1)
    r = db.insert_model_ie_row_after(M, 120, SEG, ZONE, 1, user='ed', stage_id=sid)
    now = [m for _g, m in snapshot(P, M, sid)]
    out.append(('一-1 在群組之前插一道:群組成員身分不變(仍是 P3,P4 / P7,P8)', r.get('ok') and now == [['P3', 'P4'], ['P7', 'P8']], now))
    # 一-2 在群組之中插(P3 與 P4 之間)
    seq_p3 = [s for s, n in names(P, M, sid).items() if n == 'P3'][0]
    r = db.insert_model_ie_row_after(M, 120, SEG, ZONE, seq_p3, user='ed', stage_id=sid)
    now = [m for _g, m in snapshot(P, M, sid)]
    out.append(('一-2 在群組成員之間插一道:成員身分不變(P3,P4 / P7,P8;新插的空白道不被拉進群)', r.get('ok') and now == [['P3', 'P4'], ['P7', 'P8']]))
    # 一-3 在群組之後插
    seq_p8 = [s for s, n in names(P, M, sid).items() if n == 'P8'][0]
    r = db.insert_model_ie_row_after(M, 120, SEG, ZONE, seq_p8, user='ed', stage_id=sid)
    now = [m for _g, m in snapshot(P, M, sid)]
    out.append(('一-3 在群組之後插一道:成員身分不變', r.get('ok') and now == [['P3', 'P4'], ['P7', 'P8']]))
    # 二-1 刪群組之前的一道(P1)
    seq_p1 = [s for s, n in names(P, M, sid).items() if n == 'P1'][0]
    r = db.delete_model_ie_row(M, 120, SEG, ZONE, seq_p1, user='ed', stage_id=sid)
    now = [m for _g, m in snapshot(P, M, sid)]
    out.append(('二-1 刪群組之前的一道:成員身分不變', r.get('ok') and now == [['P3', 'P4'], ['P7', 'P8']], now))
    # 二-2 刪群組之後的一道(P9)
    seq_p9 = [s for s, n in names(P, M, sid).items() if n == 'P9'][0]
    r = db.delete_model_ie_row(M, 120, SEG, ZONE, seq_p9, user='ed', stage_id=sid)
    now = [m for _g, m in snapshot(P, M, sid)]
    out.append(('二-2 刪群組之後的一道:成員身分不變', r.get('ok') and now == [['P3', 'P4'], ['P7', 'P8']]))
    # 三 刪的那一道在合併群裡 ⇒ 直接刪;該群解除;剩餘各道恢復顯示原本的實際人數
    seq_p4 = [s for s, n in names(P, M, sid).items() if n == 'P4'][0]
    n_rows0 = q(P, 'select count(*) from model_ie_process where model_id=? and stage_id=?', M, sid)[0][0]
    ac0 = ac_map(P, M, sid)
    g_other = q(P, "select h.headcount from model_ie_group_headcount h join model_ie_process_group g on g.id=h.group_id where g.seqs like '%%%d%%' and g.model_id=?" % (
        [s for s, n in names(P, M, sid).items() if n == 'P7'][0]), M)
    r = db.delete_model_ie_row(M, 120, SEG, ZONE, seq_p4, user='ed', stage_id=sid)
    n_rows1 = q(P, 'select count(*) from model_ie_process where model_id=? and stage_id=?', M, sid)[0][0]
    out.append(('三-1 刪群組內的道:不需要任何確認參數,直接 ok;列數真的減一(%d→%d)' % (n_rows0, n_rows0 - 1), r.get('ok') is True and n_rows1 == n_rows0 - 1, (r, n_rows0, n_rows1)))
    out.append(('三-2 回傳 dissolved_groups 指名被解除的群(畫面要在訊息列說「已解除合併群 G1」)', [x['label'] for x in r.get('dissolved_groups', [])] == ['G1'], r))
    now = {gid: m for gid, m in group_members(P, M, sid)}
    out.append(('三-3 該群消失(兩張表都刪),另一個群 P7,P8 原樣', sorted(now.values()) == [['P7', 'P8']], now))
    out.append(('三-3b 被解除的群在人數表裡也沒有殘列', q(P, 'select count(*) from model_ie_group_headcount h where not exists(select 1 from model_ie_process_group g where g.id=h.group_id)')[0][0] == 0))
    ac1 = ac_map(P, M, sid)
    exp = {k: v for k, v in ac0.items() if k != 'P4'}
    out.append(('三-4 ★剩餘各道的實際人數逐格 = 合併前的原值(不推算、不重算)', ac1 == exp, (ac1, exp)))
    out.append(('三-5 另一個群的合計人數一個字沒動', g_other == q(P, "select h.headcount from model_ie_group_headcount h join model_ie_process_group g on g.id=h.group_id where g.model_id=?", M)))
    out.append(('三-6 被刪的那一道真的沒了', 'P4' not in names(P, M, sid).values()))
    return out


def suite3_only(P, db, M, sid):
    """只做『刪群組內的道 + 逐格比對原值』,回該比對是否成立(紅向用)。"""
    seq_p4 = [s for s, n in names(P, M, sid).items() if n == 'P4'][0]
    ac0 = ac_map(P, M, sid)
    db.delete_model_ie_row(M, 120, SEG, ZONE, seq_p4, user='ed', stage_id=sid)
    ac1 = ac_map(P, M, sid)
    exp = {k: v for k, v in ac0.items() if k != 'P4'}
    return ac1 == exp, (ac1, exp)


def main():
    P = os.path.join(tempfile.mkdtemp(prefix='gsh_'), 'a.db')
    db, M, sid = build(P)
    pos = suite('正常', P, db, M, sid)
    for n, ok, *_ in pos:
        ck(n, ok)
    base_obs = RF.observations([(x[0], x[1], x[2] if len(x) > 2 else None) for x in pos])
    # 四 排序道(有群組):把 P1..P10 的順序換掉,群組跟著(身分不變)
    P2 = os.path.join(tempfile.mkdtemp(prefix='gsh2_'), 'b.db')
    db, M2, sid2 = build(P2)
    cur = sorted(names(P2, M2, sid2))
    nm0 = names(P2, M2, sid2)
    want = cur[::-1]                                         # 整個倒過來
    r = db.reorder_model_ie_rows(M2, 120, SEG, ZONE, want, user='ed', stage_id=sid2)
    ck('四-1 有合併群的分區可以排序(舊碼會因 seqs 格式讀不了而整個回滾)', r.get('ok') is True, r)
    gm = [sorted(m) for _g, m in group_members(P2, M2, sid2)]      # 整個倒過來排,群組內順序隨之反向,所以比成員集合
    ck('四-2 排序後群組成員身分不變(P3,P4 / P7,P8)', gm == [['P3', 'P4'], ['P7', 'P8']], gm)
    ck('四-3 排序後群組 seqs 仍是 JSON 清單格式', all(str(s).startswith('[') for _i, s in q(P2, 'select id, seqs from model_ie_process_group where model_id=?', M2)))

    # 五 紅向
    P3 = os.path.join(tempfile.mkdtemp(prefix='gsh3_'), 'c.db')
    db, M3, sid3 = build(P3)
    o, mech_ab = swap(db, '_shift_group_seqs', lambda *a, **k: 0)
    try:
        red = suite('紅向', P3, db, M3, sid3)
    except Exception as ex:
        red = []
        print('  紅向 suite 中斷:%r' % ex)
    db._shift_group_seqs = o
    names_red = {x[0]: x[1] for x in red}
    red_rows = [(x[0], x[1], x[2] if len(x) > 2 else None) for x in red]
    judge('五-a 拿掉位移同步(_shift_group_seqs 空操作)', '一-1 在群組之前插一道:群組成員身分不變(仍是 P3,P4 / P7,P8)', base_obs, red_rows, mech_ab)
    judge('五-b 拿掉位移同步(_shift_group_seqs 空操作)', '二-1 刪群組之前的一道:成員身分不變', base_obs, red_rows, mech_ab)
    ck('五-a 紅向:拿掉位移同步 → 一-1 翻紅(群組滑到別的道)', names_red.get('一-1 在群組之前插一道:群組成員身分不變(仍是 P3,P4 / P7,P8)') is False)
    ck('五-b 紅向:拿掉位移同步 → 二-1 翻紅', names_red.get('二-1 刪群組之前的一道:成員身分不變') is False)
    # 對照:你實測的兩個案例(插一道、在 60 這邊刪第 1 道)
    P4 = os.path.join(tempfile.mkdtemp(prefix='gsh4_'), 'd.db')
    db, M4, sid4 = build(P4, groups=((5, 6),))
    _o, mech_c = swap(db, '_shift_group_seqs', lambda *a, **k: 0)
    db.insert_model_ie_row_after(M4, 120, SEG, ZONE, 2, user='ed', stage_id=sid4)
    ins_red = [m for _g, m in group_members(P4, M4, sid4)]
    db._shift_group_seqs = o
    P5 = os.path.join(tempfile.mkdtemp(prefix='gsh5_'), 'e.db')
    db, M5, sid5 = build(P5, groups=((5, 6),))
    db.insert_model_ie_row_after(M5, 120, SEG, ZONE, 2, user='ed', stage_id=sid5)
    ins_ok = [m for _g, m in group_members(P5, M5, sid5)]
    ck('五-c 實測案例(在第 2 道後插一道,群組 [5,6]):拿掉同步 → 成員變成 P4,P5(滑掉);有同步 → 仍是 P5,P6',
       ins_red == [['P4', 'P5']] and ins_ok == [['P5', 'P6']], (ins_red, ins_ok))
    judge('五-c 實測案例插道、拿掉同步', 'members', RF.observations([('members', ins_ok == [['P5', 'P6']], ins_ok)]),
          [('members', ins_red == [['P5', 'P6']], ins_red)], mech_c)
    P6 = os.path.join(tempfile.mkdtemp(prefix='gsh6_'), 'f.db')
    db, M6, sid6 = build(P6, groups=((5, 6),))
    _o, mech_d = swap(db, '_shift_group_seqs', lambda *a, **k: 0)
    db.delete_model_ie_row(M6, 120, SEG, ZONE, 1, user='ed', stage_id=sid6)
    del_red = [m for _g, m in group_members(P6, M6, sid6)]
    db._shift_group_seqs = o
    P7 = os.path.join(tempfile.mkdtemp(prefix='gsh7_'), 'g.db')
    db, M7, sid7 = build(P7, groups=((5, 6),))
    db.delete_model_ie_row(M7, 120, SEG, ZONE, 1, user='ed', stage_id=sid7)
    del_ok = [m for _g, m in group_members(P7, M7, sid7)]
    ck('五-d 實測案例(刪第 1 道,群組 [5,6]):拿掉同步 → 成員變成 P6,P7(滑掉);有同步 → 仍是 P5,P6',
       del_red == [['P6', 'P7']] and del_ok == [['P5', 'P6']], (del_red, del_ok))
    judge('五-d 實測案例刪第 1 道、拿掉同步', 'members', RF.observations([('members', del_ok == [['P5', 'P6']], del_ok)]),
          [('members', del_red == [['P5', 'P6']], del_red)], mech_d)
    # 紅向:解除合併後人數對不上原值(模擬壞的拆群:順手把成員的實際人數清掉)⇒ 三-4 必須翻紅
    P8 = os.path.join(tempfile.mkdtemp(prefix='gsh8_'), 'h.db')
    db, M8, sid8 = build(P8)
    od = db._dissolve_group

    def bad(conn, gid):
        conn.execute('DELETE FROM model_ie_row_actual WHERE row_id IN (SELECT id FROM model_ie_process WHERE model_id=? AND part_name IN (?,?))', (M8, 'P3', 'P4'))
        return od(conn, gid)
    _od, mech_e = swap(db, '_dissolve_group', bad)
    red3, ac_red3 = suite3_only(P8, db, M8, sid8)
    db._dissolve_group = od
    judge('五-e 解除合併時把成員實際人數清掉', '三-4 ★剩餘各道的實際人數逐格 = 合併前的原值(不推算、不重算)', base_obs,
          [('三-4 ★剩餘各道的實際人數逐格 = 合併前的原值(不推算、不重算)', red3, ac_red3)], mech_e)
    ck('五-e 紅向:解除合併後人數對不上原值 ⇒ 三-4 翻紅(證明逐格比對不是永遠綠)', red3 is False)

    # API:409
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    P9 = os.path.join(tempfile.mkdtemp(prefix='gsh9_'), 'i.db')
    db, M9, sid9 = build(P9)
    env = dict(os.environ, ATLAS_DB=P9, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = 'http://127.0.0.1:%d' % port
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + '/api/health', timeout=2); break
            except Exception:
                time.sleep(0.5)
        rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': 'ed', 'password': PW}).encode())
        with urllib.request.urlopen(rq) as f:
            cookie = (f.getheader('Set-Cookie') or '').split(';')[0]

        def call(method, path, body):
            rq = urllib.request.Request(base + path, method=method, data=_j.dumps(body).encode(), headers={'Content-Type': 'application/json', 'Cookie': cookie})
            try:
                with urllib.request.urlopen(rq) as f:
                    return f.status, _j.loads(f.read().decode() or '{}')
            except urllib.error.HTTPError as ex:
                return ex.code, _j.loads(ex.read().decode() or '{}')
        st, j = call('DELETE', '/api/model/%d/ie_row' % M9, {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seq': 4, 'stage_id': sid9})
        ck('六-1 API:刪群組內的道 → 200 直接刪(不是 409),帶 dissolved_groups', st == 200 and j.get('ok') is True and j.get('dissolved_groups'), (st, j))
        st, j = call('POST', '/api/model/%d/ie_row' % M9, {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'after_seq': 1, 'stage_id': sid9})
        ck('六-2 API 對照:插道 → 200,群組身分不變(六-1 之後群組只剩 P7,P8)', st == 200 and [m for _g, m in group_members(P9, M9, sid9)] == [['P7', 'P8']], (st, j))
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()
    print('=' * 50)
    print('合併群組位移:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
