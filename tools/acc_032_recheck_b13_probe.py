# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 13 批(第 181~195 條)量測工具 —— 沙盒站 + 沙盒庫,照驗收欄點名的那幾支量表真的跑。

本批 15 條是 10_SPEC 第 32~36 部【逐格比對量表】那一族(C-879 / C-894 / C-895 / C-901 / C-1010~C-1017)。
驗收欄點名的量表都在 `DC\\3_過程\\工具\\`,寫死指著 5140 真站 / 真庫 / 已移除的密碼字面 / 已搬走的落檔
⇒ 本工具把它們【原樣複製】到 `DC\\9_待刪\\032_recheck\\b13_tools\\`,只把這幾個常數改成指沙盒(逐處 assert 恰改 1 處):
站網址、庫路徑、密碼(每趟隨機、不落檔)、落檔位置、截圖(一律不截)、C969 落檔路徑(原位已不在,改指 `9_歸檔` 那一份)。
判準那幾行一個字不動。

5140 現庫已經沒有 `C879-STD` / `C1013-NOMERGE-…` / `C914-FILL` 這幾顆樣本(本輪實查)⇒
seed 段照 10_SPEC 32-2「走站上的 API 建」那一條,用量表自己的 `--seed` 在【沙盒庫】重灌 C879-STD 與 NOMERGE 兩顆(不碰 5140)。

