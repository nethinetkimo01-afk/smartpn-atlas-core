# -*- coding: utf-8 -*-
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2】1-3 的「沒有生產目標欄」判準仍有效,但「23 區」已改讀來源(見 C-1415);生產目標相關舊斷言依 C-505(歷史腳本,不再當回歸判準;不刪檔、斷言未改)
r"""★S14 全功能劇本(ORDERS_20260818_1700)—— ★有流程、有數據、★在畫面實際跑。

★規則(工單逐字)
  ★真畫面:headed/headless 瀏覽器、★真點擊、★真輸入
  ★禁:直呼函式 / 直打 API 代替點擊 / 種資料 / fill() 一次塞 / evaluate() 改 DOM(只准讀)
  ★每一步:★截圖 + DOM 實得
  ★★每一幕結束把結果寫進 `3_過程\劇本結果_<日期>.md`,★不留到最後

用法:python s14_run.py --act 1 [--headless]
"""
import hashlib
import io
import json
import os
import re
import sys
import time

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import ie_excel_source as X            # noqa: E402

RESULT = os.path.join(E.DC, '3_過程', '劇本結果_%s.md' % E.RUN_DATE.split('_')[0])
SEGS = (('cutting', '裁斷'), ('stitching', '針車'), ('assembly', '成型'), ('stf', 'STF'))

# ★2026-10-12(中樞 20261012_1045 條 3):分區清單與區數【不得寫死】——一律讀 ie_excel_source.expected_zones()(⑦對照表 + 已核准修正單覆蓋層,每區帶來源標籤)。
# (原『工單 S2 逐字的 23 個分區』寫死清單已移除:那是第三份表述,加一區就會漏改。)
ORDER_ZONES = {}
for _sg, _z, _src in X.expected_zones():
    ORDER_ZONES.setdefault(_sg, []).append(_z)
N_ZONES = sum(len(v) for v in ORDER_ZONES.values())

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


HEAD = ('# S14 全功能劇本 · 逐幕結果\n\n'
        '> ★依 `3_過程\\工單\\ORDERS_20260818_1700_S13無人值守與S14全功能劇本.md`。\n'
        '> ★真畫面、真點擊、真輸入;★每一幕結束就落檔,★不留到最後。\n'
        '> ★★同一幕重跑 ⇒ ★【就地取代】那一節,★不追加(★否則同一幕會出現好幾份,\n'
        '>   ★而讀的人分不出哪一份是最後那一次)。\n')


def write_result(act_title, lines):
    """★每一幕結束就落檔(★不留到最後);★同一幕重跑 → ★就地取代那一節。"""
    os.makedirs(os.path.dirname(RESULT), exist_ok=True)
    key = act_title.split('·')[0].strip()          # 例:「★幕 5 」
    body = '\n---\n\n## %s\n\n%s\n' % (act_title, '\n'.join(lines))
    old = ''
    if os.path.exists(RESULT):
        old = io.open(RESULT, encoding='utf-8').read()
    parts = old.split('\n---\n\n## ')
    head = parts[0] if parts and parts[0].strip() else HEAD
    secs = []
    for p in parts[1:]:
        title = p.split('\n', 1)[0]
        if title.split('·')[0].strip() == key:
            continue                               # ★同一幕的舊那一節 → 丟掉
        secs.append('\n---\n\n## ' + p.rstrip('\n') + '\n')
    secs.append(body)

    def order(s):
        m = re.search(r'幕\s*(\d+)', s.split('\n', 3)[2] if s.count('\n') > 2 else s)
        return int(m.group(1)) if m else 99
    secs.sort(key=order)
    with io.open(RESULT, 'w', encoding='utf-8', newline='') as f:
        f.write(head.rstrip('\n') + '\n')
        for s in secs:
            f.write(s)
    print('★落檔 %s(★%s 這一節就地取代)' % (RESULT, key))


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
    ok13 = (len(seen) == N_ZONES and not miss and not extra and n_goal == 0
            and not spider and seen == want and seen == excel)
    rec.add('幕1', '1-3', '過' if ok13 else '不過',
            '分區 %d(要 %d,讀自來源);缺 %s;多 %s;生產目標欄 %d;水蜘蛛分區 %d;順序=工單 %s;順序=Excel %s'
            % (len(seen), N_ZONES, miss or 0, extra or 0, n_goal, len(spider), seen == want, seen == excel))
    out.append('\n### 1-3 ★全部分區(%d 區,讀自來源)都看得到 / ★沒有「生產目標」欄 / ★沒有獨立「水蜘蛛」分區' % N_ZONES)
    out.append('```')
    out.append('★分區數 = %d(★要 %d,讀自來源)　★缺 = %s　★多 = %s' % (len(seen), N_ZONES, miss or '(無)', extra or '(無)'))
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
            '%d 區 × 3 次 = %d 次比對;不同 %d 次;基準欄數 %d、基準值數 %d'
            % (N_ZONES, len(rounds), len(bad), base_cols, base_vals))
    out.append('\n### 1-4 ★每個分區的折疊鈕:★連點三次 → 欄與值逐格相同')
    out.append('```')
    out.append('★做法:★每一區【收疊 + 展開】★連做三次,★每一次都與基準逐格比(★不是只比最後一次)')
    out.append('★比對次數 = %d(%d 區 × 3)　★不相同 = %d' % (len(rounds), N_ZONES, len(bad)))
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


def act2(br, rec):
    """★幕 2 · 填值與公式。"""
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)
    c = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = c.new_page()
    E.login(pg, 'editor')
    pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    ZONE = '裁斷機'

    # ── 2-1 ★裁斷機第 1 列逐格輸入(★工單逐字的那五個值)────────────────────────
    FILL = [('層數', 'lay', 'layers_per_cut', 4), ('片數', 'qty', 'qty_per_pair', 2),
            ('標準刀數', 'cph', 'cut_per_hour', 300), ('連刀', 'il', 'interlock_cut', 1),
            ('寬放率', 'ap', 'allowance_pct', 10)]
    z0 = S3.read_zone(pg, ZONE)
    newrow = [r for r in z0['rows'] if r['isnew']]
    seq = newrow[-1]['seq'] if newrow else z0['rows'][0]['seq']
    typed = []
    for label, cls, key, val in FILL:
        ok, why = S3.type_cell(pg, ZONE, seq, cls, val)
        typed.append((label, key, val, ok, why))
    E.shot(pg, 'S14_2-1_裁斷機第1列打完')
    ok21 = all(x[3] for x in typed)
    rec.add('幕2', '2-1', '過' if ok21 else '不過',
            '；'.join('%s=%s %s' % (x[0], x[2], '打進去' if x[3] else '★' + str(x[4]))
                      for x in typed))
    out.append('### 2-1 ★裁斷機第 1 列逐格輸入(★真點真打,逐字元)\n```')
    out.append('★列 seq = %s(★畫面上那一列空白新列)' % seq)
    for label, key, val, ok, why in typed:
        out.append('★%-5s = %-4s → %s' % (label, val, '打進去' if ok else '★打不進去:' + str(why)))
    out.append('```')

    # ── 2-2 ★正常時間 / 標準時間 / 理論人數 ★自動算出,★完整精度 ───────────────
    def der(zone, seq_, keys):
        z = S3.read_zone(pg, zone)
        row = [r for r in z['rows'] if r['seq'] == seq_]
        if not row:
            return {}, {}
        # ★`read_zone` 回的 `cells` 是 ★list;★`cell_of` 吃的是 ★dict(class → cell)
        #   ⇒ ★直接傳 list 進去★永遠找不到任何一格(★而它會安靜地回 None)
        cells = {cc['cls'].split()[0]: cc for cc in row[0]['cells']}
        src = {}
        for _l, cls, key, _v in FILL:
            cc = S3.cell_of(cells, key, cls)
            src[key] = S3.num(cc['full'] if cc and cc['full'] not in (None, '') else
                              (cc['val'] if cc else None))
        got = {}
        for key, cls in keys:
            cc = S3.cell_of(cells, key, cls)
            got[key] = {'full': S3.num(cc['full']) if cc and cc['full'] not in (None, '') else None,
                        'text': (cc['val'] if cc else None),
                        'locked': bool(cc and (cc['dis'] or cc['ro'])) if cc else None}
        return src, got

    DER = [('normal_time', 'nt'), ('standard_time', 'st-out'), ('theory_operators', 'th-out')]
    # ★★打完最後一格要先【離開那一格】,★衍生欄才會重算 ——
    #   ★不等它就讀,★讀到的是【上一次重算的結果】(★而那看起來就像「公式算錯」)。
    #   ★等的是【可觀察訊號】:衍生欄的 `data-full` 有值(★不是固定 sleep,D5)。
    pg.keyboard.press('Tab')
    try:
        pg.wait_for_function(
            'a => {const r = document.querySelector(`table.zt[data-zone="裁斷機"]'
            ' tr[data-seq="${a}"]`); if (!r) return false;'
            ' const d = r.querySelector(":is(input,select).d-normal_time, :is(input,select).st-out, :is(input,select).th-out");'
            ' return !!(d && d.getAttribute("data-full"));}', arg=seq, timeout=8000)
    except Exception:
        pass
    src, got = der(ZONE, seq, DER)
    # ★★把【存檔前】那一列★逐格攤開存起來 —— ★不是存檔後再讀一次
    #   (★第一版就是讀在 reload 之後 ⇒ ★攤開的是【存檔後】那一列,★證不了存檔前的事)
    _z = S3.read_zone(pg, ZONE)
    _r = [r for r in _z['rows'] if r['seq'] == seq]
    presave_cells = ([(cc['cls'].split()[0], cc['val'], cc['full'])
                      for cc in _r[0]['cells']
                      if any(k in cc['cls'] for k in ('nt', 'normal', 'st-out', 'th-out',
                                                      'lay', 'qty', 'cph', 'il', 'ap'))]
                     if _r else [])
    exp = {k: S3.expected('cutting', ZONE, k, src) for k, _c in DER}
    # ★★存檔前判【畫面顯示值】,★存檔後判【data-full 完整精度】—— ★兩件不同的事:
    #   ★使用者打完就要【看得到】算出來的數字(★顯示值);
    #   ★而【完整精度】是存進去那一份的事 ⇒ ★分開判,★不混成一個 True/False。
    def shown_ok(k):
        txt = got.get(k, {}).get('text')
        n_ = S3.num(txt)
        return n_ is not None and S3.close(n_, exp[k])
    bad22 = [k for k, _c in DER if not shown_ok(k)]
    # ★存檔 → ★重整 → ★再讀一次(★算得出來 ≠ 存得住)
    pg.locator('#btn-save').first.click()
    try:
        pg.wait_for_function("() => {const b=document.getElementById('btn-save');"
                             " return b && !b.disabled;}", timeout=15000)
    except Exception:
        pass
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    z2 = S3.read_zone(pg, ZONE)
    saved = [r for r in z2['rows'] if not r['isnew']]
    seq2 = saved[-1]['seq'] if saved else seq
    src2, got2 = der(ZONE, seq2, DER)
    exp2 = {k: S3.expected('cutting', ZONE, k, src2) for k, _c in DER}
    bad22b = [k for k, _c in DER if not S3.close(got2.get(k, {}).get('full'), exp2[k])]
    E.shot(pg, 'S14_2-2_存檔重整後的衍生欄')
    ok22 = not bad22 and not bad22b
    rec.add('幕2', '2-2', '過' if ok22 else '不過',
            '存檔前不符 %s;存檔重整後不符 %s;實得 %s'
            % (bad22 or 0, bad22b or 0,
               {k: got2.get(k, {}).get('full') for k, _c in DER}))
    out.append('\n### 2-2 ★正常時間 / 標準時間 / 理論人數 ★自動算出(★完整精度,★讀 data-full)\n```')
    out.append('★源頭欄實得:%s' % src2)
    out.append('★TT = 3600 / 120 = %s' % (3600.0 / 120))
    for k, _c in DER:
        out.append('★%-17s 實得 %-22s 期望 %-22s 相符 %s;★鎖住 %s'
                   % (k, repr(got2.get(k, {}).get('full')), repr(exp2[k]),
                      S3.close(got2.get(k, {}).get('full'), exp2[k]),
                      got2.get(k, {}).get('locked')))
    out.append('★★存檔【前】—— ★判的是【畫面顯示值】(★打完就要看得到):')
    out.append('   ★★那一列★存檔前★的每一格(class / 顯示值 / data-full)——'
               '★先把實得攤開,★不靠猜:')
    for cls_, v_, f_ in presave_cells:
        out.append('     %-18s 顯示「%s」 data-full %s' % (cls_, v_, f_))
    for k, _c in DER:
        out.append('   %-17s 顯示「%s」/ data-full %s;期望 %s ⇒ %s'
                   % (k, got.get(k, {}).get('text'), repr(got.get(k, {}).get('full')),
                      repr(exp[k]), '相符' if k not in bad22 else '★不符'))
    out.append('★存檔前不符 %d 欄;★★存檔→重整後不符 %d 欄(★算得出來 ≠ 存得住)'
               % (len(bad22), len(bad22b)))
    out.append('```')

    # ── 2-3 ★post 標準時間留空 → 理論人數顯示「—」,★不顯示 0 ────────────────
    z3 = S3.read_zone(pg, ZONE)
    row3 = [r for r in z3['rows'] if r['seq'] == seq2]
    cells3 = ({cc['cls'].split()[0]: cc for cc in row3[0]['cells']} if row3 else {})
    posts = []
    for grp, col in S3.POST_GRP.items():
        sc = cells3.get('ps-' + col)
        tc = cells3.get('po-' + col)
        if sc is None or tc is None:
            posts.append((grp, None, None, '★畫面上找不到這一組'))
            continue
        std_empty = (sc['val'] is None or str(sc['val']).strip() == '')
        posts.append((grp, str(sc['val'] or ''), str(tc['val'] or ''),
                      '' if std_empty else '★這一組標時不是空的'))
    empty_grp = [p for p in posts if p[1] == '' and not p[3]]
    dash = [p for p in empty_grp if p[2].strip() == '—']
    zero = [p for p in empty_grp if p[2].strip() in ('0', '0.0', '0.00')]
    ok23 = bool(empty_grp) and len(dash) == len(empty_grp) and not zero
    rec.add('幕2', '2-3', '過' if ok23 else '不過',
            'post 標時留空的組 %d;顯示「—」%d;顯示 0 %d' % (len(empty_grp), len(dash), len(zero)))
    out.append('\n### 2-3 ★post 標準時間留空 → ★理論人數顯示「—」,★不顯示 0\n```')
    out.append('★★基準(D4):★標時留空的 post 組 = %d 組(★為 0 的話這條判準什麼都沒驗到)'
               % len(empty_grp))
    for grp, sv, tv, note in posts:
        out.append('★%-8s 標時「%s」→ 理論人數顯示「%s」%s' % (grp, sv, tv, note))
    out.append('★顯示「—」%d 組;★顯示 0 %d 組(★必須 0)' % (len(dash), len(zero)))
    out.append('```')

    # ── 2-4 ★小數位 = Excel 的 number_format ────────────────────────────────
    dec_bad, dec_rows = [], []
    for key, cls in DER + [(k, c) for _l, c, k, _v in FILL]:
        want = X.excel_col_dec('cutting', ZONE, key)
        cc = S3.cell_of(cells3, key, cls)
        txt = '' if not cc else str(cc['val'] or '')
        if want is None or txt == '' or S3.num(txt) is None:
            dec_rows.append((key, want, txt, '—'))
            continue
        got_dec = len(txt.split('.')[1]) if '.' in txt else 0
        ok = (got_dec == want)
        dec_rows.append((key, want, txt, '相符' if ok else '★不符'))
        if not ok:
            dec_bad.append((key, want, txt, got_dec))
    ok24 = not dec_bad
    rec.add('幕2', '2-4', '過' if ok24 else '不過',
            '比得了的欄 %d;不符 %d %s'
            % (len([r for r in dec_rows if r[3] != '—']), len(dec_bad), dec_bad or ''))
    out.append('\n### 2-4 ★小數位 = Excel 的 number_format\n```')
    for key, want, txt, note in dec_rows:
        out.append('★%-17s Excel 小數位 %-4s 畫面顯示「%s」%s' % (key, want, txt, note))
    out.append('★比得了的欄 %d;★不符 %d'
               % (len([r for r in dec_rows if r[3] != '—']), len(dec_bad)))
    out.append('```')

    # ── 2-5 ★Tab 向右跳:★只跳手填框,★公式欄與唯讀欄跳過 ─────────────────────
    first = pg.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] input:not([disabled])'
                       % (ZONE, seq2)).first
    S3.bring_into_view(pg, first)
    first.click(timeout=5000)
    ACT_JS = ("() => {const a = document.activeElement; if (!a) return null;"
              " const tr = a.closest('tr'); const t = a.closest('table.zt');"
              " return {cls: a.className || '', dis: !!a.disabled,"
              " ro: !!a.readOnly, ti: a.getAttribute('tabindex'),"
              " zone: t ? t.getAttribute('data-zone') : null,"
              " seq: tr ? tr.getAttribute('data-seq') : null};}")
    order = [pg.evaluate(ACT_JS)]
    for _i in range(14):
        pg.keyboard.press('Tab')
        pg.wait_for_timeout(40)
        order.append(pg.evaluate(ACT_JS))
    stops = [o for o in order if o]
    bad25 = [o for o in stops if o['dis'] or o['ro'] or o['ti'] == '-1'
             or o['cls'].startswith(('st-out', 'th-out', 'd-', 'po-'))]
    ok25 = (len(stops) > 3) and not bad25
    rec.add('幕2', '2-5', '過' if ok25 else '不過',
            'Tab 停了 %d 格;★停在公式/唯讀欄 %d 格' % (len(stops), len(bad25)))
    out.append('\n### 2-5 ★Tab 向右跳:★只跳手填框,★公式欄與唯讀欄跳過(★逐格記錄跳的順序)\n```')
    for i, o in enumerate(order):
        out.append('  %2d. %s' % (i, o))
    out.append('★停了 %d 格;★★停在【公式欄 / 唯讀欄 / tabindex=-1】的 = %d(★必須 0)'
               % (len(stops), len(bad25)))
    out.append('```')

    # ── 2-6 ★工序旁「×」直接刪、「插入」直接插 —— ★都不跳對話框 ────────────────
    def nrows():
        return len([r for r in S3.read_zone(pg, ZONE)['rows'] if not r['isnew']])

    def dlg_open():
        return pg.evaluate("() => {const d = document.getElementById('atlas-dlg');"
                           " return !!(d && d.offsetParent !== null);}")

    n0 = nrows()
    pg.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] .btn-ins' % (ZONE, seq2)).first.click()
    pg.wait_for_timeout(500)
    dlg_ins = dlg_open()
    try:
        pg.wait_for_function('n => document.querySelectorAll('
                             '\'table.zt[data-zone="裁斷機"] tbody tr[data-seq]\').length > n',
                             arg=n0, timeout=8000)
    except Exception:
        pass
    n1 = nrows()
    E.shot(pg, 'S14_2-6_按插入之後')
    pg.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] .btn-del' % (ZONE, seq2)).first.click()
    pg.wait_for_timeout(500)
    dlg_del = dlg_open()
    E.shot(pg, 'S14_2-6_按刪除之後')
    n2 = nrows()
    ok26 = (n1 == n0 + 1 and not dlg_ins) and (n2 == n1 - 1 and not dlg_del)
    rec.add('幕2', '2-6', '過' if ok26 else '不過',
            '插入:列數 %d→%d 跳對話框 %s;刪除:列數 %d→%d 跳對話框 %s'
            % (n0, n1, dlg_ins, n1, n2, dlg_del))
    out.append('\n### 2-6 ★工序旁「×」→ 直接刪;「插入」→ 直接插 —— ★都不跳對話框\n```')
    out.append('★★基準(D4):★動作前列數 = %d(★不是 0)' % n0)
    out.append('★插入 → 列數 %d → %d(要 +1);★跳對話框 = %s(★必須 False)' % (n0, n1, dlg_ins))
    out.append('★刪除 → 列數 %d → %d(要 -1);★跳對話框 = %s(★必須 False)' % (n1, n2, dlg_del))
    out.append('```')

    c.close()
    ok = ok21 and ok22 and ok23 and ok24 and ok25 and ok26
    out.append('\n### ★幕 2 判定\n```')
    out.append('★2-1 %s　★2-2 %s　★2-3 %s　★2-4 %s　★2-5 %s　★2-6 %s'
               % tuple('過' if x else '★不過' for x in (ok21, ok22, ok23, ok24, ok25, ok26)))
    out.append('★★幕 2 = %s' % ('過' if ok else '★未全過(★見上面逐步)'))
    out.append('```')
    write_result('★幕 2 · 填值與公式(editor 視角)', out)
    return 0 if ok else 1


def _save(pg):
    """★真按存檔鈕,★等【存檔鈕解除 disabled】這個可觀察訊號(★不用固定 sleep)。"""
    pg.locator('#btn-save').first.click()
    try:
        pg.wait_for_function("() => {const b = document.getElementById('btn-save');"
                             " return b && !b.disabled;}", timeout=20000)
    except Exception:
        pass


def _switch_eolr(pg, e):
    """★真點 EOLR 切換鈕(★不呼叫 setEolr()),★等表格重畫完。"""
    pg.locator('#eolr-%d' % e).first.click()
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    pg.wait_for_function('e => (new URL(location.href)).searchParams.get("eolr") === String(e)',
                         arg=e, timeout=8000)


# ★源頭欄 = ★兩版共用【只存一份】那一族;★`ac`／`pa-*` 是【每版各一組】⇒ 比對時排除
PER_VERSION = ('ac', 'pa-')
DERIVED = ('st-out', 'th-out', 'd-', 'po-')


