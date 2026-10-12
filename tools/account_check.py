# -*- coding: utf-8 -*-
"""帳號管理七步自驗(規格書修正單_20261007_帳號管理 第四節 (a)~(g);(h) 上線清理這輪不做)。

在【演練複本】上跑(tools/rehearsal.py:複製庫 → 起臨時站 → 跑完關站刪複本),不動 5140 的帳號與資料。
每步截圖到 D:\\smartpn-datacenter\\DC\\5_產出\\更新包\\帳號管理_自驗\\。
用法:python tools\\account_check.py
"""
import json
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402

OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\帳號管理_自驗'
os.makedirs(OUT, exist_ok=True)
RES = []
PW = {'mgr_new': 'Tmp-Mgr-1001', 'ed_new': 'Tmp-Ed-2002', 'vw_new': 'Tmp-Vw-3003', 'agent_a': 'Tmp-Agt-4004'}
RESET_PW = 'Reset-Vw-5005'
NEW_PW = {'mgr_new': 'Mgr-Own-Pass-77', 'agent_a': 'Agt-Own-Pass-88'}


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:300]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))


class S:
    base = ''
    db = ''


def shot(pg, name):
    pg.screenshot(path=os.path.join(OUT, name + '.png'), full_page=True)


def login_ui(br, user, pw, w=1500, h=950):
    pg = br.new_page(viewport={'width': w, 'height': h})
    pg.on('dialog', lambda d: d.accept())
    pg.goto(S.base + '/login')
    pg.locator('#username').fill(user)
    pg.locator('#password').fill(pw)
    pg.keyboard.press('Enter')
    pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)
    pg.wait_for_load_state('networkidle')
    return pg


def api(pg, method, path, body=None):
    return pg.evaluate("""async([m,p,b])=>{const r=await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined});
        let j=null;try{j=await r.json()}catch(e){} return {s:r.status,j:j}}""", [method, path, body])


def q(sql, *a):
    c = sqlite3.connect('file:' + S.db.replace(chr(92), '/') + '?mode=ro', uri=True)
    try:
        return c.execute(sql, a).fetchall()
    finally:
        c.close()


def add_buttons(pg):
    pg.goto(S.base + '/admin/users')
    pg.wait_for_selector('#add-btns button', timeout=8000)
    pg.wait_for_timeout(500)
    return pg.evaluate("[...document.querySelectorAll('#add-btns button')].map(b=>b.innerText.trim())")


def create_via_ui(pg, label, username, display, pw):
    pg.locator('#add-btns button', has_text=label).click()
    pg.locator('#f-username').fill(username)
    pg.locator('#f-displayname').fill(display)
    pg.locator('#f-password').fill(pw)
    return pg


def save_modal(pg):
    pg.locator('#modal .btn-primary').click()
    pg.wait_for_timeout(1200)


