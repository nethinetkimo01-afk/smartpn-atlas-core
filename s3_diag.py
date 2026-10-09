# -*- coding: utf-8 -*-
r"""★診斷:為什麼【第二個分區起】一列都建不出來(D6:先驗量測工具,再看被測物)。"""
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def main():
    kv, _ = E.seed()
    print('seed', kv)
    srv = E.start_server()
    try:
        if not E.wait_health():
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, _a, _b = A1.run_act1(br)
                c = br.new_context(viewport={'width': 1900, 'height': 1080})
                pg = c.new_page()
                E.login(pg, 'editor')
                pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
                        wait_until='networkidle')
                pg.wait_for_timeout(900)
                for zone, cls, val in (('裁斷機', 'part', 'A1'),
                                       ('裁斷手工', 'pn', 'B1'),
                                       ('ATOM', 'part', 'C1')):
                    loc = pg.locator('table.zt[data-zone="%s"] tr[data-newrow="1"] :is(input,select).%s'
                                     % (zone, cls))
                    print('%-8s locator 命中 %d' % (zone, loc.count()))
                    if not loc.count():
                        continue
                    el = loc.first
                    try:
                        el.scroll_into_view_if_needed(timeout=3000)
                        pg.mouse.wheel(0, -170)
                        pg.wait_for_timeout(80)
                        el.click(timeout=3000)
                        foc = el.evaluate('e => e === document.activeElement')
                        pg.keyboard.press('Control+A')
                        pg.keyboard.type(val, delay=8)
                        pg.keyboard.press('Tab')
                        pg.wait_for_timeout(80)
                        print('   焦點=%s;打完讀回=%r' % (foc, el.input_value()))
                    except Exception as ex:
                        print('   ★點不到:%s' % str(ex)[:200])
                pg.locator('#btn-save').click()
                pg.wait_for_timeout(2000)
                print('存檔訊息:', pg.locator('#msg').inner_text().strip()[:300])
                pg.reload(wait_until='networkidle')
                pg.wait_for_timeout(900)
                got = pg.evaluate("""() => {
                    const o = {};
                    document.querySelectorAll('table.zt[data-zone]').forEach(t => {
                      o[t.getAttribute('data-zone')] =
                        t.querySelectorAll('tbody tr[data-seq]:not([data-newrow])').length;
                    });
                    return o; }""")
                print('重整後各區資料列數:', got)
                c.close()
            finally:
                br.close()
    finally:
        E.stop_server(srv)
    return 0


if __name__ == '__main__':
    sys.exit(main())