def act3(br, rec):
    """★幕 3 · EOLR 兩版同源。"""
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)
    c = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = c.new_page()
    E.login(pg, 'editor')
    ZONE = '裁斷機'

    def srcmap(seq_):
        """★這一列【源頭欄】的逐格內容(★排除衍生欄與每版各一組的欄)。"""
        row = [r for r in S3.read_zone(pg, ZONE)['rows'] if r['seq'] == seq_]
        if not row:
            return {}
        m = {}
        for cc in row[0]['cells']:
            cls = cc['cls'].split()[0]
            if cls.startswith(PER_VERSION) or cls.startswith(DERIVED):
                continue
            m[cls] = cc['val']
        return m

    def cellval(seq_, cls):
        row = [r for r in S3.read_zone(pg, ZONE)['rows'] if r['seq'] == seq_]
        if not row:
            return None, None
        for cc in row[0]['cells']:
            if cc['cls'].split()[0] == cls:
                return cc['val'], cc['full']
        return None, None

    # ── 先在 ★60 版 建一道並存起來(★真點真打)──────────────────────────────
    pg.goto('%s/ie-edit?model_id=%s&eolr=60&segment=cutting' % (E.BASE, mid),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    z0 = S3.read_zone(pg, ZONE)
    newrow = [r for r in z0['rows'] if r['isnew']]
    seq = newrow[-1]['seq'] if newrow else z0['rows'][0]['seq']
    for cls, val in (('lay', 4), ('qty', 2), ('cph', 300), ('il', 1), ('ap', 10)):
        S3.type_cell(pg, ZONE, seq, cls, val)
    _save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    saved = [r for r in S3.read_zone(pg, ZONE)['rows'] if not r['isnew']]
    sq = saved[-1]['seq'] if saved else seq
    E.shot(pg, 'S14_3-0_60版建好一道')
    out.append('### 3-0 ★前置:在 **60 版** 真點真打建好一道(★下面全部以它為準)\n```')
    out.append('★列 seq = %s;★層數 4 / 片數 2 / 標準刀數 300 / 連刀 1 / 寬放率 10' % sq)
    out.append('```')

    # ── 3-1 ★在 60 版把【層數】改成 9 ────────────────────────────────────
    before60 = srcmap(sq)
    ok, why = S3.type_cell(pg, ZONE, sq, 'lay', 9)
    _save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    lay60, _f = cellval(sq, 'lay')
    E.shot(pg, 'S14_3-1_60版層數改成9')
    ok31 = ok and S3.num(lay60) == 9
    rec.add('幕3', '3-1', '過' if ok31 else '不過',
            '60 版 層數 %s → %s(打得進去 %s %s)'
            % (before60.get('lay'), lay60, ok, why if not ok else ''))
    out.append('\n### 3-1 ★在 60 版把某道的【層數】改成 9\n```')
    out.append('★★基準(D4):★改之前 60 版 層數 = %s(★不是 9 ⇒ 這條判準不是恆綠)'
               % before60.get('lay'))
    out.append('★改之後 60 版 層數 = %s' % lay60)
    out.append('```')

    # ── 3-2 ★切到 120 → ★那一格立刻是 9 ────────────────────────────────
    src60 = srcmap(sq)
    _switch_eolr(pg, 120)
    lay120, _f2 = cellval(sq, 'lay')
    src120 = srcmap(sq)
    E.shot(pg, 'S14_3-2_切到120版')
    ok32 = (S3.num(lay120) == 9)
    rec.add('幕3', '3-2', '過' if ok32 else '不過', '切到 120 之後 層數 = %s(要 9)' % lay120)
    out.append('\n### 3-2 ★切到 120 → ★那一格立刻是 9(★沒有重新載入頁面,★真點 EOLR 鈕)\n```')
    out.append('★120 版 層數 = %s' % lay120)
    out.append('```')

    # ── 3-3 ★切版前後 DOM 逐格 diff:★源頭欄差異 0 ──────────────────────
    keys = sorted(set(src60) | set(src120))
    diff = [(k, src60.get(k), src120.get(k)) for k in keys if src60.get(k) != src120.get(k)]
    ok33 = (len(src60) > 0) and not diff
    rec.add('幕3', '3-3', '過' if ok33 else '不過',
            '源頭欄 %d 格;★差異 %d 格 %s' % (len(src60), len(diff), diff or ''))
    out.append('\n### 3-3 ★切版前後 DOM 逐格 diff:★源頭欄差異 0\n```')
    out.append('★★基準(D4):★比對的源頭欄 = %d 格(★為 0 的話這條判準什麼都沒驗到)' % len(src60))
    out.append('★60 版:%s' % src60)
    out.append('★120版:%s' % src120)
    out.append('★★差異 = %d 格 %s' % (len(diff), diff or '(無)'))
    out.append('```')

    # ── 3-4 ★實際人數兩版各自;★理論人數各自(TT = 3600/EOLR)──────────────
    S3.type_cell(pg, ZONE, sq, 'ac', 7)          # 120 版 實際人數 = 7
    _save(pg)
    _switch_eolr(pg, 60)
    S3.type_cell(pg, ZONE, sq, 'ac', 5)          # 60 版 實際人數 = 5
    _save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    ac60, _ = cellval(sq, 'ac')
    st60, st60f = cellval(sq, 'st-out')
    th60, th60f = cellval(sq, 'th-out')
    E.shot(pg, 'S14_3-4_60版實際人數5')
    _switch_eolr(pg, 120)
    ac120, _ = cellval(sq, 'ac')
    st120, st120f = cellval(sq, 'st-out')
    th120, th120f = cellval(sq, 'th-out')
    E.shot(pg, 'S14_3-4_120版實際人數7')
    exp_th60 = S3.num(st60f) / (3600.0 / 60) if S3.num(st60f) is not None else None
    exp_th120 = S3.num(st120f) / (3600.0 / 120) if S3.num(st120f) is not None else None
    ok_ac = (S3.num(ac60) == 5 and S3.num(ac120) == 7)
    ok_th = (S3.close(S3.num(th60f), exp_th60) and S3.close(S3.num(th120f), exp_th120)
             and not S3.close(S3.num(th60f), S3.num(th120f)))
    ok_st = S3.close(S3.num(st60f), S3.num(st120f))
    ok34 = ok_ac and ok_th and ok_st
    rec.add('幕3', '3-4', '過' if ok34 else '不過',
            '實際人數 60=%s / 120=%s(要 5 / 7);理論人數 60=%s(期望 %s)/ 120=%s(期望 %s);'
            '標時兩版 %s vs %s(★源頭欄 ⇒ 要相同)'
            % (ac60, ac120, th60f, exp_th60, th120f, exp_th120, st60f, st120f))
    out.append('\n### 3-4 ★實際人數兩版各自;★理論人數各自(TT = 3600/EOLR)\n```')
    out.append('★實際人數  60 版 = %s(打 5)　120 版 = %s(打 7)⇒ ★兩版各自 = %s'
               % (ac60, ac120, ok_ac))
    out.append('★標準時間  60 版 = %s　120 版 = %s ⇒ ★源頭欄兩版相同 = %s'
               % (st60f, st120f, ok_st))
    out.append('★理論人數  60 版 = %s(期望 標時/(3600/60) = %s)' % (th60f, exp_th60))
    out.append('★理論人數  120版 = %s(期望 標時/(3600/120) = %s)' % (th120f, exp_th120))
    out.append('★★兩版理論人數★不相同 = %s(★相同的話 TT 沒有跟著版本走)'
               % (not S3.close(S3.num(th60f), S3.num(th120f))))
    out.append('★顯示值:60 版「%s」/ 120 版「%s」' % (th60, th120))
    out.append('```')

    c.close()
    ok = ok31 and ok32 and ok33 and ok34
    out.append('\n### ★幕 3 判定\n```')
    out.append('★3-1 %s　★3-2 %s　★3-3 %s　★3-4 %s'
               % tuple('過' if x else '★不過' for x in (ok31, ok32, ok33, ok34)))
    out.append('★★幕 3 = %s' % ('過' if ok else '★未全過(★見上面逐步)'))
    out.append('```')
    write_result('★幕 3 · EOLR 兩版同源(editor 視角)', out)
    return 0 if ok else 1


def act4(br, rec):
    """★幕 4 · 機台下拉。"""
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)
    c = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = c.new_page()
    E.login(pg, 'editor')

    # ★工單 S9:★第一層 = Jim 的檔的【分頁名】,★而畫面上的第一層就是【段頁籤】
    LAYER1 = [('stitching', 'Stitching', '針車', '針車主流', 20),
              ('assembly', 'Assembly', '成型', '成型主流', 29),
              ('stf', 'Stockfitting', 'STF', '打粗', 14)]

    # ★★C-741（2026-08-21，E8／G-32）：★機種那一格★已經是真的 `<select>`：
    #   ①`<datalist id="mtlist">` **不再輸出**（沒有人用的那一份清單必然先過期，D-42）
    #     ⇒ ★選項改從 `<select>` 自己的 `<option>` 讀（★那才是使用者真的看到的清單）；
    #   ②「有沒有下拉」的判準從 `list=` 改成【tag 是不是 SELECT】——★這是**變嚴**：
    #     `list=` 只是「旁邊掛一張建議清單、仍然可以亂打」，`<select>` 是「打都打不進去」。
    #   ★★空值那一個 option **不算一個機種** —— ★不扣掉的話 4-4 的「20/29/14」
    #     會全部各多一個，而那是一個**看起來很像對的錯**。
    #   ★退路留著（`has_datalist`）：★真的退回 `<input list=>` 時這一支仍量得到，
    #     ★而 4-1 的判準吃的是「有下拉」不是「一定是 select」。
    MT_JS = r"""() => {
      const inp = document.querySelector('table.zt :is(input,select).s-machine_type,'
                                       + ' table.zt :is(input,select).s-equipment_type');
      const isSel = !!inp && inp.tagName === 'SELECT';
      const lid = inp ? inp.getAttribute('list') : null;
      const dl = lid ? document.getElementById(lid) : null;
      const src = isSel ? inp : dl;
      const opts = src ? Array.from(src.querySelectorAll('option'))
          .filter(o => o.value !== '')
          .map(o => ({v: o.value, l: o.getAttribute('label') || o.textContent || ''})) : null;
      return {has_input: !!inp, is_select: isSel, list_attr: lid || '',
              has_datalist: isSel || !!dl,
              n: opts ? opts.length : 0, opts: opts ? opts.slice(0, 60) : []};
    }"""

    rows41 = []
    for seg, l1, segname, zone, want_n in LAYER1:
        pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, seg),
                wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
        d = pg.evaluate(MT_JS)
        # ★★D5:★整頁截圖與 1-3 那張★逐位元相同 ⇒ ★它對「這一段有機台下拉」不構成證據。
        #   ⇒ ★改拍【那個分區的表格】(★元素截圖):★看得到「所用工具/機器名稱」那一欄。
        try:
            pg.locator('table.zt[data-zone="%s"]' % zone).first.screenshot(
                path=os.path.join(E.SHOT, 'S14_4-%s_機台下拉.png' % l1))
        except Exception:
            E.shot(pg, 'S14_4-%s_機台下拉' % l1)
        # ★越文 + 中文:★label 要與 value(中文名)不同,★且 label 裡看得到中文名
        both = [o for o in d['opts'] if o['l'] and o['v'] and o['l'].strip() != o['v'].strip()]
        rows41.append((seg, l1, segname, zone, want_n, d, len(both)))

    # ── 4-1 / 4-2 ★點得開下拉;★第一層 = 三個分頁 ──────────────────────────
    ok41 = all(d['has_input'] and d['has_datalist'] for _s, _l, _n, _z, _w, d, _b in rows41)
    rec.add('幕4', '4-1/4-2', '過' if ok41 else '不過',
            '；'.join('%s:輸入格 %s 下拉 %s' % (l1, d['has_input'], d['has_datalist'])
                      for _s, l1, _n, _z, _w, d, _b in rows41))
    out.append('### 4-1 / 4-2 ★機器名稱欄點得開下拉;★第一層 = 三個分頁\n```')
    out.append('★工單 S9:★第一層 = Jim 的檔的【分頁名】Stitching / Assembly / Stockfitting')
    out.append('★畫面上的第一層 = ★段頁籤(★使用者先選段,★下拉只給那一段的機器)')
    for _s, l1, segname, _z, _w, d, _b in rows41:
        out.append('★%-13s(%s)機器名稱輸入格 = %s;★下拉清單 = %s(list="%s")'
                   % (l1, segname, d['has_input'], d['has_datalist'], d['list_attr']))
    out.append('```')

    # ── 4-3 ★第二層:越文 + 中文 ────────────────────────────────────────
    ok43 = all(b > 0 and b == d['n'] for _s, _l, _n, _z, _w, d, b in rows41)
    rec.add('幕4', '4-3', '過' if ok43 else '不過',
            '；'.join('%s:%d/%d 個選項的顯示名與存值不同(越文+中文)'
                      % (l1, b, d['n']) for _s, l1, _n, _z, _w, d, b in rows41))
    out.append('\n### 4-3 ★第二層:該分頁的機器,★顯示越文 + 中文\n```')
    for _s, l1, _n, _z, _w, d, b in rows41:
        out.append('★%-13s 選項 %d 個;★顯示名(label)與存值(value,中文)★不同的 = %d'
                   % (l1, d['n'], b))
        for o in d['opts'][:3]:
            out.append('     value「%s」 label「%s」' % (o['v'], o['l']))
    out.append('```')

    # ── 4-4 ★三段選項數 20 / 29 / 14 ──────────────────────────────────
    bad44 = [(l1, d['n'], w) for _s, l1, _n, _z, w, d, _b in rows41 if d['n'] != w]
    ok44 = not bad44
    rec.add('幕4', '4-4', '過' if ok44 else '不過',
            '；'.join('%s %d(要 %d)' % (l1, d['n'], w)
                      for _s, l1, _n, _z, w, d, _b in rows41))
    out.append('\n### 4-4 ★三段選項數:20 / 29 / 14(★合計 63)\n```')
    tot = 0
    for _s, l1, _n, _z, w, d, _b in rows41:
        tot += d['n']
        out.append('★%-13s 實得 %d　要 %d　%s' % (l1, d['n'], w, '相符' if d['n'] == w else '★不符'))
    out.append('★合計 實得 %d　要 63　%s' % (tot, '相符' if tot == 63 else '★不符'))
    out.append('```')

    # ── 4-5 ★裁斷段★沒有機器名稱下拉 ──────────────────────────────────
    pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    dcut = pg.evaluate(MT_JS)
    ncut = pg.evaluate("() => document.querySelectorAll('table.zt :is(input,select).s-machine_type,"
                       " table.zt :is(input,select).s-equipment_type').length")
    # ★★D5:同上 —— ★改拍【裁斷機那個分區的表格】,★證得了「這一欄不在裡面」
    try:
        pg.locator('table.zt[data-zone="裁斷機"]').first.screenshot(
            path=os.path.join(E.SHOT, 'S14_4-5_裁斷段沒有機台下拉.png'))
    except Exception:
        E.shot(pg, 'S14_4-5_裁斷段沒有機台下拉')
    ok45 = (ncut == 0 and not dcut['has_input'])
    rec.add('幕4', '4-5', '過' if ok45 else '不過',
            '裁斷段 機器名稱輸入格節點數 = %d(要 0);下拉 = %s' % (ncut, dcut['has_datalist']))
    out.append('\n### 4-5 ★裁斷段 9 個分區★沒有機器名稱下拉(★分區本身就是機台,Jim 2026-08-18)\n```')
    out.append('★★D2 ①:「看不到」的定義是【★入口節點數 = 0】,★不是「點了被擋」')
    out.append('★裁斷段 機器名稱輸入格節點數 = **%d**(★必須 0)' % ncut)
    out.append('★★對照組(★這一半常被漏掉):★同一輪針車/成型/STF ★都有(見 4-1),'
               '★否則「全部都沒有」也會過,★而那代表功能壞了')
    out.append('```')

    # ── 4-6 ★選一個 → 存檔 → 重整 → ★還在 ─────────────────────────────
    seg46, _l1, _sn, zone46, _w, d46, _b = rows41[0]
    pick = d46['opts'][0]['v'] if d46['opts'] else None
    pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, seg46),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    z = S3.read_zone(pg, zone46)
    newrow = [r for r in z['rows'] if r['isnew']]
    seq = newrow[-1]['seq'] if newrow else z['rows'][0]['seq']
    for cls, val in (('nt', 12), ('ap', 10)):
        S3.type_cell(pg, zone46, seq, cls, val)
    okpick, why = S3.type_cell(pg, zone46, seq, 's-machine_type', pick)
    _save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    saved = [r for r in S3.read_zone(pg, zone46)['rows'] if not r['isnew']]
    back = None
    if saved:
        for cc in saved[-1]['cells']:
            if cc['cls'].split()[0] in ('s-machine_type', 's-equipment_type'):
                back = cc['val']
    E.shot(pg, 'S14_4-6_選機台存檔重整後')
    ok46 = (pick is not None and back is not None and str(back).strip() == str(pick).strip())
    rec.add('幕4', '4-6', '過' if ok46 else '不過',
            '選「%s」(打得進去 %s %s)→ 存檔重整後 = 「%s」' % (pick, okpick, why if not okpick else '', back))
    out.append('\n### 4-6 選一個 → 存檔 → 重整 → ★還在\n```')
    out.append('★在 %s / %s 第 %s 道選「%s」' % (seg46, zone46, seq, pick))
    out.append('★存檔 → 重整 → 實得「%s」⇒ %s' % (back, '還在' if ok46 else '★不見了'))
    out.append('```')

    c.close()
    ok = ok41 and ok43 and ok44 and ok45 and ok46
    out.append('\n### ★幕 4 判定\n```')
    out.append('★4-1/4-2 %s　★4-3 %s　★4-4 %s　★4-5 %s　★4-6 %s'
               % tuple('過' if x else '★不過' for x in (ok41, ok43, ok44, ok45, ok46)))
    out.append('★★幕 4 = %s' % ('過' if ok else '★未全過(★見上面逐步)'))
    out.append('```')
    write_result('★幕 4 · 機台下拉(editor 視角)', out)
    return 0 if ok else 1


