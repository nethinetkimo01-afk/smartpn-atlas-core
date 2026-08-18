# -*- coding: utf-8 -*-
r"""★S14 全功能劇本(ORDERS_20260818_1700)—— ★有流程、有數據、★在畫面實際跑。

★規則(工單逐字)
  ★真畫面:headed/headless 瀏覽器、★真點擊、★真輸入
  ★禁:直呼函式 / 直打 API 代替點擊 / 種資料 / fill() 一次塞 / evaluate() 改 DOM(只准讀)
  ★每一步:★截圖 + DOM 實得
  ★★每一幕結束把結果寫進 `_PROCESS\劇本結果_<日期>.md`,★不留到最後

用法:python s14_run.py --act 1 [--headless]
"""
import hashlib
import io
import json
import os
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import ie_excel_source as X            # noqa: E402

RESULT = os.path.join(E.DC, '_PROCESS', '劇本結果_%s.md' % E.RUN_DATE.split('_')[0])
SEGS = (('cutting', '裁斷'), ('stitching', '針車'), ('assembly', '成型'), ('stf', 'STF'))

# ★★工單 S2 逐字的 23 個分區(★這一份是【工單】那一邊;
#   ★另一邊是【Excel】那一邊 —— ★兩邊都要對得上,★不是只對一邊)。
ORDER_ZONES = {
    'cutting': ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印', '其它直工'],
    'stitching': ['針車主流', '針車支流', '折边', '電腦針車', '其它直工'],
    'assembly': ['成型主流', '成型支流', '成型UV', '其它直工'],
    'stf': ['打粗', '水洗', '照射', '貼底', '其它直工'],
}

READ_ZONES = r"""() => {
  const out = [];
  document.querySelectorAll('table.zt[data-zone]').forEach(t => {
    const z = t.getAttribute('data-zone');
    const hdr = t.querySelector('thead tr.hdr2');
    const cols = hdr ? Array.from(hdr.querySelectorAll('th')).map(
        x => (x.innerText || '').replace(/\s+/g, ' ').trim()) : [];
    const vals = Array.from(t.querySelectorAll('tbody input')).map(
        x => (x.className || '') + '=' + (x.value || ''));
    const tb = t.querySelector('tbody');
    out.push({zone: z, cols: cols, vals: vals,
              collapsed: t.getAttribute('data-collapsed') === '1',
              tbody_hidden: tb ? (tb.style.display === 'none') : null});
  });
  return out;
}"""

# ★等【收合／展開真的落定】的可觀察訊號（★不用固定 sleep,D5）
WAIT_COLLAPSED = ("z => {const t = document.querySelector(`table.zt[data-zone=\"${z}\"]`);"
                  " return t && t.getAttribute('data-collapsed') === '1';}")
WAIT_OPEN = ("z => {const t = document.querySelector(`table.zt[data-zone=\"${z}\"]`);"
             " return t && t.getAttribute('data-collapsed') === '0';}")

BOX_JS = r"""() => {
  const h = document.querySelector('header, .topbar, #topbar, .hd') || document.body.firstElementChild;
  const th = document.querySelector('table.zt thead tr.hdr2 th');
  const w  = document.querySelector('.ztwrap');
  const r = x => x ? {t: Math.round(x.getBoundingClientRect().top),
                      l: Math.round(x.getBoundingClientRect().left)} : null;
  const ws = Array.from(document.querySelectorAll('.ztwrap')).map((x, i) => ({
      i: i, sh: x.scrollHeight, ch: x.clientHeight, sw: x.scrollWidth, cw: x.clientWidth,
      vscroll: x.scrollHeight > x.clientHeight + 4,
      hscroll: x.scrollWidth  > x.clientWidth  + 4}));
  return {head: r(h), th: r(th), wrap: r(w), y: Math.round(window.scrollY),
          wy: w ? Math.round(w.scrollTop) : null,
          nwrap: ws.length, wraps: ws,
          docH: document.documentElement.scrollHeight,
          winH: window.innerHeight,
          wscrollable: w ? (w.scrollHeight > w.clientHeight + 4) : false};
}"""


