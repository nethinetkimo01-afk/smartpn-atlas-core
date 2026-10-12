# -*- coding: utf-8 -*-
"""真登入 5140(常駐測試站)只讀截圖:五個頁簽各一張、60/120 兩列合併一張、沒有鎖定版的列一張。
★全程只讀:不點匯入、不存檔、不新增任何東西;5140 上不留任何測試資料。"""
import os, re, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
BASE = 'http://127.0.0.1:5140'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _live_guard import guard      # 純瀏覽的真機驗收:必須明確設 LIVE_READONLY_ACCEPTANCE=1 才放行
guard(BASE, writes=False)
OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\總表頁簽_自驗\5140真登入'
os.makedirs(OUT, exist_ok=True)
TABS = [('hc', '人數'), ('pph', 'PPH'), ('std', '標時'), ('eff', '效率對比'), ('info', '鞋型資訊')]
with sync_playwright() as p:
    br = p.chromium.launch()
    for who in ('manager', 'viewer'):
        pg = br.new_page(viewport={'width': 1500, 'height': 700})
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(BASE + '/login')
        pg.locator('#username').fill(who); pg.locator('#password').fill('sim2026'); pg.keyboard.press('Enter')
        pg.wait_for_url(re.compile(r'/(app|change-password)'), timeout=20000)
        pg.goto(BASE + '/app#ie')
        pg.wait_for_load_state('networkidle')
        pg.wait_for_timeout(2500)
        fr = [f for f in pg.frames if f.url.rstrip('/').endswith('/ie-list') or 'ie-list' in f.url or f.locator('#gtabs').count()][0] if pg.frames else None
        btns = pg.evaluate("document.querySelectorAll('iframe').length")
        target = None
        for f in pg.frames:
            try:
                if f.locator('#gtabs').count():
                    target = f
                    break
            except Exception:
                pass
        n_imp = target.evaluate("document.querySelectorAll('#btn-summary-import,#btn-summary-log').length")
        rows = target.evaluate("[...document.querySelectorAll('#grid tbody tr.mrow')].map(r=>r.dataset.key+'/'+r.dataset.art+'/EOLR'+r.dataset.eolr+' locked='+r.dataset.locked)")
        print(who, '匯入入口節點數 =', n_imp, '| 列:', rows, '| 頁面錯誤:', errs)
        if who == 'manager':
            for k, nm in TABS:
                target.locator('button.gtab[data-gtab=%s]' % k).click()
                pg.wait_for_timeout(300)
                pg.screenshot(path=os.path.join(OUT, '5140_manager_%s頁簽.png' % nm))
        else:
            pg.screenshot(path=os.path.join(OUT, '5140_viewer_人數頁簽_沒有匯入入口.png'))
        pg.close()
    br.close()
