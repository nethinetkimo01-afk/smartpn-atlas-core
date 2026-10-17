# -*- coding: utf-8 -*-
r"""M-3 交付前自檢(Jim 2026-08-19 11:4x 第零節)—— A/B/C 逐項跑,不是寫「已自檢」。

★掃的是【本輪動過的畫面】:manager 的 /ie/reviews(審核記錄那一份改過欄與濾法)、
  editor 的 /ie-edit(駁回原文橫幅)、以及四個角色的 IE 總表。
"""
import hashlib
import json
import os
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BAN = ['★', '備註', '刻意', 'datalist', '規格', '判準', '出處',
       '說明', '注意', '提示:', 'UNKNOWN', 'TODO', '待補', 'C-', 'F-', 'BT-']

SCAN = r"""(ban) => {
  const hits = [];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
  let n;
  while ((n = w.nextNode())) {
    const p = n.parentElement;
    if (!p || p.offsetParent === null) continue;
    const tag = p.tagName;
    if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'TEMPLATE') continue;
    const t = (n.nodeValue || '').trim();
    if (!t) continue;
    for (const b of ban) {
      if (t.indexOf(b) >= 0) hits.push({word: b, tag: tag, text: t.slice(0, 120)});
    }
  }
  for (const el of document.querySelectorAll('[title],[placeholder]')) {
    if (el.offsetParent === null) continue;
    for (const a of ['title', 'placeholder']) {
      const t = (el.getAttribute(a) || '').trim();
      if (!t) continue;
      for (const b of ban) {
        if (t.indexOf(b) >= 0) hits.push({word: b, tag: el.tagName + '@' + a, text: t.slice(0, 120)});
      }
    }
  }
  return hits;
}"""

FIRSTLOOK = r"""() => ({
  url: location.href,
  h1: (document.querySelector('h1,h2,.title') || {}).innerText || '',
  cols: Array.from(document.querySelectorAll('thead th')).map(t => (t.innerText||'').trim()),
  rows: document.querySelectorAll('tbody tr').length,
  buttons: Array.from(document.querySelectorAll('button')).filter(b=>b.offsetParent!==null)
             .map(b => (b.innerText||'').trim()).filter(Boolean)
})"""

