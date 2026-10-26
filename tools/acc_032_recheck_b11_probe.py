# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 11 批:第 160~165 條(10_SPEC 31-3 功能 01 / 02 / 03 / 05 / 06 / 07)要開瀏覽器的那一趟,先量好落檔,判定段(acc_032_recheck_b11.py)再讀。

照各條【驗收】欄字面,在真的那一頁上照人的動線走(右鍵 / 按鈕 / 對話框),量畫面與回頭查庫:
  功能 01:manager 列表頁按【新增鞋型】填名 → 列表 / 重整 / ob_header;editor 看不看得到那顆鈕 + 直打 /api/ie/create_record
  功能 02:manager 右鍵【在此鞋型新增 Model】填名 → 列表 / 重整 / model 列數;同名再建一次
  功能 03:manager 右鍵【新增 ART】→ 列表 / 重整 / ob_articles.model_id;不指定 Model 直打那一支
  功能 05:manager 右鍵【批次移轉 ART】→ 落到哪一頁、那一頁有沒有【勾 N 個】;再照驗收欄的判準量 transfer_art 的回應與兩邊歸屬、model_ie_process
  功能 06:manager 右鍵【分派】→ 分派框清單逐行取帳號逐字比;打不在清單裡的帳號;打清單內的帳號;回頭查 ie_assignments
  功能 07:manager 右鍵【Model 管理】→ /models 改鍵 → 列表那一格 / 重整 / model 該列;model_ie_process 一格不變
