# -*- coding: utf-8 -*-
"""驗收 (i):全系統再無任何免密碼登入路徑。在【演練複本】上跑,不動 5140。

檢查方式(五層,逐層印出):
  L1 三個帳號(tongcai/dianno/dacu)已不在庫裡;輸入這三個帳號名(不給密碼 / 給任何密碼)一律登不進去
  L2 舊的「輸入帳號名即登入」入口(/api/allocation/login,jim 與三單位)不存在;打了之後依然是未登入
  L3 偽造登入憑證:用舊的寫死金鑰簽一張「user_id=admin」的 session cookie → 必須被拒(寫死金鑰 = 免密碼後門)
  L4 靜態檔:程式原始碼、資料庫、設定檔不得不登入就下載(資料庫放在程式資料夾的現場,等於不用密碼就能拿走整個庫)
  L5 全部路由掃描:不帶任何登入狀態逐條打,除了白名單(登入頁、健康檢查、純 UI 元件 js)外,不得有任何一條回 200
  L6 原始碼掃描:沒有 ALLOC_USERS / alloc_user / locked 免密碼分支 / 寫死金鑰字樣
  對照:一般帳號(admin/manager/editor/viewer + 密碼)照常登入。
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BACKEND = os.path.normpath(os.path.join(HERE, '..', 'flask_backend'))
OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\刪免密碼帳號_自驗'
os.makedirs(OUT, exist_ok=True)
RES = []
OLD_KEY = 'smartpn-allocation-demo-key'


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:400]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:400]))


def main():
    import sqlite3
    from playwright.sync_api import sync_playwright
    from rehearsal import Rehearsal
    with Rehearsal() as rh, sync_playwright() as p:
        base, dbp = rh.base, rh.db
        # 讓『演練複本』帶著這輪的庫變更(migration 已在 Rehearsal 起站時跑過)
        br = p.chromium.launch()

        def api(pg, m, path, body=None):
            return pg.evaluate("""async([m,p,b])=>{const r=await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined});
                let j=null;try{j=await r.json()}catch(e){} return {s:r.status,j:j}}""", [m, path, body])

        def fresh():
            pg = br.new_page(viewport={'width': 1300, 'height': 800})
            pg.goto(base + '/login')
            return pg
        con = sqlite3.connect('file:' + dbp.replace(chr(92), '/') + '?mode=ro', uri=True)
        # L1
        left = con.execute("SELECT username FROM sys_users WHERE username IN ('tongcai','dianno','dacu')").fetchall()
        # ★2026-10-09 遷移規格(舊系統遷移範圍與帳號 條 16、驗收 (m)):這三個帳號遷移後以 viewer(read_only)存在,
        #   有密碼雜湊、強制首次改密碼;★仍然不得是免密碼帳號。庫裡沒有(未遷移的站)也算過。
        _rows = con.execute("SELECT username, role, password_hash, must_change_password FROM sys_users WHERE username IN ('tongcai','dianno','dacu')").fetchall()
        ck('L1a', '三個帳號:不在庫裡,或(遷移後)是 read_only、有密碼雜湊、強制改密碼 —— 不得是免密碼帳號',
           all(r[1] == 'read_only' and (r[2] or '') != '' and r[3] == 1 for r in _rows), _rows)
        codes = {}
        for nm in ('tongcai', 'dianno', 'dacu'):
            pg = fresh()
            r1 = api(pg, 'POST', '/api/login', {'username': nm, 'password': ''})
            r2 = api(pg, 'POST', '/api/login', {'username': nm})
            r3 = api(pg, 'POST', '/api/login', {'username': nm, 'password': nm})
            after = api(pg, 'GET', '/api/ie_model_list')
            codes[nm] = (r1['s'], r2['s'], r3['s'], after['s'])
            pg.close()
        # 空密碼 / 不給密碼 ⇒ 401(沒有免密碼);庫裡有帳號時,「密碼 = 帳號名」是遷移的預設密碼 ⇒ 登得進去但被迫先改密碼(其餘 API 一律 403);
        #   庫裡沒有帳號時 ⇒ 全部 401。
        _exist = bool(_rows)
        ck('L1b', '三個帳號:空密碼 / 不給密碼一律 401;密碼=帳號名(遷移預設)只能進到「必須改密碼」(之後其他功能 403),不得直接用',
           all((v[0], v[1]) == (401, 401) and ((v[2], v[3]) == (200, 403) if _exist else (v[2], v[3]) == (401, 401)) for v in codes.values()), codes)
        pg = fresh()
        pg.locator('#username').fill('tongcai')
        pg.keyboard.press('Enter')
        pg.wait_for_timeout(1500)
        pg.screenshot(path=os.path.join(OUT, 'i1_只輸入tongcai帳號名_登不進去.png'))
        ck('L1c', '真畫面:登入頁只打 tongcai、不給密碼按 Enter → 還留在登入頁', '/login' in pg.url, pg.url)
        pg.close()
        # L2
        pg = fresh()
        r = {u: api(pg, 'POST', '/api/allocation/login', {'username': u}) for u in ('jim', 'tongcai', 'dianno', 'dacu')}
        after = api(pg, 'GET', '/api/ie_model_list')['s']
        ck('L2', '舊入口 /api/allocation/login(輸入帳號名即登入)不存在:四個名字都沒登進去,之後仍未登入', all(v['s'] in (401, 404, 405) for v in r.values()) and after == 401, ({k: v['s'] for k, v in r.items()}, after))
        pg.close()
        # L3 偽造 session
        from flask import Flask
        from flask.sessions import SecureCookieSessionInterface
        fa = Flask('x')
        fa.secret_key = OLD_KEY
        forged = SecureCookieSessionInterface().get_signing_serializer(fa).dumps({'user_id': 1, 'must_change': False})
        forged_admin = SecureCookieSessionInterface().get_signing_serializer(fa).dumps({'user_id': con.execute("SELECT id FROM sys_users WHERE username='admin'").fetchone()[0]})
        con.close()      # 不關的話 Windows 刪不掉演練複本
        ctx = br.new_context()
        ctx.add_cookies([{'name': 'session', 'value': forged_admin, 'url': base}])
        pg = ctx.new_page()
        pg.goto(base + '/login')
        r = api(pg, 'GET', '/api/users')
        r2 = api(pg, 'GET', '/api/me')
        ck('L3', '用舊的寫死金鑰簽「我是 admin」的偽造 session → 被拒(/api/users 不得 200、/api/me 不得認得)', r['s'] != 200 and not (r2['j'] or {}).get('user'), (r['s'], r2['j']))
        ctx.close()
        # L4 靜態檔
        leaks = {}
        for path in ('/flask_backend/app.py', '/flask_backend/database.py', '/flask_backend/data/atlas.db', '/flask_backend/data/.secret_key',
                     '/flask_backend/update_source.json', '/flask_backend/backup_target.json', '/00_HANDOFF/MACHINES.md', '/package.json', '/CLAUDE.md', '/tools/rehearsal.py'):
            pg = fresh()
            r = pg.evaluate("async(p)=>{const r=await fetch(p,{redirect:'manual'});return r.status}", path)
            leaks[path] = r
            pg.close()
        ck('L4a', '不登入就下載程式原始碼 / 資料庫 / 設定檔 / 文件 → 全部拿不到(不得 200)', all(v != 200 for v in leaks.values()), {k: v for k, v in leaks.items() if v == 200})
        pe = fresh()
        pe.locator('#username').fill('editor')
        pe.locator('#password').fill('sim2026')
        pe.keyboard.press('Enter')
        pe.wait_for_url(re.compile(r'/app'), timeout=15000)
        r = {path: pe.evaluate("async(p)=>{const r=await fetch(p);return r.status}", path) for path in ('/flask_backend/app.py', '/flask_backend/data/atlas.db', '/flask_backend/update_source.json')}
        ck('L4b', '已登入的 editor 也拿不到程式原始碼 / 資料庫 / 設定檔', all(v != 200 for v in r.values()), r)
        pg = fresh()
        ck('L4c', '登入頁本身與純 UI 元件 js 仍正常(登入頁 200、/atlas_dialog.js 200)', pg.evaluate("async()=>[(await fetch('/login.html')).status,(await fetch('/atlas_dialog.js')).status]") == [200, 200], '')
        pg.close()
        # L5 路由掃描(行程內,不帶登入狀態)
        import subprocess, json as _json
        code = (
            "import os,sys,re,json\n"
            "sys.path.insert(0,%r)\n"
            "import app as A\n"
            "cl=A.app.test_client()\n"
            "open_ok=set(A._OPEN_PATHS)|{'/login','/login.html'}\n"
            "bad=[];n=0\n"
            "for rule in A.app.url_map.iter_rules():\n"
            "    if rule.endpoint=='static': continue\n"
            "    path=re.sub(r'<[^>]+>','1',rule.rule)\n"
            "    for m in rule.methods & {'GET','POST','PUT','DELETE'}:\n"
            "        n+=1\n"
            "        resp=cl.get(path) if m=='GET' else getattr(cl,m.lower())(path,json={})\n"
            "        if resp.status_code==200 and path not in open_ok: bad.append([m,path])\n"
            "print('@@'+json.dumps({'n':n,'bad':bad,'open':sorted(open_ok)}))\n") % BACKEND
        pr = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace',
                            env=dict(os.environ, ATLAS_DB=dbp, PYTHONIOENCODING='utf-8'), timeout=300)
        line = [l for l in pr.stdout.splitlines() if l.startswith('@@')]
        sc = _json.loads(line[0][2:]) if line else {'n': 0, 'bad': ['掃描程式沒有輸出:' + pr.stderr[-300:]], 'open': []}
        n, bad, open_ok = sc['n'], sc['bad'], set(sc['open'])
        ck('L5', '不帶任何登入狀態逐條打全部路由(%d 個路由×方法):白名單以外沒有任何一條回 200' % n, n > 100 and not bad, bad[:12])
        # 白名單裡的內容也印出來讓人看得出沒有資料
        print('   白名單(不登入可 200 的):', sorted(open_ok))
        # L6 原始碼掃描
        src = open(os.path.join(BACKEND, 'app.py'), encoding='utf-8').read()
        dbs = open(os.path.join(BACKEND, 'database.py'), encoding='utf-8').read()
        code_only = lambda t: '\n'.join(l for l in t.splitlines() if not l.strip().startswith('#'))
        pats = {'ALLOC_USERS': code_only(src), 'alloc_user': code_only(src), OLD_KEY: code_only(src),
                "'tongcai'/'dianno'/'dacu' 當帳號名": code_only(src) + code_only(dbs)}
        hits = {k: len(re.findall(re.escape(k), v)) for k, v in pats.items() if not k.startswith("'tongcai'")}
        hits["'tongcai'/'dianno'/'dacu' 當帳號名"] = len(re.findall(r"['\"](tongcai|dianno|dacu)['\"]", pats["'tongcai'/'dianno'/'dacu' 當帳號名"]))
        ck('L6a', '原始碼(非註解)裡沒有 ALLOC_USERS / alloc_user / 寫死金鑰 / 三個免密碼帳號名', all(v == 0 for v in hits.values()), hits)
        vl = dbs[dbs.index('def verify_login'):dbs.index('def get_user_by_id')]
        ck('L6b', 'verify_login 裡沒有「locked 帳號免密碼」分支(locked 的帳號一律拒絕登入)', 'no password required' not in vl and re.search(r"if row\['locked'\]:\s*(#[^\n]*\s*)*return None", vl) is not None, '')
        # 對照:一般帳號照常
        ok = {}
        for u in ('admin', 'manager', 'editor', 'viewer'):
            pg = fresh()
            ok[u] = (api(pg, 'POST', '/api/login', {'username': u, 'password': 'sim2026'})['s'], api(pg, 'POST', '/api/login', {'username': u, 'password': 'wrong-pass'})['s'])
            pg.close()
        ck('L7', '一般帳號照常:密碼對 → 200、密碼錯 → 401', all(v == (200, 401) for v in ok.values()), ok)
        pa = fresh()
        pa.locator('#username').fill('manager')
        pa.locator('#password').fill('sim2026')
        pa.keyboard.press('Enter')
        pa.wait_for_url(re.compile(r'/app'), timeout=15000)
        pa.wait_for_load_state('networkidle')
        pa.screenshot(path=os.path.join(OUT, 'i2_一般帳號manager照常登入.png'))
        ck('L8', '真畫面:manager 帶密碼照常登入進得了系統', '/app' in pa.url, pa.url)
        br.close()
    ck('z', '演練複本用完已刪', not os.path.exists(rh.dir), rh.dir)
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('免密碼路徑全面檢查:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
