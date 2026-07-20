# -*- coding: utf-8 -*-
"""更新鍵真點擊驗收（R6：真點擊、不搜字串；D-46：全按鈕真點）。

補 test_update_single_channel.py 的 T6 靜態契約之不足：靜態只證 doUpdate 函式體導向 /selfcheck，
但**證不了按鈕真的綁著 doUpdate、真點會導航**（稽核 A1/A3 指名的失效情境：按鈕解綁→體不變仍綠）。
本檔用真瀏覽器：載入三頁 → 定位更新鍵 → **真點** → 斷言瀏覽器實際 URL 落到 /selfcheck。

前置：隔離 server（起在 ATLAS_PORT=5788、jim/admin123），未碰 port 5000/正式庫/真 129。
用法：先起隔離 server，再 python test_update_button_click.py
"""
import os, sys
try: sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception: pass
from playwright.sync_api import sync_playwright

BASE = os.environ.get('CLICK_BASE', 'http://127.0.0.1:5788')
PAGES = [('ie_interface', '/ie'), ('ds03_ob_interface', '/'), ('ie_cell_detail', '/ie/1/detail')]

RESULTS = []
def record(t, ok, d=""):
    RESULTS.append((t, ok)); print(f"\n{'[PASS]' if ok else '[FAIL]'} — {t}")
    for ln in str(d).splitlines():
        if ln.strip(): print("     " + ln)

def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        ctx = br.new_context(viewport={'width': 1400, 'height': 900})
        pg = ctx.new_page()
        # 登入
        pg.goto(f"{BASE}/login", wait_until="domcontentloaded")
        pg.fill("#username", "jim"); pg.fill("#password", "admin123")
        pg.click("#btnLogin"); pg.wait_for_timeout(1000)

        def load_click(url, do_click=True, sabotage=False):
            pg.goto(f"{BASE}{url}", wait_until="domcontentloaded")
            pg.wait_for_selector("#btn-update", state="visible", timeout=8000)
            if sabotage:
                pg.evaluate("window.doUpdate = function(){};")  # 解綁行為→noop
            if do_click:
                pg.click("#btn-update")
                pg.wait_for_timeout(800)
            return pg.url

        # ── 三頁真點擊 → 斷言落到 /selfcheck ─────────────────────────────────────
        for name, url in PAGES:
            try:
                landed = load_click(url)
                ok = landed.rstrip('/').endswith('/selfcheck')
                record(f"真點擊 {name}（{url}）更新鍵 → 瀏覽器落到 /selfcheck", ok, f"實得 URL={landed}")
            except Exception as e:
                record(f"真點擊 {name}（{url}）更新鍵 → 瀏覽器落到 /selfcheck", False, f"例外：{e}")

        # ── 紅向：把 doUpdate 換成 noop（模擬按鈕解綁/失聯）→ 點擊不該落到 /selfcheck ──
        try:
            landed = load_click(PAGES[0][1], do_click=True, sabotage=True)
            red_ok = not landed.rstrip('/').endswith('/selfcheck')
            record("紅向：doUpdate 解綁為 noop → 真點後 URL **不**落 /selfcheck（證此測真在測導航、非永遠綠）",
                   red_ok, f"解綁後點擊實得 URL={landed}（仍在原頁=紅向成立）")
        except Exception as e:
            record("紅向：doUpdate 解綁為 noop → 真點後 URL 不落 /selfcheck", False, f"例外：{e}")

        br.close()
    p = sum(1 for _, ok in RESULTS if ok); t = len(RESULTS)
    print("\n" + "=" * 60)
    print(f"更新鍵真點擊驗收：{p}/{t} " + ("GREEN 全綠" if p == t else "RED 有紅"))
    print("=" * 60)
    return 0 if p == t else 1

if __name__ == '__main__':
    sys.exit(main())
