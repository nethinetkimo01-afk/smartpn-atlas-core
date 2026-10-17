# -*- coding: utf-8 -*-
"""test_layout_allocation.py — 勾選分配表 allocation.html 套 LAYOUT_RULES §二 的版面驗收
（中樞總單 item#5；頁面級：真瀏覽器量 getBoundingClientRect）。

★三條斷言各自都有**破壞後會紅**的對照（LAYOUT_RULES §七：沒有紅向的版面斷言不算數）：
  ① 同類欄必等寬：全頁所有 `.col-num`（跨 ≥3 個 LEAN 表）寬度 ±0 全等 = 64px
     ★紅向①：拿掉定寬（width:auto）→ 依內容散開不等寬
  ② 免橫捲：資料表 scrollWidth==clientWidth；頁面 body 不橫向溢出
     ★紅向②：把 `.col-num` 撐到 400px → 欄寬總和超出容器 → 表/頁真的橫向溢出（證偵測器抓得到溢出）
  ③ 縮放不變形：80/100/150% 三縮放下 ① 仍成立（等比、同級 ±0）
     ★紅向③：在 150% 縮放下拿掉定寬 → 同級不再全等（證 ③ 不是恆綠）

★A4 內容不變量（本批改了 render 的 th/td class 映射，故必須證「只加 class、零內容變更／零欄位錯位」）：
  - 逐格語意對位：每表 checkbox 後第一欄＝文字（.col-text，非純數字）、其餘 .col-num 皆數字或「—」
  - ★改版前後對照：把磁碟上的 allocation.html 換成 **main 版**（`git show main:allocation.html`，只差那 3 處 class 映射）
    重新渲染，斷言 `#content` 的**可見文字逐字相同** ⇒ class 映射對顯示內容零影響、欄位未錯位。
    （利用 `send_from_directory` 每請求讀檔；換檔以 try/finally 硬還原）

環境（隔離）：serve_sandbox_layout.py → http://127.0.0.1:5401（me129_sandbox.db 拋棄式複本、env=test）。
用法：LAYOUT_BASE=http://127.0.0.1:5401 python test_layout_allocation.py
"""
import os, sys, io, subprocess
try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass
from playwright.sync_api import sync_playwright

BASE = os.environ.get('LAYOUT_BASE', 'http://127.0.0.1:5401')
ROOT = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(ROOT, 'allocation.html')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
R = []
def rec(n, ok, d=''):
    R.append((n, bool(ok)))
    print(f"  {'[OK]' if ok else '[RED]'} {n}" + (f"　— {d}" if d else ''))
    return bool(ok)

MEASURE_JS = r"""
() => {
  const cells = [...document.querySelectorAll('#content table td.col-num, #content table th.col-num')];
  const widths = cells.map(c => Math.round(c.getBoundingClientRect().width * 100) / 100);
  const tables = [...document.querySelectorAll('#content table')];
  const overflow = tables.map(t => t.scrollWidth - t.clientWidth).filter(d => d > 1);
  return {
    widths, nCells: cells.length, nTables: tables.length,
    bodyOverflow: document.body.scrollWidth - document.documentElement.clientWidth,
    tableOverflowCount: overflow.length,
  };
}
"""

# 逐格語意對位：抽第一個 part-row，回 [checkbox 後各 td 的 (class, text, 是否數字或—)]
SEMANTIC_JS = r"""
() => {
  const tbl = document.querySelector('#content table');
  if (!tbl) return null;
  const hdrs = [...tbl.querySelectorAll('thead th')].map(th => ({cls: th.className.trim(), txt: th.innerText.trim()}));
  const row = tbl.querySelector('tbody tr.part-row');
  if (!row) return {hdrs, cells: null};
  const tds = [...row.querySelectorAll('td')];
  const cells = tds.map(td => {
    const t = td.innerText.trim();
    const isNumOrDash = (t === '—' || t === '' || /^[\d.,\-]+$/.test(t.replace(/\s/g,'')));
    return {cls: td.className.trim(), txt: t, isNumOrDash};
  });
  return {hdrs, cells};
}
"""

def spread(w):
    return (max(w) - min(w)) if w else None

def content_text(pg):
    return pg.eval_on_selector('#content', 'e => e.innerText')

