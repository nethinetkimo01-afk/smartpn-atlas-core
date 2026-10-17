# -*- coding: utf-8 -*-
"""工單 20261013 第三項(Jim 2026-10-13 08:12「切換時順序也變化…總流程數量不會變,但順序會變,這才是對的」):合併群組成員改成 per EOLR。
  一 M061 搬舊群:eolr=0 的共用群 ⇒ 每個拆成 120(原 id)+ 60(新副本);人數列 60 掛副本、120 留原地;零損失斷言;冪等;人數表有 60/120 以外的 EOLR ⇒ 停手(raise)
  二 兩版群組互不影響:建/解除/改人數只動【那一版】的群;改別版的群 ⇒ 被擋並說明
  三 ★切 60↔120(真瀏覽器):總道數不變、畫面順序依各版群組不同(120 = 1,3,2,4…;60 = 1,2,4,3,5…)、工序本體 seq 只存一份且一個位元都沒動
  四 條 1 的位移同步對兩版的群都做;刪的道若在兩版的群裡 ⇒ 兩邊的群都解除、各道恢復原值
  五 紅向:群組讀取不分版(退回舊的共用行為)⇒ 二、三翻紅
隔離:臨時庫 + 隔離 serve.py。  python test_group_per_eolr.py"""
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
PW = 'pge2026xyz'
SEG, ZONE = 'stitching', '電腦針車'
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)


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


def build(P, n=8):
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
    M = db.create_model('PGE-1', '兩版鞋', 'mgr')['model_id']
    db.add_art_to_model(M, 'PGE-A', 60, 'mgr')
    uid = q(P, "select id from sys_users where username='ed'")[0][0]
    assert db.assign_model_to_user(M, uid).get('ok')
    sid = None
    for i in range(1, n + 1):
        r = db.upsert_model_ie_row(M, 120, SEG, ZONE, i, part_name='P%d' % i, normal_time=10 + i, allowance_pct=10,
                                   actual_operators=(i % 3) + 1, user='ed', stage_id=sid)
        assert r.get('ok'), r
        sid = r.get('stage_id') or sid
    sid = sid or q(P, 'select id from model_ie_stage where model_id=?', M)[0][0]
    return db, migrate, M, sid


def names(P, M, sid):
    return {s: n for s, n in q(P, 'select seq, part_name from model_ie_process where model_id=? and stage_id=? and segment=? and zone=?', M, sid, SEG, ZONE)}


def groups_of(P, M, sid, e):
    nm = names(P, M, sid)
    return sorted([nm.get(x, '?') for x in _j.loads(s)] for (s,) in q(P, 'select seqs from model_ie_process_group where model_id=? and stage_id=? and eolr=?', M, sid, e))