def act5(br, rec):
    """★幕 5 · 實際人數與合併。"""
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)
    c = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = c.new_page()
    E.login(pg, 'editor')
    SEG, ZONE = 'stitching', '針車主流'
    pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, SEG),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def rows():
        return [r for r in S3.read_zone(pg, ZONE)['rows'] if not r['isnew']]

    def cellof(r, cls):
        for cc in r['cells']:
            if cc['cls'].split()[0] == cls:
                return cc
        return None

    def newseq():
        z = S3.read_zone(pg, ZONE)
        nr = [r for r in z['rows'] if r['isnew']]
        return nr[-1]['seq'] if nr else None

    # ── 前置:真點真打建 4 道(★正常時間各不同 ⇒ 理論人數各不同,★不是恆綠)──────
    #   ★工序名也真打:★5-3 的清單有一欄是【工序/部件名】——★留空就量不到那一欄
    #   ★★另一個分區(針車支流)也建 2 道:★「不得跨分區」如果別的分區是空的,
    #     ★那條判準★恆綠(D4)——★有 2 道在旁邊,清單多收一列就會被抓到。
    NT = [12, 18, 24, 30]
    PN = ['前幫車縫', '鞋舌貼合', '鞋口折邊', '商標車縫']
    for v, nm in zip(NT, PN):
        s = newseq()
        S3.type_cell(pg, ZONE, s, 'nt', v)
        S3.type_cell(pg, ZONE, s, 'ap', 10)
        S3.type_cell(pg, ZONE, s, 'pn', nm)
        _save(pg)
        pg.reload(wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    ZONE2 = '針車支流'

    def newseq2():
        z2 = S3.read_zone(pg, ZONE2)
        nr = [r for r in z2['rows'] if r['isnew']]
        return nr[-1]['seq'] if nr else None

    for v, nm in ((15, '支流甲'), (21, '支流乙')):
        s = newseq2()
        S3.type_cell(pg, ZONE2, s, 'nt', v)
        S3.type_cell(pg, ZONE2, s, 'ap', 10)
        S3.type_cell(pg, ZONE2, s, 'pn', nm)
        _save(pg)
        pg.reload(wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    rs = rows()
    rs2 = [r for r in S3.read_zone(pg, ZONE2)['rows'] if not r['isnew']]
    S3.shot_zone(pg, ZONE, 'S14_5-0_針車主流建好4道')
    out.append('### 5-0 ★前置:在 針車主流 真點真打建 **4 道**'
               '(正常時間 12/18/24/30、寬放率 10、工序名各不同)\n```')
    out.append('★實得列數 = %d(★D4 基準,★不是 0)' % len(rs))
    out.append('★★另一個分區【%s】也建了 %d 道 —— ★這是 5-3「不得跨分區」的【對照組】:'
               % (ZONE2, len(rs2)))
    out.append('   ★旁邊如果是空的,「清單只有本分區」這條判準★恆綠(D4)。')
    out.append('```')

    # ── 5-1 ★實際人數★預設 = 理論人數 ────────────────────────────────────
    pairs = []
    for r in rs:
        th = cellof(r, 'th-out')
        ac = cellof(r, 'ac')
        pairs.append((r['seq'], S3.num(th['full']) if th and th['full'] else None,
                      S3.num(ac['full']) if (ac and ac['full']) else S3.num(ac['val']) if ac else None))
    # ★★C-620:★分區小計也要跟著 —— ★一格都沒手動填的分區,★小計不得是空的
    zsum = pg.evaluate("z => {const td = document.querySelector("
                       "`td[data-zone-ac=\"${z}\"]`);"
                       " return td ? (td.textContent||'').trim() : null;}", ZONE)
    want_sum = sum(t for _s, t, _a in pairs if t is not None)
    ok_sum = (S3.num(zsum) is not None and S3.close(S3.num(zsum), want_sum))
    ok51 = (bool(pairs)
            and all(t is not None and a is not None and S3.close(t, a) for _s, t, a in pairs)
            and ok_sum)
    rec.add('幕5', '5-1', '過' if ok51 else '不過',
            '；'.join('第%s道 理論 %s / 實際 %s' % p for p in pairs)
            + '；分區實際人數小計 %s(期望 %s)' % (zsum, want_sum))
    out.append('\n### 5-1 ★實際人數★預設 = 理論人數\n```')
    for s_, t_, a_ in pairs:
        out.append('★第 %s 道　理論人數 %s　實際人數 %s　%s'
                   % (s_, t_, a_, '相同' if (t_ is not None and a_ is not None
                                             and S3.close(t_, a_)) else '★不同'))
    out.append('★★理論人數★彼此不同(%s)⇒ ★這條判準不是「都等於同一個數字」的恆綠'
               % sorted({t for _s, t, _a in pairs}))
    out.append('★★分區【實際人數小計】= %s(★期望 = 理論人數合計 %s)⇒ %s'
               % (zsum, want_sum, '相符' if ok_sum else '★不符'))
    out.append('   ★這一半比顯示更重要:★F-052 的「ART 段 MP = 該段實際人數加總」吃的就是它')
    out.append('```')

    # ── 5-2 ★手動改一格 → 理論人數再變 → ★那一格不被蓋回 ────────────────
    tgt = rs[0]['seq']
    S3.type_cell(pg, ZONE, tgt, 'ac', 9)
    _save(pg)
    S3.type_cell(pg, ZONE, tgt, 'nt', 36)          # ★理論人數會跟著變
    _save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    r0 = [r for r in rows() if r['seq'] == tgt][0]
    th_after = S3.num(cellof(r0, 'th-out')['full'])
    ac_after = S3.num(cellof(r0, 'ac')['val'])
    th_before = [t for s_, t, _a in pairs if s_ == tgt][0]
    ok52 = (ac_after == 9) and (th_after is not None and not S3.close(th_after, th_before))
    rec.add('幕5', '5-2', '過' if ok52 else '不過',
            '實際人數改 9 之後又改正常時間:理論人數 %s → %s;實際人數 = %s(要 9)'
            % (th_before, th_after, ac_after))
    out.append('\n### 5-2 ★手動改一格 → 理論人數再變 → ★那一格★不被蓋回\n```')
    out.append('★第 %s 道 實際人數 手動改成 **9**' % tgt)
    out.append('★再把正常時間 改成 36 ⇒ ★理論人數 %s → %s(★真的變了 = %s)'
               % (th_before, th_after,
                  th_after is not None and not S3.close(th_after, th_before)))
    out.append('★★而實際人數 = **%s**(★要 9 ⇒ ★沒有被蓋回)' % ac_after)
    out.append('```')

    # ── 5-3 ★點某列實際人數旁的「合」→ ★跳出【該分區所有工序】清單 ──────────
    MB_JS = ("z => {const t = document.querySelector(`table.zt[data-zone=\"${z}\"]`);"
             " if (!t) return null;"
             " const bs = Array.from(t.querySelectorAll('button.btn-merge-row'));"
             " return {n: bs.length, txt: bs.map(b => (b.innerText||'').trim()),"
             " inAcCell: bs.every(b => {const td = b.closest('td');"
             "   return !!(td && td.querySelector(':is(input,select).ac'));})};}")
    mb = pg.evaluate(MB_JS, ZONE)
    clicked = int(rs[0]['seq'])
    first_mb = pg.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] button.btn-merge-row'
                          % (ZONE, clicked)).first
    S3.bring_into_view(pg, first_mb)
    first_mb.click()
    # ★等不到清單★不是例外,★是【這一步不過】——★紅向那一輪就是要走到這裡並記下「不過」。
    #   ★丟例外會讓 5-3 連一行實得都印不出來,★那樣紅向永遠「沒跑到」而不是「翻紅」。
    try:
        pg.wait_for_selector('#merge-pick', timeout=8000)
    except Exception:
        pass
    PICK_JS = ("() => {const d = document.getElementById('merge-pick');"
               " if (!(d && d.offsetParent !== null)) return null;"
               " const hd = Array.from(d.querySelectorAll('#merge-pick-tbl thead th'))"
               "              .map(x => (x.innerText||'').trim());"
               " const rs = Array.from(d.querySelectorAll('#merge-pick-tbl tbody tr[data-mpick-seq]'))"
               "   .map(tr => ({seq: +tr.getAttribute('data-mpick-seq'),"
               "     name: (tr.querySelector('.mpick-name').innerText||'').trim(),"
               "     act:  (tr.querySelector('.mpick-act').innerText||'').trim(),"
               "     ck:   tr.querySelector(':is(input,select).mpick-ck').checked}));"
               " return {title: (document.getElementById('merge-pick-title').innerText||'').trim(),"
               "         head: hd, rows: rs,"
               "         hc: !!document.getElementById('merge-pick-hc')};}")
    pk = pg.evaluate(PICK_JS)
    E.shot(pg, 'S14_5-3_按了合_該分區所有工序清單')
    zseqs = sorted(int(r['seq']) for r in rs)
    pseqs = sorted(r['seq'] for r in pk['rows']) if pk else []
    z2seqs = sorted(int(r['seq']) for r in rs2)
    # ★★兩個分區的序號【都從 1 起算】⇒ ★用序號比對「有沒有混進來」★量不到東西。
    #   ★∴ 跨分區這一條★改用【工序名】比對 —— ★名字全庫唯一,★混進來一眼看得到。
    pnames = [r['name'] for r in pk['rows']] if pk else []
    z2names = [c['val'] for r in rs2 for c in r['cells'] if c['cls'].split()[0] == 'pn']
    ok_all = (pseqs == zseqs)
    ok_cross = bool(z2names) and not (set(pnames) & set(z2names))
    ok_head = (pk is not None
               and pk['head'] == ['勾選', '序號', '工序／部件名', '目前實際人數'])
    ok_pre = (pk is not None
              and [r['seq'] for r in pk['rows'] if r['ck']] == [clicked])
    ok_name = (pk is not None and all(r['name'] for r in pk['rows']))
    ok53 = ok_all and ok_cross and ok_head and ok_pre and ok_name and bool(pk and pk['hc'])
    rec.add('幕5', '5-3', '過' if ok53 else '不過',
            '清單列 %s(本分區 %s);另一分區的工序名 %s ★沒混進來 = %s;欄頭 %s;'
            '預設勾起來的 = %s(按的是第 %s 道);名稱欄都非空 = %s'
            % (pseqs, zseqs, z2names, ok_cross,
               pk['head'] if pk else None,
               [r['seq'] for r in pk['rows'] if r['ck']] if pk else None,
               clicked, ok_name))
    out.append('\n### 5-3 ★點某列實際人數旁的「合」→ ★跳出【該分區所有工序】清單\n```')
    out.append('★「合」鈕:★%d 顆;★顯示文字 = %s;★★都在【實際人數格】裡 = %s'
               % (mb['n'], sorted(set(mb['txt'])), mb['inAcCell']))
    out.append('★按第 %s 道那一顆 ⇒ ★對話框標題 = 「%s」' % (clicked, pk['title'] if pk else '★沒跳'))
    out.append('★★欄頭實得 = %s　(★工單逐字要:勾選 | 序號 | 工序/部件名 | 目前實際人數)'
               % (pk['head'] if pk else None))
    out.append('★★清單逐列:')
    for r in (pk['rows'] if pk else []):
        out.append('   %s 第 %s 道　%s　目前實際人數 %s'
                   % ('☑' if r['ck'] else '☐', r['seq'], r['name'], r['act']))
    out.append('★★【該分區所有工序】= %s;★本分區實得 = %s ⇒ %s'
               % (pseqs, zseqs, '★一道不多一道不少' if ok_all else '★對不上'))
    out.append('★★【不得跨分區】對照組:★同一頁的「%s」有 %s 這幾道(工序名 %s)'
               % (ZONE2, z2seqs, z2names))
    out.append('   ⇒ ★清單裡的工序名 = %s ⇒ ★★一個都沒有混進來 = %s' % (pnames, ok_cross))
    out.append('   ★★兩區的序號【都從 1 起算】⇒ ★用序號比對量不到東西,★∴ 用工序名比對。')
    out.append('   ★★這一半是 D4:★旁邊那個分區如果是空的,這條判準★恆綠。')
    out.append('★★【被按的那一列預設勾起來】:★勾起來的 = %s(★按的是第 %s 道)= %s'
               % ([r['seq'] for r in pk['rows'] if r['ck']] if pk else None, clicked, ok_pre))
    out.append('★合計人數輸入框 `#merge-pick-hc` 在對話框裡 = %s' % bool(pk and pk['hc']))
    out.append('```')

    # ── 5-4 ★勾選 3 道 → 填合計人數 5 → 確定 ──────────────────────────────
    pick3 = zseqs[:3]
    for sq in pick3[1:]:
        ck = pg.locator('#merge-pick :is(input,select).mpick-ck[data-mpick="%s"]' % sq).first
        ck.click()
    hcbox = pg.locator('#merge-pick-hc').first
    hcbox.click()
    pg.keyboard.type('5', delay=20)
    E.shot(pg, 'S14_5-4_勾了3道並填合計人數5')
    ck_now = pg.evaluate("() => Array.from(document.querySelectorAll('#merge-pick :is(input,select).mpick-ck'))"
                         ".filter(x => x.checked).map(x => +x.getAttribute('data-mpick'))")
    hc_now = pg.evaluate("() => document.getElementById('merge-pick-hc').value")
    # ★合併前的逐格值(★5-7 要逐格對回來,★所以在按下【確定】之前先量)
    def snap():
        d = {}
        for r in rows():
            ac = cellof(r, 'ac')
            th = cellof(r, 'th-out')
            st = cellof(r, 'st-out')
            d[int(r['seq'])] = (S3.num(ac['val']) if ac else None,
                           S3.num(th['full']) if th and th['full'] else None,
                           S3.num(st['full']) if st and st['full'] else None)
        return d
    before = snap()
    order_before = [int(r['seq']) for r in rows()]
    pg.locator('#merge-pick-ok').first.click()
    pg.wait_for_selector('#merge-pick', state='detached', timeout=10000)
    pg.wait_for_selector('table.zt[data-zone="%s"] td[data-group-cell]' % ZONE, timeout=15000)
    S3.shot_zone(pg, ZONE, 'S14_5-4_合併之後的針車主流')
    ok54 = (sorted(ck_now) == sorted(pick3) and hc_now == '5')
    rec.add('幕5', '5-4', '過' if ok54 else '不過',
            '勾了 %s、合計人數框打了「%s」→ 按【確定】' % (sorted(ck_now), hc_now))
    out.append('\n### 5-4 ★勾選 3 道 → 填合計人數 5 → 確定\n```')
    out.append('★勾起來的 = %s(★要 3 道:%s)' % (sorted(ck_now), pick3))
    out.append('★合計人數框實得 = 「%s」(★逐字元打進去,★不是 fill())' % hc_now)
    out.append('★按【確定】→ ★對話框關掉、★畫面出現群組格 = True')
    out.append('```')

    # ── 5-5 ★那 3 道排在一起;序號不重編;實際人數合併成一格顯示 5 ─────────────
    after_rows = rows()
    order_after = [int(r['seq']) for r in after_rows]
    G_JS = ("z => {const t = document.querySelector(`table.zt[data-zone=\"${z}\"]`);"
            " const td = t.querySelector('td[data-group-cell]');"
            " if (!td) return null;"
            " const tr = td.closest('tr');"
            " const all = Array.from(t.querySelectorAll('tbody tr[data-seq]:not([data-newrow])'));"
            " const st = all.indexOf(tr); const n = +td.getAttribute('rowspan');"
            " return {gid: +td.getAttribute('data-group-cell'), rowspan: n,"
            "   hc: (td.querySelector(':is(input,select).ghc')||{}).value,"
            "   members: all.slice(st, st + n).map(x => +x.dataset.seq),"
            "   unmerge: !!td.querySelector('button.btn-unmerge'),"
            "   acInputs: t.querySelectorAll('tbody :is(input,select).ac').length};}")
    g = pg.evaluate(G_JS, ZONE)
    ok_adj = (g is not None and sorted(g['members']) == pick3)
    ok_seq = (order_after == order_before)
    ok_one = (g is not None and g['rowspan'] == 3 and (g['hc'] or '') == '5')
    ok55 = ok_adj and ok_seq and ok_one
    rec.add('幕5', '5-5', '過' if ok55 else '不過',
            '群成員 %s(要 %s、排在一起);序號順序 %s → %s;合計格 rowspan=%s 值=%s'
            % (g['members'] if g else None, pick3, order_before, order_after,
               g['rowspan'] if g else None, g['hc'] if g else None))
    out.append('\n### 5-5 ★那 3 道排在一起;★序號不重編;★實際人數合併成一格顯示 5\n```')
    out.append('★群裡連續的那幾列 = %s(★要 %s)⇒ ★排在一起 = %s'
               % (g['members'] if g else None, pick3, ok_adj))
    out.append('★★序號:合併前 %s → 合併後 %s ⇒ ★沒有重編 = %s'
               % (order_before, order_after, ok_seq))
    out.append('★★實際人數:★整群共用【一格】(rowspan = %s)、★格子裡 = 「%s」'
               % (g['rowspan'] if g else None, g['hc'] if g else None))
    out.append('★那一格旁邊有【解除】鈕 = %s;★該分區剩下的獨立實際人數框 = %s 個'
               % (g['unmerge'] if g else None, g['acInputs'] if g else None))
    out.append('```')

    # ── 5-6 ★分區小計 = 未入群各道 + 5;理論人數與標時一格不動 ────────────────
    zsum2 = pg.evaluate("z => {const td = document.querySelector("
                        "`td[data-zone-ac=\"${z}\"]`);"
                        " return td ? (td.textContent||'').trim() : null;}", ZONE)
    outside = [sq for sq in order_after if sq not in pick3]
    want2 = sum((before[sq][0] or 0) for sq in outside) + 5
    ok_sum2 = (S3.num(zsum2) is not None and S3.close(S3.num(zsum2), want2))
    after = snap()
    same_th = [sq for sq in order_after
               if (before[sq][1] is None) == (after[sq][1] is None)
               and (before[sq][1] is None or S3.close(before[sq][1], after[sq][1]))]
    same_st = [sq for sq in order_after
               if (before[sq][2] is None) == (after[sq][2] is None)
               and (before[sq][2] is None or S3.close(before[sq][2], after[sq][2]))]
    ok56 = ok_sum2 and len(same_th) == len(order_after) and len(same_st) == len(order_after)
    rec.add('幕5', '5-6', '過' if ok56 else '不過',
            '分區小計 %s(期望 未入群 %s 合計 %s + 群 5 = %s);理論人數不動 %d/%d;標時不動 %d/%d'
            % (zsum2, outside, want2 - 5, want2, len(same_th), len(order_after),
               len(same_st), len(order_after)))
    out.append('\n### 5-6 ★分區小計 = 未入群各道 + 5(★群只算一次);★理論人數與標時一格不動\n```')
    out.append('★未入群的道 = %s,★它們的實際人數 = %s ⇒ 合計 %s'
               % (outside, [before[sq][0] for sq in outside], want2 - 5))
    out.append('★★分區【實際人數小計】實得 = %s(★期望 %s + 群 5 = %s)⇒ %s'
               % (zsum2, want2 - 5, want2, '相符' if ok_sum2 else '★不符'))
    out.append('   ★★群裡那 3 道的實際人數(%s)★沒有被加進去 ⇒ ★群只算一次'
               % [before[sq][0] for sq in pick3])
    out.append('★理論人數 合併前後逐格相同 = %d / %d 道' % (len(same_th), len(order_after)))
    out.append('★標準時間 合併前後逐格相同 = %d / %d 道' % (len(same_st), len(order_after)))
    out.append('```')

    # ── 5-7 ★按【解除】→ 3 道實際人數逐格回到合併前;序號不重排 ────────────────
    ub = pg.locator('table.zt[data-zone="%s"] button.btn-unmerge' % ZONE).first
    S3.bring_into_view(pg, ub)
    ub.click()
    pg.wait_for_selector('#atlas-dlg', timeout=8000)
    E.shot(pg, 'S14_5-7_按解除的確認框')
    pg.locator('#atlas-dlg-ok').first.click()
    # ★★等【解除真的落定】的可觀察訊號:★那張表★重新畫好了(★4 個獨立實際人數框都在)
    #   ★而且★群組格已經不在。★只等 `detached` 不夠 —— `load()` 會把整張表拆掉再畫，
    #   ★拆掉的那一瞬間「群組格不在」也成立,★而那時整張表也不在(★上一趟就是這樣炸的)。
    pg.wait_for_function(
        "a => {const t = document.querySelector(`table.zt[data-zone=\"${a[0]}\"]`);"
        " if (!t) return false;"
        " if (t.querySelector('td[data-group-cell]')) return false;"
        " return t.querySelectorAll('tbody :is(input,select).ac').length >= a[1];}",
        arg=[ZONE, len(rs)], timeout=20000)
    S3.shot_zone(pg, ZONE, 'S14_5-7_解除之後的針車主流')
    un = snap()
    order_un = [int(r['seq']) for r in rows()]
    back = [sq for sq in pick3
            if (before[sq][0] is None) == (un[sq][0] is None)
            and (before[sq][0] is None or S3.close(before[sq][0], un[sq][0]))]
    ok57 = (len(back) == 3 and order_un == order_after)
    rec.add('幕5', '5-7', '過' if ok57 else '不過',
            '解除後 %s 的實際人數 %s(合併前 %s);序號順序 %s → %s'
            % (pick3, [un[sq][0] for sq in pick3], [before[sq][0] for sq in pick3],
               order_after, order_un))
    out.append('\n### 5-7 ★點合計人數旁的【解除】→ ★3 道實際人數逐格回原值;★序號不重排\n```')
    for sq in pick3:
        out.append('★第 %s 道　合併前 %s → 解除後 %s　%s'
                   % (sq, before[sq][0], un[sq][0],
                      '相同' if sq in back else '★不同'))
    out.append('★★序號順序:合併後 %s → 解除後 %s ⇒ ★沒有重排 = %s'
               % (order_after, order_un, order_un == order_after))
    out.append('★群組格(td[data-group-cell])★已經不在畫面上 = True')
    out.append('```')

    c.close()
    ok = ok51 and ok52 and ok53 and ok54 and ok55 and ok56 and ok57
    out.append('\n### ★幕 5 判定\n```')
    out.append('★5-1 %s　★5-2 %s　★5-3 %s　★5-4 %s　★5-5 %s　★5-6 %s　★5-7 %s'
               % tuple('過' if x else '★不過'
                       for x in (ok51, ok52, ok53, ok54, ok55, ok56, ok57)))
    out.append('```')
    write_result('★幕 5 · 實際人數與合併(editor 視角)· 5-1 ~ 5-7', out)
    return 0 if ok else 1



# ── 幕 6 用的三張表（★工單逐字的 N / M / K）───────────────────────────────────
#   ★N = 工序列（model_ie_process）★M = 合併群（model_ie_process_group）
#   ★K = 群的合計人數（model_ie_group_headcount）★另帶一張 post 值表當旁證。
#   ★口徑抄 `sim7_act8.cnt()`（★同一個算術只寫一份，不另發明第二套）。
V_TABLES = ('model_ie_process', 'model_ie_process_group',
            'model_ie_group_headcount', 'model_ie_post_value')


def _cnt(mid, table, stage_id=None):
    if table == 'model_ie_group_headcount':
        q = ('SELECT COUNT(*) FROM model_ie_group_headcount h '
             'JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.model_id=?')
    elif table == 'model_ie_post_value':
        q = ('SELECT COUNT(*) FROM model_ie_post_value v '
             'JOIN model_ie_process p ON p.id=v.row_id WHERE p.model_id=?')
    else:
        q = 'SELECT COUNT(*) FROM %s WHERE model_id=?' % table
    a = [mid]
    if stage_id is not None:
        q += (' AND g.stage_id=?' if table == 'model_ie_group_headcount' else
              ' AND p.stage_id=?' if table == 'model_ie_post_value' else
              ' AND stage_id=?')
        a.append(stage_id)
    return E.qdb(q, tuple(a))[0][0]


def _stage_fp(mid, sid):
    """★某一版【三張表】的指紋 —— 6-3 要逐列 bit 比對（口徑抄 sim7_act8.stage_fp）。"""
    a = E.qdb("SELECT seq, COALESCE(normal_time,''), COALESCE(actual_operators,''), "
              "COALESCE(standard_time,'') FROM model_ie_process "
              "WHERE model_id=? AND stage_id=? ORDER BY eolr, segment, zone, seq", (mid, sid))
    b = E.qdb("SELECT id, segment, zone, seqs FROM model_ie_process_group "
              "WHERE model_id=? AND stage_id=? ORDER BY id", (mid, sid))
    c = E.qdb("SELECT h.group_id, h.eolr, COALESCE(h.headcount,'') "
              "FROM model_ie_group_headcount h JOIN model_ie_process_group g "
              "ON g.id=h.group_id WHERE g.model_id=? AND g.stage_id=? "
              "ORDER BY h.group_id, h.eolr", (mid, sid))
    return json.dumps([a, b, c], ensure_ascii=False, sort_keys=True)


def _stages(mid):
    return [r[0] for r in E.qdb(
        'SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id', (mid,))]


def _dlg_n(pg):
    """★畫面上【現在】有沒有一個看得見的頁面內對話框（★節點數，不是「有沒有報錯」）。"""
    return pg.evaluate("() => {const d = document.getElementById('atlas-dlg');"
                       " return (d && d.offsetParent !== null) ? 1 : 0;}")


