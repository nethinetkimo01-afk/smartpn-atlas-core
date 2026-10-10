# -*- coding: utf-8 -*-
"""v3 條 2 補驗(臨時埠 + 5140 庫複本,editor 已指派;不碰 5140 的庫):
  F1 vi 有值的格 → 越文模式顯示 vi 值(8 月「越文各存各欄」保留)
  F2 vi 為空的格 → 越文模式顯示中文原值(輸入框的 value,不是 placeholder),沒有 (zh)/虛線框/灰字旗標
  F3 不回寫:在越文模式按存檔(沒改任何字)→ 庫裡 process_name_vi 一格都沒被寫、process_name 一格都沒變
  F4 在「顯示中文原值」的格子裡真的打字 → 存進 process_name_vi(中文欄不動);重載後越文模式顯示該越文值,中文模式仍是原中文
  F5 中文模式顯示不受影響
真畫面(Chromium)操作。"""
import os, sys, time, shutil, sqlite3, subprocess, urllib.request, socket, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
tmp = os.path.join(os.environ['TEMP'], '_vi_fb'); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
db = os.path.join(tmp, 'x.db')
s = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True); t = sqlite3.connect(db); s.backup(t); t.commit()
MID = 125
uid = t.execute("select id from sys_users where username='editor'").fetchone()[0]
for (h,) in t.execute("select distinct header_id from ob_articles where model_id=?", (MID,)).fetchall():
    t.execute("insert or ignore into ie_assignments(header_id,user_id) values(?,?)", (h, uid))
rows = t.execute("select id,seq,process_name,process_name_vi from model_ie_process where model_id=? and segment='stitching' and zone='針車主流' and eolr=0 order by seq limit 3", (MID,)).fetchall()
if not rows:
    rows = t.execute("select id,seq,process_name,process_name_vi from model_ie_process where model_id=? and segment='stitching' and zone='針車主流' order by seq limit 3", (MID,)).fetchall()
assert len(rows) >= 3, rows
r1, r2, r3 = rows[0], rows[1], rows[2]
t.execute("update model_ie_process set process_name_vi='VI_TEST_1' where id=?", (r1[0],))
t.execute("update model_ie_process set process_name_vi=NULL where id in (?,?)", (r2[0], r3[0]))
t.commit()
snap = lambda: {r[0]: (r[2], r[3]) for r in t.execute("select id,seq,process_name,process_name_vi from model_ie_process where model_id=?", (MID,)).fetchall()}
t.close()
sk = socket.socket(); sk.bind(('127.0.0.1', 0)); port = sk.getsockname()[1]; sk.close()
env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=os.path.join(ROOT, 'flask_backend'), env=env, stdout=open(os.path.join(tmp, 'svc.log'), 'ab'), stderr=subprocess.STDOUT, creationflags=0x08000000)
base = 'http://127.0.0.1:%d' % port
RES = []


def ck(name, ok, got=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + name + ('' if ok else '   ← ' + str(got)[:300]))
    sys.stdout.flush()


def db_snap():
    c = sqlite3.connect(db); c.row_factory = None
    try:
        return {r[0]: (r[2], r[3]) for r in c.execute("select id,seq,process_name,process_name_vi from model_ie_process where model_id=?", (MID,)).fetchall()}
    finally:
        c.close()


JS = """(want) => { const t = Array.from(document.querySelectorAll('.ztwrap > table.zt')).find(x => (x.querySelector('[data-zone-name]')||{}).innerText && x.getAttribute('data-zone') === '針車主流');
  const rows = Array.from(t.querySelectorAll('tbody tr[data-seq]')).slice(0, 3);
  return rows.map(tr => { const i = tr.querySelector('input.pnvi, input.pn, select.pnvi, select.pn'); return i ? {cls: i.className, value: i.value, ph: i.placeholder, fb: i.getAttribute('data-fb'), fbstyle: i.getAttribute('data-i18n-fb'), dis: i.disabled} : null; }); }"""