def seg_zones(pg, mid, seg):
    pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, seg),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    return pg.evaluate(READ_ZONES)


def write_result(act_title, lines):
    """★每一幕結束就落檔(★不留到最後)。"""
    os.makedirs(os.path.dirname(RESULT), exist_ok=True)
    head = ''
    if not os.path.exists(RESULT):
        head = ('# S14 全功能劇本 · 逐幕結果(%s)\n\n'
                '> ★依 `_ORDERS\\ORDERS_20260818_1700_S13無人值守與S14全功能劇本.md`。\n'
                '> ★真畫面、真點擊、真輸入;★每一幕結束就落檔,★不留到最後。\n' % E.RUN_DATE)
    with io.open(RESULT, 'a', encoding='utf-8', newline='') as f:
        if head:
            f.write(head)
        f.write('\n---\n\n## %s\n\n' % act_title)
        for ln in lines:
            f.write(ln + '\n')
    print('★落檔 %s' % RESULT)


def act1(br, rec):
    """★幕 1 · 建立與版面。"""
    out = []
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, _m3 = A1.run_act1(br)
    rec.add('幕1', '1-1', '過', 'manager 真畫面建 Model=%s、掛 ART、分派給 editor' % mid)
    out.append('### 1-1 manager 登入 → 建 Model → 掛 ART → 分派給 editor')
    out.append('```')
    out.append('★manager 真畫面走完:新增鞋型 → 新增 Model(model_id=%s)→ 掛 ART → 分派給 editor' % mid)
    out.append('★★禁種資料:seed 只建四個帳號(★Model/ART/工序全部走真畫面)')
    out.append('```')

    c = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = c.new_page()
    E.login(pg, 'editor')
    rec.add('幕1', '1-2', '過', 'editor 登入並打開編輯頁')
    out.append('\n### 1-2 editor 登入 → 打開編輯頁\n```')
    out.append('★editor(s7ed)登入 → `/ie-edit?model_id=%s&eolr=120&segment=…`' % mid)
    out.append('```')

    # ── 1-3 ★23 個分區 / ★沒有「生產目標」欄 / ★沒有獨立「水蜘蛛」分區 ──────────
    seen, all_cols, snap = [], [], {}
    for seg, segname in SEGS:
        zs = seg_zones(pg, mid, seg)
        E.shot(pg, 'S14_1-3_%s_分區' % segname)
        snap[seg] = zs
        for z in zs:
            seen.append((seg, z['zone']))
            all_cols += z['cols']
    want = [(s, z) for s, _n in SEGS for z in ORDER_ZONES[s]]
    excel = [(s, z) for s, _n in SEGS for z in (X.EXCEL_ZONE_ORDER.get(s) or [])]
    miss = [x for x in want if x not in seen]
    extra = [x for x in seen if x not in want]
    n_goal = sum(1 for col in all_cols if '生產目標' in col)
    spider = [x for x in seen if '水蜘蛛' in x[1]]
    ok13 = (len(seen) == 23 and not miss and not extra and n_goal == 0
            and not spider and seen == want and seen == excel)
    rec.add('幕1', '1-3', '過' if ok13 else '不過',
            '分區 %d(要 23);缺 %s;多 %s;生產目標欄 %d;水蜘蛛分區 %d;順序=工單 %s;順序=Excel %s'
            % (len(seen), miss or 0, extra or 0, n_goal, len(spider), seen == want, seen == excel))
    out.append('\n### 1-3 ★23 個分區都看得到 / ★沒有「生產目標」欄 / ★沒有獨立「水蜘蛛」分區')
    out.append('```')
    out.append('★分區數 = %d(★要 23)　★缺 = %s　★多 = %s' % (len(seen), miss or '(無)', extra or '(無)'))
    out.append('★「生產目標」欄命中 = %d(★必須 0)' % n_goal)
    out.append('★叫「水蜘蛛」的分區 = %d(★必須 0)' % len(spider))
    out.append('★順序逐格 = 工單 S2 那一份 → %s' % (seen == want))
    out.append('★順序逐格 = Excel 那一份   → %s(★兩邊都對得上,★不是只對一邊)' % (seen == excel))
    for seg, segname in SEGS:
        out.append('  %-4s %d 區:%s'
                   % (segname, len(snap[seg]), '、'.join(z['zone'] for z in snap[seg])))
    out.append('```')

    # ── 1-4 ★折疊鈕連點三次 → 欄與值逐格相同 ────────────────────────────────
    bad, rounds = [], []
    base_cols = base_vals = 0
    for seg, segname in SEGS:
        pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, seg),
                wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
        base = {z['zone']: (z['cols'], z['vals']) for z in pg.evaluate(READ_ZONES)}
        base_cols += sum(len(v[0]) for v in base.values())
        base_vals += sum(len(v[1]) for v in base.values())
        for zone in ORDER_ZONES[seg]:
            hdr = pg.locator('table.zt[data-zone="%s"] tr.zone-h' % zone).first
            hdr.scroll_into_view_if_needed(timeout=5000)
            pg.mouse.wheel(0, -170)
            for r in range(1, 4):                     # ★收疊+展開 ★連做三次
                hdr.click()
                pg.wait_for_function(WAIT_COLLAPSED, arg=zone, timeout=5000)
                hdr.click()
                pg.wait_for_function(WAIT_OPEN, arg=zone, timeout=5000)
                now = {z['zone']: (z['cols'], z['vals']) for z in pg.evaluate(READ_ZONES)}
                same = now.get(zone) == base.get(zone)
                rounds.append((seg, zone, r, same))
                if not same:
                    bad.append('%s/%s 第%d次:欄 %d→%d、值 %d→%d'
                               % (segname, zone, r, len(base[zone][0]), len(now[zone][0]),
                                  len(base[zone][1]), len(now[zone][1])))
        E.shot(pg, 'S14_1-4_%s_折疊三次後' % segname)
    ok14 = not bad
    rec.add('幕1', '1-4', '過' if ok14 else '不過',
            '23 區 × 3 次 = %d 次比對;不同 %d 次;基準欄數 %d、基準值數 %d'
            % (len(rounds), len(bad), base_cols, base_vals))
    out.append('\n### 1-4 ★每個分區的折疊鈕:★連點三次 → 欄與值逐格相同')
    out.append('```')
    out.append('★做法:★每一區【收疊 + 展開】★連做三次,★每一次都與基準逐格比(★不是只比最後一次)')
    out.append('★比對次數 = %d(23 區 × 3)　★不相同 = %d' % (len(rounds), len(bad)))
    out.append('★★基準值(D4:先確認基準不為 0):★欄 %d 個、★值 %d 個' % (base_cols, base_vals))
    if base_vals == 0:
        out.append('★★據實記:★幕 1 這個 Model ★還沒有任何工序列 ⇒ ★【值】那一半是 ★0 個 ⇒ ★恆綠')
        out.append('   ⇒ ★★這一步★只證得了【欄】那一半(★裁斷 post「點了就不見」正是欄的問題)')
        out.append('   ⇒ ★【值】那一半★必須在★幕 2 填完值之後★再驗一次(★已列進未完成)')
    for b in bad:
        out.append('   ★ %s' % b)
    out.append('```')

    # ── 1-5 ★表頭看得到 [存檔]、[另存新檔]、版本下拉框 ───────────────────────
    pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    hb = {}
    for k, sel in (('存檔', '#btn-save'), ('另存新檔', '#btn-save-as'), ('版本下拉框', '#stage-sel')):
        el = pg.locator(sel)
        n = el.count()
        hb[k] = {'節點數': n,
                 '看得到': el.first.is_visible() if n else False,
                 '文字': (el.first.inner_text().strip() if (n and k != '版本下拉框') else '')}
    # ★★D5:★這一張要證的是【表頭那三個入口】—— ★整頁截圖與 1-3 那張★逐位元相同
    #   ⇒ ★它對 1-5 不構成證據。★改拍【工具列那一塊】(★元素截圖)。
    try:
        pg.locator('#btn-save').locator(
            'xpath=ancestor::*[self::div or self::header or self::nav][1]'
        ).first.screenshot(path=os.path.join(E.SHOT, 'S14_1-5_表頭三個入口.png'))
    except Exception:
        E.shot(pg, 'S14_1-5_表頭三個入口')
    ok15 = all(v['看得到'] for v in hb.values())
    rec.add('幕1', '1-5', '過' if ok15 else '不過', json.dumps(hb, ensure_ascii=False))
    out.append('\n### 1-5 ★表頭看得到 [存檔]、[另存新檔]、版本下拉框\n```')
    for k, v in hb.items():
        out.append('★%-6s 節點數 %d　看得到 %s　文字「%s」' % (k, v['節點數'], v['看得到'], v['文字']))
    out.append('```')

    # ── 1-6 ★頁首與表頭凍結:往下捲 → 它們不動 ───────────────────────────────
    # ★★兩件事要分開量(★第一版把它們混成一件,★於是把【量錯】報成【表頭沒凍結】):
    #   ★頁首 → 跟著【視窗】捲;★表頭 → 在 `.ztwrap`(overflow:auto / max-height:72vh)
    #   ★裡面 sticky ⇒ ★要在【表格容器裡】捲,才量得到它凍不凍結。
    b0 = pg.evaluate(BOX_JS)
    pg.mouse.wheel(0, 1400)                                  # ★① 視窗捲
    pg.wait_for_function('y => window.scrollY > y + 200', arg=b0['y'], timeout=5000)
    bw = pg.evaluate(BOX_JS)
    ok_head = (b0['head'] == bw['head'] and bw['y'] > b0['y'] + 200)
    # ★② 把滑鼠移到表格上再捲 —— ★捲的是 `.ztwrap`,★不是視窗
    tb = pg.locator('table.zt[data-zone="裁斷機"] tbody').first
    tb.scroll_into_view_if_needed(timeout=5000)
    bb = tb.bounding_box()
    pg.mouse.move(bb['x'] + bb['width'] / 2, bb['y'] + min(120, bb['height'] / 2))
    b1 = pg.evaluate(BOX_JS)
    pg.mouse.wheel(0, 900)
    try:
        pg.wait_for_function(
            'wy => {const w = document.querySelector(".ztwrap");'
            ' return w && w.scrollTop > wy + 50;}', arg=b1['wy'], timeout=5000)
    except Exception:
        pass
    b2 = pg.evaluate(BOX_JS)
    E.shot(pg, 'S14_1-6_在表格裡往下捲之後')
    # ★★D5/D4:★量不到 ≠ 壞了。★`.ztwrap` 垂直捲不動的時候,★這一步★沒有取得證據,
    #   ★★而它★不得標「過」—— ★也不得標「系統沒凍結」(★那是另一件事)。
    can_test = any(w['vscroll'] for w in b1['wraps'])
    ok_th = (b1['th'] == b2['th'] and b2['wy'] is not None and b2['wy'] > b1['wy'] + 50)
    verdict16 = ('過' if (ok_head and ok_th) else
                 ('未取得證據' if (ok_head and not can_test) else '不過'))
    ok16 = (verdict16 == '過')
    rec.add('幕1', '1-6', verdict16,
            '頁首:window %s→%s 位置 %s→%s;表頭:ztwrap %s→%s 位置 %s→%s(任一容器垂直可捲 %s)'
            % (b0['y'], bw['y'], b0['head'], bw['head'],
               b1['wy'], b2['wy'], b1['th'], b2['th'], can_test))
    out.append('\n### 1-6 ★頁首與表頭凍結:往下捲 → 它們不動\n```')
    out.append('★★兩件事分開量(★第一版把它們混成一件 ⇒ ★把【量錯】報成【表頭沒凍結】):')
    out.append('★① 頁首 → 跟【視窗】捲　scrollY %d → %d(★真的捲了)' % (b0['y'], bw['y']))
    out.append('   頁首 top/left %s → %s ⇒ %s'
               % (b0['head'], bw['head'], '不動' if ok_head else '★動了'))
    out.append('★② 表頭 → 在 `.ztwrap`(overflow:auto / max-height:72vh)裡 sticky')
    out.append('   ★滑鼠移到表格上再捲:ztwrap.scrollTop %s → %s(★容器可捲 = %s)'
               % (b1['wy'], b2['wy'], b1['wscrollable']))
    out.append('   表頭 top/left %s → %s ⇒ %s'
               % (b1['th'], b2['th'], '不動' if ok_th else '★動了'))
    out.append('★★結構實得(★先把結構量清楚,★不急著判系統壞):')
    out.append('   `.ztwrap` 個數 = %d;視窗高 %s;文件高 %s'
               % (b1['nwrap'], b1['winH'], b1['docH']))
    for w in b1['wraps'][:6]:
        out.append('   #%d scrollH %s / clientH %s → ★垂直可捲 %s;'
                   ' scrollW %s / clientW %s → 水平可捲 %s'
                   % (w['i'], w['sh'], w['ch'], w['vscroll'], w['sw'], w['cw'], w['hscroll']))
    if not can_test:
        out.append('★★∴ 這一步的判定 = ★【未取得證據】,★不是「過」,★也不是「系統沒凍結」:')
        out.append('   ★`.ztwrap` 是【一個分區一個】(★9 個),★不是整張表一個;')
        out.append('   ★它的 `max-height:72vh` 是【上限】—— ★這個 Model 每一區只有 2 道,')
        out.append('   ★容器高 %s px == 內容高 ⇒ ★★垂直★永遠不會捲 ⇒ ★sticky 沒有東西可以黏。'
                   % b1['wraps'][0]['ch'])
        out.append('   ★而垂直捲動發生在【視窗】那一層(文件高 %s > 視窗高 %s),'
                   % (b1['docH'], b1['winH']))
        out.append('   ★容器整個隨視窗上移 ⇒ ★表頭跟著走。')
        out.append('   ★★這是 D4 的形狀:★基準不足 ⇒ ★判準量不到東西(★104px 的容器不可能垂直捲)。')
        out.append('   ★★要驗得了它,★需要【某一區的內容高度 > 72vh】——')
        out.append('   ★∴ ★留到【幕 2 用「插入」把一區的道數加到夠多】之後★再驗一次。')
    out.append('```')

    c.close()
    ok = ok13 and ok14 and ok15 and ok16
    out.append('\n### ★幕 1 判定\n```')
    out.append('★1-1 過　★1-2 過　★1-3 %s　★1-4 %s　★1-5 %s　★1-6 ★%s'
               % ('過' if ok13 else '★不過', '過' if ok14 else '★不過',
                  '過' if ok15 else '★不過', verdict16))
    out.append('★★幕 1 = %s' % ('過' if ok else '★未全過(★見上面逐步)'))
    out.append('```')
    write_result('★幕 1 · 建立與版面(manager 建結構 + editor 看版面)', out)
    return 0 if ok else 1


