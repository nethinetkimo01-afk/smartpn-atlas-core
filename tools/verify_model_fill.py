# -*- coding: utf-8 -*-
"""補驗:manager 在 Model 管理畫面改鍵(= 補 Model)—— 真瀏覽器、manager 身分、隔離複本(不是函式層)。
  一 列表頁右鍵「Model 管理」→ 改鍵輸入 Model → 存檔 → 畫面該列 Model 欄從「—」變成輸入值(列表頁與管理頁都是)
  二 補完該筆,指派入口從「不可用」變成可用,真的派得出去(DB 有指派)
  三 補一個已存在的 Model 值 → 擋:畫面指名撞到哪一筆(Model 編號、鞋型名、model_id);直呼 API 回 409;庫裡沒改
  四 ART 為空的那一筆,補了 Model 仍不可指派(畫面不可用並指名缺 ART;直呼 API 422;庫裡沒有指派)
  五 紅向:跑兩個被弄壞的服務(tools/_red_server.py)——
       nosave   改鍵不真的存 → 一、二 必須紅
       noguard  拿掉撞名檢查與指派前置條件 → 三、四 必須紅
隔離:每一輪各自臨時庫 + 臨時埠;不碰 5140。  python tools\\verify_model_fill.py"""
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
FB = os.path.join(ROOT, 'flask_backend')
PW = 'mfill2026x'
from playwright.sync_api import sync_playwright  # noqa: E402


def build_db(drop_unique_index=False):
    P = os.path.join(tempfile.mkdtemp(prefix='mfill_'), 'a.db')
    env = dict(os.environ, ATLAS_DB=P, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    code = '\n'.join([
        'import sqlite3, database as db, migrate',
        'db.init_db()',
        'c = sqlite3.connect(r"%s"); migrate.apply_all(c, verbose=False); c.commit(); c.close()' % P,
        'db.create_user("mgr", "王經理", "manager", "%s")' % PW,
        'db.create_user("ed", "陳員工", "data_entry", "%s")' % PW,
        'def raw_model(key, disp, art):',
        '    c = sqlite3.connect(r"%s")' % P,
        '    m = c.execute("insert into model(model_key, display_name, created_by) values(?,?,?)", (key, disp, "imp")).lastrowid',
        '    if art:',
        '        h = c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values(?,60,1,\'t\',\'t\')", (disp,)).lastrowid',
        '        c.execute("insert into ob_articles(header_id, art, model_id) values(?,?,?)", (h, art, m))',
        '    c.commit(); c.close(); return m',
        'ids = {"A": raw_model("", "甲鞋", "MF-A1"), "B": raw_model("", "乙鞋", None), "D": raw_model("", "丁鞋", "MF-D1")}',
        'ids["C"] = db.create_model("MF-TAKEN", "丙鞋", "mgr")["model_id"]',
        'db.add_art_to_model(ids["C"], "MF-C1", 60, "mgr")',
        'c = sqlite3.connect(r"%s")' % P,
        'ids["hB"] = c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values(\'乙鞋\',60,1,\'t\',\'t\')").lastrowid',
        'c.commit(); c.close()',
        'import json; print("IDS=" + json.dumps(ids))',
    ])
    r = subprocess.run([sys.executable, '-c', code], cwd=FB, env=env, capture_output=True, encoding='utf-8', errors='replace')
    assert r.returncode == 0, r.stderr[-400:]
    ids = _j.loads([ln for ln in r.stdout.splitlines() if ln.startswith('IDS=')][-1][4:])
    if drop_unique_index:
        c = sqlite3.connect(P); c.execute('DROP INDEX IF EXISTS uq_model_key_nonblank'); c.commit(); c.close()
    return P, ids


def n_assign(P):
    c = sqlite3.connect(P)
    n = c.execute('select count(*) from ie_assignments').fetchone()[0]
    c.close()
    return n


def scenario(mode):
    """回 {步驟代號: (ok, 說明)}。mode = None(正常服務)/'nosave'/'noguard'。"""
    P, ids = build_db(drop_unique_index=(mode == 'noguard'))
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=P, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    cmd = [sys.executable, '-u', os.path.join(HERE, '_red_server.py'), mode] if mode else [sys.executable, '-u', 'serve.py']
    srv = subprocess.Popen(cmd, cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    R = {}
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(base + '/api/health', timeout=2); break
            except Exception:
                time.sleep(0.5)
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1500, 'height': 1000}).new_page()
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('mgr'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)

            def to_list():
                pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1500)

            def mk_cell(mid):
                return pg.evaluate("(m)=>{const t=document.querySelector('tr.mrow[data-model=\"'+m+'\"] td.mk'); return t?t.innerText.trim():null}", str(mid))

            def ctx(mid):
                pg.evaluate("(m)=>{const tr=document.querySelector('tr.mrow[data-model=\"'+m+'\"]'); tr.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,clientX:200,clientY:200}));}", str(mid))
                pg.wait_for_timeout(300)
                return pg.evaluate("()=>{const e=document.getElementById('ctx-assign'); return e?{t:e.textContent.trim(), c:e.className}:null}")

            def manage_via_list(mid):
                ctx(mid)
                pg.click('#ctx-manage'); pg.wait_for_url('**/models*', timeout=8000); pg.wait_for_timeout(1500)

            def rename_on_models(mid, key):
                pg.locator('.model[data-model="%s"] button:has-text("改鍵")' % mid).click()
                pg.wait_for_selector('#atlas-dlg-input')
                pg.fill('#atlas-dlg-input', key)
                pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(1500)
                return pg.locator('#msg').inner_text()

            def models_mk(mid):
                return pg.evaluate("(m)=>{const t=document.querySelector('.model[data-model=\"'+m+'\"] .mk'); return t?t.innerText.trim():null}", str(mid))

            def api(method, path, body=None):
                return pg.evaluate("""async ([m,p,b]) => { const r = await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined}); let j={}; try{j=await r.json()}catch(e){} return {s:r.status, j:j}; }""", [method, path, body])
            A, B, C, D = ids['A'], ids['B'], ids['C'], ids['D']
            ed = sqlite3.connect(P).execute("select id from sys_users where username='ed'").fetchone()[0]

            # 一
            to_list()
            R['S0'] = (mk_cell(A) == '—' and 'disabled' in (ctx(A) or {}).get('c', ''), '起點:Model 欄「—」、指派入口不可用 %s' % ((mk_cell(A), ctx(A)),))
            manage_via_list(A)
            msg1 = rename_on_models(A, 'MF-A')
            on_models = models_mk(A)
            to_list()
            on_list = mk_cell(A)
            R['S1'] = (on_models == 'MF-A' and on_list == 'MF-A', '一 管理頁 Model 欄=%r、列表頁 Model 欄=%r、訊息=%r' % (on_models, on_list, msg1))
            # 二
            it = ctx(A)
            ok_enabled = bool(it) and 'disabled' not in it['c'] and '不可用' not in it['t']
            assigned = False
            if ok_enabled:
                pg.click('#ctx-assign'); pg.wait_for_selector('#atlas-dlg-input')
                pg.fill('#atlas-dlg-input', 'ed'); pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(1500)
                assigned = n_assign(P) == 1
            R['S2'] = (ok_enabled and assigned, '二 指派入口=%r、庫裡指派數=%d' % (it, n_assign(P)))
            # 三
            pg.goto(base + '/models', wait_until='networkidle'); pg.wait_for_timeout(1500)
            msg3 = rename_on_models(D, 'MF-TAKEN')
            key_d = sqlite3.connect(P).execute('select model_key from model where id=?', (D,)).fetchone()[0]
            R['S3'] = ('已存在' in msg3 and 'MF-TAKEN' in msg3 and '丙鞋' in msg3 and ('model_id=%d' % C) in msg3 and key_d == '', '三 畫面訊息=%r;庫裡丁鞋 Model 欄=%r' % (msg3, key_d))
            r = api('PUT', '/api/model/%d' % D, {'model_key': 'MF-TAKEN'})
            key_d2 = sqlite3.connect(P).execute('select model_key from model where id=?', (D,)).fetchone()[0]
            R['S3b'] = (r['s'] == 409 and r['j'].get('code') == 'MODEL_KEY_DUP' and (r['j'].get('existing') or {}).get('model_id') == C and key_d2 == '', '三 直呼 API 狀態=%s code=%s existing=%s;庫裡=%r' % (r['s'], r['j'].get('code'), r['j'].get('existing'), key_d2))
            # 四
            n_before = n_assign(P)
            pg.goto(base + '/models', wait_until='networkidle'); pg.wait_for_timeout(1500)
            rename_on_models(B, 'MF-B')
            to_list()
            itb = ctx(B)
            pg.click('#ctx-assign'); pg.wait_for_timeout(600)
            txt = pg.locator('#msg').inner_text()
            R['S4'] = (bool(itb) and 'disabled' in itb['c'] and 'ART' in itb['t'] and '不可指派' in txt and 'ART' in txt and n_assign(P) == n_before, '四 補了 Model 後入口=%r、點擊訊息=%r、指派數=%d' % (itb, txt, n_assign(P)))
            r = api('POST', '/api/model/%d/assign' % B, {'user_id': ed})
            r2 = api('POST', '/api/ie/%d/assign' % ids['hB'], {'user_id': ed})
            R['S4b'] = (r['s'] == 422 and r['j'].get('missing') == 'art' and r2['s'] == 422 and n_assign(P) == n_before, '四 直呼 API 狀態=%s/%s missing=%s;指派數=%d(原 %d)' % (r['s'], r2['s'], r['j'].get('missing'), n_assign(P), n_before))
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()
    return R


