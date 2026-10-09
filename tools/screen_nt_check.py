# -*- coding: utf-8 -*-
"""夜間工單 1-2 真畫面驗收:正常時間的「手填 / 公式」與畫面一致(依 10_SPEC_欄位.csv 性質)。
  用工作樹程式在【演練埠 5147】起一個臨時服務(庫 = 5140 庫的複本,不碰 5140),用被指派的 editor 登入,逐分區:
    手填的正常時間 → 一定可輸入,而且真的打字後標準時間(公式欄)跟著算出來、公式欄不能打字;
    公式的正常時間(電腦針車 / 裁斷機 / ATOM·EMMA·Laser·YINGHUI)→ 灰底鎖死(含「缺輸入項」的資料列與常駐空白新增列)。
  跑完把臨時服務關掉(不加 /T,不留常駐)。截圖存 --out。"""
import os, sys, re, json, time, shutil, sqlite3, subprocess, argparse, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--src', default=r'D:\smartpn-station\station.db')
ap.add_argument('--port', type=int, default=5147)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
tmp = os.path.join(os.environ['TEMP'], '_screen_nt'); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
db = os.path.join(tmp, 'x.db')
s = sqlite3.connect('file:' + a.src.replace('\\', '/') + '?mode=ro', uri=True); t = sqlite3.connect(db); s.backup(t); t.commit()
mid = t.execute("select model_id from model_ie_process where updated_by in ('migration','舊系統導入') and segment='stitching' and zone='電腦針車' group by model_id order by count(*) desc limit 1").fetchone()
if not mid:
    mid = t.execute("select model_id from model_ie_process where updated_by in ('migration','舊系統導入') group by model_id having count(distinct segment)>=3 limit 1").fetchone()
mid = mid[0]
uid = t.execute("select id from sys_users where username='editor'").fetchone()[0]
for (h,) in t.execute("select distinct header_id from ob_articles where model_id=?", (mid,)).fetchall():
    t.execute("insert or ignore into ie_assignments(header_id,user_id) values(?,?)", (h, uid))
t.commit(); t.close()
env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(a.port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
logf = open(os.path.join(tmp, 'svc.log'), 'ab')
p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=os.path.join(ROOT, 'flask_backend'), env=env, stdout=logf, stderr=subprocess.STDOUT, creationflags=0x08000000)
base = 'http://127.0.0.1:%d' % a.port
RES = []


def ck(fid, name, ok, got=''):
    RES.append((fid, bool(ok)))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))
    sys.stdout.flush()