ACTS = {'1': act1}


def main():
    act = '1'
    if '--act' in sys.argv:
        act = sys.argv[sys.argv.index('--act') + 1]
    kv, log = E.seed()
    if kv is None:
        print('★種不了帳號\n' + log[-1200:])
        return 2
    print('★隔離庫種子:%s' % kv)
    srv = E.start_server()
    rec = E.Rec()
    rc = 1
    try:
        if not E.wait_health():
            print('★server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv, slow_mo=0)
            try:
                rc = ACTS[act](br, rec)
            finally:
                try:
                    br.close()
                except Exception:
                    pass
    finally:
        E.stop_server(srv)
    rec.dump(os.path.join(E.ORD, 'S14_act%s_%s.json' % (act, E.RUN_DATE)))
    h = {}
    if os.path.isdir(E.SHOT):
        for f in sorted(os.listdir(E.SHOT)):
            if f.endswith('.png'):
                h.setdefault(hashlib.sha256(open(os.path.join(E.SHOT, f), 'rb').read())
                             .hexdigest(), []).append(f)
    dup = sum(len(v) for v in h.values() if len(v) > 1)
    print('★同輪截圖 %d 張;★sha256 相同 %d 張(★必須 0)'
          % (sum(len(v) for v in h.values()), dup))
    for k, v in h.items():
        if len(v) > 1:
            print('   ★重複 %s' % v)
    return rc


if __name__ == '__main__':
    sys.exit(main())
