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
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
OBS_POS, OBS_RED = [], []   # (被測 id, ok, 瀏覽器實際落點路徑)

BASE = os.environ.get('CLICK_BASE', 'http://127.0.0.1:5788')
PAGES = [('ie_interface', '/ie'), ('ds03_ob_interface', '/'), ('ie_cell_detail', '/ie/1/detail')]

RESULTS = []
def record(t, ok, d=""):
    RESULTS.append((t, ok)); print(f"\n{'[PASS]' if ok else '[FAIL]'} — {t}")
    for ln in str(d).splitlines():
        if ln.strip(): print("     " + ln)

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE_FILES = ['ie_interface.html', 'ds03_ob_interface.html', 'ie_cell_detail.html']


def guard_still_exists():
    """被測保護(三頁的 #btn-update 元素綁 doUpdate)在產品碼裡還在不在。回 {頁: 有沒有 id="btn-update" 元素}。"""
    import re
    out = {}
    for f in PAGE_FILES:
        src = open(os.path.join(HERE, f), encoding='utf-8').read()
        out[f] = bool(re.search(r"""id\s*=\s*["']btn-update["']""", src))
    return out


def main():
    # ── 前提:被測保護還在嗎?(2026-10-17 修理隊 C)───────────────────────────────
    # 上一輪三頁都 wait_for_selector("#btn-update") 逾時 → 正向基準取不到 → 紅向無效。
    # 查根因:不是環境問題,是更新鈕元素已從三頁【整個刪除】(commit 5ea51ab「C-007 … 真移除更新鈕」),
    # 規格明文要求移除:00_HANDOFF/A包_驗收檢查表.md:57「6.3 更新鈕真移除|元素刪除 + git grep 0 + 四頁 0 可點」;
    # 00_HANDOFF/00_FOUNDATION_LOCK.md:942 登錄 5ea51ab 真移除更新鈕(D-55 追認)。三頁 JS 也寫明
    # 「A包已移除更新鈕（Jim 令）——元素不在就什麼都不做」。⇒ 本紅向要拿掉的保護(按鈕綁 doUpdate)已不在產品碼 → 作廢待裁。
    exists = guard_still_exists()
    if not any(exists.values()):
        print('[前提] 三頁 #btn-update 元素:%s' % exists)
        print('[作廢待裁] doUpdate 解綁為 noop(被測 click:ie_interface):被測保護(更新鈕元素)已從三頁刪除 —— '
              'commit 5ea51ab;規格 00_HANDOFF/A包_驗收檢查表.md:57(6.3 更新鈕真移除)、00_HANDOFF/00_FOUNDATION_LOCK.md:942')
        print('紅向框架:紅向 1 個:有效 0 / 無效 0 / 沒紅 0 / 作廢待裁 1(保護已不在,不計入)')
        return 3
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
                before = pg.evaluate("String(window.doUpdate)")
                pg.evaluate("window.doUpdate = function(){};")  # 解綁行為→noop
                after = pg.evaluate("String(window.doUpdate)")
                # 機制層:換完要確認 window.doUpdate 真的不是原物件了
                if after == before or 'function(){}' not in after.replace(' ', ''):
                    raise RF.RedInvalid('破壞沒下成功:window.doUpdate 換完仍是原函式')
            if do_click:
                pg.click("#btn-update")
                pg.wait_for_timeout(800)
            return pg.url

        # ── 三頁真點擊 → 斷言落到 /selfcheck ─────────────────────────────────────
        for name, url in PAGES:
            try:
                landed = load_click(url)
                ok = landed.rstrip('/').endswith('/selfcheck')
                if url == PAGES[0][1]:
                    OBS_POS.append(('click:' + name, ok, landed.replace(BASE, '')))
                record(f"真點擊 {name}（{url}）更新鍵 → 瀏覽器落到 /selfcheck", ok, f"實得 URL={landed}")
            except Exception as e:
                record(f"真點擊 {name}（{url}）更新鍵 → 瀏覽器落到 /selfcheck", False, f"例外：{e}")

        # ── 紅向：把 doUpdate 換成 noop（模擬按鈕解綁/失聯）→ 點擊不該落到 /selfcheck ──
        mech = None
        try:
            landed = load_click(PAGES[0][1], do_click=True, sabotage=True)
            OBS_RED.append(('click:' + PAGES[0][0], landed.rstrip('/').endswith('/selfcheck'), landed.replace(BASE, '')))
            red_ok = not landed.rstrip('/').endswith('/selfcheck')
            record("紅向：doUpdate 解綁為 noop → 真點後 URL **不**落 /selfcheck（證此測真在測導航、非永遠綠）",
                   red_ok, f"解綁後點擊實得 URL={landed}（仍在原頁=紅向成立）")
        except RF.RedInvalid as e:
            mech = str(e)
            record("紅向：doUpdate 解綁為 noop → 真點後 URL 不落 /selfcheck", False, f"機制層:{e}")
        except Exception as e:
            record("紅向：doUpdate 解綁為 noop → 真點後 URL 不落 /selfcheck", False, f"例外：{e}")
        v = RF.judge('doUpdate 解綁為 noop', 'click:' + PAGES[0][0], RF.observations(OBS_POS), OBS_RED, mech)
        VERDICTS.append(v); print('  ' + v.line())
        record('紅向框架判有效(doUpdate 解綁)', v.counted, v.why)

        br.close()
    p = sum(1 for _, ok in RESULTS if ok); t = len(RESULTS)
    print("\n" + "=" * 60)
    print(f"更新鍵真點擊驗收：{p}/{t} " + ("GREEN 全綠" if p == t else "RED 有紅"))
    print('紅向框架:' + RF.summary(VERDICTS))
    print("=" * 60)
    return 0 if p == t else 1

if __name__ == '__main__':
    sys.exit(main())
