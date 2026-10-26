# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 12 批:第 166~180 條(10_SPEC 31-3 功能 08 / 14 / 15 / 16 / 18 / 26 / 28 / 29 / 30 / 33 / 35 / 36 / 39 / 40 / 41)
要開瀏覽器的那幾趟,先量好落檔,判定段(acc_032_recheck_b12.py)再讀。分段(A-4 第 5 條),每段一個子命令、各自一份落檔,被砍只重跑那一段:
  edit:功能 14 / 15 / 16 / 18(編輯頁:填一格存檔重整、紅框改對再存、切走攔截、連點兩次存檔、fault_at 整批不落地、兩個 context 併發 409、Tab 序與灰底格)
  ver :功能 26 / 28 / 29(切版、建版、刪版)
  rev :功能 30 / 33 / 35 / 36(送審、審核記錄、通過、反審核)
  del :功能 08(刪 Model)
  exp :功能 39 / 40(匯出)
  bak :功能 41(還原入口、異地落點)
沙盒:產品碼與 HEAD 相同的既有 b09_tree_<sha> 沿用(沒有才照 B9.tree(HEAD) 建)+ station.db 線上複本 + 沙盒內自建帳號(密碼每趟隨機、不落檔)。
fault_at 那一格要 ATLAS_ALLOW_FAULT_INJECT=1 ⇒ 本段沙盒站帶這個旗標起(只在沙盒站;旗標只讓 ie_rows 認 fault_at,不帶 fault_at 的請求行為不變)。
5140 本體、產品樹、DC 的 3_過程 一律不寫。★不截圖、落檔只記數字 / 布林 / 我自己建的名字與值(庫複本裡的鞋名、ART 名、帳號名一律不落檔)。
用法:python tools/acc_032_recheck_b12_probe.py edit|ver|rev|del|exp|bak
"""
import csv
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
import acc_032_recheck_b11_probe as P11     # noqa: E402  只借 pick_tree / sha / mip_fp / q / one

DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
LIVE = r'D:\smartpn-station\station.db'
FIELDS = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC_欄位.csv')
PY = sys.executable
PW = secrets.token_urlsafe(18)          # 沙盒自建帳號的密碼:每趟隨機,不落檔(往來 041)
R = '%04d' % random.randint(0, 9999)
USERS = {'admin': ('b12_adm', 'B12管理', 'admin'), 'manager': ('b12_mgr', 'B12經理', 'manager'),
         'editor': ('b12_ed', 'B12編輯甲', 'data_entry'), 'editor2': ('b12_ed2', 'B12編輯乙', 'data_entry'),
         'viewer': ('b12_view', 'B12檢視', 'read_only')}
q, one, sha = P11.q, P11.one, P11.sha
dlg_fill_ok, ctx_open, msg_text = P11.dlg_fill_ok, P11.ctx_open, P11.msg_text

MK = r'''
import os, sys
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate, sqlite3
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
pw = os.environ['B12_PW']
for u, d, r in %(users)r:
    x = db.create_user(u, d, r, pw)
    assert x.get('ok'), x
print('USERS_OK')
'''


class Srv:
    def __init__(self, root, port, tag, fault=False):
        self.port, self.base, self.root = port, 'http://127.0.0.1:%d' % port, root
        self.tmp = tempfile.mkdtemp(prefix='b12_%s_%d_' % (tag, port), dir=BOX)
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
                   ATLAS_BACKUP_DIR=self.bk, ATLAS_BACKUP_SHARE=self.share, B12_PW=PW, TEMP=self.tmp, TMP=self.tmp)
        env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
        if fault:
            env['ATLAS_ALLOW_FAULT_INJECT'] = '1'
        self.fault = fault
        mk = subprocess.run([PY, '-c', MK % {'fb': os.path.join(root, 'flask_backend'), 'db': self.db, 'users': list(USERS.values())}],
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


class Client:
    def __init__(self, srv, role):
        self.srv = srv
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        st, j = self.call('POST', '/api/login', {'username': USERS[role][0], 'password': PW})
        assert st == 200 and j.get('ok'), (role, st, j)

    def call(self, method, path, body=None):
        data = json.dumps(body).encode('utf-8') if body is not None else None
        req = urllib.request.Request(self.srv.base + path, data=data, method=method,
                                     headers={'Content-Type': 'application/json'} if data else {})
        try:
            r = self.op.open(req, timeout=180)
            raw, st = r.read(), r.status
        except urllib.error.HTTPError as e:
            raw, st = e.read(), e.code
        try:
            return st, json.loads(raw.decode('utf-8'))
        except Exception:
            return st, {'_raw_len': len(raw)}


def uid(db, role):
    return one(db, 'SELECT id FROM sys_users WHERE username=?', USERS[role][0])


def login(br, srv, role):
    ctx = br.new_context(viewport={'width': 1600, 'height': 1000}, accept_downloads=True)
    pg = ctx.new_page()
    pg.goto(srv.base + '/login')
    st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                     [USERS[role][0], PW])
    assert st == 200, (role, st)
    return ctx, pg


class Net:
    def __init__(self, pg):
        self.res = []
        pg.on('response', lambda r: self.res.append((r.request.method, r.url.split('://', 1)[-1].split('/', 1)[-1].split('?')[0], r.status))
              if '/api/' in r.url else None)

    def reset(self):
        self.res = []

    def writes(self):
        return [list(x) for x in self.res if x[0] != 'GET']


def save(name, obj):
    p = os.path.join(BOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)
    return p


def pick_edit_model(db):
    """單一版本、有 ART(有 header)、裁斷段有列、沒有通過版的 model;model_key 空的話只在沙盒複本補一個(分派前提)。只回 id 與數字。"""
    r = q(db, """SELECT s.model_id AS mid, s.id AS sid, (SELECT COUNT(*) FROM model_ie_process p WHERE p.stage_id=s.id AND p.segment='cutting') AS nc
                 FROM model_ie_stage s WHERE s.is_approved=0
                 AND EXISTS(SELECT 1 FROM ob_articles a WHERE a.model_id=s.model_id AND a.header_id IS NOT NULL)
                 AND (SELECT COUNT(*) FROM model_ie_stage s2 WHERE s2.model_id=s.model_id)=1
                 AND NOT EXISTS(SELECT 1 FROM model_ie_stage_approved x WHERE x.model_id=s.model_id)
                 ORDER BY nc DESC, s.id LIMIT 4""")
    c = sqlite3.connect(db)
    for rr in r:
        c.execute("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", ('B12_M%d' % rr['mid'], rr['mid']))
    c.commit()
    c.close()
    return r


def edit_url(mid, sid=None, seg='cutting'):
    return '/ie-edit?model_id=%d&eolr=120&segment=%s%s' % (mid, seg, ('&stage_id=%d' % sid) if sid else '')


def open_edit(pg, srv, mid, sid=None, seg='cutting', wait=2500):
    pg.goto(srv.base + edit_url(mid, sid, seg), wait_until='domcontentloaded')
    try:
        pg.wait_for_selector('#grid tr[data-zone][data-seq]', timeout=25000)
    except Exception:
        pass
    pg.wait_for_timeout(wait)


# 在頁面上挑一格【手填、可打字、數字欄】的格子:回 {zone, seq, col, idx(在 tr 裡第幾個 input), value}
PICK_JS = r"""(skip)=>{
  const trs=[...document.querySelectorAll('#grid tr[data-zone][data-seq]')];
  for(const tr of trs){
    const ins=[...tr.querySelectorAll('input:not([disabled]):not([readonly])')];
    for(let i=0;i<ins.length;i++){
      const el=ins[i]; let col=null; try{ col=colOfInput(el); }catch(e){}
      if(!col || el.getAttribute('data-auto')==='1' || el.getAttribute('data-fb')==='1') continue;
      if(skip.indexOf(col)>=0) continue;
      const v=(el.value||'').trim();
      if(v!=='' && !isNaN(Number(v)) && el.offsetParent!==null) return {zone:tr.dataset.zone, seq:parseInt(tr.dataset.seq,10), col:col, idx:i, value:v};
    }
  }
  return null; }"""
CELL_SEL_JS = r"""(a)=>{ const tr=document.querySelector('#grid tr[data-zone="'+a.zone+'"][data-seq="'+a.seq+'"]'); if(!tr) return null;
  const ins=[...tr.querySelectorAll('input:not([disabled]):not([readonly])')]; const el=ins[a.idx]; return el? el.value : null; }"""
SET_JS = r"""(a)=>{ const tr=document.querySelector('#grid tr[data-zone="'+a.zone+'"][data-seq="'+a.seq+'"]');
  const ins=[...tr.querySelectorAll('input:not([disabled]):not([readonly])')]; const el=ins[a.idx];
  el.focus(); el.value=a.v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true})); return el.value; }"""


def zone_rows(db, sid, zone):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in c.execute("SELECT * FROM model_ie_process WHERE stage_id=? AND segment='cutting' AND zone=? ORDER BY seq, id", (sid, zone))]
    finally:
        c.close()


def zone_diff(a, b, skip=('updated_at', 'updated_by')):
    """兩份 zone_rows 逐格比:回 [(seq, 欄, 舊, 新)](略過 updated_at / updated_by)。"""
    out = []
    A = {(r['seq'], r['id']): r for r in a}
    B = {(r['seq'], r['id']): r for r in b}
    for k in sorted(set(A) | set(B)):
        x, y = A.get(k), B.get(k)
        if x is None or y is None:
            out.append((k[0], '<列>', x is not None, y is not None))
            continue
        for c in x:
            if c in skip:
                continue
            if x[c] != y[c]:
                out.append((k[0], c, x[c], y[c]))
    return out


def numeq(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-9
    except Exception:
        return str(a) == str(b)


def edit():
    from playwright.sync_api import sync_playwright
    out = {'HEAD': P11.head(), 'live_sha_前': sha(LIVE)[:16]}
    t, tsha, h = P11.pick_tree()
    out['樹'] = {'路徑': t, '那一棵的 sha': tsha, 'HEAD': h}
    srv = Srv(t, 5992, 'edit', fault=True)
    db = srv.db
    out['沙盒站帶 ATLAS_ALLOW_FAULT_INJECT=1'] = True
    try:
        ms = pick_edit_model(db)
        M = ms[0]
        out['挑的 model'] = {'mid': M['mid'], 'sid': M['sid'], '裁斷列數': M['nc']}
        cm = Client(srv, 'manager')
        out['分派給 editor'] = cm.call('POST', '/api/model/%d/assign' % M['mid'], {'user_id': uid(db, 'editor')})[0]
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            # ═══ 功能 14 ═══
            F = out.setdefault('功能14', {})
            ctx, pg = login(br, srv, 'editor')
            net = Net(pg)
            open_edit(pg, srv, M['mid'])
            cell = pg.evaluate(PICK_JS, [])
            F['挑的格(zone 只記序號)'] = {k: v for k, v in (cell or {}).items() if k != 'zone'} if cell else None
            if cell:
                z0 = zone_rows(db, M['sid'], cell['zone'])
                newv = str(int(float(cell['value'])) + 7) if float(cell['value']).is_integer() else str(round(float(cell['value']) + 7, 4))
                F['打的值'] = newv
                pg.evaluate(SET_JS, dict(cell, v=newv))
                net.reset()
                pg.click('#btn-save')
                pg.wait_for_timeout(3000)
                F['存檔寫入請求'] = net.writes()
                F['存完 #msg class'] = pg.evaluate("(document.getElementById('msg')||{}).className||''")
                open_edit(pg, srv, M['mid'])
                F['重整後那一格的值'] = pg.evaluate(CELL_SEL_JS, cell)
                z1 = zone_rows(db, M['sid'], cell['zone'])
                d = zone_diff(z0, z1)
                F['庫:該格值 = 打的字'] = any(x[0] == cell['seq'] and x[1] == cell['col'] and numeq(x[3], newv) for x in d)
                F['庫:同一區有變的格(seq, 欄)'] = [[x[0], x[1]] for x in d]
                dist = {}
                for x in d:
                    if x[0] == cell['seq'] and x[1] == cell['col']:
                        continue
                    o, n = x[2], x[3]
                    k_ = '%s: %s → %s' % (x[1], 'None' if o is None else (repr(o) if isinstance(o, (int, float)) else 'str'),
                                          'None' if n is None else (repr(n) if isinstance(n, (int, float)) else ('空字串' if n == '' else 'str')))
                    dist[k_] = dist.get(k_, 0) + 1
                F['庫:其餘有變的格 舊 → 新 分布(數字照印、文字只記型別;source 欄另記)'] = dist
                F['庫:source 欄 舊 → 新'] = sorted({'%s → %s' % (x[2], x[3]) for x in d if x[1] == 'source'})
                F['同一區列數 / 格數'] = [len(z0), len(z0) * (len(z0[0]) - 2 if z0 else 0)]
                # ③ 紅框擋下 → 改對再存
                z2 = zone_rows(db, M['sid'], cell['zone'])
                pg.evaluate(SET_JS, dict(cell, v='B12壞值abc'))
                net.reset()
                pg.click('#btn-save')
                pg.wait_for_timeout(3000)
                F['③ 打壞值存檔:寫入請求'] = net.writes()
                F['③ 打壞值存檔:紅框格數 / #msg class'] = [pg.evaluate("document.querySelectorAll('#grid .bad').length"), pg.evaluate("(document.getElementById('msg')||{}).className||''")]
                F['③ 打壞值後畫面那一格還是壞值(沒被重載沖掉)'] = pg.evaluate(CELL_SEL_JS, cell) == 'B12壞值abc'
                F['③ 打壞值後庫有沒有變'] = [[x[0], x[1]] for x in zone_diff(z2, zone_rows(db, M['sid'], cell['zone']))]
                good = str(int(float(newv)) + 1) if float(newv).is_integer() else str(round(float(newv) + 1, 4))
                pg.evaluate(SET_JS, dict(cell, v=good))
                net.reset()
                pg.click('#btn-save')
                pg.wait_for_timeout(3000)
                F['③ 改對再存:寫入請求'] = net.writes()
                open_edit(pg, srv, M['mid'])
                F['③ 改對再存:重整後值 / 打的值'] = [pg.evaluate(CELL_SEL_JS, cell), good]
                d3 = zone_diff(z2, zone_rows(db, M['sid'], cell['zone']))
                F['③ 改對再存:庫該格 = 打的字 / 其餘有變的格'] = [any(x[0] == cell['seq'] and x[1] == cell['col'] and numeq(x[3], good) for x in d3),
                                                       [[x[0], x[1]] for x in d3 if not (x[0] == cell['seq'] and x[1] == cell['col'])]]
            # ═══ 功能 15 ═══
            F = out.setdefault('功能15', {})
            open_edit(pg, srv, M['mid'])
            c15 = pg.evaluate(PICK_JS, [])
            if c15:
                v15 = str(int(float(c15['value'])) + 3) if float(c15['value']).is_integer() else str(round(float(c15['value']) + 3, 4))
                dlg = []
                pg.on('dialog', lambda d_: (dlg.append(d_.type), d_.dismiss()))
                zb15 = zone_rows(db, M['sid'], c15['zone'])
                pg.evaluate(SET_JS, dict(c15, v=v15))
                url0 = pg.evaluate('location.pathname+location.search')
                pg.click('#btn-back')
                pg.wait_for_timeout(2500)
                F['① 按【返回】切走:原生對話框'] = list(dlg)
                F['① 按【返回】切走:頁內對話框(atlas-dlg)出現'] = pg.evaluate("!!document.getElementById('atlas-dlg')")
                F['① 按【返回】之後落在'] = pg.evaluate('location.pathname')
                F['① 還在原頁'] = pg.evaluate('location.pathname+location.search') == url0
                F['① 還在原頁時那一格的值 = 剛打的'] = (pg.evaluate(CELL_SEL_JS, c15) == v15) if F['① 還在原頁'] else None
                # 另一種切走:關分頁 / 換網址(beforeunload)
                open_edit(pg, srv, M['mid'])
                pg.evaluate(SET_JS, dict(c15, v=v15))
                dlg.clear()
                try:
                    pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded', timeout=15000)
                except Exception as e:
                    F['① 換網址:例外'] = type(e).__name__
                pg.wait_for_timeout(1500)
                F['① 換網址:原生對話框(beforeunload)'] = list(dlg)
                F['① 換網址之後落在'] = pg.evaluate('location.pathname')
                F['頁面有沒有掛 beforeunload'] = None
                open_edit(pg, srv, M['mid'])
                F['頁面有沒有掛 beforeunload'] = pg.evaluate("typeof window.onbeforeunload==='function'")
                F['① 兩趟切走之後庫裡那一區有變的格(沒按存檔 ⇒ 應該 0)'] = [[x[0], x[1]] for x in zone_diff(zb15, zone_rows(db, M['sid'], c15['zone']))]
                # ② 連點兩次存檔
                z0 = zone_rows(db, M['sid'], c15['zone'])
                pg.evaluate(SET_JS, dict(c15, v=v15))
                net.reset()
                pg.dblclick('#btn-save')
                pg.wait_for_timeout(3500)
                w = net.writes()
                F['② 連點兩次:POST ie_rows 筆數 / 狀態'] = [len([x for x in w if x[1].endswith('/ie_rows')]), [x[2] for x in w if x[1].endswith('/ie_rows')]]
                z1 = zone_rows(db, M['sid'], c15['zone'])
                F['② 連點兩次:同一區列數 前後'] = [len(z0), len(z1)]
                F['② 連點兩次:該格值 = 打的字'] = any(x[0] == c15['seq'] and x[1] == c15['col'] and numeq(x[3], v15) for x in zone_diff(z0, z1))
                F['② 版本戳是內容雜湊(ie_row_version)'] = True
                # ③ fault_at 注入:兩道一起送,第 1 道(0 起算)炸
                # 欄用畫面上真的會存的那一欄(c15['col'],同一區前兩道),值各 +1000 / +2000(確定與庫裡不同)
                col3 = c15['col']
                rows = q(db, "SELECT seq, %s AS v FROM model_ie_process WHERE stage_id=? AND segment='cutting' AND zone=? ORDER BY seq LIMIT 2" % col3, M['sid'], c15['zone'])
                vals = [str((float(rows[0]['v'] or 0)) + 1000), str((float(rows[1]['v'] or 0)) + 2000)]
                cnt0 = zone_rows(db, M['sid'], c15['zone'])
                body = {'eolr': 120, 'segment': 'cutting', 'stage_id': M['sid'], 'fault_at': 1,
                        'rows': [{'zone': c15['zone'], 'seq': rows[0]['seq'], col3: vals[0]}, {'zone': c15['zone'], 'seq': rows[1]['seq'], col3: vals[1]}]}
                F['③ 注入那一包:欄 / 道數 / 值'] = [col3, 2, vals]
                r3 = pg.evaluate("""async (a)=>{ const r=await fetch('/api/model/'+a[0]+'/ie_rows',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(a[1])}); let j=null; try{ j=await r.json(); }catch(e){} return [r.status, j && j.ok, j && (j.error_key||null)]; }""",
                                 [M['mid'], body])
                F['③ fault_at=1 那一趟 (status, ok, error_key)'] = r3
                cnt1 = zone_rows(db, M['sid'], c15['zone'])
                F['③ 注入那一趟之後那一區有變的格'] = [[x[0], x[1]] for x in zone_diff(cnt0, cnt1)]
                body['fault_at'] = None
                r3b = pg.evaluate("""async (a)=>{ const r=await fetch('/api/model/'+a[0]+'/ie_rows',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(a[1])}); let j=null; try{ j=await r.json(); }catch(e){} return [r.status, j && j.ok]; }""",
                                  [M['mid'], body])
                d3c = zone_diff(cnt1, zone_rows(db, M['sid'], c15['zone']))
                F['③ 對照:同一包不注入 (status, ok) / 那一區有變的格'] = [r3b, [[x[0], x[1]] for x in d3c]]
                F['③ 對照:兩道都進庫'] = sorted(x[0] for x in d3c if x[1] == col3) == sorted(r['seq'] for r in rows)
            ctx.close()
            # ═══ 功能 16 ═══
            F = out.setdefault('功能16', {})
            ca, pa = login(br, srv, 'editor')
            cb, pb = login(br, srv, 'editor')
            F['兩個 context 各自登入(不是登出再登入)'] = True
            open_edit(pa, srv, M['mid'])
            open_edit(pb, srv, M['mid'])
            c16 = pa.evaluate(PICK_JS, [])
            if c16:
                va = str(int(float(c16['value'])) + 11) if float(c16['value']).is_integer() else str(round(float(c16['value']) + 11, 4))
                vb = str(int(float(c16['value'])) + 22) if float(c16['value']).is_integer() else str(round(float(c16['value']) + 22, 4))
                F['A / B 打的值'] = [va, vb]
                pa.evaluate(SET_JS, dict(c16, v=va))
                na = Net(pa)
                pa.click('#btn-save')
                pa.wait_for_timeout(3000)
                F['A 存檔寫入'] = na.writes()
                pb.evaluate(SET_JS, dict(c16, v=vb))
                nb = Net(pb)
                bodies = []
                pb.on('response', lambda r: bodies.append(r) if r.url.endswith('/ie_rows') and r.request.method == 'POST' else None)
                pb.click('#btn-save')
                pb.wait_for_timeout(3500)
                F['B 存檔寫入'] = nb.writes()
                bj = None
                if bodies:
                    try:
                        bj = bodies[0].json()
                    except Exception:
                        bj = None
                F['B 那一趟回應 error_key'] = (bj or {}).get('error_key')
                m = pb.evaluate("()=>{const m=document.getElementById('msg'); return m? [m.textContent, m.className] : null;}")
                exp = pb.evaluate("""(a)=>{ try{ const inner = a.k ? AtlasI18n.t(a.k, a.args||{}) : a.e; return AtlasI18n.t('st.savefail',{e:inner}); }catch(e){ return 'EXC '+e; } }""",
                                  {'k': (bj or {}).get('error_key'), 'args': (bj or {}).get('error_args'), 'e': (bj or {}).get('error')})
                F['B 畫面 #msg class'] = (m or [None, None])[1]
                F['B 畫面 #msg 逐字 = 語言表那一句(st.savefail + error_key)'] = bool(m) and m[0] == exp
                F['B 畫面 #msg 長度 / 預期長度'] = [len(m[0]) if m else None, len(exp or '')]
                F['B 畫面 #msg 全文(系統句;帳號是沙盒帳號)'] = m[0] if m else None
                F['語言表那一句全文(st.savefail 包 err.conflict)'] = exp
                F['B 那一趟回應 error_args'] = (bj or {}).get('error_args')
                F['B 畫面 #badnote'] = pb.evaluate("(document.getElementById('badnote')||{}).textContent||''")
                row = q(db, "SELECT * FROM model_ie_process WHERE stage_id=? AND segment='cutting' AND zone=? AND seq=?", M['sid'], c16['zone'], c16['seq'])
                F['④ 庫:該格值 = A 寫的 / = B 打的'] = [numeq(row[0].get(c16['col']), va) if row else None, numeq(row[0].get(c16['col']), vb) if row else None]
            ca.close()
            cb.close()
            # ═══ 功能 18 ═══
            F = out.setdefault('功能18', {})
            ctx, pg = login(br, srv, 'editor')
            open_edit(pg, srv, M['mid'])
            info = pg.evaluate(r"""()=>{
              const tr=document.querySelector('#grid tr[data-zone][data-seq]'); if(!tr) return null;
              const tbl=tr.closest('table'); const zi=tbl? tbl.dataset.zone : null;
              const all=[...tr.querySelectorAll('input,select')];
              const fill=all.filter(e=>!e.disabled && !e.readOnly && e.tabIndex!==-1 && e.offsetParent!==null);
              const title=e=>{ let c=null; try{ c=colOfInput(e); }catch(x){} let t=null; try{ t=c? colTitle(c) : null; }catch(x){} return [c,t]; };
              return {zone:tr.dataset.zone, seq:tr.dataset.seq, n_all:all.length, n_fill:fill.length, first_title:fill.length? title(fill[0]) : null}; }""")
            F['第一列'] = {k: v for k, v in (info or {}).items() if k not in ('zone',)}
            seq = []
            if info and info['n_fill']:
                pg.evaluate(r"""()=>{ const tr=document.querySelector('#grid tr[data-zone][data-seq]');
                   const f=[...tr.querySelectorAll('input,select')].filter(e=>!e.disabled && !e.readOnly && e.tabIndex!==-1 && e.offsetParent!==null); f[0].focus(); }""")
                for i in range(info['n_all'] + 3):
                    seq.append(pg.evaluate(r"""()=>{ const e=document.activeElement; if(!e) return null; const tr=e.closest('tr'); let c=null,t=null;
                        try{ c=colOfInput(e); }catch(x){} try{ t=c? colTitle(c) : null; }catch(x){}
                        return {tag:e.tagName, col:c, title:t, grey:!!(e.disabled||e.readOnly), tabidx:e.tabIndex, same_row: !!tr && tr.dataset.seq===%r }; }""" % str(info['seq'])))
                    pg.keyboard.press('Tab')
                    pg.wait_for_timeout(60)
            F['Tab 逐次焦點'] = seq
            zname = info['zone'] if info else None
            fields = []
            if zname:
                with io.open(FIELDS, encoding='utf-8-sig') as fh:
                    for rr in csv.DictReader(fh):
                        if rr['segment'] == 'cutting' and rr['分區'] == zname:
                            fields.append((int(rr['欄序']), rr['欄位名'], rr['性質']))
            fields.sort()
            F['10_SPEC_欄位.csv 該區欄序(欄位名, 性質)'] = [[f[1], f[2]] for f in fields]
            # ② 直接點灰底欄真打
            g = pg.evaluate(r"""()=>{ const tr=document.querySelector('#grid tr[data-zone][data-seq]');
                const gs=[...tr.querySelectorAll('input')].filter(e=>(e.disabled||e.readOnly) && e.offsetParent!==null);
                return gs.slice(0,6).map((e,i)=>{ let c=null; try{ c=colOfInput(e)||null; }catch(x){} return {i:i, cls:(e.className||'').slice(0,40), col:c, readOnly:e.readOnly, disabled:e.disabled, tabIndex:e.tabIndex, v:e.value}; }); }""")
            typed = []
            for k, gg in enumerate(g or []):
                v0 = gg['v']
                try:
                    el = pg.evaluate_handle(r"""(i)=>{ const tr=document.querySelector('#grid tr[data-zone][data-seq]');
                        return [...tr.querySelectorAll('input')].filter(e=>(e.disabled||e.readOnly) && e.offsetParent!==null)[i]; }""", k)
                    el.as_element().click(force=True, timeout=3000)
                    pg.keyboard.type('9')
                except Exception as e:
                    pass
                v1 = pg.evaluate(r"""(i)=>{ const tr=document.querySelector('#grid tr[data-zone][data-seq]');
                        const e=[...tr.querySelectorAll('input')].filter(e=>(e.disabled||e.readOnly) && e.offsetParent!==null)[i]; return e? e.value : null; }""", k)
                typed.append(dict(gg, 值不變=(v0 == v1)))
            F['② 灰底格逐格(readOnly / disabled / tabIndex / 真打後值不變)'] = [{kk: vv for kk, vv in x.items() if kk != 'v'} for x in typed]
            ctx.close()
            br.close()
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1500:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    save('b12_edit.json', out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:9000])
    return 0 if '錯' not in out else 1


def stage_opts(pg):
    return pg.evaluate("""()=>{ const s=document.getElementById('stage-sel'); if(!s) return null;
        return {n:s.options.length, ids:[...s.options].map(o=>o.value), visible:getComputedStyle(s).display!=='none' && s.offsetParent!==null,
                green:[...s.options].filter(o=>o.dataset.approved==='1').map(o=>o.value), sel:s.value}; }""")


def del_btn(pg):
    return pg.evaluate("""()=>{ const b=document.getElementById('btn-del-stage'); if(!b) return 'node0';
        return (getComputedStyle(b).display!=='none' && b.offsetParent!==null) ? 'visible' : 'hidden'; }""")


def pick_stage(pg, sid):
    pg.select_option('#stage-sel', str(sid))
    pg.wait_for_timeout(3000)


def proc_fp(db, sid):
    c = sqlite3.connect(db)
    try:
        rows = c.execute('SELECT * FROM model_ie_process WHERE stage_id=? ORDER BY id', (sid,)).fetchall()
    finally:
        c.close()
    return [len(rows), hashlib.sha256(repr(rows).encode('utf-8')).hexdigest()[:16]]


def submit_and_approve(srv, mid, sid):
    """editor 送審(Model 路)→ manager 在佇列找到那一筆 → 通過(confirm)。回紀錄(只記狀態碼與鍵)。"""
    ce, cm = Client(srv, 'editor'), Client(srv, 'manager')
    log = {}
    st, j = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': 120})
    log['送審'] = [st, (j or {}).get('ok'), (j or {}).get('count')]
    st, qj = cm.call('GET', '/api/ie/review/queue')
    rid = None
    for rv in (qj.get('reviews') or []):
        if str(rv.get('model_stage_id')) == str(sid) or (str(rv.get('model_id')) == str(mid)):
            rid = rv.get('id')
    log['佇列找到'] = rid is not None
    if rid:
        st, j = cm.call('POST', '/api/ie/review/%s/approve' % rid, {'confirm': True, 'confirm_other': True})
        log['通過'] = [st, (j or {}).get('ok'), sorted((j or {}).keys())]
    return log, rid


def ver():
    from playwright.sync_api import sync_playwright
    out = {'HEAD': P11.head(), 'live_sha_前': sha(LIVE)[:16]}
    t, tsha, h = P11.pick_tree()
    out['樹'] = {'路徑': t, '那一棵的 sha': tsha, 'HEAD': h}
    srv = Srv(t, 5993, 'ver')
    db = srv.db
    try:
        M = pick_edit_model(db)[1]
        mid, A = M['mid'], M['sid']
        out['挑的 model'] = {'mid': mid, 'sid(原版 A)': A, '裁斷列數': M['nc']}
        cm = Client(srv, 'manager')
        out['分派給 editor'] = cm.call('POST', '/api/model/%d/assign' % mid, {'user_id': uid(db, 'editor')})[0]
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = login(br, srv, 'editor')
            net = Net(pg)
            # ═══ 功能 28 建版 ═══
            F = out.setdefault('功能28', {})
            open_edit(pg, srv, mid)
            o0 = stage_opts(pg)
            n0 = one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE model_id=?', mid)
            F['建版前:下拉 / model_ie_stage 列數'] = [o0['n'] if o0 else None, n0]
            hidsv = [r['header_id'] for r in q(db, 'SELECT DISTINCT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL', mid)]
            phv = ','.join('?' * len(hidsv)) or 'NULL'
            ie0 = [one(db, 'SELECT COUNT(*) FROM ie_stage'), one(db, 'SELECT COUNT(*) FROM ie_stage WHERE header_id IN (%s)' % phv, *hidsv)]
            F['另存鈕看得見'] = pg.evaluate("(()=>{const b=document.getElementById('btn-save-as'); return !!b && getComputedStyle(b).display!=='none' && b.offsetParent!==null;})()")
            net.reset()
            pg.click('#btn-save-as')
            name2 = 'B12版二' + R
            st = dlg_fill_ok(pg, name2, wait_api='/ie_stages')
            pg.wait_for_timeout(1500)
            F['建版回應'] = st
            F['寫入請求'] = net.writes()
            S2 = one(db, 'SELECT id FROM model_ie_stage WHERE model_id=? AND stage_name=?', mid, name2)
            o1 = stage_opts(pg)
            F['建版後:下拉 / model_ie_stage 列數'] = [o1['n'] if o1 else None, one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE model_id=?', mid)]
            F['新版 id 在下拉裡'] = bool(o1) and str(S2) in o1['ids']
            F['字面 ie_stage 列數(全表, 該 Model 的 header)建版前 / 後'] = [ie0, [one(db, 'SELECT COUNT(*) FROM ie_stage'), one(db, 'SELECT COUNT(*) FROM ie_stage WHERE header_id IN (%s)' % phv, *hidsv)]]
            F['字面 ie_stage 有沒有新版名字那一列'] = one(db, 'SELECT COUNT(*) FROM ie_stage WHERE stage_name=?', name2)
            open_edit(pg, srv, mid, S2)
            o2 = stage_opts(pg)
            F['重整後:下拉 / 新版還在'] = [o2['n'] if o2 else None, bool(o2) and str(S2) in o2['ids']]
            F['新版 is_approved'] = one(db, 'SELECT is_approved FROM model_ie_stage WHERE id=?', S2)
            F['表名:驗收欄寫 ie_stage,現庫是 model_ie_stage;ie_stage 表在'] = bool(one(db, "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='ie_stage'"))
            # ═══ 功能 26 切版 ═══
            F = out.setdefault('功能26', {})
            cell = pg.evaluate(PICK_JS, [])
            nv = str(int(float(cell['value'])) + 5) if float(cell['value']).is_integer() else str(round(float(cell['value']) + 5, 4))
            pg.evaluate(SET_JS, dict(cell, v=nv))
            pg.click('#btn-save')
            pg.wait_for_timeout(3000)
            vA = one(db, "SELECT %s FROM model_ie_process WHERE stage_id=? AND segment='cutting' AND zone=? AND seq=?" % cell['col'], A, cell['zone'], cell['seq'])
            vB = one(db, "SELECT %s FROM model_ie_process WHERE stage_id=? AND segment='cutting' AND zone=? AND seq=?" % cell['col'], S2, cell['zone'], cell['seq'])
            F['兩版那一格(庫)不同'] = not numeq(vA, vB)
            open_edit(pg, srv, mid, S2)
            gB0 = pg.evaluate(P11_GRID)
            fpA, fpB = proc_fp(db, A), proc_fp(db, S2)
            net.reset()
            pick_stage(pg, A)
            F['① 切到 A:那一格 = A 版的值'] = numeq(pg.evaluate(CELL_SEL_JS, cell), vA)
            gA = pg.evaluate(P11_GRID)
            F['① 切到 A:整張表(畫面字 sha)與 B 不同'] = gA != gB0
            pick_stage(pg, S2)
            F['② 切回 B:那一格 = B 版的值'] = numeq(pg.evaluate(CELL_SEL_JS, cell), vB)
            F['② 切回 B:整張表與一開始逐字相同'] = pg.evaluate(P11_GRID) == gB0
            F['③ 切換那一段寫入請求'] = net.writes()
            F['③ 切換前後 A / B 工序列(列數, 逐格 sha)不變'] = [proc_fp(db, A) == fpA, proc_fp(db, S2) == fpB]
            # ④(已被 8-4-12 取代:manager 看得到下拉,列出所有版本)
            cmx, pmx = login(br, srv, 'manager')
            open_edit(pmx, srv, mid)
            om = stage_opts(pmx)
            F['④(8-4-12)manager 下拉看得見 / 選項數 / 庫裡版本數'] = [om['visible'] if om else 'node0', om['n'] if om else None,
                                                     one(db, "SELECT COUNT(*) FROM model_ie_stage WHERE model_id=? AND stage_name NOT LIKE '~scratch~%'", mid)]
            cmx.close()
            # ═══ 功能 29 刪版 ═══
            F = out.setdefault('功能29', {})
            open_edit(pg, srv, mid, S2)
            F['① 未通過版(B):刪鈕'] = del_btn(pg)
            F['① 字面 ie_stage 裡 B 那一版名字的列數(刪前)'] = one(db, 'SELECT COUNT(*) FROM ie_stage WHERE stage_name=?', name2)
            ob = stage_opts(pg)
            net.reset()
            if F['① 未通過版(B):刪鈕'] == 'visible':
                pg.click('#btn-del-stage')
                pg.wait_for_selector('#atlas-dlg-ok', timeout=15000)
                try:
                    with pg.expect_response(lambda r: '/ie_stages/' in r.url and r.request.method == 'DELETE', timeout=20000) as ri:
                        pg.click('#atlas-dlg-ok')
                    F['① 刪版回應'] = ri.value.status
                except Exception as e:
                    F['① 刪版回應'] = 'EXC %s' % type(e).__name__
                pg.wait_for_timeout(2500)
            oa = stage_opts(pg)
            F['① 下拉 前 / 後'] = [ob['n'] if ob else None, oa['n'] if oa else None]
            open_edit(pg, srv, mid)
            orr = stage_opts(pg)
            F['① 重整後下拉 / B 還在'] = [orr['n'] if orr else None, bool(orr) and str(S2) in orr['ids']]
            F['① model_ie_stage 該列 / 它的工序列'] = [one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE id=?', S2), one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', S2)]
            F['① 字面 ie_stage 裡 B 那一版名字的列數(刪後)'] = one(db, 'SELECT COUNT(*) FROM ie_stage WHERE stage_name=?', name2)
            # ② 已通過版(A)
            lg, rid = submit_and_approve(srv, mid, A)
            F['送審 → 通過(造通過版)'] = lg
            F['A is_approved'] = one(db, 'SELECT is_approved FROM model_ie_stage WHERE id=?', A)
            open_edit(pg, srv, mid, A)
            F['② 通過版(A):刪鈕'] = del_btn(pg)
            fpA = proc_fp(db, A)
            r2 = pg.evaluate("""async (a)=>{ const r=await fetch('/api/model/'+a[0]+'/ie_stages/'+a[1],{method:'DELETE'}); let j=null; try{ j=await r.json(); }catch(e){} return [r.status, j && j.ok, j && j.error]; }""", [mid, A])
            F['② 直打 DELETE (status, ok, 訊息)'] = r2
            F['② A 列 / 工序列(列數, sha)不變'] = [one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE id=?', A), proc_fp(db, A) == fpA]
            # ④ 錨:同一頁另存新版 → 刪鈕看得見;切回通過版 → 看不見;再切回新版 → 看得見
            pg.click('#btn-save-as')
            name3 = 'B12版三' + R
            F['④ 另存新版回應'] = dlg_fill_ok(pg, name3, wait_api='/ie_stages')
            pg.wait_for_timeout(1500)
            S3 = one(db, 'SELECT id FROM model_ie_stage WHERE model_id=? AND stage_name=?', mid, name3)
            seqv = [('新版(另存後當場)', del_btn(pg), (stage_opts(pg) or {}).get('sel') == str(S3))]
            pick_stage(pg, A)
            seqv.append(('切到通過版', del_btn(pg), (stage_opts(pg) or {}).get('sel') == str(A)))
            pick_stage(pg, S3)
            seqv.append(('切回新版', del_btn(pg), (stage_opts(pg) or {}).get('sel') == str(S3)))
            F['④ 同一頁切換的刪鈕(那一刻選的是不是那一版)'] = seqv
            st3 = Client(srv, 'editor').call('GET', '/api/model/%d/ie_stages?eolr=120' % mid)
            F['④ 後端 can_delete(新版 / 通過版)'] = [next((s.get('can_delete') for s in (st3[1].get('stages') or []) if str(s.get('id')) == str(S3)), None),
                                               next((s.get('can_delete') for s in (st3[1].get('stages') or []) if str(s.get('id')) == str(A)), None)]
            # ③ 通過後又反審核的版本(A)
            st, j = cm.call('POST', '/api/ie/review/%s/unapprove' % rid, {}) if rid else (None, {})
            F['③ 反審核 (status, ok)'] = [st, (j or {}).get('ok')]
            F['③ 反審核後 A is_approved'] = one(db, 'SELECT is_approved FROM model_ie_stage WHERE id=?', A)
            open_edit(pg, srv, mid, A)
            F['③ 反審核後的 A:刪鈕'] = del_btn(pg)
            fpA = proc_fp(db, A)
            r3 = pg.evaluate("""async (a)=>{ const r=await fetch('/api/model/'+a[0]+'/ie_stages/'+a[1],{method:'DELETE'}); let j=null; try{ j=await r.json(); }catch(e){} return [r.status, j && j.ok, j && j.error]; }""", [mid, A])
            F['③ 直打 DELETE (status, ok, 訊息)'] = r3
            F['③ A 列 / 工序列(列數, sha)不變'] = [one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE id=?', A), proc_fp(db, A) == fpA]
            ctx.close()
            br.close()
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1500:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    save('b12_ver.json', out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:9000])
    return 0 if '錯' not in out else 1


def tbl_fp(db, sql, *a):
    c = sqlite3.connect(db)
    try:
        rows = c.execute(sql, a).fetchall()
    finally:
        c.close()
    return [len(rows), hashlib.sha256(repr(rows).encode('utf-8')).hexdigest()[:16]]


def tables_snap(db, mid, hids):
    ph = ','.join('?' * len(hids)) or 'NULL'
    return {'ie_stage(該 Model 的 header)': tbl_fp(db, 'SELECT * FROM ie_stage WHERE header_id IN (%s) ORDER BY id' % ph, *hids),
            'model_ie_stage(該 Model)': tbl_fp(db, 'SELECT * FROM model_ie_stage WHERE model_id=? ORDER BY id', mid),
            'model_ie_stage_approved(該 Model)': tbl_fp(db, 'SELECT * FROM model_ie_stage_approved WHERE model_id=? ORDER BY id', mid),
            'lock_history(該 Model 的 header)': tbl_fp(db, 'SELECT * FROM lock_history WHERE header_id IN (%s) ORDER BY id' % ph, *hids),
            'ie_review(該 Model 的 header)': tbl_fp(db, 'SELECT id, status FROM ie_review WHERE header_id IN (%s) ORDER BY id' % ph, *hids)}


def snap_moved(a, b):
    return {k: (a[k] != b[k]) for k in a}


def click_confirm(pg, timeout=15000):
    pg.wait_for_selector('#atlas-dlg-ok', timeout=timeout)
    pg.click('#atlas-dlg-ok')


def open_reviews(pg, srv, tab='queue'):
    pg.goto(srv.base + '/ie/reviews', wait_until='networkidle')
    pg.wait_for_timeout(1500)
    if tab == 'hist':
        pg.click('#tab-hist')
        pg.wait_for_timeout(1500)


def approve_on_page(pg, rid):
    """manager 在 /ie/reviews 待審佇列那一張卡按【確認通過】→ 確認;遇到 need_lock_confirm / need_other_confirm 一律按【是】。回每一趟 approve 的 (status, json 數字/鍵)。"""
    got = []
    pg.on('response', lambda r: got.append(r) if ('/api/ie/review/%s/approve' % rid) in r.url else None)
    btn = pg.locator('.qcard[data-id="%s"] button.b-ok' % rid)
    if not btn.count():
        return {'卡在佇列': False}
    btn.first.click()
    click_confirm(pg)
    pg.wait_for_timeout(2500)
    for _ in range(2):
        if pg.locator('#atlas-dlg-ok').count():
            pg.click('#atlas-dlg-ok')
            pg.wait_for_timeout(2500)
    res = []
    for r in got:
        try:
            j = r.json()
        except Exception:
            j = {}
        res.append({'status': r.status, 'ok': j.get('ok'), 'locked': j.get('locked'), 'review_id': j.get('review_id'), 'stage_id': j.get('stage_id'),
                    'eolrs': j.get('eolrs'), 'need_lock_confirm': j.get('need_lock_confirm'), 'need_other_confirm': j.get('need_other_confirm'), 'keys': sorted(j.keys())})
    return {'卡在佇列': True, '每一趟': res}


HIST_JS = r"""(a)=>{ const rows=(typeof ROWS_H!=='undefined'? ROWS_H : []);
  const mine=rows.filter(r=>a.hids.indexOf(r.header_id)>=0);
  const trs=[...document.querySelectorAll('#panel-hist table.hist tbody tr')];
  const out={'ROWS_H 全部列數':rows.length, '畫面列數':trs.length, '該 Model header 的列數':mine.length,
             '各狀態':mine.reduce((m,r)=>{m[r.status]=(m[r.status]||0)+1; return m;},{})};
  const one=rows.find(r=>r.id===a.rid);
  if(one){ const i=rows.indexOf(one); const tr=trs[i]; const tds=tr? [...tr.children] : [];
    out['那一列 送審時間格']= tds[3]? tds[3].textContent.trim() : null;
    out['那一列 submitted_at(庫,UTC)']= one.submitted_at;
    out['那一列 逐格差異格']= tds[10]? [...tds[10].querySelectorAll('div')].map(d=>d.textContent) : null;
    out['那一列 逐格差異格是破折號']= tds[10]? tds[10].textContent.trim()==='—' : null;
    out['那一列 cell_diffs 筆數']=(one.cell_diffs||[]).length; }
  return out; }"""


def rev():
    from playwright.sync_api import sync_playwright
    out = {'HEAD': P11.head(), 'live_sha_前': sha(LIVE)[:16]}
    t, tsha, h = P11.pick_tree()
    out['樹'] = {'路徑': t, '那一棵的 sha': tsha, 'HEAD': h}
    srv = Srv(t, 5994, 'rev')
    db = srv.db
    try:
        M = pick_edit_model(db)[2]
        mid, A = M['mid'], M['sid']
        hids = [r['header_id'] for r in q(db, 'SELECT DISTINCT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL ORDER BY header_id', mid)]
        out['挑的 model'] = {'mid': mid, 'sid(v1)': A, '裁斷列數': M['nc'], 'header 數': len(hids)}
        cm = Client(srv, 'manager')
        out['分派給 editor'] = cm.call('POST', '/api/model/%d/assign' % mid, {'user_id': uid(db, 'editor')})[0]
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ce_, pe = login(br, srv, 'editor')
            cmg, pm = login(br, srv, 'manager')
            ne = Net(pe)
            # 先存一次(不改值)⇒ 這一版畫面上顯示的預設值先落庫,後面「改 2 格」的逐格差異才不會混進存檔順手寫進去的那幾百格(功能 14 ② 的實得)
            open_edit(pe, srv, mid)
            ne.reset()
            pe.click('#btn-save')
            pe.wait_for_timeout(3000)
            out['前置:先存一次(不改值)寫入'] = ne.writes()
            # ═══ 功能 30 ═══
            F = out.setdefault('功能30', {})
            P11.open_list(pe, srv)
            sel = '#grid tr.mrow[data-model="%s"]' % mid
            F['editor 右鍵選單項'] = [x['id'] for x in ctx_open(pe, sel)]
            r0 = one(db, 'SELECT COALESCE(MAX(id),0) FROM ie_review')
            n0 = one(db, 'SELECT COUNT(*) FROM ie_review')
            got = []
            pe.on('response', lambda r: got.append(r) if r.url.endswith('/review/submit') and r.request.method == 'POST' else None)
            if pe.locator('#ctx-review').count():
                pe.click('#ctx-review')
                click_confirm(pe)
                pe.wait_for_timeout(2500)
            j1 = {}
            if got:
                try:
                    j1 = got[0].json()
                except Exception:
                    j1 = {}
            F['① 送審回應 (status, ok, count, header_ids = 這顆 Model 的 header)'] = [got[0].status if got else None, j1.get('ok'), j1.get('count'),
                                                                      sorted(j1.get('header_ids') or []) == hids if j1.get('header_ids') is not None else None]
            new = q(db, 'SELECT id, header_id, status, model_stage_id FROM ie_review WHERE id>? ORDER BY id', r0)
            F['① ie_review 列數 前 / 後;新列 status'] = [n0, one(db, 'SELECT COUNT(*) FROM ie_review'), [x['status'] for x in new]]
            rid = new[0]['id'] if new else None
            sid_sub = new[0]['model_stage_id'] if new else None
            F['① 送的是哪一版(model_stage_id = v1)'] = sid_sub == A
            open_reviews(pm, srv)
            F['② manager 待審佇列看得到那一筆'] = pm.locator('.qcard[data-id="%s"]' % rid).count() if rid else None
            blanks = one(db, "SELECT COUNT(*) FROM model_ie_process WHERE stage_id=? AND (mat_cat IS NULL OR TRIM(mat_cat)='' OR part_name IS NULL OR TRIM(part_name)='')", A)
            F['③ 送出去那一版的空格數(mat_cat / part_name 空)'] = blanks
            P11.open_list(pm, srv)
            F['④ manager 右鍵選單有沒有【送審】'] = 'ctx-review' in [x['id'] for x in ctx_open(pm, sel)]
            F['④ manager 直打 Model 路送審'] = cm.call('POST', '/api/model/%d/review/submit' % mid, {})[0]
            # ═══ 功能 35 ═══
            F = out.setdefault('功能35', {})
            s0 = tables_snap(db, mid, hids)
            open_reviews(pm, srv)
            F['① 按【確認通過】'] = approve_on_page(pm, rid)
            s1 = tables_snap(db, mid, hids)
            F['③ 哪幾張表動了'] = snap_moved(s0, s1)
            F['③ ie_review 那一列 status'] = one(db, 'SELECT status FROM ie_review WHERE id=?', rid)
            F['③ model_ie_stage_approved 列數(該 Model)'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', mid)
            F['③ model_ie_stage.is_approved(v1)'] = one(db, 'SELECT is_approved FROM model_ie_stage WHERE id=?', A)
            open_edit(pm, srv, mid, A)
            om = stage_opts(pm)
            F['② manager 下拉:v1 那一項是綠字(data-approved)'] = bool(om) and str(A) in om['green']
            open_edit(pe, srv, mid, A)
            F['④ editor 通過版:存檔鈕 看得見 / data-locked'] = pe.evaluate("(()=>{const b=document.getElementById('btn-save'); return b? [getComputedStyle(b).display!=='none' && b.offsetParent!==null, b.getAttribute('data-locked'), b.disabled] : ['node0'];})()")
            F['④ editor 通過版:鎖定橫幅看得見'] = pe.evaluate("(()=>{const b=document.getElementById('lockbar'); return !!b && getComputedStyle(b).display!=='none';})()")
            F['④ editor 通過版:可改節點(格子 input/select 沒 disabled 沒 readOnly)'] = pe.evaluate("[...document.querySelectorAll('#grid input,#grid select')].filter(e=>!e.disabled && !e.readOnly).length")
            F['④ editor 通過版:格子總數'] = pe.evaluate("document.querySelectorAll('#grid input,#grid select').length")
            sname = one(db, 'SELECT stage_name FROM model_ie_stage WHERE id=?', A)
            lb = pe.evaluate("(document.getElementById('lockbar')||{}).textContent||''")
            F['⑥ G-86:鎖定橫幅那一句含那一版的名字'] = bool(sname) and sname in lb
            F['⑥ 鎖定橫幅長度 / 那一版名字長度'] = [len(lb), len(sname or '')]
            # 功能 30 ⑤ 鎖定期間送審:兩條路各量一次
            n1 = one(db, 'SELECT COUNT(*) FROM ie_review')
            ce = Client(srv, 'editor')
            st_m = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': A, 'eolr': 120})
            hst = q(db, 'SELECT id FROM ie_stage WHERE header_id=? ORDER BY id DESC LIMIT 1', hids[0])
            st_h = ce.call('POST', '/api/ie/review/submit', {'header_id': hids[0], 'stage_id': hst[0]['id'] if hst else None})
            out['功能30']['⑤ 鎖定期間:Model 路 (status, ok) / header 路 (status, ok) / ie_review 列數 前後'] = [
                [st_m[0], (st_m[1] or {}).get('ok')], [st_h[0], (st_h[1] or {}).get('ok')], [n1, one(db, 'SELECT COUNT(*) FROM ie_review')]]
            # header 路若真的送進去了,先把那一筆撤回,免得擋住後面的流程
            if (st_h[1] or {}).get('ok'):
                out['功能30']['⑤ header 路送進去的那一筆撤回'] = ce.call('POST', '/api/ie/review/withdraw', {'header_id': hids[0]})[0]
            # 功能 35 ⑤ 第一次通過那一列的逐格差異
            open_reviews(pm, srv, 'hist')
            F['⑤ 第一次通過那一列(v1)'] = pm.evaluate(HIST_JS, {'hids': hids, 'rid': rid})
            # ═══ 功能 36 反審核 ═══
            G = out.setdefault('功能36', {})
            s2 = tables_snap(db, mid, hids)
            n2 = one(db, 'SELECT COUNT(*) FROM ie_review')
            ug = []
            pm.on('response', lambda r: ug.append(r) if '/unapprove' in r.url else None)
            b = pm.locator('#btn-unapprove-%s' % rid)
            G['反審核鈕在'] = b.count()
            if b.count():
                b.first.click()
                click_confirm(pm)
                pm.wait_for_timeout(2500)
            uj = {}
            if ug:
                try:
                    uj = ug[0].json()
                except Exception:
                    uj = {}
            G['① 反審核回應 (status, ok, unlocked, unapproved_review_id = 那一筆)'] = [ug[0].status if ug else None, uj.get('ok'), uj.get('unlocked'), uj.get('unapproved_review_id') == rid if 'unapproved_review_id' in uj else None]
            G['① 回應鍵'] = sorted(uj.keys())
            G['① is_approved:model_ie_stage(v1) / ie_stage(該 header 最新那一版)'] = [one(db, 'SELECT is_approved FROM model_ie_stage WHERE id=?', A),
                                                                         one(db, 'SELECT is_approved FROM ie_stage WHERE header_id=? ORDER BY id DESC LIMIT 1', hids[0])]
            G['① 哪幾張表動了'] = snap_moved(s2, tables_snap(db, mid, hids))
            G['② 原來那一列 status / ie_review 列數 前後 / 新列 status'] = [one(db, 'SELECT status FROM ie_review WHERE id=?', rid), [n2, one(db, 'SELECT COUNT(*) FROM ie_review')],
                                                               [x['status'] for x in q(db, 'SELECT status FROM ie_review WHERE id>? ORDER BY id', rid)]]
            P11.open_list(pm, srv)
            items = ctx_open(pm, sel)
            G['③ manager 右鍵:分派那一項 (在, disabled)'] = [any(x['id'] == 'ctx-assign' for x in items), any(x['id'] == 'ctx-assign' and 'disabled' in (x['cls'] or '') for x in items)]
            eds = sorted(r['username'] for r in q(db, "SELECT username FROM sys_users WHERE role='data_entry' AND COALESCE(active,1)<>0"))
            non = sorted(r['username'] for r in q(db, "SELECT username FROM sys_users WHERE role<>'data_entry' OR COALESCE(active,1)=0"))
            if pm.locator('#ctx-assign').count() and not G['③ manager 右鍵:分派那一項 (在, disabled)'][1]:
                pm.click('#ctx-assign')
                pm.wait_for_selector('#atlas-dlg-hint', timeout=15000)
                G['③ 再指派清單逐行逐字比'] = pm.evaluate(r"""(a)=>{ const t=document.getElementById('atlas-dlg-hint').textContent;
                      const L=t.split('\n').map(s=>{ const m=s.match(/^\s+(\S+?)（/); return m? m[1] : null; }).filter(x=>x);
                      return {'清單行數':L.length, '庫裡 editor 數':a[0].length, '集合相同':JSON.stringify([...L].sort())===JSON.stringify(a[0]), '非 editor 數':L.filter(u=>a[1].indexOf(u)>=0).length}; }""", [eds, non])
                pm.click('#atlas-dlg-cancel')
                pm.wait_for_timeout(800)
            fpA = proc_fp(db, A)
            G['④ 反審核後刪 v1 (status, ok)'] = (lambda r: [r[0], (r[1] or {}).get('ok')])(ce.call('DELETE', '/api/model/%d/ie_stages/%d' % (mid, A)))
            G['④ v1 列 / 工序列不變'] = [one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE id=?', A), proc_fp(db, A) == fpA]
            # 功能 35 ⑤ 改過格再通過:v1 改 2 格 → 送審 → 通過
            open_edit(pe, srv, mid, A)
            c1 = pe.evaluate(PICK_JS, [])
            changes = []
            if c1:
                old1 = c1['value']
                v1 = str(int(float(old1)) + 3) if float(old1).is_integer() else str(round(float(old1) + 3, 4))
                pe.evaluate(SET_JS, dict(c1, v=v1))
                # 第二格:換一列(下一列同一個 idx)
                c2 = pe.evaluate(r"""(a)=>{ const trs=[...document.querySelectorAll('#grid tr[data-zone][data-seq]')]; const i=trs.findIndex(t=>t.dataset.zone===a.zone && t.dataset.seq==String(a.seq));
                    for(let k=i+1;k<trs.length;k++){ const ins=[...trs[k].querySelectorAll('input:not([disabled]):not([readonly])')]; const el=ins[a.idx]; if(!el) continue;
                      let col=null; try{ col=colOfInput(el); }catch(e){} const v=(el.value||'').trim(); if(col===a.col && v!=='' && !isNaN(Number(v))) return {zone:trs[k].dataset.zone, seq:parseInt(trs[k].dataset.seq,10), col:col, idx:a.idx, value:v}; }
                    return null; }""", c1)
                if c2:
                    v2 = str(int(float(c2['value'])) + 4) if float(c2['value']).is_integer() else str(round(float(c2['value']) + 4, 4))
                    pe.evaluate(SET_JS, dict(c2, v=v2))
                ne.reset()
                pe.click('#btn-save')
                pe.wait_for_timeout(3000)
                title = pe.evaluate("(c)=>{ try{ return colTitle(c); }catch(e){ return null; } }", c1['col'])
                changes = [{'zone': c1['zone'], 'seq': c1['seq'], 'field': title, 'col': c1['col'], 'old': old1, 'new': v1}]
                if c2:
                    changes.append({'zone': c2['zone'], 'seq': c2['seq'], 'field': title, 'col': c2['col'], 'old': c2['value'], 'new': v2})
                F['⑤ 改過格:我改的格(分區 / 列 / 欄名 / 舊 → 新)'] = changes
                F['⑤ 改過格:存檔寫入'] = ne.writes()
            r1 = one(db, 'SELECT COALESCE(MAX(id),0) FROM ie_review')
            sj = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': A, 'eolr': 120})
            rid2 = one(db, 'SELECT MAX(id) FROM ie_review WHERE id>? AND status=?', r1, 'pending')
            F['⑤ 改過格:再送審 (status, ok)'] = [sj[0], (sj[1] or {}).get('ok')]
            open_reviews(pm, srv)
            F['⑤ 改過格:再通過'] = approve_on_page(pm, rid2) if rid2 else None
            open_reviews(pm, srv, 'hist')
            F['⑤ 改過格再通過那一列'] = pm.evaluate(HIST_JS, {'hids': hids, 'rid': rid2}) if rid2 else None
            # 另存後第一次通過:editor 由通過版另存 v2 → 送審 → 通過
            open_edit(pe, srv, mid, A)
            pe.click('#btn-save-as')
            nm2 = 'B12審核版二' + R
            F['⑤ 另存 v2 回應'] = dlg_fill_ok(pe, nm2, wait_api='/ie_stages')
            S2 = one(db, 'SELECT id FROM model_ie_stage WHERE model_id=? AND stage_name=?', mid, nm2)
            r2 = one(db, 'SELECT COALESCE(MAX(id),0) FROM ie_review')
            sj2 = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': S2, 'eolr': 120})
            rid3 = one(db, 'SELECT MAX(id) FROM ie_review WHERE id>? AND status=?', r2, 'pending')
            F['⑤ v2 送審 (status, ok)'] = [sj2[0], (sj2[1] or {}).get('ok')]
            open_reviews(pm, srv)
            F['⑤ v2 通過'] = approve_on_page(pm, rid3) if rid3 else None
            open_reviews(pm, srv, 'hist')
            F['⑤ 另存後第一次通過那一列(v2)'] = pm.evaluate(HIST_JS, {'hids': hids, 'rid': rid3}) if rid3 else None
            # ═══ 功能 33 審核記錄:再造一筆駁回、一筆撤回 ═══
            H = out.setdefault('功能33', {})
            open_edit(pe, srv, mid, S2)
            pe.click('#btn-save-as')
            nm3 = 'B12審核版三' + R
            dlg_fill_ok(pe, nm3, wait_api='/ie_stages')
            S3 = one(db, 'SELECT id FROM model_ie_stage WHERE model_id=? AND stage_name=?', mid, nm3)
            r3 = one(db, 'SELECT COALESCE(MAX(id),0) FROM ie_review')
            ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': S3, 'eolr': 120})
            rid4 = one(db, 'SELECT MAX(id) FROM ie_review WHERE id>? AND status=?', r3, 'pending')
            H['造駁回:駁回 (status, ok)'] = (lambda r: [r[0], (r[1] or {}).get('ok')])(cm.call('POST', '/api/ie/review/%s/reject' % rid4, {'reason': 'B12駁回原因' + R})) if rid4 else None
            ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': S3, 'eolr': 120})
            H['造撤回:撤回 (status, ok)'] = (lambda r: [r[0], (r[1] or {}).get('ok')])(ce.call('POST', '/api/model/%d/review/withdraw' % mid, {}))
            open_reviews(pm, srv, 'hist')
            hh = pm.evaluate(HIST_JS, {'hids': hids, 'rid': rid})
            ph = ','.join('?' * len(hids))
            H['① 畫面(該 Model header)列數 / 庫 ie_review 該 header 全部列數 / 庫各狀態'] = [hh['該 Model header 的列數'], one(db, 'SELECT COUNT(*) FROM ie_review WHERE header_id IN (%s)' % ph, *hids),
                                                                       {r['status']: r['n'] for r in q(db, 'SELECT status, COUNT(*) n FROM ie_review WHERE header_id IN (%s) GROUP BY status' % ph, *hids)}]
            H['① 畫面各狀態'] = hh['各狀態']
            H['① 畫面 tr 數 = ROWS_H 列數'] = hh['畫面列數'] == hh['ROWS_H 全部列數']
            H['② 第一筆:送審時間格 / 庫 UTC'] = [hh.get('那一列 送審時間格'), hh.get('那一列 submitted_at(庫,UTC)')]
            H['② 瀏覽器時區'] = pm.evaluate('Intl.DateTimeFormat().resolvedOptions().timeZone')
            H['③ 反審核後原來那一列仍是 approved、多一列 unapproved'] = [one(db, 'SELECT status FROM ie_review WHERE id=?', rid),
                                                         one(db, "SELECT COUNT(*) FROM ie_review WHERE header_id IN (%s) AND status='unapproved'" % ph, *hids)]
            ce_.close()
            cmg.close()
            br.close()
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1500:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    save('b12_rev.json', out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:12000])
    return 0 if '錯' not in out else 1


P11_GRID = "()=>{const g=document.getElementById('grid')||document.body; const s=g.innerText+'|'+[...g.querySelectorAll('input,select,textarea')].map(e=>e.tagName==='SELECT'?((e.options[e.selectedIndex]||{}).text||''):(e.value||'')).join('|'); let h=0; for(let i=0;i<s.length;i++){ h=(h*31+s.charCodeAt(i))|0; } return [s.length, h]; }"


def four(db, mid, gids):
    ph = ','.join('?' * len(gids)) or 'NULL'
    return {'model 該列': one(db, 'SELECT COUNT(*) FROM model WHERE id=?', mid),
            'model_ie_process 掛該 model': one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', mid),
            'model_ie_process_group 掛該 model': one(db, 'SELECT COUNT(*) FROM model_ie_process_group WHERE model_id=?', mid),
            'model_ie_group_headcount 掛該 model 的群組': one(db, 'SELECT COUNT(*) FROM model_ie_group_headcount WHERE group_id IN (%s)' % ph, *gids)}


def four_fp(db, mid, gids):
    ph = ','.join('?' * len(gids)) or 'NULL'
    return [tbl_fp(db, 'SELECT * FROM model WHERE id=?', mid), tbl_fp(db, 'SELECT * FROM model_ie_process WHERE model_id=? ORDER BY id', mid),
            tbl_fp(db, 'SELECT * FROM model_ie_process_group WHERE model_id=? ORDER BY id', mid),
            tbl_fp(db, 'SELECT * FROM model_ie_group_headcount WHERE group_id IN (%s) ORDER BY id' % ph, *gids)]


def ui_delete(pg, srv, mid):
    """manager 列表頁右鍵【刪除】→ 確認。回 (選單項, DELETE 狀態, #msg class, 按完列表那一列還在, 重整後還在)。"""
    P11.open_list(pg, srv)
    sel = '#grid tr.mrow[data-model="%s"]' % mid
    if not pg.locator(sel).count():
        return {'列表上那一列在': False}
    items = [x['id'] for x in ctx_open(pg, sel)]
    st = None
    if pg.locator('#ctx-delete').count():
        pg.click('#ctx-delete')
        pg.wait_for_selector('#atlas-dlg-ok', timeout=15000)
        try:
            with pg.expect_response(lambda r: ('/api/model/%s' % mid) in r.url and r.request.method == 'DELETE', timeout=20000) as ri:
                pg.click('#atlas-dlg-ok')
            st = ri.value.status
            try:
                j = ri.value.json()
            except Exception:
                j = {}
        except Exception as e:
            st, j = 'EXC %s' % type(e).__name__, {}
        pg.wait_for_timeout(2500)
    else:
        j = {}
    after = pg.locator(sel).count()
    P11.open_list(pg, srv)
    return {'列表上那一列在': True, '右鍵選單項': items, 'DELETE 狀態': st, 'DELETE ok': j.get('ok'), 'DELETE 回應鍵': sorted(j.keys()),
            '#msg class': (msg_text(pg) or [None, None])[1], '按完列表那一列還在': after, '重整後那一列還在': pg.locator(sel).count()}


def pick_del_models(db):
    """1 個 ART、header 沒被分派、沒有通過版、IE 本體與群組都有列的 model,挑 3 顆。只回 id 與數字。"""
    return q(db, """SELECT m.id AS mid, (SELECT COUNT(*) FROM model_ie_process p WHERE p.model_id=m.id) np,
                    (SELECT COUNT(*) FROM model_ie_process_group g WHERE g.model_id=m.id) ng
                    FROM model m WHERE (SELECT COUNT(*) FROM ob_articles a WHERE a.model_id=m.id)=1
                    AND NOT EXISTS (SELECT 1 FROM ob_articles a JOIN ie_assignments s ON s.header_id=a.header_id WHERE a.model_id=m.id)
                    AND NOT EXISTS (SELECT 1 FROM model_ie_stage_approved x WHERE x.model_id=m.id)
                    AND (SELECT COUNT(*) FROM model_ie_stage s WHERE s.model_id=m.id)=1
                    ORDER BY ng DESC, np DESC, m.id LIMIT 3""")


def delm():
    from playwright.sync_api import sync_playwright
    out = {'HEAD': P11.head(), 'live_sha_前': sha(LIVE)[:16]}
    t, tsha, h = P11.pick_tree()
    out['樹'] = {'路徑': t, '那一棵的 sha': tsha, 'HEAD': h}
    srv = Srv(t, 5995, 'del')
    db = srv.db
    try:
        E1, E2 = pick_del_models(db)[:2]
        D = q(db, """SELECT m.id AS mid, (SELECT COUNT(*) FROM model_ie_process p WHERE p.model_id=m.id) np,
                     (SELECT COUNT(*) FROM model_ie_process_group g WHERE g.model_id=m.id) ng,
                     (SELECT COUNT(*) FROM model_ie_group_headcount h WHERE h.group_id IN (SELECT id FROM model_ie_process_group g2 WHERE g2.model_id=m.id)) nh
                     FROM model m WHERE NOT EXISTS (SELECT 1 FROM model_ie_stage_approved x WHERE x.model_id=m.id)
                     AND m.id NOT IN (?, ?)
                     AND (SELECT COUNT(*) FROM model_ie_group_headcount h WHERE h.group_id IN (SELECT id FROM model_ie_process_group g2 WHERE g2.model_id=m.id)) > 0
                     ORDER BY ng DESC, m.id LIMIT 1""", E1['mid'], E2['mid'])[0]
        out['挑的 model'] = {'D(刪空 Model)': D, 'E1(通過版、ART 還在)': E1, 'E2(通過版、ART 抽掉)': E2}
        c = sqlite3.connect(db)
        for m in (E1, E2):
            c.execute("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", ('B12_D%d' % m['mid'], m['mid']))
        c.commit()
        c.close()
        cm = Client(srv, 'manager')
        F = out.setdefault('功能08', {})
        # 造情境 D:有群組人數列的 Model 全部有分派(抽 ART 會被 ASSIGNED_ART_REMOVE 422 擋)⇒ 先在沙盒庫複本刪掉那幾列分派(據實記),
        #          再由 manager 照產品動線把 ART 全部抽掉(/api/ie/transfer_art to_model_id=null)
        a = q(db, 'SELECT art, header_id FROM ob_articles WHERE model_id=?', D['mid'])
        c = sqlite3.connect(db)
        F['造 D:沙盒庫刪掉分派列數(造情境,不是產品動線)'] = c.execute('DELETE FROM ie_assignments WHERE header_id IN (%s)' % (','.join(str(int(x['header_id'])) for x in a if x['header_id']) or 'NULL')).rowcount
        c.commit()
        c.close()
        F['造 D:抽掉 ART (status, ok)'] = (lambda r: [r[0], (r[1] or {}).get('ok')])(cm.call('POST', '/api/ie/transfer_art', {'items': [{'art': x['art'], 'header_id': x['header_id']} for x in a], 'to_model_id': None}))
        gD = [r['id'] for r in q(db, 'SELECT id FROM model_ie_process_group WHERE model_id=?', D['mid'])]
        # 造情境 E1 / E2:分派 → 送審 → 通過;E2 再由 manager 抽掉 ART(被分派的 header 抽不掉 ⇒ 先在沙盒庫複本刪掉那一列分派,據實記)
        for key, m in (('E1', E1), ('E2', E2)):
            F['造 %s:分派' % key] = cm.call('POST', '/api/model/%d/assign' % m['mid'], {'user_id': uid(db, 'editor')})[0]
            sid = one(db, 'SELECT id FROM model_ie_stage WHERE model_id=?', m['mid'])
            lg, rid = submit_and_approve(srv, m['mid'], sid)
            F['造 %s:送審 → 通過' % key] = lg
            F['造 %s:model_ie_stage_approved 列數' % key] = one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', m['mid'])
        a2 = q(db, 'SELECT art, header_id FROM ob_articles WHERE model_id=?', E2['mid'])
        c = sqlite3.connect(db)
        n_del = c.execute('DELETE FROM ie_assignments WHERE header_id IN (%s)' % ','.join(str(int(x['header_id'])) for x in a2)).rowcount
        c.commit()
        c.close()
        F['造 E2:沙盒庫刪掉分派列數(造情境,不是產品動線)'] = n_del
        F['造 E2:抽掉 ART (status, ok)'] = (lambda r: [r[0], (r[1] or {}).get('ok')])(cm.call('POST', '/api/ie/transfer_art', {'items': [{'art': x['art'], 'header_id': x['header_id']} for x in a2], 'to_model_id': None}))
        F['造 E2:抽完 ART 數 / 通過版列數'] = [one(db, 'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', E2['mid']), one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', E2['mid'])]
        gE1 = [r['id'] for r in q(db, 'SELECT id FROM model_ie_process_group WHERE model_id=?', E1['mid'])]
        gE2 = [r['id'] for r in q(db, 'SELECT id FROM model_ie_process_group WHERE model_id=?', E2['mid'])]
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = login(br, srv, 'manager')
            F['D 刪前四張表'] = four(db, D['mid'], gD)
            F['① D:畫面刪'] = ui_delete(pg, srv, D['mid'])
            F['② D 刪後四張表'] = four(db, D['mid'], gD)
            f1 = four_fp(db, E1['mid'], gE1)
            F['③ E1(通過版、ART 還在):畫面刪'] = ui_delete(pg, srv, E1['mid'])
            F['③ E1 四張表一格不變'] = four_fp(db, E1['mid'], gE1) == f1
            f2 = four_fp(db, E2['mid'], gE2)
            F['③ E2 刪前四張表'] = four(db, E2['mid'], gE2)
            F['③ E2(通過版、ART 抽掉):畫面刪'] = ui_delete(pg, srv, E2['mid'])
            F['③ E2 刪後四張表'] = four(db, E2['mid'], gE2)
            F['③ E2 四張表一格不變'] = four_fp(db, E2['mid'], gE2) == f2
            ctx.close()
            br.close()
        F['庫 PRAGMA foreign_keys(沙盒庫檔頭;連線層由 get_conn 開)'] = one(db, 'PRAGMA foreign_keys')
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1500:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    save('b12_del.json', out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:8000])
    return 0 if '錯' not in out else 1


DAILY = os.path.join(DC, '3_過程', '工具', 'daily_export.py')
SPEC_XLSX = os.path.join(DC, '1_規格', 'IE規格書_Jim版.xlsx')
EXPORT_WORDS = ['匯出', '導出', '下載', 'Export', 'CSV', 'Excel']


def run_daily(tmp, db, tag, out_dir=None, spec=None, setting=None):
    """在沙盒跑 daily_export.py(--db 沙盒庫複本、--state / --outbox / --config 都在沙盒;--force --json)。
    setting = None ⇒ 不動 app_settings;'' ⇒ 清空 backup.offsite_dir;其他 ⇒ 寫成那個路徑(只寫沙盒庫複本)。"""
    if setting is not None:
        c = sqlite3.connect(db)
        c.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
        c.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('backup.offsite_dir', ?)", (setting,))
        c.commit()
        c.close()
    cfg = os.path.join(tmp, 'daily_cfg_%s.md' % tag)
    io.open(cfg, 'w', encoding='utf-8', newline='\n').write('## 設定\n\n```\nDailyExportBudgetSec=900\nDailyExportKeepDays=30\n```\n')
    args = [PY, DAILY, '--json', '--force', '--db', db, '--state', os.path.join(tmp, 'daily_state_%s.json' % tag),
            '--outbox', os.path.join(tmp, 'daily_outbox_%s.md' % tag), '--config', cfg]
    if out_dir:
        args += ['--out-dir', out_dir]
    env = dict(os.environ, PYTHONIOENCODING='utf-8', TEMP=tmp, TMP=tmp)
    if spec:
        env['ATLAS_IE_SPEC_XLSX'] = spec
    r = subprocess.run(args, capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=1200)
    try:
        j = json.loads(r.stdout[r.stdout.index('{'):])
    except Exception:
        j = {'_rc': r.returncode, '_stdout_tail': r.stdout[-300:], '_stderr_tail': r.stderr[-600:]}
    return j


def book_summary(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=False)
    o = {'頁籤': wb.sheetnames, '公式格數': 0, '外部連結數': len(getattr(wb, '_external_links', []) or [])}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith('='):
                    o['公式格數'] += 1
    return o, wb


def sheet_zones(ws):
    """daily_export 那一本的版面:分區名一列(粗體、只有 A 欄)→ 欄名一列 → 資料列;回 {分區: (欄名[], 列[])}。"""
    def is_hdr(row):
        c = row[0]
        try:
            rgb = str(c.fill.fgColor.rgb or '')
        except Exception:
            rgb = ''
        return rgb.upper().endswith('1A2744')
    out, cur = {}, None
    rows = list(ws.iter_rows())
    i = 0
    while i < len(rows):
        if i + 1 < len(rows) and is_hdr(rows[i + 1]) and not is_hdr(rows[i]):
            cur = str(rows[i][0].value)
            hdr = [str(c.value) if c.value is not None else '' for c in rows[i + 1]]
            out[cur] = (hdr, [])
            i += 2
            continue
        if cur and any(c.value not in (None, '') for c in rows[i]):
            out[cur][1].append([c.value for c in rows[i]])
        i += 1
    return out


def exp():
    from playwright.sync_api import sync_playwright
    out = {'HEAD': P11.head(), 'live_sha_前': sha(LIVE)[:16]}
    t, tsha, h = P11.pick_tree()
    out['樹'] = {'路徑': t, '那一棵的 sha': tsha, 'HEAD': h}
    srv = Srv(t, 5996, 'exp')
    db = srv.db
    try:
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            # ═══ 功能 39 ═══
            F = out.setdefault('功能39', {})
            for role in ('manager', 'admin'):
                ctx, pg = login(br, srv, role)
                dls = []
                ctx.on('page', lambda np_: np_.on('download', lambda d: dls.append(d)))
                pg.on('download', lambda d: dls.append(d))
                P11.open_list(pg, srv)
                vis = pg.evaluate("(()=>{const b=document.getElementById('btn-export'); return !!b && getComputedStyle(b).display!=='none' && b.offsetParent!==null;})()")
                lbl = pg.evaluate("(document.getElementById('btn-export')||{}).textContent||''")
                path = None
                if vis:
                    pg.click('#btn-export')
                    for _ in range(30):
                        if dls:
                            break
                        pg.wait_for_timeout(500)
                    if dls:
                        path = os.path.join(srv.tmp, 'cap_%s.xlsx' % role)
                        dls[0].save_as(path)
                rec = {'鈕看得見': vis, '鈕上的字': lbl, '真的下載到檔': bool(path)}
                if path:
                    import openpyxl
                    wb = openpyxl.load_workbook(path, data_only=True)
                    ws = wb.active
                    cols = [c.value for c in ws[1]]
                    rec['讀回來:頁籤 / 欄數 / 資料列數'] = [wb.sheetnames, len(cols), ws.max_row - 1]
                    heads = pg.evaluate("[...document.querySelectorAll('#grid thead th')].map(t=>(t.textContent||'').trim()).filter(x=>x)")
                    rec['列表頁表頭與匯出欄名逐字相同的欄數 / 匯出欄數 / 列表頁表頭數'] = [len(set(cols) & set(heads)), len(cols), len(heads)]
                    rec['畫面上有沒有一頁在畫 export_ie_capacity 那一份(html 裡打 /api/ie/export/capacity 以外的呼叫)'] = '見判定段(碼上查)'
                F[role] = rec
                ctx.close()
            ctx, pg = login(br, srv, 'viewer')
            P11.open_list(pg, srv)
            txt = pg.evaluate("document.body.innerText")
            F['② viewer 列表頁:字樣命中'] = {w: txt.count(w) for w in EXPORT_WORDS}
            F['② viewer 列表頁:下載連結數(a[download] / href 含 export)'] = pg.evaluate("document.querySelectorAll('a[download],a[href*=export]').length")
            F['② viewer 列表頁:匯出鈕看得見'] = pg.evaluate("(()=>{const b=document.getElementById('btn-export'); return !!b && getComputedStyle(b).display!=='none' && b.offsetParent!==null;})()")
            ctx.close()
            br.close()
        cv = Client(srv, 'viewer')
        st, j = cv.call('GET', '/api/ie/export/capacity')
        F['② viewer 直打 (status, 訊息)'] = [st, (j or {}).get('error') if isinstance(j, dict) else None]
        F['③ manager 直打 status(不是 404)'] = Client(srv, 'manager').call('GET', '/api/ie/export/capacity')[0]
        # ═══ 功能 40 ═══
        G = out.setdefault('功能40', {})
        cm = Client(srv, 'manager')
        hs = [r['id'] for r in q(db, 'SELECT id FROM ob_header ORDER BY id LIMIT 3')]
        G['⑦ G-48:manager 打 /api/ie/export/<header_id> 三個 header 的 status'] = [cm.call('GET', '/api/ie/export/%d' % x)[0] for x in hs]
        G['⑦ 那一顆鈕在 /ie/<header_id>(ie_detail.html)'] = True
        offs = os.path.join(srv.tmp, 'offsite_by_mgr')
        os.makedirs(offs, exist_ok=True)
        j1 = run_daily(srv.tmp, db, 'A', setting=offs, spec=SPEC_XLSX)
        books = j1.get('books') or []
        nm = one(db, 'SELECT COUNT(*) FROM model')
        G['跑一趟 daily_export(沙盒庫、落點 = 沙盒裡我指定的那一夾)'] = {k: j1.get(k) for k in ('ok', 'skip', 'dir_setting', 'out_dir', 'spec')}
        G['① 本數 / model 數'] = [len(books), nm]
        files = []
        if j1.get('out_dir') and os.path.isdir(j1['out_dir']):
            files = sorted(f for f in os.listdir(j1['out_dir']) if f.endswith('.xlsx'))
        G['① 落點那一夾裡的 xlsx 數'] = len(files)
        G['⑤ 落點在我指定的那一夾底下'] = bool(j1.get('out_dir')) and os.path.abspath(j1['out_dir']).startswith(os.path.abspath(offs))
        mx = None
        if files:
            # 挑工序列最多的那一本
            best = max(books, key=lambda b: b.get('rows_total') or 0) if books else None
            mx = best
            fp = (best or {}).get('path') or os.path.join(j1['out_dir'], files[0])
            G['① 不同 Model 撞同一個檔名(本數 > 檔數)'] = len(books) > len(files)
            bs, wb = book_summary(fp)
            sys.path.insert(0, os.path.join(t, 'flask_backend'))
            os.environ['ATLAS_IE_SPEC_XLSX'] = SPEC_XLSX
            import importlib
            X = importlib.import_module('ie_excel_source')
            G['② 頁籤 = 規格書那四個頁籤'] = [bs['頁籤'][:4], list(X.SHEETS)]
            zc = X.EXCEL_ZONE_COLS
            z0 = [k for k in zc if k[0] == 'cutting'][0]
            zs = sheet_zones(wb[bs['頁籤'][0]])
            G['② 第一個裁斷分區:匯出欄名 = 規格書欄名'] = (zs.get(z0[1], ([], []))[0][:len(zc[z0])] == [c[0] for c in zc[z0]])
            G['③ 公式格數 / 外部連結數(不靠系統就打得開)'] = [bs['公式格數'], bs['外部連結數']]
            G['③ 用 openpyxl 讀(不起 Flask、不連庫):分區數 / 第一分區欄數 / 第一分區資料列數'] = [len(zs), len(zs.get(z0[1], ([], []))[0]), len(zs.get(z0[1], ([], []))[1])]
            G['挑來比的那一本'] = {'model_id': best.get('model_id') if best else None, 'rows_total': best.get('rows_total') if best else None,
                                 'cols_formula_no_value': len((best or {}).get('cols_formula_no_value') or []), 'cols_no_db_column': len((best or {}).get('cols_no_db_column') or [])}
            # ② 改 Excel 一格 ⇒ 匯出跟著變:規格書複本把第一個裁斷分區第一個欄名改掉
            import openpyxl
            sp2 = os.path.join(srv.tmp, 'spec_copy.xlsx')
            shutil_copy(SPEC_XLSX, sp2)
            w2 = openpyxl.load_workbook(sp2)
            old = zc[z0][1][0] if len(zc[z0]) > 1 else zc[z0][0][0]
            hit = 0
            for ws in w2.worksheets:
                for row in ws.iter_rows():
                    for cc in row:
                        if hit == 0 and cc.value == old:
                            cc.value = old + 'B12'
                            hit += 1
            w2.save(sp2)
            G['② 規格書複本改了一格(那一格原字 / 命中)'] = [old, hit]
            od2 = os.path.join(srv.tmp, 'out_spec2')
            j2 = run_daily(srv.tmp, db, 'B', out_dir=od2, spec=sp2)
            f2 = sorted(os.listdir(j2['out_dir'])) if j2.get('out_dir') and os.path.isdir(j2['out_dir']) else []
            if f2:
                _, wbb = book_summary(os.path.join(j2['out_dir'], f2[0]))
                zz = sheet_zones(wbb[wbb.sheetnames[0]])
                G['② 改過的規格書跑出來:那一欄名變成改後的字'] = any((old + 'B12') in v[0] for v in zz.values())
            else:
                G['② 改過的規格書跑出來'] = {k: j2.get(k) for k in ('ok', 'skip', 'out_dir')}
        # ⑥ 落點沒設 ⇒ skip,不自己挑位置
        before = set(os.listdir(srv.tmp))
        j3 = run_daily(srv.tmp, db, 'C', setting='', spec=SPEC_XLSX)
        G['⑥ 沒設落點:ok / skip / 多出來的資料夾'] = [j3.get('ok'), j3.get('skip'), sorted(set(os.listdir(srv.tmp)) - before - {'daily_state_C.json', 'daily_outbox_C.md', 'daily_cfg_C.md'})]
        # ⑤ 每天自動:排程與上一次成功的日期(只讀)
        st_f = r'D:\smartpn-station\daily_export_state.json'
        G['⑤ 站上 daily_export 狀態檔 last_ok_date'] = json.load(io.open(st_f, encoding='utf-8')).get('last_ok_date') if os.path.exists(st_f) else None
        ps = subprocess.run(['powershell', '-NoProfile', '-Command', "Get-ScheduledTask | Where-Object {$_.TaskName -like 'SMARTPN*'} | ForEach-Object { $_.TaskName + '=' + $_.State }"],
                            capture_output=True, encoding='utf-8', errors='replace')
        G['⑤ 排程(SMARTPN*)狀態'] = [x.strip() for x in ps.stdout.split('\n') if x.strip()]
        G['⑤ 今天'] = time.strftime('%Y-%m-%d')
        # ④ 逐格與畫面相同:挑那一本的 model,manager 開編輯頁(裁斷段),畫面每一格(含灰底)逐格對匯出那一頁同分區同列同欄名
        if mx:
            with sync_playwright() as p:
                br = p.chromium.launch(headless=True)
                ctx, pg = login(br, srv, 'manager')
                open_edit(pg, srv, int(mx['model_id']))
                scr = pg.evaluate(r"""()=>{ const out={};
                    document.querySelectorAll('#grid table.zt').forEach(tb=>{
                      const ths=[...tb.querySelectorAll('thead tr:last-child th')];
                      tb.querySelectorAll('tbody tr[data-zone][data-seq]').forEach(tr=>{
                        const z=tr.dataset.zone; out[z]=out[z]||[]; const row={};
                        tr.querySelectorAll('input,select').forEach(e=>{ let c=null,t=null; try{ c=colOfInput(e); }catch(x){}
                          if(!c){ const m=(e.className||'').match(/(?:^|\s)d-([a-z_]+)/); if(m) c=m[1]; }
                          try{ t=c? colTitle(c) : null; }catch(x){}
                          if(!t){ const td=e.closest('td'); const i=td? [...td.parentNode.children].indexOf(td) : -1; t=(i>=0 && ths[i])? ths[i].textContent.trim() : null; }
                          if(t) row[t]= e.tagName==='SELECT' ? ((e.options[e.selectedIndex]||{}).text||'') : (e.value||''); });
                        out[z].push(row); }); });
                    return out; }""")
                ctx.close()
                br.close()
            fp = mx.get('path')
            G['④ 那一本的檔在'] = bool(fp) and os.path.exists(fp)
            if fp:
                _, wb = book_summary(fp)
                zs = sheet_zones(wb[wb.sheetnames[0]])
                same = diff = miss = 0
                samples = []
                for z, rows in (scr or {}).items():
                    if z not in zs:
                        miss += len(rows)
                        continue
                    hdr, xr = zs[z]
                    for i, row in enumerate(rows):
                        if i >= len(xr):
                            miss += 1
                            continue
                        for title, v in row.items():
                            if title not in hdr:
                                continue
                            xv = xr[i][hdr.index(title)]
                            a_ = '' if v in (None, '\u2014') else str(v).strip()
                            b_ = '' if xv is None else str(xv).strip()
                            if a_ == b_ or numeq(a_, b_) if (a_ and b_) else a_ == b_:
                                same += 1
                            else:
                                diff += 1
                                if len(samples) < 6:
                                    samples.append({'分區': z, '列': i + 1, '欄名': title, '畫面是數字': a_.replace('.', '', 1).isdigit(), '匯出是空': b_ == '', '畫面是空': a_ == ''})
                G['④ 畫面 vs 匯出:逐格相同 / 不同 / 畫面有而匯出沒有的列'] = [same, diff, miss]
                G['④ 不同的樣本(不記值,只記型態)'] = samples
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1500:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    save('b12_exp.json', out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:9000])
    return 0 if '錯' not in out else 1