def main():
    with Rehearsal() as rh, sync_playwright() as p:
        S.base, S.db = rh.base, rh.db
        br = p.chromium.launch()
        # ───────── (a) admin ─────────
        pa = login_ui(br, 'admin', 'sim2026')
        btns = add_buttons(pa)
        ck('a1', 'admin 看得到「建主管」「建agent」,看不到建編輯員/唯讀/管理員的入口', '+ 建主管' in btns and '+ 建agent' in btns and not any(x in ''.join(btns) for x in ('編輯員', '唯讀', '管理員')), btns)
        shot(pa, 'a1_admin看到的建帳入口')
        create_via_ui(pa, '建主管', 'mgr_new', '新主管', PW['mgr_new'])
        shot(pa, 'a2_admin建主管_填寫中')
        save_modal(pa)
        ck('a2', 'admin 建一個 manager 成功(清單出現、庫裡 role=manager、must_change=1、建立者=admin)',
           q("SELECT role,must_change_password,created_by FROM sys_users WHERE username='mgr_new'") == [('manager', 1, 'admin')]
           and pa.evaluate("document.getElementById('tbody').innerText.includes('mgr_new')"), q("SELECT role,must_change_password,created_by FROM sys_users WHERE username='mgr_new'"))
        shot(pa, 'a3_admin建主管後')
        for role in ('data_entry', 'read_only', 'admin'):
            r = api(pa, 'POST', '/api/users', {'username': 'x_' + role, 'display_name': 'x', 'role': role, 'password': 'Tmp-Zzz-9009'})
            ck('a3-' + role, 'admin 直打 API 建 %s → 403' % role, r['s'] == 403, r)
        # ───────── (b) manager ─────────
        pm = login_ui(br, 'manager', 'sim2026')
        btns = add_buttons(pm)
        ck('b1', 'manager 看得到「建編輯員」「建唯讀」,沒有建主管/建agent/建管理員', '+ 建編輯員' in btns and '+ 建唯讀' in btns and not any(x in ''.join(btns) for x in ('主管', 'agent', '管理員')), btns)
        shot(pm, 'b1_manager看到的建帳入口')
        create_via_ui(pm, '建編輯員', 'ed_new', '新編輯', PW['ed_new'])
        save_modal(pm)
        create_via_ui(pm, '建唯讀', 'vw_new', '新唯讀', PW['vw_new'])
        save_modal(pm)
        got = q("SELECT username,role,created_by FROM sys_users WHERE username IN ('ed_new','vw_new') ORDER BY username")
        ck('b2', 'manager 建 editor、建 viewer 成功', got == [('ed_new', 'data_entry', 'manager'), ('vw_new', 'read_only', 'manager')], got)
        shot(pm, 'b2_manager建編輯員與唯讀後')
        for role in ('manager', 'agent', 'admin'):
            r = api(pm, 'POST', '/api/users', {'username': 'y_' + role, 'display_name': 'y', 'role': role, 'password': 'Tmp-Zzz-9009'})
            ck('b3-' + role, 'manager 直打 API 建 %s → 403' % role, r['s'] == 403, r)
        lst = api(pm, 'GET', '/api/users')['j']['users']
        ck('b4', 'manager 的帳號清單只含自己權責內的(編輯員、唯讀),看不到 manager/admin/agent', all(u['role'] in ('data_entry', 'read_only') for u in lst), sorted({u['role'] for u in lst}))
        # ───────── (c) editor / viewer ─────────
        for role in ('editor', 'viewer'):
            pg = login_ui(br, role, 'sim2026')
            resp = pg.goto(S.base + '/admin/users')
            ck('c1-' + role, '%s 開帳號管理頁 → 403「你沒有權限」' % role, resp.status == 403 and '你沒有權限' in pg.inner_text('body'), resp.status)
            shot(pg, 'c1_%s開帳號管理頁' % role)
            pg.goto(S.base + '/ie-list')
            pg.wait_for_timeout(2000)
            ck('c2-' + role, '%s 的 IE 總表上沒有任何帳號管理入口' % role, pg.evaluate("[...document.querySelectorAll('a,button')].filter(e=>/帳號管理|admin\\/users/.test((e.innerText||'')+(e.getAttribute('href')||'')+(e.getAttribute('onclick')||''))).length") == 0, '')
            for m, path, body in (('GET', '/api/users', None), ('POST', '/api/users', {'username': 'zz1', 'display_name': 'z', 'role': 'read_only', 'password': 'Tmp-Zzz-9009'}),
                                  ('GET', '/api/account_log', None), ('POST', '/api/users/1/reset_password', {'new_password': 'Tmp-Zzz-9009'}), ('PUT', '/api/users/1', {'active': 0})):
                r = api(pg, m, path, body)
                ck('c3-%s-%s%s' % (role, m, path), '%s 直打 %s %s → 403' % (role, m, path), r['s'] == 403, r['s'])
            pg.close()
        # ───────── (d) agent ─────────
        create_via_ui(pa, '建agent', 'agent_a', '查詢用agent', PW['agent_a'])
        save_modal(pa)
        ck('d1', '只有 admin 建得出 agent(建成;庫裡 role=agent、建立者=admin)', q("SELECT role,created_by FROM sys_users WHERE username='agent_a'") == [('agent', 'admin')], q("SELECT role,created_by FROM sys_users WHERE username='agent_a'"))
        shot(pa, 'd1_admin建agent後')
        ck('d2', 'manager 直打 API 建 agent → 403(見 b3-agent)', any(r[0] == 'b3-agent' and r[2] for r in RES), '')
        pg = login_ui(br, 'agent_a', PW['agent_a'])       # 首次登入 → 強制改密碼
        pg.fill('#old', PW['agent_a'])
        pg.fill('#new1', NEW_PW['agent_a'])
        pg.fill('#new2', NEW_PW['agent_a'])
        pg.click('#btn')
        pg.wait_for_timeout(1800)
        pag = login_ui(br, 'agent_a', NEW_PW['agent_a'])
        r_read = api(pag, 'GET', '/api/ie_model_list')
        r_write = api(pag, 'POST', '/api/model/%d/review/submit' % rh.model, {})
        r_users = api(pag, 'GET', '/api/users')
        ck('d3', 'agent 登入後可讀(IE 總表 200)、不能寫(送審 403)、不能管帳號(403)', r_read['s'] == 200 and r_write['s'] == 403 and r_users['s'] == 403, (r_read['s'], r_write['s'], r_users['s']))
        qr = {n: api(pg_, 'POST', '/api/agent/query', {'q': 'x'})['s'] for n, pg_ in (('admin', pa), ('manager', pm), ('agent', pag))}
        ck('d4', 'agent 查詢功能只有 admin 用得了:admin 用得了(200;雛形:本機查詢、不接 API)、manager 與 agent 一律 403', qr == {'admin': 200, 'manager': 403, 'agent': 403}, qr)
        pa.goto(S.base + '/admin/users')
        pa.wait_for_timeout(800)
        shot(pa, 'd2_admin清單含agent')
        # ───────── (e) 停用 ─────────
        # 前提夾具:『停用時 editor 已有編輯記錄』——清空重匯後來源庫裡沒有任何 editor 的編輯記錄,所以在演練複本上明確造一筆(複本專用)
        _c = sqlite3.connect(S.db, timeout=30)
        _c.execute("UPDATE model_ie_process SET updated_by='editor' WHERE id=(SELECT id FROM model_ie_process WHERE model_id=? ORDER BY id LIMIT 1)", (rh.model,))
        _c.commit(); _c.close()
        n_before = q("SELECT COUNT(*) FROM model_ie_process WHERE updated_by='editor'")[0][0]
        ids_before = q("SELECT id FROM sys_users WHERE username='editor'")
        pe = login_ui(br, 'editor', 'sim2026')            # 已登入的 editor(之後被停用)
        ck('e0', '停用前:editor 有 %d 筆編輯記錄、能登入' % n_before, n_before > 0 and api(pe, 'GET', '/api/me')['j'].get('ok') is True, n_before)
        pm.goto(S.base + '/admin/users')
        pm.wait_for_selector('#tbody tr')
        pm.locator('#tbody tr').filter(has=pm.get_by_text('editor', exact=True)).first.locator('button', has_text='停用').click()      # 帳號名完全相同的那一列(清空重匯後還有 editor01 等遷移帳號,不能用「文字含 editor」)
        pm.wait_for_selector('#atlas-dlg-ok')
        shot(pm, 'e1_manager停用editor_確認框')
        pm.click('#atlas-dlg-ok')
        pm.wait_for_timeout(1500)
        shot(pm, 'e2_停用後清單')
        row = q("SELECT active FROM sys_users WHERE username='editor'")
        ck('e1', '停用 editor:帳號還在、active=0', row == [(0,)] and q("SELECT id FROM sys_users WHERE username='editor'") == ids_before, row)
        fresh = login_fail(br, 'editor', 'sim2026')
        ck('e2', '被停用的 editor 登不進去(重新登入 401)', fresh == 401, fresh)
        me_old = api(pe, 'GET', '/api/ie_model_list')
        ck('e3', '被停用時已登入中的 editor,下一個請求也被擋(401)', me_old['s'] == 401, me_old['s'])
        n_after = q("SELECT COUNT(*) FROM model_ie_process WHERE updated_by='editor'")[0][0]
        ck('e4', '他先前的編輯記錄照原樣還在(筆數不變、仍署名 editor)', n_after == n_before, (n_before, n_after))
        r = api(pm, 'DELETE', '/api/users/%d' % ids_before[0][0])
        ck('e5', '帳號不得刪除:DELETE → 403', r['s'] == 403, r)
        ck('e6', '清單上 editor 仍在、標「停用」', pm.evaluate("(()=>{const t=[...document.querySelectorAll('#tbody tr')].find(r=>/editor/.test(r.innerText)&&!/s7ed2/.test(r.innerText));return !!t&&t.innerText.includes('停用')})()"), '')
        # ───────── (f) 首次登入強制改密碼 / 看不到密碼 ─────────
        pn = login_ui(br, 'mgr_new', PW['mgr_new'])
        ck('f1', '新帳號首次登入被導到「請先修改密碼」頁', '/change-password' in pn.url, pn.url)
        shot(pn, 'f1_首次登入被強制改密碼')
        pn.goto(S.base + '/ie-list')
        pn.wait_for_timeout(800)
        ck('f2', '沒改密碼前想去別頁會被擋回改密碼頁', '/change-password' in pn.url, pn.url)
        rr = api(pn, 'GET', '/api/ie_model_list')
        ck('f3', '沒改密碼前打 API 也被擋(403 並指名要先改密碼)', rr['s'] == 403 and (rr['j'] or {}).get('must_change_password') is True, rr)
        bad = api(pn, 'POST', '/api/me/password', {'old_password': PW['mgr_new'], 'new_password': 'sim2026'})
        ck('f4', '改成太好猜的密碼(sim2026)被拒', bad['s'] == 400, bad)
        same = api(pn, 'POST', '/api/me/password', {'old_password': PW['mgr_new'], 'new_password': PW['mgr_new']})
        ck('f5', '新密碼與舊的一樣被拒', same['s'] == 400, same)
        pn.goto(S.base + '/change-password')
        pn.fill('#old', PW['mgr_new'])
        pn.fill('#new1', NEW_PW['mgr_new'])
        pn.fill('#new2', NEW_PW['mgr_new'])
        pn.click('#btn')
        pn.wait_for_timeout(2200)
        ok_api = api(pn, 'GET', '/api/ie_model_list')
        ck('f6', '正確改完密碼後就能正常使用', ok_api['s'] == 200 and q("SELECT must_change_password FROM sys_users WHERE username='mgr_new'") == [(0,)], ok_api['s'])
        ck('f7', '舊(暫時)密碼不能再登入、新密碼可以', login_fail(br, 'mgr_new', PW['mgr_new']) == 401 and login_fail(br, 'mgr_new', NEW_PW['mgr_new']) == 200, '')
        # 重設
        pm.goto(S.base + '/admin/users')
        pm.wait_for_selector('#tbody tr')
        pm.locator('#tbody tr', has_text='vw_new').first.locator('button', has_text='重設密碼').click()
        pm.fill('#reset-pw', RESET_PW)
        shot(pm, 'f2_manager重設密碼_輸入暫時密碼')
        pm.click('#reset-modal .btn-primary')
        pm.wait_for_timeout(1200)
        ck('f8', 'manager 重設 viewer 的密碼:舊暫時密碼失效、新暫時密碼可登入且被要求再改一次',
           login_fail(br, 'vw_new', PW['vw_new']) == 401 and login_fail(br, 'vw_new', RESET_PW) == 200 and q("SELECT must_change_password FROM sys_users WHERE username='vw_new'") == [(1,)], '')
        # 看不到密碼:頁面文字、API 回傳、庫裡
        secrets = list(PW.values()) + [RESET_PW] + list(NEW_PW.values())
        leaks = []
        for who, pg_ in (('admin', pa), ('manager', pm)):
            pg_.goto(S.base + '/admin/users')
            pg_.wait_for_timeout(1200)
            html = pg_.content()
            for sct in secrets:
                if sct in html:
                    leaks.append((who, '頁面', sct))
            for path in ('/api/users', '/api/account_log'):
                txt = json.dumps(api(pg_, 'GET', path)['j'], ensure_ascii=False)
                for sct in secrets:
                    if sct in txt:
                        leaks.append((who, path, sct))
                if _bad_keys(api(pg_, 'GET', path)['j']):   # 只看【欄位名】:must_change_password 只是『要不要改』的旗標;記錄裡的動作名稱(reset_password)是值,不是密碼
                    leaks.append((who, path, '欄位名含 password/hash'))
        shot(pa, 'f3_admin畫面上沒有任何密碼')
        hashes = [r[0] for r in q("SELECT password_hash FROM sys_users WHERE username IN ('mgr_new','ed_new','vw_new','agent_a')")]
        ck('f9', 'admin / manager 的畫面與 API 任何地方都看不到密碼;庫裡存的是加鹽雜湊(pbkdf2$…),不是明文', not leaks and all(h.startswith('pbkdf2$') for h in hashes) and not any(s_ in h for h in hashes for s_ in secrets), leaks or hashes)
        # ───────── (g) 記錄 ─────────
        pa.goto(S.base + '/admin/users')
        pa.wait_for_timeout(1500)
        shot(pa, 'g1_admin看到的帳號操作記錄')
        pm.goto(S.base + '/admin/users')
        pm.wait_for_timeout(1500)
        shot(pm, 'g2_manager看到的帳號操作記錄')
        la = api(pa, 'GET', '/api/account_log')['j']['log']
        lm = api(pm, 'GET', '/api/account_log')['j']['log']
        have = {(x['actor'], x['action'], x['target']) for x in la}
        want = {('admin', 'create', 'mgr_new'), ('admin', 'create', 'agent_a'), ('manager', 'create', 'ed_new'), ('manager', 'create', 'vw_new'),
                ('manager', 'disable', 'editor'), ('manager', 'reset_password', 'vw_new'), ('mgr_new', 'change_own_password', 'mgr_new')}
        ck('g1', 'admin 查得到:誰建了誰、誰停用了誰、誰重設了誰的密碼(七筆都在)', want <= have, sorted(want - have))
        ck('g2', 'manager 只看得到自己權責範圍內的記錄(對象只有編輯員/唯讀;看不到建主管、建 agent)',
           lm and all(x['target_role'] in ('data_entry', 'read_only') for x in lm) and ('admin', 'create', 'mgr_new') not in {(x['actor'], x['action'], x['target']) for x in lm}, sorted({x['target_role'] for x in lm}))
        ck('g3', '記錄每筆都有時間', all(x['at'] for x in la), '')
        # ───────── 緊急:admin 忘記密碼(寫進 備份與還原.md 的程序,在演練複本上真跑一次) ─────────
        import subprocess
        env = dict(os.environ, ATLAS_DB=S.db, ATLAS_ADMIN_NEW_PW='Admin-Emerg-9090', PYTHONIOENCODING='utf-8',
                   ATLAS_BACKUP_SHARE=r'\\172.16.1.222\沒有這個分享_自驗\x')     # 演練:共享指到不存在的地方,不污染真的共享備份夾
        r = subprocess.run([sys.executable, os.path.join(HERE, '..', 'flask_backend', 'reset_admin_password.py')], capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=120)
        ck('x1', '緊急程序跑完回報 [OK],且先備份了(備份檔存在)', r.returncode == 0 and '[OK]' in r.stdout and '已先備份' in r.stdout, (r.stdout + r.stderr)[-300:])
        ck('x2', 'admin 的舊密碼(sim2026)不能登入、新密碼可以', login_fail(br, 'admin', 'sim2026') == 401 and login_fail(br, 'admin', 'Admin-Emerg-9090') == 200, '')
        ck('x3', '緊急重設留了記錄(誰:安裝程序;對誰:admin)', q("SELECT actor,action,target FROM account_log WHERE action='admin_password_emergency_reset'") == [('安裝程序', 'admin_password_emergency_reset', 'admin')], '')
        br.close()
    ck('z', '演練複本用完已刪', not os.path.exists(rh.dir), rh.dir)
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('帳號管理自驗:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


def _bad_keys(o):
    """遞迴找 JSON 裡名字像密碼/雜湊的【欄位】(不含 must_change_password 這個旗標)。"""
    out = []
    if isinstance(o, dict):
        for k, v in o.items():
            if re.search(r'pass|hash|pwd', k, re.I) and k != 'must_change_password':
                out.append(k)
            out += _bad_keys(v)
    elif isinstance(o, list):
        for v in o:
            out += _bad_keys(v)
    return out


def login_fail(br, user, pw):
    """用新的瀏覽器分頁 API 登入,回 HTTP 狀態(200 成功 / 401 失敗)。"""
    pg = br.new_page()
    try:
        pg.goto(S.base + '/login')
        return api(pg, 'POST', '/api/login', {'username': user, 'password': pw})['s']
    finally:
        pg.close()


if __name__ == '__main__':
    main()