def act6(br, rec):
    """★幕 6 · 版本與存檔。"""
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)
    c = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = c.new_page()
    E.login(pg, 'editor')
    SEG, ZONE = 'stitching', '針車主流'

    def open_edit():
        pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, SEG),
                wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def rows():
        return [r for r in S3.read_zone(pg, ZONE)['rows'] if not r['isnew']]

    def cellof(r, cls):
        for cc in r['cells']:
            if cc['cls'].split()[0] == cls:
                return cc
        return None

    def newseq():
        nr = [r for r in S3.read_zone(pg, ZONE)['rows'] if r['isnew']]
        return nr[-1]['seq'] if nr else None

    open_edit()

    # ── 前置:建 3 道 + ★用「合」把前 2 道合起來(合計人數 5)⇒ ★K > 0(D4)────────
    for v, nm in ((12, '前幫車縫'), (18, '鞋舌貼合'), (24, '鞋口折邊')):
        sq = newseq()
        S3.type_cell(pg, ZONE, sq, 'nt', v)
        S3.type_cell(pg, ZONE, sq, 'ap', 10)
        S3.type_cell(pg, ZONE, sq, 'pn', nm)
        _save(pg)
        pg.reload(wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    rs = rows()
    seqs = sorted(int(r['seq']) for r in rs)
    mb = pg.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] button.btn-merge-row'
                    % (ZONE, seqs[0])).first
    S3.bring_into_view(pg, mb)
    mb.click()
    pg.wait_for_selector('#merge-pick', timeout=8000)
    pg.locator('#merge-pick :is(input,select).mpick-ck[data-mpick="%s"]' % seqs[1]).first.click()
    pg.locator('#merge-pick-hc').first.click()
    pg.keyboard.type('5', delay=20)
    pg.locator('#merge-pick-ok').first.click()
    pg.wait_for_selector('table.zt[data-zone="%s"] td[data-group-cell]' % ZONE, timeout=15000)
    sid1 = _stages(mid)[-1]
    base = {t: _cnt(mid, t, sid1) for t in V_TABLES}
    S3.shot_zone(pg, ZONE, 'S14_6-0_V1建好3道並合併2道')
    out.append('### 6-0 ★前置:針車主流 3 道 + ★用「合」把第 %s、%s 道合起來(合計人數 5)\n```'
               % (seqs[0], seqs[1]))
    out.append('★這一版 stage_id = %s;★三張表逐表列數(★D4 基準):' % sid1)
    for t in V_TABLES:
        out.append('   %-28s = %d %s' % (t, base[t],
                                         '★= 0 ⇒ 這一張的 N→2N 是恆綠,★本幕不拿它計分'
                                         if base[t] == 0 else ''))
    out.append('★★工單逐字要的 K(合計人數表)= %d ⇒ %s'
               % (base['model_ie_group_headcount'],
                  '★K > 0,計分' if base['model_ie_group_headcount'] > 0 else '★K = 0,★不計分'))
    out.append('```')

    # ── 6-1 ★[存檔] → ★馬上存,★不問名稱 ──────────────────────────────────
    tgt = seqs[2]
    S3.type_cell(pg, ZONE, tgt, 'nt', 42)
    n_before = _dlg_n(pg)
    pg.locator('#btn-save').first.click()
    pg.wait_for_function("() => {const b = document.getElementById('btn-save');"
                         " return b && !b.disabled;}", timeout=20000)
    n_after = _dlg_n(pg)
    db_nt = E.qdb('SELECT normal_time FROM model_ie_process WHERE model_id=? AND stage_id=? '
                  'AND segment=? AND zone=? AND seq=? AND eolr=(SELECT MIN(eolr) FROM '
                  'model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=? '
                  'AND seq=?)', (mid, sid1, SEG, ZONE, tgt, mid, sid1, SEG, ZONE, tgt))
    got_nt = float(db_nt[0][0]) if (db_nt and db_nt[0][0] is not None) else None
    n_stage_after = len(_stages(mid))
    # ★★D5:★這一張要證的是【整個畫面上沒有任何對話框】——
    #   ★視窗截圖與 6-4 那張★逐位元相同(★同一個捲動位置、同一區),對 6-1 不構成證據。
    #   ★∴ 改拍【整頁】:★遮罩層 `#atlas-dlg-mask` 是 `position:fixed` 蓋滿全頁,
    #     ★整頁截圖裡它在不在★一眼看得到,★而整頁的長度也讓它與視窗截圖不可能相同。
    try:
        pg.screenshot(path=os.path.join(E.SHOT, 'S14_6-1_按存檔之後整頁沒有對話框.png'),
                      full_page=True)
    except Exception:
        E.shot(pg, 'S14_6-1_按存檔之後整頁沒有對話框')
    ok61 = (n_before == 0 and n_after == 0 and got_nt == 42.0 and n_stage_after == 1)
    rec.add('幕6', '6-1', '過' if ok61 else '不過',
            '按 [存檔] 前後 對話框節點 %d → %d(要 0);DB 那一格 = %s(打的是 42);'
            '版本數仍是 %d(★存檔★不會生出新版本)' % (n_before, n_after, got_nt, n_stage_after))
    out.append('\n### 6-1 ★[存檔] → ★馬上存,★不問名稱\n```')
    out.append('★在第 %s 道打 正常時間 = 42 → 按 [存檔]' % tgt)
    out.append('★★對話框節點數:按之前 %d → 按之後 %d(★要 0 —— ★「不問名稱」的定義是'
               '【看不到那個框】,★不是「跳出來但可以按取消」)' % (n_before, n_after))
    out.append('★DB 逐格複查:那一格 = %s(★畫面說存好了不算,★要庫裡真的有)' % got_nt)
    out.append('★版本數 = %d(★[存檔] ★不生新版本 —— ★生新版本的是 [另存新檔])' % n_stage_after)
    out.append('```')

    # ── 6-2 ★[另存新檔] → 跳輸入框 → 命名 V2 → ★三張表 N/M/K → 2N/2M/2K ────
    tot_before = {t: _cnt(mid, t) for t in V_TABLES}
    pg.locator('#btn-save-as').first.click()
    pg.wait_for_selector('#atlas-dlg-input', timeout=8000)
    ask = pg.evaluate("() => (document.getElementById('atlas-dlg-title').innerText||'').trim()"
                      " + ' / ' + (document.getElementById('atlas-dlg-label').innerText||'').trim()")
    pg.locator('#atlas-dlg-input').first.click()
    pg.keyboard.press('Control+A')
    pg.keyboard.type('V2', delay=25)
    E.shot(pg, 'S14_6-2_另存新檔的命名框')
    pg.locator('#atlas-dlg-ok').first.click()
    pg.wait_for_function("n => {const s = document.getElementById('stage-sel');"
                         " return s && s.options.length >= n;}", arg=2, timeout=20000)
    sids = _stages(mid)
    sid2 = sids[-1]
    tot_after = {t: _cnt(mid, t) for t in V_TABLES}
    new_cnt = {t: _cnt(mid, t, sid2) for t in V_TABLES}
    dbl = {t: (tot_before[t], tot_after[t], tot_after[t] == tot_before[t] * 2)
           for t in V_TABLES}
    same = {t: (base[t], new_cnt[t], new_cnt[t] == base[t]) for t in V_TABLES}
    scored = [t for t in V_TABLES if base[t] > 0]
    ok62 = (len(sids) == 2 and bool(ask)
            and base['model_ie_group_headcount'] > 0
            and all(dbl[t][2] for t in scored) and all(same[t][2] for t in scored))
    opts = pg.evaluate("() => Array.from(document.getElementById('stage-sel').options)"
                       ".map(o => (o.text||'').trim())")
    rec.add('幕6', '6-2', '過' if ok62 else '不過',
            '命名框「%s」→ 打 V2;版本 %s;逐表【全庫】%s;逐表【新版 vs 來源版】%s;'
            '計分的表 = %s(★列數 0 的表不計分,0→0 恆綠)'
            % (ask, sids,
               {t: '%d→%d(%s)' % (v[0], v[1],
                                  '★列數 0,不計分' if base[t] == 0
                                  else '★2N' if v[2] else '★不是 2N')
                for t, v in dbl.items()},
               {t: '%d vs %d(%s)' % (v[0], v[1], '★相等' if v[2] else '★不等')
                for t, v in same.items()}, scored))
    out.append('\n### 6-2 ★[另存新檔] → ★跳輸入框 → 命名 V2 → ★三張表 N/M/K → 2N/2M/2K\n```')
    out.append('★按 [另存新檔] → ★跳出命名框:「%s」→ ★逐字元打「V2」' % ask)
    out.append('★版本 id 由 %s 變成 %s;★版本下拉的選項 = %s' % ([sid1], sids, opts))
    out.append('★★三張表(★全庫,★這個 Model 只有這兩版 ⇒ N→2N 成立):')
    for t in V_TABLES:
        v = dbl[t]
        out.append('   %-28s %3d → %3d　%s' % (t, v[0], v[1],
                   '★列數 0 ⇒ 0→0 恆綠,★不計分' if base[t] == 0
                   else '★= 2N' if v[2] else '★★不是 2N'))
    out.append('★★另一半(★比「翻倍」更耐用的不變式):★新版逐表列數 == 來源版')
    for t in V_TABLES:
        v = same[t]
        out.append('   %-28s 來源版 %3d / 新版 %3d　%s' % (t, v[0], v[1],
                   '★列數 0 ⇒ 恆綠,★不計分' if base[t] == 0
                   else '★相等' if v[2] else '★★不等'))
    out.append('   ★理由:「N→2N」★只有在【該 Model 只有一版】時才成立;')
    out.append('     ★多一版之後拿它當判準會★假紅(sim7 第八幕踩過)。★兩條本輪都附。')
    out.append('★★K(合計人數表)來源版 = %d ⇒ %s'
               % (base['model_ie_group_headcount'],
                  '★K > 0,本步計分' if base['model_ie_group_headcount'] > 0
                  else '★K = 0 ⇒ 恆綠,不計分'))
    out.append('```')

    # ── 6-3 ★在 V2 改一格 → 切回 V1 → ★V1 三張表一字不動 ────────────────────
    fp1_before = _stage_fp(mid, sid1)
    rs2 = rows()
    tgt3 = sorted(int(r['seq']) for r in rs2)[2]
    S3.type_cell(pg, ZONE, tgt3, 'nt', 77)
    _save(pg)
    fp1_after = _stage_fp(mid, sid1)
    v2_nt = E.qdb('SELECT DISTINCT normal_time FROM model_ie_process WHERE model_id=? '
                  'AND stage_id=? AND segment=? AND zone=? AND seq=?',
                  (mid, sid2, SEG, ZONE, tgt3))
    S3.shot_zone(pg, ZONE, 'S14_6-3_V2把第3道改成77')
    ok63 = (fp1_before == fp1_after
            and any(x[0] is not None and float(x[0]) == 77.0 for x in v2_nt))
    rec.add('幕6', '6-3', '過' if ok63 else '不過',
            '在 V2 把第 %s 道正常時間改成 77(V2 實得 %s);'
            '★V1(stage=%s)三張表指紋 前後相同 = %s(★逐列 bit 比對)'
            % (tgt3, [x[0] for x in v2_nt], sid1, fp1_before == fp1_after))
    out.append('\n### 6-3 ★在 V2 改一格 → ★V1 三張表一字不動\n```')
    out.append('★在 V2 把第 %s 道【正常時間】改成 **77**(★改之前那一版是 42)' % tgt3)
    out.append('★V2 庫裡實得 = %s' % [x[0] for x in v2_nt])
    out.append('★★V1(stage=%s)【三張表指紋】★逐列 bit 比對:改動前後★相同 = %s'
               % (sid1, fp1_before == fp1_after))
    out.append('   ★指紋 = 工序列(seq/正常時間/實際人數/標時)+ 合併群 + 群合計人數 三張一起')
    out.append('```')

    # ── 6-4 ★版本下拉:選 V1 → ★下面內容變成 V1 的 ──────────────────────────
    v2_shown = None
    for r in rows():
        if int(r['seq']) == tgt3:
            v2_shown = S3.num(cellof(r, 'nt')['val'])
    pg.select_option('#stage-sel', str(sid1))
    pg.wait_for_function(
        "a => {const t = document.querySelector(`table.zt[data-zone=\"${a[0]}\"]`);"
        " if (!t) return false;"
        " const tr = t.querySelector(`tbody tr[data-seq=\"${a[1]}\"]`);"
        " if (!tr) return false;"
        " const i = tr.querySelector(':is(input,select).nt');"
        " return !!i && (i.value||'').trim() !== '' && parseFloat(i.value) !== 77;}",
        arg=[ZONE, tgt3], timeout=20000)
    v1_shown = None
    for r in rows():
        if int(r['seq']) == tgt3:
            v1_shown = S3.num(cellof(r, 'nt')['val'])
    sel_now = pg.evaluate("() => document.getElementById('stage-sel').value")
    S3.shot_zone(pg, ZONE, 'S14_6-4_版本下拉切回V1')
    ok64 = (v2_shown == 77.0 and v1_shown == 42.0 and str(sel_now) == str(sid1))
    rec.add('幕6', '6-4', '過' if ok64 else '不過',
            '版本下拉選 V1(value=%s)⇒ 第 %s 道正常時間 由 %s 變成 %s(V1 該是 42、V2 該是 77)'
            % (sel_now, tgt3, v2_shown, v1_shown))
    out.append('\n### 6-4 ★版本下拉:選 V1 → ★下面內容變成 V1 的\n```')
    out.append('★切之前(在 V2)第 %s 道 正常時間 = %s' % (tgt3, v2_shown))
    out.append('★★用【版本下拉 #stage-sel】真的選 V1(value = %s)' % sel_now)
    out.append('★切之後 第 %s 道 正常時間 = %s(★V1 的值是 42)' % (tgt3, v1_shown))
    out.append('   ★★這一步不是看「下拉框變了」,★是看【下面的內容跟著變】——')
    out.append('     ★下拉框自己變是必然的,★內容不跟著變才是缺陷。')
    out.append('```')

    # ── 6-5 ★鎖定版按 [存檔] → ★擋下並提示「請用另存新檔」───────────────────
    #   ★前置(不計分):editor 送審 V1 → manager 通過並鎖定。
    #   ★★狀態機逐字:草稿 → 送審中 → 通過 → 鎖定;★不先送審,通過鈕本來就不該出現。
    pg.locator('#btn-submit-review').first.click()
    try:
        pg.wait_for_selector('#atlas-dlg-ok', timeout=4000)
        pg.locator('#atlas-dlg-ok').first.click()
    except Exception:
        pass
    pg.wait_for_timeout(1200)
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    pm.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, SEG),
            wait_until='networkidle')
    pm.wait_for_selector('#btn-approve-stage', timeout=15000)
    pm.locator('#btn-approve-stage').first.click()
    try:
        pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
        pm.locator('#atlas-dlg-ok').first.click()
    except Exception:
        pass
    pm.wait_for_timeout(1500)
    # ★★「鎖定」在庫裡★有兩張表(★C-323 逐字記過):
    #   ① header 路 `ie_stage.is_approved` —— ★畫面那顆「通過並鎖定」寫的是它
    #   ② model  路 `model_ie_stage.is_approved`
    #   ★∴ 這裡★兩張都讀、★兩個實得都印出來 —— ★判準★不吊死在單一欄位名
    #     (★吊死的後果:★系統明明擋住了,★而斷言因為查錯表判它沒鎖)。
    appr_model = E.qdb('SELECT is_approved FROM model_ie_stage WHERE id=?', (sid1,))
    appr_hdr = E.qdb('SELECT COUNT(*) FROM ie_stage WHERE is_approved=1')
    cm.close()

    open_edit()
    pg.select_option('#stage-sel', str(sid1))
    pg.wait_for_timeout(1500)
    locked_ui = pg.evaluate(
        "() => {const b = document.getElementById('btn-save');"
        " return {exists: !!b, disabled: !!(b && b.disabled),"
        "         lockflag: b ? b.getAttribute('data-locked') : null,"
        "         visible: !!(b && b.offsetParent !== null)};}")
    fp1_pre = _stage_fp(mid, sid1)
    if locked_ui['visible'] and not locked_ui['disabled']:
        pg.locator('#btn-save').first.click()
        pg.wait_for_timeout(900)
    note = pg.evaluate("() => {const n = document.getElementById('msg') "
                       "|| document.querySelector('.msg,#status,#note');"
                       " return n ? (n.innerText||'').trim() : '';}")
    # ★★D2 ②:★API 層 —— ★繞過畫面直打一支寫入端點,★要被擋(★不是 2xx)
    st_api, _js = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                           {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seq': tgt3,
                            'normal_time': 99})
    fp1_post = _stage_fp(mid, sid1)
    E.shot(pg, 'S14_6-5_鎖定版按存檔被擋')
    hint_ok = ('另存新檔' in (note or ''))
    api_ok = st_api in (403, 405, 409)
    ok65 = (locked_ui['lockflag'] == '1' and hint_ok and api_ok and fp1_pre == fp1_post)
    rec.add('幕6', '6-5', '過' if ok65 else '不過',
            '鎖定實得:model_ie_stage.is_approved=%s / ie_stage 已通過筆數=%s;'
            '存檔鈕 %s;提示原文「%s」(含「另存新檔」= %s);'
            '★API 層 直打 PUT ie_row → %s(要 403/405/409);'
            '★資料層 三張表指紋 前後相同 = %s'
            % (appr_model and appr_model[0][0], appr_hdr and appr_hdr[0][0],
               locked_ui, note, hint_ok, st_api, fp1_pre == fp1_post))
    out.append('\n### 6-5 ★鎖定版按 [存檔] → ★擋下並提示「請用另存新檔」\n```')
    out.append('★前置(不計分):editor 送審 V1 → manager 按【通過並鎖定】')
    out.append('★★「鎖定」在庫裡有【兩張表】(C-323):')
    out.append('   model 路 `model_ie_stage.is_approved`(id=%s)= %s'
               % (sid1, appr_model and appr_model[0][0]))
    out.append('   header 路 `ie_stage` 已通過筆數 = %s ★← 畫面那顆鈕寫的是這一張'
               % (appr_hdr and appr_hdr[0][0]))
    out.append('   ★∴ 判準★不吊死在單一欄位名 —— ★查錯表會把「系統擋住了」判成「沒鎖」。')
    out.append('★存檔鈕現況:%s(★`data-locked=1` = 畫面層知道這一版鎖著)' % locked_ui)
    out.append('★★按下去之後的提示【原文】:「%s」' % note)
    out.append('   ⇒ ★含「另存新檔」= %s(★工單逐字要的是這句話,★不是「存檔失敗」)' % hint_ok)
    out.append('★★第二層(D2 ②)★API:★繞過畫面直打 `PUT /api/model/%s/ie_row`'
               '(正常時間 99)→ ★HTTP **%s**(要 403/405/409)' % (mid, st_api))
    out.append('★★第三層(D2 ③):★擋下之後回頭查 DB —— ★V1 三張表指紋前後相同 = %s'
               % (fp1_pre == fp1_post))
    out.append('   ★★只驗「畫面說擋了」不算:★回 403 但實際寫進去了,★是最危險的形狀。')
    out.append('```')

    c.close()
    ok = ok61 and ok62 and ok63 and ok64 and ok65
    out.append('\n### ★幕 6 判定\n```')
    out.append('★6-1 %s　★6-2 %s　★6-3 %s　★6-4 %s　★6-5 %s'
               % tuple('過' if x else '★不過' for x in (ok61, ok62, ok63, ok64, ok65)))
    out.append('```')
    write_result('★幕 6 · 版本與存檔(editor + manager)· 6-1 ~ 6-5', out)
    return 0 if ok else 1