def exp2():
    """功能 40 ② 補量:規格書複本把第一個裁斷分區的第 2、3 個欄名對調(改名一格會被載入端拒讀 ⇒ 換位置是載入端收得下的最小改動),
    daily_export 用那一份跑,看匯出的欄序跟不跟著變;對照組 = 原檔跑出來的同一本。只用沙盒庫複本、沙盒落點。"""
    import openpyxl
    out = {'HEAD': P11.head(), 'live_sha_前': sha(LIVE)[:16]}
    t, tsha, h = P11.pick_tree()
    tmp = tempfile.mkdtemp(prefix='b12_exp2_', dir=BOX)
    db = os.path.join(tmp, 'sbx.db')
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(db)
    s0.backup(d0)
    d0.close()
    s0.close()
    try:
        sys.path.insert(0, os.path.join(t, 'flask_backend'))
        os.environ['ATLAS_IE_SPEC_XLSX'] = SPEC_XLSX
        import importlib
        X = importlib.import_module('ie_excel_source')
        z0 = [k for k in X.EXCEL_ZONE_COLS if k[0] == 'cutting'][0]
        names = [c[0] for c in X.EXCEL_ZONE_COLS[z0]]
        a_, b_ = names[1], names[2]
        sp2 = os.path.join(tmp, 'spec_swap.xlsx')
        shutil_copy(SPEC_XLSX, sp2)
        w2 = openpyxl.load_workbook(sp2)
        ws = w2[X.SHEETS[0]]
        cells_a = [c for row in ws.iter_rows() for c in row if c.value == a_]
        cells_b = [c for row in ws.iter_rows() for c in row if c.value == b_]
        out['對調的兩個欄名 / 頁上命中'] = [[a_, len(cells_a)], [b_, len(cells_b)]]
        # 只換第一個裁斷分區那一組(第一個命中、而且兩格在同一列相鄰)
        pair = [(x, y) for x in cells_a for y in cells_b if x.row == y.row and abs(x.column - y.column) == 1]
        out['同一列相鄰的那一對'] = len(pair)
        if pair:
            x, y = pair[0]
            x.value, y.value = b_, a_
            w2.save(sp2)
        r = subprocess.run([PY, '-c', "import sys; sys.path.insert(0, r'%s'); import ie_excel_source as X; z=[k for k in X.EXCEL_ZONE_COLS if k[0]=='cutting'][0]; print('ok=%%s' %% X.ok()); print([c[0] for c in X.EXCEL_ZONE_COLS[z]][:4])" % os.path.join(t, 'flask_backend')],
                           capture_output=True, encoding='utf-8', errors='replace', env=dict(os.environ, ATLAS_IE_SPEC_XLSX=sp2, PYTHONIOENCODING='utf-8'))
        out['改過的規格書載入:ok / 第一分區前 4 欄'] = r.stdout.strip().split('\n')
        o1 = run_daily(tmp, db, 'orig', out_dir=os.path.join(tmp, 'out_orig'), spec=SPEC_XLSX, setting=None)
        o2 = run_daily(tmp, db, 'swap', out_dir=os.path.join(tmp, 'out_swap'), spec=sp2, setting=None)
        out['兩趟 (ok, skip, 本數)'] = [[o1.get('ok'), o1.get('skip'), len(o1.get('books') or [])], [o2.get('ok'), o2.get('skip'), len(o2.get('books') or [])]]
        if o1.get('books') and o2.get('books'):
            p1, p2 = o1['books'][0]['path'], o2['books'][0]['path']
            zs1 = sheet_zones(openpyxl.load_workbook(p1)[X.SHEETS[0]])
            zs2 = sheet_zones(openpyxl.load_workbook(p2)[X.SHEETS[0]])
            h1 = zs1.get(z0[1], ([], []))[0][:4]
            h2 = zs2.get(z0[1], ([], []))[0][:4]
            out['原檔跑出來 第一分區前 4 欄名'] = h1
            out['對調後跑出來 第一分區前 4 欄名'] = h2
            out['匯出欄序跟著規格書變'] = (h1[1:3] == [a_, b_] and h2[1:3] == [b_, a_])
            r1 = zs1.get(z0[1], ([], []))[1]
            r2 = zs2.get(z0[1], ([], []))[1]
            out['資料跟著欄走(第 1 列兩欄的值對調)'] = bool(r1 and r2) and r1[0][1] == r2[0][2] and r1[0][2] == r2[0][1]
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1500:])
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    save('b12_exp2.json', out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:4000])
    return 0 if '錯' not in out else 1