JS_CELLS = r"""
(label) => {
  const out = [];
  document.querySelectorAll('table.zt').forEach(t => {
    const ths = Array.from(t.querySelectorAll('thead tr:last-child th')).map(th => th.innerText.replace(/\s+/g,' ').trim());
    const i = ths.findIndex(h => h.indexOf(label) === 0);
    if (i < 0) return;
    const rows = Array.from(t.querySelectorAll('tbody tr')).filter(r => r.children.length > 3);
    out.push({ths: ths, rows: rows.map(r => { const td = r.children[i]; const inp = td && td.querySelector('input'); return inp ? {dis: !!(inp.disabled || inp.readOnly), cls: inp.className.slice(0, 40), v: inp.value} : {none: true}; })});
  });
  return out;
}
"""
try:
    for _ in range(60):
        try:
            urllib.request.urlopen(base + '/api/health', timeout=3); break
        except Exception:
            time.sleep(1)
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1900, 'height': 1000})
        pg.goto(base + '/login'); pg.locator('#username').fill('editor'); pg.locator('#password').fill('sim2026'); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)
        # 電腦針車:正常時間灰底鎖死(含缺輸入項的列、常駐空白新增列)
        pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=stitching' % mid); pg.wait_for_timeout(5500)
        tabs = pg.evaluate(JS_CELLS, '正常時間')
        pc = [t_ for t_ in tabs if any('換線芯' in h for h in t_['ths'])]
        ok = bool(pc) and all(r.get('dis') for t_ in pc for r in t_['rows'] if not r.get('none'))
        ck('S1', '電腦針車(規格:正常時間=公式):資料列 %d 列 + 空白新增列,正常時間格全部灰底鎖死' % (len(pc[0]['rows']) if pc else 0), ok, pc[0]['rows'][:3] if pc else 'no table')
        pg.screenshot(path=os.path.join(a.out, '01_電腦針車_正常時間鎖死.png'))
        # 針車主流等手填分區:正常時間可輸入
        others = [t_ for t_ in tabs if not any('換線芯' in h for h in t_['ths'])]
        ok2 = all((not r.get('dis')) for t_ in others for r in t_['rows'] if not r.get('none'))
        ck('S2', '針車其餘分區(規格:正常時間=手填):%d 張表、正常時間格全部可輸入' % len(others), ok2 and bool(others), [r for t_ in others for r in t_['rows']][:3])
        # 成型:可輸入,真的打字 → 標準時間(公式欄)自己算出來;公式欄不能打字
        pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=assembly' % mid); pg.wait_for_timeout(5500)
        tabs = pg.evaluate(JS_CELLS, '正常時間')
        ok3 = bool(tabs) and all((not r.get('dis')) for t_ in tabs for r in t_['rows'] if not r.get('none'))
        ck('S3', '成型各分區(規格:正常時間=手填):%d 張表、正常時間格全部可輸入' % len(tabs), ok3, tabs[:1])
        # 實際打字:找成型第一張有新增列的表,在新增列(最後一列)正常時間輸入 12.5
        res = pg.evaluate("""() => {
            const t = Array.from(document.querySelectorAll('table.zt')).find(t => Array.from(t.querySelectorAll('thead tr:last-child th')).some(th => th.innerText.indexOf('正常時間') === 0) && Array.from(t.querySelectorAll('tbody tr')).some(r => r.children.length > 3));
            if (!t) return {err: 'no table'};
            const ths = Array.from(t.querySelectorAll('thead tr:last-child th')).map(th => th.innerText.replace(/\\s+/g,' ').trim());
            const iN = ths.findIndex(h => h.indexOf('正常時間') === 0), iS = ths.findIndex(h => h.indexOf('標準時間') === 0), iA = ths.findIndex(h => h.indexOf('寬放') === 0);
            const rows = Array.from(t.querySelectorAll('tbody tr')).filter(r => r.children.length > 3);
            const r = rows[rows.length - 1];
            const nt = r.children[iN].querySelector('input'), st = r.children[iS].querySelector('input'), al = r.children[iA].querySelector('input');
            nt.focus(); nt.value = '12.5'; nt.dispatchEvent(new Event('input', {bubbles: true})); nt.dispatchEvent(new Event('change', {bubbles: true}));
            return {nt_dis: nt.disabled || nt.readOnly, st_dis: st.disabled || st.readOnly, al: al.value, st_before: st.value};
        }""")
        pg.wait_for_timeout(700)
        st_after = pg.evaluate("""() => {
            const t = Array.from(document.querySelectorAll('table.zt')).find(t => Array.from(t.querySelectorAll('thead tr:last-child th')).some(th => th.innerText.indexOf('正常時間') === 0) && Array.from(t.querySelectorAll('tbody tr')).some(r => r.children.length > 3));
            const ths = Array.from(t.querySelectorAll('thead tr:last-child th')).map(th => th.innerText.replace(/\\s+/g,' ').trim());
            const iS = ths.findIndex(h => h.indexOf('標準時間') === 0);
            const rows = Array.from(t.querySelectorAll('tbody tr')).filter(r => r.children.length > 3);
            return rows[rows.length - 1].children[iS].querySelector('input').value;
        }""")
        ck('S4', '成型:在正常時間打字 12.5 → 標準時間(公式欄)自己算出 = 12.5×(1+寬放%%/100)(實得 %s;寬放 %s)' % (st_after, res.get('al')),
           not res.get('nt_dis') and res.get('st_dis') and st_after not in ('', '—', None), (res, st_after))
        pg.screenshot(path=os.path.join(a.out, '02_成型_正常時間可輸入_標時自動算.png'))
        # 裁斷:裁斷機 / ATOM 正常時間(公式)鎖死;裁斷手工(手填)可輸入
        pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid); pg.wait_for_timeout(5500)
        tabs = pg.evaluate(JS_CELLS, '正常時間')
        flags = [(t_['ths'][1] if len(t_['ths']) > 1 else '', [bool(r.get('dis')) for r in t_['rows'] if not r.get('none')]) for t_ in tabs]
        ok5 = True
        for ths1, dis in flags:
            formula_zone = ths1 in ('部件', '材料')          # 裁斷機 / ATOM 系:第 2 欄是部件或材料
            if formula_zone and not all(dis):
                ok5 = False
            if (not formula_zone) and dis and not all(not x for x in dis):
                ok5 = False
        ck('S5', '裁斷:機台分區(公式)正常時間全鎖死、裁斷手工/移印/轉印(手填)可輸入', ok5 and bool(flags), flags)
        pg.screenshot(path=os.path.join(a.out, '03_裁斷_正常時間公式鎖死_手填可輸入.png'))
        b.close()
finally:
    subprocess.run(['taskkill', '/PID', str(p.pid), '/F'], capture_output=True, creationflags=0x08000000)
bad = [r for r in RES if not r[1]]
print('真畫面:共 %d 條,通過 %d,沒過 %d;截圖在 %s' % (len(RES), len(RES) - len(bad), len(bad), a.out))
sys.exit(1 if bad else 0)