def act7(br, rec):
    """★幕 7 · 審核 → 反審核 → 同版本再送審（★Jim 指名要測）。★7-1 ~ 7-12。"""
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = ce.new_page()
    E.login(pg, 'editor')
    # ★★7-9／7-11 逐字寫的是【裁斷機 第3列 層數 4→6】與【裁斷機 第5列 實際人數 2→3】
    #   ⇒ ★前置就建在裁斷機(★針車沒有「層數」這一欄,★建在那裡 7-9 根本打不進去)。
    SEG, ZONE = 'cutting', '裁斷機'

    def open_edit():
        pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, SEG),
                wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def newseq():
        nr = [r for r in S3.read_zone(pg, ZONE)['rows'] if r['isnew']]
        return nr[-1]['seq'] if nr else None

    def stage_sel(page):
        return page.evaluate(
            "() => {const s = document.getElementById('stage-sel');"
            " if (!s) return null;"
            " return {visible: s.offsetParent !== null, value: s.value,"
            "  opts: Array.from(s.options).map(o => ({v: o.value,"
            "    t: (o.text||'').trim(), approved: o.getAttribute('data-approved'),"
            "    color: (o.getAttribute('style')||'')}))};}")

    def rows_now():
        """★畫面上【已存在】那幾列(★不含最底下那一列空白新列),★依序號排。"""
        rs = [r for r in S3.read_zone(pg, ZONE)['rows'] if not r['isnew']]
        return sorted(rs, key=lambda r: int(r['seq']))

    open_edit()
    # ── 前置:建 5 道(★7-9 要改【第 3 列】與【第 5 列】)────────────────────────
    #   ★值用工單 2-1 那一組(層數 4 / 片數 2 / 標準刀數 300 / 連刀 1 / 寬放率 10),
    #     ★只有【標準刀數】逐列不同 —— ★五列算出來的理論人數要彼此不同,
    #     ★否則「第 3 列改了」與「第 5 列改了」在數字上分不出來。
    for cph, nm in ((300, '前片下裁'), (250, '後片下裁'), (200, '鞋舌下裁'),
                    (150, '領口下裁'), (120, '補強片下裁')):
        sq = newseq()
        S3.type_cell(pg, ZONE, sq, 'lay', 4)
        S3.type_cell(pg, ZONE, sq, 'qty', 2)
        S3.type_cell(pg, ZONE, sq, 'cph', cph)
        S3.type_cell(pg, ZONE, sq, 'il', 1)
        S3.type_cell(pg, ZONE, sq, 'ap', 10)
        S3.type_cell(pg, ZONE, sq, 'pn', nm)
        _save(pg)
        pg.reload(wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    # ★★第 5 列的實際人數先打成 **2** —— ★工單 7-9 逐字是「實際人數 2 → 3」,
    #   ★∴ 這一版(★會被通過的那一版)的基準值必須真的是 2。
    r5 = rows_now()[4]
    S3.type_cell(pg, ZONE, r5['seq'], 'ac', 2)
    _save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    base_rows = rows_now()
    sid1 = [r[0] for r in E.qdb(
        'SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id', (mid,))][-1]
    base_lay3 = E.qdb('SELECT layers_per_cut FROM model_ie_process'
                      ' WHERE stage_id=? AND zone=? AND seq=?',
                      (sid1, ZONE, base_rows[2]['seq']))
    base_ac5 = E.qdb('SELECT r.actual_operators FROM model_ie_row_actual r'
                     ' JOIN model_ie_process p ON p.id=r.row_id'
                     ' WHERE p.stage_id=? AND p.seq=? AND r.eolr=120',
                     (sid1, base_rows[4]['seq']))
    out.append('### 7-0 ★前置:裁斷機 真點真打 **5 道**(★7-9 要改第 3 列與第 5 列)\n```')
    out.append('★V1 stage_id = %s;★五列序號 = %s'
               % (sid1, [r['seq'] for r in base_rows]))
    out.append('★值 = 工單 2-1 那一組(層數 4 / 片數 2 / 連刀 1 / 寬放率 10),'
               '★標準刀數逐列 300/250/200/150/120(★讓五列的理論人數彼此不同)')
    out.append('★★第 3 列【層數】基準 = %s(★7-9 要把它改成 6)' % (base_lay3,))
    out.append('★★第 5 列【實際人數】基準 = %s(★7-9 要把它改成 3)' % (base_ac5,))
    out.append('```')

    # ── 7-1 ★editor 在 V1 按送審 → ★完全不擋(★只提示不阻止)────────────────
    sub = pg.evaluate("() => {const b = document.getElementById('btn-submit-review');"
                      " return {exists: !!b, visible: !!(b && b.offsetParent !== null),"
                      "         disabled: !!(b && b.disabled)};}")
    if sub['visible']:
        pg.locator('#btn-submit-review').first.click()
        try:
            pg.wait_for_selector('#atlas-dlg-ok', timeout=4000)
            pg.locator('#atlas-dlg-ok').first.click()
        except Exception:
            pass
        pg.wait_for_timeout(1500)
    st_q = E.qdb("SELECT status, COUNT(*) FROM ie_review GROUP BY status")
    E.shot(pg, 'S14_7-1_editor送審後')
    pend = dict(st_q).get('pending', 0)
    ok71 = (sub['visible'] and not sub['disabled'] and pend > 0)
    rec.add('幕7', '7-1', '過' if ok71 else '不過',
            '送審鈕 %s;送審後 ie_review 狀態分佈 %s(pending %d)' % (sub, st_q, pend))
    out.append('\n### 7-1 ★editor 在 V1 按送審 → ★完全不擋\n```')
    out.append('★送審鈕實得:%s' % sub)
    out.append('★按下去之後 `ie_review` 狀態分佈 = %s ⇒ ★pending = %d(★要 > 0)' % (st_q, pend))
    out.append('```')

    # ── ★7-4/7-7 的【基準】:★通過之前先量一次 IE 總表(★D4:基準不為 0/空才算驗過)──
    #   ★★上一圈把「7-4 出現數字」判過,★而那時的基準是【幕 1 的空表】——
    #     ★空表本來就沒有數字 ⇒ ★那一版的判準證明不了「數字是因為【通過】才出現的」。
    #   ★這裡把基準改成:★資料已經填好(5 道)、★只差【還沒通過】。
    LIST_JS = ("() => Array.from(document.querySelectorAll('tr.mrow')).map(tr => ({"
               " model: tr.getAttribute('data-model'), eolr: tr.getAttribute('data-eolr'),"
               " mp: Array.from(tr.querySelectorAll('td.mp')).map("
               "      td => (td.innerText||'').trim())}))")
    pg.goto('%s/ie-list' % E.BASE, wait_until='networkidle')
    pg.wait_for_selector('tr.mrow', timeout=15000)
    mp_before = [r for r in pg.evaluate(LIST_JS) if str(r['model']) == str(mid)]
    E.shot(pg, 'S14_7-4基準_IE總表_通過之前')
    num_before = [r for r in mp_before if any(x not in ('', '—') for x in r['mp'])]
    out.append('\n### ★7-4／7-7 的【基準】· ★通過之前的 IE 總表\n```')
    out.append('★這個 Model 的列:%s' % (mp_before,))
    out.append('★★有數字的列 = **%d**(★資料已經填好 5 道,★只差還沒通過)' % len(num_before))
    out.append('```')
    open_edit()

    # ── 7-2 ★manager 通過 → ★V1 在下拉框變綠字 ────────────────────────────
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    pm.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, SEG),
            wait_until='networkidle')
    pm.wait_for_timeout(1200)
    # ★★工單逐字:manager【不該看到】版本下拉框 —— ★這一條在這裡順手量(★不改)
    mgr_sel = stage_sel(pm)
    # ★★D2 ①:「❌」的定義是【看不到】⇒ ★只數【看得見的】可改節點
    #   (★藏起來的 node 還在 DOM 裡 —— 數它會把「藏好了」誤報成「沒藏」)。
    mgr_edit = pm.evaluate(
        "() => Array.from(document.querySelectorAll("
        "'input:not([disabled]):not([readonly]), select:not([disabled])'))"
        " .filter(x => x.offsetParent !== null).length")
    apr = pm.evaluate("() => {const b = document.getElementById('btn-approve-stage');"
                      " return {exists: !!b, visible: !!(b && b.offsetParent !== null)};}")
    if apr['visible']:
        pm.locator('#btn-approve-stage').first.click()
        try:
            pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
            pm.locator('#atlas-dlg-ok').first.click()
        except Exception:
            pass
        pm.wait_for_timeout(1800)
    E.shot(pm, 'S14_7-2_manager按通過後')
    open_edit()
    sel_after = stage_sel(pg)
    green = [o for o in (sel_after['opts'] if sel_after else []) if o['approved'] == '1']
    E.shot(pg, 'S14_7-2_editor看到V1變綠字')
    ok72 = (apr['visible'] and len(green) == 1
            and '0a7d2b' in (green[0]['color'] if green else ''))
    rec.add('幕7', '7-2', '過' if ok72 else '不過',
            '通過鈕 %s;通過後 editor 端下拉選項 %s ⇒ 綠字那一版 %s'
            % (apr, sel_after and sel_after['opts'], green))
    out.append('\n### 7-2 ★manager 通過 → ★V1 在下拉框變綠色字體\n```')
    out.append('★manager 端【通過並鎖定】鈕:%s' % apr)
    out.append('★通過之後 editor 端版本下拉逐項:')
    for o in (sel_after['opts'] if sel_after else []):
        out.append('   value=%s　「%s」　data-approved=%s　style=%s'
                   % (o['v'], o['t'], o['approved'], o['color']))
    out.append('★★綠字那一版 = %s(★#0a7d2b = 綠)' % (green and green[0]['v']))
    out.append('```')
    out.append('\n### ★★C-627 · manager【不該看到】版本下拉框(★裁定 #1)\n```')
    out.append('★manager 在 /ie-edit 上:★版本下拉 visible = %s、選項 %d 個'
               % (mgr_sel and mgr_sel['visible'],
                  len(mgr_sel['opts']) if mgr_sel else 0))
    out.append('★manager 在 /ie-edit 上:★可改節點(input/select 未 disabled)= %d 個' % mgr_edit)
    out.append('★★Jim 2026-08-18 裁定 #1 逐字:「manager 只看到 editor 送審的那一版,')
    out.append('   ★版本下拉不出現在 manager 畫面」⇒ ★兩個數字都要是 0/False。')
    out.append('★★上一圈(修之前)實得:★visible = True、★選項 1 個、★可改節點 1 個。')
    out.append('★★D2 對照組:★同一顆下拉在 editor 端★仍然看得到(★見 7-2 的逐項)——')
    out.append('   ★∴ 這不是「整頁都沒有下拉」,★是【只有 manager 這一邊沒有】。')
    out.append('```')

    # ── 7-3 ★審核記錄多一列:時間 / 誰 / 通過 / V1 ─────────────────────────
    ph = pm.goto('%s/ie/reviews' % E.BASE, wait_until='networkidle')
    pm.wait_for_timeout(800)
    try:
        pm.locator('#tab-hist').first.click()
        pm.wait_for_timeout(1200)
    except Exception:
        pass
    hist_txt = pm.evaluate("() => (document.getElementById('panel-hist')"
                           " || {}).innerText || ''")
    hist_rows = pm.evaluate("() => document.querySelectorAll('#panel-hist tbody tr').length")
    E.shot(pm, 'S14_7-3_審核歷史')
    db_hist = E.qdb("SELECT status, COUNT(*) FROM ie_review GROUP BY status")
    # ★★C-629:★S12 四欄之一是【版本名稱】—— ★把它當判準量,★不只印出來。
    #   ★修之前實得:版本欄印「#」(stage_name 是 NULL)⇒ 「哪一版被通過」記不下來。
    ver_cell = pm.evaluate(
        "() => {const tr = document.querySelector('#panel-hist tbody tr');"
        " return tr ? (tr.querySelectorAll('td')[1].innerText||'').trim() : null;}")
    ok73 = (hist_rows > 0 and '通過' in hist_txt
            and bool(ver_cell) and not ver_cell.startswith('#'))
    rec.add('幕7', '7-3', '過' if ok73 else '不過',
            '審核歷史列數 %d;內文含「通過」= %s;★版本欄實得「%s」(★不得是 #);'
            'DB ie_review 狀態分佈 %s;HTTP %s'
            % (hist_rows, '通過' in hist_txt, ver_cell, db_hist,
               ph.status if ph else None))
    out.append('\n### 7-3 ★審核記錄多一列:★時間 / 誰 / 通過 / V1\n```')
    out.append('★入口:`/ie/reviews` → 分頁【審核歷史】')
    out.append('★歷史列數 = %d;★DB `ie_review` 狀態分佈 = %s' % (hist_rows, db_hist))
    out.append('★歷史面板文字(前 400 字):')
    out.append('   %s' % (hist_txt[:400].replace('\n', ' / ')))
    out.append('★★工單要的四件:時間 / 誰 / 通過 / ★哪一版')
    out.append('★★【哪一版】那一欄實得 = 「%s」(★C-629 修之前是「#」= 記不下來)' % ver_cell)
    out.append('```')

    # ── 7-4 ★IE 總表:★該 Model 那一列的三欄★出現數字 ─────────────────────
    pm.goto('%s/ie-list' % E.BASE, wait_until='networkidle')
    pm.wait_for_selector('tr.mrow', timeout=15000)
    # ★★D6 工具先驗:★先把【整張表所有 mrow】讀出來,★再挑這個 Model 的那幾列。
    #   ★第一趣直接用 `tr.mrow[data-model="<id>"]` 選,★回 [] —— ★而那時分不出
    #     是【總表沒有這個 Model】還是【選擇器抓不到】。★兩者要的處置完全相反。
    all_rows = pm.evaluate(
        "() => Array.from(document.querySelectorAll('tr.mrow')).map(tr => ({"
        " model: tr.getAttribute('data-model'), eolr: tr.getAttribute('data-eolr'),"
        " mp: Array.from(tr.querySelectorAll('td.mp')).map(td => (td.innerText||'').trim())}))")
    mp_after = [r for r in all_rows if str(r["model"]) == str(mid)]
    E.shot(pm, 'S14_7-4_IE總表_通過後')
    has_num = [r for r in mp_after if any(x not in ('', '—') for x in r['mp'])]
    ok74 = (bool(has_num) and not num_before)
    rec.add('幕7', '7-4', '過' if ok74 else '不過',
            'IE 總表 mrow 共 %d 列(★工具先驗:抓得到列);該 Model(id=%s)的列 %s ⇒ '
            '有數字的列 %d;★基準(通過之前,資料已填好)有數字的列 %d'
            % (len(all_rows), mid, mp_after, len(has_num), len(num_before)))
    out.append('\n### 7-4 ★IE 總表:★該 Model 那一列的三欄★出現數字\n```')
    out.append('★★D6 工具先驗:★整張表 `tr.mrow` 共 **%d** 列(★抓得到列,★不是選擇器壞了)'
               % len(all_rows))
    out.append('   ★前幾列長這樣:%s'
               % [(r['model'], r['eolr'], r['mp']) for r in all_rows[:4]])
    out.append('★該 Model(model_id = %s)的列:' % mid)
    for r in mp_after:
        out.append('   EOLR %s　三欄 = %s' % (r['eolr'], r['mp']))
    out.append('★★有數字的列 = %d(★★基準:★同一份資料在【通過之前】有數字的列 = %d)'
               % (len(has_num), len(num_before)))
    out.append('★★∴ 這一步量到的是【通過】造成的差,★不是【有沒有資料】造成的差。')
    out.append('```')

    # ── 7-5 ★★manager 從【已審核的明細】找出 V1 → ★按反審核 ─────────────────
    #   ★C-626 補了入口之後,★這一段從【只量入口】改成【真的按下去】。
    #   ★量法不變:★先數【看得見的可點節點】裡命中「反審核」幾個(D2 ①:看不看得到),
    #     ★再按 —— ★兩件事分開記,★免得「按成功了」把「入口在不在」蓋過去。
    HIT_JS = ("() => {const all = Array.from(document.querySelectorAll("
              "'button, a, [role=button], [onclick]'));"
              " const vis = all.filter(x => x.offsetParent !== null);"
              " const hit = vis.filter(x => /反審核|取消審核|撤銷通過|unapprove/i"
              "   .test((x.innerText||'') + ' ' + (x.id||'') + ' '"
              "          + (x.getAttribute('onclick')||'')));"
              " return {vis: vis.length, hit: hit.length,"
              "         txt: hit.map(x => (x.innerText||'').trim() || x.id)};}")

    def goto_hist(page):
        page.goto(E.BASE + '/ie/reviews', wait_until='networkidle')
        page.wait_for_timeout(900)
        try:
            page.locator('#tab-hist').first.click()
            page.wait_for_timeout(1000)
        except Exception:
            pass

    ent = {}
    for name, url in (('審核歷史', '/ie/reviews'), ('IE 總表', '/ie-list'),
                      ('編輯頁', '/ie-edit?model_id=%s&eolr=120' % mid)):
        if name == '審核歷史':
            goto_hist(pm)
        else:
            pm.goto(E.BASE + url, wait_until='networkidle')
            pm.wait_for_timeout(900)
        ent[name] = pm.evaluate(HIT_JS)
    # ★★D2 對照組:★同一個入口,★editor 那一邊★不該有(★工單:editor 不該看到反審核)
    ent_ed = None
    try:
        pg.goto(E.BASE + '/ie/reviews', wait_until='networkidle')
        pg.wait_for_timeout(900)
        ent_ed = pg.evaluate(HIT_JS)
    except Exception:
        pass
    goto_hist(pm)
    hist_before = pm.evaluate("() => document.querySelectorAll('#panel-hist tbody tr').length")
    # ★★D5:★這裡【刻意不拍】「已審核明細上的反審核鈕」——★它與 7-3 那張是同一個畫面
    #   (同一個分頁、同一列、同一顆鈕)⇒ ★拍出來 sha256 相同,★對這一步不構成證據。
    #   ★這一步的證據是:★DOM 命中數(hit=1、txt=['反審核'])+ ★確認框那張 + ★按完那張。
    n_hit = sum(v['hit'] for v in ent.values())
    # ★真按下去(★真點擊,★不是直打 API)
    clicked = False
    if ent['審核歷史']['hit'] > 0:
        pm.locator('#panel-hist button:has-text("反審核")').first.click()
        try:
            pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
            E.shot(pm, 'S14_7-5_反審核確認框')
            pm.locator('#atlas-dlg-ok').first.click()
            clicked = True
        except Exception:
            pass
        # ★等【狀態落定的可觀察訊號】:歷史列數變多(★不是固定 sleep,D5)
        try:
            pm.wait_for_function(
                "n => document.querySelectorAll('#panel-hist tbody tr').length > n",
                arg=hist_before, timeout=8000)
        except Exception:
            pass
    hist_after = pm.evaluate("() => document.querySelectorAll('#panel-hist tbody tr').length")
    E.shot(pm, 'S14_7-5_反審核後的審核歷史')
    db_unappr = E.qdb("SELECT id, stage_name, status, reviewed_by, reviewed_at"
                      " FROM ie_review WHERE status='unapproved' ORDER BY id")
    ok75 = (n_hit > 0 and clicked and hist_after == hist_before + 1 and len(db_unappr) == 1)
    rec.add('幕7', '7-5', '過' if ok75 else '不過',
            '三個畫面找【反審核】入口:%s ⇒ 命中合計 %d;★對照組 editor 端 %s;'
            '按下去 %s;審核歷史列數 %d→%d;DB unapproved 列 %s'
            % (ent, n_hit, ent_ed, clicked, hist_before, hist_after, db_unappr))
    out.append('\n### 7-5 ★★manager 從【已審核的明細】找出 V1 → ★按反審核\n```')
    for k, v in ent.items():
        out.append('   %-8s 看得見的可點節點 %3d 個　★命中「反審核」= %d %s'
                   % (k, v['vis'], v['hit'], v['txt']))
    out.append('★★命中合計 = %d(★上一圈量到的是 0 —— ★C-626 補的就是這個入口)' % n_hit)
    out.append('★★D2 對照組(★該擋的那一邊):★editor 在同一個 /ie/reviews 上 = %s' % (ent_ed,))
    out.append('★★真點擊:★按下「反審核」→ 確認框 → 確定 ⇒ 按成功 = %s' % clicked)
    out.append('★審核歷史列數 %d → %d(★要 +1)' % (hist_before, hist_after))
    out.append('★DB `ie_review` status=unapproved 的列:%s' % (db_unappr,))
    out.append('```')

    # ── 7-6 ★V1 綠色消失;回到可指派;審核記錄多一列 時間/誰/反審核/V1 ──────────
    open_edit()
    sel_un = stage_sel(pg)
    green_un = [o for o in (sel_un['opts'] if sel_un else []) if o['approved'] == '1']
    E.shot(pg, 'S14_7-6_editor端綠字已消失')
    appr_tbl = E.qdb('SELECT model_id, eolr, stage_id FROM model_ie_stage_approved'
                     ' WHERE model_id=?', (mid,))
    st_now = E.api_as('manager', 'GET', '/api/model/%s/review' % mid)
    lock_now = E.api_as('manager', 'GET', '/api/model/%s/lock' % mid)
    # ★審核記錄那一列的四件:時間 / 誰 / 動作 / 版本名稱 —— ★逐件從畫面文字拿
    row_txt = pm.evaluate(
        "() => {const tr = Array.from(document.querySelectorAll('#panel-hist tbody tr'))"
        "  .find(x => /反審核/.test(x.innerText||''));"
        " return tr ? Array.from(tr.querySelectorAll('td')).map("
        "   t => (t.innerText||'').replace(/\\s+/g,' ').trim()) : null;}")
    four = {'時間': bool(row_txt and row_txt[6]), '誰': bool(row_txt and row_txt[5]),
            '動作=反審核': bool(row_txt and '反審核' in row_txt[4]),
            '版本名稱': bool(row_txt and row_txt[1])}
    ok76 = (len(green_un) == 0 and not appr_tbl
            and (st_now[1] or {}).get('status') == 'draft'
            and not (lock_now[1] or {}).get('locked')
            and all(four.values()))
    rec.add('幕7', '7-6', '過' if ok76 else '不過',
            'editor 端綠字 %d 個;model_ie_stage_approved %s;送審狀態 %s;鎖定 %s;'
            '審核記錄那一列四件 %s ⇒ 逐欄 %s'
            % (len(green_un), appr_tbl, (st_now[1] or {}).get('status'),
               (lock_now[1] or {}).get('locked'), four, row_txt))
    out.append('\n### 7-6 ★V1 綠色消失;★回到可指派;★審核記錄多一列\n```')
    out.append('★editor 端版本下拉:綠字(data-approved=1)= **%d** 個(★要 0);逐項 %s'
               % (len(green_un), sel_un and sel_un['opts']))
    out.append('★資料層:`model_ie_stage_approved` 這個 Model 的列 = %s(★要空)' % (appr_tbl,))
    out.append('★回到可指派:`GET /api/model/%s/review` ⇒ status = **%s**(★draft = 草稿,'
               '★不是 pending/approved);鎖定 = %s'
               % (mid, (st_now[1] or {}).get('status'), (lock_now[1] or {}).get('locked')))
    out.append('★審核記錄那一列(★S12 四欄)逐格:%s' % (row_txt,))
    out.append('   ⇒ %s' % four)
    out.append('```')

    # ── 7-7 ★IE 總表:★該 Model 三欄★變回空白 ─────────────────────────────
    pm.goto('%s/ie-list' % E.BASE, wait_until='networkidle')
    pm.wait_for_selector('tr.mrow', timeout=15000)
    all_rows2 = pm.evaluate(
        "() => Array.from(document.querySelectorAll('tr.mrow')).map(tr => ({"
        " model: tr.getAttribute('data-model'), eolr: tr.getAttribute('data-eolr'),"
        " mp: Array.from(tr.querySelectorAll('td.mp')).map(td => (td.innerText||'').trim())}))")
    mp_un = [r for r in all_rows2 if str(r['model']) == str(mid)]
    E.shot(pm, 'S14_7-7_IE總表_反審核後')
    still = [r for r in mp_un if any(x not in ('', '—') for x in r['mp'])]
    ok77 = (bool(mp_un) and not still)
    rec.add('幕7', '7-7', '過' if ok77 else '不過',
            'IE 總表 mrow 共 %d 列;該 Model 的列 %s ⇒ 還有數字的列 %d(★要 0;'
            '★7-4 通過時是 2 列有數字)' % (len(all_rows2), mp_un, len(still)))
    out.append('\n### 7-7 ★IE 總表:★該 Model 三欄★變回空白\n```')
    out.append('★★D4 基準不為 0:★7-4(通過後)量到【有數字的列 = %d】⇒ ★這裡的 0 才有意義'
               % len(has_num))
    out.append('★整張表 `tr.mrow` 共 %d 列(★工具先驗:抓得到列)' % len(all_rows2))
    for r in mp_un:
        out.append('   EOLR %s　三欄 = %s' % (r['eolr'], r['mp']))
    out.append('★★還有數字的列 = %d(★要 0)' % len(still))
    out.append('```')

    # ── 7-8 ★manager 再指派一次給 editor ─────────────────────────────────
    pm.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pm.wait_for_selector('tr.mrow', timeout=15000)
    asg_before = E.qdb('SELECT COUNT(*) FROM ie_assignments')[0][0]
    A1.ctx_on(pm, A1.row_of_model(pm, A1.M1).first, 'ctx-assign')
    A1.dlg_prompt(pm, E.USERS['editor'])
    pm.wait_for_timeout(1200)
    asg_after = E.qdb('SELECT COUNT(*) FROM ie_assignments')[0][0]
    E.shot(pm, 'S14_7-8_manager再指派一次')
    # ★判準落在 editor 那一端【真的看得到「我的」】,★不是 manager 說派了
    pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pg.wait_for_timeout(1200)
    mine_tag = pg.locator('tr.mrow[data-key="%s"] .tag-mine' % A1.M1).count()
    mine_attr = pg.locator('tr.mrow[data-key="%s"]' % A1.M1).first.get_attribute('data-mine')
    # ★★D5:★這裡【刻意不拍】editor 端的列表 —— ★此刻它與「7-4 基準(通過之前的 IE 總表)」
    #   ★是同一個畫面(★反審核之後三欄又都空了)⇒ ★拍出來 sha256 相同,★對這一步不構成證據。
    #   ★這一步的證據是:★DOM 實得(.tag-mine 節點數、data-mine)+ manager 端那一張。
    ok78 = (asg_after > 0 and mine_tag > 0 and mine_attr == '1')
    rec.add('幕7', '7-8', '過' if ok78 else '不過',
            'ie_assignments %d → %d 列;editor 端 .tag-mine 節點 %d、data-mine=%s'
            % (asg_before, asg_after, mine_tag, mine_attr))
    out.append('\n### 7-8 ★manager 再指派一次給 editor\n```')
    out.append('★真右鍵 → 分派 → 打帳號(★真點真打,★不直打 API)')
    out.append('★`ie_assignments` %d → %d 列' % (asg_before, asg_after))
    out.append('★★判準落在 editor 那一端:.tag-mine 節點 = %d、data-mine = %s'
               % (mine_tag, mine_attr))
    out.append('★★裁定 #2「反審核後可指派給任何 editor」:★本庫只有 s7ed 一個 editor 帳號,'
               '★∴ 這裡驗到的是【還能再指派一次】,★「換一個人」要多一個帳號才驗得到。')
    out.append('```')

    # ── 7-9 ★★editor 在【同一個 V1】上改兩格 ──────────────────────────────
    open_edit()
    rs = rows_now()
    sq3, sq5 = rs[2]['seq'], rs[4]['seq']
    ok_a, why_a = S3.type_cell(pg, ZONE, sq3, 'lay', 6)
    ok_b, why_b = S3.type_cell(pg, ZONE, sq5, 'ac', 3)
    _save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    E.shot(pg, 'S14_7-9_同一版改兩格')
    lay3_now = E.qdb('SELECT layers_per_cut FROM model_ie_process'
                     ' WHERE stage_id=? AND zone=? AND seq=?', (sid1, ZONE, sq3))
    ac5_now = E.qdb('SELECT r.actual_operators FROM model_ie_row_actual r'
                    ' JOIN model_ie_process p ON p.id=r.row_id'
                    ' WHERE p.stage_id=? AND p.seq=? AND r.eolr=120', (sid1, sq5))
    sid_now = [r[0] for r in E.qdb(
        'SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id', (mid,))][-1]
    ok79 = (ok_a and ok_b and sid_now == sid1
            and lay3_now and float(lay3_now[0][0]) == 6.0
            and ac5_now and float(ac5_now[0][0]) == 3.0)
    rec.add('幕7', '7-9', '過' if ok79 else '不過',
            '第3列(seq=%s)層數 %s → %s;第5列(seq=%s)實際人數 %s → %s;'
            '★仍是同一版 stage_id %s(前置 %s);打字 %s/%s'
            % (sq3, base_lay3, lay3_now, sq5, base_ac5, ac5_now, sid_now, sid1,
               ok_a or why_a, ok_b or why_b))
    out.append('\n### 7-9 ★★editor 在【同一個 V1】上改兩格\n```')
    out.append('★第 3 列(seq=%s)【層數】 %s → %s(★工單:4 → 6)' % (sq3, base_lay3, lay3_now))
    out.append('★第 5 列(seq=%s)【實際人數】 %s → %s(★工單:2 → 3)' % (sq5, base_ac5, ac5_now))
    out.append('★★仍然是【同一版】:stage_id = %s(★前置那一版是 %s)—— '
               '★這一步的重點就是【沒有另存新版】' % (sid_now, sid1))
    out.append('```')

    # ── 7-10 ★editor 送審 V1 → manager 通過 ───────────────────────────────
    # ★★D6(★量測工具自己壞掉,★這一輪當場犯一次,★據實記):
    #   ★第一版判準寫成「通過之後歷史要 +1」⇒ 實得 3 → 3,★判紅。
    #   ★逐層查證後:★系統是對的 —— ★【送審】那一刻就進了一列 pending,
    #     ★【通過】只是把那一列的狀態改成已通過(★approve_review 是 UPDATE,不是 INSERT)。
    #   ⇒ ★★壞的是判準:★量的時點取在送審【之後】,★於是 +1 那一筆早就被算進基準裡。
    #   ★改成:★送審【之前】量一次 → 送審後 +1 → 通過後【列數不變、那一列的結果變成已通過】。
    goto_hist(pm)
    hist_pre10 = pm.evaluate("() => document.querySelectorAll('#panel-hist tbody tr').length")
    sub2 = pg.evaluate("() => {const b = document.getElementById('btn-submit-review');"
                       " return {exists: !!b, visible: !!(b && b.offsetParent !== null)};}")
    if sub2['visible']:
        pg.locator('#btn-submit-review').first.click()
        try:
            pg.wait_for_selector('#atlas-dlg-ok', timeout=4000)
            pg.locator('#atlas-dlg-ok').first.click()
        except Exception:
            pass
        pg.wait_for_timeout(1500)
    E.shot(pg, 'S14_7-10_editor再送審同一版')
    pend2 = dict(E.qdb("SELECT status, COUNT(*) FROM ie_review GROUP BY status")).get('pending', 0)
    goto_hist(pm)
    hist_b10 = pm.evaluate("() => document.querySelectorAll('#panel-hist tbody tr').length")
    pm.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, SEG),
            wait_until='networkidle')
    pm.wait_for_timeout(1200)
    apr2 = pm.evaluate("() => {const b = document.getElementById('btn-approve-stage');"
                       " return {exists: !!b, visible: !!(b && b.offsetParent !== null)};}")
    if apr2['visible']:
        pm.locator('#btn-approve-stage').first.click()
        try:
            pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
            pm.locator('#atlas-dlg-ok').first.click()
        except Exception:
            pass
        pm.wait_for_timeout(1800)
    E.shot(pm, 'S14_7-10_manager再通過同一版')
    appr2 = E.qdb('SELECT model_id, eolr, stage_id FROM model_ie_stage_approved'
                  ' WHERE model_id=?', (mid,))
    goto_hist(pm)
    hist_a10 = pm.evaluate("() => document.querySelectorAll('#panel-hist tbody tr').length")
    # ★★通過之後:★列數【不變】,★而★最上面那一列(★最新那一筆)的【結果】欄要變成「已通過」
    top10 = pm.evaluate(
        "() => {const tr = document.querySelector('#panel-hist tbody tr');"
        " return tr ? Array.from(tr.querySelectorAll('td')).map("
        "   t => (t.innerText||'').replace(/\\s+/g,' ').trim()) : null;}")
    ok710 = (sub2['visible'] and pend2 > 0 and apr2['visible']
             and any(str(r[2]) == str(sid1) for r in appr2)
             and hist_b10 == hist_pre10 + 1 and hist_a10 == hist_b10
             and bool(top10) and top10[4] == '已通過')
    rec.add('幕7', '7-10', '過' if ok710 else '不過',
            '送審鈕 %s → pending %d;通過鈕 %s;model_ie_stage_approved %s(★要有 stage_id=%s);'
            '審核歷史 送審前 %d → 送審後 %d → 通過後 %d 列;最新那一列 %s'
            % (sub2, pend2, apr2, appr2, sid1, hist_pre10, hist_b10, hist_a10, top10))
    out.append('\n### 7-10 ★editor 送審 V1 → manager 通過\n```')
    out.append('★送審後 pending = %d;★通過後 `model_ie_stage_approved` = %s'
               '(★要是【同一個 stage_id %s】)' % (pend2, appr2, sid1))
    out.append('★審核歷史列數:★送審前 **%d** → ★送審後 **%d**(+1)→ ★通過後 **%d**(不變)'
               % (hist_pre10, hist_b10, hist_a10))
    out.append('★★通過【不是】再多一列 —— ★是把送審那一列的【結果】改成已通過:')
    out.append('   ★最新那一列逐格 = %s' % (top10,))
    out.append('```')

    # ── 7-11 ★★審核記錄要有【逐格差異】(★Jim 指名要測的那一條)★本段【只量】────
    diff_hit = pm.evaluate(
        "() => {const p = document.getElementById('panel-hist');"
        " const txt = p ? (p.innerText||'') : '';"
        " const heads = Array.from(document.querySelectorAll('#panel-hist th'))"
        "   .map(x => (x.innerText||'').trim());"
        " const arrow = (txt.match(/→/g)||[]).length;"
        " const kw = ['差異','舊值','新值','改了哪','層數','實際人數'].filter("
        "   k => txt.indexOf(k) >= 0);"
        " return {heads: heads, arrow: arrow, kw: kw, len: txt.length};}")
    # ★資料層:★有沒有任何一張表在記【逐格差異】
    tbls = [r[0] for r in E.qdb(
        "SELECT name FROM sqlite_master WHERE type='table'"
        " AND (name LIKE '%diff%' OR name LIKE '%audit%' OR name LIKE '%cell%')")]
    # ★★判準不是「有沒有出現箭頭」,★是【★那兩列逐字對不對】——
    #   ★工單寫死了要看到哪兩列:裁斷機 第3列 層數 4 → 6;裁斷機 第5列 實際人數 2 → 3。
    diff_cell = pm.evaluate(
        "() => {const tr = document.querySelector('#panel-hist tbody tr');"
        " if (!tr) return null; const td = tr.querySelectorAll('td')[8];"
        " return td ? Array.from(td.querySelectorAll('div')).map("
        "   x => (x.innerText||'').replace(/\\s+/g,' ').trim()) : null;}")
    db_diff = E.qdb('SELECT zone, seq, field_label, old_value, new_value'
                    ' FROM ie_review_cell_diff ORDER BY id')
    E.shot(pm, 'S14_7-11_審核歷史看得到逐格差異')
    want = [('%s' % ZONE, 3, '層數', '4', '6'), ('%s' % ZONE, 5, '實際人數', '2', '3')]
    got = [(r[0], int(r[1]), r[2], str(r[3]), str(r[4])) for r in db_diff]
    ok711 = (sorted(got) == sorted(want) and diff_cell is not None
             and len(diff_cell) == 2
             and all(any(('第%d列' % w[1]) in ln and w[2] in ln
                         and w[3] in ln and w[4] in ln for ln in diff_cell)
                     for w in want))
    rec.add('幕7', '7-11', '過' if ok711 else '不過',
            '審核歷史表頭 %s;★逐格差異那一格逐列 %s;★DB `ie_review_cell_diff` %s;'
            '★期望 %s;★「→」%d 次;關鍵詞 %s;資料層 diff/audit/cell 類表 %s'
            % (diff_hit['heads'], diff_cell, got, want,
               diff_hit['arrow'], diff_hit['kw'], tbls))
    out.append('\n### 7-11 ★★審核記錄要有【逐格差異】(★Jim 指名要測的那一條)\n```')
    out.append('★工單逐字:★分區 | 第幾列 | 欄位名 | ★舊值 → 新值;'
               '★兩列:裁斷機 第3列 層數 4 → 6;裁斷機 第5列 實際人數 2 → 3')
    out.append('★★畫面層:審核歷史的表頭實得 = %s' % (diff_hit['heads'],))
    out.append('   ★整段文字裡「→」出現 **%d** 次;★命中關鍵詞 %s'
               % (diff_hit['arrow'], diff_hit['kw']))
    out.append('★★資料層:全庫找 diff/audit/cell 類的表 ⇒ %s' % (tbls or '★一張都沒有',))
    out.append('★★★逐格差異那一格,★逐列實得:')
    for ln in (diff_cell or []):
        out.append('     %s' % ln)
    out.append('★★DB `ie_review_cell_diff` 逐列 = %s' % (got,))
    out.append('★★期望(★工單寫死的那兩列)   = %s' % (want,))
    out.append('★★∴ ★判準不是「有沒有箭頭」,★是【那兩列逐字對得上】。')
    out.append('```')

    # ── 7-12 ★對照:另存 V2 → 送審 → 通過 → 只記「V2 何時通過」────────────────
    #   ★通過 = 鎖定(C-019:鎖定 = 停止收新版)⇒ ★要先反審核把鎖收回,★V2 才送得出去。
    goto_hist(pm)
    if pm.locator('#panel-hist button:has-text("反審核")').count():
        pm.locator('#panel-hist button:has-text("反審核")').first.click()
        try:
            pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
            pm.locator('#atlas-dlg-ok').first.click()
        except Exception:
            pass
        pm.wait_for_timeout(1500)
    open_edit()
    sa = pg.evaluate("() => {const b = document.getElementById('btn-save-as');"
                     " return !!(b && b.offsetParent !== null);}")
    if sa:
        pg.locator('#btn-save-as').first.click()
        A1.dlg_prompt(pg, 'V2')          # ★頁面內對話框:真打字 → 確定
        pg.wait_for_timeout(1500)
    stages_now = E.qdb('SELECT id, stage_name FROM model_ie_stage WHERE model_id=?'
                       ' ORDER BY id', (mid,))
    sid2 = stages_now[-1][0] if stages_now else None
    E.shot(pg, 'S14_7-12_另存V2')
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    if pg.locator('#btn-submit-review').is_visible():
        pg.locator('#btn-submit-review').first.click()
        try:
            pg.wait_for_selector('#atlas-dlg-ok', timeout=4000)
            pg.locator('#atlas-dlg-ok').first.click()
        except Exception:
            pass
        pg.wait_for_timeout(1500)
    pm.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, SEG),
            wait_until='networkidle')
    pm.wait_for_timeout(1200)
    if pm.locator('#btn-approve-stage').is_visible():
        pm.locator('#btn-approve-stage').first.click()
        try:
            pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
            pm.locator('#atlas-dlg-ok').first.click()
        except Exception:
            pass
        pm.wait_for_timeout(1800)
    goto_hist(pm)
    hist_12 = pm.evaluate(
        "() => Array.from(document.querySelectorAll('#panel-hist tbody tr')).map("
        "  tr => Array.from(tr.querySelectorAll('td')).map("
        "    t => (t.innerText||'').replace(/\\s+/g,' ').trim()))")
    E.shot(pm, 'S14_7-12_V2通過後的審核歷史')
    appr3 = E.qdb('SELECT model_id, eolr, stage_id FROM model_ie_stage_approved'
                  ' WHERE model_id=?', (mid,))
    v2_row = [r for r in hist_12 if r and 'V2' in (r[1] or '')]
    # ★★C-631 之後這一半才有意義:★V2 那一列的【逐格差異】要是空的,
    #   ★而★同一輪的 7-11 那一列有【2 列差異】⇒ ★基準不為 0(D4),★不是恆綠。
    v2_diff = E.qdb('SELECT COUNT(*) FROM ie_review_cell_diff d JOIN ie_review r'
                    ' ON r.id=d.review_id WHERE r.stage_name=?', ('V2',))[0][0]
    all_diff = E.qdb('SELECT COUNT(*) FROM ie_review_cell_diff')[0][0]
    ok712 = (sid2 is not None and str(sid2) != str(sid1)
             and any(str(r[2]) == str(sid2) for r in appr3) and bool(v2_row)
             and v2_diff == 0 and all_diff > 0)
    rec.add('幕7', '7-12', '過' if ok712 else '不過',
            '另存後版本 %s(V2 stage_id=%s,V1=%s);通過後 approved 表 %s;'
            '審核歷史裡 V2 那一列 %s;★V2 的逐格差異列數 %d(★要 0);'
            '★★全庫逐格差異列數 %d(★要 > 0,★否則這一條是恆綠)'
            % (stages_now, sid2, sid1, appr3, v2_row, v2_diff, all_diff))
    out.append('\n### 7-12 ★對照:另存 V2 → 送審 → 通過 → ★只記「V2 何時通過」\n```')
    out.append('★前置:★通過 = 鎖定(C-019 鎖定 = 停止收新版)⇒ ★先按反審核把鎖收回,'
               '★V2 才送得出去(★這一步本身也是 C-626 那顆鈕的第二次使用)')
    out.append('★版本清單實得:%s(★V1=%s、V2=%s)' % (stages_now, sid1, sid2))
    out.append('★通過後 `model_ie_stage_approved` = %s(★要指向 V2)' % (appr3,))
    out.append('★審核歷史裡 V2 那一列:%s' % (v2_row,))
    out.append('★★這一半現在【不是恆綠了】(C-631 做完之後):')
    out.append('   ★V2 那一列的逐格差異 = **%d** 列(★要 0)' % v2_diff)
    out.append('   ★★而同一輪全庫逐格差異 = **%d** 列(★7-11 那一次通過記下來的)'
               '⇒ ★基準不為 0(D4)' % all_diff)
    out.append('★★∴ 「不同版本只記何時通過、不記逐格差異」★是真的量到的,'
               '★不是因為系統根本不會記。')
    out.append('```')

    cm.close()
    ce.close()
    ok = (ok71 and ok72 and ok73 and ok74 and ok75 and ok76 and ok77
          and ok78 and ok79 and ok710 and ok711 and ok712)
    out.append('\n### ★幕 7 判定(★7-1 ~ 7-12)\n```')
    out.append('★7-1 %s　★7-2 %s　★7-3 %s　★7-4 %s　★7-5 %s　★7-6 %s'
               % tuple('過' if x else '★不過'
                       for x in (ok71, ok72, ok73, ok74, ok75, ok76)))
    out.append('★7-7 %s　★7-8 %s　★7-9 %s　★7-10 %s　★★7-11 %s　★7-12 %s'
               % tuple('過' if x else '★不過'
                       for x in (ok77, ok78, ok79, ok710, ok711, ok712)))
    out.append('```')
    write_result('★幕 7 · 審核 → 反審核 → 同版本再送審 · 7-1 ~ 7-12', out)
    return 0 if ok else 1


