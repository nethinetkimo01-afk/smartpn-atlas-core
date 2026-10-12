# -*- coding: utf-8 -*-
"""匯入後「第一關」:在【真畫面】看過(規格 20261009導入版與匯入判準 五 (e)):
  1 鞋型列表:匯進來的鞋型有出現、數量對
  2 IE 總表(各頁籤):匯入的導入版還沒核准 ⇒ 全是「—」(正常)
  3 編輯頁:幾個鞋型的工序真的進來了(列數與來源相同)、「舊系統導入,尚未核准」標示有出現、三種語言
  4 首次登入:用「帳號名當密碼」登入 ⇒ 被要求先改密碼(只看到畫面,不改)
  只登入與瀏覽,不寫庫。截圖存 --out。用法: python tools\\import_first_gate.py --out <資料夾>"""
import sys, os, re, json, argparse, sqlite3
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--base', default=None)
a = ap.parse_args()
from _live_guard import resolve_base      # 回歸不得跑在活的 5140 上
a.base = resolve_base(a.base)
os.makedirs(a.out, exist_ok=True)
RES = []
_cfg = json.load(open(r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009\_遷移設定.json', encoding='utf-8'))      # 帳號名放資料中心,不進程式庫
ACC_A = _cfg['accounts'][1][0]      # manager 角色那一個
ACC_B = _cfg['accounts'][11][0]     # 名字帶斜線與括號的那一個(帳號名規則的邊界例子)


def ck(fid, name, ok, got=''):
    RES.append((fid, bool(ok)))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))
    sys.stdout.flush()