def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1600, "height": 1000})
        pg = ctx.new_page()
        pg.on("dialog", lambda d: d.accept())
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        pg.goto(f"{BASE}/login", wait_until="domcontentloaded")
        pg.fill("#username", "jim"); pg.fill("#password", "admin123")
        pg.click("#btnLogin"); pg.wait_for_timeout(900)

        pg.goto(f"{BASE}/allocation", wait_until="domcontentloaded")
        pg.wait_for_selector("#content table", timeout=12000)
        pg.wait_for_timeout(1200)

        print("=" * 74)
        print("test_layout_allocation — 勾選分配表版面通則（真瀏覽器量）")
        print("=" * 74)

        m = pg.evaluate(MEASURE_JS)
        print(f"  ▸ 表格數={m['nTables']}　.col-num 格數={m['nCells']}　"
              f"body溢出={m['bodyOverflow']}px　表溢出數={m['tableOverflowCount']}")
        rec("前提：≥3 個資料表且含 .col-num 欄（否則斷言無標的）",
            m['nTables'] >= 3 and m['nCells'] >= 3, f"表={m['nTables']} col-num格={m['nCells']}")

        # ── ① 等寬 ──
        sp = spread(m['widths']); uniq = sorted(set(m['widths']))
        rec("① 全頁 .col-num 寬度 ±0 全等（跨多表同欄）", sp is not None and sp < 0.5,
            f"最大-最小={sp}px　寬度集合={uniq[:6]}")
        OBS0 = [('①', sp is not None and sp < 0.5, sp),     # 紅向框架:被測觀測值 = 頁面實量的寬度差 / 溢出量
                ('②', m['tableOverflowCount'] == 0 and m['bodyOverflow'] <= 1, (m['tableOverflowCount'], m['bodyOverflow']))]
        rec("① 全等於設計值 64px（LAYOUT_RULES §二 窄數值）",
            bool(m['widths']) and abs(m['widths'][0] - 64) < 0.5, f"實得={m['widths'][0] if m['widths'] else None}px")

        # ── ② 免橫捲 ──
        rec("② 資料表無橫向溢出（scrollWidth==clientWidth）且 body 不橫捲",
            m['tableOverflowCount'] == 0 and m['bodyOverflow'] <= 1,
            f"表溢出數={m['tableOverflowCount']} body溢出={m['bodyOverflow']}px")

        # ── ③ 縮放不變形 ──
        zoom_ok = True; zd = []
        for z in (0.8, 1.0, 1.5):
            pg.evaluate(f"document.body.style.zoom = '{z}'"); pg.wait_for_timeout(250)
            mz = pg.evaluate(MEASURE_JS); spz = spread(mz['widths'])
            zoom_ok = zoom_ok and (spz is not None and spz < 0.6)
            zd.append(f"{int(z*100)}%→{mz['widths'][0] if mz['widths'] else None}px(spread {spz})")
            if z == 1.5:
                OBS0.append(('③@150%', spz is not None and spz < 0.6, spz))
        pg.evaluate("document.body.style.zoom = '1'")
        rec("③ 80/100/150% 縮放下同類欄仍全等（等比、同級 ±0）", zoom_ok, "　".join(zd))

        # ── ★紅向①：移除定寬 → 不等寬 ──
        sid1 = pg.evaluate("""() => { const s=document.createElement('style'); s.id='rp1';
            s.textContent='.col-num{width:auto !important;min-width:0 !important;max-width:none !important}';
            document.head.appendChild(s); return true; }""")
        pg.wait_for_timeout(300)
        mech1 = None if pg.evaluate("() => !!document.getElementById('rp1')") else '破壞沒下成功:#rp1 樣式沒掛上'
        spr1 = spread(pg.evaluate(MEASURE_JS)['widths'])
        v = RF.judge('紅向① 移除 .col-num 定寬', '①', RF.observations(OBS0), [('①', spr1 is not None and spr1 < 0.5, spr1)], mech1)
        VERDICTS.append(v); print('  ' + v.line())
        rec("★紅向①：移除 .col-num 定寬 → 不再全等（證①非恆綠）",
            spr1 is not None and spr1 >= 0.5, f"移除定寬後 spread={spr1}px（>0 即不等寬）")

        # ── ★紅向③：150% 縮放下移除定寬 → 同級也不等寬（證③非恆綠）──
        pg.evaluate("document.body.style.zoom = '1.5'"); pg.wait_for_timeout(300)
        spr3 = spread(pg.evaluate(MEASURE_JS)['widths'])
        v = RF.judge('紅向③ 150% 縮放＋移除定寬', '③@150%', RF.observations(OBS0), [('③@150%', spr3 is not None and spr3 < 0.6, spr3)], mech1)
        VERDICTS.append(v); print('  ' + v.line())
        rec("★紅向③：150% 縮放＋移除定寬 → 同級不再全等（證③非恆綠）",
            spr3 is not None and spr3 >= 0.5, f"150%下移除定寬 spread={spr3}px")
        pg.evaluate("document.body.style.zoom = '1'")
        pg.evaluate("() => { const s=document.getElementById('rp1'); if(s) s.remove(); }")
        pg.wait_for_timeout(250)

        # ── ★紅向②：解除祖先裁切(.zone-section overflow:hidden) 並把 col-num 撐到 800px
        #    → 欄寬總和遠超容器且不再被裁切 → 溢出傳到 body → 免橫捲偵測器 body 溢出 >0（證抓得到真溢出）。
        #    ★口徑：本頁 ② 天然成立部分靠 `.zone-section{overflow:hidden}`；紅向須先解除它，
        #      否則撐寬只是被裁切、偵測器（正確地）測不到 → 那不是「偵測器壞」，是「沒有真溢出」。──
        pg.evaluate("""() => { const s=document.createElement('style'); s.id='rp2';
            s.textContent='.zone-section{overflow:visible !important}'
                        + '.col-num{width:800px !important;min-width:800px !important;max-width:800px !important}';
            document.head.appendChild(s); }""")
        pg.wait_for_timeout(300)
        mech2 = None if pg.evaluate("() => !!document.getElementById('rp2')") else '破壞沒下成功:#rp2 樣式沒掛上'
        mo = pg.evaluate(MEASURE_JS)
        v = RF.judge('紅向② 解裁切＋col-num 撐 800px', '②', RF.observations(OBS0),
                     [('②', mo['tableOverflowCount'] == 0 and mo['bodyOverflow'] <= 1, (mo['tableOverflowCount'], mo['bodyOverflow']))], mech2)
        VERDICTS.append(v); print('  ' + v.line())
        rec("★紅向②：解裁切＋col-num 撐 800px → body 真的橫向溢出（證免橫捲偵測器抓得到真溢出）",
            mo['tableOverflowCount'] > 0 or mo['bodyOverflow'] > 1,
            f"撐寬後 表溢出數={mo['tableOverflowCount']} body溢出={mo['bodyOverflow']}px")
        pg.evaluate("() => { const s=document.getElementById('rp2'); if(s) s.remove(); }")
        pg.wait_for_timeout(250)

        # ── A4-a：逐格語意對位（checkbox 後第一欄＝文字、其餘 col-num 皆數字/—）──
        sem = pg.evaluate(SEMANTIC_JS)
        if sem and sem.get('cells'):
            cells = sem['cells']
            after_chk = cells[1:]  # 去掉第一個 checkbox td
            text_first = after_chk and ('col-text' in after_chk[0]['cls'])
            nums_ok = all(('col-num' not in c['cls']) or c['isNumOrDash'] for c in after_chk)
            rec("A4-a 欄位語意對位：checkbox 後首欄＝.col-text 文字、其餘 .col-num 皆數字/—",
                bool(text_first) and nums_ok,
                f"首欄cls={after_chk[0]['cls'] if after_chk else None}；"
                f"col-num 非數字者={[c['txt'] for c in after_chk if 'col-num' in c['cls'] and not c['isNumOrDash']][:3]}")
        else:
            rec("A4-a 欄位語意對位：抽得到 part-row", False, "抽不到 part-row")

        # ── A4-b：改版前後 #content 可見文字逐字相同（換成 main 版對照）──
        content_new = content_text(pg)
        new_bytes = open(HTML, 'rb').read()
        swapped = False
        try:
            old_html = subprocess.check_output(['git', 'show', 'main:allocation.html'], cwd=ROOT)
            open(HTML, 'wb').write(old_html); swapped = True
            pg.goto(f"{BASE}/allocation", wait_until="domcontentloaded")
            pg.wait_for_selector("#content table", timeout=12000); pg.wait_for_timeout(1200)
            content_old = content_text(pg)
        finally:
            if swapped:
                open(HTML, 'wb').write(new_bytes)  # 硬還原本批版本
        rec("A4-b 改版前後 #content 可見文字逐字相同（class 映射對內容零影響、欄位未錯位）",
            content_new == content_old,
            f"new={len(content_new)}字 old={len(content_old)}字 相同={content_new==content_old}")

        rec("頁面渲染零 pageerror", len(errs) == 0, f"errs={errs[:2]}")
        ctx.close(); b.close()

    reds = [n for n, ok in R if not ok]
    print("")
    print("=" * 74)
    for n in reds:
        print("  [RED] " + n)
    print(f"{len(R) - len(reds)} 綠 / {len(reds)} 紅")
    print('紅向框架:' + RF.summary(VERDICTS))
    print("=" * 74)
    return 0 if (not reds and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