def start(P, red=''):
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    env = dict(os.environ, ATLAS_DB=P, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = 'http://127.0.0.1:%d' % port
    for _ in range(60):
        try:
            urllib.request.urlopen(base + '/api/health', timeout=2); break
        except Exception:
            time.sleep(0.5)
    return srv, base


def stop(srv):
    srv.terminate()
    try:
        srv.wait(timeout=10)
    except Exception:
        srv.kill()


def main():
    # ── 一 M061 ──
    P = os.path.join(tempfile.mkdtemp(prefix='pge_'), 'a.db')
    db, migrate, M, sid = build(P)
    c = sqlite3.connect(P)
    legacy = []
    for seqs, h60, h120 in (('[1, 2]', 4.0, 5.0), ('[5, 6, 7]', None, 6.0), ('[3, 4]', 2.0, None)):
        gid = c.execute("insert into model_ie_process_group(model_id,stage_id,segment,zone,seqs,note,created_by,eolr) values(?,?,?,?,?,?,?,0)", (M, sid, SEG, ZONE, seqs, '舊', 'migration')).lastrowid
        for e, h in ((60, h60), (120, h120)):
            if h is not None:
                c.execute("insert into model_ie_group_headcount(group_id,eolr,headcount) values(?,?,?)", (gid, e, h))
        legacy.append(gid)
    c.commit()
    n_hc0 = c.execute('select count(*) from model_ie_group_headcount').fetchone()[0]
    moved = migrate._m061_group_per_eolr(c)
    ck('一-1 M061 搬了 3 個舊群', moved == 3, moved)
    ck('一-2 群數 ×2:60 版 3 個、120 版 3 個,沒有 eolr=0 的剩下', q(P, 'select eolr,count(*) from model_ie_process_group group by eolr') == [(60, 3), (120, 3)], q(P, 'select eolr,count(*) from model_ie_process_group group by eolr'))
    ck('一-3 人數列總數不變(%d)、每一列都掛在 EOLR 相同的群上' % n_hc0, q(P, 'select count(*) from model_ie_group_headcount')[0][0] == n_hc0
       and q(P, 'select count(*) from model_ie_group_headcount h join model_ie_process_group g on g.id=h.group_id where h.eolr<>g.eolr')[0][0] == 0)
    ck('一-4 120 的人數列原地不動(掛原 id),60 的人數列掛到副本', q(P, 'select h.group_id from model_ie_group_headcount h where h.eolr=120 order by h.group_id') == [(legacy[0],), (legacy[1],)]
       and all(g > legacy[-1] for (g,) in q(P, 'select group_id from model_ie_group_headcount where eolr=60')))
    ck('一-5 兩版成員逐筆相同(三個群的成員在 60 與 120 各一份)', sorted(r[0] for r in q(P, 'select seqs from model_ie_process_group where eolr=60')) == sorted(r[0] for r in q(P, 'select seqs from model_ie_process_group where eolr=120')) == sorted(['[1, 2]', '[5, 6, 7]', '[3, 4]']))
    ck('一-6 冪等:再跑一次不動任何東西', migrate._m061_group_per_eolr(c) == 0 and q(P, 'select count(*) from model_ie_process_group')[0][0] == 6)
    ck('一-7 工序本體不動:model_ie_process 的 eolr 仍只有 0(CANON)一種、列數不變', q(P, 'select distinct eolr from model_ie_process') == [(0,)] and q(P, 'select count(*) from model_ie_process')[0][0] == 8)
    # 人數表有 190 ⇒ 停手
    P2 = os.path.join(tempfile.mkdtemp(prefix='pge2_'), 'b.db')
    db2, mg2, M2, sid2 = build(P2)
    c2 = sqlite3.connect(P2)
    gid = c2.execute("insert into model_ie_process_group(model_id,stage_id,segment,zone,seqs,note,created_by,eolr) values(?,?,?,?,?,?,?,0)", (M2, sid2, SEG, ZONE, '[1, 2]', '', 'm')).lastrowid
    c2.execute("insert into model_ie_group_headcount(group_id,eolr,headcount) values(?,?,?)", (gid, 190, 3.0)); c2.commit()
    try:
        mg2._m061_group_per_eolr(c2); raised = False
    except RuntimeError as ex:
        raised = '停手' in str(ex)
    ck('一-8 人數表有 60/120 以外的 EOLR(190)⇒ 不自己決定、停手(raise),庫裡舊群原樣', raised and q(P2, 'select count(*) from model_ie_process_group where eolr=0')[0][0] == 1)

    # ── 二 兩版互不影響 ──
    P3 = os.path.join(tempfile.mkdtemp(prefix='pge3_'), 'c.db')
    db, migrate, M, sid = build(P3)
    r1 = db.model_save_ie_group(M, 120, SEG, ZONE, [1, 3], 5, stage_id=sid, user='ed')
    r2 = db.model_save_ie_group(M, 60, SEG, ZONE, [2, 4], 2, stage_id=sid, user='ed')
    ck('二-1 在 120 建 [1,3]、在 60 建 [2,4] ⇒ 各只出現在自己那一版', groups_of(P3, M, sid, 120) == [['P1', 'P3']] and groups_of(P3, M, sid, 60) == [['P2', 'P4']], (groups_of(P3, M, sid, 120), groups_of(P3, M, sid, 60)))
    s120 = db.get_model_ie_sheet(M, 120, SEG, stage_id=sid); s60 = db.get_model_ie_sheet(M, 60, SEG, stage_id=sid)
    z120 = next(z for z in s120['zones'] if z['zone'] == ZONE); z60 = next(z for z in s60['zones'] if z['zone'] == ZONE)
    ck('二-2 sheet 回給畫面的群:120 只有 [1,3]、60 只有 [2,4]', [g['seqs'] for g in z120.get('groups', [])] == [[1, 3]] and [g['seqs'] for g in z60.get('groups', [])] == [[2, 4]], (z120.get('groups'), z60.get('groups')))
    _g60 = sorted(g['seqs'] for g in z60.get('groups', []))
    base_obs = RF.observations([('二-2.60', _g60 == [[2, 4]], _g60)])   # 紅向框架基準:60 版 sheet 回給畫面的群
    ck('二-3 總道數兩版相同(8)、工序本體 seq 兩版是同一份', len(z120['rows']) == len(z60['rows']) == 8 and [r['seq'] for r in z120['rows']] == [r['seq'] for r in z60['rows']])
    bad = db.model_update_ie_group(M, r1['group_id'], 60, 9, user='ed')
    ck('二-4 拿 60 去改 120 的群的人數 ⇒ 被擋並說明(靜默寫錯版比擋掉更糟)', bad.get('ok') is False and 'EOLR 120' in bad.get('error', ''), bad)
    ok = db.model_update_ie_group(M, r2['group_id'], 60, 3, user='ed')
    ck('二-5 改 60 的群的人數只動 60:120 的群人數仍是 5', ok.get('ok') is True and q(P3, 'select h.headcount from model_ie_group_headcount h join model_ie_process_group g on g.id=h.group_id where g.eolr=120')[0][0] == 5.0
       and q(P3, 'select h.headcount from model_ie_group_headcount h join model_ie_process_group g on g.id=h.group_id where g.eolr=60')[0][0] == 3.0)
    db.model_delete_ie_group(M, r2['group_id'], user='ed')
    ck('二-6 解除 60 的群 ⇒ 120 的群原樣(成員、人數)', groups_of(P3, M, sid, 60) == [] and groups_of(P3, M, sid, 120) == [['P1', 'P3']]
       and q(P3, 'select h.headcount from model_ie_group_headcount h join model_ie_process_group g on g.id=h.group_id where g.eolr=120')[0][0] == 5.0)
    db.model_save_ie_group(M, 60, SEG, ZONE, [2, 4], 2, stage_id=sid, user='ed')
    # 在 60 建一個與 120 的群重疊的群(含 seq 1)⇒ 只清 60 版重疊的,120 的群不被動
    db.model_save_ie_group(M, 60, SEG, ZONE, [1, 2], 7, stage_id=sid, user='ed')
    ck('二-7 在 60 建與自己重疊的群 ⇒ 只取代 60 版的舊群;120 版不動', groups_of(P3, M, sid, 60) == [['P1', 'P2']] and groups_of(P3, M, sid, 120) == [['P1', 'P3']], (groups_of(P3, M, sid, 60), groups_of(P3, M, sid, 120)))
    db.model_delete_ie_group(M, q(P3, 'select id from model_ie_process_group where eolr=60')[0][0], user='ed')
    db.model_save_ie_group(M, 60, SEG, ZONE, [2, 4], 2, stage_id=sid, user='ed')

    # ── 四 位移同步兩版 + 刪道解除兩版 ──
    snap_rows = q(P3, 'select count(*) from model_ie_process where model_id=?', M)[0][0]
    db.insert_model_ie_row_after(M, 120, SEG, ZONE, 1, user='ed', stage_id=sid)
    ck('四-1 插道:兩版的群成員身分都不變(120:P1,P3;60:P2,P4)', groups_of(P3, M, sid, 120) == [['P1', 'P3']] and groups_of(P3, M, sid, 60) == [['P2', 'P4']], (groups_of(P3, M, sid, 120), groups_of(P3, M, sid, 60)))
    seq_p3 = [s for s, n in names(P3, M, sid).items() if n == 'P3'][0]
    r = db.delete_model_ie_row(M, 120, SEG, ZONE, seq_p3, user='ed', stage_id=sid)
    ck('四-2 刪 P3(只在 120 的群裡)⇒ 120 的群解除、60 的群不動;訊息帶 G1', r.get('ok') and [x['label'] for x in r.get('dissolved_groups', [])] == ['G1'] and groups_of(P3, M, sid, 120) == [] and groups_of(P3, M, sid, 60) == [['P2', 'P4']], (r, groups_of(P3, M, sid, 120)))
    seq_p2 = [s for s, n in names(P3, M, sid).items() if n == 'P2'][0]
    db.model_save_ie_group(M, 120, SEG, ZONE, [seq_p2, seq_p2 + 1], 4, stage_id=sid, user='ed')       # 120 也有含 P2 的群
    r = db.delete_model_ie_row(M, 120, SEG, ZONE, seq_p2, user='ed', stage_id=sid)
    ck('四-3 刪 P2(在兩版的群裡)⇒ 兩版的群都解除(各回報自己的 EOLR)', r.get('ok') and sorted(x['eolr'] for x in r['dissolved_groups']) == [60, 120] and groups_of(P3, M, sid, 120) == [] and groups_of(P3, M, sid, 60) == [], r)

    # ── 三 畫面:切 60↔120 ──
    P4 = os.path.join(tempfile.mkdtemp(prefix='pge4_'), 'd.db')
    db, migrate, M, sid = build(P4)
    db.model_save_ie_group(M, 120, SEG, ZONE, [1, 3], 5, stage_id=sid, user='ed')
    db.model_save_ie_group(M, 60, SEG, ZONE, [2, 4], 2, stage_id=sid, user='ed')
    rows_before = q(P4, 'select id, seq, part_name from model_ie_process where model_id=? order by id', M)
    srv, base = start(P4)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1700, 'height': 1000}).new_page(); pg.set_default_timeout(15000)
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (M, SEG), wait_until='domcontentloaded'); pg.wait_for_timeout(3500)
            T = 'table.zt[data-zone="%s"]' % ZONE
            order = lambda: pg.evaluate("(T)=>[...document.querySelectorAll(T+' tbody tr[data-seq]:not([data-newrow])')].map(tr=>+tr.dataset.seq)", T)
            o120 = order()
            pg.click('#eolr-60'); pg.wait_for_timeout(2500)
            o60 = order()
            pg.click('#eolr-120'); pg.wait_for_timeout(2500)
            o120b = order()
            ck('三-1 ★120 的畫面順序依 120 的群 [1,3]:1,3,2,4,5…', o120[:4] == [1, 3, 2, 4], o120)
            ck('三-2 ★切到 60 順序依 60 的群 [2,4]:1,2,4,3,5…(群的成員被拉到一起;和 120 的 1,3,2,4 不同 ⇒ 順序真的變了)', o60[:4] == [1, 2, 4, 3] and o60 != o120, o60)
            ck('三-3 總道數兩版相同(8),且切回 120 順序還原', len(o120) == len(o60) == 8 and sorted(o120) == sorted(o60) == list(range(1, 9)) and o120b == o120, (o120, o60, o120b))
            ck('三-4 工序本體一個位元都沒動(id/seq/名稱逐列相同,只有一份)', rows_before == q(P4, 'select id, seq, part_name from model_ie_process where model_id=? order by id', M)
               and q(P4, 'select distinct eolr from model_ie_process') == [(0,)])
            br.close()
    finally:
        stop(srv)

    # ── 五 紅向:群組讀取不分版(舊的共用行為)──
    P5 = os.path.join(tempfile.mkdtemp(prefix='pge5_'), 'e.db')
    db, migrate, M, sid = build(P5)
    db.model_save_ie_group(M, 120, SEG, ZONE, [1, 3], 5, stage_id=sid, user='ed')
    db.model_save_ie_group(M, 60, SEG, ZONE, [2, 4], 2, stage_id=sid, user='ed')
    orig = db.model_ie_groups

    def shared(conn, model_id, stage_id, segment=None, zone=None, eolr=None):
        return orig(conn, model_id, stage_id, segment, zone, eolr=None)       # 不分版:兩版的群全部回給畫面
    db.model_ie_groups = shared
    mech = None if db.model_ie_groups is not orig else 'model_ie_groups 沒被換掉'
    s60b = db.get_model_ie_sheet(M, 60, SEG, stage_id=sid)
    zr = next(z for z in s60b['zones'] if z['zone'] == ZONE)
    db.model_ie_groups = orig
    _gr = sorted(g['seqs'] for g in zr.get('groups', []))
    v = RF.judge('五 群組讀取不分版', '二-2.60', base_obs, [('二-2.60', _gr == [[2, 4]], _gr)], mech)
    print('  ' + v.line())
    ck('紅向框架判有效:五 群組讀取不分版', v.counted, v.why)
    ck('五 紅向:群組讀取不分版 ⇒ 60 的畫面會看到 120 的群(二-2 會翻紅)', sorted(g['seqs'] for g in zr.get('groups', [])) == [[1, 3], [2, 4]], zr.get('groups'))
    print('=' * 50)
    print('合併群組 per EOLR:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    print('紅向框架:' + RF.summary([v]))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
