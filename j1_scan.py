# -*- coding: utf-8 -*-
r"""★J① · 畫面上的說明文字清乾淨 —— ★D1 真畫面量測(★只讀,★不改任何東西)。

★出處:`DC\2_指令\01_IN.md` 2026-08-19 10:2x Jim 逐字第 ① 項:
  「員工看到的只能有:分區名 / 欄位名 / 資料格 / 下拉 / 按鈕」
  「★掃 DOM 文字節點,命中即不合格」「★命中數必須 = 0」

★★判準只有一個(★C-676 已經釘死):【★真畫面的 DOM 文字節點】——
  ★不是整檔字串掃。C-676 靜態掃 `ie_model_edit.html` = 1207 命中,
  ★那 1207 絕大多數在 JS 註解與字串常數裡,★不會變成畫面上的字
  ⇒ ★★不得拿靜態數字交差,★也不得把「靜態掃到 0」當成過關。

★本腳本只做兩件:①把真畫面開出來 ②`evaluate` ★只讀 DOM 文字節點並分類。
★★不點任何會改資料的東西(★除了 sim7_act1 建資料那一段 —— 那是為了讓畫面有內容可掃)。
"""
import hashlib
import json
import os
import sys
import time

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ★Jim 逐字列的 19 個詞(★一字不改、★不增不減)
TERMS = ['★', '備註', '刻意', 'datalist', '模擬網頁版', '含水蜘蛛', '規格', '判準',
         '出處', '說明', '注意', '提示:', 'UNKNOWN', 'TODO', '待補', '已列',
         'C-', 'F-', 'BT-']

SCAN_JS = r"""
(terms) => {
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
  const path = (el) => {
    const parts = [];
    let n = el;
    while (n && n.nodeType === 1 && parts.length < 6) {
      let s = n.tagName.toLowerCase();
      if (n.id) { s += '#' + n.id; parts.unshift(s); break; }
      if (n.className && typeof n.className === 'string' && n.className.trim())
        s += '.' + n.className.trim().split(/\s+/).slice(0, 2).join('.');
      parts.unshift(s);
      n = n.parentElement;
    }
    return parts.join('>');
  };
  let node;
  while ((node = walker.nextNode())) {
    const raw = node.nodeValue;
    if (!raw || !raw.trim()) continue;
    const el = node.parentElement;
    if (!el) continue;
    const tag = el.tagName;
    if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'NOSCRIPT' || tag === 'TEMPLATE') continue;
    const hits = terms.filter(t => raw.indexOf(t) >= 0);
    if (!hits.length) continue;
    let vis = false;
    try {
      vis = el.checkVisibility
        ? el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})
        : (el.offsetParent !== null);
    } catch (e) { vis = (el.offsetParent !== null); }
    out.push({vis: vis, terms: hits, text: raw.trim().slice(0, 160), path: path(el)});
  }
  return out;
}
"""


SHAPE_JS = r"""
() => ({
  zones: document.querySelectorAll('table.zt[data-zone]').length,
  th: document.querySelectorAll('table.zt thead tr.hdr2 th').length,
  td: document.querySelectorAll('table.zt tbody td').length,
  textnodes: (() => {let n=0, w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT,null);
              while (w.nextNode()) { if ((w.currentNode.nodeValue||'').trim()) n++; } return n; })(),
  loadfail: !!document.querySelector('#st-loadfail'),
})
"""

SHAPES = {}


def scan(pg, page_name, rows):
    # ★★D6:★先記【這一頁到底畫出了什麼】—— ★不然「命中 0」可能只是【頁面根本沒畫出來】。
    sh = pg.evaluate(SHAPE_JS)
    SHAPES[page_name] = sh
    print('  %-46s 分區表 %2d / 表頭 th %3d / 格 td %4d / 有字的文字節點 %4d / 載入失敗 %s'
          % (page_name, sh['zones'], sh['th'], sh['td'], sh['textnodes'], sh['loadfail']))
    got = pg.evaluate(SCAN_JS, TERMS)
    for r in got:
        r['page'] = page_name
        rows.append(r)
    v = sum(1 for r in got if r['vis'])
    print('  %-46s 文字節點命中 %3d(★看得見 %3d / 藏著 %3d)'
          % (page_name, len(got), v, len(got) - v))
    return v


def main():
    t0 = time.time()
    headless = '--headless' in sys.argv
    kv, log = E.seed()
    if kv is None:
        print('★種不了帳號\n' + log[-1200:])
        return 2
    print('★隔離庫種子:%s' % kv)
    srv = E.start_server()
    rows = []
    try:
        if not E.wait_health():
            print('★server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=headless, slow_mo=0)
            try:
                # ── ① 登入頁(★還沒登入就看得到的畫面)────────────────────────
                c0 = br.new_context(viewport={'width': 1900, 'height': 1000})
                p0 = c0.new_page()
                p0.goto(E.BASE + '/login', wait_until='networkidle')
                scan(p0, '/login(未登入)', rows)
                c0.close()

                # ── ② 建資料(★走真畫面,★沿用 sim7_act1;★不是種進庫)──────
                import sim7_act1 as A1
                cm = br.new_context(viewport={'width': 1900, 'height': 1000})
                pm = cm.new_page()
                E.login(pm, 'manager')
                mid, _m2, _m3 = A1.run(pm, br)
                cm.close()
                print('★真畫面建好 model_id=%s' % mid)

                # ── ③ editor 看得到的每一個畫面 ───────────────────────────
                c = br.new_context(viewport={'width': 1900, 'height': 1000})
                pg = c.new_page()
                E.login(pg, 'editor')
                pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                pg.wait_for_timeout(1200)
                scan(pg, '/ie-list(IE 總表 · editor)', rows)
                for seg, name in (('cutting', '裁斷'), ('stitching', '針車'),
                                  ('assembly', '成型'), ('stf', 'STF')):
                    pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, seg),
                            wait_until='networkidle')
                    try:
                        pg.wait_for_selector('table.zt[data-zone], #st-loadfail', timeout=15000)
                    except Exception:
                        pass
                    pg.wait_for_timeout(600)
                    scan(pg, '/ie-edit %s(editor)' % name, rows)
                c.close()
            finally:
                try:
                    br.close()
                except Exception:
                    pass
    finally:
        E.stop_server(srv)

    vis = [r for r in rows if r['vis']]
    hid = [r for r in rows if not r['vis']]
    per = {}
    for r in vis:
        for t in r['terms']:
            per[t] = per.get(t, 0) + 1
    print('\n★★★J① 判準:【看得見的】DOM 文字節點命中 = %d(★必須 0)' % len(vis))
    print('★(診斷用,★不是判準)藏著的節點命中 = %d' % len(hid))
    print('★逐詞(★只算看得見的):%s'
          % ('、'.join('%s %d' % (k, v) for k, v in sorted(per.items(), key=lambda x: -x[1]))
             or '(無)'))
    print('\n★看得見的命中逐條(★最多列 80 條):')
    for r in vis[:80]:
        print('  [%s] %s\n      %s | %s' % ('/'.join(r['terms']), r['page'], r['path'], r['text']))
    outp = os.path.join(E.ORD, 'J1_scan_%s.json' % E.RUN_DATE)
    json.dump({'visible': vis, 'hidden': hid, 'per_term': per, 't0': t0, 'shapes': SHAPES},
              open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n★明細 → %s(sha256 %s)'
          % (outp, hashlib.sha256(open(outp, 'rb').read()).hexdigest()[:16]))
    return 0 if not vis else 1


if __name__ == '__main__':
    sys.exit(main())