def show(title, R, expect_red=()):
    """紅向:只要求『應該紅的那幾步』真的紅(其餘步驟在被弄壞的服務上本來就會連帶不同,不列入判定)。"""
    ok_all = True
    for k in expect_red:
        ok, d = R[k]
        good = not ok
        ok_all &= good
        print('%s %s %s 應該紅 → %s%s' % ('✓' if good else '✗', title, k, '紅了' if not ok else '沒紅!', '' if good else '   ← 這一步在被弄壞的服務上居然綠:' + d[:200]))
    return ok_all


tot = []
G = scenario(None)
for k, (ok, d) in G.items():
    tot.append(ok)
    print('%s 正常服務 %s %s' % ('✓' if ok else '✗', k, '' if ok else '   ← ' + d[:260]))
RA = scenario('nosave')
tot.append(show('紅向 nosave(改鍵不存)', RA, expect_red=('S1', 'S2')))
RB = scenario('noguard')
tot.append(show('紅向 noguard(拿掉撞名檢查與指派前置)', RB, expect_red=('S3', 'S3b', 'S4', 'S4b')))
n_g = len(G)
n_ok = sum(1 for ok, _ in G.values() if ok)
print('=' * 50)
print('Model 管理補 Model 真瀏覽器補驗:正常服務 %d/%d;紅向 nosave %s、noguard %s(應紅的都紅了)' % (n_ok, n_g, '全如預期' if tot[-2] else '不如預期', '全如預期' if tot[-1] else '不如預期'))
sys.exit(0 if (n_ok == n_g and tot[-2] and tot[-1]) else 1)
