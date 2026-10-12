# -*- coding: utf-8 -*-
"""匯入後逐欄在真畫面上看(夜間工單 1-4「自己在 10-08 版界面上逐欄看過」):
  部件欄是部件(不是材料)、材料欄是材料、ATOM/EMMA 的部件欄有值、季度有值、所用工具/機器名稱有值、Model 欄現況(據實印出,不判對錯)、導入版標示。
  只登入與瀏覽。--which 1008 = 10-08 版(5148,平鋪界面);--which worktree = 工作樹版(5140,頁簽界面)。截圖存 --out。"""
import sys, os, re, json, sqlite3, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser()
ap.add_argument('--which', required=True, choices=('1008', 'worktree'))
ap.add_argument('--out', required=True)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
if a.which == '1008':
    base, dbp, creds = 'http://127.0.0.1:5148', r'D:\smartpn-1008\app\flask_backend\data\atlas.db', [('admin', 'Rehearse-1008-Admin'), ('admin', 'abcd.1234')]
else:
    base, dbp, creds = 'http://127.0.0.1:5140', r'D:\smartpn-station\station.db', [('manager', 'sim2026')]
    from _live_guard import guard      # 純瀏覽的真機驗收:必須明確設 LIVE_READONLY_ACCEPTANCE=1 才放行
    guard(base, writes=False)
RES = []


def ck(fid, name, ok, got=''):
    RES.append((fid, bool(ok)))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))
    sys.stdout.flush()


