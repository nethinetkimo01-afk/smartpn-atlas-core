# -*- coding: utf-8 -*-
"""工單 20261013 第一項(Jim 2026-10-13 11:44/11:45)+ 之前 A-3 的合計人數驗證,真瀏覽器:
  C-616 更正
    刪道(工序旁「×」):★不跳框,直接作業,列數真的減一(C-616 當時的缺陷是「跳框而且根本沒刪掉」)
    刪合併群內的道:★不跳框;同交易解除該群、剩餘各道顯示自己原本的實際人數(逐格 = 原值)、再刪這一道;訊息列說「已解除合併群 G1,各道恢復原本的實際人數」;不自動重算
    刪版本:★要跳框,指名刪哪一版、影響幾列、不可復原;取消 ⇒ 版本數不變;確認才刪
  A-3 合計人數:非數字、負數 ⇒ 擋,訊息對應當下操作;過程中訊息列不得出現與操作無關的訊息(例「已儲存 N 道」);API 直打也擋
  紅向(三條,工單 1-4):
    ① 刪版本拿掉確認 ⇒ 翻紅       ② 刪道加回確認 ⇒ 翻紅       ③ 解除合併後人數對不上原值 ⇒ 翻紅(+ 拿掉合計人數驗證 ⇒ -3 存得進去)
隔離:臨時庫 + 隔離 serve.py。  python test_confirm_delete_ui.py"""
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
PW = 'cdu2026xyz'
SEG, ZONE = 'stitching', '電腦針車'
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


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


def build(P):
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
    M = db.create_model('CDU-1', '確認鞋', 'mgr')['model_id']
    db.add_art_to_model(M, 'CDU-A', 60, 'mgr')
    uid = q(P, "select id from sys_users where username='ed'")[0][0]
    assert db.assign_model_to_user(M, uid).get('ok')
    sid = None
    for i in range(1, 9):
        r = db.upsert_model_ie_row(M, 120, SEG, ZONE, i, part_name='P%d' % i, normal_time=10 + i, allowance_pct=10,
                                   actual_operators=(i % 3) + 1, user='ed', stage_id=sid)      # 每道有自己的實際人數(原值)
        assert r.get('ok'), r
        sid = r.get('stage_id') or sid
    sid = sid or q(P, 'select id from model_ie_stage where model_id=?', M)[0][0]
    g = db.model_save_ie_group(M, 120, SEG, ZONE, [3, 4], 3, stage_id=sid, user='ed')
    assert g.get('ok'), g
    return db, M, sid, g['group_id']