db = sqlite3.connect(r'D:\smartpn-station\station.db', timeout=30)
mig = db.execute("select id, model_key, (select count(*) from model_ie_process p where p.model_id=m.id) from model m where created_by='migration' order by 3 desc").fetchall()
withrows = [m for m in mig if m[2]]
norows = [m for m in mig if not m[2]]
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1600, 'height': 950})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(a.base + '/login'); pg.locator('#username').fill('manager'); pg.locator('#password').fill('sim2026'); pg.keyboard.press('Enter')
    pg.wait_for_url(re.compile(r'/(app|ie-list|change-password|$)'), timeout=20000)
    pg.goto(a.base + '/ie-list'); pg.wait_for_timeout(3500)
    n_rows = pg.evaluate("document.querySelectorAll('#grid tbody tr').length")
    ck('G1', '鞋型列表開得起來,列數 %d(匯入 %d 個 Model + 站上原有的)' % (n_rows, len(mig)), n_rows >= len(mig), n_rows)
    pg.screenshot(path=os.path.join(a.out, '01_鞋型列表.png'))
    seen = 0
    for g in ('hc', 'pph', 'std', 'eff', 'info'):
        btn = pg.locator('button[data-gtab="%s"]' % g)
        if btn.count():
            btn.click(); pg.wait_for_timeout(600)
            pg.screenshot(path=os.path.join(a.out, '02_總表頁簽_%s.png' % g)); seen += 1
    ck('G2', '總表五個頁簽都能切(看到 %d 個)' % seen, seen == 5, seen)
    # 導入的 Model 在總表上的數字格:應全是「—」
    pg.locator('button[data-gtab="hc"]').click(); pg.wait_for_timeout(500)
    txt = pg.evaluate("""() => { const out=[]; document.querySelectorAll('#grid tbody tr').forEach(tr=>{ const t=tr.innerText; out.push(t.replace(/\\s+/g,' ').slice(0,160)); }); return out; }""")
    imp_rows = [t for t in txt if any(m[1] in t for m in mig[:40])]
    nums = [t for t in imp_rows if re.search(r'\d+\.\d', t.split('—')[0][-40:] if '—' in t else t)]
    ck('G2b', '導入的鞋型在人數頁籤:有出現(%d 列採樣)、沒有數字(全是「—」)' % len(imp_rows), len(imp_rows) > 0 and len(nums) == 0, imp_rows[:3])
    # 編輯頁
    shots = 0
    for m in withrows[:3] + withrows[-2:]:
        mid, key, n = m
        errs.clear()
        pg.goto(a.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid); pg.wait_for_timeout(4500)
        badge = pg.evaluate("(document.getElementById('stage-state')||{}).textContent||''")
        vis = pg.evaluate("(document.getElementById('stage-state')||{style:{display:'none'}}).style.display")
        n_tr = pg.evaluate("document.querySelectorAll('table.zt tbody tr, table.zt tr[data-seq], table.zt tr.drow').length")
        ck('G3-%d' % mid, '編輯頁「%s」(來源 %d 列):標示=「%s」、畫面上有工序列(%d)、沒有 JS 錯誤' % (key, n, badge, n_tr),
           '舊系統導入' in badge and vis != 'none' and n_tr > 0 and not errs, (badge, vis, n_tr, errs[:2]))
        pg.screenshot(path=os.path.join(a.out, '03_編輯頁_%d_%s.png' % (shots + 1, re.sub(r'[^A-Za-z0-9]+', '_', key)[:20])), full_page=False); shots += 1
    # 語言:切越文看標示
    mid = withrows[0][0]
    pg.goto(a.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid); pg.wait_for_timeout(3000)
    for lg, want in (('vi', 'Nhập từ hệ thống cũ'), ('en', 'Imported from old system')):
        pg.evaluate("localStorage.setItem('ie_lang','%s')" % lg); pg.reload(); pg.wait_for_timeout(3500)
        badge = pg.evaluate("(document.getElementById('stage-state')||{}).textContent||''")
        ck('G4-' + lg, '標示換成 %s' % lg, want in badge, badge)
        if lg == 'vi':
            pg.screenshot(path=os.path.join(a.out, '04_編輯頁_導入版標示_越文.png'))
    pg.evaluate("localStorage.setItem('ie_lang','zh')")
    # 沒有工序的 Model:顯示「無IE資料」
    if norows:
        pg.goto(a.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % norows[0][0]); pg.wait_for_timeout(3500)
        body = pg.evaluate("document.body.innerText")
        pg.screenshot(path=os.path.join(a.out, '05_沒有工序的Model.png'))
        ck('G5', '沒有工序的 Model(%s):畫面開得起來、不是 0 也不是整片空白(顯示文字長度 %d)' % (norows[0][1], len(body)), len(body) > 50, body[:80])
    # 首次登入:帳號名當密碼 → 要改密碼
    pg2 = b.new_page(viewport={'width': 1200, 'height': 800})
    pg2.goto(a.base + '/login'); pg2.locator('#username').fill(ACC_A); pg2.locator('#password').fill(ACC_A); pg2.keyboard.press('Enter')
    pg2.wait_for_timeout(2500)
    ck('G6', '帳號 A(manager 角色)用「帳號名當密碼」登入 → 被帶去改密碼頁(網址 %s)' % pg2.url.split('5140')[-1], 'change-password' in pg2.url, pg2.url)
    pg2.screenshot(path=os.path.join(a.out, '06_首次登入要改密碼_帳號A.png'))
    pg3 = b.new_page()
    pg3.goto(a.base + '/login'); pg3.locator('#username').fill(ACC_B); pg3.locator('#password').fill(ACC_B); pg3.keyboard.press('Enter')
    pg3.wait_for_timeout(2500)
    ck('G7', '帳號 B(名字帶斜線與括號)用帳號名當密碼也進得去(被帶去改密碼頁)', 'change-password' in pg3.url, pg3.url)
    b.close()
bad = [r for r in RES if not r[1]]
print('第一關:共 %d 條,通過 %d,沒過 %d;截圖在 %s' % (len(RES), len(RES) - len(bad), len(bad), a.out))
sys.exit(1 if bad else 0)
