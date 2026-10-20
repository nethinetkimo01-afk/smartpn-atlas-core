# -*- coding: utf-8 -*-
"""LC 成本表驗收(往來 009 第二節 驗收 1~10 + 兩道紅向;往來 010 第二節「不刪」紅向)。

★全部跑在沙盒:station.db 的複本 + 另一個埠;備份與共享備份都指到暫存夾(ATLAS_BACKUP_DIR / ATLAS_BACKUP_SHARE),
  不碰 5140、不碰真共享資料夾。紅向用暫存的程式碼複本打壞,不動工作樹。
資料:DC\\5_產出\\導入表_LC\\LC_SS27SP5_20260912.csv(往來 008 第一項,566 列)。
用法:python lc_acceptance.py [--out <結果.json>] [--screen-dir <截圖夾>]
"""
import argparse
import csv
import http.cookiejar
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
CSV = r'D:\smartpn-datacenter\DC\5_產出\導入表_LC\LC_SS27SP5_20260912.csv'
CASES_JSON = r'D:\smartpn-datacenter\DC\5_產出\導入表_LC\lc_acceptance_cases.json'   # 期望值(真料號)不進 repo
K = json.load(open(CASES_JSON, encoding='utf-8'))
STATION_DB = r'D:\smartpn-station\station.db'
PY = sys.executable
PW = 'lc-acc-2026'
# station.db 已無測試帳號(C-1468 刪、C-1481 不補)→ 只在沙盒複本裡建五個角色各一個,5140 本體不動
USERS = {'admin': ('lc_admin', 'admin'), 'manager': ('lc_manager', 'manager'), 'editor': ('lc_editor', 'data_entry'),
         'viewer': ('lc_viewer', 'read_only'), 'agent': ('lc_agent', 'agent')}
MK_USERS = r'''
import os, sys
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate, sqlite3
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()      # 與 station.py seed 同一套:起站前套 migration
for u, r in %(users)r:
    x = db.create_user(u, u, r, %(pw)r)
    assert x.get('ok'), x
print('USERS_OK')
'''
HEAD = ['Update Outsole Tooling', 'Article DESC', 'Model', 'Article ID', 'Total LC', 'Bottom', 'Treatment', 'CTB',
        'Cut', 'Stitching', 'Stockffiting', 'Assembly']
FIELD = ['tooling', 'art_desc', 'model', 'art', 'total_lc', 'bottom', 'treatment', 'ctb', 'cut', 'stitching', 'stockfitting', 'assembly']
NUM = set(FIELD[4:])
RESULTS = []


def rec(fid, ok, got, phase='正向'):
    RESULTS.append({'id': fid, 'ok': bool(ok), 'got': got, 'phase': phase})
    print('%s %s %s' % ('✓' if ok else '✗', fid, got), flush=True)
    return ok


# ---------- 資料 ----------

def load_csv():
    with open(CSV, encoding='utf-8-sig', newline='') as f:
        r = list(csv.reader(f))
    assert r[0] == HEAD, r[0]
    return [dict(zip(HEAD, x)) for x in r[1:]]


def make_xlsx(rows, brand=False, extra_excluded=False):
    """brand=True:照品牌原檔 —— 第 1 列分組標題、第 2 列欄名、多一欄 M(要被忽略)、A 欄寫數字 + 格式 00000。"""
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Sheet 1'
    if brand:
        ws.append(['', '', '', '', 'CBD LCs', '', '', '', 'SMV', '', '', '', ''])
        ws.append(HEAD + ['Extra M'])
    else:
        ws.append(HEAD)
    body = list(rows)
    if extra_excluded:
        body = body + [dict(rows[0], **{'Model': '', 'Article ID': 'TEST-1'}), dict(rows[1], **{'Model': '', 'Article ID': 'TEST-2'}),
                       dict(rows[2], **{'Update Outsole Tooling': '00000', 'Article ID': 'TEST-3'}),
                       dict(rows[3], **{'Update Outsole Tooling': '00000', 'Article ID': 'TEST-4'})]
    for d in body:
        line = []
        for h in HEAD:
            v = d[h]
            if h in ('Total LC', 'Bottom', 'Treatment', 'CTB', 'Cut', 'Stitching', 'Stockffiting', 'Assembly'):
                line.append(float(v) if v != '' else None)
            elif h == 'Update Outsole Tooling' and brand and v.isdigit():
                line.append(int(v))
            else:
                line.append(v if v != '' else None)
        if brand:
            line.append('ignored')
        ws.append(line)
        if brand and isinstance(line[0], int):
            ws.cell(row=ws.max_row, column=1).number_format = '00000'
    buf = io.BytesIO()
    wb.save(buf)
    return _full_precision(buf.getvalue(), ws)