try:
    for _ in range(60):
        try:
            urllib.request.urlopen(base + '/api/health', timeout=3); break
        except Exception:
            time.sleep(1)
    before = db_snap()
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1900, 'height': 1000})
        pg.goto(base + '/login'); pg.locator('#username').fill('editor'); pg.locator('#password').fill('sim2026'); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)
        url = base + '/ie-edit?model_id=%d&eolr=120&segment=stitching' % MID
        pg.goto(url); pg.wait_for_timeout(5500)
        pg.evaluate("() => AtlasI18n.setLang('zh')"); pg.wait_for_timeout(800)
        z = pg.evaluate(JS, 0)
        ck('F5 中文模式:三列都顯示中文原名', all(x and x['value'] == r[2] for x, r in zip(z, (r1, r2, r3))), (z, [r[2] for r in (r1, r2, r3)]))
        pg.click('#lang-vi'); pg.wait_for_timeout(1500)
        v = pg.evaluate(JS, 0)
        ck('F1 vi 有值 → 越文模式顯示 vi 值(VI_TEST_1),且是越文欄(class pnvi)', v[0] and v[0]['value'] == 'VI_TEST_1' and 'pnvi' in v[0]['cls'] and not v[0]['fb'], v[0])
        ck('F2 vi 為空 → 顯示中文原值(input value),不空白', all(v[k] and v[k]['value'] == (r2, r3)[k - 1][2] and v[k]['value'] != '' for k in (1, 2)), v[1:])
        ck('F2 沒有任何標示:沒有 placeholder 殘留的 (zh)、沒有降級虛線框旗標 data-i18n-fb', all(v[k] and '(zh)' not in (v[k]['ph'] or '') and not v[k]['fbstyle'] for k in (1, 2)), v[1:])
        pg.screenshot(path=os.path.join(r'D:\smartpn-datacenter\DC\5_產出\更新事故\真畫面_欄名越文與裁斷機欄序_20261010', 'v3_越文退回原值_針車主流.png'))
        # F3 不回寫:不改任何字就存檔
        pg.click('#btn-save'); pg.wait_for_timeout(2500)
        after = db_snap()
        ck('F3 越文模式按存檔(沒改字):process_name 一格都沒變、process_name_vi 一格都沒被寫', all(after[k][0] == before[k][0] for k in before) and all((after[k][1] or '') == (before[k][1] or '') for k in before), [(k, before[k], after[k]) for k in before if after[k] != before[k]][:3])
        # F4 打字
        cell2 = pg.locator('table.zt[data-zone="針車主流"] tbody tr[data-seq="%d"] input.pnvi' % r2[1]).first
        cell2.click(); cell2.press('Control+a'); cell2.press_sequentially('NEWVI_2', delay=20)
        pg.click('#btn-save'); pg.wait_for_timeout(2500)
        after2 = db_snap()
        ck('F4 在顯示中文原值的格子裡打字 → 存進 process_name_vi(該列),中文名不動', after2[r2[0]][1] == 'NEWVI_2' and after2[r2[0]][0] == r2[2], after2[r2[0]])
        ck('F4 其它列(沒打字)的 process_name_vi 仍是原狀', (after2[r3[0]][1] or '') == '' and after2[r1[0]][1] == 'VI_TEST_1', (after2[r3[0]], after2[r1[0]]))
        pg.goto(url); pg.wait_for_timeout(5500)
        pg.evaluate("() => AtlasI18n.setLang('vi')"); pg.wait_for_timeout(1500)
        v2 = pg.evaluate(JS, 0)
        ck('F4 重載後越文模式:第 2 列顯示 NEWVI_2、第 3 列仍顯示中文原值', v2[1]['value'] == 'NEWVI_2' and v2[2]['value'] == r3[2], v2)
        pg.evaluate("() => AtlasI18n.setLang('zh')"); pg.wait_for_timeout(1500)
        z2 = pg.evaluate(JS, 0)
        ck('F5 切回中文:仍是原中文名', all(x and x['value'] == r[2] for x, r in zip(z2, (r1, r2, r3))), z2)
        b.close()
finally:
    subprocess.run(['taskkill', '/PID', str(p.pid), '/F'], capture_output=True, creationflags=0x08000000)
    shutil.rmtree(tmp, ignore_errors=True)
print('=' * 50)
print('v3 條 2 補驗:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
sys.exit(0 if all(RES) else 1)
