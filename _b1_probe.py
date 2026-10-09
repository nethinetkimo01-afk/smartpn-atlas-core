# -*- coding: utf-8 -*-
r"""B1 診斷:第八幕 8-2「畫面合併入口=False」到底是什麼原因(★不猜,開瀏覽器看)。

★用第八幕跑完留下的隔離庫 + model,不重跑整幕。
★同時掛 console / pageerror 監聽 —— 「入口不存在」與「JS 炸掉所以沒渲染」
  在 DOM 上長得一模一樣,而處置完全相反。
"""
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

MID = int(sys.argv[1]) if len(sys.argv) > 1 else 1
SEG, ZONE = 'cutting', '裁斷機'


def main():
    srv = E.start_server()
    try:
        if not E.wait_health():
            print('★server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            c = br.new_context(viewport={'width': 1900, 'height': 1050})
            pg = c.new_page()
            errs, logs = [], []
            pg.on('pageerror', lambda e: errs.append(str(e)[:400]))
            pg.on('console', lambda m: logs.append('%s: %s' % (m.type, m.text[:300]))
                  if m.type in ('error', 'warning') else None)
            E.login(pg, 'editor')
            from sim7_act2 import open_seg
            open_seg(pg, MID, SEG, 120)
            pg.wait_for_timeout(4000)

            d = pg.evaluate("""() => ({
              url: location.href,
              readonly: (typeof READONLY!=='undefined')?READONLY:'undef',
              locked:   (typeof LOCKED!=='undefined')?LOCKED:'undef',
              pending:  (typeof PENDING!=='undefined')?PENDING:'undef',
              unassigned:(typeof UNASSIGNED!=='undefined')?UNASSIGNED:'undef',
              mergeSelDefined: (typeof MERGE_SEL!=='undefined'),
              btnMerge: document.querySelectorAll('button.btn-merge').length,
              mergeSelTd: document.querySelectorAll('td[data-mergesel]').length,
              ghc: document.querySelectorAll(':is(input,select).ghc').length,
              addpost: document.querySelectorAll('button.btn-addpost').length,
              btnIns: document.querySelectorAll('button.btn-ins').length,
              zoneH: document.querySelectorAll('tr.zone-h').length,
              tables: document.querySelectorAll('table.zt').length,
              rows: document.querySelectorAll('tbody tr[data-seq]').length,
              zoneNames: [...document.querySelectorAll('[data-zone-name]')]
                          .map(e=>e.textContent.trim().slice(0,14)),
              firstZoneInfoHtml: (document.querySelector('tr.zone-h td')||{}).innerHTML
                                   ? document.querySelector('tr.zone-h td').innerHTML.slice(0,900)
                                   : '(無 zone-h)'
            })""")
            for k, v in d.items():
                print('%-18s %s' % (k, v))
            print('\n★pageerror:', len(errs))
            for e in errs[:6]:
                print('   ', e)
            print('★console error/warn:', len(logs))
            for l in logs[:10]:
                print('   ', l)
            E.shot(pg, 'B1診斷_編輯頁')
            br.close()
    finally:
        E.stop_server(srv)
    return 0


if __name__ == '__main__':
    sys.exit(main())