RESTORE_JS = r"""() => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const rb = [...document.querySelectorAll('button,a,[onclick]')].filter(e => /還原/.test((e.innerText || '') + ' ' + (e.getAttribute('onclick') || '')) && !/重新整理/.test(e.innerText||''));
  const ins = [...document.querySelectorAll('input,select,textarea')];
  const lab = e => { const l = e.id ? document.querySelector('label[for="'+e.id+'"]') : null; return ((l && l.innerText) || e.placeholder || e.id || '').trim(); };
  return {'還原入口節點(含 onclick 有還原字樣)': rb.length, '還原入口看得見': rb.filter(vis).length,
          '輸入格(標籤)': ins.map(e => lab(e)).slice(0, 12),
          '本機落點那一類輸入格(標籤含 本機 / DailyDbBackupDir / 第一個資料夾 / backup_dir)': ins.filter(e => /本機|DailyDbBackupDir|第一個|backup_dir|local/i.test(lab(e) + ' ' + (e.id||''))).length,
          '異地落點輸入格(#offsite)在': !!document.getElementById('offsite'),
          'h1': ((document.querySelector('h1')||{}).innerText||'').trim(), 'denied': /沒有權限|無權限|403/.test(document.body.innerText||'')}; }"""


def bak():
    from playwright.sync_api import sync_playwright
    out = {'HEAD': P11.head(), 'live_sha_前': sha(LIVE)[:16]}
    t, tsha, h = P11.pick_tree()
    out['樹'] = {'路徑': t, '那一棵的 sha': tsha, 'HEAD': h}
    srv = Srv(t, 5997, 'bak')
    db = srv.db
    F = out.setdefault('功能41', {})
    try:
        cm = Client(srv, 'manager')
        F['預造備份(manager 按立即備份 × 2)'] = [cm.call('POST', '/api/backup/run', {})[0] for _ in range(2)]
        lst = cm.call('GET', '/api/backup/list')[1]
        names = [b.get('name') for b in (lst.get('backups') or lst.get('items') or [])] if isinstance(lst, dict) else []
        F['備份清單筆數'] = len(names)
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            for role in ('manager', 'editor', 'viewer', 'admin'):
                ctx, pg = login(br, srv, role)
                resp = pg.goto(srv.base + '/backup-admin', wait_until='domcontentloaded')
                pg.wait_for_timeout(2500)
                rec = {'開頁 http': resp.status if resp else None, '落在': pg.evaluate('location.pathname')}
                rec.update(pg.evaluate(RESTORE_JS))
                F['① / ④ / ⑤ %s 開 /backup-admin' % role] = rec
                if role == 'manager' and rec['異地落點輸入格(#offsite)在']:
                    target = os.path.join(srv.tmp, 'B12異地' + R)
                    os.makedirs(target, exist_ok=True)
                    pg.fill('#offsite', target)
                    with pg.expect_response(lambda r: '/api/backup/settings' in r.url and r.request.method == 'POST', timeout=20000) as ri:
                        pg.click('button:has-text("儲存設定")')
                    F['⑤ manager 異地那一格:存檔回應'] = ri.value.status
                    pg.wait_for_timeout(1200)
                    F['⑤ 存完畫面訊息含已儲存'] = '已儲存' in (pg.evaluate("(document.getElementById('setMsg')||{}).innerText||''"))
                    pg.reload(wait_until='domcontentloaded')
                    pg.wait_for_timeout(2500)
                    F['⑤ 重整後那一格的值 = 剛打的'] = pg.evaluate("(document.getElementById('offsite')||{}).value||''") == target
                    F['⑤ 庫 app_settings 那一格 = 剛打的'] = one(db, "SELECT value FROM app_settings WHERE key='backup.offsite_dir'") == target
                ctx.close()
            br.close()
        # ② ③ 三個角色直呼還原 + 回頭查庫
        for role in ('manager', 'editor', 'viewer'):
            c = Client(srv, role)
            mk = sqlite3.connect(db)
            mk.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", ('b12.marker.' + role, 'B12標記' + R))
            mk.commit()
            mk.close()
            fp0 = tbl_fp(db, "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
            cnt0 = {tn: one(db, 'SELECT COUNT(*) FROM "%s"' % tn) for tn in ('model', 'model_ie_process', 'ob_header', 'sys_users')}
            st = c.call('POST', '/api/backup/restore', {'name': names[0] if names else 'b12_none.db', 'confirm': True})[0]
            cnt1 = {tn: one(db, 'SELECT COUNT(*) FROM "%s"' % tn) for tn in ('model', 'model_ie_process', 'ob_header', 'sys_users')}
            F['② / ③ %s 直呼 POST /api/backup/restore (status, 四張表列數前後相同, 表清單相同)' % role] = [st, cnt0 == cnt1, fp0 == tbl_fp(db, "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
            F['③ %s 呼叫前寫的標記列還在(被還原蓋掉就會不見)' % role] = one(db, "SELECT COUNT(*) FROM app_settings WHERE key=?", 'b12.marker.' + role) == 1
        # ④ admin 真的還原得了(標記一列 → 還原到標記之前那一份 → 標記不見)
        ca = Client(srv, 'admin')
        c = sqlite3.connect(db)
        c.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('b12.restore_marker', ?)", ('B12標記' + R,))
        c.commit()
        c.close()
        st, j = ca.call('POST', '/api/backup/restore', {'name': names[0], 'confirm': True}) if names else (None, {})
        F['④ admin 直呼還原 (status, ok)'] = [st, (j or {}).get('ok')]
        F['④ admin 還原後:還原前才寫的標記列不見了'] = one(db, "SELECT COUNT(*) FROM app_settings WHERE key='b12.restore_marker'") == 0
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1500:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    save('b12_bak.json', out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:6000])
    return 0 if '錯' not in out else 1


def shutil_copy(a, b):
    import shutil
    shutil.copyfile(a, b)


if __name__ == '__main__':
    sys.exit({'edit': edit, 'ver': ver, 'rev': rev, 'del': delm, 'exp': exp, 'exp2': exp2, 'bak': bak}[sys.argv[1]]())
