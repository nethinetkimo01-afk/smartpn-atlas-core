#!/usr/bin/env python3
"""
Task O-1 迴歸：同 (model_name, eolr) 兄弟 header 的 ART 必須出現在「移除 ART」選單、真的刪得掉，
且「移除最後一個 ART」必須先經 manager 確認關卡（不靜默刪整個鞋型的 IE 資料）。

背景：list_ie_records 以 ROW_NUMBER() PARTITION BY (model_name, eolr) 把兄弟 header 收斂成一筆。
      ART 若只查 rn=1 那顆 header，兄弟 header 上的 ART 在列表/選單都看不到 → 使用者永遠刪不掉。
      （前端群組聯集只解 EOLR 60↔120 跨組，解不了同 EOLR 兄弟——不同的洞。）

前置：
  - 隔離測試 DB（schema-only，不含任何真實生產資料）：
        mkdir flask_backend/data/test_isolated
        ATLAS_DB=<該路徑> python -c "import database; database.init_db()"
        並建一個 admin 帳號（本測試用 jim / admin123）
  - 隔離 SERVER: python flask_backend/serve_test_isolated.py → http://127.0.0.1:5099
  - 本測試自帶 seed / teardown，不依賴既有 fixture 資料，不碰正式庫 / ME129。

跑法： python test_o1_same_eolr_siblings.py
"""
import os
import sqlite3
import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:5099"
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                  "flask_backend", "data", "test_isolated", "atlas_test.db")
MODEL = "ZZ_O1_SIBLING_TEST"
EOLR = 120
# 三顆同 (model, eolr) 兄弟 header，ART 分掛；rn=1（代表 header）只會是最後建的那顆。
# ART 名稱刻意避開真實料號形狀（2碼英文+4碼數字），以免撞 data_leak_gate。
SEED = [("ZZO1-A", "2026-01-01T00:00:00"),
        ("ZZO1-B", "2026-01-02T00:00:00"),
        ("ZZO1-WIN", "2026-01-03T00:00:00")]
ALL_ARTS = {a for a, _ in SEED}
IE_ROWS_ON_A = 3          # 掛在兄弟 header ZZO1-A 底下的假 IE 工序筆數
ACCEPT = [False]          # 確認關卡：情境①取消 → 情境②確定

results = []


def rec(msg, ok):
    results.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'} — {msg}", flush=True)


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def teardown():
    c = conn()
    for r in c.execute("SELECT id FROM ob_header WHERE model_name=?", (MODEL,)).fetchall():
        h = r["id"]
        for t in ("ob_articles", "ob_epph", "ob_rows", "ie_process", "ie_stage"):
            c.execute(f"DELETE FROM {t} WHERE header_id=?", (h,))
        c.execute("DELETE FROM ob_header WHERE id=?", (h,))
    c.commit()
    c.close()


def seed():
    teardown()
    c = conn()
    hids = {}
    for art, created in SEED:
        hid = c.execute(
            "INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) VALUES (?,?,?,?,?)",
            (MODEL, EOLR, 1, created, created)).lastrowid
        c.execute("INSERT INTO ob_articles (header_id, art) VALUES (?,?)", (hid, art))
        hids[art] = hid
    # 給兄弟 header ZZO1-A 幾筆 IE 工序 → 確認關卡要能數出正確筆數
    for i in range(IE_ROWS_ON_A):
        c.execute("INSERT INTO ie_process (header_id, art, segment, zone, seq, process_name) "
                  "VALUES (?,?,?,?,?,?)",
                  (hids["ZZO1-A"], "ZZO1-A", "cutting", "裁斷機", i + 1, f"假工序{i+1}"))
    c.commit()
    c.close()
    return hids


