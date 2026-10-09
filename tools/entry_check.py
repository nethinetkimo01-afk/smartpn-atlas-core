# -*- coding: utf-8 -*-
"""IE 表頁簽「帳號管理」入口自驗(中樞 2026-10-08 裁):四個角色各登入一次。
  admin / manager:在 IE 表頁簽看得到、點得進去(進到帳號管理頁);
  editor / viewer:入口節點數 0(從 DOM 拿掉,不是 display:none),直打 API(/api/users GET、POST)回 403,直開 /admin/users 也被擋。
在【演練複本】上跑(tools/rehearsal.py),不動 5140。截圖:D:\\smartpn-datacenter\\DC\\5_產出\\更新包\\帳號管理入口_自驗\\
用法:python tools\\entry_check.py
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402

OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\帳號管理入口_自驗'
os.makedirs(OUT, exist_ok=True)
RES = []


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:300]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))


def api(pg, method, path, body=None):
    return pg.evaluate("""async([m,p,b])=>{const r=await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined});
        let j=null;try{j=await r.json()}catch(e){} return {s:r.status,j:j}}""", [method, path, body])


def main():
    with Rehearsal() as rh, sync_playwright() as p:
        base = rh.base
        br = p.chromium.launch()

        def login(user, pw):
            pg = br.new_page(viewport={'width': 1500, 'height': 900})
            pg.on('dialog', lambda d: d.accept())
            pg.goto(base + '/login')
            pg.locator('#username').fill(user)
            pg.locator('#password').fill(pw)
            pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|change-password)'), timeout=20000)
            pg.wait_for_load_state('networkidle')
            return pg

        def nodes(pg):
            """所有 frame 裡 #btn-account-admin 的節點數與是否可見"""
            n = vis = 0
            for fr in pg.frames:
                try:
                    c = fr.locator('#btn-account-admin')
                    k = c.count()
                    n += k
                    if k and c.first.is_visible():
                        vis += 1
                except Exception:
                    pass
            return n, vis

        def ie_tab(pg):
            pg.goto(base + '/app#ie')
            pg.wait_for_load_state('networkidle')
            pg.wait_for_timeout(2500)

        # 建四個角色(在複本上;密碼走正式的改密碼流程)
        pa = login('admin', 'sim2026')
        r = api(pa, 'POST', '/api/users', {'username': 'ent_mgr', 'display_name': 'EntMgr', 'role': 'manager', 'password': 'Tmp-Mgr-9001'})
        ck('S0a', '複本上 admin 建 manager 成功', r['s'] == 200, r)
        pm = login('ent_mgr', 'Tmp-Mgr-9001')
        r = api(pm, 'POST', '/api/me/password', {'old_password': 'Tmp-Mgr-9001', 'new_password': 'Mgr-Own-Pass-9001'})
        ck('S0b', 'manager 首次改密碼成功', r['s'] == 200, r)
        r1 = api(pm, 'POST', '/api/users', {'username': 'ent_ed', 'display_name': 'EntEd', 'role': 'data_entry', 'password': 'Tmp-Ed-9002'})
        r2 = api(pm, 'POST', '/api/users', {'username': 'ent_vw', 'display_name': 'EntVw', 'role': 'read_only', 'password': 'Tmp-Vw-9003'})
        ck('S0c', 'manager 建 editor 與 viewer 成功', r1['s'] == 200 and r2['s'] == 200, (r1, r2))
        pe = login('ent_ed', 'Tmp-Ed-9002')
        api(pe, 'POST', '/api/me/password', {'old_password': 'Tmp-Ed-9002', 'new_password': 'Ed-Own-Pass-9002'})
        pv = login('ent_vw', 'Tmp-Vw-9003')
        api(pv, 'POST', '/api/me/password', {'old_password': 'Tmp-Vw-9003', 'new_password': 'Vw-Own-Pass-9003'})

        # 重新用改好的密碼各登入一次
        pa.close(); pm.close(); pe.close(); pv.close()
        who = [('admin', 'sim2026'), ('ent_mgr', 'Mgr-Own-Pass-9001'), ('ent_ed', 'Ed-Own-Pass-9002'), ('ent_vw', 'Vw-Own-Pass-9003')]
        for name, pw in who:
            pg = login(name, pw)
            me = api(pg, 'GET', '/api/me')['j']['user']['role']
            ie_tab(pg)
            n, vis = nodes(pg)
            gu = api(pg, 'GET', '/api/users')['s']
            pu = api(pg, 'POST', '/api/users', {'username': 'zz_' + name, 'display_name': 'x', 'role': 'read_only', 'password': 'Zz-Pass-12345'})['s']
            pg.screenshot(path=os.path.join(OUT, '%s_%s_IE表頁簽.png' % (name, me)), full_page=False)
            if me in ('admin', 'manager'):
                ck('E-%s' % me, '%s:IE 表頁簽看得到「帳號管理」(節點 %d、可見 %d)、API GET /api/users=%d' % (me, n, vis, gu), n == 1 and vis == 1 and gu == 200, (n, vis, gu))
                # 點進去
                clicked = False
                for fr in pg.frames:
                    c = fr.locator('#btn-account-admin')
                    if c.count() and c.first.is_visible():
                        c.first.click()
                        clicked = True
                        break
                pg.wait_for_function("()=>[...document.querySelectorAll('iframe')].some(f=>/admin\/users/.test(f.contentWindow.location.href)) || /admin\/users/.test(location.href)", timeout=15000)
                pg.wait_for_timeout(2500)
                target = [fr for fr in pg.frames if '/admin/users' in fr.url]
                pg.screenshot(path=os.path.join(OUT, '%s_%s_點進去的帳號管理頁.png' % (name, me)), full_page=False)
                ck('E-%s-go' % me, '%s:點下去進到帳號管理頁(網址 /admin/users、頁面有「系統帳號管理」)' % me,
                   clicked and bool(target) and target[0].locator('text=系統帳號管理').count() > 0, (clicked, [f.url for f in pg.frames]))
            else:
                ck('E-%s' % me, '%s:IE 表頁簽入口節點數 0(從 DOM 拿掉)、GET /api/users=%d、POST /api/users=%d' % (me, gu, pu), n == 0 and gu == 403 and pu == 403, (n, vis, gu, pu))
                pg.goto(base + '/admin/users')
                pg.wait_for_load_state('networkidle')
                body = pg.inner_text('body')
                ck('E-%s-page' % me, '%s:直開 /admin/users 看不到帳號管理頁' % me, '系統帳號管理' not in body, body[:80])
            pg.close()
        br.close()
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('帳號管理入口自驗:共 %d 條,通過 %d,沒過 %d;截圖在 %s' % (len(RES), len(RES) - len(bad), len(bad), OUT))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