def act8(br, rec):
    """★幕 8 · 分區匯入(★C-635:8-1 ~ 8-7 ★真跑;8-0 的量法見下)。"""
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, mid2, _m3 = A1.run_act1(br)
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = ce.new_page()
    E.login(pg, 'editor')

    # ★★工單 S8 逐字:「★★每一個分區(23 個)都有一顆【匯入】」
    #   ★量法與 C-626 那一次同一支:★數【看得見的可點節點】裡命中「匯入」幾個,
    #     ★並且★同時數【整頁看得見的可點節點】當對照組 ——
    #     ★否則「命中 0」分不出是【沒有這顆鈕】還是【整頁都抓不到東西】。
    # ★★D6 工具先驗(★這一輪★真的抓到,據實記):★第一版只寫
    #   「命中【匯入】的可點節點」⇒ ★分區標題列 `tr.zone-h` 自己有 `onclick`(收合),
    #   ★而它的 `innerText` ★含子節點那顆鈕的字「匯入」 ⇒ ★它也被算成一顆
    #   ⇒ ★實得 **46 = 23 顆鈕 + 23 條標題列**,★而工單要的是【每分區一顆】。
    #   ⇒ ★口徑改成【★最內層那一個】(★命中集合裡不含其他命中者的節點)。
    #   ★★這個修正★不會把「0 顆」變成「有」:★沒有鈕的時候 h0 是空的,★最內層也是 0
    #     (★C-632 那一輪跑這個新口徑一樣是 0/23)—— ★∴ 它治的是【多算】,不是【放寬】。
    #   ★`hit_all` 一起留著:★兩個數字都印出來,★下一棒看得出差在哪。
    HIT = ("() => {const zs = [];"
           " document.querySelectorAll('table.zt[data-zone]').forEach(t => {"
           "   const all = Array.from(t.querySelectorAll("
           "     'button, a, [role=button], [onclick]'))"
           "     .filter(x => x.offsetParent !== null);"
           "   const h0 = all.filter(x => /匯入|import/i.test("
           "     (x.innerText||'') + ' ' + (x.id||'') + ' '"
           "     + (x.getAttribute('onclick')||'')));"
           "   const hit = h0.filter(x => !h0.some(y => y !== x && x.contains(y)));"
           "   zs.push({zone: t.getAttribute('data-zone'), vis: all.length,"
           "            hit: hit.length, hit_all: h0.length});});"
           " const page = Array.from(document.querySelectorAll("
           "   'button, a, [role=button], [onclick]'))"
           "   .filter(x => x.offsetParent !== null);"
           " const p0 = page.filter(x => /匯入|import/i.test("
           "   (x.innerText||'') + ' ' + (x.id||'') + ' '"
           "   + (x.getAttribute('onclick')||'')));"
           " const phit = p0.filter(x => !p0.some(y => y !== x && x.contains(y)));"
           " return {zones: zs, page_vis: page.length, page_hit: phit.length,"
           "         page_txt: phit.map(x => (x.innerText||'').trim() || x.id)};}")

    zall, tot_zone = [], 0
    for seg, segname in SEGS:
        pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, seg),
                wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
        r = pg.evaluate(HIT)
        E.shot(pg, 'S14_8-0_%s段找匯入鍵' % segname)
        zall.append((segname, r))
        tot_zone += len(r['zones'])

    n_zone_hit = sum(sum(z['hit'] for z in r['zones']) for _sn, r in zall)
    ok80 = (tot_zone == N_ZONES and n_zone_hit == tot_zone)
    rec.add('幕8', '8-0', '過' if ok80 else '不過',
            '四段分區數合計 %d(★來源 %d);★分區內命中「匯入」= %d;'
            '★逐段 %s' % (tot_zone, N_ZONES, n_zone_hit,
                          [(sn, r['page_vis'], r['page_hit']) for sn, r in zall]))
    out.append('### 8-0 ★23 個分區有沒有「匯入」鍵(★D2 ①:入口節點數)\n```')
    out.append('★★工單 S8 逐字:「★每一個分區(23 個)都有一顆【匯入】」')
    for sn, r in zall:
        out.append('★%s 段:分區 %d 個;★該頁看得見的可點節點 %d 個 ⇒ ★命中「匯入」= %d %s'
                   % (sn, len(r['zones']), r['page_vis'], r['page_hit'], r['page_txt']))
    out.append('★★四段分區數合計 = **%d**(★工單 23);★分區內命中「匯入」= **%d**'
               % (tot_zone, n_zone_hit))
    out.append('★★口徑(D6 修過):★命中只算【最內層那一個】—— ★分區標題列自己有 onclick'
               '(收合)且 innerText 含子節點的「匯入」二字,★不排掉會每個分區多算一顆'
               '(★C-634 第一次跑實得 46 = 23 顆鈕 + 23 條標題列)。')
    out.append('```')

    # ══ 8-1 ~ 8-7 ★真跑 ═══════════════════════════════════════════════════
    #   ★分區選【針車主流】:★源頭欄是手填的【正常時間 + 寬放率】,★真打得進去
    #     (★裁斷機那一區的正常時間是走刀數公式的,★量的會變成別件事)。
    #   ★★來源那一份資料★也是【真畫面真打】出來的 —— ★不種資料(D1)。
    ZS, ZONE = 'stitching', '針車主流'
    # ★★D6(★這一輪第三次):★`run_act1()` 回的 model_id 是【字串】(從 `data-model` 讀的),
    #   ★而清單那邊是 `+tr.getAttribute('data-imp-src')` = ★數字
    #   ⇒ ★`x['src'] == mid2` 永遠 False ⇒ ★8-2/8-6 判「不過」★而畫面是對的
    #     (★實得那一次:清單明明是 [('GD-M2','8','鞋名')],★斷言卻說「沒找到」)。
    #   ⇒ ★★兩邊在同一個地方收斂成 int,★不是在每個比較點各轉一次。
    MID, MID2 = int(mid), int(mid2)
    SRC_ITEMS = [(11, '來源甲'), (12, '來源乙'), (13, '來源丙'), (14, '來源丁'),
                 (15, '來源戊'), (16, '來源己'), (17, '來源庚'), (18, '來源辛')]
    TGT_ITEMS = [(21, '目標子'), (22, '目標丑')]

    def open_edit(p, m):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, m, ZS),
               wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def zrows(p):
        z = S3.read_zone(p, ZONE)
        return [r for r in (z['rows'] if z else []) if not r['isnew']]

    def newseq(p):
        z = S3.read_zone(p, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        return nr[-1]['seq'] if nr else None

    def build(p, m, items):
        open_edit(p, m)
        for nt, nm in items:
            s = newseq(p)
            S3.type_cell(p, ZONE, s, 'nt', nt)
            S3.type_cell(p, ZONE, s, 'ap', 10)
            S3.type_cell(p, ZONE, s, 'pn', nm)
            _save(p)
            p.reload(wait_until='networkidle')
            p.wait_for_selector('table.zt[data-zone]', timeout=15000)
        return zrows(p)

    def names(rs):
        """每一列的【工序/部件名】—— ★用來看「哪幾筆、什麼順序」。"""
        got = []
        for r in rs:
            v = ''
            for cc in r['cells']:
                if cc['cls'].split()[0] in ('pn', 's-process_name'):
                    v = cc['val'] or ''
                    break
            got.append(v)
        return got

    def nrows_db(m):
        return E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=? '
                     'AND segment=? AND zone=?', (m, ZS, ZONE))[0][0]

    # ── 前置(不計分):manager ★真右鍵★把 GD-M2 也分派給 editor ────────────────
    #   ★來源那一份資料要 editor 自己打進去(D1:不種資料)⇒ ★他得先被分派。
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    pm.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pm.wait_for_timeout(900)
    A1.ctx_on(pm, A1.row_of_model(pm, A1.M2).first, 'ctx-assign')
    A1.dlg_prompt(pm, E.USERS['editor'])
    pm.wait_for_timeout(1200)
    cm.close()

    src_rows = build(pg, mid2, SRC_ITEMS)
    S3.shot_zone(pg, ZONE, 'S14_8-1a_來源GD-M2建好8道')
    tgt_pre = build(pg, mid, TGT_ITEMS)
    S3.shot_zone(pg, ZONE, 'S14_8-1b_目標GD-M1先有2筆')
    ok81 = (len(tgt_pre) == 2 and len(src_rows) == 8)
    rec.add('幕8', '8-1', '過' if ok81 else '不過',
            '★目標分區(GD-M1／%s)實得 %d 筆;★來源(GD-M2／同一分區)實得 %d 筆'
            '(★X=2、Y=8 ★都不是 0 ⇒ 不是恆綠);★兩邊都是真打進去的'
            % (ZONE, len(tgt_pre), len(src_rows)))

    # ── 8-2 點該分區的「匯入」→ ★用鞋名找 → 選那個有 8 筆的來源 ───────────────
    def open_imp():
        pg.locator('table.zt[data-zone="%s"] button.btn-import' % ZONE).first.click()
        pg.wait_for_selector('#imp-dlg', timeout=8000)

    def find_by(q):
        pg.locator('#imp-q').first.click()
        pg.keyboard.press('Control+A')
        pg.keyboard.type(str(q), delay=25)          # ★逐字元,★不是 fill()
        pg.locator('#imp-find').first.click()
        pg.wait_for_selector('#imp-tbl tr[data-imp-src]', timeout=8000)
        return pg.evaluate(
            "() => Array.from(document.querySelectorAll('#imp-tbl tr[data-imp-src]'))"
            " .map(tr => ({src:+tr.getAttribute('data-imp-src'),"
            "   shoe:(tr.querySelector('.imp-shoe')||{}).textContent||'',"
            "   model:(tr.querySelector('.imp-model')||{}).textContent||'',"
            "   art:(tr.querySelector('.imp-art')||{}).textContent||'',"
            "   n:(tr.querySelector('.imp-n')||{}).textContent||'',"
            "   hit:(tr.querySelector('.imp-hit')||{}).textContent||''}))")

    def pick_and_go(src):
        pg.locator('#imp-tbl tr[data-imp-src="%s"]' % src).first.click()
        pg.locator('#imp-ok').first.click()
        pg.wait_for_selector('#imp-dlg', state='detached', timeout=8000)
        pg.wait_for_timeout(1500)
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)

    open_imp()
    lst = find_by('GD-SHOE-1')
    E.shot(pg, 'S14_8-2_用鞋名找到來源清單')
    hit2 = [x for x in lst if x['src'] == MID2]
    ok82 = (len(hit2) == 1 and hit2[0]['n'].strip() == '8'
            and '鞋名' in hit2[0]['hit'] and not any(x['src'] == MID for x in lst))
    rec.add('幕8', '8-2', '過' if ok82 else '不過',
            '★用鞋名「GD-SHOE-1」找 → 清單 %d 筆 %s;★選到的那一筆該分區筆數 = %s、'
            '找到的方式 = %s;★清單裡沒有自己(GD-M1)= %s'
            % (len(lst), [(x['model'], x['n'], x['hit']) for x in lst],
               hit2[0]['n'].strip() if hit2 else '(沒找到)',
               hit2[0]['hit'] if hit2 else '—',
               not any(x['src'] == MID for x in lst)))

    # ── 8-3 執行匯入 → 共 10 筆 ────────────────────────────────────────────
    pick_and_go(mid2)
    tgt_post = zrows(pg)
    S3.shot_zone(pg, ZONE, 'S14_8-3_匯入後共10筆')
    ok83 = (len(tgt_post) == 10 and nrows_db(mid) == 10)
    rec.add('幕8', '8-3', '過' if ok83 else '不過',
            '★匯入前 %d 筆 + 來源 %d 筆 → ★畫面實得 **%d** 筆;★回頭查 DB 同一分區 %d 列'
            % (len(tgt_pre), len(src_rows), len(tgt_post), nrows_db(mid)))

    # ── 8-4 ★前 2 筆逐格 bit 相同(★DOM 逐格,★不是只看後端)──────────────────
    diff = []
    for i in range(min(2, len(tgt_pre), len(tgt_post))):
        a, b = tgt_pre[i], tgt_post[i]
        if a['seq'] != b['seq']:
            diff.append('第%d列 序號 %s→%s' % (i + 1, a['seq'], b['seq']))
        ca, cb = a['cells'], b['cells']
        if len(ca) != len(cb):
            diff.append('第%d列 格數 %d→%d' % (i + 1, len(ca), len(cb)))
            continue
        for x, y in zip(ca, cb):
            if (x['cls'], x['val'], x['full'], x['dis'], x['ro']) != \
               (y['cls'], y['val'], y['full'], y['dis'], y['ro']):
                diff.append('第%d列 %s:%r→%r' % (i + 1, x['cls'], x['val'], y['val']))
    ncell = sum(len(r['cells']) for r in tgt_pre[:2])
    ok84 = (len(tgt_pre) == 2 and ncell > 0 and not diff)
    rec.add('幕8', '8-4', '過' if ok84 else '不過',
            '★前 2 筆逐格差異 **%d** 格(★比了 %d 格:class/值/data-full/disabled/readonly);'
            '★%s' % (len(diff), ncell, diff[:4] or '一格都沒動'))

    # ── 8-5 ★那 8 筆在最後面,序號接著編 ────────────────────────────────────
    seqs = [r['seq'] for r in tgt_post]
    nm_pre, nm_src, nm_post = names(tgt_pre), names(src_rows), names(tgt_post)
    ok85 = (seqs == [str(i) for i in range(1, 11)]
            and nm_post[:2] == nm_pre and nm_post[2:] == nm_src)
    rec.add('幕8', '8-5', '過' if ok85 else '不過',
            '★序號 %s;★前 2 筆的工序名 %s(★匯入前 %s);★後 8 筆 %s(★來源 %s)'
            % (seqs, nm_post[:2], nm_pre, nm_post[2:], nm_src))

    # ── 8-6 ★再測 ART 找、Model 找各一次(★各真的匯一次)────────────────────
    open_imp()
    l_art = find_by('A-201')
    E.shot(pg, 'S14_8-6a_用ART找')
    pick_and_go(mid2)
    n_after_art = len(zrows(pg))
    open_imp()
    l_mod = find_by('GD-M2')
    E.shot(pg, 'S14_8-6b_用Model找')
    pick_and_go(mid2)
    rows_final = zrows(pg)
    S3.shot_zone(pg, ZONE, 'S14_8-6c_三種找法各匯一次後')
    nm_fin = names(rows_final)
    ok86 = (any('ART' in x['hit'] for x in l_art if x['src'] == MID2)
            and any('Model' in x['hit'] for x in l_mod if x['src'] == MID2)
            and n_after_art == 18 and len(rows_final) == 26
            and nm_fin[:2] == nm_pre
            and [r['seq'] for r in rows_final] == [str(i) for i in range(1, 27)])
    rec.add('幕8', '8-6', '過' if ok86 else '不過',
            '★ART 找「A-201」→ 命中方式 %s、匯入後 %d 筆;'
            '★Model 找「GD-M2」→ 命中方式 %s、匯入後 %d 筆;'
            '★前 2 筆的工序名仍是 %s;★序號 1…%s 連續'
            % ([x['hit'] for x in l_art if x['src'] == MID2], n_after_art,
               [x['hit'] for x in l_mod if x['src'] == MID2], len(rows_final),
               nm_fin[:2], rows_final[-1]['seq'] if rows_final else '—'))

    # ── 8-7 ★鎖定版不能匯入(★三層:入口節點 0 / API 409 / ★回頭查 DB 沒改)────
    #   ★前置(不計分):editor 送審 → manager【通過並鎖定】(★狀態機:草稿→送審→通過)。
    pg.locator('#btn-submit-review').first.click()
    try:
        pg.wait_for_selector('#atlas-dlg-ok', timeout=4000)
        pg.locator('#atlas-dlg-ok').first.click()
    except Exception:
        pass
    pg.wait_for_timeout(1200)
    cm2 = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm2 = cm2.new_page()
    E.login(pm2, 'manager')
    pm2.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, ZS),
             wait_until='networkidle')
    try:
        pm2.wait_for_selector('#btn-approve-stage', timeout=15000)
        pm2.locator('#btn-approve-stage').first.click()
        pm2.wait_for_selector('#atlas-dlg-ok', timeout=4000)
        pm2.locator('#atlas-dlg-ok').first.click()
    except Exception:
        pass
    pm2.wait_for_timeout(1500)
    appr_hdr = E.qdb('SELECT COUNT(*) FROM ie_stage WHERE is_approved=1')[0][0]
    cm2.close()

    open_edit(pg, mid)
    n_db_pre = nrows_db(mid)
    ent = pg.evaluate(HIT)
    E.shot(pg, 'S14_8-7_鎖定版上沒有匯入鍵')
    n_hit_locked = sum(z['hit'] for z in ent['zones'])
    st_api, js_api = E.api_as('editor', 'POST',
                              '/api/model/%s/ie_import_zone' % mid,
                              {'eolr': 120, 'segment': ZS, 'zone': ZONE,
                               'source_model_id': mid2})
    n_db_post = nrows_db(mid)
    ok87 = (appr_hdr >= 1 and n_hit_locked == 0 and st_api in (403, 405, 409)
            and n_db_pre == n_db_post and n_db_pre > 0)
    rec.add('幕8', '8-7', '過' if ok87 else '不過',
            '★鎖定實得 ie_stage 已通過 %d 筆;★① 畫面層:該頁分區內「匯入」節點 = **%d**'
            '(★對照組:同頁看得見的可點節點 %d 個);★② API 層:直打 POST ie_import_zone → **%s**;'
            '★③ 資料層:該分區 DB 列數 %d → %d'
            % (appr_hdr, n_hit_locked, ent['page_vis'], st_api, n_db_pre, n_db_post))

    out.append('\n### 8-1 ~ 8-7 ★真跑(★真點真打,★不種資料)\n```')
    out.append('★分區 = 針車主流(★源頭欄【正常時間 + 寬放率】是手填的,★打得進去);'
               '★來源那 8 筆★也是 editor 在真畫面打出來的。')
    out.append('★8-1 目標 %d 筆 / 來源 %d 筆(★X、Y 都不是 0)'
               % (len(tgt_pre), len(src_rows)))
    out.append('★8-2 用鞋名找 → 清單 %s;★清單先顯示【該分區筆數】⇒ 選之前就知道是 8 筆'
               % [(x['model'], x['n'], x['hit']) for x in lst])
    out.append('★8-3 匯入後 ★畫面 %d 筆 / DB %d 列' % (len(tgt_post), nrows_db(mid)))
    out.append('★8-4 ★前 2 筆逐格差異 **%d** 格(比了 %d 格:class/值/data-full/disabled/readonly)'
               % (len(diff), ncell))
    out.append('★8-5 序號 %s;★後 8 筆 = 來源那 8 筆,★順序一致' % seqs)
    out.append('★8-6 ART 找 → %d 筆;Model 找 → %d 筆;★前 2 筆仍然沒動'
               % (n_after_art, len(rows_final)))
    out.append('★8-7 鎖定版三層:★入口節點 %d / ★API %s / ★DB %d → %d'
               % (n_hit_locked, st_api, n_db_pre, n_db_post))
    out.append('```')
    ce.close()
    write_result('★幕 8 · 分區匯入 · 8-0 ~ 8-7', out)
    return 0 if (ok80 and ok81 and ok82 and ok83 and ok84 and ok85 and ok86
                 and ok87) else 1


