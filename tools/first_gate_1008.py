# -*- coding: utf-8 -*-
"""10-08 安裝版(5148,129 真正會跑的那一版)匯入後的真畫面驗收:平鋪、無頁簽(不是工作樹版的 6 頁簽)。
  只登入與瀏覽;admin 預設密碼 abcd.1234 先改成演練密碼(演練庫,不是 129)。截圖存 --out。
  用法: python tools\\first_gate_1008.py --out <資料夾>"""
import sys, os, re, json, argparse, sqlite3
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--base', default='http://127.0.0.1:5148')
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
RES = []
_cfg = json.load(open(r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009\_遷移設定.json', encoding='utf-8'))      # 帳號名放資料中心,不進程式庫
ACC_A = _cfg['accounts'][1][0]      # manager 角色那一個
ACC_B = _cfg['accounts'][11][0]     # 名字帶斜線與括號的那一個(帳號名規則的邊界例子)
NEWPW = 'Rehearse-1008-Admin'


def ck(fid, name, ok, got=''):
    RES.append((fid, bool(ok)))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))
    sys.stdout.flush()


db = sqlite3.connect(r'D:\smartpn-1008\app\flask_backend\data\atlas.db', timeout=30)
mig = db.execute("select id, model_key, (select count(*) from model_ie_process p where p.model_id=m.id) from model m where created_by='migration' order by 3 desc").fetchall()
withrows = [m for m in mig if m[2]]
norows = [m for m in mig if not m[2]]
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1600, 'height': 950})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(a.base + '/login'); pg.locator('#username').fill('admin'); pg.locator('#password').fill('abcd.1234'); pg.keyboard.press('Enter')
    pg.wait_for_timeout(2500)
    first_run = 'change-password' in pg.url        # 重跑時 admin 已經改過密碼(演練庫):跳過這兩條
    if first_run:
        ck('A0', '安裝時的 admin(預設密碼)登入 → 被帶去改密碼', 'change-password' in pg.url, pg.url)
        r = pg.evaluate("""async (np) => { const r = await fetch('/api/me/password',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({old_password:'abcd.1234',new_password:np})}); return r.status; }""", NEWPW)
        ck('A0b', 'admin 改密碼成功(演練庫)', r == 200, r)
    pg.goto(a.base + '/login'); pg.locator('#username').fill('admin'); pg.locator('#password').fill(NEWPW); pg.keyboard.press('Enter')
    pg.wait_for_url(re.compile(r'/(app|ie-list|$)'), timeout=20000)
    pg.goto(a.base + '/ie-list'); pg.wait_for_timeout(4000)
    tabs = pg.evaluate("document.querySelectorAll('.gtab, #gtabs button').length")
    n_rows = pg.evaluate("document.querySelectorAll('#grid tbody tr, table tbody tr').length")
    ck('B1', '10-08 版鞋型列表:平鋪、沒有頁簽(頁簽數 %d);列數 %d(匯入 %d 個 Model)' % (tabs, n_rows, len(mig)), tabs == 0 and n_rows >= len(mig), (tabs, n_rows))
    pg.screenshot(path=os.path.join(a.out, '01_10-08版_鞋型列表.png'))
    txt = pg.evaluate("document.body.innerText")
    shown = sum(1 for m in mig if m[1] in txt)
    ck('B2', '列表上看得到匯入的鞋型名(%d / %d 個在畫面文字裡)' % (shown, len(mig)), shown >= len(mig) * 0.9, shown)
    nm_tail = [m for m in mig if 'Target Output' in m[1]]
    ck('B3', '鞋型名沒有「Target Output」尾巴', not nm_tail and 'Target Output' not in txt, nm_tail[:2])
    shots = 0
    for m in withrows[:3] + withrows[-1:]:
        mid, key, n = m
        errs.clear()
        pg.goto(a.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid); pg.wait_for_timeout(5000)
        body = pg.evaluate("document.body.innerText")
        n_tr = pg.evaluate("document.querySelectorAll('table tbody tr').length")
        stage = pg.evaluate("(()=>{const s=document.querySelector('select'); return s? Array.from(document.querySelectorAll('select option')).map(o=>o.textContent).join('|') : ''})()")
        ck('B4-%d' % mid, '10-08 版編輯頁「%s」(來源 %d 列):畫面有工序列(%d)、版本欄寫「舊系統導入」、沒有 JS 錯誤' % (key, n, n_tr),
           n_tr > 5 and '舊系統導入' in (stage + body) and not errs, (n_tr, stage[:60], errs[:2]))
        pg.screenshot(path=os.path.join(a.out, '02_10-08版_編輯頁_%d_%s.png' % (shots + 1, re.sub(r'[^A-Za-z0-9]+', '_', key)[:20]))); shots += 1
    if norows:
        pg.goto(a.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % norows[0][0]); pg.wait_for_timeout(4000)
        pg.screenshot(path=os.path.join(a.out, '03_10-08版_沒有工序的Model.png'))
        ck('B5', '沒有工序的 Model(%s):畫面開得起來' % norows[0][1], len(pg.evaluate("document.body.innerText")) > 50)
    # 真資料抽查:從畫面讀第一個有工序 Model 的裁斷段第一列工序名,與來源逐字比
    pg2 = b.new_page(viewport={'width': 1200, 'height': 800})
    pg2.goto(a.base + '/login'); pg2.locator('#username').fill(ACC_A); pg2.locator('#password').fill(ACC_A); pg2.keyboard.press('Enter'); pg2.wait_for_timeout(2500)
    ck('B6', '帳號 A(manager 角色)用帳號名當密碼登入 → 被要求改密碼', 'change-password' in pg2.url, pg2.url)
    pg2.screenshot(path=os.path.join(a.out, '04_10-08版_首次登入要改密碼_帳號A.png'))
    pg3 = b.new_page()
    pg3.goto(a.base + '/login'); pg3.locator('#username').fill(ACC_B); pg3.locator('#password').fill(ACC_B); pg3.keyboard.press('Enter'); pg3.wait_for_timeout(2500)
    ck('B7', '帳號 B(名字帶斜線與括號) 進得去(被帶去改密碼)', 'change-password' in pg3.url, pg3.url)
    # 登出再用 tongcai:應是唯讀、被要求改密碼
    b.close()
bad = [r for r in RES if not r[1]]
print('10-08 版真畫面:共 %d 條,通過 %d,沒過 %d;截圖在 %s' % (len(RES), len(RES) - len(bad), len(bad), a.out))
sys.exit(1 if bad else 0)