def _full_precision(blob, ws):
    """openpyxl 寫小數只寫 16 位有效數字(206.72359999999998 → 206.7236);Excel 本身寫到 17 位。
    為了讓測試檔跟品牌原檔一樣帶完整精度,存檔後把每一個數值格的 <v> 換回 repr(float) —— 只改測試檔,不改產品。"""
    import re
    import zipfile
    from openpyxl.utils import get_column_letter
    full = {}
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, float):
                full['%s%d' % (get_column_letter(c.column), c.row)] = repr(c.value)
    zin = zipfile.ZipFile(io.BytesIO(blob))
    out = io.BytesIO()
    zout = zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED)
    for it in zin.infolist():
        data = zin.read(it.filename)
        if it.filename == 'xl/worksheets/sheet1.xml':
            s = data.decode('utf-8')
            n = [0]

            def sub(m):
                v = full.get(m.group(1))
                if v is None:
                    return m.group(0)
                n[0] += 1
                return m.group(0)[:m.start(3) - m.start(0)] + v + m.group(0)[m.end(3) - m.start(0):]
            s = re.sub(r'<c r="([A-Z]+\d+)"([^>]*)><v>([^<]*)</v>', sub, s)
            assert n[0] == len(full), (n[0], len(full))
            data = s.encode('utf-8')
        zout.writestr(it, data)
    zout.close()
    return out.getvalue()


# ---------- 伺服器 ----------

