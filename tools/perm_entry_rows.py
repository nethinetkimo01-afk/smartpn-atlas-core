# -*- coding: utf-8 -*-
"""權限總表 第三節 第三層(入口節點數)· 逐列版:把權限總表指名的入口,用【固定 id 選擇器】在真瀏覽器逐角色數節點。
(tools/perm_entry_matrix.py 是「從事件碼解寫入端點」的掃描法,對『按鈕只開對話框、寫入在對話框裡才發生』的頁抓不到;
本檔補它:選擇器取自 ie_list.html / models.html / ie_interface.html 實際存在的 id,期望值取自 權限總表 的列。)
演練複本 + 真登入;不碰 5140/129;不改程式。輸出 rows.json,並由 perm_entry_report.py 併進 結果.md。"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402

OUT = os.environ.get('PERM_OUT') or r'D:\smartpn-datacenter\DC\5_產出\更新包\權限第三層_入口節點_20261014'
PW = 'sim2026'
AGPW = 'sim2026xx'
ALL = {'admin', 'manager', 'editor', 'viewer', 'agent'}
ROLES = ['admin', 'manager', 'editor', 'viewer', 'agent']
# (頁名, 路徑, 選擇器, 說明, 權限總表列, 該列「可」的角色)
SPEC = [
    ('ie_list', '/ie-list', '#btn-new-shoe', '＋ 新增鞋型', '第 24 列', {'manager'}),
    ('ie_list', '/ie-list', '#btn-export', '產能導出(IE 匯出)', '第 35 列', ALL),
    ('ie_list', '/ie-list', '#btn-review-queue', '審核佇列', '第 22 列', {'manager'}),
    ('ie_list', '/ie-list', '#btn-review-hist', '審核記錄', '第 2 列(看得到)', ALL),
    ('ie_list', '/ie-list', '#btn-machine-admin', '機器名稱(看清單)', '第 34 列', ALL),
    ('ie_list', '/ie-list', '#btn-account-admin', '帳號管理', '第 27 列', {'admin', 'manager'}),
    ('ie_list', '/ie-list', '#btn-summary-import', '匯入導入表', '第 38 列', {'admin', 'manager'}),
    ('ie_list', '/ie-list', '#btn-summary-log', '匯入記錄', '第 38 列', {'admin', 'manager'}),
    ('ie_list', '/ie-list', '#btn-update', '更新鍵', '第 31 列', {'manager'}),
    ('models', '/models', '#btn-add-shoe', '＋ 新增鞋型', '第 24 列', {'manager'}),
    ('models', '/models', '#card-new', '新增鞋型卡', '第 24 列', {'manager'}),
    ('ie_interface', '/ie', '#btn-new-model', '建鞋型', '第 24 列', {'manager'}),
    ('ie_interface', '/ie', '#btn-new-modelkey', '建 Model', '第 24 列', {'manager'}),
    ('ie_interface', '/ie', '#btn-model-manage', 'Model 管理', '第 24 列', {'manager'}),
    ('ie_interface', '/ie', '#btn-batch-transfer', '批次移轉 ART', '第 24 列', {'manager'}),
    ('ie_interface', '/ie', '#btn-review-queue', '審核佇列', '第 22 列', {'manager'}),
    ('ie_interface', '/ie', '#btn-admin-users', '帳號管理', '第 27 列', {'admin', 'manager'}),
    ('ie_interface', '/ie', '#btn-equip-types', '設備種類(類推同第 34 列)', '第 34 列(類推)', {'admin', 'manager'}),
    ('ie_interface', '/ie', '#btn-recalc-cutting', '裁斷重算(上線期間封閉)', '第 40 列', set()),
]


def main():
    res = []
    with Rehearsal() as rh, sync_playwright() as p:
        import sqlite3
        base = rh.base
        br = p.chromium.launch()

        def login(user, pw):
            pg = br.new_page(viewport={'width': 1500, 'height': 900})
            pg.on('dialog', lambda d: d.dismiss())
            pg.goto(base + '/login')
            pg.locator('#username').fill(user)
            pg.locator('#password').fill(pw)
            pg.keyboard.press('Enter')
            pg.wait_for_function("()=>!location.pathname.startsWith('/login')", timeout=30000)
            pg.wait_for_load_state('networkidle')
            return pg
        pa = login('admin', PW)
        pa.evaluate("""async(pw)=>{await fetch('/api/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:'agent',display_name:'PermAgent',role:'agent',password:pw})})}""", AGPW)
        c = sqlite3.connect(rh.db)
        c.execute('UPDATE sys_users SET must_change_password=0')
        c.commit()
        c.close()
        pa.close()
        for role in ROLES:
            pg = login(role, AGPW if role == 'agent' else PW)
            pages = {}
            for name, path in {(s[0], s[1]) for s in SPEC}:
                pg.goto(base + path, wait_until='domcontentloaded')
                try:
                    pg.wait_for_load_state('networkidle', timeout=15000)
                except Exception:
                    pass
                pg.wait_for_timeout(2500)
                pages[name] = True
                for s in [x for x in SPEC if x[0] == name]:
                    cnt = pg.evaluate("""(sel)=>{const a=[...document.querySelectorAll(sel)];
                      return [a.length, a.filter(e=>{const cs=getComputedStyle(e),r=e.getBoundingClientRect();return cs.display!=='none'&&cs.visibility!=='hidden'&&r.width>0&&r.height>0}).length]}""", s[2])
                    res.append({'page': s[0], 'role': role, 'sel': s[2], 'what': s[3], 'row': s[4], 'allowed': role in s[5], 'n': cnt[0], 'vis': cnt[1]})
            pg.close()
        br.close()
    json.dump(res, open(os.path.join(OUT, 'rows.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    bad = [r for r in res if not r['allowed'] and r['n'] > 0]
    miss = [r for r in res if r['allowed'] and r['n'] == 0]
    print('逐列檢查 %d 格;「不可」卻有節點 %d;「可」卻沒節點(對照組失效)%d' % (len(res), len(bad), len(miss)))
    for r in bad:
        print('  不符', r['page'], r['role'], r['sel'], r['what'], r['row'], 'n=%d vis=%d' % (r['n'], r['vis']))
    for r in miss:
        print('  可而無', r['page'], r['role'], r['sel'], r['what'], r['row'])


if __name__ == '__main__':
    main()