沙盒:HEAD 的 git archive 樹複本(產品碼與 HEAD 相同的既有 b09_tree_<sha> 就沿用,不另建一棵)+ station.db 線上複本 + 沙盒內自建帳號(密碼每趟隨機、不落檔)。
5140 本體、產品樹、DC 的 3_過程 一律不寫。★不截圖、落檔只記數字 / 布林 / 我自己建的名字(庫複本裡的鞋名、ART 名、帳號名一律不落檔)。
用法:python tools/acc_032_recheck_b11_probe.py func
"""
import hashlib
import http.cookiejar
import io
import json
import os
import random
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b09 as B9            # noqa: E402  只借 tree()

DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
LIVE = r'D:\smartpn-station\station.db'
PY = sys.executable
PW = secrets.token_urlsafe(18)          # 沙盒自建帳號的密碼:每趟隨機,不落檔(往來 041)
R = '%04d' % random.randint(0, 9999)
# (帳號, 顯示名, 角色);兩個 editor 帳號刻意一個是另一個的前綴(功能 06 ① 逐字比 vs in 的選別度,C-848 踩過)
USERS = [('b11_mgr', 'B11經理', 'manager'), ('b11_ed', 'B11編輯甲', 'data_entry'), ('b11_ed2', 'B11編輯乙', 'data_entry'),
         ('b11_adm', 'B11管理', 'admin'), ('b11_view', 'B11檢視', 'read_only')]
NM_SHOE = 'B11新鞋型' + R
NM_MODEL = 'B11MK' + R
NM_ART = 'B11ART' + R
NM_ART2 = 'B11ARTX' + R
NM_KEY7 = 'B11改鍵' + R


def git(*a):
    r = subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', 'replace').strip()


def head():
    return git('rev-parse', '--short', 'HEAD')[1]


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def pick_tree():
    """產品碼(tools/ 以外)與 HEAD 相同的既有 b09_tree_<sha> 就沿用;沒有才照 B9.tree(HEAD) 建。"""
    h = head()
    for d in sorted(os.listdir(BOX)):
        if d.startswith('b09_tree_') and os.path.isfile(os.path.join(BOX, d, '.b09_ok')):
            s = d[len('b09_tree_'):]
            rc, out = git('diff', '--name-only', s, 'HEAD', '--', '.', ':!tools')
            if rc == 0 and out == '':
                return os.path.join(BOX, d), s, h
    return B9.tree(h), h, h


MK = r'''
import os, sys
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate, sqlite3
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
pw = os.environ['B11_PW']
for u, d, r in %(users)r:
    x = db.create_user(u, d, r, pw)
    assert x.get('ok'), x
print('USERS_OK')
'''


class Srv:
    def __init__(self, root, port):
        self.port, self.base, self.root = port, 'http://127.0.0.1:%d' % port, root
        self.tmp = tempfile.mkdtemp(prefix='b11_func_%d_' % port, dir=BOX)
        self.db = os.path.join(self.tmp, 'sbx.db')
        s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
        d0 = sqlite3.connect(self.db)
        s0.backup(d0)
        d0.close()
        s0.close()
        self.bk, self.share = os.path.join(self.tmp, 'bk'), os.path.join(self.tmp, 'share')
        os.makedirs(self.bk)
        os.makedirs(self.share)
        env = dict(os.environ, ATLAS_DB=self.db, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8',
                   ATLAS_BACKUP_DIR=self.bk, ATLAS_BACKUP_SHARE=self.share, B11_PW=PW, TEMP=self.tmp, TMP=self.tmp)
        env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
        mk = subprocess.run([PY, '-c', MK % {'fb': os.path.join(root, 'flask_backend'), 'db': self.db, 'users': USERS}],
                            capture_output=True, encoding='utf-8', errors='replace', env=env)
        assert 'USERS_OK' in mk.stdout, (mk.stdout[-400:], mk.stderr[-1200:])
        env['ATLAS_PORT'] = str(port)
        self.logp = os.path.join(self.tmp, 'srv.log')
        self.log = open(self.logp, 'w', encoding='utf-8', errors='replace')
        self.p = subprocess.Popen([PY, '-u', 'serve.py'], cwd=os.path.join(root, 'flask_backend'), env=env,
                                  stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(160):
            if self.p.poll() is not None:
                raise SystemExit('沙盒服務起不來(rc=%s),log %s' % (self.p.returncode, self.logp))
            try:
                urllib.request.urlopen(self.base + '/api/health', timeout=2).read()
                return
            except Exception:
                time.sleep(0.5)
        raise SystemExit('沙盒服務 80 秒沒起來')

    def stop(self):
        try:
            self.p.kill()
            self.p.wait(timeout=30)
        except Exception:
            pass
        self.log.close()


def q(db, sql, *a):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    try:
        return [dict(x) for x in c.execute(sql, a)]
    finally:
        c.close()


def one(db, sql, *a):
    r = q(db, sql, *a)
    return list(r[0].values())[0] if r else None


def mip_fp(db, mid):
    """model_ie_process 掛該 model 的(列數, 逐格 sha256 前 16)—— 逐格 = 整列(含 id)照 id 排序。"""
    c = sqlite3.connect(db)
    try:
        rows = c.execute('SELECT * FROM model_ie_process WHERE model_id=? ORDER BY id', (mid,)).fetchall()
    finally:
        c.close()
    return [len(rows), hashlib.sha256(repr(rows).encode('utf-8')).hexdigest()[:16]]


class Net:
    """/api 的回應(method, path, status);reset() 起算。"""
    def __init__(self, pg):
        self.res = []
        pg.on('response', lambda r: self.res.append((r.request.method, r.url.split('://', 1)[-1].split('/', 1)[-1].split('?')[0], r.status))
              if '/api/' in r.url else None)

    def reset(self):
        self.res = []

    def writes(self):
        return [list(x) for x in self.res if x[0] != 'GET']


def login(br, srv, user):
    ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
    pg = ctx.new_page()
    pg.goto(srv.base + '/login')
    st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                     [user, PW])
    assert st == 200, (user, st)
    return ctx, pg, st


def open_list(pg, srv):
    pg.goto(srv.base + '/ie-list', wait_until='networkidle')
    try:
        pg.wait_for_selector('#grid tr.mrow', timeout=20000)
    except Exception:
        pass
    pg.wait_for_timeout(1200)


def grid_has_text(pg, text):
    return pg.evaluate("(t)=>[...document.querySelectorAll('#grid td')].filter(td=>td.textContent.trim()===t).length", text)


def dlg_fill_ok(pg, value, wait_api=None, timeout=15000):
    """對話框輸入框填 value 按確定。wait_api = 子字串 ⇒ 等那一支回應,回 status;否則回 None。"""
    pg.wait_for_selector('#atlas-dlg-input', timeout=timeout)
    pg.fill('#atlas-dlg-input', value)
    if wait_api:
        try:
            with pg.expect_response(lambda r: wait_api in r.url and r.request.method != 'GET', timeout=timeout) as ri:
                pg.click('#atlas-dlg-ok')
            st = ri.value.status
        except Exception as e:
            st = 'EXC %s' % type(e).__name__
        pg.wait_for_timeout(1500)
        return st
    pg.click('#atlas-dlg-ok')
    pg.wait_for_timeout(1500)
    return None


def ctx_open(pg, sel):
    """對那一列按右鍵,回選單裡的項目 id 清單。"""
    pg.locator(sel).first.scroll_into_view_if_needed()
    pg.locator(sel).first.dispatch_event('contextmenu', {'clientX': 400, 'clientY': 300, 'bubbles': True})
    pg.wait_for_timeout(500)
    return pg.evaluate("()=>[...document.querySelectorAll('#ctx > div')].map(d=>({id:d.id, cls:d.className}))")


def msg_text(pg):
    return pg.evaluate("()=>{const m=document.getElementById('msg'); return m? [m.textContent, m.className] : null;}")


def pick_models(db):
    """A:有 ≥2 個 ART、IE 本體 > 0 列、那幾個 header 都沒被分派(transfer 抽離不會撞 ASSIGNED_ART_REMOVE)、沒有鎖定的 model;
    C:另一顆 IE 本體 > 0 列的 model(改鍵用)。只回 id 與數字。"""
    A = q(db, '''SELECT m.id, COUNT(a.id) n, (SELECT COUNT(*) FROM model_ie_process p WHERE p.model_id=m.id) rows
                 FROM model m JOIN ob_articles a ON a.model_id=m.id
                 WHERE NOT EXISTS (SELECT 1 FROM ie_assignments s WHERE s.header_id=a.header_id)
                 GROUP BY m.id HAVING n>=2 AND rows>0 ORDER BY rows DESC, m.id LIMIT 1''')
    a = A[0] if A else None
    C = q(db, '''SELECT m.id, (SELECT COUNT(*) FROM model_ie_process p WHERE p.model_id=m.id) rows FROM model m
                 WHERE m.id<>? AND (SELECT COUNT(*) FROM model_ie_process p WHERE p.model_id=m.id)>0 ORDER BY rows, m.id LIMIT 1''',
          a['id'] if a else -1)
    return a, (C[0] if C else None)


def func():
    from playwright.sync_api import sync_playwright
    out = {'HEAD': head(), 'live_sha_前': sha(LIVE)[:16], '我建的名字': {'鞋型': NM_SHOE, 'Model': NM_MODEL, 'ART': NM_ART, 'ART 不指定 Model': NM_ART2, '改鍵': NM_KEY7},
           '帳號': [(u, d, r) for u, d, r in USERS]}
    t, tsha, h = pick_tree()
    out['樹'] = {'路徑': t, '那一棵的 sha': tsha, 'HEAD': h, '沿用既有': tsha != h}
    srv = Srv(t, 5991)
    db = srv.db
    out['庫複本 sha256 前 16(起站後、動手前)'] = sha(db)[:16]
    try:
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            # ═══ 功能 01 ═══
            F = out.setdefault('功能01', {})
            ctx, pg, st = login(br, srv, 'b11_mgr')
            F['manager 登入'] = st
            net = Net(pg)
            open_list(pg, srv)
            F['開頁 URL'] = pg.evaluate('location.pathname')
            F['列數_前'] = pg.evaluate("document.querySelectorAll('#grid tr').length")
            F['ob_header 列數_前'] = one(db, 'SELECT COUNT(*) FROM ob_header')
            F['鈕 manager 看得見'] = pg.evaluate("(()=>{const b=document.getElementById('btn-new-shoe'); return !!b && getComputedStyle(b).display!=='none' && b.offsetParent!==null;})()")
            net.reset()
            pg.click('#btn-new-shoe')
            dlg_fill_ok(pg, NM_SHOE)
            F['按完寫入請求'] = net.writes()
            F['按完 #msg'] = msg_text(pg)
            F['按完列表格子逐字等於名字的格數'] = grid_has_text(pg, NM_SHOE)
            F['列數_按完'] = pg.evaluate("document.querySelectorAll('#grid tr').length")
            open_list(pg, srv)
            F['重整後列表格子逐字等於名字的格數'] = grid_has_text(pg, NM_SHOE)
            F['ob_header 列數_後'] = one(db, 'SELECT COUNT(*) FROM ob_header')
            F['ob_header model_name 逐字等於名字的列數'] = one(db, 'SELECT COUNT(*) FROM ob_header WHERE model_name=?', NM_SHOE)
            F['ob_header 有沒有 name 這一欄'] = any(r['name'] == 'name' for r in q(db, 'PRAGMA table_info(ob_header)'))
            ctx.close()
            ctx, pg, st = login(br, srv, 'b11_ed')
            F['editor 登入'] = st
            open_list(pg, srv)
            F['鈕 editor:節點在'] = pg.evaluate("!!document.getElementById('btn-new-shoe')")
            F['鈕 editor:看得見'] = pg.evaluate("(()=>{const b=document.getElementById('btn-new-shoe'); return !!b && getComputedStyle(b).display!=='none' && b.offsetParent!==null;})()")
            n0 = one(db, 'SELECT COUNT(*) FROM ob_header')
            F['editor 直打 create_record'] = pg.evaluate("""async ()=>{ const r=await fetch('/api/ie/create_record',{method:'POST',headers:{'Content-Type':'application/json'},
                  body:JSON.stringify({art:'B11直打ART""" + R + """',model_name:'B11直打""" + R + """',eolr:120})}); let j=null; try{ j=await r.json(); }catch(e){} return [r.status, j && j.ok]; }""")
            F['editor 直打前後 ob_header 列數'] = [n0, one(db, 'SELECT COUNT(*) FROM ob_header')]
            ctx.close()

            A, C = pick_models(db)
            out['挑的 model'] = {'A(移出)': A, 'C(改鍵)': C}
            # ═══ 功能 02 ═══
            F = out.setdefault('功能02', {})
            ctx, pg, st = login(br, srv, 'b11_mgr')
            net = Net(pg)
            open_list(pg, srv)
            selA = '#grid tr.mrow[data-model="%s"]' % A['id']
            F['右鍵那一列在'] = pg.locator(selA).count()
            F['右鍵選單項'] = [x['id'] for x in ctx_open(pg, selA)]
            m0 = one(db, 'SELECT COUNT(*) FROM model')
            net.reset()
            pg.click('#ctx-newmodel')
            F['建 Model 回應'] = dlg_fill_ok(pg, NM_MODEL, wait_api='/api/model/create')
            F['寫入請求'] = net.writes()
            F['model 列數_前後'] = [m0, one(db, 'SELECT COUNT(*) FROM model')]
            mid = one(db, 'SELECT id FROM model WHERE model_key=?', NM_MODEL)
            F['新 model id'] = mid
            shoeA = pg.evaluate("(s)=>{const t=document.querySelector(s); return t? t.dataset.shoe : null;}", selA)
            F['列表:新 Model 那一列在、且在同一個鞋型底下'] = pg.evaluate("(a)=>{const t=document.querySelector('#grid tr.mrow[data-key=\"'+a[0]+'\"]'); return t? [true, t.dataset.shoe===a[1]] : [false, null];}", [NM_MODEL, shoeA])
            F['新 model 的 display_name = 右鍵那一列的鞋型'] = (one(db, 'SELECT display_name FROM model WHERE id=?', mid) == shoeA) if mid else None
            open_list(pg, srv)
            F['重整後:新 Model 那一列在、且在同一個鞋型底下'] = pg.evaluate("(a)=>{const t=document.querySelector('#grid tr.mrow[data-key=\"'+a[0]+'\"]'); return t? [true, t.dataset.shoe===a[1]] : [false, null];}", [NM_MODEL, shoeA])
            m1 = one(db, 'SELECT COUNT(*) FROM model')
            ctx_open(pg, selA)
            net.reset()
            pg.click('#ctx-newmodel')
            F['同名再建 回應'] = dlg_fill_ok(pg, NM_MODEL, wait_api='/api/model/create')
            F['同名再建 #msg class'] = (msg_text(pg) or [None, None])[1]
            F['同名再建 model 列數_前後'] = [m1, one(db, 'SELECT COUNT(*) FROM model')]
            F['同名的 model 列數'] = one(db, 'SELECT COUNT(*) FROM model WHERE model_key=?', NM_MODEL)
            # ═══ 功能 03 ═══
            F = out.setdefault('功能03', {})
            selB = '#grid tr.mrow[data-model="%s"]' % mid
            open_list(pg, srv)
            F['右鍵那一列在'] = pg.locator(selB).count()
            F['右鍵選單項'] = [x['id'] for x in ctx_open(pg, selB)]
            a0 = one(db, 'SELECT COUNT(*) FROM ob_articles')
            net.reset()
            pg.click('#ctx-addart')
            F['新增 ART 回應'] = dlg_fill_ok(pg, NM_ART, wait_api='/add_art')
            F['寫入請求'] = net.writes()
            F['ob_articles 列數_前後'] = [a0, one(db, 'SELECT COUNT(*) FROM ob_articles')]
            F['ob_articles 該 ART 的 model_id'] = [r['model_id'] for r in q(db, 'SELECT model_id FROM ob_articles WHERE art=?', NM_ART)]
            F['這顆 Model id'] = mid
            F['列表:該 Model 那一列的 ART 格含這個 ART'] = pg.evaluate("(a)=>{const t=document.querySelector('#grid tr.mrow[data-model=\"'+a[0]+'\"]'); return t? (t.dataset.art||'').split(',').indexOf(a[1])>=0 : null;}", [mid, NM_ART])
            open_list(pg, srv)
            F['重整後:該 Model 那一列的 ART 格含這個 ART'] = pg.evaluate("(a)=>{const t=document.querySelector('#grid tr.mrow[data-model=\"'+a[0]+'\"]'); return t? (t.dataset.art||'').split(',').indexOf(a[1])>=0 : null;}", [mid, NM_ART])
            a1 = one(db, 'SELECT COUNT(*) FROM ob_articles')
            F['不指定 Model 直打'] = pg.evaluate("""async (a)=>{ const o={};
                for (const u of ['/api/model/0/add_art','/api/model/add_art','/api/model//add_art']) {
                  const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({art:a})});
                  let j=null; try{ j=await r.json(); }catch(e){} o[u]=[r.status, j && j.ok]; }
                return o; }""", NM_ART2)
            F['直打前後 ob_articles 列數'] = [a1, one(db, 'SELECT COUNT(*) FROM ob_articles')]
            F['直打那個 ART 在 ob_articles 的列數'] = one(db, 'SELECT COUNT(*) FROM ob_articles WHERE art=?', NM_ART2)
            # ═══ 功能 05 ═══
            F = out.setdefault('功能05', {})
            open_list(pg, srv)
            F['右鍵選單項(A)'] = [x['id'] for x in ctx_open(pg, selA)]
            if pg.locator('#ctx-transfer').count():
                pg.click('#ctx-transfer')
                pg.wait_for_load_state('networkidle')
                pg.wait_for_timeout(1500)
            F['按下去之後落在'] = pg.evaluate('location.pathname + location.hash').replace(str(A['id']), '<A>')
            F['那一頁可勾的框(checkbox)數'] = pg.evaluate("document.querySelectorAll('input[type=checkbox]').length")
            F['那一頁 id / class 含 transfer 的節點數'] = pg.evaluate("document.querySelectorAll('[id*=transfer],[class*=transfer]').length")
            F['那一頁 A 那一塊在'] = pg.evaluate("(a)=>!!document.querySelector('.model[data-model=\"'+a+'\"]')", A['id'])
            F['那一頁【移轉 / 搬】字樣的按鈕數'] = pg.evaluate("[...document.querySelectorAll('button')].filter(b=>/移轉|搬|transfer/i.test(b.textContent)).length")
            arts = [r['art'] for r in q(db, 'SELECT art FROM ob_articles WHERE model_id=? ORDER BY id LIMIT 2', A['id'])]
            items = [{'art': r['art'], 'header_id': r['header_id']} for r in q(db, 'SELECT art, header_id FROM ob_articles WHERE model_id=? ORDER BY id LIMIT 2', A['id'])]
            fpA0, fpB0 = mip_fp(db, A['id']), mip_fp(db, mid)
            nA0 = one(db, 'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', A['id'])
            nB0 = one(db, 'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', mid)
            r5 = pg.evaluate("""async (a)=>{ const r=await fetch('/api/ie/transfer_art',{method:'POST',headers:{'Content-Type':'application/json'},
                  body:JSON.stringify({items:a[0],to_model_id:a[1]})}); let j=null; try{ j=await r.json(); }catch(e){}
                  const num={}; if(j && typeof j==='object'){ for(const k in j){ if(typeof j[k]==='number'||typeof j[k]==='boolean') num[k]=j[k]; else if(Array.isArray(j[k])) num[k+'.length']=j[k].length; } }
                  return [r.status, num, j? Object.keys(j) : null]; }""", [items, mid])
            F['照判準直打 transfer_art(勾 2 個)'] = {'勾的筆數': len(items), 'status': r5[0], '回應裡的數字格': r5[1], '回應鍵': r5[2]}
            F['ob_articles A / B 列數_前後'] = [[nA0, nB0], [one(db, 'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', A['id']), one(db, 'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', mid)]]
            pg.goto(srv.base + '/models', wait_until='networkidle')
            pg.wait_for_timeout(1500)
            F['重整後 /models:那 2 個在 B 底下 / 在 A 底下'] = pg.evaluate("""(a)=>{ const chips=m=>[...document.querySelectorAll('.model[data-model="'+m+'"] .chip')].map(c=>c.firstChild? c.firstChild.textContent.trim() : '');
                  const b=chips(a[1]), x=chips(a[2]); return [a[0].filter(t=>b.indexOf(t)>=0).length, a[0].filter(t=>x.indexOf(t)>=0).length]; }""", [arts, mid, A['id']])
            F['model_ie_process A / B(列數, 逐格 sha)_前後'] = [[fpA0, fpB0], [mip_fp(db, A['id']), mip_fp(db, mid)]]
            # ═══ 功能 06 ═══
            F = out.setdefault('功能06', {})
            open_list(pg, srv)
            items6 = ctx_open(pg, selB)
            F['右鍵選單項(B)'] = items6
            eds = sorted(r['username'] for r in q(db, "SELECT username FROM sys_users WHERE role='data_entry' AND COALESCE(active,1)<>0"))
            non = sorted(r['username'] for r in q(db, "SELECT username FROM sys_users WHERE role<>'data_entry' OR COALESCE(active,1)=0"))
            dis = [x for x in items6 if x['id'] == 'ctx-assign' and 'disabled' in (x['cls'] or '')]
            F['分派那一項是 disabled'] = bool(dis)
            hids = [r['id'] for r in q(db, 'SELECT id FROM ob_header WHERE id IN (SELECT header_id FROM ob_articles WHERE model_id=?)', mid)]
            if pg.locator('#ctx-assign').count() and not dis:
                pg.click('#ctx-assign')
                pg.wait_for_selector('#atlas-dlg-hint', timeout=15000)
                lst = pg.evaluate("""(a)=>{ const t=document.getElementById('atlas-dlg-hint').textContent;
                      const L=t.split('\\n').map(s=>{ const m=s.match(/^\\s+(\\S+?)（/); return m? m[1] : null; }).filter(x=>x);
                      const eds=a[0], non=a[1];
                      return {'清單行數': L.length, '庫裡 editor 帳號數': eds.length,
                              '逐字比:清單 = 庫裡 editor 集合': JSON.stringify([...L].sort())===JSON.stringify(eds),
                              '清單裡非 editor 帳號數(逐字比)': L.filter(u=>non.indexOf(u)>=0).length,
                              '清單裡不在庫裡的帳號數': L.filter(u=>eds.indexOf(u)<0 && non.indexOf(u)<0).length,
                              '我的帳號在清單(逐字)': ['b11_ed','b11_ed2','b11_mgr','b11_adm','b11_view'].map(u=>[u, L.indexOf(u)>=0]),
                              '用 in 比會誤中的(b11_ed 在 b11_ed2 字串裡)': t.indexOf('b11_ed')>=0 && L.filter(u=>u==='b11_ed').length===1}; }""", [eds, non])
                F['① 分派框清單'] = lst
                net.reset()
                pg.fill('#atlas-dlg-input', 'b11_nouser' + R)
                pg.click('#atlas-dlg-ok')
                pg.wait_for_timeout(1200)
                F['② 打不在清單裡的帳號:框仍開著 / 錯誤字不空 / assign POST 筆數'] = [
                    pg.evaluate("!!document.getElementById('atlas-dlg')"),
                    pg.evaluate("(document.getElementById('atlas-dlg-err')||{}).textContent? true : false"),
                    len([x for x in net.writes() if x[1].endswith('/assign')])]
                a6_0 = q(db, 'SELECT COUNT(*) n FROM ie_assignments')[0]['n']
                st6 = dlg_fill_ok(pg, 'b11_ed', wait_api='/assign')
                m6 = msg_text(pg) or ['', '']
                F['③ 打清單內的帳號:回應 / #msg 含顯示名 / #msg class'] = [st6, 'B11編輯甲' in (m6[0] or ''), m6[1]]
                uid = one(db, "SELECT id FROM sys_users WHERE username='b11_ed'")
                F['④ ie_assignments 該 (header, b11_ed) 列在'] = {str(hh): one(db, 'SELECT COUNT(*) FROM ie_assignments WHERE header_id=? AND user_id=?', hh, uid) for hh in hids}
                F['④ ie_assignments 總列數_前後'] = [a6_0, q(db, 'SELECT COUNT(*) n FROM ie_assignments')[0]['n']]
            F['B 的 header 數'] = len(hids)
            # ═══ 功能 07 ═══
            F = out.setdefault('功能07', {})
            open_list(pg, srv)
            selC = '#grid tr.mrow[data-model="%s"]' % C['id']
            F['右鍵選單項(C)'] = [x['id'] for x in ctx_open(pg, selC)]
            fpC0 = mip_fp(db, C['id'])
            if pg.locator('#ctx-manage').count():
                pg.click('#ctx-manage')
                pg.wait_for_load_state('networkidle')
                pg.wait_for_timeout(1500)
            F['按下去之後落在'] = pg.evaluate('location.pathname + location.hash').replace(str(C['id']), '<C>')
            btn = pg.locator('.model[data-model="%s"] button' % C['id'], has_text='改鍵')
            F['那一頁 C 那一塊的【改鍵】鈕數'] = btn.count()
            if btn.count():
                btn.first.click()
                F['改鍵 回應'] = dlg_fill_ok(pg, NM_KEY7, wait_api='/api/model/')
            F['model 該列 model_key 逐字 = 新名'] = one(db, 'SELECT model_key FROM model WHERE id=?', C['id']) == NM_KEY7
            F['model 有沒有 name 這一欄'] = any(r['name'] == 'name' for r in q(db, 'PRAGMA table_info(model)'))
            open_list(pg, srv)
            F['列表那一格(td.mk)逐字 = 新名'] = pg.evaluate("(a)=>{const t=document.querySelector('#grid tr.mrow[data-model=\"'+a[0]+'\"] td.mk'); return t? t.textContent.trim()===a[1] : null;}", [C['id'], NM_KEY7])
            pg.reload(wait_until='networkidle')
            pg.wait_for_timeout(1500)
            F['重整後列表那一格逐字 = 新名'] = pg.evaluate("(a)=>{const t=document.querySelector('#grid tr.mrow[data-model=\"'+a[0]+'\"] td.mk'); return t? t.textContent.trim()===a[1] : null;}", [C['id'], NM_KEY7])
            F['model_ie_process C(列數, 逐格 sha)_前後'] = [fpC0, mip_fp(db, C['id'])]
            ctx.close()
            br.close()
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1500:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    p = os.path.join(BOX, 'b11_func.json')
    io.open(p, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:6000])
    return 0 if '錯' not in out else 1


if __name__ == '__main__':
    sys.exit({'func': func}[sys.argv[1]]())