def start(P, red=''):
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    env = dict(os.environ, ATLAS_DB=P, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    cmd = [sys.executable, '-u', os.path.join(ROOT, 'tools', '_red_server.py'), red] if red else [sys.executable, '-u', 'serve.py']
    srv = subprocess.Popen(cmd, cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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


def ac_map(P, M, sid):
    return {n: a for n, a in q(P, 'select p.part_name, a.actual_operators from model_ie_process p left join model_ie_row_actual a '
                               'on a.row_id=p.id and a.eolr=120 where p.model_id=? and p.stage_id=? and p.segment=? and p.zone=?', M, sid, SEG, ZONE)}


def run(mode=''):
    """mode: '' 正常;'delrow_confirm' 刪道加回確認(紅向②);'delstage_noconfirm' 刪版拿掉確認(紅向①);'baddissolve' 解除合併清掉人數(紅向③)。
    回 {檢查名: ok} 供紅向比對;正常模式同時印出 ✓/✗。"""
    out = {}
    obs = out.setdefault('__obs__', [])   # 紅向框架:(檢查名, ok, 被測行為的實際值)
    mech = out.setdefault('__mech__', [])

    def c(n, ok, d=''):
        out[n] = bool(ok)
        obs.append((n, bool(ok), d))
        if mode == '':
            ck(n, ok, d)
    P = os.path.join(tempfile.mkdtemp(prefix='cdu_'), 'a.db')
    db, M, sid, gid = build(P)
    srv, base = start(P, red=('baddissolve' if mode == 'baddissolve' else ''))
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1700, 'height': 1000}).new_page()
            pg.set_default_timeout(15000)
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (M, SEG), wait_until='domcontentloaded'); pg.wait_for_timeout(3500)
            def inject():       # 紅向的人為破壞;頁面 reload 之後要重打一次
                if mode == 'delrow_confirm':      # 紅向②:把確認框加回刪道
                    b0 = pg.evaluate("()=>String(window.deleteRowAt)")
                    pg.evaluate("""()=>{const o=window.deleteRowAt; window.deleteRowAt=async function(z,s){ if(!(await AtlasDialog.confirm({title:'刪除',message:'確定?'}))) return; return o(z,s); };}""")
                    if pg.evaluate("()=>String(window.deleteRowAt)") == b0:   # 機制層:換完必須不是原物件
                        mech.append('破壞沒下成功:window.deleteRowAt 換完仍是原函式')
                if mode == 'delstage_noconfirm':  # 紅向①:把刪版的確認拿掉(確認框一律自動答「是」且不顯示)
                    b0 = pg.evaluate("()=>String(AtlasDialog.confirm)")
                    pg.evaluate("()=>{AtlasDialog.confirm=()=>Promise.resolve(true);}")
                    if pg.evaluate("()=>String(AtlasDialog.confirm)") == b0:
                        mech.append('破壞沒下成功:AtlasDialog.confirm 換完仍是原函式')
            inject()
            pg.evaluate("""()=>{window.__msgs=[]; const m=document.getElementById('msg'); new MutationObserver(()=>{const t=m.textContent.trim(); if(t) window.__msgs.push(t)}).observe(m,{childList:true,characterData:true,subtree:true});}""")
            T = 'table.zt[data-zone="%s"]' % ZONE
            nrows = lambda: q(P, 'select count(*) from model_ie_process where model_id=? and stage_id=?', M, sid)[0][0]
            dlg_open = lambda: pg.locator('#atlas-dlg').count() > 0 and pg.locator('#atlas-dlg').is_visible()

            def red_ok():      # 紅向② 專用:加回去的確認框,記下它出現了之後按確定,讓後面的步驟能繼續
                seen = dlg_open()
                if seen and mode == 'delrow_confirm':
                    pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(1500)
                return seen
            # ── 刪道(普通道):不跳框,列數真的減一 ──
            n0 = nrows()
            pg.locator(T + ' tbody tr[data-seq="1"] button.btn-del').click(); pg.wait_for_timeout(1200)
            _seen = red_ok()
            c('C616-1 按「×」:不跳對話框', not _seen, {'跳框': _seen})
            c('C616-2 ★列數真的減一(%d→%d;C-616 當時的缺陷是「跳框而且根本沒刪掉」)' % (n0, n0 - 1), nrows() == n0 - 1, (nrows(), n0))
            c('C616-3 訊息列說「已刪除第 1 道(後面 7 道序號已重排)」', '已刪除第 1 道' in pg.locator('#msg').inner_text(), pg.locator('#msg').inner_text())
            c('C616-3b 那一道真的沒了(P1 不在庫裡)', 'P1' not in [r[0] for r in q(P, 'select part_name from model_ie_process where model_id=? and stage_id=?', M, sid)])
            # ── 刪合併群內的道:不跳框;群解除;各道恢復原值 ──
            gm = q(P, 'select seqs from model_ie_process_group where id=?', gid)[0][0]
            c('G-0 前提:P1 刪掉後群組隨之前移成 [2, 3]', _j.loads(gm) == [2, 3], gm)
            ac0 = ac_map(P, M, sid)
            n1 = nrows()
            pg.locator(T + ' tbody tr[data-seq="3"] button.btn-del').click(); pg.wait_for_timeout(1200)
            _seen = red_ok()
            c('G-1 刪合併群內的道:不跳對話框', not _seen, {'跳框': _seen})
            c('G-2 列數真的減一', nrows() == n1 - 1, (nrows(), n1))
            c('G-3 該群消失(兩張表都刪)', q(P, 'select count(*) from model_ie_process_group where id=?', gid)[0][0] == 0
              and q(P, 'select count(*) from model_ie_group_headcount where group_id=?', gid)[0][0] == 0)
            exp = {k: v for k, v in ac0.items() if k != 'P4'}
            c('G-4 ★剩餘各道的實際人數逐格 = 合併前的原值(DB)', ac_map(P, M, sid) == exp, (ac_map(P, M, sid), exp))
            seq_name = {s_: n_ for s_, n_ in q(P, 'select seq, part_name from model_ie_process where model_id=? and stage_id=? and segment=? and zone=?', M, sid, SEG, ZONE)}
            shown = pg.evaluate("""(T)=>{const o={}; document.querySelectorAll(T+' tbody tr[data-seq]:not([data-newrow])').forEach(tr=>{const a=tr.querySelector('input.ac'); o[tr.dataset.seq]=a?a.value:null}); return o}""", T)
            shown_by_name = {seq_name.get(int(k)): v for k, v in shown.items()}
            c('G-5 ★畫面上剩餘各道自己那一格也都顯示原值(沒有群組合併格)', all(str(shown_by_name.get(k)) == str(int(v)) for k, v in exp.items() if v is not None) and pg.locator('td[data-group-cell]').count() == 0, (shown_by_name, exp))
            m = pg.locator('#msg').inner_text()
            c('G-6 訊息列(不是對話框)說「已解除合併群 G1,各道恢復原本的實際人數」', '已解除合併群 G1' in m and '恢復原本的實際人數' in m, m)
            # ── A-3 合計人數 ──
            r = db.model_save_ie_group(M, 120, SEG, ZONE, [4, 5], 2, stage_id=sid, user='ed')
            gid2 = r['group_id']
            pg.reload(); pg.wait_for_timeout(3500)
            inject()
            pg.evaluate("""()=>{window.__msgs=[]; const m=document.getElementById('msg'); new MutationObserver(()=>{const t=m.textContent.trim(); if(t) window.__msgs.push(t)}).observe(m,{childList:true,characterData:true,subtree:true});}""")
            gi = pg.locator('input.ghc[data-ghc="%d"]' % gid2)
            for val, key, label in (('abc', '要填數字', '非數字'), ('-3', '不能是負數', '負數')):
                gi.click(); gi.press('Control+A'); gi.press_sequentially(val, delay=15); gi.press('Enter'); pg.wait_for_timeout(1500)
                mm = pg.locator('#msg').inner_text()
                c('A-3 合計人數打%s「%s」⇒ 擋,訊息對應當下操作(%s),且已還原' % (label, val, key), key in mm and val in mm and gi.input_value() == '2', (mm, gi.input_value()))
                c('A-3 打%s之後資料庫沒被改(仍是 2)' % label, q(P, 'select headcount from model_ie_group_headcount where group_id=?', gid2)[0][0] == 2.0)
            allm = pg.evaluate('()=>window.__msgs')
            c('A-3 ★整個過程訊息列沒有出現與操作無關的訊息(沒有任何「已儲存 N 道」)', not any('已儲存' in x for x in allm), allm)
            gi.click(); gi.press('Control+A'); gi.press_sequentially('7', delay=15); gi.press('Enter'); pg.wait_for_timeout(1500)
            c('A-3 對照:打合法的 7 ⇒ 存進去,訊息「已改為 7」', q(P, 'select headcount from model_ie_group_headcount where group_id=?', gid2)[0][0] == 7.0 and '已改為 7' in pg.locator('#msg').inner_text(), pg.locator('#msg').inner_text())
            # ── 刪版:要跳框 ──
            pg.click('#btn-save-as'); pg.wait_for_timeout(600)
            pg.fill('#atlas-dlg-input', '待刪的草稿'); pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(2500)
            nst = q(P, 'select count(*) from model_ie_stage where model_id=?', M)[0][0]
            pg.click('#btn-del-stage'); pg.wait_for_timeout(800)
            d = pg.locator('#atlas-dlg').inner_text() if dlg_open() else ''
            c('V-1 按「刪除這一版」⇒ 跳確認框,指名版本名、狀態、幾道資料、不可復原', '待刪的草稿' in d and '草稿' in d and '道資料' in d and '不可復原' in d, d)
            _nv = q(P, 'select count(*) from model_ie_stage where model_id=?', M)[0][0]
            c('V-2 確認框開著時版本還在', _nv == nst, {'版本數': _nv, '原': nst})
            if dlg_open():
                pg.click('#atlas-dlg-cancel'); pg.wait_for_timeout(500)
                c('V-3 取消 ⇒ 版本數不變', q(P, 'select count(*) from model_ie_stage where model_id=?', M)[0][0] == nst)
                pg.click('#btn-del-stage'); pg.wait_for_timeout(600)
                pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(2000)
            else:
                c('V-3 取消 ⇒ 版本數不變(沒有框可取消)', False, '沒有確認框')
            c('V-4 確認 ⇒ 才刪', q(P, 'select count(*) from model_ie_stage where model_id=?', M)[0][0] == nst - 1)
            br.close()
        if mode == '':
            rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': 'ed', 'password': PW}).encode())
            with urllib.request.urlopen(rq) as f:
                ckie = (f.getheader('Set-Cookie') or '').split(';')[0]

            def call(method, path, body):
                rq = urllib.request.Request(base + path, method=method, data=_j.dumps(body).encode(), headers={'Content-Type': 'application/json', 'Cookie': ckie})
                try:
                    with urllib.request.urlopen(rq) as f:
                        return f.status, _j.loads(f.read().decode() or '{}')
                except urllib.error.HTTPError as ex:
                    return ex.code, _j.loads(ex.read().decode() or '{}')
            for val, key in ((-3, '不能是負數'), ('abc', '要填數字')):
                st, j = call('PATCH', '/api/model/%d/ie_group/%d' % (M, gid2), {'eolr': 120, 'headcount': val})
                c('A-3 API 直打合計人數 %r ⇒ 400,訊息「%s」' % (val, key), st == 400 and key in j.get('error', ''), (st, j))
            st, j = call('POST', '/api/model/%d/ie_group' % M, {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seqs': [6, 7], 'headcount': -1, 'stage_id': sid})
            c('A-3 API 直打「建群組」帶負數人數 ⇒ 400', st == 400 and '不能是負數' in j.get('error', ''), (st, j))
    finally:
        stop(srv)
    return out


def _verdict(name, target, base, r):
    v = RF.judge(name, target, RF.observations(base['__obs__']), r['__obs__'], '; '.join(r['__mech__']) or None)
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


def main():
    base = run('')
    # 紅向三條(工單 1-4)
    V1 = 'V-1 按「刪除這一版」⇒ 跳確認框,指名版本名、狀態、幾道資料、不可復原'
    C1 = 'C616-1 按「×」:不跳對話框'
    G4 = 'G-4 ★剩餘各道的實際人數逐格 = 合併前的原值(DB)'
    r = run('delstage_noconfirm')
    v = _verdict('紅向① 刪版本拿掉確認', V1, base, r)
    ck('紅向① 刪版本拿掉確認 ⇒ 「跳確認框」那幾條翻紅(V-1)', r.get(V1) is False and v.counted, (v.state, v.why))
    r = run('delrow_confirm')
    v = _verdict('紅向② 刪道加回確認', C1, base, r)
    ck('紅向② 刪道加回確認 ⇒ 「不跳框」翻紅(C616-1)', r.get(C1) is False and v.counted, (v.state, v.why))
    r = run('baddissolve')     # 破壞在另一個行程(tools/_red_server.py baddissolve),機制層只能靠行為層觀測值判
    v = _verdict('紅向③ 解除合併時清掉人數', G4, base, r)
    ck('紅向③ 解除合併後人數對不上原值 ⇒ 逐格比對翻紅(G-4)', r.get(G4) is False and v.counted, (v.state, v.why))
    P2 = os.path.join(tempfile.mkdtemp(prefix='cdu2_'), 'b.db')
    db, M2, sid2, gid_ = build(P2)
    hc = lambda: q(P2, 'select headcount from model_ie_group_headcount where group_id=?', gid_)[0][0]
    # 紅向框架:正向(驗證還在)先取一次觀測值 —— 同一顆函式、同一筆 -3
    r0 = db.model_update_ie_group(M2, gid_, 120, -3, user='ed')
    b4 = [('A3-db', not r0.get('ok') and hc() != -3.0, (r0.get('ok'), hc()))]
    _orig_hp = db._headcount_problem
    db._headcount_problem = lambda h: None
    mech4 = None if db._headcount_problem is not _orig_hp else '破壞沒下成功:db._headcount_problem 換完仍是原物件'
    r = db.model_update_ie_group(M2, gid_, 120, -3, user='ed')
    v = RF.judge('紅向④ 拿掉合計人數驗證', 'A3-db', RF.observations(b4), [('A3-db', not r.get('ok') and hc() != -3.0, (r.get('ok'), hc()))], mech4)
    VERDICTS.append(v); print('  ' + v.line())
    ck('紅向④ 拿掉合計人數驗證 ⇒ -3 又存得進去(證明 A-3 的 400 不是永遠綠)', r.get('ok') is True and hc() == -3.0 and v.counted, (r, v.state))
    print('=' * 50)
    print('紅向框架:' + RF.summary(VERDICTS))
    print('C-616 更正(刪道/群組內刪道/刪版)與合計人數驗證:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
