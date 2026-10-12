# -*- coding: utf-8 -*-
"""真機更新鍵驗收(規格 20261009更新流程驗收與逾時 條 14、16;更新對使用者友善 條 15):
在【真的 5140】用真的瀏覽器、真的那顆「更新」鈕按一次,並留下證據:
  更新前後健康頁、更新前後逐表筆數、經過秒數、結果檔,以及【另一個開著的畫面】在倒數 / 更新中 / 完成後的樣子與截圖。
  兩個畫面:A = 主管按鈕的畫面;B = 另一個同事開著的畫面(editor),只看不動。
用法:python tools\\real_5140_update.py --out <證據資料夾> [--base http://127.0.0.1:5140] [--user manager]
(更新來源要先指到驗收暫存資料夾;本檔不改任何設定)"""
import sys, os, re, json, time, argparse, sqlite3, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument('--base', default='http://127.0.0.1:5140')
ap.add_argument('--user', default='manager')
ap.add_argument('--db', default=r'D:\smartpn-station\station.db')
ap.add_argument('--out', required=True)
a = ap.parse_args()
from _live_guard import guard      # 按「更新」鈕會寫入:活的 5140 一律拒跑(要在 5140 做真機驗收只能唯讀,見交付三關)
guard(a.base, a.db, writes=True)
os.makedirs(a.out, exist_ok=True)
EV = {'timeline': []}


def health():
    try:
        with urllib.request.urlopen(a.base + '/api/health', timeout=5) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        return {'down': type(e).__name__}


def counts():
    c = sqlite3.connect(a.db, timeout=30)
    try:
        return {t: c.execute('select count(*) from "%s"' % t).fetchone()[0]
                for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall()}
    finally:
        c.close()


def login(pg, who):
    pg.goto(a.base + '/login')
    pg.locator('#username').fill(who)
    pg.locator('#password').fill('sim2026')
    pg.keyboard.press('Enter')
    pg.wait_for_url(re.compile(r'/(app|ie-list|change-password|$)'), timeout=20000)


def main():
    EV['health_before'] = health()
    EV['counts_before'] = counts()
    print('更新前健康頁:', EV['health_before'])
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctxA = br.new_context(viewport={'width': 1500, 'height': 900})
        ctxB = br.new_context(viewport={'width': 1300, 'height': 800})
        A = ctxA.new_page(); B = ctxB.new_page()
        errsA = []; A.on('pageerror', lambda e: errsA.append(str(e)))
        login(A, a.user); A.goto(a.base + '/ie-list'); A.wait_for_selector('#btn-update', timeout=30000)
        login(B, 'editor'); B.goto(a.base + '/ie-list'); B.wait_for_timeout(2500)
        EV['B_started_at_before'] = health().get('started_at')
        st = A.evaluate("(async()=>{const r=await fetch('/api/update/status');return await r.json();})()")
        EV['status_before'] = {k: st.get(k) for k in ('current', 'available', 'reachable', 'running', 'field_lock')}
        print('按鈕前 status:', EV['status_before'])
        assert st.get('available'), '沒有可更新的包(更新來源沒指對?)'
        A.screenshot(path=os.path.join(a.out, '01_按之前_A.png'))
        t0 = time.time()
        A.locator('#btn-update').click()
        A.wait_for_selector('#atlas-dlg-ok', timeout=10000)
        A.screenshot(path=os.path.join(a.out, '02_確認視窗_A.png'))
        A.locator('#atlas-dlg-ok').click()
        shots = set()
        last = None
        while time.time() - t0 < 900:
            time.sleep(1.5)
            el = round(time.time() - t0, 1)
            h = health()
            row = {'t': el, 'health_started': h.get('started_at'), 'down': h.get('down')}
            try:
                row['A_btn'] = A.evaluate("((document.getElementById('btn-update')||{}).textContent||'')+'|'+document.title")
            except Exception:
                row['A_btn'] = None
            try:
                row['B_bar'] = B.evaluate("(document.querySelector('div[style*=\"2147483000\"]')||{}).textContent||''")[:60]
                row['B_overlay'] = B.evaluate("(document.querySelector('div[style*=\"2147483001\"]')||{}).textContent||''")[:60]
            except Exception:
                row['B_bar'] = row['B_overlay'] = None
            key = (row.get('B_bar') or '')[:6] + '|' + (row.get('B_overlay') or '')[:6]
            if row.get('B_bar') and 'bar' not in shots:
                B.screenshot(path=os.path.join(a.out, '03_倒數中_B(別人開著的畫面).png')); shots.add('bar')
            if row.get('B_overlay') and 'ov' not in shots:
                B.screenshot(path=os.path.join(a.out, '04_更新中_B(別人開著的畫面).png')); shots.add('ov')
            if json.dumps(row, ensure_ascii=False) != last:
                EV['timeline'].append(row); last = json.dumps(row, ensure_ascii=False)
            res = None
            try:
                res = json.load(open(r'D:\smartpn-mp-model-wt\flask_backend\data\update_result.json', encoding='utf-8'))
            except Exception:
                pass
            if res and not res.get('running') and res.get('ts', 0) > t0 - 5:
                EV['result'] = res
                break
        EV['elapsed_s'] = round(time.time() - t0, 1)
        time.sleep(6)                                   # 讓 B 自己恢復(不去動它)
        EV['B_url_after'] = B.url
        EV['B_started_at_after'] = health().get('started_at')
        try:
            EV['B_logged_in_after'] = B.evaluate("fetch('/api/me').then(r=>r.status)")
        except Exception as e:
            EV['B_logged_in_after'] = str(e)[:80]
        EV['B_overlay_gone'] = not B.evaluate("!!document.querySelector('div[style*=\"2147483001\"]')")
        B.screenshot(path=os.path.join(a.out, '05_更新後_B自己恢復.png'))
        A.wait_for_timeout(3000)
        try:
            A.screenshot(path=os.path.join(a.out, '06_更新後_A.png'))
            EV['A_msg'] = A.evaluate("(document.getElementById('msg')||{}).textContent||''")
        except Exception as e:
            EV['A_msg'] = str(e)[:80]
        EV['A_pageerrors'] = errsA[:5]
        br.close()
    EV['health_after'] = health()
    EV['counts_after'] = counts()
    ig = {'activity_log', 'system_log', 'sessions', 'login_attempts'}
    EV['counts_diff'] = {t: (EV['counts_before'].get(t), n) for t, n in EV['counts_after'].items()
                         if t not in ig and EV['counts_before'].get(t) != n}
    json.dump(EV, open(os.path.join(a.out, 'evidence.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    r = EV.get('result') or {}
    print('結果:ok=%s code=%s batch=%s 經過 %s 秒' % (r.get('ok'), r.get('code'), r.get('batch'), EV['elapsed_s']))
    print('逐步耗時:', r.get('durations'))
    print('更新後健康頁:', EV['health_after'])
    print('筆數差異(略過 log 類):', EV['counts_diff'])
    print('B 畫面:啟動時間 %s → %s;遮罩已消失=%s;/api/me=%s;網址=%s' % (EV['B_started_at_before'], EV['B_started_at_after'], EV['B_overlay_gone'], EV['B_logged_in_after'], EV['B_url_after']))
    ok = bool(r.get('ok')) and EV['health_after'].get('batch') == r.get('batch') and not EV['counts_diff'] and EV['B_overlay_gone']
    print('=== 真機驗收:', '過' if ok else '沒過')
    sys.exit(0 if ok else 1)


main()
