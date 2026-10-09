# -*- coding: utf-8 -*-
r"""★S1/S3 現況探針(`ORDERS_20260818_1000`)—— ★只讀,不改任何東西。

★要回答的兩個問題(★全部落在【畫面】上,★不是後端清單):
   ① ★畫面上真的看得到幾個分區(`table.zt[data-zone]`)
   ② ★每個分區畫面上真的有哪幾欄(`thead tr.hdr2 th` 的 `data-col` 與文字)
      + ★新增列上真的有哪些可輸入格(`tbody tr[data-newrow] input` 的 class)

★做法:真開機、真登入、★真畫面(D1);evaluate ★只用來【讀】。
★輸出 scratchpad\_probe_<tag>.json
"""
import json
import os
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SEGS = ('cutting', 'stitching', 'assembly', 'stf')

READ_JS = """() => {
  const out = [];
  document.querySelectorAll('table.zt[data-zone]').forEach(t => {
    const z = t.getAttribute('data-zone');
    const hdr2 = t.querySelector('thead tr.hdr2');
    const ths = hdr2 ? Array.from(hdr2.querySelectorAll('th')).map(th => ({
        col: th.getAttribute('data-col') || '',
        pc:  th.getAttribute('data-pc')  || '',
        pv:  th.getAttribute('data-pv')  || '',
        txt: (th.innerText || '').replace(/\\s+/g, ' ').trim(),
        hidden: th.offsetParent === null
    })) : null;
    const nr = t.querySelector('tbody tr[data-newrow="1"]');
    const ins = nr ? Array.from(nr.querySelectorAll('input,select')).map(i => ({
        cls: i.className, ro: i.readOnly, dis: i.disabled,
        hidden: i.offsetParent === null
    })) : null;
    const cells = nr ? Array.from(nr.querySelectorAll('td')).map(td => ({
        cls: td.className, hidden: td.offsetParent === null,
        has_input: !!td.querySelector('input,select')
    })) : null;
    out.push({zone: z, ths: ths, inputs: ins, cells: cells,
              rows: t.querySelectorAll('tbody tr[data-zone][data-seq]').length});
  });
  return out;
}"""


def probe(pg, mid, eolr=120):
    res = {}
    for seg in SEGS:
        pg.goto('%s/ie-edit?model_id=%s&eolr=%d&segment=%s' % (E.BASE, mid, eolr, seg),
                wait_until='networkidle')
        pg.wait_for_timeout(1200)
        res[seg] = pg.evaluate(READ_JS)
    return res


def main():
    tag = os.environ.get('PROBE_TAG', 'now')
    kv, log = E.seed()
    if kv is None:
        print('★種不了帳號\n' + log[-1500:])
        return 2
    print('★隔離庫種子:%s' % kv)
    srv = E.start_server()
    try:
        if not E.wait_health():
            print('★server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv, slow_mo=0)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, mid2, mid3 = A1.run_act1(br)
                print('★真畫面建好 Model:%s' % mid)
                c = br.new_context(viewport={'width': 1900, 'height': 1050})
                pg = c.new_page()
                E.login(pg, 'editor')
                data = {'model_id': mid, 'e120': probe(pg, mid, 120),
                        'e60': probe(pg, mid, 60)}
                out = os.path.join(os.environ.get('PROBE_DIR', '.'),
                                   '_probe_%s.json' % tag)
                json.dump(data, open(out, 'w', encoding='utf-8'),
                          ensure_ascii=False, indent=1)
                print('★落檔 %s' % out)
                c.close()
            finally:
                try:
                    br.close()
                except Exception:
                    pass
    finally:
        E.stop_server(srv)
    return 0


if __name__ == '__main__':
    sys.exit(main())
