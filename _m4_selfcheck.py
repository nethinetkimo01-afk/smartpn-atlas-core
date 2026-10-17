# -*- coding: utf-8 -*-
r"""M-4 交付前自檢(第零節 A/B/C/D)—— ★逐項跑,★不是寫「已自檢」。

★掃的是【本輪這一段動線會看到的畫面】:editor 的 /ie-edit(合鈕、挑選清單、
  合計人數格與解除鈕)、四個角色的第一眼。
★A5 這一輪的三條寫入路 = 合併(POST)/ 改合計人數(PATCH)/ 解除(DELETE),
  ★對 viewer、manager、以及【送審中凍結】各量一次:
  ★入口節點數 0 + ★直呼 API 非 2xx + ★回頭查 DB 沒改。
"""
import hashlib
import json
import os
import sys

import sim7_env as E
import s3_verify as S3

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BAN = ['★', '備註', '刻意', 'datalist', '規格', '判準', '出處',
       '說明', '注意', '提示:', 'UNKNOWN', 'TODO', '待補', 'C-', 'F-', 'BT-']
ZONE = '裁斷機'
# ★這一區★沒有【工序名】欄(★只有部件名)—— ★實得:三個環境掃出來的
#   input class 都只有 `part`。★挑選清單的名稱欄本來就會退到部件名。
ROWS = [
    {'mat_cat': 'PU', 'part_name': '鞋面A',
     'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300,
     'interlock_cut': 2, 'allowance_pct': 12, 'actual_operators': 3},
    {'mat_cat': 'PU', 'part_name': '鞋面B',
     'layers_per_cut': 5, 'qty_per_pair': 2, 'cut_per_hour': 240,
     'interlock_cut': 2, 'allowance_pct': 12, 'actual_operators': 4},
    {'mat_cat': 'PU', 'part_name': '鞋面C',
     'layers_per_cut': 6, 'qty_per_pair': 1, 'cut_per_hour': 360,
     'interlock_cut': 2, 'allowance_pct': 12, 'actual_operators': 5},
]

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
        if (t.indexOf(b) >= 0)
          hits.push({word: b, tag: el.tagName + '@' + a, text: t.slice(0, 120)});
      }
    }
  }
  return hits;
}"""

# ★入口節點數:★合鈕 + 解除鈕 + 合計人數格,★只算【看得見的】
ENTRY = r"""() => {
  const vis = e => e.offsetParent !== null;
  const m = [...document.querySelectorAll('button.btn-merge-row')].filter(vis);
  const u = [...document.querySelectorAll('button.btn-unmerge')].filter(vis);
  const g = [...document.querySelectorAll('td[data-group-cell] :is(input,select).ghc')]
              .filter(e => vis(e) && !e.disabled);
  return {合鈕: m.length, 解除鈕: u.length, 可改的合計人數格: g.length,
          合計總數: m.length + u.length + g.length};
}"""

FIRSTLOOK = r"""() => ({
  url: location.href,
  h1: (document.querySelector('h1,h2,.title') || {}).innerText || '',
  cols: Array.from(document.querySelectorAll('thead th')).map(t => (t.innerText||'').trim()),
  rows: document.querySelectorAll('tbody tr').length,
  buttons: Array.from(document.querySelectorAll('button')).filter(b=>b.offsetParent!==null)
             .map(b => (b.innerText||'').trim()).filter(Boolean)
})"""


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def gsnap(mid):
    """★群 + 合計人數的快照 —— ★A5 的第三個數字(回頭查 DB 沒改)就比這個。"""
    return [list(r) for r in E.qdb(
        'SELECT g.id, g.seqs, h.eolr, h.headcount FROM model_ie_process_group g '
        'LEFT JOIN model_ie_group_headcount h ON h.group_id=g.id '
        'WHERE g.model_id=? ORDER BY g.id, h.eolr', (mid,))]


def main():
    kv, log = E.seed()
    if kv is None:
        print('種不了帳號\n' + log[-800:])
        return 2
    srv = E.start_server()
    rep = {'BAN詞': BAN, 'B1_網址': E.BASE}
    shots = []
    out = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')),
                       '_m4_selfcheck_out.json')
    try:
        if not E.wait_health():
            print('server 起不來')
            return 2
        st, h = E.api_as('editor', 'GET', '/api/health')
        rep['B1_打得開'] = [st, str(h)[:120]]
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, _2, _3 = A1.run_act1(br)
                rep['A1_真畫面建好Model'] = mid

                ce = br.new_context(viewport={'width': 1900, 'height': 1080})
                ed = ce.new_page()
                E.login(ed, 'editor')
                url = '%s/ie-edit?model_id=%s&eolr=60&segment=cutting' % (E.BASE, mid)
                for row in ROWS:
                    ed.goto(url, wait_until='networkidle')
                    ed.wait_for_timeout(1500)
                    z0 = S3.read_zone(ed, ZONE)
                    nr = [r for r in z0['rows'] if r['isnew']]
                    if not nr:
                        break
                    seq = nr[-1]['seq']
                    for k, v in row.items():
                        S3.type_cell(ed, ZONE, seq, S3.SRC_CLASS.get(k, 's-' + k), v)
                    ed.locator('#btn-save').click()
                    ed.wait_for_timeout(2200)
                ed.goto(url, wait_until='networkidle')
                ed.wait_for_timeout(1800)

                # ── ★A1 · 真畫面按「合」→ 勾 1+3 → 填合計人數 → 確定 ──
                seqs = ed.evaluate(
                    "(z)=>[...document.querySelectorAll('table.zt[data-zone=\"'"
                    "+CSS.escape(z)+'\"] tbody tr[data-seq]:not([data-newrow])')]"
                    ".map(t=>t.dataset.seq)", ZONE)
                rep['A1_分區工序序號'] = seqs
                mb = ed.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] '
                                'button.btn-merge-row' % (ZONE, seqs[0])).first
                S3.bring_into_view(ed, mb)
                mb.click()
                ed.wait_for_timeout(700)
                # ★A3 · ★挑選清單這個對話框自己也要掃(★它是本輪的新畫面)
                rep['A3_合挑選清單_命中'] = ed.evaluate(SCAN, BAN)
                nm = 'SC4_editor_合挑選清單'
                E.shot(ed, nm)
                shots.append(os.path.join(E.SHOT, nm + '.png'))
                ed.locator(':is(input,select).mpick-ck[data-mpick="%s"]' % seqs[2]).check()
                ed.locator('#merge-pick-hc').fill('5')
                ed.locator('#merge-pick-ok').click()
                ed.wait_for_timeout(2500)
                rep['A1_合併後的群'] = gsnap(mid)
                rep['A2_合鈕的字'] = ed.evaluate(
                    "()=>[...new Set([...document.querySelectorAll('button.btn-merge-row')]"
                    ".map(b=>b.textContent.trim()))]")
                rep['A2_解除鈕的字'] = ed.evaluate(
                    "()=>[...new Set([...document.querySelectorAll('button.btn-unmerge')]"
                    ".map(b=>b.textContent.trim()))]")
                rep['A3_editor編輯頁_命中'] = ed.evaluate(SCAN, BAN)
                rep['B4_第一格'] = ed.evaluate(
                    "()=>{const i=document.querySelector('table.zt tbody input:not([disabled])');"
                    "return i?{cls:i.className, val:i.value}:null}")
                nm = 'SC4_editor_合併後'
                E.shot(ed, nm)
                shots.append(os.path.join(E.SHOT, nm + '.png'))

                gid = rep['A1_合併後的群'][0][0]
                POST = ('/api/model/%s/ie_group' % mid,
                        {'eolr': 60, 'segment': 'cutting', 'zone': ZONE,
                         'seqs': [int(seqs[0]), int(seqs[1])], 'headcount': 77})
                PATCH = ('/api/model/%s/ie_group/%s' % (mid, gid),
                         {'eolr': 60, 'headcount': 77})
                DEL = ('/api/model/%s/ie_group/%s' % (mid, gid), None)

                # ── ★A5① · viewer 與 manager:入口 0 + 直呼非 2xx + DB 沒改 ──
                for role in ('viewer', 'manager'):
                    c = br.new_context(viewport={'width': 1900, 'height': 1080})
                    pg = c.new_page()
                    E.login(pg, role)
                    pg.goto(url, wait_until='networkidle')
                    pg.wait_for_timeout(1800)
                    rep['A5_%s_入口節點數' % role] = pg.evaluate(ENTRY)
                    rep['B3_%s_第一眼' % role] = pg.evaluate(FIRSTLOOK)
                    rep['A3_%s_編輯頁_命中' % role] = pg.evaluate(SCAN, BAN)
                    nm = 'SC4_%s_編輯頁' % role
                    E.shot(pg, nm)
                    shots.append(os.path.join(E.SHOT, nm + '.png'))
                    b4 = gsnap(mid)
                    st1, r1 = E.api_as(role, 'POST', POST[0], POST[1])
                    st2, r2 = E.api_as(role, 'PATCH', PATCH[0], PATCH[1])
                    st3, r3 = E.api_as(role, 'DELETE', DEL[0], DEL[1])
                    rep['A5_%s_直呼三支' % role] = {
                        '合併POST': [st1, str(r1)[:110]],
                        '改合計人數PATCH': [st2, str(r2)[:110]],
                        '解除DELETE': [st3, str(r3)[:110]]}
                    rep['A5_%s_直呼後DB有沒有變' % role] = (gsnap(mid) != b4)
                    c.close()

                # ── ★A5② · 送審中(凍結):同三支 ────────────────────────
                ed.goto(url, wait_until='networkidle')
                ed.wait_for_timeout(1500)
                ed.locator('#btn-submit-review').click()
                ed.wait_for_timeout(900)
                if ed.evaluate("() => !!document.getElementById('atlas-dlg-mask')"):
                    ed.locator('#atlas-dlg-ok').click()
                ed.wait_for_timeout(2200)
                ed.goto(url, wait_until='networkidle')
                ed.wait_for_timeout(1800)
                rep['A5_送審中_editor入口節點數'] = ed.evaluate(ENTRY)
                nm = 'SC4_editor_送審中'
                E.shot(ed, nm)
                shots.append(os.path.join(E.SHOT, nm + '.png'))
                b4 = gsnap(mid)
                st1, r1 = E.api_as('editor', 'POST', POST[0], POST[1])
                st2, r2 = E.api_as('editor', 'PATCH', PATCH[0], PATCH[1])
                st3, r3 = E.api_as('editor', 'DELETE', DEL[0], DEL[1])
                rep['A5_送審中_直呼三支'] = {
                    '合併POST': [st1, str(r1)[:110]],
                    '改合計人數PATCH': [st2, str(r2)[:110]],
                    '解除DELETE': [st3, str(r3)[:110]]}
                rep['A5_送審中_直呼後DB有沒有變'] = (gsnap(mid) != b4)
                rep['A5_送審中_DB'] = gsnap(mid)

                # ── ★B2 · 四個角色各登一次 ────────────────────────────
                for role in ('editor', 'manager', 'viewer', 'admin'):
                    c = br.new_context(viewport={'width': 1900, 'height': 1080})
                    pg = c.new_page()
                    E.login(pg, role)
                    pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                    pg.wait_for_timeout(1400)
                    rep['B2_%s_登入後網址' % role] = pg.url
                    rep['B3_%s_IE總表第一眼' % role] = pg.evaluate(FIRSTLOOK)
                    rep['A3_%s_IE總表_命中' % role] = pg.evaluate(SCAN, BAN)
                    nm = 'SC4_%s_IE總表' % role
                    E.shot(pg, nm)
                    shots.append(os.path.join(E.SHOT, nm + '.png'))
                    c.close()
            finally:
                try:
                    br.close()
                except Exception:
                    pass
    finally:
        E.stop_server(srv)

    rep['A3_命中總數'] = sum(len(v) for k, v in rep.items()
                          if k.startswith('A3_') and isinstance(v, list))
    d = {}
    for s in shots:
        d.setdefault(sha(s), []).append(os.path.basename(s))
    rep['C4_截圖'] = d
    rep['C4_同輪sha256相同的張數'] = sum(len(v) - 1 for v in d.values() if len(v) > 1)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)

    def blocked(k):
        v = rep.get(k, {})
        return all(not (200 <= x[0] < 300) for x in v.values()) if v else False

    print('A3 命中總數 = %d' % rep['A3_命中總數'])
    print('C4 同輪 sha256 相同 = %d 張' % rep['C4_同輪sha256相同的張數'])
    for k in ('viewer', 'manager'):
        print('A5 %-8s 入口 %s / 直呼全擋 %s / DB有變 %s' % (
            k, rep['A5_%s_入口節點數' % k]['合計總數'],
            blocked('A5_%s_直呼三支' % k), rep['A5_%s_直呼後DB有沒有變' % k]))
    print('A5 送審中   入口 %s / 直呼全擋 %s / DB有變 %s' % (
        rep['A5_送審中_editor入口節點數']['合計總數'],
        blocked('A5_送審中_直呼三支'), rep['A5_送審中_直呼後DB有沒有變']))
    print('落檔:%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