分段(A-4 第 5 條):seed / ui33(類 4)/ ui36(類 4)/ api36 / pure;每段一份落檔 `b13_<段>.json`(在 BOX)。
落檔只記數字、布林、我自己建的名字與值;庫複本裡的鞋名、ART 名、帳號名一律不落檔(只記 id)。不截圖。
"""
import hashlib
import http.cookiejar
import io
import json
import os
import random
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True              # 量表複本在 DC 底下(Drive 同步範圍),不留 __pycache__
ROOT =os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b11_probe as P11     # noqa: E402  只借 pick_tree / q / one / sha

DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
LIVE = r'D:\smartpn-station\station.db'
SRC_TOOLS = os.path.join(DC, '3_過程', '工具')
TOOLS = os.path.join(BOX, 'b13_tools')
TOOLS_OUT = os.path.join(BOX, 'b13_tools_out')
C969_NOW = os.path.join(DC, '9_歸檔', '歷史實得_C編號', 'C969_那6筆eolr190_實得.json')
STATE = os.path.join(BOX, 'b13_state.json')
PY = sys.executable
PW = secrets.token_urlsafe(18)          # 每趟隨機,不落檔(往來 041)
USERS = {'admin': ('b13_adm', 'B13管理', 'admin'), 'manager': ('manager', 'B13經理', 'manager'),
         'editor': ('editor', 'B13編輯', 'data_entry'), 's7ed': ('s7ed', 'B13編輯s7', 'data_entry')}
STD = ('C879-STD', 'C879標準測試資料')
NOMERGE = ('C1013-NOMERGE-0908022633', 'C1013 無合併群樣本')
q, one, sha = P11.q, P11.one, P11.sha

MK = r'''
import os, sys
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate, sqlite3
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
pw = os.environ['B13_PW']
for u, d, r in %(users)r:
    c = sqlite3.connect(%(db)r); row = c.execute('SELECT id FROM sys_users WHERE username=?', (u,)).fetchone(); c.close()
    if row:
        x = db.update_user(row[0], password=pw)
    else:
        x = db.create_user(u, d, r, pw)
    assert x.get('ok'), (u, x)
print('USERS_OK')
'''


def live_sha():
    return sha(LIVE)[:16]


class Srv:
    """沙盒站:庫 = src 的線上複本(sqlite backup API;src 預設 5140 真庫,唯讀開)。"""

    def __init__(self, root, port, tag, src=LIVE):
        self.port, self.base, self.root = port, 'http://127.0.0.1:%d' % port, root
        self.tmp = tempfile.mkdtemp(prefix='b13_%s_%d_' % (tag, port), dir=BOX)
        self.db = os.path.join(self.tmp, 'sbx.db')
        s0 = sqlite3.connect('file:%s?mode=ro' % src.replace('\\', '/'), uri=True)
        d0 = sqlite3.connect(self.db)
        s0.backup(d0)
        d0.close()
        s0.close()
        self.bk, self.share = os.path.join(self.tmp, 'bk'), os.path.join(self.tmp, 'share')
        os.makedirs(self.bk)
        os.makedirs(self.share)
        env = dict(os.environ, ATLAS_DB=self.db, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8',
                   ATLAS_BACKUP_DIR=self.bk, ATLAS_BACKUP_SHARE=self.share, B13_PW=PW, TEMP=self.tmp, TMP=self.tmp)
        env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
        mk = subprocess.run([PY, '-c', MK % {'fb': os.path.join(root, 'flask_backend'), 'db': self.db,
                                             'users': list(USERS.values())}],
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


def save(name, obj):
    p = os.path.join(BOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)
    return p


def seg_banner(i, n, name):
    print('第 %d 段 / 共 %d 段:%s' % (i, n, name), flush=True)


# ══ 量表複本(只改指向沙盒的常數;判準行一個字不動)═══════════════════════════
PATCH = {
    'cell_compare.py': [
        ("STATION_DB = r'D:\\smartpn-station\\station.db'", "STATION_DB = os.environ['B13_DB']"),
        ("OUT = r'D:\\smartpn-datacenter\\DC\\3_過程'", "OUT = os.environ['B13_OUT']"),
        ("BASE = 'http://127.0.0.1:5140'", "BASE = os.environ['B13_BASE']"),
        ("PW = '〔密碼不記錄 · 往來041〕'", "PW = os.environ['B13_PW']"),
        ("C969 = r'D:\\smartpn-datacenter\\DC\\3_過程\\C969_那6筆eolr190_實得.json'", "C969 = os.environ['B13_C969']"),
    ],
    'c1016_yangben.py': [
        ("STATION_DB = 'D:/smartpn-station/station.db'", "import os\nSTATION_DB = os.environ['B13_DB'].replace('\\\\', '/')"),
    ],
    '_c894_repro.py': [
        ("BASE = 'http://127.0.0.1:5140'", "BASE = os.environ['B13_BASE']"),
        ("PW = '〔密碼不記錄 · 往來041〕'", "PW = os.environ['B13_PW']"),
        ("DB = os.path.join('D:', os.sep, 'smartpn-station', 'station.db')", "DB = os.environ['B13_DB']"),
        ("OUT = os.path.join(DC, 'DC', '3_過程', 'C894_存檔靜默失敗_實得_20260904.json')", "OUT = os.path.join(os.environ['B13_OUT'], 'C894_out.json')"),
        ("SHOT = os.path.join(DC, 'DC', '3_過程', '劇本證據', 'shots_20260904_C894')", "SHOT = os.path.join(os.environ['B13_OUT'], 'noshot')"),
        ("MODEL_ID = 4\n", "MODEL_ID = int(os.environ['B13_MID'])\n"),
        ("STAGE_ID = 7\n", "STAGE_ID = int(os.environ['B13_SID'])\n"),
        ("        pg.screenshot(path=os.path.join(SHOT, '01_打錯被擋下.png'), full_page=True)\n", "        pass  # b13:不截圖\n"),
        ("        pg.screenshot(path=os.path.join(SHOT, '02_改對再存.png'), full_page=True)\n", "        pass  # b13:不截圖\n"),
    ],
    '_c901_screen.py': [
        ("BASE = 'http://127.0.0.1:5140'", "BASE = os.environ['B13_BASE']"),
        ("PW = '〔密碼不記錄 · 往來041〕'", "PW = os.environ['B13_PW']"),
        ("C969 = os.path.join(DC, 'DC', '3_過程', 'C969_那6筆eolr190_實得.json')", "C969 = os.environ['B13_C969']"),
        ("BODY_JSON = os.path.join(DC, 'DC', '3_過程', '_c879_body.json')","BODY_JSON = os.path.join(os.environ['B13_OUT'], '_c879_body.json')"),
        ("OUT = os.path.join(DC, 'DC', '3_過程', 'C901_畫面逐格_實得_20260904.json')", "OUT = os.path.join(os.environ['B13_OUT'], 'C901_out.json')"),
        ("SHOT = os.path.join(DC, 'DC', '3_過程', '劇本證據', 'shots_20260904_C901')", "SHOT = os.path.join(os.environ['B13_OUT'], 'noshot')"),
        ("                pg.screenshot(path=sp, full_page=True)\n", "                pass  # b13:不截圖\n"),
        ("                res['shots'].append({'seg': seg, 'path': sp, 'sha256': sha256(sp)})\n", "                pass  # b13:不截圖\n"),
    ],
    '_c1014_qunceng_heji.py': [
        ("DB = 'D:/smartpn-station/station.db'", "DB = os.environ['B13_DB'].replace('\\\\', '/')"),
        ("BASE = 'http://127.0.0.1:5140'", "BASE = os.environ['B13_BASE']"),
        ("PW = '〔密碼不記錄 · 往來041〕'", "PW = os.environ['B13_PW']"),
        ("SHOT = os.path.join(DC, '3_過程', '劇本證據', 'shots_20260908_C1014')", "SHOT = os.path.join(os.environ['B13_OUT'], 'noshot')"),
        ("OUT = os.path.join(DC, '3_過程', 'C1014_群層合計_實得.json')", "OUT = os.path.join(os.environ['B13_OUT'], 'C1014_out.json')"),
    ],
}
# 36-11-7 ①「前後」那一組的【前】:C-1013 第一刀之前的寫法(版本鍵直接送製程層那個 EOLR)
PRE1013 = [("        ver_eolr = page_eolr if page_eolr in ALLOW else ALLOW[-1]\n", "        ver_eolr = page_eolr  # b13:C-1013 第一刀之前\n"),
           ("        assert ver_eolr in ALLOW, \\\n            '★版本鍵 %r 不在產品碼那一份名單 %r ⇒ 這一列一定被擋' % (ver_eolr, ALLOW)\n", "")]
# 36-11-7 ②【是 0 就當場停】:C-1013 第二刀之前的放行條件(沒有 post:: 那一段)
PRE1013_POST = [("or f in TXT_SRC or key.startswith('post::'):", "or f in TXT_SRC:")]


def mk_tools():
    os.makedirs(TOOLS, exist_ok=True)       # 原地覆寫(不 rmtree:__pycache__ 會被鎖)
    os.makedirs(TOOLS_OUT, exist_ok=True)
    rec = {}
    for fn, reps in PATCH.items():
        src = io.open(os.path.join(SRC_TOOLS, fn), encoding='utf-8', newline='').read()
        rec[fn] = {'sha_原檔': hashlib.sha256(src.encode('utf-8')).hexdigest()[:16], '改處': []}
        for a, b in reps:
            n = src.count(a)
            assert n == 1, (fn, a[:60], n)
            src = src.replace(a, b)
            rec[fn]['改處'].append(a[:70])
        io.open(os.path.join(TOOLS, fn), 'w', encoding='utf-8', newline='').write(src)
    base = io.open(os.path.join(TOOLS, 'cell_compare.py'), encoding='utf-8', newline='').read()
    for name, reps in (('cell_compare_pre1013.py', PRE1013), ('cell_compare_prepost.py', PRE1013_POST)):
        s = base
        for a, b in reps:
            assert s.count(a) == 1, (name, a[:60], s.count(a))
            s = s.replace(a, b)
        io.open(os.path.join(TOOLS, name), 'w', encoding='utf-8', newline='').write(s)
    return rec


def post_label():
    """產品碼 database.py 的 POST_LABEL 字面值(原封讀,不 import)。"""
    import ast
    src = io.open(os.path.join(ROOT, 'flask_backend', 'database.py'), encoding='utf-8').read()
    i = src.index('\nPOST_LABEL = ')
    j = src.index('{', i)
    k = src.index('}', j)
    return ast.literal_eval(src[j:k + 1])


def tool_env(srv):
    return dict(os.environ, B13_DB=srv.db, B13_OUT=TOOLS_OUT, B13_BASE=srv.base, B13_PW=PW, B13_C969=C969_NOW,
                PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')


def run_tool(srv, script, args, extra=None, timeout=1500):
    env = tool_env(srv)
    for k in ('DC_SAMPLE_MODEL_KEY', 'DC_SAMPLE_STAGE_NAME'):
        env.pop(k, None)
    env.update(extra or {})
    t0 = time.time()
    r = subprocess.run([PY, os.path.join(TOOLS, script)] + list(args), cwd=TOOLS, env=env,
                       capture_output=True, encoding='utf-8', errors='replace', timeout=timeout)
    out = (r.stdout or '') + (('\n[stderr]\n' + r.stderr) if r.stderr else '')
    out = out.replace(PW, '〔沙盒密碼〕')
    return {'rc': r.returncode, 'sec': round(time.time() - t0, 1), 'tail': out[-3000:]}


def jload(p):
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def counts(db, sid=None):
    d = {'model_ie_post_actual 全表': one(db, 'SELECT COUNT(*) FROM model_ie_post_actual'),
         'post_actual 去重鍵數': one(db, 'SELECT COUNT(*) FROM (SELECT DISTINCT row_id, post_op_id, legacy_key, eolr FROM model_ie_post_actual)'),
         'post_actual post_op_id NULL': one(db, 'SELECT COUNT(*) FROM model_ie_post_actual WHERE post_op_id IS NULL'),
         'model_ie_row_actual 全表': one(db, 'SELECT COUNT(*) FROM model_ie_row_actual')}
    if sid:
        d['該版 model_ie_process'] = one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', sid)
        d['該版 post_actual'] = one(db, 'SELECT COUNT(*) FROM model_ie_post_actual a JOIN model_ie_process p ON p.id=a.row_id WHERE p.stage_id=?', sid)
    return d


def stage_ids(db, key, name):
    m = q(db, 'SELECT id FROM model WHERE model_key=?', key)
    if len(m) != 1:
        return None
    s = q(db, 'SELECT id FROM model_ie_stage WHERE model_id=? AND stage_name=?', m[0]['id'], name)
    return (m[0]['id'], s[0]['id']) if len(s) == 1 else (m[0]['id'], None)


# ══ 段 1 · seed(沙盒庫重灌樣本 + 34-2 + 36-11-7 + 32-4 ①)═══════════════════════
def seg_seed():
    seg_banner(1, 5, 'seed')
    root = P11.pick_tree()[0]
    out = {'5140 sha 開場': live_sha(), '產品樹': os.path.basename(root)}
    lc =sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    out['5140 現庫樣本'] = {k: lc.execute('SELECT COUNT(*) FROM model WHERE model_key=?', (k,)).fetchone()[0]
                         for k in (STD[0], NOMERGE[0], 'C914-FILL')}
    out['5140 現庫 合併群數'] = lc.execute('SELECT COUNT(*) FROM model_ie_process_group').fetchone()[0]
    out['5140 現庫 group id 41'] = lc.execute('SELECT COUNT(*) FROM model_ie_process_group WHERE id=41').fetchone()[0]
    lc.close()
    out['量表複本'] = mk_tools()
    out['C969 原位在不在'] = os.path.exists(os.path.join(DC, '3_過程', 'C969_那6筆eolr190_實得.json'))
    out['C969 改指(9_歸檔)在不在'] = os.path.exists(C969_NOW)
    srv = Srv(root, 5981, 'seed')
    try:
        db = srv.db
        out['開場'] = counts(db)
        # 原樣跑一次 --compare(樣本不在 ⇒ 量表自己會叫):證「照原樣在現庫上跑不動」
        out['現庫原樣 --compare'] = run_tool(srv, 'cell_compare.py', ['--compare'])
        # 照 32-2 走 API 灌;被 422 err.post.nogroup 擋的那幾列 ⇒ 照產品自己的訊息「先在該分區按＋工序組建立」
        #   用 editor 走 POST /api/model/<id>/post_ops 建,再灌一次(造情境,逐筆記在落檔)
        def seed_with_ops(key, name, script='cell_compare.py', tag=''):
            env = {'DC_SAMPLE_MODEL_KEY': key, 'DC_SAMPLE_STAGE_NAME': name}
            sp = os.path.join(TOOLS_OUT, '_c879_seed.json')
            if os.path.exists(sp):
                os.remove(sp)
            ra = run_tool(srv, script, ['--seed'], env)
            sa = jload(sp)
            ids = stage_ids(db, key, name)
            miss = {}
            for x in (sa or {}).get('refused') or []:
                rs = x.get('resp') or {}
                if rs.get('error_key') == 'err.post.nogroup':
                    for g in rs.get('missing_post_group') or []:
                        miss.setdefault((rs.get('segment'), rs.get('zone')), [])
                        if g not in miss[(rs.get('segment'), rs.get('zone'))]:
                            miss[(rs.get('segment'), rs.get('zone'))].append(g)
            ed = Client(srv, 'editor')
            made = []
            lab = post_label()
            for (sg, zn), names in miss.items():
                for nmz in names:
                    st_, j_ = ed.call('POST', '/api/model/%d/post_ops' % ids[0], {'segment': sg, 'zone': zn, 'name_zh': nmz})
                    # 造情境(沙盒庫直寫):畫面「＋工序組」建的組沒有 legacy_key,而 _post_group_check 認的是 legacy_key
                    #   ⇒ 補上導入路徑(database.py 寫 legacy_key 的那幾支)會寫的那一格;只動我剛建的那一列
                    lk = [k for k, v in lab.items() if v == nmz]
                    cc = sqlite3.connect(db)
                    n_ = cc.execute('UPDATE model_post_op SET legacy_key=? WHERE model_id=? AND segment=? AND zone=? AND name_zh=? AND legacy_key IS NULL',
                                    (lk[0] if lk else None, ids[0], sg, zn, nmz)).rowcount
                    cc.commit()
                    cc.close()
                    made.append({'segment': sg, 'zone': zn, 'name': nmz, 'http': st_, 'ok': j_.get('ok'),
                                 '補 legacy_key(沙盒直寫)': lk[0] if lk else None, '改到列數': n_})
            if os.path.exists(sp):
                os.remove(sp)
            rb = run_tool(srv, script, ['--seed'], env)
            sb = jload(sp)
            return {'第一次': {'rc': ra['rc'], 'seed落檔': sa, 'tail': ra['tail'][-400:]}, '建工序組': made,
                    '第二次': {'rc': rb['rc'], 'seed落檔': sb, 'tail': rb['tail'][-400:]}, 'ids': ids}
        out['seed C879-STD'] = seed_with_ops(*STD)
        std = out['seed C879-STD']['ids']
        out['C879-STD ids'] = std
        out['C879-STD 灌完'] = counts(db, std[1] if std else None)
        # 34-2 ① 時序:再存兩次(同一份母體、同一條 API 路),逐次數
        for k in (3, 4):
            rk = run_tool(srv, 'cell_compare.py', ['--seed'], {'DC_SAMPLE_MODEL_KEY': STD[0], 'DC_SAMPLE_STAGE_NAME': STD[1]})
            out['seed C879-STD 第%d次' % k] = {'run': {'rc': rk['rc'], 'tail': rk['tail'][-600:]},
                                            'seed落檔': jload(os.path.join(TOOLS_OUT, '_c879_seed.json')),
                                            '數': counts(db, std[1] if std else None)}
        out['seed NOMERGE'] = seed_with_ops(*NOMERGE)
        nm = out['seed NOMERGE']['ids']
        out['NOMERGE ids'] = nm
        # 32-4 ①:量表 --compare 那一趟的落檔裡有沒有回應原文 / 四個計算欄
        cp = os.path.join(TOOLS_OUT, '_c879_cells.json')
        if os.path.exists(cp):
            os.remove(cp)
        r3 = run_tool(srv, 'cell_compare.py', ['--compare'])
        cells = jload(cp)
        s = json.dumps(cells, ensure_ascii=False) if cells else ''
        out['--compare'] = {'run': r3, '落檔在': cells is not None, '落檔 bytes': len(s.encode('utf-8')),
                            '落檔鍵': list(cells.keys()) if cells else None,
                            'N/S/D': [cells.get('N'), cells.get('S'), cells.get('D')] if cells else None,
                            '四個計算欄在落檔裡出現次數': {f: s.count(f) for f in ('normal_time_calc', 'standard_time_calc', 'theory_operators', 'production_target')}}
        # 同一條路(GET /api/model/<id>/ie)的回應原文:四個計算欄哪幾個還在
        ed = Client(srv, 'editor')
        st, d = ed.call('GET', '/api/model/%d/ie?segment=cutting&eolr=120&stage_id=%d' % (nm[0], nm[1]))
        row0 = None
        for z in (d.get('zones') or []):
            if z.get('rows'):
                row0 = z['rows'][0]
                break
        out['GET ie 回應'] = {'http': st, 'ok': d.get('ok'),
                             '第一列帶的四個計算欄': {f: (f in row0) if row0 else None for f in ('normal_time_calc', 'standard_time_calc', 'theory_operators', 'production_target')}}
        # 36-11-7 ①【前】:C-1013 第一刀之前的 seed(新樣本名,本趟自取)
        k1 = 'B13-PRE1013-%04d' % random.randint(0, 9999)
        out['36-11-7 前(第一刀之前)'] = dict(seed_with_ops(k1, 'B13 pre1013', 'cell_compare_pre1013.py'), model_key=k1)
        k2 = 'B13-PREPOST-%04d' % random.randint(0, 9999)
        if os.path.exists(os.path.join(TOOLS_OUT, '_c879_seed.json')):
            os.remove(os.path.join(TOOLS_OUT, '_c879_seed.json'))
        rq = run_tool(srv, 'cell_compare_prepost.py', ['--seed'], {'DC_SAMPLE_MODEL_KEY': k2, 'DC_SAMPLE_STAGE_NAME': 'B13 prepost'})
        out['36-11-7 第二刀之前的放行條件'] = {'model_key': k2, 'run': rq,'seed落檔在': os.path.exists(os.path.join(TOOLS_OUT, '_c879_seed.json'))}
        # 34-2 ②:直接對庫寫一列 post_op_id = NULL ⇒ 要被擋;對照組:0 寫得進去(寫完刪掉)
        rid = one(db, 'SELECT id FROM model_ie_process WHERE stage_id=? ORDER BY id LIMIT 1', std[1])
        c = sqlite3.connect(db)
        try:
            try:
                c.execute("INSERT INTO model_ie_post_actual(row_id,post_op_id,legacy_key,eolr,act) VALUES(?,NULL,'b13_null',120,1.0)", (rid,))
                c.commit()
                null_res = 'INSERT 成功(沒擋)'
            except sqlite3.IntegrityError as e:
                null_res = 'IntegrityError: %s' % e
            try:
                cur = c.execute("INSERT INTO model_ie_post_actual(row_id,post_op_id,legacy_key,eolr,act) VALUES(?,0,'b13_zero',120,1.0)", (rid,))
                zid = cur.lastrowid
                c.commit()
                zero_res = 'INSERT 成功 id=%s' % zid
                c.execute('DELETE FROM model_ie_post_actual WHERE id=?', (zid,))
                c.commit()
            except sqlite3.IntegrityError as e:
                zero_res = 'IntegrityError: %s' % e
        finally:
            c.close()
        out['34-2 ② NULL 寫入'] = null_res
        out['34-2 ② 對照組 0 寫入'] = zero_res
        out['34-2 ③ model_post_op'] = {'min_id': one(db, 'SELECT MIN(id) FROM model_post_op'), 'n': one(db, 'SELECT COUNT(*) FROM model_post_op'),
                                       'DDL 有 AUTOINCREMENT': 'AUTOINCREMENT' in (one(db, "SELECT sql FROM sqlite_master WHERE name='model_post_op'") or '').upper(),
                                       'post_actual 非 0 的 post_op_id 最小值': one(db, 'SELECT MIN(post_op_id) FROM model_ie_post_actual WHERE post_op_id<>0')}
        out['34-2 ④ 沙盒庫 schema_migrations M046'] = [list(r.values()) for r in q(db, "SELECT * FROM schema_migrations WHERE id='M046'")]
        out['DDL model_ie_row_actual 鍵欄可空性'] = [(r['name'], r['notnull']) for r in q(db, 'PRAGMA table_info(model_ie_row_actual)') if r['name'] in ('row_id', 'eolr')]
        # 36-10-2 ②:那 18 格 = C879-STD seq 2 那一列、Excel 實際人數空白的分區
        body = jload(os.path.join(TOOLS_OUT, '_c879_body.json'))
        if body is None:
            run_tool(srv, 'cell_compare.py', ['--body'])
            body = jload(os.path.join(TOOLS_OUT, '_c879_body.json'))
        tgt = []
        for z in body['zones']:
            for row in z['rows']:
                if int(row['seq']) == 2 and 'actual_operators' in [cd['key'] for cd in z['cols']] and row['cells'].get('actual_operators') is None:
                    tgt.append((z['seg'], z['zone']))
        nul = non = miss = 0
        for sg, zn in tgt:
            r = q(db, 'SELECT p.actual_operators AS a FROM model_ie_process p WHERE p.stage_id=? AND p.segment=? AND p.zone=? AND p.seq=2', std[1], sg, zn)
            if not r:
                miss += 1
            elif r[0]['a'] is None:
                nul += 1
            else:
                non += 1
        ra = one(db, 'SELECT COUNT(*) FROM model_ie_row_actual ra JOIN model_ie_process p ON p.id=ra.row_id WHERE p.stage_id=? AND p.seq=2 AND ra.actual_operators IS NOT NULL', std[1])
        out['36-10-2 ② 那 18 格'] = {'格數(Excel seq2 實際人數空白)': len(tgt), 'NULL': nul, '非 NULL': non, '撈不到': miss,
                                    'model_ie_row_actual seq2 非 NULL': ra}
        # 把 s7ed 分派到兩顆樣本(_c894 / _c901 用 s7ed 登入)
        mgr = Client(srv, 'manager')
        s7 = one(db, 'SELECT id FROM sys_users WHERE username=?', 's7ed')
        out['分派 s7ed'] = [mgr.call('POST', '/api/model/%d/assign' % m, {'user_id': s7})[0] for m in (std[0], nm[0])]
        out['收尾'] = counts(db, std[1])
    finally:
        srv.stop()
    out['5140 sha 收尾'] = live_sha()
    json.dump({'seed_db': srv.db, 'std': std, 'nm': nm, 'root': root}, io.open(STATE, 'w', encoding='utf-8'))
    save('b13_seed.json', out)
    return 0


def state():
    return json.load(io.open(STATE, encoding='utf-8'))


# ══ 段 2 · ui33(33-3 的量表 `_c894_repro.py` 原樣跑,沙盒站真瀏覽器)═════════════
def seg_ui33():
    seg_banner(2, 5, 'ui33')
    stt = state()
    out = {'5140 sha 開場': live_sha()}
    mk_tools()
    srv = Srv(stt['root'], 5982, 'ui33', src=stt['seed_db'])
    try:
        sp = os.path.join(TOOLS_OUT, 'C894_out.json')
        if os.path.exists(sp):
            os.remove(sp)
        lay0 = one(srv.db, "SELECT layers_per_cut FROM model_ie_process WHERE stage_id=? AND zone='裁斷機' AND seq=1", stt['std'][1])
        r = run_tool(srv, '_c894_repro.py', [], {'B13_MID': str(stt['std'][0]), 'B13_SID': str(stt['std'][1])})
        out['_c894_repro'] = {'rc': r['rc'], 'sec': r['sec'], 'tail': r['tail'][-1500:]}
        out['落檔'] = jload(sp)
        out['庫 layers_per_cut 跑之前'] = lay0
        out['庫 layers_per_cut 跑之後'] = one(srv.db, "SELECT layers_per_cut FROM model_ie_process WHERE stage_id=? AND zone='裁斷機' AND seq=1", stt['std'][1])
    finally:
        srv.stop()
    out['5140 sha 收尾'] = live_sha()
    save('b13_ui33.json', out)
    return 0


# ══ 段 3 · ui36(畫面那一份:`_c901_screen.py` 原樣跑 + 36-3 ③ 顯示層 + 36-11-1 ① 合併群真畫面)══
JS_GROUP = r"""(a)=>{
  const out={rows:{}, ghc:[]};
  document.querySelectorAll('tr[data-zone="'+a.zone.replace(/"/g,'\\"')+'"][data-seq]').forEach(tr=>{
    if(tr.getAttribute('data-newrow')) return;
    const s=tr.getAttribute('data-seq');
    const o=out.rows[s]||{ac:0, ghc:0, gcell:0, tr:0};
    o.tr+=1; o.ac+=tr.querySelectorAll('input.ac').length;
    o.ghc+=tr.querySelectorAll('td[data-group-cell] input.ghc').length;
    o.gcell+=tr.querySelectorAll('td[data-group-cell]').length;
    out.rows[s]=o;
  });
  document.querySelectorAll('input.ghc').forEach(e=>out.ghc.push({gid:e.getAttribute('data-ghc'), cls:e.className}));
  out.auto=document.querySelectorAll('[data-auto="1"]').length;
  return out;
}"""


def login_pg(br, srv, role):
    ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
    pg = ctx.new_page()
    pg.goto(srv.base + '/login')
    st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                     [USERS[role][0], PW])
    assert st == 200, (role, st)
    return ctx, pg


def seg_ui36():
    seg_banner(3, 5, 'ui36')
    stt = state()
    out = {'5140 sha 開場': live_sha()}
    mk_tools()
    srv = Srv(stt['root'], 5983, 'ui36', src=stt['seed_db'])
    try:
        db = srv.db
        # (a) 畫面量表原樣跑(預設樣本 = NOMERGE;36-13 三道斷言用 C879-STD 當基準)
        op = os.path.join(TOOLS_OUT, 'C901_out.json')
        if os.path.exists(op):
            os.remove(op)
        r = run_tool(srv, '_c901_screen.py', [])
        res = jload(op)
        s = json.dumps(res, ensure_ascii=False) if res else ''
        out['_c901_screen'] = {'rc': r['rc'], 'sec': r['sec'], 'tail': r['tail'][-1800:]}
        if res:
            out['_c901 合計'] = res.get('合計')
            out['_c901 對照組'] = [{'seg': p['seg'], '中': p['對照組']['中'], 'why': p['對照組']['why']} for p in res['pages']]
            out['_c901 乙趟觸發 / 活性'] = [{'seg': p['seg'], '觸發': p['乙趟怎麼觸發的'], '活性': p['乙趟活性證明'].get('實得')} for p in res['pages']]
            out['_c901 落檔字樣'] = {w: s.count(w) for w in ('selector', '選擇器', 'data-full', 'oninput', 'querySelector')}
            out['_c901 落檔逐格留兩層字面的格數'] = sum(1 for p in res['pages'] if p.get('乙趟活性證明', {}).get('實得', {}).get('full') is not None)
            out['_c901 落檔 diff/unseen 長度'] = [{'seg': p['seg'], '甲diff': len(p['甲']['diff']), '甲unseen': len(p['甲']['unseen']), '甲N': p['甲']['N']} for p in res['pages']]
        # (b) 36-3 ③:同一支比對器、同一頁 DOM,把衍生格的完整精度那一層換成顯示那一層再比一次
        sys.path.insert(0, TOOLS)
        os.environ.update(tool_env(srv))
        import importlib
        M = importlib.import_module('_c901_screen')
        import cell_compare as CC
        body, _ = M.build_body()
        SRC, DER, PP = M.class_maps()
        PG = CC.post_group_key()
        from playwright.sync_api import sync_playwright
        nm = stt['nm']
        disp = []
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = login_pg(br, srv, 's7ed')
            for seg, pgi in body['pages'].items():
                pg.goto(srv.base + '/ie-edit?model_id=%d&segment=%s&eolr=%s&stage_id=%d' % (nm[0], seg, pgi['eolr'], nm[1]), wait_until='domcontentloaded')
                try:
                    pg.wait_for_selector('tr[data-zone][data-seq]', timeout=25000)
                except Exception:
                    pass
                pg.wait_for_timeout(1500)
                api = pg.evaluate("async (u) => await (await fetch(u)).json()", '/api/model/%d/ie?segment=%s&eolr=%s&stage_id=%d' % (nm[0], seg, pgi['eolr'], nm[1]))
                coldec = {z['zone']: (z.get('col_dec') or {}) for z in (api.get('zones') or [])}
                dom, _t = M.scan(pg)
                sub = {'zones': [z for z in body['zones'] if z['seg'] == seg], 'pages': body['pages']}
                a = M.compare(sub, dom, coldec, SRC, DER, PP, PG)
                dom_d = json.loads(json.dumps({'%s\x00%s' % k: v for k, v in dom.items()}))
                dom_d = {tuple(k.split('\x00')): v for k, v in dom_d.items()}
                nder = 0
                for tr in dom_d.values():
                    for el in tr['cells'].values():
                        if el.get('full') is not None:
                            el['full'] = el['value']
                            nder += 1
                b = M.compare(sub, dom_d, coldec, SRC, DER, PP, PG)
                dcol = {}
                for x in b['diff']:
                    if x['nature'] == '公式':
                        dcol.setdefault(x['col'], 0)
                        dcol[x['col']] += 1
                ncol = {}
                for z in sub['zones']:
                    for cd in z['cols']:
                        if cd['nature'] == '公式':
                            ncol[cd['name']] = ncol.get(cd['name'], 0) + len(z['rows'])
                ex = next((x for x in b['diff'] if x['nature'] == '公式'), None)
                disp.append({'seg': seg, '完整精度那一層 公式欄 D': a['逐欄性']['公式']['D'], '完整精度那一層 公式欄 N': a['逐欄性']['公式']['N'],
                             '顯示那一層 公式欄 D': b['逐欄性']['公式']['D'], '衍生格換層的格數': nder,
                             '顯示層 逐欄 D / 該欄母體格': {k: [dcol.get(k, 0), v] for k, v in ncol.items()},
                             '一格例子(顯示 / Excel)': ([ex['shown'], ex['excel']] if ex else None),
                             'data-auto="1" 節點數': pg.evaluate("()=>document.querySelectorAll('[data-auto=\"1\"]').length")})
            out['36-3 ③ 顯示層比一次'] = disp
            ctx.close()
            # (c) 36-11-1 ①:真畫面上合併群那幾格(庫複本裡的真群;只記 id 與數字)
            gs = q(db, """SELECT g.id, g.model_id, g.stage_id, g.segment, g.zone, g.seqs, g.eolr FROM model_ie_process_group g
                          JOIN model_ie_stage s ON s.id=g.stage_id WHERE g.segment='cutting' AND g.zone='裁斷機' ORDER BY g.id LIMIT 40""")
            pick = None
            for g in gs:
                seqs = json.loads(g['seqs'])
                if isinstance(seqs, list) and len(seqs) >= 2:
                    pick = g
                    break
            g36 = {'候選群數(裁斷機)': len(gs)}
            if pick:
                ctx, pg = login_pg(br, srv, 'manager')
                pg.goto(srv.base + '/ie-edit?model_id=%d&segment=cutting&eolr=%s&stage_id=%d' % (pick['model_id'], pick['eolr'] or 120, pick['stage_id']), wait_until='domcontentloaded')
                try:
                    pg.wait_for_selector('tr[data-zone][data-seq]', timeout=25000)
                except Exception:
                    pass
                pg.wait_for_timeout(1500)
                cur = pg.evaluate("()=>{const s=document.getElementById('stage-sel'); return s? s.value : null;}")
                gr = pg.evaluate(JS_GROUP, {'zone': '裁斷機'})
                seqs = [str(x) for x in json.loads(pick['seqs'])]
                g36.update({'群 id': pick['id'], 'model_id': pick['model_id'], 'stage_id': pick['stage_id'], '畫面 stage-sel': cur, 'eolr': pick['eolr'],
                            '群內 seq': seqs, '逐道(群內)': {s_: gr['rows'].get(s_) for s_ in seqs},
                            '群首那一格 class': [x['cls'] for x in gr['ghc'] if str(x['gid']) == str(pick['id'])],
                            '群外道數': len([s_ for s_ in gr['rows'] if s_ not in seqs]),
                            '群外各道 input.ac 合計': sum(v['ac'] for s_, v in gr['rows'].items() if s_ not in seqs)})
                ctx.close()
            out['36-11-1 ① 真畫面'] = g36
            br.close()
    finally:
        srv.stop()
    out['5140 sha 收尾'] = live_sha()
    save('b13_ui36.json', out)
    return 0


# ══ 段 4 · api36(36-12-2 等式在現庫複本上真的算 + 36-12-5 母體機械枚舉 + 條三當場叫)══
def seg_api36():
    seg_banner(4, 5, 'api36')
    stt = state()
    out = {'5140 sha 開場': live_sha()}
    mk_tools()
    srv = Srv(stt['root'], 5984, 'api36', src=stt['seed_db'])
    try:
        db = srv.db
        sys.path.insert(0, TOOLS)
        os.environ.update(tool_env(srv))
        import importlib
        M = importlib.import_module('_c1014_qunceng_heji')
        ts, gids = M.mudi()
        spec = M.spec_biao()
        M.chk('M1', '36-12-5 條三:規格那張表 == 工具現數', set(gids) == spec,
              {'工具現數 群數': len(gids), '規格那張表': sorted(spec)})
        out['36-12-5'] = {'工具現數 群數(全庫機械枚舉)': len(gids), '直接 COUNT(*)': one(db, 'SELECT COUNT(*) FROM model_ie_process_group'),
                          '顆數': len(ts), '規格那張表': sorted(spec), 'M1 判': M.RES['判準'][-1]['過'] if M.RES.get('判準') else None,
                          'NG': list(getattr(M, 'NG', []))}
        mgr = Client(srv, 'manager')
        seen, hit = [], None
        for t in ts[:400]:
            g = q(db, 'SELECT eolr FROM model_ie_process_group WHERE id=?', t['群'][0])[0]
            e = g['eolr'] or 120
            st, d = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s&stage_id=%d' % (t['model_id'], e, t['segment'], t['stage_id']))
            z = [x for x in (d.get('zones') or []) if x.get('zone') == t['zone']]
            if st != 200 or not z:
                continue
            z = z[0]
            try:
                r0 = M.recompute(z)
            except M.Bad as ex:
                seen.append({'tag': M.tag_of(t), 'Bad': str(ex)[:80]})
                continue
            grouped = set()
            for gg in z['groups']:
                grouped |= set(int(x) for x in gg['seqs'])
            nullth = [r for r in z['rows'] if int(r['seq']) not in grouped and r.get('actual_operators') is None and r.get('theory_operators')]
            z0 = json.loads(json.dumps(z))
            for r in z0['rows']:
                if r.get('actual_operators') is None:
                    r['theory_operators'] = 0          # ★取成 0(反面那一格)
            r1 = M.recompute(z0)
            rec = {'tag': M.tag_of(t), 'model_id': t['model_id'], 'stage_id': t['stage_id'], 'eolr': e,
                   '乙 後端': r0['乙 後端 zone_actual'], '丙 量表(NULL 取理論人數)': r0['丙 量表重算'], '丙0(NULL 取 0)': r1['丙 量表重算'],
                   '重複計': r0['★重複計(群內各道也加)'], 'Σ未入群 ac_eff': r0['Σ未入群 ac_eff'], 'Σheadcount': r0['Σheadcount'],
                   '群外 NULL 而理論人數有值的道數': len(nullth), 'zone_actual_missing': z.get('zone_actual_missing')}
            seen.append(rec)
            if nullth and hit is None:
                hit = dict(rec, 逐道=[{'seq': x['seq'], 'ac_eff': x['ac_eff'], 'actual': x['actual_operators'], 'theory': x['theory_operators'], '在群裡': x['在群裡']} for x in r0['逐列']])
            if hit and len([x for x in seen if 'Bad' not in x]) >= 20:
                break
        ok = [x for x in seen if 'Bad' not in x]
        tol = 1e-9

        def eq(a, b):
            return abs(a - b) <= tol * max(1.0, abs(a), abs(b))
        out['36-12-2 逐顆'] = {'看過顆數': len(seen), 'Bad 顆數': len(seen) - len(ok), '算得出來顆數': len(ok),
                              '乙 == 丙(NULL 取理論人數)': sum(1 for x in ok if eq(x['乙 後端'], x['丙 量表(NULL 取理論人數)'])),
                              '乙 == 丙0(NULL 取 0)': sum(1 for x in ok if eq(x['乙 後端'], x['丙0(NULL 取 0)'])),
                              '重複計 != 乙': sum(1 for x in ok if not eq(x['乙 後端'], x['重複計'])),
                              '有群外 NULL 道的顆數': sum(1 for x in ok if x['群外 NULL 而理論人數有值的道數'] > 0),
                              '有群外 NULL 道而 乙 == 丙': sum(1 for x in ok if x['群外 NULL 而理論人數有值的道數'] > 0 and eq(x['乙 後端'], x['丙 量表(NULL 取理論人數)'])),
                              '有群外 NULL 道而 乙 == 丙0': sum(1 for x in ok if x['群外 NULL 而理論人數有值的道數'] > 0 and eq(x['乙 後端'], x['丙0(NULL 取 0)']))}
        out['36-12-2 一顆例子(有群外 NULL 道)'] = hit
        out['36-12-2 逐顆明細'] = seen
        # ③ 沒有群的 Model ⇒ recompute 必須丟例外(拿 NOMERGE 那一顆的真回應)
        nm = stt['nm']
        st, d = mgr.call('GET', '/api/model/%d/ie?eolr=120&segment=cutting&stage_id=%d' % (nm[0], nm[1]))
        z = [x for x in (d.get('zones') or []) if x.get('zone') == '裁斷機'][0]
        try:
            M.recompute(z)
            out['36-12-2 ③ 沒有群'] = '沒丟例外'
        except M.Bad as ex:
            out['36-12-2 ③ 沒有群'] = 'Bad: %s' % ex
        out['36-12-2 ③ 那一顆 groups 長度'] = len(z.get('groups') or [])
    finally:
        srv.stop()
    out['5140 sha 收尾'] = live_sha()
    save('b13_api36.json', out)
    return 0


# ══ 段 5 · pure(純函式餵對照組:36-4 / 36-11-1 ② / 36-10-2 ③ / 33-x 不用)══════════
def seg_pure():
    seg_banner(5, 5, 'pure')
    stt = state()
    out = {}
    mk_tools()
    env = dict(B13_DB=stt['seed_db'], B13_OUT=TOOLS_OUT, B13_BASE='http://127.0.0.1:1', B13_PW='x', B13_C969=C969_NOW)
    os.environ.update(env)
    sys.path.insert(0, TOOLS)
    import importlib
    M = importlib.import_module('_c901_screen')
    sv, xv, same = M.scr_val, M.xl_val, M.same
    out['36-4 ① 破折號'] = {'「—」對 null': same(xv('—'), sv(None)), '「—」對 0': same(xv('—'), sv('0'))}
    out['36-4 ① 空格'] = {'空格 對 null': same(xv(''), sv('')), '空格 對 0': same(xv(''), sv('0')), '畫面空格 對 Excel 0': same(xv(0), sv(''))}
    a = 0.1 + 0.2
    out['36-4 ② 相對誤差'] = {'只差末位 0.1+0.2 對 0.3': same(xv(0.3), sv(repr(a))), '差在第三位 1.23 對 1.24': same(xv(1.23), sv('1.24')),
                             '差 1e-6': same(xv(1.0), sv('1.000001'))}
    # 36-4 ③ / 36-11-1 ② / 36-10-2 ③:造一份最小母體(一個分區、一列、三欄)餵 compare()
    body = {'zones': [{'seg': 'cutting', 'zone': 'B13區', 'rows': [{'seq': 1, 'cells': {'standard_time': 6.6000000000000005, 'actual_operators': None, 'theory_operators': 0.22}}],
                       'cols': [{'name': '標準時間', 'key': 'standard_time', 'nature': '公式', 'formula': '=x'},
                                {'name': '實際人數', 'key': 'actual_operators', 'nature': '手填', 'formula': None},
                                {'name': '理論人數', 'key': 'theory_operators', 'nature': '公式', 'formula': '=y'}]}],
            'pages': {}}
    SRC, DER, PP = M.class_maps()
    import cell_compare as CC
    PG = CC.post_group_key()

    def dom(st_val, st_full, ac=None, th='0.22', drop_ac=False):
        cells = {DER.get('standard_time', 'd-standard_time'): {'value': st_val, 'full': st_full, 'tag': 'INPUT', 'auto': None, 'ro': True},
                 DER.get('theory_operators', 'd-theory_operators'): {'value': th, 'full': th, 'tag': 'INPUT', 'auto': None, 'ro': True}}
        if not drop_ac:
            cells[SRC.get('actual_operators', 's-actual_operators')] = ac or {'value': '', 'full': None, 'tag': 'INPUT', 'auto': None, 'ro': False}
        return {('B13區', '1'): {'zone': 'B13區', 'seq': '1', 'seqtext': '1', 'cells': cells}}
    coldec = {'B13區': {'standard_time': 1}}
    r_ok = M.compare(body, dom('6.6', '6.6000000000000005'), coldec, SRC, DER, PP, PG)
    r_disp = M.compare(body, dom('6.7', '6.6000000000000005'), coldec, SRC, DER, PP, PG)
    out['36-4 ③ 顯示不一致不併進 D'] = {'對照(顯示對)': {'D': r_ok['D'], '顯示不一致': len(r_ok['顯示不一致'])},
                                     '顯示錯而值對': {'D': r_disp['D'], '顯示不一致': len(r_disp['顯示不一致'])}}
    r_un = M.compare(body, dom('6.6', '6.6000000000000005', drop_ac=True), coldec, SRC, DER, PP, PG)
    out['36-11-1 ② 選擇器命中 0'] = {'量不到': r_un['量不到'], 'S': r_un['S'], 'D': r_un['D'], 'N': r_un['N'],
                                    'S+D+量不到': r_un['S'] + r_un['D'] + r_un['量不到'], 'unseen why': [u.get('why') for u in r_un['unseen']]}
    bad_auto = {'value': '1.72', 'full': None, 'tag': 'INPUT', 'auto': '1', 'ro': False}
    good_auto = {'value': '0.22', 'full': None, 'tag': 'INPUT', 'auto': '1', 'ro': False}
    r_b = M.compare(body, dom('6.6', '6.6000000000000005', ac=bad_auto), coldec, SRC, DER, PP, PG)
    r_g = M.compare(body, dom('6.6', '6.6000000000000005', ac=good_auto), coldec, SRC, DER, PP, PG)
    out['36-10-2 ③ 造一格算錯的自動值'] = {'算錯(1.72 vs 理論 0.22)': {'D': r_b['D'], '條二排除': r_b['條二排除格數'], '條三盲區': r_b['條三盲區格數']},
                                         '對照(0.22 = 理論)': {'D': r_g['D'], '條二排除': r_g['條二排除格數'], '條三盲區': r_g['條三盲區格數']}}
    tot = {'甲': {'N': 3, 'D': 0, '量不到': 0}, '乙': {'N': 3, 'D': 0, '量不到': 0}}
    out['36-10-2 ③ verdict() 對盲區那一格'] = M.verdict(tot, 3, [])
    save('b13_pure.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'seed': seg_seed, 'ui33': seg_ui33, 'ui36': seg_ui36, 'api36': seg_api36, 'pure': seg_pure}[sys.argv[1]]())
