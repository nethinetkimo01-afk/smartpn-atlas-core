# -*- coding: utf-8 -*-
"""品包分區驗收(規格書修正單_20261012_裁斷新增品包分區與MP加總定義 條 2、條 4、條 5;C-1409)。
隔離庫 + 隔離 serve.py + 真瀏覽器、被指派的 editor 身分。輸出帶時間戳不覆寫。
  1 裁斷頁籤出現「品包」,位置在其它直工之後、為裁斷最後一區(v2,Jim 11:33;後端順序 + 畫面 DOM 順序都驗)
  2 三欄:序號 / 流程 / 實際人數,沒有第四欄
  3 流程與實際人數可輸入並存得進去;序號自動編號
  4 填值後:實際人數合計增加該值;標時合計、理論人數合計不變
  5 越文:欄名 STT / Công đoạn / Số người thực tế;分區名仍是「品包」
  6 分區總數 23 → 24(四段合計);只加在裁斷頁籤(針車/成型/STF 沒有)
  8 空的品包分區不讓任何合計變成 0 或錯誤
  另:IE_spec_Jim.xlsx / IE規格書_Jim版.xlsx 的 sha256 前後相同(不得修改 xlsx)
  (7 編製表裁斷段人力變動量 = 品包實際人數加總:見 tools/verify_pinbao_m2.py)
"""
import hashlib
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _outname import stamped  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FB = os.path.join(ROOT, 'flask_backend')
OUT = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '品包分區_20261012')
XLSX = os.environ.get('ATLAS_IE_SPEC_XLSX', r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx')
WORK = os.path.join(tempfile.gettempdir(), 'pinbao_%d.db' % os.getpid())
PW = 'uitest2026'
EOLR = 120
RES = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def main():
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    x0 = sha(XLSX)
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    for s_ in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s_)
        except OSError:
            pass
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    c = sqlite3.connect(WORK); ed_id = c.execute("select id from sys_users where username='ed'").fetchone()[0]; c.close()
    mid = db.create_model('PB1', 'PB1', 'mgr')['model_id']
    db.add_art_to_model(mid, 'PB1-ART', eolr=EOLR, user='mgr')
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + '/api/health', timeout=2); break
            except Exception:
                time.sleep(0.5)

        def login(u):
            rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': u, 'password': PW}).encode())
            with urllib.request.urlopen(rq) as f:
                return (f.getheader('Set-Cookie') or '').split(';')[0]

        def call(path, ck_, method='GET', body=None):
            rq = urllib.request.Request(base + path, method=method, data=_j.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json', 'Cookie': ck_})
            try:
                with urllib.request.urlopen(rq) as f:
                    return _j.loads(f.read().decode())
            except urllib.error.HTTPError as e:
                return {'ok': False, 'http': e.code, 'raw': e.read().decode()[:200]}
        mg = login('mgr'); call('/api/model/%d/assign' % mid, mg, 'POST', {'user_id': ed_id}); ed = login('ed')
        call('/api/model/%d/ie_row' % mid, ed, 'PUT', {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1, 'part_name': 'D1', 'layers_per_cut': 4, 'qty_per_pair': 12, 'cut_per_hour': 300, 'interlock_cut': 1, 'allowance_pct': 10, 'actual_operators': 2})
        call('/api/model/%d/ie_row' % mid, ed, 'PUT', {'eolr': EOLR, 'segment': 'cutting', 'zone': '其它直工', 'seq': 1, 'process_name': '水蜘蛛', 'actual_operators': 2})

        def sheet(seg='cutting'):
            return call('/api/model/%d/ie?eolr=%d&segment=%s' % (mid, EOLR, seg), ed)
        sh0 = sheet()
        order0 = [z['zone'] for z in sh0['zones']]
        i = order0.index('品包') if '品包' in order0 else -1
        ck('1a 後端分區順序:…轉印 → 其它直工 → 品包(最後一區)', i > 0 and order0[i - 1] == '其它直工' and i == len(order0) - 1, order0)
        zp = next((z for z in sh0['zones'] if z['zone'] == '品包'), {})
        ck('2a 品包欄位(後端):序號/流程/實際人數 三欄,沒有標時/理論人數/寬放率/機器欄', list(zp.get('cols') or []) in (['seq', 'process_name', 'actual_operators'], ['process_name', 'actual_operators']), zp.get('cols'))
        tot = 0
        for seg in ('cutting', 'stitching', 'assembly', 'stf'):
            tot += len(sheet(seg)['zones'])
        ck('6a 分區總數 = 24(四段合計;裁斷 10 + 針車 5 + 成型 4 + STF 5)', tot == 24 and len(order0) == 10, (tot, len(order0)))
        ck('6b 品包只在裁斷頁籤(針車/成型/STF 沒有)', all('品包' not in [z['zone'] for z in sheet(sg)['zones']] for sg in ('stitching', 'assembly', 'stf')))
        ck('8a 空的品包分區:各合計不是 0/錯誤(標時、理論有值;實際人數有值)', all(v is not None and v == v for v in (sh0.get('seg_ie_sec'), sh0.get('seg_theory'))) and (sh0.get('seg_actual') or 0) > 0 and not zp.get('rows'), {k: sh0.get(k) for k in ('seg_ie_sec', 'seg_theory', 'seg_actual')})
        b_sec, b_th, b_ac = sh0.get('seg_ie_sec'), sh0.get('seg_theory'), sh0.get('seg_actual')
        d0 = db.get_model_mp_derived(mid, EOLR)      # 7 編製表取數口徑(Model 層 MP 衍生):填品包之前
        z_empty = [z for z in sh0['zones'] if z['zone'] == '品包']
        ck('8b 空品包:分區標時/理論/實際 不得是 NaN 或錯誤,且不改變段合計', bool(z_empty) and all((z_empty[0].get(k) in (None, 0, 0.0)) for k in ('zone_ie_sec', 'zone_theory')), {k: z_empty[0].get(k) for k in ('zone_ie_sec', 'zone_theory', 'zone_actual')} if z_empty else None)

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1600, 'height': 1100}).new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (mid, EOLR), wait_until='networkidle'); pg.wait_for_timeout(1400)
            dom_order = pg.eval_on_selector_all('table.zt', 'els=>els.map(e=>e.getAttribute("data-zone"))')
            j = dom_order.index('品包') if '品包' in dom_order else -1
            ck('1b 畫面 DOM:品包在其它直工之後、為最後一區', j > 0 and dom_order[j - 1] == '其它直工' and j == len(dom_order) - 1, dom_order)
            T = 'table.zt[data-zone="品包"] '
            hdr = pg.eval_on_selector_all(T + 'thead tr:last-child th', "els=>els.map(e=>e.textContent.replace(/\\s+/g,' ').trim())")
            ck('2b 畫面欄名:序號 / 流程 / 實際人數,共三欄(沒有第四欄)', hdr == ['序號', '流程', '實際人數'], hdr)
            pg.screenshot(path=stamped(os.path.join(OUT, '1_品包分區_空白.png')), full_page=True)
            th_txt = pg.locator('[data-zone-th="品包"]').first.inner_text().strip()
            ac_txt = pg.locator('[data-zone-ac="品包"]').first.inner_text().strip()
            sec_txt = pg.locator('[data-zone-sec="品包"]').first.inner_text().strip()
            ck('8c 空的品包:分區標題列的標時/理論人數/實際人數小計都顯示「—」,不是 0(⑨第 6 條;理論人數合計不含它)', (sec_txt, th_txt, ac_txt) == ('—', '—', '—'), (sec_txt, th_txt, ac_txt))
            th_o = pg.locator('[data-zone-th="其它直工"]').first.inner_text().strip()
            ck('8d 其它直工同理:理論人數小計顯示「—」(同形分區,規則一致)', th_o == '—', th_o)
            row = pg.locator(T + 'tbody tr[data-newrow="1"]').last
            ok_in = row.locator(':is(input,select).pn').count() == 1 and row.locator(':is(input,select).ac').count() == 1
            ck('3a 流程(pn)與實際人數(ac)各一個可輸入格;序號不是輸入格', ok_in and row.locator('input.seq').count() == 0)
            for cls, val in (('pn', '品包A'), ('ac', '3')):
                el = row.locator(':is(input,select).%s' % cls).first
                el.click(); el.press_sequentially(val, delay=15)
            pg.wait_for_timeout(300)
            row2 = pg.locator(T + 'tbody tr[data-newrow="1"]').last
            pg.locator('#btn-save').click(); pg.wait_for_timeout(1500)
            sh1 = sheet()
            zp1 = next(z for z in sh1['zones'] if z['zone'] == '品包')
            rows1 = zp1.get('rows') or []
            ck('3b 存進去:品包有 1 列、流程=品包A、實際人數=3、序號自動為 1', len(rows1) == 1 and rows1[0].get('process_name') == '品包A' and float(rows1[0].get('actual_operators') or 0) == 3 and rows1[0].get('seq') == 1, rows1[:1])
            ck('4a 實際人數合計增加該值(+3)', abs((sh1.get('seg_actual') or 0) - (b_ac or 0) - 3) < 1e-9, (b_ac, sh1.get('seg_actual')))
            d1 = db.get_model_mp_derived(mid, EOLR)
            ck('7 編製表取數口徑(get_model_mp_derived)裁斷段實際人數變動量 = 品包實際人數加總(+3);理論人數合計不變、Model 總 MP 同步 +3',
               abs((d1['actual']['cutting'] or 0) - (d0['actual']['cutting'] or 0) - 3) < 1e-9
               and (d1['theory']['cutting'] == d0['theory']['cutting'])
               and abs((d1.get('total_mp_actual') or 0) - (d0.get('total_mp_actual') or 0) - 3) < 1e-9, (d0['actual'], d1['actual'], d0['theory'], d1['theory']))
            ck('4b 標時合計與理論人數合計不變', abs(sh1['seg_ie_sec'] - b_sec) < 1e-9 and abs(sh1['seg_theory'] - b_th) < 1e-9, (b_sec, sh1['seg_ie_sec'], b_th, sh1['seg_theory']))
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1200)
            pg.screenshot(path=stamped(os.path.join(OUT, '2_品包分區_填值後.png')), full_page=True)
            ck('4c 填值後:品包標題列 實際人數小計 = 3.0、理論人數與標時小計仍是「—」', (pg.locator('[data-zone-ac="品包"]').first.inner_text().strip(), pg.locator('[data-zone-th="品包"]').first.inner_text().strip(), pg.locator('[data-zone-sec="品包"]').first.inner_text().strip()) == ('3.0', '—', '—'))
            pg.evaluate("()=>AtlasI18n.setLang('vi')"); pg.wait_for_timeout(600)
            hdr_vi = pg.eval_on_selector_all(T + 'thead tr:last-child th', "els=>els.map(e=>e.textContent.replace(/\\s+/g,' ').trim())")
            title = pg.locator('tr.zone-h[data-zone-h="品包"]').first.inner_text() if pg.locator('tr.zone-h[data-zone-h="品包"]').count() else ''
            ck('5a 越文欄名:STT / Công đoạn / Số người thực tế', hdr_vi == ['STT', 'Công đoạn', 'Số người thực tế'], hdr_vi)
            ck('5b 越文時分區名仍是「品包」(不翻)', '品包' in title, title[:60])
            pg.screenshot(path=stamped(os.path.join(OUT, '3_品包分區_越文.png')), full_page=True)
            ck('全程 0 個 JS 例外', not errs, errs[:2])
            br.close()
    finally:
        srv.terminate()
        for s_ in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s_)
            except OSError:
                pass
    ck('xlsx 未被修改:IE規格書_Jim版.xlsx sha256 前後相同(%s…)' % x0[:12], sha(XLSX) == x0)
    print('=' * 50)
    print('品包分區:共 %d 條,通過 %d,沒過 %d;截圖在 %s' % (len(RES), sum(RES), len(RES) - sum(RES), OUT))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
