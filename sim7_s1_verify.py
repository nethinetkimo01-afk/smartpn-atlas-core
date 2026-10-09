# -*- coding: utf-8 -*-
r"""SIM 七幕 · S1 完成條件實查（ORDERS_20260814_1900 S1 · D 完成條件）。

D 完成條件（工單原文）：
  瀏覽器開得了列表頁；四個帳號都登得進去；/api/me 回傳的 role 四個都正確
順帶把 S1-X3 的 `interlock_cut` 當場照出來：schema 有沒有這一欄、主界面打不打得開。
★真畫面 headed；截圖落 DC\3_過程\截圖\shots_20260814\。
"""
import json
import os
import sqlite3
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def schema_probe():
    """★判紅前先自證讀對對象：直接列 ie_process 的欄名，不靠 grep。"""
    c = sqlite3.connect(E.DB)
    try:
        cols = [r[1] for r in c.execute('PRAGMA table_info(ie_process)')]
        tabs = [r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    finally:
        c.close()
    return cols, tabs


def main():
    kv, log = E.seed()
    if kv is None:
        print('★S1 失敗：種不了帳號\n' + log[-1500:])
        return 2
    print('S1 種子（★只建帳號）：%s' % kv)

    cols, tabs = schema_probe()
    print('\n── ie_process 欄位（%d 欄）──' % len(cols))
    print('  ' + ', '.join(cols))
    print('  interlock_cut 在不在 → %s' % ('在' if 'interlock_cut' in cols else '★不在'))
    print('  資料表數 = %d；model_ie_process %s' %
          (len(tabs), '存在' if 'model_ie_process' in tabs else '★不存在'))

    srv = E.start_server()
    out = {'seed': kv, 'ie_process_cols': cols, 'has_interlock_cut': 'interlock_cut' in cols,
           'tables': len(tabs), 'me': {}, 'list_page': {}}
    try:
        if not E.wait_health():
            print('★S1 失敗：server 起不來')
            return 2
        print('\n── /api/me 逐角色 ──')
        for r in ('admin', 'manager', 'editor', 'viewer'):
            st, js = E.api_as(r, 'GET', '/api/me')
            role = js.get('role') or js.get('user', {}).get('role')
            out['me'][r] = {'status': st, 'role': role, 'raw': js}
            print('  %-8s → %s  role=%s' % (r, st, role))

        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=False, slow_mo=20)
            try:
                for r in ('manager', 'editor', 'viewer', 'admin'):
                    c = br.new_context(viewport={'width': 1900, 'height': 1050})
                    pg = c.new_page()
                    errs = []
                    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
                    E.login(pg, r)
                    pg.goto(E.BASE + '/ie', wait_until='domcontentloaded')
                    pg.wait_for_timeout(2500)
                    body = pg.inner_text('body')[:400].replace('\n', ' | ')
                    name = E.shot(pg, 'S1_列表頁_%s' % r)
                    out['list_page'][r] = {'title': pg.title(), 'body_head': body,
                                           'console_errors': errs[:5], 'shot': name}
                    print('\n  [%s] title=%s' % (r, pg.title()))
                    print('       body: %s' % body[:220])
                    if errs:
                        print('       ★console error: %s' % errs[0][:200])
                    c.close()
            finally:
                br.close()
    finally:
        E.stop_server(srv)

    os.makedirs(E.ORD, exist_ok=True)
    with open(os.path.join(E.ORD, 'S1_verify.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('\n落檔 %s' % os.path.join(E.ORD, 'S1_verify.json'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
