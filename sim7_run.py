# -*- coding: utf-8 -*-
r"""SIM 七幕 · 總驅動（ORDERS_20260814_1900）。

一次開機、一個隔離庫、一顆瀏覽器，把七幕接著跑完（一幕做完接下一幕，不回報）。
用法：python sim7_run.py [--headless] [--acts 1,2,3]
★落檔一律進 DC\3_過程\劇本證據\（會同步回 Google Drive；寫在別處 = 對下一棒不存在）。
"""
import json
import os
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def main():
    acts = '1234567'
    for i, a in enumerate(sys.argv):
        if a == '--acts':
            acts = sys.argv[i + 1].replace(',', '')
    kv, log = E.seed()
    if kv is None:
        print('★S1 失敗：種不了帳號\n' + log[-1500:])
        return 2
    print('S1：只建四個帳號 → %s（★庫內 model=0、IE 列=0）' % kv)
    srv = E.start_server()
    REC = E.Rec()
    mid = mid2 = mid3 = None
    try:
        if not E.wait_health():
            print('★S1 失敗：server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        headless = '--headless' in sys.argv
        with sync_playwright() as p:
            br = p.chromium.launch(headless=headless, slow_mo=0 if headless else 15)
            try:
                import sim7_act1 as A1
                A1.REC = REC
                mid, mid2, mid3 = A1.run_act1(br)
                print('\n──── 第一幕完 · GD-M1=%s GD-M2=%s GD-M3=%s ────\n' % (mid, mid2, mid3))

                def page(role='editor'):
                    c = br.new_context(viewport={'width': 1900, 'height': 1050})
                    pg = c.new_page()
                    E.login(pg, role)
                    return c, pg

                if '2' in acts:
                    import sim7_act2 as A2
                    c, pg = page()
                    A2.run(pg, mid, REC)
                    A2.run_posts(pg, mid, REC)
                    A2.run_totals(pg, mid, REC)
                    A2.run_redproof(pg, mid, REC)
                    E.shot(pg, '2_第二幕_裁斷頁籤')
                    c.close()
                    print('\n──── 第二幕完 ────\n')

                # ★C-111（2026-08-16，B1）：接上第八幕（實際人數合併）。
                #   ★不改預設 acts —— 第八幕在 `--acts` 沒帶 8 時不跑，
                #     這樣既有的「跑六幕」指令行為★一格不變（R-INC1 只加不推翻）。
                for n, mod in (('3', 'sim7_act3'), ('4', 'sim7_act4'), ('5', 'sim7_act5'),
                               ('6', 'sim7_act6'), ('7', 'sim7_act7'),
                               ('8', 'sim7_act8')):
                    if n not in acts:
                        continue
                    try:
                        A = __import__(mod)
                    except ImportError:
                        REC.add(n, '整幕', '不過', '腳本 %s.py 尚未實作' % mod, 'BLOCKED',
                                '未完成，不得以「跳過」記為過')
                        continue
                    A.run(br, mid, REC, mid2=mid2, mid3=mid3)
                    print('\n──── 第%s幕完 ────\n' % n)
            finally:
                br.close()
    finally:
        E.stop_server(srv)
    os.makedirs(E.ORD, exist_ok=True)
    # ★檔名帶當輪日期(見 sim7_env.RUN_DATE 的註解):不覆蓋上一輪的證據。
    out = os.path.join(E.ORD, 'SIM7_rows_%s.json' % E.RUN_DATE)
    REC.dump(out)
    with open(os.path.join(E.ORD, 'SIM7_state_%s.json' % E.RUN_DATE), 'w',
              encoding='utf-8') as f:
        json.dump({'model_id': mid, 'model_id_m2': mid2, 'model_id_m3': mid3,
                   'db': E.DB, 'port': E.PORT}, f)
    n_ok = sum(1 for r in REC.rows if r['verdict'] == '過')
    n_bad = sum(1 for r in REC.rows if r['verdict'] == '不過')
    print('\n' + '=' * 92)
    print('合計：過 %d ／ 不過 %d ／ 落檔 %s' % (n_ok, n_bad, out))
    for r in REC.rows:
        if r['verdict'] == '不過':
            print('  ✗ 第%s幕 %-18s %-8s %s' % (r['act'], r['step'], r['blame'],
                                                str(r['actual'])[:110]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
