# -*- coding: utf-8 -*-
"""C-703 · D6 工具先驗:_m5_verify.py 第一個 open_edit 逾時 ⇒ 先量【那一頁到底長什麼樣】。"""
import sys, json
import sim7_env as E
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

def main():
    kv, log = E.seed()
    if kv is None:
        print('種不了帳號'); return 2
    srv = E.start_server()
    try:
        if not E.wait_health():
            print('server 起不來'); return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, _2, _3 = A1.run_act1(br)
                print('Model = %s' % mid)
                print('ie_assignments cols = %s' % [list(r) for r in E.qdb(
                    "SELECT name FROM pragma_table_info('ie_assignments')")])
                print('ie_assignments = %s' % [list(r) for r in E.qdb(
                    'SELECT * FROM ie_assignments')])
                print('stages = %s' % [list(r) for r in E.qdb(
                    'SELECT id, stage_name FROM model_ie_stage WHERE model_id=?', (mid,))])
                ce = br.new_context(viewport={'width': 1900, 'height': 1000})
                pe = ce.new_page()
                E.login(pe, 'editor')
                for eolr in (120, 60):
                    url = '%s/ie-edit?model_id=%s&eolr=%s&segment=cutting' % (E.BASE, mid, eolr)
                    pe.goto(url, wait_until='networkidle')
                    pe.wait_for_timeout(2500)
                    info = pe.evaluate("""() => {
                      const ts = Array.from(document.querySelectorAll('table.zt'));
                      return {url: location.href,
                        n_zt: ts.length,
                        zones: ts.map(t => ({z: t.getAttribute('data-zone'),
                                             vis: t.offsetParent !== null,
                                             rows: t.querySelectorAll('tbody tr[data-seq]').length})),
                        status: (document.getElementById('statusbar')||{}).innerText || '',
                        body: (document.body.innerText||'').replace(/\s+/g,' ').slice(0, 300)};
                    }""")
                    print('\n--- eolr=%s ---' % eolr)
                    print(json.dumps(info, ensure_ascii=False, indent=1))
            finally:
                br.close()
    finally:
        E.stop_server(srv)
    return 0

sys.exit(main())