c = sqlite3.connect(dbp, timeout=30)
atom = c.execute("select model_id from model_ie_process where updated_by='舊系統導入' and segment='cutting' and zone='ATOM' group by model_id order by count(*) desc limit 1").fetchone()[0]
emma = c.execute("select model_id from model_ie_process where updated_by='舊系統導入' and segment='cutting' and zone='EMMA' group by model_id order by count(*) desc limit 1").fetchone()[0]
asm = c.execute("select model_id from model_ie_process where updated_by='舊系統導入' and segment='assembly' and machine_type is not null group by model_id order by count(*) desc limit 1").fetchone()
asm = asm[0] if asm else None
JS_TABLES = r"""
() => Array.from(document.querySelectorAll('table.zt')).map(t => {
  const ths = Array.from(t.querySelectorAll('thead tr:last-child th')).map(th => th.innerText.replace(/\s+/g,' ').trim());
  const rows = Array.from(t.querySelectorAll('tbody tr')).filter(r => r.children.length > 3).map(r => Array.from(r.children).map(td => { const is = Array.from(td.querySelectorAll('input, select, textarea')); return (is.length ? is.map(i => i.value).join('|') : td.innerText).replace(/\s+/g,' ').trim(); }));
  let title = ''; let el = t.previousElementSibling; for (let k = 0; k < 4 && el; k++) { if (el.innerText && el.innerText.length < 200) { title = el.innerText.replace(/\s+/g,' ').trim().slice(0, 30); break; } el = el.previousElementSibling; }
  return {title, ths, rows};
})
"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1800, 'height': 1000})
    ok_login = False
    for u, pw in creds:
        pg.goto(base + '/login'); pg.locator('#username').fill(u); pg.locator('#password').fill(pw); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)
        if 'login' not in pg.url and 'change' not in pg.url:
            ok_login = True; break
    ck('L0', '登入 %s' % base, ok_login, pg.url)
    # ① 裁斷:ATOM / EMMA 部件欄有值;裁斷機部件欄 ≠ 材料欄
    for nm, mid in (('ATOM', atom), ('EMMA', emma)):
        pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid); pg.wait_for_timeout(5500)
        tabs = pg.evaluate(JS_TABLES)
        # 機器型四區(ATOM/EMMA/Laser/YINGHUI)欄名相同:找有「部件」且有「機器速度」的表,逐列看部件欄有沒有值;對照庫裡這個 Model 這四區的列數
        mt = [t_ for t_ in tabs if '部件' in t_['ths'] and '機器速度' in t_['ths']]
        n_db = c.execute("select count(*) from model_ie_process where model_id=? and segment='cutting' and zone in ('ATOM','EMMA','Laser','YINGHUI')", (mid,)).fetchone()[0]
        tot = real = 0
        ex = ''
        for t_ in mt:
            ip = t_['ths'].index('部件')
            for r in t_['rows']:
                if len(r) > ip and r[ip] != '' :
                    v = r[ip]
                    if v.startswith('部件') and len(v) <= 3:
                        continue                              # 常駐空白新增列的 placeholder
                    tot += 1
                    real += 1
                    ex = ex or v[:30]
        ck('P-%s' % nm, '機器型分區(含 %s)部件欄有值:庫裡此鞋型這四區 %d 列;畫面讀到有部件名稱 %d 列(例:%s)' % (nm, n_db, real, ex), n_db > 0 and real == n_db, (n_db, real))
        pg.screenshot(path=os.path.join(a.out, '%s_裁斷_%s區.png' % (a.which, nm)))
    pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % atom); pg.wait_for_timeout(5500)
    tabs = pg.evaluate(JS_TABLES)
    t = next((t_ for t_ in tabs if '部件' in t_['ths'] and '材料' in t_['ths']), None)
    if t:
        ip, im = t['ths'].index('部件'), t['ths'].index('材料')
        pairs = [(r[ip], r[im]) for r in t['rows'] if len(r) > max(ip, im) and r[ip] and not r[ip].startswith('部件')]
        same = [x for x in pairs if x[0] == x[1]]
        ck('P-機', '裁斷機:部件欄≠材料欄(%d 列有部件;兩欄相同的 %d 列;例 部件=「%s」材料=「%s」)' % (len(pairs), len(same), (pairs[:1] or [('', '')])[0][0][:24], (pairs[:1] or [('', '')])[0][1][:24]), pairs and len(same) <= len(pairs) * 0.05, pairs[:3])
    else:
        ck('P-機', '裁斷機表找得到(含部件、材料兩欄)', False, [t_['ths'][:5] for t_ in tabs][:3])
    # ② 成型:所用工具/機器名稱有值
    if asm:
        pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=assembly' % asm); pg.wait_for_timeout(5500)
        tabs = pg.evaluate(JS_TABLES)
        n_has = n_all = 0
        for t_ in tabs:
            for i_, h in enumerate(t_['ths']):
                if h.startswith('所用工具'):
                    for r in t_['rows']:
                        if len(r) > i_:
                            n_all += 1; n_has += 1 if (r[i_] and 'Stitching' not in r[i_][:0]) else 0
        vals = [r[i_] for t_ in tabs for i_, h in enumerate(t_['ths']) if h.startswith('所用工具') for r in t_['rows'] if len(r) > i_]
        ck('M-成型', '成型「所用工具/機器名稱」欄(舊系統「設備種類」):畫面讀得到值(取樣:%s)' % ([v for v in vals if v][:4]), any(v and v != '所用工具/機器名稱' for v in vals), vals[:6])
        pg.screenshot(path=os.path.join(a.out, '%s_成型_機器名稱.png' % a.which))
    # ③ 列表:季度 / Model / 鞋名
    pg.goto(base + ('/ie' if a.which == '1008' else '/ie-list')); pg.wait_for_timeout(5000)
    txt = pg.evaluate("document.body.innerText")
    seasons = set(re.findall(r'\b(?:FW|SS|AW|SP|SU)\s?\d{2}\b', txt))
    ck('S-季度', '列表畫面上看得到季度值:%s' % sorted(seasons)[:8], len(seasons) >= 1, txt[:200].replace('\n', ' '))
    pg.screenshot(path=os.path.join(a.out, '%s_列表_季度_Model.png' % a.which))
    # Model 欄現況(據實,不判對錯):比對 DB 的 model_key 與鞋名
    n_same = c.execute("select count(*) from model where created_by='migration' and model_key=display_name").fetchone()[0]
    n_all = c.execute("select count(*) from model where created_by='migration'").fetchone()[0]
    print('· Model 欄現況(★據實):%d 個遷移建立的 Model 中,%d 個的 Model 值 = 鞋名(夜間工單要求「沒值留空、不得用鞋名代替」;結構 model_key NOT NULL UNIQUE 不允許空 ⇒ 未改,列規格缺)' % (n_all, n_same))
    b.close()
bad = [r for r in RES if not r[1]]
print('真畫面逐欄:共 %d 條,通過 %d,沒過 %d;截圖在 %s' % (len(RES), len(RES) - len(bad), len(bad), a.out))
sys.exit(1 if bad else 0)
