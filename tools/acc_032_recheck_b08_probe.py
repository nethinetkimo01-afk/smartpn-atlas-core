# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 8 批:要開瀏覽器 / 起沙盒站的那幾段,先量好落檔,判定段(acc_032_recheck_b08.py)再讀。

各件各自一次(經 heavy.py run 4 起;互不相依,被砍只重跑那一件):
  scan   :第 106 / 107 / 117 條 —— 沙盒 app.py 機械枚舉回 HTML 的頁,四個角色逐頁量三把尺(C-903 那一支的 JS 原樣讀進來)
           + 15-6a-2-a A 表 35 列 / B 表各類的節點數 + 舊【動詞表】尺(C-885 那一支的 WRITE_WORDS / JS_WORDS 原樣讀進來)
           + 開頁那一趟 /api 非 GET 筆數;/ie-list 列數與截圖(19-2 ②)
  backup [--patch LISTOPEN|NOGATE|FAKE]:第 108 條 15-6a-2-b —— /backup-admin 三趟(開頁 / 按立即備份 / 還原完)還原鈕節點數,
           manager / admin / viewer / editor;admin 真的按還原;還原前後逐表比對
  stage  [--patch R1A|R1B|R2|R3|R4A|R4B|R5]:第 109 / 110 / 111 條 —— /ie-edit 版本下拉與鎖定 / 送審那幾顆,四個角色;
           沙盒裡照產品動線造一顆鎖定版(送審 → manager 核准)與一顆分派給 editor 的兩版 Model
  zone   [--patch ZRED]:第 113 條 16-4-a ④ —— 沙盒複本塞一列表上沒有的分區,editor 開編輯頁量那一區長不長出欄
