# -*- coding: utf-8 -*-
r"""★常駐站(5140)上,★M-4 這一段 Jim 點不點得動 —— ★只量不改。

★B4「他要動手的話從哪一格開始?順不順?」——
  ★合/解除是【寫入】動線,★而站上那一版是【已通過】的:
  ★量出來到底是「按得動」還是「灰底/沒有入口」,★寫實得,★不猜。
"""
import json
import os
import sys

os.environ['SIM7_PORT'] = '5140'          # ★指向常駐站(★不啟新 server)
import sim7_env as E                       # noqa: E402

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ENTRY = r"""() => {
  const vis = e => e.offsetParent !== null;
  const zones = [...document.querySelectorAll('table.zt[data-zone]')].map(t => ({
    zone: t.getAttribute('data-zone'),
    列數: t.querySelectorAll('tbody tr[data-seq]:not([data-newrow])').length,
    合鈕: [...t.querySelectorAll('button.btn-merge-row')].filter(vis).length,
    解除鈕: [...t.querySelectorAll('button.btn-unmerge')].filter(vis).length}))
    .filter(z => z.列數 > 0);
  return {分區: zones,
    合鈕總數: [...document.querySelectorAll('button.btn-merge-row')].filter(vis).length,
    解除鈕總數: [...document.querySelectorAll('button.btn-unmerge')].filter(vis).length,
    版本下拉: (() => { const s = document.getElementById('stage-sel');
      return s ? [...s.options].map(o => ({t: o.textContent.trim(),
        approved: o.getAttribute('data-approved') || ''})) : null; })(),
    存檔鈕: !!document.querySelector('#btn-save'),
    唯讀提示: (document.getElementById('msg') || {}).innerText || ''};
}"""


def main():
    rep = {'網址': E.BASE}
    out = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')),
                       '_m4_station_probe_out.json')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(headless='--headless' in sys.argv)
        try:
            c = br.new_context(viewport={'width': 1900, 'height': 1080})
            pg = c.new_page()
            E.login(pg, 'editor')
            pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
            pg.wait_for_timeout(1500)
            mids = pg.evaluate(
                "()=>[...document.querySelectorAll('tr.mrow[data-model]')]"
                ".map(e=>e.getAttribute('data-model'))")
            rep['IE總表上的model'] = sorted(set(mids or []))
            for mid in sorted(set(mids or [])):
                for eolr in (60, 120):
                    pg.goto('%s/ie-edit?model_id=%s&eolr=%d&segment=cutting'
                            % (E.BASE, mid, eolr), wait_until='networkidle')
                    pg.wait_for_timeout(2000)
                    rep['model%s_EOLR%d' % (mid, eolr)] = pg.evaluate(ENTRY)
            E.shot(pg, 'M4站_editor_編輯頁')
        finally:
            br.close()
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print('落檔:%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