def main():
    if not os.path.isfile(DB):
        print(f"ERROR: isolated DB not found: {DB}")
        return 1
    hids = seed()
    print(f"seed: {hids}  (代表 header = {hids['ZZO1-WIN']}; ZZO1-A 底下有 {IE_ROWS_ON_A} 筆 IE 工序)")

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        seen = []

        def on_dialog(d):
            seen.append(d.message)
            # 「連同 IE 資料一起刪除」＝確認關卡：情境①按取消，情境②按確定。
            # 其餘（「確認移除 ART：…？」）一律確定，才走得到關卡。
            if "一起刪除" in d.message and not ACCEPT[0]:
                d.dismiss()
            else:
                d.accept()

        pg.on("dialog", on_dialog)
        pg.goto(f"{BASE}/login", wait_until="domcontentloaded")
        pg.fill("#username", "jim")
        pg.fill("#password", "admin123")
        pg.click("button[type=submit], button")
        pg.wait_for_timeout(1200)
        pg.goto(f"{BASE}/ie", wait_until="domcontentloaded")
        pg.wait_for_selector(".arts-cell", timeout=15000)

        row = pg.locator("tr").filter(has=pg.locator(".model-cell", has_text=MODEL)).first
        chips = set(row.locator(".art-chip").evaluate_all("e=>e.map(x=>x.textContent.trim())"))
        rec(f"列表 chips 顯示整組兄弟 ART 聯集（得 {sorted(chips)}）", chips == ALL_ARTS)

        row.locator("button.btn-dot-menu").first.click()
        pg.wait_for_timeout(400)
        pg.locator(".row-menu:visible div", has_text="移除 ART").first.click()
        pg.wait_for_timeout(700)
        menu = set(pg.locator("#artRemoveModal .art-pick-btn").evaluate_all(
            "e=>e.map(x=>x.getAttribute('data-art'))"))
        rec(f"移除選單列出同 EOLR 兄弟 header 的 ART（得 {sorted(menu)}）", menu == ALL_ARTS)

        # 點掉掛在「非代表 header」上的 ART（ZZO1-A 是該 header 上最後一個 ART
        # → 必須先跳確認關卡，且提示要帶出真實 IE 筆數）
        victim, vh = "ZZO1-A", hids["ZZO1-A"]

        # ── 情境①：manager 在「連同 IE 資料一起刪除」關卡按取消 → 什麼都不能被刪 ──
        seen.clear()
        pg.locator(f'#artRemoveModal .art-pick-btn[data-art="{victim}"]').click()
        pg.wait_for_timeout(2500)
        deny_msg = next((m for m in seen if "一起刪除" in m), "")
        rec(f"移除最後一個 ART 有 manager 確認關卡，提示帶出真實筆數 {IE_ROWS_ON_A}（得：{deny_msg!r}）",
            f"（{IE_ROWS_ON_A} 筆）" in deny_msg)

        c = conn()
        still = c.execute("SELECT COUNT(*) FROM ob_articles WHERE header_id=?", (vh,)).fetchone()[0]
        still_ie = c.execute("SELECT COUNT(*) FROM ie_process WHERE header_id=?", (vh,)).fetchone()[0]
        c.close()
        rec(f"manager 按取消 → 完全不動手（ART 仍在={still == 1}, IE 仍在={still_ie} 筆）",
            still == 1 and still_ie == IE_ROWS_ON_A)

        # ── 情境②：manager 確認 → 才真的執行 ──
        ACCEPT[0] = True
        seen.clear()
        pg.goto(f"{BASE}/ie", wait_until="domcontentloaded")
        pg.wait_for_selector(".arts-cell", timeout=15000)
        row = pg.locator("tr").filter(has=pg.locator(".model-cell", has_text=MODEL)).first
        row.locator("button.btn-dot-menu").first.click()
        pg.wait_for_timeout(400)
        pg.locator(".row-menu:visible div", has_text="移除 ART").first.click()
        pg.wait_for_timeout(700)
        pg.locator(f'#artRemoveModal .art-pick-btn[data-art="{victim}"]').click()
        pg.wait_for_timeout(2500)
        b.close()

    c = conn()
    left = {r["art"] for r in c.execute(
        "SELECT a.art FROM ob_articles a JOIN ob_header h ON h.id=a.header_id "
        "WHERE h.model_name=?", (MODEL,)).fetchall()}
    hdr_gone = c.execute("SELECT COUNT(*) FROM ob_header WHERE id=?", (vh,)).fetchone()[0] == 0
    orphan = c.execute("SELECT COUNT(*) FROM ie_process WHERE header_id=?", (vh,)).fetchone()[0]
    c.close()
    rec(f"確認後真的刪到兄弟 header({vh})（剩 {sorted(left)}）", left == ALL_ARTS - {victim})
    rec(f"該兄弟 header({vh}) 清空後級聯刪除、IE 資料不留孤兒（殘留 {orphan} 筆）",
        hdr_gone and orphan == 0)

    teardown()
    print(f"\n  合計 {sum(results)} PASS / {len(results) - sum(results)} FAIL / {len(results)} 項")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