FILL = {'mat_cat': 'PU', 'part_name': '鞋面A', 'layers_per_cut': 4,
        'qty_per_pair': 2, 'cut_per_hour': 300, 'interlock_cut': 2,
        'allowance_pct': 12, 'actual_operators': 7}


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def main():
    kv, log = E.seed()
    if kv is None:
        print('種不了帳號\n' + log[-800:])
        return 2
    srv = E.start_server()
    rep = {'BAN詞': BAN}
    shots = []
    try:
        if not E.wait_health():
            print('server 起不來')
            return 2
        rep['B1_網址'] = E.BASE
        st, h = E.api_as('editor', 'GET', '/api/health')
        rep['B1_打得開'] = [st, str(h)[:120]]
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv)
            try:
                import sim7_act1 as A1
                import s3_verify as S3
                A1.REC = E.Rec()
                mid, _2, _3 = A1.run_act1(br)
                rep['A1_真畫面建好Model'] = mid

                # ── ★先把 M-3 的動線真的走一遍,★審核記錄那一份才有東西可看 ──
                ce = br.new_context(viewport={'width': 1900, 'height': 1080})
                ed = ce.new_page()
                E.login(ed, 'editor')
                ed.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
                        wait_until='networkidle')
                ed.wait_for_timeout(1500)
                z0 = S3.read_zone(ed, '裁斷機')
                nr = [r for r in z0['rows'] if r['isnew']]
                seq = nr[-1]['seq'] if nr else None
                for k, v in FILL.items():
                    S3.type_cell(ed, '裁斷機', seq, S3.SRC_CLASS.get(k, 's-' + k), v)
                ed.locator('#btn-save').click()
                ed.wait_for_timeout(2200)
                ed.locator('#btn-submit-review').click()
                ed.wait_for_timeout(900)
                if ed.evaluate("() => !!document.getElementById('atlas-dlg-mask')"):
                    ed.locator('#atlas-dlg-ok').click()
                ed.wait_for_timeout(2000)

                cm = br.new_context(viewport={'width': 1900, 'height': 1080})
                mg = cm.new_page()
                E.login(mg, 'manager')
                # ★先駁回一次(★editor 那一邊要有原文可看)
                mg.goto(E.BASE + '/ie/reviews', wait_until='networkidle')
                mg.wait_for_timeout(1800)
                REASON = '裁斷機 第1列 車縫工序名稱沒填,補上再送'
                rjs = mg.locator('button', has_text='駁回')
                if rjs.count():
                    rjs.first.click()
                    mg.wait_for_timeout(700)
                    mg.locator('#atlas-dlg-input').fill(REASON)
                    mg.locator('#atlas-dlg-ok').click()
                    mg.wait_for_timeout(1800)
                # ★A1 · editor 真畫面看駁回原文
                ed.reload(wait_until='networkidle')
                ed.wait_for_timeout(2000)
                rep['A1_editor看到的駁回原文'] = next(
                    (l.strip() for l in ed.evaluate("() => document.body.innerText").splitlines()
                     if REASON[:8] in l), '')
                rep['A3_editor編輯頁_命中'] = ed.evaluate(SCAN, BAN)
                nm = 'SC3_editor_駁回原文'
                E.shot(ed, nm)
                shots.append(os.path.join(E.SHOT, nm + '.png'))
                # ★再送一次 → 通過(★審核記錄要有一列「已通過」)
                ed.locator('#btn-submit-review').click()
                ed.wait_for_timeout(900)
                if ed.evaluate("() => !!document.getElementById('atlas-dlg-mask')"):
                    ed.locator('#atlas-dlg-ok').click()
                ed.wait_for_timeout(2000)
                mg.reload(wait_until='networkidle')
                mg.wait_for_timeout(1800)
                ap = mg.locator('button', has_text='通過')
                if ap.count():
                    ap.first.click()
                    mg.wait_for_timeout(700)
                    if mg.evaluate("() => !!document.getElementById('atlas-dlg-mask')"):
                        mg.locator('#atlas-dlg-ok').click()
                    mg.wait_for_timeout(2000)

                # ── ★A2/A3/B3 · 審核記錄那一頁(★本輪改的就是它) ──────────
                mg.goto(E.BASE + '/ie/reviews', wait_until='networkidle')
                mg.wait_for_timeout(1800)
                mg.locator('#tab-hist, [onclick*="hist"]').first.click()
                mg.wait_for_timeout(1200)
                rep['A2_審核記錄_第一眼'] = mg.evaluate(FIRSTLOOK)
                rep['A3_審核記錄_命中'] = mg.evaluate(SCAN, BAN)
                nm = 'SC3_manager_審核記錄'
                E.shot(mg, nm)
                shots.append(os.path.join(E.SHOT, nm + '.png'))

                # ── ★B2/B3 · 四個角色各登一次 ────────────────────────
                for role in ('editor', 'manager', 'viewer', 'admin'):
                    c = br.new_context(viewport={'width': 1900, 'height': 1080})
                    pg = c.new_page()
                    E.login(pg, role)
                    landed = pg.url
                    pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                    pg.wait_for_timeout(1400)
                    nm = 'SC3_%s_IE總表' % role
                    E.shot(pg, nm)
                    shots.append(os.path.join(E.SHOT, nm + '.png'))
                    rep['B2_%s_登入後網址' % role] = landed
                    rep['B3_%s_第一眼' % role] = pg.evaluate(FIRSTLOOK)
                    rep['A3_%s_IE總表_命中' % role] = pg.evaluate(SCAN, BAN)
                    c.close()

                # ── ★A5 · 該擋的有沒有擋(★本輪這一條 = 駁回原因必填) ────
                st, r = E.api_as('editor', 'GET', '/api/ie/review/queue')
                rep['A5_editor看審核佇列'] = [st, str(r)[:120]]
                st, r = E.api_as('viewer', 'POST', '/api/ie/review/1/reject', {'reason': 'x'})
                rep['A5_viewer直呼駁回'] = [st, str(r)[:120]]
                st, r = E.api_as('manager', 'POST', '/api/ie/review/1/reject', {'reason': '   '})
                rep['A5_manager直呼_原因只有空白'] = [st, str(r)[:120]]
            finally:
                br.close()
    finally:
        E.stop_server(srv)
    rep['A3_命中總數'] = sum(len(v) for k, v in rep.items()
                          if k.startswith('A3_') and isinstance(v, list))
    d = {}
    for s in shots:
        d.setdefault(sha(s), []).append(os.path.basename(s))
    rep['C4_截圖'] = d
    rep['C4_同輪sha256相同的張數'] = sum(len(v) - 1 for v in d.values() if len(v) > 1)
    out = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '_m3_selfcheck_out.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print('A3 命中總數 = %d' % rep['A3_命中總數'])
    print('C4 同輪 sha256 相同 = %d 張' % rep['C4_同輪sha256相同的張數'])
    print('落檔:%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