沙盒:HEAD 的 git archive 樹複本(9_待刪\\032_recheck\\b08_tree_<HEAD>)+ station.db 線上複本 + 沙盒內自建帳號(密碼每趟隨機、不落檔)。
5140 本體、產品樹、DC 的 3_過程 一律不寫(落檔、截圖都在 9_待刪\\032_recheck\\)。
用法:python tools/acc_032_recheck_b08_probe.py scan|backup|stage|zone [--patch X]
"""
import ast
import hashlib
import http.cookiejar
import io
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b05_http as HT      # noqa: E402  只借 routes
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
TOOLS = os.path.join(DC, '3_過程', '工具')
LIVE = r'D:\smartpn-station\station.db'
PY = sys.executable
PW = secrets.token_urlsafe(18)          # 沙盒自建帳號的密碼:每趟隨機,不落檔(往來 041)
USERS = {'admin': ('b08_admin', 'admin'), 'manager': ('b08_manager', 'manager'),
         'editor': ('b08_editor', 'data_entry'), 'viewer': ('b08_viewer', 'read_only')}
ROLES = ['viewer', 'editor', 'manager', 'admin']


def head():
    r = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8')
    return r.stdout.strip()


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def tree():
    t = os.path.join(BOX, 'b08_tree_' + head())
    if not os.path.isfile(os.path.join(t, 'flask_backend', 'app.py')):
        tar = os.path.join(BOX, 'b08_tree.tar')
        r = subprocess.run(['git', 'archive', '--format=tar', '-o', tar, 'HEAD'], cwd=ROOT)
        if r.returncode != 0:
            raise SystemExit('git archive 失敗')
        os.makedirs(t, exist_ok=True)
        with tarfile.open(tar) as tf:
            tf.extractall(t)
        os.remove(tar)
    return t


# 紅向:每一案【錨字面 → 換成】;錨必須恰 1 處,換完 sha256 必須不同(否則當場炸,不印綠)
REDS = {
    # 15-6a-2-b【三】⑤ / 六 ②
    'NOGATE': [('backup_admin.html', 'const 可還原 = AtlasRoleUI.canAdmin();', 'const 可還原 = true;   /* B08RED_NOGATE */')],
    'FAKE': [('backup_admin.html', 'const 可還原 = AtlasRoleUI.canAdmin();', 'const 可還原 = true;   /* B08RED_FAKE */'),
             ('backup_admin.html', "AtlasRoleUI.apply({manage:{drop:['#btnBackup','#card-backup-settings']}});",
              "AtlasRoleUI.apply({admin:{drop:['button.dgr']}, manage:{drop:['#btnBackup','#card-backup-settings']}}).then(function(n){ window.__b08_drop = n; window.__b08_drop_dgr_now = document.querySelectorAll('button.dgr').length; });   /* B08RED_FAKE */")],
    'LISTOPEN': [('flask_backend/app.py', None, None)],      # 動態:backup_list_api 那一支的 _require_manager 拿掉(只放清單)
    # 15-6a-2-d【六】(R1' / R4' 錨逐字照規格那一句 = A;規格那一句的錨不在產品碼時,B 用產品碼現行那一行,據實記)
    'R1A': [('ie_model_edit.html', "const sel=$('stage-sel');", "const sel=$('stage-sel'); if(sel){ sel.remove(); return; } /* B08RED_R1 */")],
    'R1B': [('ie_model_edit.html', "const sel=$('stage-sel'), sa=$('btn-save-as');",
             "const sel=$('stage-sel'), sa=$('btn-save-as'); if(sel){ sel.remove(); return; } /* B08RED_R1 */")],
    'R2': [('ie_model_edit.html', "sel.style.display = (STAGES.length) ? '' : 'none';", "sel.style.display = 'none'; /* B08RED_R2 */")],
    'R3': [('ie_model_edit.html', "async function loadStages(){",
            "async function loadStages(){ if(!document.getElementById('b08_r3')){ const _i=document.createElement('input'); _i.id='b08_r3'; _i.type='text'; document.body.prepend(_i); } /* B08RED_R3 */")],
    'R4A': [('ie_model_edit.html', "const sel=$('stage-sel');", "const sel=$('stage-sel'); if(sel && IS_MANAGER){ sel.remove(); return; } /* B08RED_R4 */")],
    'R4B': [('ie_model_edit.html', "const sel=$('stage-sel'), sa=$('btn-save-as');",
             "const sel=$('stage-sel'), sa=$('btn-save-as'); if(sel && IS_MANAGER){ sel.remove(); return; } /* B08RED_R4 */")],
    'R5': [('ie_model_edit.html', "async function loadStages(){",
            "async function loadStages(){ try{ fetch('/api/b08_r5_probe',{method:'POST'}); }catch(e){} /* B08RED_R5 */")],
    # 16-4-a ③④:未知分區 → 回泛用欄組
    'ZRED': [('flask_backend/database.py', '    if not known_zone(segment, zone):\n        try:    # ASCII-only',
              '    if False and not known_zone(segment, zone):   # B08RED_ZRED\n        try:    # ASCII-only')],
}


def red_tree(case):
    base = tree()
    n = 1
    while os.path.exists(os.path.join(BOX, 'b08_red_%s_%d' % (case, n))):
        n += 1
    t = os.path.join(BOX, 'b08_red_%s_%d' % (case, n))
    shutil.copytree(base, t)
    info = []
    for rel, a, b in REDS[case]:
        p = os.path.join(t, rel)
        src = io.open(p, encoding='utf-8', newline='').read()
        nl = '\r\n' if '\r\n' in src else '\n'
        if case == 'LISTOPEN':
            L = src.split(nl)
            i = next(k for k, ln in enumerate(L) if ln.startswith('def backup_list_api('))
            j = next(k for k in range(i + 1, i + 25) if '_require_manager()' in L[k])
            assert L[j + 1].strip().startswith('if err'), L[j + 1]
            old_lines = [L[j], L[j + 1]]
            L[j] = L[j].replace('_require_manager()', 'None   # B08RED_LISTOPEN')
            new = nl.join(L)
            info.append({'file': rel, '錨命中': 1, '改的行(1 起)': j + 1, '原文': old_lines})
        else:
            aa, bb = a.replace('\n', nl), b.replace('\n', nl)
            cnt = src.count(aa)
            info.append({'file': rel, '錨': a, '錨命中': cnt})
            if cnt != 1:
                info[-1]['下成功'] = False
                return t, info, False
            line = src[:src.index(aa)].count('\n') + 1
            info[-1]['錨在第幾行'] = line
            new = src.replace(aa, bb)
        s0 = sha(p)
        io.open(p, 'w', encoding='utf-8', newline='').write(new)
        info[-1]['sha 改前'], info[-1]['sha 改後'] = s0[:16], sha(p)[:16]
        info[-1]['下成功'] = s0 != sha(p)
        if not info[-1]['下成功']:
            return t, info, False
    return t, info, True


MK = r'''
import os, sys
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate, sqlite3
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
pw = os.environ['B08_PW']
for u, r in %(users)r:
    x = db.create_user(u, u, r, pw)
    assert x.get('ok'), x
print('USERS_OK')
'''


class Srv:
    def __init__(self, root, port, tag):
        self.port, self.base, self.root = port, 'http://127.0.0.1:%d' % port, root
        self.tmp = tempfile.mkdtemp(prefix='b08_%s_%d_' % (tag, port), dir=BOX)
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
                   ATLAS_BACKUP_DIR=self.bk, ATLAS_BACKUP_SHARE=self.share, B08_PW=PW, TEMP=self.tmp, TMP=self.tmp)
        env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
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

    def logtext(self):
        return io.open(self.logp, encoding='utf-8', errors='replace').read()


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
            r = self.op.open(req, timeout=120)
            raw, st, ct = r.read(), r.status, r.headers.get('Content-Type', '')
        except urllib.error.HTTPError as e:
            raw, st, ct = e.read(), e.code, e.headers.get('Content-Type', '')
        try:
            return st, json.loads(raw.decode('utf-8'))
        except Exception:
            return st, {'_raw': raw[:200].decode('utf-8', 'replace'), '_ct': ct}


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


def table_fp(db, tables):
    c = sqlite3.connect(db)
    out = {}
    try:
        for t in tables:
            if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone():
                out[t] = None
                continue
            rows = c.execute('SELECT * FROM "%s" ORDER BY rowid' % t).fetchall()
            out[t] = {'列數': len(rows), 'sha256': hashlib.sha256(repr(rows).encode('utf-8')).hexdigest()[:16]}
    finally:
        c.close()
    return out


def ab_counts(db):
    """C-971 量表 N6 / N8 的兩條口徑(照 `_c971_verify.py` 全表列數() / 計數器() 的寫法):A 每張表列數、B sqlite_sequence 逐項。"""
    c = sqlite3.connect(db)
    try:
        ns = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        A = {n: c.execute('SELECT count(*) FROM "%s"' % n).fetchone()[0] for n in ns}
        B = {r[0]: r[1] for r in c.execute('SELECT name, seq FROM sqlite_sequence')}
    finally:
        c.close()
    return A, B


def ab_diff(x0, x1):
    (A0, B0), (A1, B1) = x0, x1
    return {'A 不同': {k: [A0.get(k), A1.get(k)] for k in set(A0) | set(A1) if A0.get(k) != A1.get(k)},
            'B 不同': {k: [B0.get(k), B1.get(k)] for k in set(B0) | set(B1) if B0.get(k) != B1.get(k)}}


def all_tables(db):
    return [r['name'] for r in q(db, "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def save(name, obj):
    p = os.path.join(BOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


class Shots:
    def __init__(self, tag):
        self.dir = os.path.join(BOX, 'b08_%s_shots_%s' % (tag, time.strftime('%H%M%S')))
        os.makedirs(self.dir)
        self.list = []

    def take(self, pg, name):
        p = os.path.join(self.dir, '%02d_%s.png' % (len(self.list) + 1, re.sub(r'[^\w.-]+', '_', name)[:60]))
        pg.screenshot(path=p)
        self.list.append({'名': name, 'sha256': sha(p)})
        return sha(p)


def login(br, srv, role, vw=1600, vh=900):
    ctx = br.new_context(viewport={'width': vw, 'height': vh})
    pg = ctx.new_page()
    pg.goto(srv.base + '/login')
    st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                     [USERS[role][0], PW])
    assert st == 200, (role, st)
    return ctx, pg


class Net:
    """開頁那一趟的 /api 請求(method + path);呼叫 reset() 起算。"""
    def __init__(self, pg):
        self.reqs = []
        pg.on('request', lambda r: self.reqs.append((r.method, r.url.split('://', 1)[-1].split('/', 1)[-1])) if '/api/' in r.url else None)

    def reset(self):
        self.reqs = []

    def summary(self):
        ng = [x for x in self.reqs if x[0] != 'GET']
        return {'請求筆數': len(self.reqs), '非 GET 筆數': len(ng), '非 GET': ng[:20], '請求': self.reqs[:60]}


# ───── 量測 JS ─────
def _c903_js():
    """C-903 那一支(_c903_viewer_scan.py)的三把尺 JS,原樣從檔裡讀出來(不另寫一份)。"""
    src = io.open(os.path.join(TOOLS, '_c903_viewer_scan.py'), encoding='utf-8').read()
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'JS':
            return n.value.value
    raise SystemExit('_c903_viewer_scan.py 裡找不到 JS')


def _c885_old():
    src = io.open(os.path.join(TOOLS, '_c885_viewer_pages.py'), encoding='utf-8').read()
    got = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in ('WRITE_WORDS', 'JS_WORDS'):
            got[n.targets[0].id] = ast.literal_eval(n.value)
    return got['WRITE_WORDS'], got['JS_WORDS']


C903_JS = _c903_js()
OLD_WORDS, OLD_JS = _c885_old()

EXTRA_JS = r"""() => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  let frozVal = 0, tdText = 0;
  document.querySelectorAll('input,textarea,select').forEach(e => {
    const t = (e.type || '').toLowerCase(); if (t === 'hidden' || t === 'search') return;
    if (!vis(e) || !(e.disabled || e.readOnly)) return;
    const v = e.tagName === 'SELECT' ? ((e.options[e.selectedIndex] || {}).text || '') : (e.value || '');
    if ((v + '').trim()) frozVal++;
  });
  document.querySelectorAll('td').forEach(td => { if (vis(td) && (td.innerText || '').trim()) tdText++; });
  return {frozVal: frozVal, tdText: tdText, scrollY: window.scrollY};
}"""

NODES_JS = r"""(ids) => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const out = {};
  for (const id of ids) {
    const els = [...document.querySelectorAll('[id="' + id + '"]')];
    const e = els[0];
    const o = {n: els.length, vis: !!(e && vis(e)), display: e ? (e.style.display || '') : null};
    if (e && e.tagName === 'SELECT') {
      o.opts = e.options.length; o.optText = [...e.options].map(x => x.text).slice(0, 10);
      const r = e.getBoundingClientRect(); o.rect = [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)];
    }
    if (e) o.text = (e.innerText || '').trim().slice(0, 30);
    out[id] = o;
  }
  return out;
}"""

# 15-6a-2-a【四】A 表 35 列:每列怎麼在 DOM 上認出那一顆(字面照表上那一格;id 照表上那一格)
A_ROWS = [
    (1, '/models', 'text', ['改名'], 4), (2, '/models', 'text', ['刪鞋名'], 4), (3, '/models', 'text', ['改鍵'], 4),
    (4, '/models', 'text', ['刪 Model'], 4), (5, '/models', 'text', ['存 MP'], 4), (6, '/models', 'text', ['存'], 8),
    (7, '/models', 'text', ['✕'], 5), (8, '/models', 'textc', ['建 Model'], 1), (9, '/models', 'textc', ['新增鞋型'], 1),
    (10, '/models', 'textc', ['新增 Model'], 4), (11, '/models', 'textc', ['編輯 MP'], 4), (12, '/models', 'textc', ['掛 ART'], 4),
    (13, '/models', 'ids', ['nShoe', 'nDisp', 'nKey', 'nC', 'nS', 'nA'], 6), (14, '/models', 'idre', [r'^mp_.*_mp_\d+$'], 12),
    (15, '/ds04', 'textc', ['建立版本'], 1), (16, '/ds04', 'text', ['改名'], 1), (17, '/ds04', 'text', ['刪版'], 1),
    (18, '/ds04', 'textc', ['確認本月資料'], 1), (19, '/ds04', 'textc', ['下載 xlsx'], 1), (20, '/ds04', 'textc', ['新增指令'], 1),
    (21, '/ds04', 'ids', ['verParams'], 1), (22, '/ds03', 'textc', ['Save'], 1), (23, '/ds03', 'text', ['+'], 1),
    (24, '/ds03', 'textc', ['New'], 1), (25, '/ds03', 'ids', ['art-add-inp'], 1),
    (26, '/ds03', 'ids', ['h-art', 'h-season', 'h-model', 'h-material', 'h-category', 'h-eolr', 'h-run'], 7),
    (27, '/ds03', 'ids', ['epph-cutting', 'epph-stitching', 'epph-assembly', 'epph-stock'], 4),
    (28, '/backup-admin', 'textc', ['立即備份'], 1), (29, '/backup-admin', 'textc', ['儲存設定'], 1),
    (30, '/backup-admin', 'idlab', ['offsite', 'freq', 'keep'], 6), (31, '/bianche', 'textc', ['匯出'], 1),
    (32, '/bianche', 'textc', ['匯入'], 1), (33, '/ie/<int:header_id>', 'textc', ['Excel'], 1),
    (34, '/ie/<int:header_id>', 'text', ['×'], 2), (35, '/ie/<int:header_id>', 'mix', ['+ 新增', 'art-add-inp'], 2),
]
A_DATA_ROWS = {14, 26, 27}          # 處置【乙 唯讀化】

A_JS = r"""(rows) => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const norm = s => ((s || '') + '').trim().replace(/\s+/g, ' ');
  const CLK = 'button,label,a,[role=button],[onclick],input[type=button],input[type=submit]';
  const out = {};
  for (const [no, kind, keys] of rows) {
    let els = [];
    if (kind === 'text') els = [...document.querySelectorAll(CLK)].filter(e => keys.includes(norm(e.innerText || e.value)));
    // ★textc 只認【那一顆】的字長(關鍵字 + 8 字以內):長說明文字裡提到那幾個字(例【按【＋ 建立版本】…】)不是那一顆
    else if (kind === 'textc') els = [...document.querySelectorAll(CLK)].filter(e => keys.some(k => { const t = norm(e.innerText || e.value); return t.indexOf(k) >= 0 && t.length <= k.length + 8; }));
    else if (kind === 'ids') els = keys.map(k => document.getElementById(k)).filter(Boolean);
    else if (kind === 'idre') { const re = new RegExp(keys[0]); els = [...document.querySelectorAll('[id]')].filter(e => re.test(e.id)); }
    else if (kind === 'idlab') { keys.forEach(k => { const e = document.getElementById(k); if (e) els.push(e); document.querySelectorAll('label[for="' + k + '"]').forEach(l => els.push(l)); }); }
    else if (kind === 'mix') { els = [...document.querySelectorAll(CLK)].filter(e => norm(e.innerText || e.value) === keys[0]); const e = document.getElementById(keys[1]); if (e) els.push(e); }
    // 只數最內層那一顆(button 裡包 span 之類不重算)
    els = els.filter((e, i) => !els.some((o, j) => j !== i && e !== o && e.contains(o) && kind.startsWith('text')));
    const inp = els.filter(e => ['INPUT', 'SELECT', 'TEXTAREA'].includes(e.tagName));
    out[no] = {n: els.length, vis: els.filter(vis).length,
               fill: inp.filter(e => vis(e) && !e.disabled && !e.readOnly).length,
               froz: inp.filter(e => vis(e) && (e.disabled || e.readOnly)).length,
               frozVal: inp.filter(e => vis(e) && (e.disabled || e.readOnly) && norm(e.value)).length,
               vals: inp.slice(0, 40).map(e => norm(e.value)),
               sample: els.slice(0, 3).map(e => e.tagName + '#' + (e.id || '') + ':' + norm(e.innerText || e.value).slice(0, 20))};
  }
  return out;
}"""

# 15-6a-2-a【四】B 表各類(逐個字面照表)
B_ITEMS = {
    '搜尋 / 篩選': [('id', x) for x in ['q', 'search', 'art-sel', 'filter-art', 'show-missing-only', 'selMonth', 'selLean', 'selVersion', 'selDept', 'selOutsource']],
    '切分區 / 切段 / 切年': [('id', 'stageSelect')] + [('oc', x) for x in ['switchSeg', 'setSeg', 'setEolr', 'setView', 'switchL1', 'switchTab', 'showUnitTab', 'switchYear', 'setFilter', 'onTabClick']],
    '折疊 / 展開': [('id', 'chkSecondary'), ('id', 'chkFoldEmpty')] + [('oc', x) for x in ['expandAllZones', 'toggleLean', 'toggleDept', 'toggleLookup']],
    '語言': [('oc', 'setLang')],
    '導覽': [('oc', x) for x in ['goBack', 'gotoStep', 'flowGateMsg', 'location.href', 'openLogin']],
    '讀': [('txt', x) for x in ['↻ 重新整理', '↻ 重新計算', '重新載入', '📂 Open', 'DS-02 →']],
}
B_JS = r"""(items) => {
  const norm = s => ((s || '') + '').trim().replace(/\s+/g, ' ');
  const out = {};
  for (const [cls, list] of Object.entries(items)) {
    const per = {};
    for (const [k, v] of list) {
      let n = 0;
      if (k === 'id') n = document.querySelectorAll('[id="' + v + '"]').length;
      else if (k === 'oc') n = [...document.querySelectorAll('[onclick],[onchange]')].filter(e => ((e.getAttribute('onclick') || '') + (e.getAttribute('onchange') || '')).indexOf(v) >= 0).length;
      else n = [...document.querySelectorAll('button,a,[onclick],[role=button]')].filter(e => norm(e.innerText).indexOf(v) >= 0).length;
      if (n) per[v] = n;
    }
    out[cls] = per;
  }
  return out;
}"""


def html_pages(srv):
    """沙盒 app.py 機械枚舉:GET、不是 /api/、不是 static;admin 打下去回 text/html 的才算頁。"""
    src = io.open(os.path.join(srv.root, 'flask_backend', 'app.py'), encoding='utf-8').read().replace('\r\n', '\n')
    rs = HT.routes(src)
    cand = sorted({r['path'] for r in rs if 'GET' in r['methods'] and not r['path'].startswith('/api/') and 'static' not in r['path']})
    return cand


def pick_header(db):
    return one(db, "SELECT h.id FROM ob_header h WHERE EXISTS(SELECT 1 FROM ob_articles a WHERE a.header_id=h.id) "
                   "ORDER BY (SELECT COUNT(*) FROM ie_process p WHERE p.header_id=h.id) DESC, h.id LIMIT 1")


def page_url(route, hid):
    u = route.replace('<int:header_id>', str(hid))
    return None if '<' in u else u


def measure(pg, net, url, base, wait=1500):
    net.reset()
    row = {'url': url}
    try:
        resp = pg.goto(base + url, wait_until='domcontentloaded', timeout=30000)
        pg.wait_for_timeout(wait)
        row['http'] = resp.status if resp else None
        row['landed'] = pg.url.replace(base, '')
        d = pg.evaluate(C903_JS)
        row.update({'fill_n': len(d['fill']), 'fill': d['fill'], 'froz_n': len(d['froz']), 'froz': d['froz'][:300],
                    'clk_n': len(d['clk']), 'clk': d['clk']})
        row.update(pg.evaluate(EXTRA_JS))
        row['old_hits'] = pg.evaluate(OLD_JS, OLD_WORDS)
    except Exception as e:
        row['error'] = '%s: %s' % (type(e).__name__, str(e)[:200])
    row['net'] = net.summary()
    return row


# ───────────────── scan ─────────────────
def scan():
    root = tree()
    srv = Srv(root, 5981, 'scan')
    out = {'head': head(), 'tree': root, 'base': srv.base, 'live_sha_前': sha(LIVE)[:16]}
    S = Shots('scan')
    try:
        from playwright.sync_api import sync_playwright
        hid = pick_header(srv.db)
        ca = Client(srv, 'admin')
        routes = html_pages(srv)
        pages = []
        for r in routes:
            u = page_url(r, hid)
            if not u:
                pages.append({'route': r, 'url': None, '帶參數跳過': True})
                continue
            st, j = ca.call('GET', u)
            pages.append({'route': r, 'url': u, 'admin_http': st, 'html': '_raw' in j and 'html' in j.get('_ct', '')})
        out['枚舉'] = {'header_id': hid, 'GET 非 api 路由': routes, '頁': pages}
        page_list = [p for p in pages if p.get('html') or (p.get('url') and p.get('admin_http') in (302, 403))]
        out['母體頁數'] = len(page_list)
        with sync_playwright() as p:
            br = p.chromium.launch()
            res = {}
            for role in ROLES:
                ctx, pg = login(br, srv, role)
                net = Net(pg)
                rows = []
                for pp in page_list:
                    row = measure(pg, net, pp['url'], srv.base)
                    row['route'] = pp['route']
                    if not row.get('error') and '/login' not in row.get('landed', ''):
                        rr = [r for r in A_ROWS if r[1] == pp['route']]
                        if rr:
                            row['A'] = pg.evaluate(A_JS, [[r[0], r[2], r[3]] for r in rr])
                            row['B'] = pg.evaluate(B_JS, B_ITEMS)
                    rows.append(row)
                    if role in ('viewer', 'manager') and pp['route'] in ('/ie-list',):
                        S.take(pg, '%s_%s' % (role, pp['route']))
                # /ie-list 列數(19-2 ②)
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_timeout(3000)
                il = pg.evaluate("()=>({rows:[...document.querySelectorAll('table tbody tr')].filter(t=>t.offsetParent!==null && (t.innerText||'').trim()).length, title:document.title, h:(document.querySelector('h1,h2')||{}).innerText||''})")
                il['截圖 sha256'] = S.take(pg, 'ie-list_%s' % role)
                res[role] = {'rows': rows, 'ie_list': il}
                ctx.close()
            br.close()
        out['各角色'] = res
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-900:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    out['截圖'] = S.list
    save('b08_scan.json', out)
    return 0


# ───────────────── backup ─────────────────
RESTORE_CNT = r"""() => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const b = [...document.querySelectorAll('button')].filter(e => (e.innerText || '').trim() === '還原這份');
  const tb = document.querySelector('#list tbody') || document.querySelector('tbody');
  return {dom: b.length, vis: b.filter(vis).length, first: b[0] ? b[0].innerText.trim() : null,
          rows: tb ? [...tb.querySelectorAll('tr')].length : null,
          tbodyText: tb ? (tb.innerText || '').trim().slice(0, 60) : null,
          alert: ((document.getElementById('alert') || {}).innerText || '').trim().slice(0, 60),
          peek: ((document.getElementById('peek') || {}).innerText || '').trim().slice(0, 60),
          h2: [...document.querySelectorAll('h2')].map(h => h.innerText.trim()),
          btnBackup: document.querySelectorAll('#btnBackup').length,
          drop: (window.__b08_drop === undefined ? null : window.__b08_drop)};
}"""


def backup(patch=None):
    if patch:
        root, red, okred = red_tree(patch)
    else:
        root, red, okred = tree(), None, True
    out = {'head': head(), 'tree': root, 'patch': patch, 'red': red, '破壞下成功': okred, 'live_sha_前': sha(LIVE)[:16]}
    S = Shots('backup_%s' % (patch or 'main'))
    if not okred:
        out['錯'] = '破壞沒下成功(錨命中不是 1 或 sha 沒變),不跑'
        save('b08_backup_%s.json' % (patch or 'main'), out)
        return 0
    srv = Srv(root, 5982, 'backup_%s' % (patch or 'main'))
    out['base'] = srv.base
    try:
        from playwright.sync_api import sync_playwright
        cm = Client(srv, 'manager')
        # 先造幾份備份(manager 有權按立即備份;清單才不是空的)
        made = [cm.call('POST', '/api/backup/run', {})[0] for _ in range(3)]
        out['預造備份'] = made
        with sync_playwright() as p:
            br = p.chromium.launch()
            res = {}
            for role in ROLES:
                ctx, pg = login(br, srv, role)
                pg.on('dialog', lambda d: d.accept())
                pg.goto(srv.base + '/backup-admin', wait_until='domcontentloaded')
                pg.wait_for_timeout(2500)
                t = {'㈠ 開頁': pg.evaluate(RESTORE_CNT)}
                _d = pg.evaluate(C903_JS)
                t['c903 三把尺(開頁)'] = {'fill': _d['fill'], 'froz_n': len(_d['froz']), 'clk': _d['clk']}
                S.take(pg, '%s_open' % role)
                if role in ('manager', 'admin'):
                    btn = pg.locator('#btnBackup')
                    if btn.count():
                        with pg.expect_response(lambda r: '/api/backup/list' in r.url, timeout=60000):
                            btn.first.click()
                        pg.wait_for_timeout(1500)
                        t['㈡ 立即備份完'] = pg.evaluate(RESTORE_CNT)
                    else:
                        t['㈡ 立即備份完'] = {'錯': '#btnBackup 節點 0,按不到'}
                    S.take(pg, '%s_after_backup' % role)
                    if role == 'admin':
                        fp0 = table_fp(srv.db, all_tables(srv.db))
                        ab0 = ab_counts(srv.db)
                        rb = pg.locator('button', has_text='還原這份')
                        if rb.count():
                            # 頁上兩段對話框(AtlasDialog,不是原生 dialog):【繼續】→ 打字【還原】→【執行還原】
                            rb.first.click()
                            pg.wait_for_selector('#atlas-dlg-ok', timeout=15000)
                            pg.click('#atlas-dlg-ok')
                            pg.wait_for_selector('#atlas-dlg-input', timeout=15000)
                            pg.fill('#atlas-dlg-input', '還原')
                            with pg.expect_response(lambda r: '/api/backup/restore' in r.url, timeout=180000) as ri:
                                pg.click('#atlas-dlg-ok')
                            t['還原 HTTP'] = ri.value.status
                            try:
                                pg.wait_for_response(lambda r: '/api/backup/list' in r.url, timeout=30000)
                            except Exception:
                                pass
                            pg.wait_for_timeout(2000)
                            t['㈢ 還原完'] = pg.evaluate(RESTORE_CNT)
                            fp1 = table_fp(srv.db, all_tables(srv.db))
                            t['還原前後逐表不同'] = sorted(k for k in set(fp0) | set(fp1) if fp0.get(k) != fp1.get(k))
                            t['還原前後表數'] = [len(fp0), len(fp1)]
                            t['還原前後 A/B(C-971 口徑)'] = ab_diff(ab0, ab_counts(srv.db))
                            t['resMsg'] = pg.evaluate("()=>((document.getElementById('resMsg')||{}).innerText||'').trim().slice(0,200)")
                        else:
                            t['㈢ 還原完'] = {'錯': '還原這份 0 顆,按不到'}
                    else:
                        # manager 不能還原:還原完那一次重畫 = loadList() 再跑一次(頁上同一支函式)
                        pg.evaluate('loadList()')
                        pg.wait_for_timeout(2500)
                        t['㈢ 重畫(loadList)'] = pg.evaluate(RESTORE_CNT)
                    S.take(pg, '%s_third' % role)
                res[role] = t
                ctx.close()
            br.close()
        out['各角色'] = res
        http = {}
        for role in ROLES:
            c = Client(srv, role)
            ab0 = ab_counts(srv.db)
            st_r = c.call('POST', '/api/backup/restore', {'name': 'b08_not_exist.db'})[0]
            http[role] = {'POST /api/backup/restore': st_r, '直呼前後 A/B(C-971 口徑)': ab_diff(ab0, ab_counts(srv.db)),
                          'GET /api/backup/list': c.call('GET', '/api/backup/list')[0],
                          'GET /admin/recalc-cutting': c.call('GET', '/admin/recalc-cutting')[0]}
        out['HTTP'] = http
        # 15-6a-2-b【六】①:/admin/recalc-cutting 那 4 顆入口節點數(非 admin 開頁 + admin 對照)
        with sync_playwright() as p:
            br = p.chromium.launch()
            rc = {}
            for role in ROLES:
                ctx, pg = login(br, srv, role)
                resp = pg.goto(srv.base + '/admin/recalc-cutting', wait_until='domcontentloaded')
                pg.wait_for_timeout(1500)
                rc[role] = {'http': resp.status if resp else None,
                            'fetch 那 4 支的入口(含 onclick 的元素)': pg.evaluate("()=>[...document.querySelectorAll('button,[onclick]')].map(e=>(e.innerText||'').trim()).filter(Boolean).slice(0,20)"),
                            '節點數(button)': pg.evaluate("()=>document.querySelectorAll('button').length")}
                ctx.close()
            br.close()
        out['recalc 頁'] = rc
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-900:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    out['截圖'] = S.list
    save('b08_backup_%s.json' % (patch or 'main'), out)
    return 0


# ───────────────── stage ─────────────────
STAGE_IDS = ['stage-sel', 'btn-approve-stage', 'btn-unlock-stage', 'btn-submit-review', 'btn-withdraw-review', 'btn-save-as', 'btn-del-stage']
CORE_T = ['model_ie_stage', 'model_ie_stage_approved', 'model_ie_process']


def pick_models(db):
    r = q(db, "SELECT s.model_id AS mid, s.id AS sid, (SELECT p.eolr FROM model_ie_process p WHERE p.stage_id=s.id GROUP BY p.eolr ORDER BY COUNT(*) DESC LIMIT 1) AS eolr,"
              " (SELECT COUNT(*) FROM model_ie_process p WHERE p.stage_id=s.id AND p.segment='cutting') AS nc"
              " FROM model_ie_stage s WHERE EXISTS(SELECT 1 FROM ob_articles a WHERE a.model_id=s.model_id AND a.header_id IS NOT NULL)"
              " AND (SELECT COUNT(*) FROM model_ie_stage s2 WHERE s2.model_id=s.model_id)=1 ORDER BY nc DESC, s.id LIMIT 3")
    c = sqlite3.connect(db)
    for rr in r:
        rr['eolr'] = 120          # 與第 7 批同一個 EOLR(model_ie_process.eolr 在現庫是 0,畫面與 API 都以 120 開)
        # 分派前提:Model 唯一鍵不得空(ASSIGN_PRECONDITION)⇒ 只在沙盒複本補一個(同第 7 批 pick_model)
        c.execute("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", ('B08_M%d' % rr['mid'], rr['mid']))
    c.commit()
    c.close()
    return r


def setup_stage(srv):
    """沙盒裡照產品動線:L = 送審 → manager 核准(鎖定版)→ editor 另存一版草稿;U = 分派給 editor、另存一版(兩版、沒鎖)。"""
    db = srv.db
    L, U, V = pick_models(db)
    cm, ce = Client(srv, 'manager'), Client(srv, 'editor')
    uid = one(db, 'SELECT id FROM sys_users WHERE username=?', USERS['editor'][0])
    log = {'L': L, 'U': U, 'V(沒鎖、沒分派)': V}
    for m in (L, U):
        log['assign %d' % m['mid']] = cm.call('POST', '/api/model/%d/assign' % m['mid'], {'user_id': uid})
    st, j = ce.call('POST', '/api/model/%d/review/submit' % L['mid'], {'stage_id': L['sid'], 'eolr': L['eolr']})
    log['送審'] = [st, j]
    st, qj = cm.call('GET', '/api/ie/review/queue')
    rid = None
    for rv in (qj.get('reviews') or []):
        if str(rv.get('model_id')) == str(L['mid']) or str(rv.get('stage_id')) == str(L['sid']):
            rid = rv.get('id')
    log['佇列'] = [st, rid, len(qj.get('reviews') or [])]
    if rid:
        log['核准'] = cm.call('POST', '/api/ie/review/%s/approve' % rid, {'confirm': True, 'confirm_other': True})
    log['approved 列'] = q(db, 'SELECT model_id, eolr, stage_id FROM model_ie_stage_approved')
    log['L 另存草稿'] = ce.call('POST', '/api/model/%d/ie_stages' % L['mid'], {'stage_name': 'B08草稿', 'source_stage_id': L['sid']})
    d_sid = (log['L 另存草稿'][1] or {}).get('stage_id')
    if d_sid:
        # 草稿是鎖定版的整份複本 ⇒ 兩版內容一樣,切版時表格內容不會變(V7 量不出來)⇒ 只在沙盒複本把草稿第一道的部件名改一個字
        c = sqlite3.connect(db)
        rid = c.execute("SELECT id FROM model_ie_process WHERE stage_id=? AND segment='cutting' ORDER BY zone, seq LIMIT 1", (d_sid,)).fetchone()
        if rid:
            c.execute("UPDATE model_ie_process SET part_name=COALESCE(part_name,'')||'(B08草稿改)' WHERE id=?", (rid[0],))
            c.commit()
        log['草稿改一格'] = {'stage': d_sid, 'row': rid[0] if rid else None}
        c.close()
    log['U 另存'] = ce.call('POST', '/api/model/%d/ie_stages' % U['mid'], {'stage_name': 'B08第二版', 'source_stage_id': U['sid']})
    log['各版'] = {m['mid']: q(db, 'SELECT id, stage_name, is_approved FROM model_ie_stage WHERE model_id=?', m['mid']) for m in (L, U)}
    return L, U, V, log


def edit_url(m, seg='cutting'):
    return '/ie-edit?model_id=%d&eolr=%d&segment=%s' % (m['mid'], m['eolr'] or 120, seg)


GRID_TXT = "()=>{const g=document.getElementById('grid')||document.body; return g.innerText+'|'+[...g.querySelectorAll('input,select,textarea')].map(e=>e.tagName==='SELECT'?((e.options[e.selectedIndex]||{}).text||''):(e.value||'')).join('|');}"


def rowmap(db):
    """model_ie_process 每一列 id → 那一列內容(逐欄);拿來比一趟開頁前後哪幾列哪幾欄變了。"""
    c = sqlite3.connect(db)
    try:
        cols = [r[1] for r in c.execute('PRAGMA table_info(model_ie_process)')]
        return cols, {r[0]: r for r in c.execute('SELECT * FROM model_ie_process')}
    finally:
        c.close()


def rowdiff(a, b):
    cols, m0 = a
    _, m1 = b
    out = []
    for k in sorted(set(m0) | set(m1)):
        x, y = m0.get(k), m1.get(k)
        if x != y:
            if x is None or y is None:
                out.append({'id': k, '變': '新增' if x is None else '刪掉'})
            else:
                out.append({'id': k, '欄': {cols[i]: [x[i], y[i]] for i in range(len(cols)) if x[i] != y[i]}})
    return out


def open_measure(pg, net, srv, url, wait=4500):
    r0 = rowmap(srv.db)
    net.reset()
    pg.goto(srv.base + url, wait_until='domcontentloaded')
    try:
        pg.wait_for_selector('#grid tr[data-zone]', timeout=20000)
    except Exception:
        pass
    pg.wait_for_timeout(wait)
    d = pg.evaluate(C903_JS)
    o = {'url': url, 'nodes': pg.evaluate(NODES_JS, STAGE_IDS), 'fill_n': len(d['fill']), 'fill': d['fill'][:40],
         'froz_n': len(d['froz'])}
    o.update(pg.evaluate(EXTRA_JS))
    o['grid_sha'] = hashlib.sha256((pg.evaluate(GRID_TXT) or '').encode('utf-8')).hexdigest()[:16]
    o['net'] = net.summary()
    df = rowdiff(r0, rowmap(srv.db))
    o['這一趟 model_ie_process 變了的列'] = {'列數': len(df), '前幾列': df[:5]}
    return o


def stage(patch=None):
    if patch:
        root, red, okred = red_tree(patch)
    else:
        root, red, okred = tree(), None, True
    out = {'head': head(), 'tree': root, 'patch': patch, 'red': red, '破壞下成功': okred, 'live_sha_前': sha(LIVE)[:16]}
    S = Shots('stage_%s' % (patch or 'main'))
    if not okred:
        out['錯'] = '破壞沒下成功(錨命中不是 1 或 sha 沒變),不跑'
        save('b08_stage_%s.json' % (patch or 'main'), out)
        return 0
    srv = Srv(root, 5983, 'stage_%s' % (patch or 'main'))
    out['base'] = srv.base
    try:
        from playwright.sync_api import sync_playwright
        L, U, V, log = setup_stage(srv)
        out['造樣本'] = log
        out['L'], out['U'], out['V'] = L, U, V
        fp0 = table_fp(srv.db, CORE_T)
        with sync_playwright() as p:
            br = p.chromium.launch()
            res = {}
            for role in ROLES:
                ctx, pg = login(br, srv, role)
                net = Net(pg)
                r = {'L': open_measure(pg, net, srv, edit_url(L))}
                if not patch and role in ('editor', 'manager'):
                    # 15-6a-2-d 二③ 對照組 C:editor 開【有鎖定版那一顆】的鎖定版那一版(預設會落在草稿那一版)
                    r['L鎖定版'] = open_measure(pg, net, srv, edit_url(L) + '&stage_id=%d' % L['sid'])
                r['L']['截圖'] = S.take(pg, '%s_L' % role)
                if role == 'viewer':
                    # V6:開頁 + 按開那顆下拉,整趟非 GET
                    net.reset()
                    pg.goto(srv.base + edit_url(L), wait_until='domcontentloaded')
                    pg.wait_for_timeout(4500)
                    if pg.locator('#stage-sel').count():
                        try:
                            pg.locator('#stage-sel').click(timeout=5000)
                        except Exception as e:
                            r['點下拉錯'] = str(e)[:120]
                        pg.wait_for_timeout(1500)
                    r['V6 開頁+按開下拉'] = net.summary()
                    r['不帶參數'] = open_measure(pg, net, srv, '/ie-edit', wait=3000)
                if not patch:
                    r['U'] = open_measure(pg, net, srv, edit_url(U))
                    r['V'] = open_measure(pg, net, srv, edit_url(V))
                if role in ('editor', 'manager'):
                    # V7:切到另一版 ⇒ 截圖 / 表格內容變不變
                    rw0 = rowmap(srv.db)
                    net.reset()
                    pg.goto(srv.base + edit_url(L), wait_until='domcontentloaded')
                    pg.wait_for_timeout(4500)
                    sw = {}
                    if pg.locator('#stage-sel').count():
                        opts = pg.evaluate("()=>[...document.getElementById('stage-sel').options].map(o=>[o.value,o.selected])")
                        sw['選項'] = opts
                        other = next((v for v, s in opts if not s), None)
                        if other:
                            g0 = pg.evaluate(GRID_TXT)
                            s0 = S.take(pg, '%s_switch_before' % role)
                            try:
                                pg.select_option('#stage-sel', other, timeout=8000)
                            except Exception as e:
                                sw['切不了'] = '%s: %s' % (type(e).__name__, str(e)[:120])
                            pg.wait_for_timeout(5000)
                            g1 = pg.evaluate(GRID_TXT)
                            s1 = S.take(pg, '%s_switch_after' % role)
                            sw.update({'截圖不同': s0 != s1, '表格內容不同': g0 != g1, '切到': other,
                                       'url 後': pg.url.replace(srv.base, '')})
                    r['切版'] = sw
                    _df = rowdiff(rw0, rowmap(srv.db))
                    sw['這一趟(開頁+切版)model_ie_process 變了的列'] = len(_df)
                    sw['變了的前 3 列'] = _df[:3]
                    sw['這一趟網路'] = net.summary()
                res[role] = r
                ctx.close()
            if not patch:
                # ROLE_READY:/api/me 延 5 秒回,回來之前量一次、回來之後量一次
                rr = {}
                for role in ('manager', 'editor'):
                    ctx, pg = login(br, srv, role)

                    def _slow(route):
                        time.sleep(5)
                        route.continue_()
                    pg.route('**/api/me', _slow)
                    pg.goto(srv.base + edit_url(U), wait_until='domcontentloaded')
                    pg.wait_for_timeout(1500)
                    before = pg.evaluate(NODES_JS, ['btn-approve-stage', 'btn-unlock-stage', 'btn-submit-review'])
                    pg.wait_for_timeout(9000)
                    after = pg.evaluate(NODES_JS, ['btn-approve-stage', 'btn-unlock-stage', 'btn-submit-review'])
                    rr[role] = {'/api/me 回來之前': before, '回來之後': after}
                    ctx.close()
                out['ROLE_READY'] = rr
            br.close()
        out['各角色'] = res
        fp1 = table_fp(srv.db, CORE_T)
        out['頁面走完核心表逐表'] = {'前': fp0, '後': fp1, '相同': fp0 == fp1}
        if not patch:
            ce, cm, cv, ca = Client(srv, 'editor'), Client(srv, 'manager'), Client(srv, 'viewer'), Client(srv, 'admin')
            fp2 = table_fp(srv.db, CORE_T)
            out['E5'] = {'editor POST /api/model/<L>/lock': ce.call('POST', '/api/model/%d/lock' % L['mid'], {'eolr': L['eolr'], 'stage_id': L['sid']}),
                         'manager POST /api/model/<L>/ie_stages': cm.call('POST', '/api/model/%d/ie_stages' % L['mid'], {'stage_name': 'B08_E5', 'source_stage_id': L['sid']}),
                         'viewer POST /api/model/<L>/ie_stages': cv.call('POST', '/api/model/%d/ie_stages' % L['mid'], {'stage_name': 'B08_E5v', 'source_stage_id': L['sid']})}
            fp3 = table_fp(srv.db, CORE_T)
            out['E6'] = {'前': fp2, '後': fp3, '相同': fp2 == fp3}
            out['API stages 筆數'] = {role: len((c.call('GET', '/api/model/%d/ie_stages?eolr=%s' % (L['mid'], L['eolr']))[1].get('stages') or []))
                                    for role, c in (('manager', cm), ('editor', ce), ('viewer', cv), ('admin', ca))}
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1200:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    out['截圖'] = S.list
    save('b08_stage_%s.json' % (patch or 'main'), out)
    return 0


# ───────────────── ahttp + nodes ─────────────────
def a_endpoints():
    """15-6a-2-a【四】A 表每一列【端點與它自己的閘】那一格:method + path(從 10_SPEC 現檔機械撈,不手打)。"""
    s = io.open(os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md'), encoding='utf-8').read().replace('\r\n', '\n')
    i = s.index('★**A · 裁成【缺陷】的')
    j = s.index('★**B · 裁成', i)
    out = []
    for ln in s[i:j].split('\n'):
        m = re.match(r'\|\s*(\d+)\s*\|', ln)
        if not m:
            continue
        e = re.search(r'`(GET|POST|PUT|DELETE|PATCH) (/api/[^`]+)`', ln)
        out.append({'row': int(m.group(1)), 'method': e.group(1) if e else None, 'path': e.group(2) if e else None})
    return out


def ahttp():
    root = tree()
    srv = Srv(root, 5985, 'ahttp')
    out = {'head': head(), 'tree': root, 'base': srv.base, 'live_sha_前': sha(LIVE)[:16]}
    try:
        hid = pick_header(srv.db)
        mid = one(srv.db, 'SELECT id FROM model ORDER BY id LIMIT 1')
        eps = a_endpoints()
        out['A 表列數'] = len(eps)
        res = {}
        for role in ('viewer', 'manager'):
            c = Client(srv, role)
            ab0 = ab_counts(srv.db)
            rows = []
            for e in eps:
                if not e['path']:
                    rows.append(dict(e, status=None, 註='這一列沒有自己的端點(同 #n)'))
                    continue
                p = re.sub(r'<int:header_id>|<h>|<header_id>', str(hid), e['path'])
                p = re.sub(r'<[^>]+>', str(mid), p)
                if role == 'manager' and e['method'] != 'GET':
                    rows.append(dict(e, url=p, status=None, 註='manager 只打 GET(不寫沙盒,只證那一支活著)'))
                    continue
                st, j = c.call(e['method'], p, {} if e['method'] != 'GET' else None)
                rows.append(dict(e, url=p, status=st, err=(j.get('error') or '')[:60] if isinstance(j, dict) else ''))
            res[role] = {'rows': rows, 'DB 前後 A/B(C-971 口徑)': ab_diff(ab0, ab_counts(srv.db))}
        out['各角色'] = res
        # 節點數(含 display:none 的):/ie 裁斷重算、/agent-log 查詢框、/backup-admin 還原鈕
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            nd = {}
            for role in ROLES:
                ctx, pg = login(br, srv, role)
                r = {}
                for url, ids in (('/ie', ['btn-recalc-cutting']), ('/agent-log', ['q', 'ask'])):
                    resp = pg.goto(srv.base + url, wait_until='domcontentloaded')
                    pg.wait_for_timeout(2500)
                    r[url] = {'http': resp.status if resp else None, 'nodes': pg.evaluate(NODES_JS, ids)}
                nd[role] = r
                ctx.close()
            br.close()
        out['節點數'] = nd
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-900:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    save('b08_ahttp.json', out)
    return 0


# ───────────────── gates(17-1 七關,真畫面)─────────────────
def dlg_ok(pg, fill=None, timeout=15000):
    """頁上的 AtlasDialog(不是原生 dialog):有輸入框就先打字,再按確定那一顆。"""
    pg.wait_for_selector('#atlas-dlg-ok', timeout=timeout)
    if fill is not None and pg.locator('#atlas-dlg-input').count():
        pg.fill('#atlas-dlg-input', fill)
    pg.click('#atlas-dlg-ok')
    pg.wait_for_timeout(800)


def gates():
    root = tree()
    srv = Srv(root, 5986, 'gates')
    out = {'head': head(), 'tree': root, 'base': srv.base, 'live_sha_前': sha(LIVE)[:16], '關': {}, '沒走': []}
    S = Shots('gates')
    G = out['關']
    db = srv.db
    KEY, SHOE = 'B08KEY7', 'B08七關鞋'
    try:
        from playwright.sync_api import sync_playwright
        src = q(db, "SELECT a.model_id AS mid, COUNT(*) n FROM ob_articles a WHERE a.model_id IS NOT NULL AND a.header_id IS NOT NULL"
                    " AND (SELECT COUNT(*) FROM ob_articles b WHERE b.art=a.art)=1 GROUP BY a.model_id HAVING n>=4 ORDER BY n DESC LIMIT 1")[0]
        # 只挑全庫名字唯一的 ART(同名 ART 掛在兩個 header 時,【✕】與下拉的 art|header 會對到另一筆)
        arts3 = q(db, 'SELECT a.art, a.header_id FROM ob_articles a WHERE a.model_id=? AND (SELECT COUNT(*) FROM ob_articles b WHERE b.art=a.art)=1 ORDER BY a.art LIMIT 3', src['mid'])
        with sync_playwright() as p:
            br = p.chromium.launch()
            # ── 第 1 關:manager 建 Model,掛三個 ART(/models 真畫面;三個 ART 先從別的 Model 用【✕】抽下來)
            g = {}
            try:
                ctx, pg = login(br, srv, 'manager')
                pg.goto(srv.base + '/models', wait_until='domcontentloaded')
                pg.wait_for_timeout(3500)
                pg.fill('#nShoe', SHOE)
                pg.fill('#nDisp', SHOE)
                pg.fill('#nKey', KEY)
                g['建前截圖'] = S.take(pg, 'g1_before')
                pg.locator('button', has_text='建 Model').first.click()
                pg.wait_for_timeout(3500)
                mid = one(db, 'SELECT id FROM model WHERE model_key=?', KEY)
                g['新 Model id'] = mid
                g['畫面上看得到新鍵'] = pg.locator('text=' + KEY).count() > 0
                moved = []
                for a in arts3:
                    btn = pg.locator('button[onclick*="unassign(\'%s\'"]' % a['art'])
                    if not btn.count():
                        btn = pg.locator('button[onclick*="%s"]' % a['art'], has_text='✕')
                    if btn.count():
                        btn.first.click()
                        dlg_ok(pg)
                        pg.wait_for_timeout(2500)
                    moved.append((a['art'], one(db, 'SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', a['art'], a['header_id'])))
                g['先抽下來(art, 現在掛的 model)'] = moved
                hung = []
                for a in arts3:
                    pg.locator('button[onclick="showAssign(%d)"]' % mid).first.click()
                    pg.wait_for_timeout(800)
                    pg.select_option('#pick%d' % mid, '%s|%s' % (a['art'], a['header_id']))
                    pg.locator('#asg%d button' % mid, has_text='掛上').click()
                    pg.wait_for_timeout(3000)
                    hung.append(a['art'])
                n3 = one(db, 'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', mid)
                g['掛上後這顆 Model 的 ART 數(庫)'] = n3
                g['截圖'] = S.take(pg, 'g1_after')
                g['畫面有變'] = g['截圖'] != g['建前截圖']
                g['過'] = bool(mid and g['畫面上看得到新鍵'] and n3 == 3 and g['畫面有變'])
                ctx.close()
            except Exception as e:
                g['錯'] = '%s: %s' % (type(e).__name__, str(e)[:300])
                g['過'] = False
            g['摘要'] = {k: g.get(k) for k in ('新 Model id', '畫面上看得到新鍵', '掛上後這顆 Model 的 ART 數(庫)', '畫面有變', '錯')}
            G['1'] = g
            mid = g.get('新 Model id')
            # ── 第 2 關:manager 分派給 editor(/ie-list 右鍵 → 分派 → 打帳號)
            g = {}
            try:
                ctx, pg = login(br, srv, 'manager')
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_timeout(4000)
                row = pg.locator('tr.mrow[data-model="%s"]' % mid).first
                row.scroll_into_view_if_needed()
                row.click(button='right')
                pg.wait_for_timeout(800)
                g['右鍵選單分派那一項'] = pg.locator('#ctx-assign').count()
                g['那一項的字'] = pg.locator('#ctx-assign').first.inner_text() if g['右鍵選單分派那一項'] else None
                pg.locator('#ctx-assign').first.click()
                dlg_ok(pg, fill=USERS['editor'][0])
                pg.wait_for_timeout(2500)
                uid = one(db, 'SELECT id FROM sys_users WHERE username=?', USERS['editor'][0])
                g['ie_assignments 這顆 / editor'] = len(q(db, 'SELECT 1 FROM ie_assignments WHERE user_id=? AND (model_id=? OR header_id IN (SELECT header_id FROM ob_articles WHERE model_id=?))', uid, mid, mid)) if 'model_id' in [c['name'] for c in q(db, 'PRAGMA table_info(ie_assignments)')] else len(q(db, 'SELECT 1 FROM ie_assignments WHERE user_id=? AND header_id IN (SELECT header_id FROM ob_articles WHERE model_id=?)', uid, mid))
                g['截圖'] = S.take(pg, 'g2_after')
                g['過'] = bool(g['右鍵選單分派那一項'] and g['ie_assignments 這顆 / editor'] > 0)
                ctx.close()
            except Exception as e:
                g['錯'] = '%s: %s' % (type(e).__name__, str(e)[:300])
                g['過'] = False
            g['摘要'] = {k: g.get(k) for k in ('那一項的字', 'ie_assignments 這顆 / editor', '錯')}
            G['2'] = g
            # ── 第 3 / 4 / 5 關:editor 開編輯頁畫出【裁斷機】、填一道看標時 / 理論即時算、存檔
            g3, g4, g5 = {}, {}, {}
            try:
                ctx, pg = login(br, srv, 'editor')
                url = '/ie-edit?model_id=%s&eolr=120&segment=cutting' % mid
                pg.goto(srv.base + url, wait_until='domcontentloaded')
                try:
                    pg.wait_for_selector('#grid tr[data-zone]', timeout=25000)
                except Exception:
                    pass
                pg.wait_for_timeout(4000)
                zh = pg.evaluate("()=>[...document.querySelectorAll('tr.zone-h')].map(t=>(t.getAttribute('data-zone-h')||t.innerText||'').trim()).slice(0,30)")
                g3['分區標題'] = zh
                g3['裁斷機那一區在'] = any('裁斷機' in z for z in zh)
                g3['截圖'] = S.take(pg, 'g3_editor_open')
                g3['過'] = g3['裁斷機那一區在']
                # 第 4 關:裁斷機那一區的常駐空白新增列,逐格打字
                Z = '裁斷機'
                info = pg.evaluate("""(z)=>{ const tr=document.querySelector('tr[data-zone="'+z+'"][data-newrow]');
                    if(!tr) return null; return {text:tr.innerText, inputs:[...tr.querySelectorAll('input,select,textarea')].filter(e=>!e.disabled&&!e.readOnly&&e.offsetParent!==null).map(e=>({k:e.getAttribute('data-k')||e.name||e.className, t:e.type||e.tagName}))}; }""", Z)
                g4['新增列(打字前)'] = info
                CELLS = """(z)=>[...document.querySelectorAll('tr[data-zone="'+z+'"][data-seq]')].map(r=>[...r.querySelectorAll('td')].map(td=>{
                    const i=td.querySelector('input,select,textarea'); if(!i) return (td.innerText||'').trim(); return (i.disabled||i.readOnly)?('[算]'+(i.value||'')):('[入]'+(i.value||''));}))"""
                cells0 = pg.evaluate(CELLS, Z)
                if info and info['inputs']:
                    inps = pg.locator('tr[data-zone="%s"][data-newrow] input:not([disabled]):not([readonly])' % Z)
                    n = inps.count()
                    for i in range(n):
                        el = inps.nth(i)
                        t = (el.get_attribute('type') or 'text').lower()
                        if t in ('checkbox', 'radio', 'hidden'):
                            continue
                        el.click()
                        el.fill('B08部件' if t == 'text' and i == 0 else '12')
                        el.press('Tab')
                        pg.wait_for_timeout(300)
                    pg.wait_for_timeout(1500)
                    after = pg.evaluate("""(z)=>{ const rows=[...document.querySelectorAll('tr[data-zone="'+z+'"][data-seq]')];
                        return rows.map(r=>({newrow:r.getAttribute('data-newrow'), text:r.innerText.replace(/\\s+/g,' ').slice(0,200),
                          formula:[...r.querySelectorAll('td.fx, td.formula, td[data-fx], td.calc, td.derived, td.gray')].map(t=>t.innerText.trim())})); }""", Z)
                    g4['打字後那一區每一列'] = after
                    g4['截圖'] = S.take(pg, 'g4_typed')
                    cells1 = pg.evaluate(CELLS, Z)
                    # 沒有輸入框的格(標時 / 理論人數這類灰底算出來的)打字前後由空 / — 變成數字 ⇒ 即時算出來
                    chg = []
                    for ri, row in enumerate(cells1):
                        old = cells0[ri] if ri < len(cells0) else []
                        for ci, v in enumerate(row):
                            o = old[ci] if ci < len(old) else ''
                            if not v.startswith('[入]') and v != o and re.match(r'^-?[\d,.]+$', v.replace('[算]', '') or ''):
                                chg.append({'列': ri, '格': ci, '前': o, '後': v})
                    g4['算出來的格(打字前 → 後)'] = chg[:12]
                    g4['公式格有值'] = [c['後'] for c in chg]
                    g4['過'] = bool(chg)
                else:
                    g4['過'] = False
                    g4['錯'] = '裁斷機那一區找不到可打字的常駐空白新增列'
                # 第 5 關:存檔
                n0 = one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', mid)
                if pg.locator('#btn-save').count():
                    try:
                        with pg.expect_response(lambda r: '/api/' in r.url and r.request.method in ('PUT', 'POST'), timeout=30000) as ri:
                            pg.click('#btn-save')
                        g5['存檔 HTTP'] = ri.value.status
                    except Exception as e:
                        g5['存檔 HTTP'] = 'no response: %s' % str(e)[:80]
                    pg.wait_for_timeout(3000)
                n1 = one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', mid)
                g5['庫裡這顆 Model 的道數 前 / 後'] = [n0, n1]
                g5['截圖'] = S.take(pg, 'g5_saved')
                g5['過'] = (g5.get('存檔 HTTP') == 200 and n1 > n0)
                ctx.close()
            except Exception as e:
                for g in (g3, g4, g5):
                    g.setdefault('錯', '%s: %s' % (type(e).__name__, str(e)[:300]))
                    g.setdefault('過', False)
            g3['摘要'] = {k: g3.get(k) for k in ('裁斷機那一區在', '分區標題', '錯')}
            g4['摘要'] = {k: g4.get(k) for k in ('公式格有值', '錯')}
            g5['摘要'] = {k: g5.get(k) for k in ('存檔 HTTP', '庫裡這顆 Model 的道數 前 / 後', '錯')}
            G['3'], G['4'], G['5'] = g3, g4, g5
            # ── 第 6 關:送審 → 駁回 → 改 → 通過 → 鎖定
            g = {'步': []}
            try:
                url = '/ie-edit?model_id=%s&eolr=120&segment=cutting' % mid

                def ed_submit(tag):
                    ctx, pg = login(br, srv, 'editor')
                    pg.goto(srv.base + url, wait_until='domcontentloaded')
                    pg.wait_for_timeout(5000)
                    vis = pg.evaluate("()=>{const b=document.getElementById('btn-submit-review');return b?(b.offsetParent!==null):null}")
                    if vis:
                        pg.click('#btn-submit-review')
                        dlg_ok(pg)
                        pg.wait_for_timeout(3000)
                    g['步'].append({'步': tag, '送審鈕看得見': vis, '截圖': S.take(pg, 'g6_%s' % tag)})
                    ctx.close()

                def mg(act, tag):
                    ctx, pg = login(br, srv, 'manager')
                    pg.goto(srv.base + '/ie/reviews', wait_until='domcontentloaded')
                    pg.wait_for_timeout(4000)
                    sel = 'button.%s' % ('b-ok' if act == 'ok' else 'b-no')
                    n = pg.locator(sel).count()
                    done = 0
                    # 一次送審會每個 header 各記一筆(這顆 Model 掛了幾個 header 就幾筆)⇒ 佇列裡每一筆都按一次
                    for _ in range(10):
                        b = pg.locator(sel)
                        if not b.count():
                            break
                        b.first.click()
                        if act == 'ok':
                            dlg_ok(pg)
                            try:
                                dlg_ok(pg, timeout=3000)          # 已有鎖定版那一問(51-3),沒有就跳過
                            except Exception:
                                pass
                        else:
                            dlg_ok(pg, fill='B08 七關:駁回一次')
                        pg.wait_for_timeout(2500)
                        done += 1
                    g['步'].append({'步': tag, '佇列裡那一顆鈕數': n, '按了幾筆': done, '截圖': S.take(pg, 'g6_%s' % tag)})
                    ctx.close()
                ed_submit('送審1')
                g['送審後 pending'] = len(q(db, "SELECT 1 FROM ie_review WHERE status='pending'"))
                mg('no', '駁回')
                g['駁回後 rejected'] = len(q(db, "SELECT 1 FROM ie_review WHERE status='rejected'"))
                # 改:editor 開頁改一格再存
                ctx, pg = login(br, srv, 'editor')
                pg.goto(srv.base + url, wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                ed = pg.locator('tr[data-zone="裁斷機"][data-seq]:not([data-newrow]) input:not([disabled]):not([readonly])')
                g['改那一格可打字'] = ed.count()
                if ed.count():
                    el = ed.nth(min(1, ed.count() - 1))
                    el.click()
                    el.fill('13')
                    el.press('Tab')
                    pg.wait_for_timeout(800)
                    try:
                        with pg.expect_response(lambda r: '/api/' in r.url and r.request.method in ('PUT', 'POST'), timeout=30000) as ri:
                            pg.click('#btn-save')
                        g['改後存檔 HTTP'] = ri.value.status
                    except Exception as e:
                        g['改後存檔 HTTP'] = 'no response: %s' % str(e)[:80]
                    pg.wait_for_timeout(2500)
                g['步'].append({'步': '改', '截圖': S.take(pg, 'g6_edit')})
                ctx.close()
                ed_submit('送審2')
                mg('ok', '通過')
                g['approved 列(這顆)'] = len(q(db, 'SELECT 1 FROM model_ie_stage_approved WHERE model_id=?', mid))
                g['核准結果(activity_log 最後一筆核准)'] = q(db, "SELECT result, detail FROM activity_log WHERE category='review' AND action='核准' ORDER BY id DESC LIMIT 1")
                g['ie_review 各筆'] = q(db, 'SELECT id, header_id, status, art FROM ie_review ORDER BY id')
                ctx, pg = login(br, srv, 'editor')
                pg.goto(srv.base + url, wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                g['鎖定後 editor 可打字格'] = pg.evaluate("()=>[...document.querySelectorAll('#grid input,#grid select,#grid textarea')].filter(e=>e.offsetParent!==null&&!e.disabled&&!e.readOnly).length")
                g['步'].append({'步': '鎖定後', '截圖': S.take(pg, 'g6_locked')})
                ctx.close()
                g['過'] = bool(g['送審後 pending'] and g['駁回後 rejected'] and g['approved 列(這顆)'] and g['鎖定後 editor 可打字格'] == 0)
            except Exception as e:
                g['錯'] = '%s: %s' % (type(e).__name__, str(e)[:300])
                g['過'] = False
            g['摘要'] = {k: g.get(k) for k in ('送審後 pending', '駁回後 rejected', '改後存檔 HTTP', 'approved 列(這顆)', '核准結果(activity_log 最後一筆核准)', '鎖定後 editor 可打字格', '錯')}
            G['6'] = g
            # ── 第 7 關:viewer 登入,零可改入口(三層)
            g = {}
            try:
                fp0 = table_fp(db, CORE_T)
                ctx, pg = login(br, srv, 'viewer')
                pg.goto(srv.base + '/ie-edit?model_id=%s&eolr=120&segment=cutting' % mid, wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                d = pg.evaluate(C903_JS)
                nodes = pg.evaluate(NODES_JS, ['btn-save', 'btn-submit-review', 'btn-withdraw-review', 'btn-save-as', 'btn-del-stage', 'btn-approve-stage', 'btn-unlock-stage'])
                g['截圖'] = S.take(pg, 'g7_viewer')
                ctx.close()
                cv = Client(srv, 'viewer')
                sid = one(db, 'SELECT stage_id FROM model_ie_stage_approved WHERE model_id=? LIMIT 1', mid) or one(db, 'SELECT id FROM model_ie_stage WHERE model_id=? LIMIT 1', mid)
                api = {'PUT ie_row': cv.call('PUT', '/api/model/%s/ie_row' % mid, {'stage_id': sid, 'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1, 'part_name': 'B08viewer'})[0],
                       'POST ie_stages': cv.call('POST', '/api/model/%s/ie_stages' % mid, {'stage_name': 'B08v', 'source_stage_id': sid})[0],
                       'POST review/submit': cv.call('POST', '/api/model/%s/review/submit' % mid, {'stage_id': sid, 'eolr': 120})[0]}
                fp1 = table_fp(db, CORE_T)
                entry = {k: v['n'] for k, v in nodes.items()}
                fill_data = [x for x in d['fill'] if not x.startswith('SELECT#stage-sel')]
                g['三層'] = {'入口節點數': entry, '可填格(扣 #stage-sel)': fill_data[:10], 'API': api, 'DB 前後相同': fp0 == fp1}
                g['三層過'] = (sum(entry.values()) == 0 and not fill_data and all(v in (403, 405, 409) for v in api.values()) and fp0 == fp1)
                g['過'] = g['三層過']
            except Exception as e:
                g['錯'] = '%s: %s' % (type(e).__name__, str(e)[:300])
                g['過'] = False
            g['摘要'] = {'三層': g.get('三層'), '錯': g.get('錯')}
            G['7'] = g
            br.close()
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-900:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    out['截圖'] = S.list
    save('b08_gates.json', out)
    return 0


# ───────────────── zone ─────────────────
UNK = 'B08未知分區'


def zone(patch=None):
    if patch:
        root, red, okred = red_tree(patch)
    else:
        root, red, okred = tree(), None, True
    out = {'head': head(), 'tree': root, 'patch': patch, 'red': red, '破壞下成功': okred, 'live_sha_前': sha(LIVE)[:16]}
    S = Shots('zone_%s' % (patch or 'main'))
    if not okred:
        out['錯'] = '破壞沒下成功,不跑'
        save('b08_zone_%s.json' % (patch or 'main'), out)
        return 0
    srv = Srv(root, 5984, 'zone_%s' % (patch or 'main'))
    out['base'] = srv.base
    try:
        from playwright.sync_api import sync_playwright
        L, U, V = pick_models(srv.db)
        cm = Client(srv, 'manager')
        uid = one(srv.db, 'SELECT id FROM sys_users WHERE username=?', USERS['editor'][0])
        out['assign'] = cm.call('POST', '/api/model/%d/assign' % U['mid'], {'user_id': uid})
        c = sqlite3.connect(srv.db)
        tmpl = c.execute("SELECT * FROM model_ie_process WHERE stage_id=? AND segment='cutting' LIMIT 1", (U['sid'],)).fetchone()
        cols = [r[1] for r in c.execute('PRAGMA table_info(model_ie_process)')]
        row = dict(zip(cols, tmpl))
        row.pop('id', None)
        row['zone'], row['seq'] = UNK, 1
        c.execute('INSERT INTO model_ie_process (%s) VALUES (%s)' % (','.join(row), ','.join('?' * len(row))), list(row.values()))
        c.commit()
        out['塞進去的那一列'] = {'model': U['mid'], 'stage': U['sid'], 'eolr': U['eolr'], 'zone': UNK,
                             '庫裡現在有': c.execute('SELECT COUNT(*) FROM model_ie_process WHERE zone=?', (UNK,)).fetchone()[0]}
        c.close()
        ce = Client(srv, 'editor')
        st, j = ce.call('GET', '/api/model/%d/ie?eolr=%s&segment=cutting&stage_id=%s' % (U['mid'], U['eolr'], U['sid']))
        zz = [z for z in (j.get('zones') or []) if z.get('zone') == UNK]
        out['API'] = {'http': st, 'ok': j.get('ok'), '那一區在不在': bool(zz),
                      '那一區的 cols': (zz[0].get('cols') if zz else None), '那一區的鍵': sorted(zz[0].keys()) if zz else None,
                      'error_key': j.get('error_key')}
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx, pg = login(br, srv, 'editor')
            pg.goto(srv.base + edit_url(U), wait_until='domcontentloaded')
            try:
                pg.wait_for_selector('#grid tr[data-zone]', timeout=20000)
            except Exception:
                pass
            pg.wait_for_timeout(4500)
            out['畫面'] = pg.evaluate("""(z)=>{
              const rows=[...document.querySelectorAll('tr[data-zone="'+z+'"]')];
              const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
              const inp=rows.flatMap(r=>[...r.querySelectorAll('input,select,textarea')]);
              return {rows:rows.length, cells:rows.map(r=>r.querySelectorAll('td').length),
                      fillable:inp.filter(e=>vis(e)&&!e.disabled&&!e.readOnly).length,
                      header:[...document.querySelectorAll('[data-zone-h]')].map(h=>h.getAttribute('data-zone-h')).filter(x=>x===z).length,
                      bodyHas:(document.body.innerText||'').indexOf(z)>=0};
            }""", UNK)
            out['畫面']['截圖'] = S.take(pg, 'editor_U_unknown_zone')
            ctx.close()
            br.close()
        lt = srv.logtext()
        out['伺服器 log 有 UNKNOWN ZONE 告警'] = len(re.findall(r'UNKNOWN ZONE', lt))
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s | %s' % (type(e).__name__, str(e)[:400], traceback.format_exc()[-1200:])
    finally:
        srv.stop()
    out['live_sha_後'] = sha(LIVE)[:16]
    out['真庫 sha256 不變'] = out['live_sha_前'] == out['live_sha_後']
    out['截圖'] = S.list
    save('b08_zone_%s.json' % (patch or 'main'), out)
    return 0


if __name__ == '__main__':
    k = sys.argv[1]
    pt = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == '--patch' else None
    sys.exit({'scan': scan, 'backup': lambda: backup(pt), 'stage': lambda: stage(pt), 'zone': lambda: zone(pt), 'ahttp': ahttp, 'gates': gates}[k]())