def act9(br, rec):
    """★幕 9 · IE 總表(★C-636:★本段【只量不改】—— ★先量五步各是什麼形狀)。"""
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, mid2, _m3 = A1.run_act1(br)
    MID, MID2 = int(mid), int(mid2)
    ZS, ZONE = 'stitching', '針車主流'
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = ce.new_page()
    E.login(pg, 'editor')

    def open_edit(m):
        pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, m, ZS),
                wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def zrows():
        z = S3.read_zone(pg, ZONE)
        return [r for r in (z['rows'] if z else []) if not r['isnew']]

    def newseq():
        z = S3.read_zone(pg, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        return nr[-1]['seq'] if nr else None

    def cell(r, *cands):
        for cc in r['cells']:
            if cc['cls'].split()[0] in cands:
                return cc['val']
        return None

    # ── 前置(不計分):editor 真打 3 道(★正常時間各不同 ⇒ 實際人數不會全部一樣)──
    open_edit(mid)
    for nt, nm in ((30, '總表甲'), (45, '總表乙'), (60, '總表丙')):
        s = newseq()
        S3.type_cell(pg, ZONE, s, 'nt', nt)
        S3.type_cell(pg, ZONE, s, 'ap', 10)
        S3.type_cell(pg, ZONE, s, 'pn', nm)
        _save(pg)
        pg.reload(wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    rs = zrows()
    acts = [cell(r, 'ac', 's-actual_operators') for r in rs]

    def fnum(v):
        try:
            return float(str(v).replace(',', ''))
        except (TypeError, ValueError):
            return None

    sum_act = sum(x for x in (fnum(v) for v in acts) if x is not None)
    S3.shot_zone(pg, ZONE, 'S14_9-0_editor建好3道')

    # ── 讀 IE 總表(★同一個讀法用在通過前/通過後,★口徑只有一份)──────────────
    READ_LIST = ("() => Array.from(document.querySelectorAll('tr.mrow'))"
                 " .map(tr => ({key: tr.getAttribute('data-key'),"
                 "   model: tr.getAttribute('data-model'),"
                 "   eolr: tr.getAttribute('data-eolr'),"
                 "   mp: Array.from(tr.querySelectorAll('td.mp'))"
                 "        .map(td => (td.innerText||'').trim())}))")

    def read_list(p):
        p.goto(E.BASE + '/ie-list', wait_until='networkidle')
        p.wait_for_timeout(1200)
        return p.evaluate(READ_LIST)

    def of(rows, m):
        return [r for r in rows if r['model'] and int(r['model']) == m]

    before = read_list(pg)
    E.shot(pg, 'S14_9-1a_通過前的IE總表')
    b1 = of(before, MID)
    blank_before = all(all(x in ('—', '', '-') for x in r['mp']) for r in b1)

    # ── 前置:editor 送審 → manager【通過並鎖定】(★狀態機,★不直接改欄位)────────
    open_edit(mid)
    pg.locator('#btn-submit-review').first.click()
    try:
        pg.wait_for_selector('#atlas-dlg-ok', timeout=4000)
        pg.locator('#atlas-dlg-ok').first.click()
    except Exception:
        pass
    pg.wait_for_timeout(1200)
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    pm.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, ZS),
            wait_until='networkidle')
    try:
        pm.wait_for_selector('#btn-approve-stage', timeout=15000)
        pm.locator('#btn-approve-stage').first.click()
        pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
        pm.locator('#atlas-dlg-ok').first.click()
    except Exception:
        pass
    pm.wait_for_timeout(1500)
    appr = E.qdb('SELECT COUNT(*) FROM ie_stage WHERE is_approved=1')[0][0]
    cm.close()

    after = read_list(pg)
    E.shot(pg, 'S14_9-1b_通過後的IE總表')
    a1 = of(after, MID)
    has_num_after = any(any(fnum(x) is not None for x in r['mp']) for r in a1)
    ok91 = (blank_before and has_num_after and appr >= 1)
    rec.add('幕9', '9-1', '過' if ok91 else '不過',
            '★同一份資料:★通過【前】GD-M1 三欄 %s(★全部空白 = %s);'
            '★通過【後】%s(★出現數字 = %s);★ie_stage 已通過 %d 筆'
            % ([r['mp'] for r in b1], blank_before,
               [r['mp'] for r in a1], has_num_after, appr))

    # ── 9-2 沒有審核版本的 Model → 三欄空白(★GD-M2 從頭到尾沒送審)───────────
    a2 = of(after, MID2)
    n_m2_rows = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                      (MID2,))[0][0]
    blank_m2 = bool(a2) and all(all(x in ('—', '', '-') for x in r['mp']) for r in a2)
    ok92 = blank_m2
    rec.add('幕9', '9-2', '過' if ok92 else '不過',
            '★GD-M2(★沒有審核版本)三欄 %s ⇒ 空白 = %s;'
            '★對照組:★同一輪 GD-M1(★有通過版)是 %s;★GD-M2 底下 IE 列數 = %d'
            % ([r['mp'] for r in a2], blank_m2, [r['mp'] for r in a1], n_m2_rows))

    # ── 9-3 ★60 與 120 都有 → 兩列;★只有一個 → 一列 ───────────────────────
    #   ★★實得 EOLR 版本數 = `model_ie_row_actual` 上真的存在的那幾版(BT-16:操作員存出來的)。
    eo_db = [r[0] for r in E.qdb(
        'SELECT DISTINCT a.eolr FROM model_ie_row_actual a '
        'JOIN model_ie_process p ON p.id=a.row_id WHERE p.model_id=? ORDER BY a.eolr',
        (MID,))]
    eo_ui = sorted(r['eolr'] for r in a1)
    ok93 = (len(eo_ui) == len(eo_db)) if eo_db else None
    rec.add('幕9', '9-3', '過' if ok93 else ('不過' if ok93 is False else '未取得證據'),
            '★DB 上真的存在的 EOLR 版本 %s(%d 版);★總表上 GD-M1 佔 %d 列(EOLR %s)'
            % (eo_db, len(eo_db), len(eo_ui), eo_ui))

    # ── 9-4 ★三欄 = 實際人數加總 ───────────────────────────────────────────
    ui_st = [fnum(r['mp'][1]) for r in a1 if len(r['mp']) > 1]
    db_sum = E.qdb('SELECT COALESCE(SUM(a.actual_operators),0) FROM model_ie_row_actual a '
                   'JOIN model_ie_process p ON p.id=a.row_id '
                   'WHERE p.model_id=? AND p.segment=? AND a.eolr=?',
                   (MID, ZS, 120))[0][0]
    # ★★D6(★這一輪又一次):★第一版拿 `model_ie_row_actual` 的 SUM 當基準 ⇒ 實得 **0**,
    #   ★而畫面上三道明明是 1.1 / 1.65 / 2.2。★原因:★實際人數【預設 = 理論人數】(5-1),
    #   ★沒有被手改過的那幾道★根本不落那張表 —— ★∴ 那個 SUM 量的不是「實際人數」,
    #   ★是「★被手改過的實際人數」。⇒ ★基準改回【★畫面上那三道的合計】(★使用者看到的那個數),
    #   ★DB 的 SUM ★仍然印出來當佐證,★不當判準。
    hit94 = [x for x in ui_st if x is not None and abs(x - sum_act) < 0.051]
    ok94 = (sum_act > 0 and bool(hit94))
    rec.add('幕9', '9-4', '過' if ok94 else '不過',
            '★編輯頁那 3 道的實際人數 %s(★合計 **%.2f**);★總表【針車】欄實得 %s '
            '⇒ ★對得上的列 %d(★基準 %.2f 不是 0);'
            '★佐證(不當判準):`model_ie_row_actual` 該段該版 SUM = %s '
            '—— ★預設值不落表,★那張表只收【被手改過的】'
            % (acts, sum_act, ui_st, len(hit94), sum_act, db_sum))

    # ── 9-5 ★雙擊 model 那一格 → 進編輯頁;★沒有編輯按鈕 ──────────────────
    nedit = pg.evaluate(
        "() => Array.from(document.querySelectorAll('button, a, [role=button]'))"
        " .filter(x => x.offsetParent !== null && /編輯|edit/i.test("
        "   (x.innerText||'') + ' ' + (x.id||''))).length")
    # ★入口只有【model 那一格】(`td.mk`,ie_list.html L250 逐字:「只有 model 這一格是入口」)
    pg.locator('tr.mrow[data-model="%s"] td.mk' % MID).first.dblclick()
    pg.wait_for_timeout(2000)
    url = pg.url
    ok95 = ('/ie-edit' in url and ('model_id=%d' % MID) in url and nedit == 0)
    E.shot(pg, 'S14_9-5_雙擊model進編輯頁')
    rec.add('幕9', '9-5', '過' if ok95 else '不過',
            '★雙擊後網址 = %s(★含 /ie-edit 與 model_id=%d = %s);'
            '★總表上看得見的「編輯」鈕 = %d 顆(★工單:沒有編輯按鈕)'
            % (url, MID, ('/ie-edit' in url and ('model_id=%d' % MID) in url), nedit))

    out.append('### 幕 9 · IE 總表(★只量不改)\n```')
    out.append('★9-1 ★通過前 %s → ★通過後 %s(★同一份資料,★中間只做了送審+通過)'
               % ([r['mp'] for r in b1], [r['mp'] for r in a1]))
    out.append('★9-2 ★沒有審核版本的 GD-M2:%s;★對照組 GD-M1(有通過版):%s'
               % ([r['mp'] for r in a2], [r['mp'] for r in a1]))
    out.append('★9-3 ★DB 上真的存在的 EOLR 版本 %s;★總表佔 %d 列(EOLR %s)'
               % (eo_db, len(eo_ui), eo_ui))
    out.append('★9-4 ★實際人數 %s(合計 %.2f)/ DB 合計 %s / 總表針車欄 %s'
               % (acts, sum_act, db_sum, ui_st))
    out.append('★9-5 ★雙擊後網址 %s;★看得見的「編輯」鈕 %d 顆' % (url, nedit))
    out.append('★★本段【只量不改】—— ★實作碼一行未改。')
    out.append('```')
    ce.close()
    write_result('★幕 9 · IE 總表(★只量不改)· 9-1 ~ 9-5', out)
    return 0 if (ok91 and ok92 and ok93 and ok94 and ok95) else 1


