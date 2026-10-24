# -*- coding: utf-8 -*-
"""往來 041 第二項第 4 點:「Jim 現在登入 5140 看得到什麼」—— 逐頁實測(類 4 重活,經 heavy.py 起)。

5140 本體不動、不登入 5140(5140 沒有測試帳號):沙盒 = station.db 線上一致複本 + 另一埠(lc_acceptance.Srv,
只在複本裡建角色帳號)。程式 = 本工作樹現行碼(5140 行程是 10-20 08:27 起的,結果檔另記差別)。
逐頁:首頁、IE 總表(/ie-list)、編輯頁(/ie-edit,不帶參數與帶第一個 Model 各一次)、LC 成本表(/lc)、編制表(/bianche)。
每頁記:最後網址、標題、表格列數、畫面上看得到的字(前 1200 字)、看得到的提示/空狀態字、截圖。
結果 json 與截圖寫到 argv[1](資料夾)。
"""
import json
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
BOX = r'D:\smartpn-datacenter\DC\9_待刪\acc041_box'
PORT = 5291
PAGES = [('首頁', '/'), ('IE 總表', '/ie-list'), ('編輯頁(不帶參數)', '/ie-edit'), ('編輯頁(第一個 Model)', '/ie-edit?model_id={mid}'),
         ('LC 成本表', '/lc'), ('編制表', '/bianche')]
JS = r"""() => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
                     return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const tables = [...document.querySelectorAll('table')].filter(vis)
                   .map(t => t.querySelectorAll('tbody tr').length || t.querySelectorAll('tr').length);
  const hints = [...document.querySelectorAll('.empty,.hint,.notice,.alert,.warn,.msg,.toast,[role=alert],.placeholder,.no-data')]
                   .filter(vis).map(e => (e.innerText || '').trim()).filter(Boolean).slice(0, 15);
  return {title: document.title, tables: tables, hints: hints,
          text: (document.body ? document.body.innerText : '').replace(/\n{2,}/g, '\n').slice(0, 1200)};
}"""


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(BOX, exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    import lc_acceptance as LA
    import c9_acceptance as C9
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mkdtemp(prefix='p%d_' % PORT, dir=BOX)
    print('第 1 段 / 共 3 段:起沙盒(station.db 線上複本)', flush=True)
    srv = LA.Srv(ROOT, PORT, tmp)
    res = {'sandbox_db': srv.db, 'port': PORT, 'pages': {}}
    try:
        c = sqlite3.connect(srv.db)
        mid = c.execute('SELECT MIN(model_id) FROM model_ie_stage').fetchone()[0]
        res['first_model_id'] = mid
        c.close()
        print('第 2 段 / 共 3 段:逐頁(admin、manager)', flush=True)
        with sync_playwright() as p:
            b = p.chromium.launch()
            for role in ('admin', 'manager'):
                ctx, pg = C9.login(b, srv, role)
                for name, path in PAGES:
                    url = srv.base + path.format(mid=mid)
                    errs = []
                    pg.on('pageerror', lambda e, errs=errs: errs.append(str(e)[:200]))
                    try:
                        pg.goto(url, wait_until='networkidle', timeout=60000)
                    except Exception as e:
                        errs.append('goto: %r' % e)
                    pg.wait_for_timeout(2500)
                    m = pg.evaluate(JS)
                    m['final_url'] = pg.url.replace(srv.base, '')
                    m['js_errors'] = errs[:5]
                    shot = os.path.join(out_dir, '%s_%s.png' % (role, name.replace(' ', '').replace('(', '_').replace(')', '')))
                    pg.screenshot(path=shot, full_page=False)
                    m['shot'] = os.path.basename(shot)
                    res['pages']['%s|%s' % (role, name)] = m
                    print('  %s %s → %s 表格列 %s 提示 %s' % (role, name, m['final_url'], m['tables'], m['hints'][:3]), flush=True)
                ctx.close()
            b.close()
    finally:
        srv.stop()
    print('第 3 段 / 共 3 段:寫結果', flush=True)
    json.dump(res, open(os.path.join(out_dir, '041第二項_逐頁實測.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('ACC041_DONE')


if __name__ == '__main__':
    main()
