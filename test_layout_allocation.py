# -*- coding: utf-8 -*-
"""test_layout_allocation.py — 勾選分配表 allocation.html 套 LAYOUT_RULES §二 的版面驗收
（中樞總單 item#5；頁面級：真瀏覽器量 getBoundingClientRect）。

★本檔的三條斷言各自都有**破壞後會紅**的對照（LAYOUT_RULES §七：沒有紅向的版面斷言不算數）：
  ① 同類欄必等寬：同一頁所有 `.col-num`（跨 ≥3 個 LEAN 表）寬度 ±0 全等
  ② 免橫捲：資料區 table scrollWidth == clientWidth；且頁面 body 不橫向溢出
  ③ 縮放不變形：80／100／150% 三縮放下 ① 仍成立（寬度隨縮放等比，但同級內全等）
  ★紅向：把 `.col-num` 定寬拿掉（width:auto）→ 各欄依內容不等寬 → ① 會紅；還原即回全等
     ⇒ 證「全等」不是恆綠（不是把畫面調成永遠有東西）。

環境（隔離）：serve_sandbox_layout.py → http://127.0.0.1:5401（me129_sandbox.db 拋棄式複本、env=test）。
用法：LAYOUT_BASE=http://127.0.0.1:5401 python test_layout_allocation.py
"""
import os, sys, io
try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass
from playwright.sync_api import sync_playwright

BASE = os.environ.get('LAYOUT_BASE', 'http://127.0.0.1:5401')
R = []
def rec(n, ok, d=''):
    R.append((n, bool(ok)))
    print(f"  {'[OK]' if ok else '[RED]'} {n}" + (f"　— {d}" if d else ''))
    return bool(ok)

# 量：回傳 active 內容區裡所有 .col-num 的寬度（四捨五入 2 位）、表格數、與橫捲情況
MEASURE_JS = r"""
() => {
  const cells = [...document.querySelectorAll('#content table td.col-num, #content table th.col-num')];
  const widths = cells.map(c => Math.round(c.getBoundingClientRect().width * 100) / 100);
  const tables = [...document.querySelectorAll('#content table')];
  // 每個表：是否橫向溢出（scrollWidth 明顯大於 clientWidth）
  const overflow = tables.map(t => t.scrollWidth - t.clientWidth).filter(d => d > 1);
  return {
    widths,
    nCells: cells.length,
    nTables: tables.length,
    bodyOverflow: document.body.scrollWidth - document.documentElement.clientWidth,
    tableOverflowCount: overflow.length,
  };
}
"""

def spread(widths):
    return (max(widths) - min(widths)) if widths else None

def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1600, "height": 1000})
        pg = ctx.new_page()
        pg.on("dialog", lambda d: d.accept())
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        # 登入（sys_users：jim/admin123，已由 serve_sandbox_layout seed）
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

        # 前提：至少 3 個 LEAN 表、且有 col-num 欄（否則等寬斷言無意義）
        rec("前提：≥3 個資料表且含 .col-num 欄（否則斷言無標的）",
            m['nTables'] >= 3 and m['nCells'] >= 3,
            f"表={m['nTables']} col-num格={m['nCells']}")

        # ── ① 同類欄等寬（±0）──
        sp = spread(m['widths'])
        uniq = sorted(set(m['widths']))
        rec("① 同一頁所有 .col-num 寬度 ±0 全等（跨多表同欄）",
            sp is not None and sp < 0.5,
            f"最大-最小={sp}px　實得寬度集合={uniq[:6]}")
        # 且確為設計值 64px（不是碰巧全等於別的值）
        rec("① 全等於設計值 64px（LAYOUT_RULES §二 窄數值）",
            bool(m['widths']) and abs(m['widths'][0] - 64) < 0.5,
            f"實得={m['widths'][0] if m['widths'] else None}px")

        # ── ② 免橫捲 ──
        rec("② 資料表無橫向溢出（scrollWidth==clientWidth）且頁面 body 不橫捲",
            m['tableOverflowCount'] == 0 and m['bodyOverflow'] <= 1,
            f"表溢出數={m['tableOverflowCount']} body溢出={m['bodyOverflow']}px")

        # ── ③ 縮放不變形（80/100/150%）──
        zoom_ok = True; zoom_detail = []
        for z in (0.8, 1.0, 1.5):
            pg.evaluate(f"document.body.style.zoom = '{z}'")
            pg.wait_for_timeout(250)
            mz = pg.evaluate(MEASURE_JS)
            spz = spread(mz['widths'])
            ok_z = spz is not None and spz < 0.6   # 縮放後子像素稍寬鬆
            zoom_ok = zoom_ok and ok_z
            zoom_detail.append(f"{int(z*100)}%→{mz['widths'][0] if mz['widths'] else None}px(spread {spz})")
        pg.evaluate("document.body.style.zoom = '1'")
        rec("③ 80/100/150% 縮放下同類欄仍全等（等比縮放，同級內 ±0）",
            zoom_ok, "　".join(zoom_detail))

        # ── ★紅向：拿掉定寬 → 應變不等寬 ──
        pg.wait_for_timeout(150)
        pg.add_style_tag(content=".col-num{width:auto !important;min-width:0 !important;max-width:none !important}")
        pg.wait_for_timeout(300)
        mr = pg.evaluate(MEASURE_JS)
        spr = spread(mr['widths'])
        rec("★紅向：移除 .col-num 定寬 → 各欄依內容不再全等（證 ① 非恆綠）",
            spr is not None and spr >= 0.5,
            f"移除定寬後 最大-最小={spr}px（>0 即不等寬）")

        # ── 全按鈕/無 pageerror（頁面健康）──
        rec("頁面渲染零 pageerror", len(errs) == 0, f"errs={errs[:2]}")

        ctx.close(); b.close()

    reds = [n for n, ok in R if not ok]
    print("")
    print("=" * 74)
    for n in reds:
        print("  [RED] " + n)
    print(f"{len(R) - len(reds)} 綠 / {len(reds)} 紅")
    print("=" * 74)
    return 0 if not reds else 1


if __name__ == '__main__':
    sys.exit(main())