class Srv:
    def __init__(self, root, port, tmp, empty_lc=False):
        self.port, self.base = port, 'http://127.0.0.1:%d' % port
        self.db = os.path.join(tmp, 'sbx_%d.db' % port)
        src = sqlite3.connect(STATION_DB)
        dst = sqlite3.connect(self.db)
        src.backup(dst)                                        # 線上一致複本(含 WAL 內容)
        if empty_lc:                                           # 5140 已載入 LC 表(C-1546 後):首次匯入的前提在沙盒裡自己造(只清複本)
            for tb in ('lc_cost', 'lc_import_log', 'lc_import_pending'):
                if dst.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tb,)).fetchone():
                    dst.execute('DELETE FROM %s' % tb)
            dst.commit()
            assert dst.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='lc_cost'").fetchone()[0] == 0 or dst.execute('SELECT COUNT(*) FROM lc_cost').fetchone()[0] == 0
        dst.close()
        src.close()
        for d in ('bk', 'share'):
            os.makedirs(os.path.join(tmp, '%s_%d' % (d, port)), exist_ok=True)
        mk = subprocess.run([PY, '-c', MK_USERS % {'fb': os.path.join(root, 'flask_backend'), 'db': self.db,
                                                   'users': [v for v in USERS.values()], 'pw': PW}],
                            capture_output=True, encoding='utf-8', errors='replace',
                            env=dict(os.environ, ATLAS_DB=self.db, SKIP_SCHEMA_GUARD='1',
                                     ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk_%d' % port), ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share_%d' % port)))
        assert 'USERS_OK' in mk.stdout, (mk.stdout[-500:], mk.stderr[-1500:])
        env = dict(os.environ, ATLAS_DB=self.db, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8',
                   ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk_%d' % port), ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share_%d' % port))
        env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
        self.log = open(os.path.join(tmp, 'srv_%d.log' % port), 'w', encoding='utf-8', errors='replace')
        self.p = subprocess.Popen([PY, '-u', 'serve.py'], cwd=os.path.join(root, 'flask_backend'), env=env,
                                  stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(120):
            if self.p.poll() is not None:
                raise SystemExit('沙盒服務起不來(rc=%s),log %s' % (self.p.returncode, self.log.name))
            try:
                urllib.request.urlopen(self.base + '/api/health', timeout=2).read()
                return
            except Exception:
                time.sleep(0.5)
        raise SystemExit('沙盒服務 60 秒沒起來')

    def stop(self):
        self.p.kill()
        self.p.wait(timeout=30)
        self.log.close()


class Client:
    def __init__(self, srv, user):
        self.srv = srv
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        st, j = self.call('POST', '/api/login', {'username': USERS[user][0], 'password': PW})
        assert st == 200 and j.get('ok'), (user, st, j)
        self.role = (j.get('user') or {}).get('role')

    def call(self, method, path, body=None, files=None):
        headers, data = {}, None
        if files:
            bd = uuid.uuid4().hex
            name, blob = files
            data = (('--%s\r\nContent-Disposition: form-data; name="file"; filename="%s"\r\n'
                     'Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n' % (bd, name)).encode('utf-8')
                    + blob + ('\r\n--%s--\r\n' % bd).encode('utf-8'))
            headers['Content-Type'] = 'multipart/form-data; boundary=%s' % bd
        elif body is not None:
            data = json.dumps(body).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(self.srv.base + path, data=data, method=method, headers=headers)
        try:
            r = self.op.open(req, timeout=120)
            raw, st = r.read(), r.status
        except urllib.error.HTTPError as e:
            raw, st = e.read(), e.code
        try:
            return st, json.loads(raw.decode('utf-8'))
        except Exception:
            return st, {'_raw': raw[:200].decode('utf-8', 'replace')}

    def q(self, model='', art='', desc=''):
        from urllib.parse import urlencode
        return self.call('GET', '/api/lc?' + urlencode({'model': model, 'art': art, 'desc': desc}))[1]


def first_import(srv, rows):
    m = Client(srv, 'manager')
    st, pv = m.call('POST', '/api/lc/import/preview', files=('EVM-SS27 SP5 20260912 - LC.xlsx', make_xlsx(rows, brand=True, extra_excluded=True)))
    assert st == 200 and pv.get('ok'), (st, pv)
    st, cm = m.call('POST', '/api/lc/import/commit', {'token': pv['token'], 'mode': 'overwrite'})
    assert st == 200 and cm.get('ok'), (st, cm)
    return m, pv, cm


# ---------- 各段驗收 ----------

def check_import(pv, cm, m, rows):
    s = pv['summary']
    rec('匯入-預覽', (pv['header_row'] == 2 and s['total_rows'] == 566 and s['added_rows'] == 566 and s['updated_rows'] == 0
                     and s['not_provided_rows'] == 0 and s['excluded_model_blank'] == 2 and s['excluded_tooling_zero'] == 2
                     and s['bad_cells'] == 0 and pv['ignored_cols'] == ['Extra M']),
        '欄名列 %s;共 %d 列,新增 %d、排除 Model 空白 %d / 00000 %d;忽略欄 %s' % (pv['header_row'], s['total_rows'], s['added_rows'],
                                                                     s['excluded_model_blank'], s['excluded_tooling_zero'], pv['ignored_cols']))
    rec('匯入-寫入', cm['added_rows'] == 566 and cm['not_provided_rows'] == 0 and bool(cm['backup']), '新增 %d 列;備份 %s' % (cm['added_rows'], cm['backup']))
    j = m.q()
    by = {r['art']: r for r in j['rows']}
    diff = []
    for d in rows:
        r = by.get(d['Article ID'])
        for h, f in zip(HEAD, FIELD):
            want = (float(d[h]) if d[h] != '' else None) if f in NUM else (d[h] or None)
            if r is None or r.get(f) != want:
                diff.append((d['Article ID'], f, None if r is None else r.get(f), want))
    rec('匯入-逐格相同', not diff and len(by) == 566, '566 列 × 12 欄逐格比對 CSV:不同 %d 格 %s' % (len(diff), diff[:3]))


def check_api(c, rows):
    j = c.q()
    rec('驗收1-空條件', j['count'] == 566 and j['total'] == 566, '符合 %d / 全部 %d' % (j['count'], j['total']))
    order = [(r['model'], r['art']) for r in j['rows']]
    rec('驗收1b-排序', order == sorted(order), 'Model 升冪、同 Model 內 Article ID 升冪:%s' % (order == sorted(order)))
    j = c.q(model=K['model_q'])
    arts = sorted(r['art'] for r in j['rows'])
    rec('驗收2-Model 查', arts == sorted(K['model_q_arts']), '%d 筆 %s' % (j['count'], arts))
    j = c.q(model=K['model_q'].lower())
    rec('驗收2b-不分大小寫', j['count'] == len(K['model_q_arts']), '小寫 → %d 筆' % j['count'])
    j = c.q(art=K['art_q'])
    r = j['rows'][0] if j['rows'] else {}
    rec('驗收3-ART 查', j['count'] == 1 and r.get('model') == K['art_q_model'] and r.get('total_lc') == K['art_q_total_lc'],
        '%d 筆 Model=%s Total LC=%r' % (j['count'], r.get('model'), r.get('total_lc')))
    dq = K['desc_q'].lower()
    j = c.q(desc=K['desc_q'])
    rec('驗收4-DESC 查', j['count'] > 0 and all(dq in (x['art_desc'] or '').lower() for x in j['rows']),
        '%d 筆,每列都含查詢字:%s' % (j['count'], all(dq in (x['art_desc'] or '').lower() for x in j['rows'])))
    cond = tuple(K['combo'])
    want = sorted(d['Article ID'] for d in rows if cond[0] in d['Model'].lower() and cond[1].lower() in d['Article ID'].lower()
                  and cond[2] in d['Article DESC'].lower())
    j = c.q(*cond)
    got = sorted(r['art'] for r in j['rows'])
    one = c.q(model=cond[0])['count']
    rec('驗收5-三條件交集', got == want and j['count'] <= one, '三條件 → %d 筆(CSV 算的交集 %d 筆;單條件 model %d 筆)' % (len(got), len(want), one))
    for a in K['blank_bottom_arts']:
        r = c.q(art=a)['rows'][0]
        rec('驗收6-%s Bottom 空' % a, r['bottom'] is None, 'bottom=%r' % r['bottom'])
    r = c.q(art=K['exact_art'])['rows'][0]
    rec('驗收7-存值原樣', repr(r['total_lc']) == K['exact_total_lc_text'], 'total_lc=%r' % r['total_lc'])
    j = c.q(model=K['missing_model'])
    rec('紅向一對照-查無', j.get('ok') and j['count'] == 0, '%s → ok=%s,%d 筆' % (K['missing_model'], j.get('ok'), j['count']))


def check_perm(srv, rows):
    out = {}
    blob = make_xlsx(rows[:3])
    for u in ('editor', 'viewer', 'agent'):
        c = Client(srv, u)
        st1, _ = c.call('POST', '/api/lc/import/preview', files=('x.xlsx', blob))
        st2, _ = c.call('POST', '/api/lc/import/commit', {'token': 'x', 'mode': 'overwrite'})
        st3, _ = c.call('GET', '/api/lc/import/log')
        st4, _ = c.call('GET', '/api/lc/import/template')
        st5, j5 = c.call('GET', '/api/lc')
        out[u] = (st1, st2, st3, st4, st5)
        rec('驗收9-%s 直打匯入 API' % u, (st1, st2, st3, st4) == (403, 403, 403, 403) and st5 == 200 and j5.get('count') == 566,
            '預覽 %d / 確認 %d / 記錄 %d / 範本 %d;查詢 %d(%s 筆)' % (st1, st2, st3, st4, st5, j5.get('count')))
    m = Client(srv, 'manager')
    st, pv = m.call('POST', '/api/lc/import/preview', files=('x.xlsx', blob))
    rec('驗收9-manager 對照組', st == 200 and pv.get('ok'), '預覽 %d' % st)
    return out


def check_nodelete(m, rows):
    before = {r['art']: r for r in m.q()['rows']}
    drop = rows[:10]
    keep = rows[10:]
    st, pv = m.call('POST', '/api/lc/import/preview', files=('少10列.xlsx', make_xlsx(keep, brand=True)))
    np_ = sorted(x['art'] for x in pv.get('not_provided', []))
    rec('不刪-預覽', st == 200 and pv['summary']['not_provided_rows'] == 10 and np_ == sorted(d['Article ID'] for d in drop)
        and pv['summary']['added_rows'] == 0 and pv['summary']['updated_rows'] == 0,
        '本次未提供 %d 列 %s;新增 %d、更新 %d' % (pv['summary']['not_provided_rows'], np_[:3], pv['summary']['added_rows'], pv['summary']['updated_rows']))
    st, cm = m.call('POST', '/api/lc/import/commit', {'token': pv['token'], 'mode': 'overwrite'})     # 一定要真的匯入,紅向才打得到寫入那一段
    rec('不刪-確認匯入', st == 200 and cm.get('ok') and cm.get('not_provided_rows') == 10, 'HTTP %d;本次未提供 %s 列' % (st, cm.get('not_provided_rows')))
    after = {r['art']: r for r in m.q()['rows']}
    same = all(after.get(d['Article ID']) == before[d['Article ID']] for d in drop)
    return rec('不刪-寫入後', len(after) == 566 and same, '寫入後 %d 列;那 10 列逐欄%s' % (len(after), '一字沒變' if same else '有變'))


def check_update(m, rows):
    d0, d1 = dict(rows[0]), dict(rows[1])
    d0['Total LC'] = '999.125'
    d1['Bottom'] = ''                                           # 空白格不清掉舊值(2-10b 追認 3)
    old1 = m.q(art=d1['Article ID'])['rows'][0]['bottom']
    st, pv = m.call('POST', '/api/lc/import/preview', files=('改一格.xlsx', make_xlsx([d0, d1])))
    ch = pv.get('changes', [])
    rec('更新-預覽 舊→新', st == 200 and len(ch) == 1 and ch[0]['field'] == 'total_lc' and ch[0]['new'] == 999.125
        and pv['summary']['not_provided_rows'] == 564, '改 %d 格 %s;本次未提供 %d' % (len(ch), [(c['art'], c['field'], c['old'], c['new']) for c in ch], pv['summary']['not_provided_rows']))
    st, cm = m.call('POST', '/api/lc/import/commit', {'token': pv['token'], 'mode': 'overwrite'})
    r0 = m.q(art=d0['Article ID'])['rows'][0]
    r1 = m.q(art=d1['Article ID'])['rows'][0]
    rec('更新-寫入後', r0['total_lc'] == 999.125 and r1['bottom'] == old1 and m.q()['count'] == 566,
        '%s Total LC=%r;%s Bottom 空白上傳後仍 %r;總列數 %d' % (d0['Article ID'], r0['total_lc'], d1['Article ID'], r1['bottom'], m.q()['count']))
    st, lg = m.call('GET', '/api/lc/import/log')
    L = lg.get('log', [])
    rec('匯入記錄', st == 200 and len(L) >= 3 and all(len(x['sha256']) == 64 for x in L) and L[-1]['added_rows'] == 566,
        '%d 筆記錄,每筆有 sha256;第一筆新增 %d 列' % (len(L), L[-1]['added_rows'] if L else -1))


def wait_art(pg, art):
    """等畫面真的換成這一筆:第一列第 4 欄(Article ID)= art 且筆數列是「符合 1 筆」。"""
    pg.wait_for_function("(a)=>{ const r=document.querySelector('#grid-body tr'); return r && r.cells.length>3 && r.cells[3].textContent===a "
                         "&& document.getElementById('count').textContent.indexOf('符合 1 筆')>=0; }", arg=art, timeout=10000)


def check_screen(srv, shots):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        for role in ('viewer', 'editor', 'agent', 'manager', 'admin'):
            ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
            pg = ctx.new_page()
            pg.goto(srv.base + '/login')
            pg.evaluate("""async (a)=>{ await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a,password:'%s'})}); }""" % PW, USERS[role][0])
            pg.goto(srv.base + '/ie-list')
            pg.wait_for_selector('#btn-lc', timeout=20000)
            entry = pg.locator('#btn-lc')
            rec('驗收10-%s IE 清單入口' % role, entry.is_visible() and entry.inner_text().strip() == 'LC 成本表', '入口「%s」看得到:%s' % (entry.inner_text().strip(), entry.is_visible()))
            entry.click()
            pg.wait_for_url('**/lc')
            pg.wait_for_function("document.getElementById('count').textContent.indexOf('566')>=0", timeout=20000)
            cnt = pg.locator('#count').inner_text()
            n_imp = pg.locator('#btn-lc-import').count()
            n_log = pg.locator('#btn-lc-log').count()
            mgr = role in ('manager', 'admin')
            rec('驗收9-%s 匯入入口節點數' % role, (n_imp, n_log) == ((1, 1) if mgr else (0, 0)), '匯入 %d / 記錄 %d' % (n_imp, n_log))
            if role == 'viewer':
                rec('驗收1-畫面筆數列', cnt.strip() == '符合 566 筆 / 全部 566 筆', '「%s」' % cnt.strip())
                rows_n = pg.locator('#grid-body tr').count()
                rec('驗收1-畫面列數', rows_n == 566, '%d 列' % rows_n)
                heads = pg.locator('#grid-head th').all_inner_texts()
                rec('欄序 A~L', heads == HEAD, '%s' % heads)
                # 驗收 8:真畫面量對齊 —— computed style + 字的外框位置(居中 = 字中心 ≈ 格中心;靠左 = 字左緣 ≈ 格左內距)
                meas = pg.evaluate("""()=>{ const out=[]; const tr=[...document.querySelectorAll('#grid-body tr')].slice(0,40);
                  tr.forEach(r=>[...r.cells].forEach((td,i)=>{ const rg=document.createRange(); rg.selectNodeContents(td); const t=rg.getBoundingClientRect(), c=td.getBoundingClientRect();
                    const cs=getComputedStyle(td); out.push({i, ta:cs.textAlign, dc:Math.abs((t.left+t.right)/2-(c.left+c.right)/2), dl:t.left-c.left-parseFloat(cs.paddingLeft), w:c.width-t.width}); }));
                  const th=[...document.querySelectorAll('#grid-head th')].map(h=>getComputedStyle(h).textAlign); return {out, th}; }""")
                bad = []
                for x in meas['out']:
                    num = x['i'] >= 4
                    if num and not (x['ta'] == 'center' and x['dc'] <= 1.5):
                        bad.append(x)
                    if (not num) and not (x['ta'] == 'left' and abs(x['dl']) <= 1.5):
                        bad.append(x)
                th_ok = meas['th'] == ['center'] * 12      # 10_SPEC §47-2-A(往來 016 第一項):表頭一律置中;原期望前四欄 left 已改,不是放寬
                rec('驗收8-對齊(真畫面量)', not bad and th_ok, '前 40 列 × 12 欄 = %d 格量過,不合 %d 格 %s;表頭 %s' % (len(meas['out']), len(bad), bad[:2], meas['th']))
                pg.fill('#q-art', K['art_q'])
                pg.click('#q-go')
                wait_art(pg, K['art_q'])
                cells = pg.locator('#grid-body tr').first.locator('td').all_inner_texts()
                rec('驗收3-畫面 ART 查', cells[2] == K['art_q_model'] and cells[4] == repr(K['art_q_total_lc']), 'Model %s / Total LC %s' % (cells[2], cells[4]))
                rec('驗收10-查詢鈕', True, '看得到、按得下去、按了筆數列從 566 變成「%s」' % pg.locator('#count').inner_text())
                for a in K['blank_bottom_arts']:
                    pg.fill('#q-art', a)
                    pg.click('#q-go')
                    wait_art(pg, a)
                    cells = pg.locator('#grid-body tr').first.locator('td').all_inner_texts()
                    rec('驗收6-畫面 %s Bottom' % a, cells[5] == '—', 'Bottom 顯示「%s」' % cells[5])
                pg.fill('#q-art', K['exact_art'])
                pg.press('#q-art', 'Enter')
                wait_art(pg, K['exact_art'])
                cells = pg.locator('#grid-body tr').first.locator('td').all_inner_texts()
                rec('驗收7-畫面存值原樣', cells[4] == K['exact_total_lc_text'], 'Total LC 顯示「%s」' % cells[4])
                pg.fill('#q-art', '')
                pg.fill('#q-model', K['missing_model'])
                pg.click('#q-go')
                pg.wait_for_function("document.getElementById('count').textContent.indexOf('符合 0 筆')>=0", timeout=10000)
                rec('紅向一對照-畫面查無', pg.locator('#msg').is_hidden(), '筆數列「%s」,沒有錯誤訊息' % pg.locator('#count').inner_text())
                pg.click('#lang-vi')
                vi = pg.locator('#count').inner_text()
                pg.click('#lang-en')
                en = pg.locator('#count').inner_text()
                rec('三語', vi.startswith('Khớp') and en.endswith('in total'), 'vi「%s」/ en「%s」' % (vi, en))
                pg.click('#lang-zh')
                if shots:
                    pg.click('#q-clear')
                    pg.wait_for_function("document.getElementById('count').textContent.indexOf('符合 566 筆')>=0", timeout=10000)
                    pg.screenshot(path=os.path.join(shots, 'lc_viewer.png'))
            if role == 'manager':
                pg.click('#btn-lc-import')
                vis = pg.locator('#imp-modal').is_visible()
                rec('驗收10-匯入鈕(manager)', vis and pg.locator('#imp-file').count() == 1, '按了跳出匯入視窗:%s' % vis)
                if shots:
                    pg.screenshot(path=os.path.join(shots, 'lc_manager_import.png'))
            ctx.close()
        b.close()


# ---------- 紅向 ----------

def code_copy(tmp, name, edits):
    root = os.path.join(tmp, 'code_' + name)
    shutil.copytree(os.path.join(HERE, 'flask_backend'), os.path.join(root, 'flask_backend'),
                    ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backup_target.json'))
    os.makedirs(os.path.join(root, 'flask_backend', 'data'))
    for f in ('lc_query.html', 'atlas_i18n.js', 'ie_list.html'):
        shutil.copyfile(os.path.join(HERE, f), os.path.join(root, f))
    for rel, old, new in edits:
        p = os.path.join(root, rel)
        s = open(p, encoding='utf-8').read()
        assert s.count(old) == 1, (name, old[:60])
        s = s.replace(old, new)
        assert new in s
        open(p, 'w', encoding='utf-8').write(s)
    return root


RED = [
    ('不刪', '010 第二節:LC 表有、這次檔案沒有的列被刪掉', 'flask_backend/database.py',
     "        conn.execute('DELETE FROM lc_import_pending WHERE token=?', (token,))\n        conn.commit()",
     "        for _np in pl['not_provided']:\n            conn.execute('DELETE FROM lc_cost WHERE model=? AND art=?', (_np['model'], _np['art']))\n"
     "        conn.execute('DELETE FROM lc_import_pending WHERE token=?', (token,))\n        conn.commit()"),
    ('查無', '009 驗收 2 紅向:Model 條件被忽略(查不存在的 Model 也回全部)', 'flask_backend/database.py',
     "conds = [(f, (v or '').strip().casefold()) for f, v in (('model', model), ('art', art), ('art_desc', desc))]",
     "conds = [(f, (v or '').strip().casefold()) for f, v in (('model', ''), ('art', art), ('art_desc', desc))]"),
    ('403', '009 驗收 9 紅向:匯入預覽拿掉 manager 閘', 'flask_backend/app.py',
     "    \"\"\"LC 表:上傳 .xlsx → 只回預覽(新增 / 更新 / 無變動 / 本次未提供),不寫 LC 表。上傳檔讀進記憶體,不落地(010 第四節)。\"\"\"\n    err = _require_manager()",
     "    \"\"\"LC 表:上傳 .xlsx → 只回預覽(新增 / 更新 / 無變動 / 本次未提供),不寫 LC 表。上傳檔讀進記憶體,不落地(010 第四節)。\"\"\"\n    err = None"),
]


def red_run(tmp, rows, key, port):
    r = [x for x in RED if x[0] == key][0]
    root = code_copy(tmp, key, [(r[2], r[3], r[4])])
    srv = Srv(root, port, tmp, empty_lc=True)
    n0 = len(RESULTS)
    try:
        m, pv, cm = first_import(srv, rows)
        if key == '不刪':
            check_nodelete(m, rows)
        elif key == '查無':
            j = m.q(model=K['missing_model'])
            rec('紅向一-查無', j.get('ok') and j['count'] == 0, '%s → %d 筆' % (K['missing_model'], j['count']))
        elif key == '403':
            c = Client(srv, 'editor')
            st, _ = c.call('POST', '/api/lc/import/preview', files=('x.xlsx', make_xlsx(rows[:3])))
            rec('紅向二-editor 直打預覽', st == 403, 'HTTP %d' % st)
    finally:
        srv.stop()
    mine = RESULTS[n0:]
    for x in mine:
        x['phase'] = '紅向:' + r[1]
    flipped = any(not x['ok'] for x in mine)
    print('  紅向「%s」%s' % (r[1], '翻紅(有效)' if flipped else '沒翻紅(這道驗收是假的)'), flush=True)
    return {'key': key, 'what': r[1], 'flipped': flipped, 'checks': mine}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out')
    ap.add_argument('--screen-dir')
    a = ap.parse_args()
    rows = load_csv()
    tmp = tempfile.mkdtemp(prefix='lc_acc_')
    reds = []
    try:
        srv = Srv(HERE, 5871, tmp, empty_lc=True)
        try:
            m, pv, cm = first_import(srv, rows)
            check_import(pv, cm, m, rows)
            check_api(m, rows)
            check_perm(srv, rows)
            check_screen(srv, a.screen_dir)
            nd = check_nodelete(m, rows)
            check_update(m, rows)
        finally:
            srv.stop()
        base_ok = all(x['ok'] for x in RESULTS)
        for i, k in enumerate(('不刪', '查無', '403')):
            reds.append(red_run(tmp, rows, k, 5872 + i))
    except BaseException:
        print('沙盒暫存夾保留供查:%s' % tmp, flush=True)
        raise
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    pos =[x for x in RESULTS if x['phase'] == '正向']
    out = {'positive_total': len(pos), 'positive_ok': sum(x['ok'] for x in pos), 'base_ok': base_ok,
           'reds': [{k: v for k, v in r.items() if k != 'checks'} for r in reds], 'results': RESULTS}
    print('正向 %d / %d 過;紅向 %s' % (out['positive_ok'], out['positive_total'], ['%s:%s' % (r['key'], '翻紅' if r['flipped'] else '沒翻紅') for r in reds]))
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if (base_ok and all(r['flipped'] for r in reds)) else 1


if __name__ == '__main__':
    sys.exit(main())