# ★act16 用的選擇器：JS 裡用雙引號，Python 這一層就不必再跳脫（跳脫寫錯過一次）
JS_ROWS_SEL = '"table.zt[data-zone=\'裁斷機\'] tbody tr[data-seq]"'


def act16(br, rec):
    """★幕 1 的【1-6 補驗】· ★頁首與表頭凍結 —— ★C-638。

    ★★為什麼要另外一段(★不是把 act1 再跑一次):
      ★act1 的 1-6 判到【未取得證據】,★原因不是系統壞,★是★**基準不足**(D4):
      `.ztwrap` 是【一個分區一個】、`max-height:72vh` 是【上限】,
      ★那個 Model 每一區只有 2 道 ⇒ 容器高 == 內容高 ⇒ ★垂直永遠不會捲
      ⇒ ★sticky 沒有東西可以黏,★量不到。
    ★★∴ 這一段先【把一個分區的道數用真畫面加到夠多】(★按工序旁的「插入」,★不種資料),
      ★等到 `.ztwrap` 真的垂直可捲(★基準 > 0)★之後★再量表頭凍不凍結。
    """
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)
    ZONE = '裁斷機'
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pg = ce.new_page()
    E.login(pg, 'editor')
    pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def rows():
        z = S3.read_zone(pg, ZONE)
        return [r for r in (z['rows'] if z else []) if not r['isnew']]

    def newseq():
        z = S3.read_zone(pg, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        return nr[-1]['seq'] if nr else None

    def wrap0():
        # ★重畫的那一瞬間 `.ztwrap` 會短暫不在（實得：按「插入」之後整區重畫）——
        #   ★等它回來再讀，★不是當場炸掉（炸掉會把【時點沒等】報成【沒有容器】）。
        try:
            pg.wait_for_selector('.ztwrap', timeout=10000)
        except Exception:
            pass
        ws = pg.evaluate(BOX_JS)['wraps']
        return ws[0] if ws else {'sh': None, 'ch': None, 'sw': None, 'cw': None,
                                 'vscroll': False, 'hscroll': False, 'i': -1}

    # ── 前置(不計分):★先真打一道,★「插入」要有一列可以按 ────────────────────
    n_pre = len(rows())
    if not n_pre:
        sq = newseq()
        S3.type_cell(pg, ZONE, sq, 'nt', 30)
        S3.type_cell(pg, ZONE, sq, 'ap', 10)
        S3.type_cell(pg, ZONE, sq, 'pn', '凍結基準第一道')
        _save(pg)
        pg.reload(wait_until='networkidle')
        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
    w_before = wrap0()
    n0 = len(rows())

    # ── ★真按「插入」把這一區加到【容器真的垂直可捲】為止(★上限 80 次,★不無限跑)──
    # ★★停止條件用【道數】不用【容器高度】：★重畫中途讀到的容器尺寸會跳
    #   （實得：同一支跑兩次，一次停在 18 道/366px、一次停在 13 道/116px）——
    #   ★道數是穩定的可觀察值，★而 24 道 ≈ 可捲範圍 500 px 以上，★夠量 sticky。
    N_TARGET = 24
    clicks, grew = 0, []

    def rows_settled():
        # ★2026-10-17 紅向修理第二輪:按「插入」後整區重畫,★重畫中途 read_zone 會讀到 0 列
        #   ⇒ 舊碼 `if not rs: break` 把【時點沒等】當成【沒有列】提早收手
        #   (★實得:同一支連跑三次,一次停在 11 道、E2 隊那一次停在 4 道,★沒有任何「按插入失敗」)。
        #   ★等表回來、讀到非空才算數;★連讀 6 次(約 2 秒)仍是 0 才當真沒有。
        rs = []
        for _t in range(6):
            try:
                pg.wait_for_selector('table.zt[data-zone="%s"] tr[data-seq]' % ZONE, timeout=5000)
            except Exception:
                pass
            try:
                rs = rows()
            except Exception:
                rs = []
            if rs:
                return rs
            pg.wait_for_timeout(350)
        return rs

    while clicks < 80:
        rs = rows_settled()
        if len(rs) >= N_TARGET:
            break
        if not rs:
            grew.append('★第 %d 次之前讀不到任何道(重畫等了 6 次仍為 0)' % (clicks + 1))
            break
        seq = rs[-1]['seq']
        try:
            pg.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] .btn-ins'
                       % (ZONE, seq)).first.click(timeout=5000)
        except Exception as ex:
            grew.append('★第 %d 次按插入失敗:%s' % (clicks + 1, str(ex)[:60]))
            break
        clicks += 1
        try:
            pg.wait_for_function(
                'n => document.querySelectorAll('
                + JS_ROWS_SEL + ').length > n',
                arg=len(rs), timeout=8000)
        except Exception:
            pass
    # ★重畫中途讀會讀到 0（實得:同一次跑印出「加到 0 道」而容器明明是 1386/720）——
    #   ★讀三次取最大，★不是讀一次就當真（D6:先確認量測工具沒在說謊）。
    n1 = 0
    for _t in range(3):
        try:
            pg.wait_for_selector('table.zt[data-zone]', timeout=8000)
        except Exception:
            pass
        n1 = max(n1, len(rows()))
        if n1 >= N_TARGET:
            break
        pg.wait_for_timeout(400)
    w_after = wrap0()
    S3.shot_zone(pg, ZONE, 'S14_1-6a_裁斷機加到容器可捲')

    # ── ★量①:頁首跟【視窗】捲 ────────────────────────────────────────────
    # ★★滑鼠要先移到【任何 .ztwrap 以外】的地方 —— ★否則滾輪捲的是那個容器，
    #   ★而不是視窗（★實得：第一版 scrollY 0→0，★被誤讀成「頁首量不到」）。
    def mouse_outside():
        box = pg.evaluate("() => {const w = document.querySelector('.ztwrap');"
                          " const r = w ? w.getBoundingClientRect() : null;"
                          " return {right: r ? r.right : 0, w: window.innerWidth,"
                          " h: window.innerHeight};}")
        x = min(box['w'] - 6, max(box['right'] + 20, box['w'] - 6))
        pg.mouse.move(x, box['h'] / 2)

    mouse_outside()
    pg.mouse.wheel(0, -3000)
    pg.wait_for_timeout(250)
    b0 = pg.evaluate(BOX_JS)
    pg.mouse.wheel(0, 1400)
    try:
        pg.wait_for_function('y => window.scrollY > y + 200', arg=b0['y'], timeout=5000)
    except Exception:
        pass
    bw = pg.evaluate(BOX_JS)
    ok_head = (b0['head'] == bw['head'] and bw['y'] > b0['y'] + 200)
    E.shot(pg, 'S14_1-6b_視窗往下捲之後')

    # ── ★量②:表頭在 `.ztwrap` 裡 sticky ★(★這一次容器【真的可捲】)──────────
    # ★★表頭有【兩列】(hdr1 群組列 / hdr2 欄名列)＋最上面一列分區標題(`zone-h`)：
    #   ★要逐列量，★不能只量一列 —— ★只量一列時「動了 34 px」看不出是哪一列在動。
    HEAD_JS = r"""() => {
      const w = document.querySelector('.ztwrap');
      const t = w ? w.querySelector('table.zt') : null;
      const out = {wrap: w ? Math.round(w.getBoundingClientRect().top) : null,
                   wy: w ? Math.round(w.scrollTop) : null, rows: []};
      if (t) Array.from(t.querySelectorAll('thead tr')).forEach((tr, i) => {
        const th = tr.querySelector('th');
        out.rows.push({i: i, cls: tr.className,
                       top: th ? Math.round(th.getBoundingClientRect().top) : null,
                       h: th ? Math.round(th.getBoundingClientRect().height) : null,
                       sticky: th ? getComputedStyle(th).position : null,
                       stickyTop: th ? getComputedStyle(th).top : null});
      });
      return out;
    }"""
    tb = pg.locator('table.zt[data-zone="%s"] tbody' % ZONE).first
    tb.scroll_into_view_if_needed(timeout=5000)
    bb = tb.bounding_box()
    pg.mouse.move(bb['x'] + bb['width'] / 2, bb['y'] + min(120, bb['height'] / 2))
    # ★★先把容器捲回【最上面】再量 —— ★`scroll_into_view` 會把它捲到底，
    #   ★捲到底之後再往下捲【捲不動】，滾輪會冒泡到外層（實得：66 → 66）。
    pg.mouse.wheel(0, -3000)
    try:
        pg.wait_for_function('() => {const w = document.querySelector(".ztwrap");'
                             ' return w && w.scrollTop === 0;}', timeout=5000)
    except Exception:
        pass
    # ★★★先捲一小段【讓 sticky 先卡上】再取基準 —— ★這一條是 D6 又一次：
    #   ★thead 裡第 0 列是分區標題列(`zone-h`)，★捲之前 hdr1 在它下面(top 171)，
    #   ★捲之後才貼到容器頂(top 140)。★那 31 px ★是【卡上去】的過程，
    #   ★★不是「表頭沒凍結」—— ★從 scrollTop=0 取基準必然把它讀成「動了」。
    _w0 = pg.evaluate(BOX_JS)
    _rng = (_w0['wraps'][0]['sh'] - _w0['wraps'][0]['ch']) if _w0['wraps'] else 0
    pg.mouse.wheel(0, 120)
    try:
        pg.wait_for_function('() => {const w = document.querySelector(".ztwrap");'
                             ' return w && w.scrollTop >= 100;}', timeout=5000)
    except Exception:
        pass
    b1 = pg.evaluate(BOX_JS)
    _hd1 = pg.evaluate(HEAD_JS)
    E.shot(pg, 'S14_1-6b2_容器先捲一小段讓表頭卡上')
    # ★★捲【剩下範圍的一半】，★不要捲到底：★捲到底之後多出來的滾輪量會冒泡到視窗，
    #   ★視窗一動表頭當然跟著動 —— ★那是「捲過頭」，★不是「表頭沒凍結」
    #   （★實得：範圍 366 px 時捲 900 ⇒ 容器到底 366、視窗又被捲 34 ⇒ 表頭 200→166）。
    _delta = max(80, int((_rng - (b1['wy'] or 0)) * 0.5))
    pg.mouse.wheel(0, _delta)
    try:
        pg.wait_for_function(
            'wy => {const w = document.querySelector(".ztwrap");'
            ' return w && w.scrollTop > wy + 50;}', arg=b1['wy'], timeout=5000)
    except Exception:
        pass
    b2 = pg.evaluate(BOX_JS)
    E.shot(pg, 'S14_1-6c_在表格容器裡往下捲之後')
    hd2 = pg.evaluate(HEAD_JS)
    # ★hd1 ＝【sticky 已經卡上之後】那個時點的逐列位置（★不是 scrollTop=0 那個時點）——
    #   ★兩個時點之間【只有容器在捲】⇒ ★表頭該一格都不動。
    hd1 = _hd1
    can_test = bool(b1['wraps'][0]['vscroll'])
    scrolled = (b2['wy'] is not None and b1['wy'] is not None and b2['wy'] > b1['wy'] + 50)
    # ★★量②要成立的前提：★這一段【只有容器在捲】。★視窗也跟著動的話，
    #   ★表頭的位置就不只受 sticky 影響 ⇒ ★那一次不算證據（★據實記，不判系統壞）。
    win_still = (b1['y'] == b2['y'])
    # ★逐列判：★每一列表頭在【兩個時點】的螢幕位置差 ≤ 1 px 才算凍結
    _rowmove = [(r1['cls'], (r2['top'] - r1['top'])
                 if (r1['top'] is not None and r2['top'] is not None) else None)
                for r1, r2 in zip(hd1['rows'], hd2['rows'])
                if (r1['cls'] or '').startswith('hdr')]
    _rows_still = bool(_rowmove) and all(m is not None and abs(m) <= 1
                                         for _c, m in _rowmove)
    ok_th = (b1['th'] == b2['th'] and scrolled and win_still and _rows_still)
    verdict = ('過' if (ok_head and ok_th) else
               ('未取得證據' if not (can_test and scrolled and win_still) else '不過'))
    rec.add('幕1', '1-6', verdict,
            '★把 %s 由 %d 道加到 %d 道(★真按「插入」%d 次)⇒ ★容器 scrollH/clientH '
            '%s/%s → %s/%s、★垂直可捲 %s → %s;'
            '★頁首:scrollY %s→%s 位置 %s→%s;★表頭:ztwrap.scrollTop %s→%s 位置 %s→%s'
            % (ZONE, n0, n1, clicks, w_before['sh'], w_before['ch'],
               w_after['sh'], w_after['ch'], w_before['vscroll'], w_after['vscroll'],
               b0['y'], bw['y'], b0['head'], bw['head'],
               b1['wy'], b2['wy'], b1['th'], b2['th'])
            # ★2026-10-17 紅向修理第二輪:判準 `_rows_still` 吃的是【真表逐列位移】,★實得卻從未寫進 actual ——
            #   上面的「表頭位置」取自 BOX_JS 的 `document.querySelector('table.zt thead tr.hdr2 th')`,
            #   ★而 `#floathead` 複本(position:fixed)在文件順序上排在分區表前面 ⇒ 量到的常是複本,★永遠不動。
            #   ⇒ 紅向放回缺陷那一輪判「不過」,actual 卻與正向逐字相同(框架判無效)。補上判準真正吃的那個量。
            + ';★表頭逐列位移 %s(判準:每列 ≤1 px)' % _rowmove)
    out.append('')
    out.append('### 1-6 ★頁首與表頭凍結:★往下捲 → 它們不動(★C-638 補驗)')
    out.append('```')
    out.append('★★先把【基準】做出來(D4:基準為 0 的判準什麼都沒驗到):')
    out.append('★真按工序旁的「插入」%d 次 ⇒ %s 由 %d 道 → ★%d 道(★真畫面,★不種資料)'
               % (clicks, ZONE, n0, n1))
    out.append('★容器(第一個 `.ztwrap`)scrollH/clientH %s/%s → ★%s/%s;★垂直可捲 %s → ★%s'
               % (w_before['sh'], w_before['ch'], w_after['sh'], w_after['ch'],
                  w_before['vscroll'], w_after['vscroll']))
    for g in grew:
        out.append('   %s' % g)
    out.append('★① 頁首 → 跟【視窗】捲　scrollY %s → %s(★真的捲了 = %s)'
               % (b0['y'], bw['y'], bw['y'] > b0['y'] + 200))
    out.append('   頁首 top/left %s → %s ⇒ ★%s'
               % (b0['head'], bw['head'], '不動' if ok_head else '★動了'))
    out.append('★② 表頭 → 在 `.ztwrap`(max-height:72vh)裡 sticky')
    out.append('   ★滑鼠移到表格上再捲 %d px(★可捲範圍 %d px,★只捲一半不捲到底):'
               'ztwrap.scrollTop %s → %s(★容器真的捲了 = %s)'
               % (_delta, _rng, b1['wy'], b2['wy'], scrolled))
    out.append('   ★★同一段【視窗沒有跟著動】= %s(scrollY %s → %s)'
               % (win_still, b1['y'], b2['y']))
    out.append('   表頭 top/left %s → %s ⇒ ★%s'
               % (b1['th'], b2['th'], '不動' if ok_th else '★動了'))
    out.append('★★表頭【逐列】量(★容器 top %s;★捲之前 scrollTop %s → 捲之後 %s):'
               % (hd1['wrap'], hd1['wy'], hd2['wy']))
    for r1, r2 in zip(hd1['rows'], hd2['rows']):
        out.append('   第%d列 class「%s」 position:%s top:%s ⇒ ★螢幕 top %s → %s(★差 %s px)'
                   % (r1['i'], r1['cls'], r1['sticky'], r1['stickyTop'],
                      r1['top'], r2['top'],
                      (r2['top'] - r1['top']) if (r1['top'] is not None
                                                  and r2['top'] is not None) else '?'))
    out.append('★★判定 1-6 = ★%s' % verdict)
    if verdict == '未取得證據':
        out.append('   ★★據實記:★容器可捲 = %s、★這一次真的捲了 = %s ⇒ ★量不到 ≠ 壞了'
                   % (can_test, scrolled))
    out.append('```')
    ce.close()
    write_result('★幕 1 · 建立與版面(★1-6 補驗:表頭凍結)', out)
    return 0 if verdict == '過' else 1


def act17(br, rec):
    """★角色 viewer —— ★實作在 `s14_roles.py`(★這一支已經很長,角色那幾段另開一檔)。"""
    import s14_roles
    return s14_roles.act17(br, rec)


def act18(br, rec):
    """★角色 manager —— ★實作在 `s14_roles.py`。"""
    import s14_roles
    return s14_roles.act18(br, rec)


def act19(br, rec):
    """★C-642 切版本→送審 逐格量測(★只量不改)—— ★實作在 `s14_c642.py`。"""
    import s14_c642
    return s14_c642.act19(br, rec)


def act20(br, rec):
    """★角色 manager · K9 剩下那四步 —— ★實作在 `s14_k9.py`。"""
    import s14_k9
    return s14_k9.act20(br, rec)


def act21(br, rec):
    """★角色 editor · K8 第一段(E-1~E-5 + E-0a)—— ★實作在 `s14_k8.py`。"""
    import s14_k8
    return s14_k8.act21(br, rec)


def act22(br, rec):
    """★角色 editor · K8 第二段(E-6/E-7/E-8)—— ★實作在 `s14_k8b.py`。"""
    import s14_k8b
    return s14_k8b.act22(br, rec)


def act23(br, rec):
    """★角色 editor · K8 第三段(E-9 合／E-10 解除)—— ★實作在 `s14_k8c.py`。"""
    import s14_k8c
    return s14_k8c.act23(br, rec)


def act24(br, rec):
    """★角色 editor · K8 第四段(E-11 分區匯入)—— ★實作在 `s14_k8d.py`。"""
    import s14_k8d
    return s14_k8d.act24(br, rec)


def act25(br, rec):
    """★角色 editor · K8 第五段前半(E-12/E-13/E-14)—— ★實作在 `s14_k8e.py`。"""
    import s14_k8e
    return s14_k8e.act25(br, rec)


def act29(br, rec):
    '''★共通 K12(四個角色三件的對照表)—— ★實作在 `s14_k8i.py`。'''
    import s14_k8i
    return s14_k8i.act29(br, rec)


def act30(br, rec):
    '''★K10 補修(viewer 看不到送審鈕)—— ★實作在 `s14_k10a.py`。'''
    import s14_k10a
    return s14_k10a.act30(br, rec)


def act31(br, rec):
    '''★裁定 2 的【換人】那一半(反審核後可指派給任何 editor)—— ★實作在 `s14_k9b.py`。'''
    import s14_k9b
    return s14_k9b.act31(br, rec)


def act32(br, rec):
    '''★裁定 7「我的」標示清楚就好 —— ★實作在 `s14_r7.py`。'''
    import s14_r7
    return s14_r7.act32(br, rec)


def act28(br, rec):
    '''★角色 admin · K11(看得到什麼/按得動什麼/該擋的有沒有擋)—— ★實作在 `s14_k8h.py`。'''
    import s14_k8h
    return s14_k8h.act28(br, rec)


def act27(br, rec):
    '''★角色 editor · K8 第六段(送審/駁回原因原文/不該看到審核鈕與反審核)—— ★實作在 `s14_k8g.py`。'''
    import s14_k8g
    return s14_k8g.act27(br, rec)


def act26(br, rec):
    """★角色 editor · K8 第五段後半(E-15 刪除未通過的版本)—— ★實作在 `s14_k8f.py`。"""
    import s14_k8f
    return s14_k8f.act26(br, rec)


def act33(br, rec):
    """★裁定 6「電腦針車 IF 照規格書作業」的 D1 真畫面 —— ★實作在 `s14_c660.py`。"""
    import s14_c660
    return s14_c660.act33(br, rec)


ACTS = {'1': act1, '2': act2, '3': act3, '4': act4,
        '5': act5, '6': act6, '7': act7, '8': act8, '9': act9,
        '16': act16, '17': act17, '18': act18, '19': act19, '20': act20,
        '21': act21, '22': act22, '23': act23, '24': act24, '25': act25,
        '26': act26, '27': act27, '28': act28, '29': act29,
        '30': act30, '31': act31, '32': act32, '33': act33}


def main():
    act = '1'
    if '--act' in sys.argv:
        act = sys.argv[sys.argv.index('--act') + 1]
    t0 = time.time()                       # ★★本輪的起點(★截圖判準只算本輪那幾張)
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
    # ★★C-642(★量測工具自己的口徑,D6):★D5 的判準是【★同輪】sha256 相同 = 0,
    #   ★而 `E.SHOT` 是【一整天共用】的目錄 —— 先前這裡掃的是【整個目錄】,
    #   ★於是【上一輪別的 act 拍的同一個狀態】會被算成本輪重複
    #   (★實得:C-642 這一輪與 C-641 的 `S14_K9-0` 撞號,而那兩張本來就不同輪)。
    #   ⇒ ★★本輪 = ★這一次跑【真的寫出來】的那幾張(mtime ≥ 開跑時間);
    #     ★整個目錄那個數字★照樣印出來(★不隱藏),★但它★不是 D5 的判準。
    h, hall = {}, {}
    if os.path.isdir(E.SHOT):
        for f in sorted(os.listdir(E.SHOT)):
            if not f.endswith('.png'):
                continue
            fp = os.path.join(E.SHOT, f)
            hx = hashlib.sha256(open(fp, 'rb').read()).hexdigest()
            hall.setdefault(hx, []).append(f)
            if os.path.getmtime(fp) >= t0 - 1:
                h.setdefault(hx, []).append(f)
    dup = sum(len(v) for v in h.values() if len(v) > 1)
    print('★★本輪截圖 %d 張;★sha256 相同 %d 張(★必須 0)'
          % (sum(len(v) for v in h.values()), dup))
    for k, v in h.items():
        if len(v) > 1:
            print('   ★本輪重複 %s' % v)
    print('★(參考)整個 %s 目錄 %d 張;★跨輪撞號 %d 張 —— ★不是 D5 的判準'
          % (os.path.basename(E.SHOT), sum(len(v) for v in hall.values()),
             sum(len(v) for v in hall.values() if len(v) > 1)))
    for k, v in hall.items():
        if len(v) > 1:
            print('   ★跨輪相同 %s' % v)
    return rc


if __name__ == '__main__':
    sys.exit(main())
