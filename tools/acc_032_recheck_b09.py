# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 9 批 15 條(第 121~135 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第09批_清單.json(tools/recheck_326_list.py --batch 9)。
結果:第09批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條:10_SPEC 20-4 / 20-5 / 第二十一部(20-7 那 8 條 route)/ 21-1-a / 21-1-b / 21-3 / 21-4 / 22-1 / 22-3 / 22-4-a / 22-5 / 23-1 / 23-2 / 23-4 / 23-5。
這批不開瀏覽器:都是函式 / route 回什麼與碼上那幾行,在沙盒樹複本 + 庫複本上用子行程量(flask test_client 打 HTTP 那一層)。
沙盒樹(git archive,9_待刪\\032_recheck\\b09_tree_<sha>):
  HEAD = 現在的產品碼(判定以它為準,判法第 5 條);
  5d6fadb = 第二十 / 二十一部落款那一刻(C-827 / C-828 量的那一顆);fc74882 = C-829 改後;eba42de = C-830 改後
  —— 那三顆只用來重現條文自己點名的 A/B(22-4-a / 22-5)與【那一刻】的口徑(22-3 ①),並在 got 裡當對照。
庫:5140 station.db 以 sqlite backup API 讀成複本(真庫只唯讀);備份目錄 / 共享 / TEMP 一律指到沙盒。

用法:python tools/acc_032_recheck_b09.py [--seg N ...] [--redo] [--dry]
"""
import argparse
import ast
import datetime
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b04 as B4            # noqa: E402  只借 rd / sec / DC 路徑
import acc_032_recheck_b05_http as HT      # noqa: E402  只借 routes

DC = B4.DC
OUT = B4.OUT
BOX = B4.BOX
LIVE = B4.LIVE
TOOLS = os.path.join(DC, '3_過程', '工具')
LIST = os.path.join(OUT, '第09批_清單.json')
RES = os.path.join(OUT, '第09批_結果.jsonl')
GAP = os.path.join(DC, '3_過程', '07_GAP.md')
XLSX = os.path.join(DC, '1_規格', 'IE規格書_Jim版.xlsx')
NOX = os.path.join(BOX, 'b09_不存在的規格檔.xlsx')
P, F, X = '過', '不合', '跑不了'
rd = B4.rd
WHY_MOMENT = '判準指向的那一刻查不到'
WHY_THING = '判準指向的東西查不到'
WHY_129 = '要碰 129(不碰 129,Jim 的規定)'
T0, T1, T2 = '5d6fadb', 'fc74882', 'eba42de'
FAKE3 = ['ZZ假分區甲', 'ZZ假分區乙', 'ZZ假分區丙']
OLD4 = [('stitching', '主流'), ('stitching', '支流'), ('assembly', '成型主區'), ('assembly', '成型')]


def git(*a, raw=False):
    r = subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True)
    if raw:
        return r.returncode, r.stdout
    return r.returncode, r.stdout.decode('utf-8', 'replace')


def head():
    return git('rev-parse', '--short', 'HEAD')[1].strip()


def ok(c):
    return P if c else F


def flat(s):
    return re.sub(r'\*\*|★', '', s)


def spec():
    return rd(B4.SPEC).replace('\r\n', '\n')


def sec(code):
    return B4.sec(code) or ''


def gap():
    return rd(GAP).replace('\r\n', '\n')


def changelogs():
    """08_CHANGE_LOG 現行 + 封存(3_過程\\封存\\08_CHANGE_LOG*.md)。"""
    import glob
    out = {'3_過程\\08_CHANGE_LOG.md': rd(os.path.join(DC, '3_過程', '08_CHANGE_LOG.md'))}
    for p in glob.glob(os.path.join(DC, '3_過程', '封存', '08_CHANGE_LOG*.md')):
        out['3_過程\\封存\\' + os.path.basename(p)] = rd(p)
    return out


def stitch_model():
    """有針車段列最多的那一顆 Model(5140 現庫唯讀):(model_id, 那幾列的 eolr)。"""
    c = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    r = c.execute("SELECT model_id, eolr, COUNT(*) n FROM model_ie_process WHERE segment='stitching' GROUP BY model_id, eolr ORDER BY n DESC LIMIT 1").fetchone()
    c.close()
    return r


def show(sha, rel):
    rc, b = git('show', '%s:%s' % (sha, rel), raw=True)
    if rc != 0 or not b:
        raise RuntimeError('git show %s:%s 取不到(rc=%s)' % (sha, rel, rc))
    return b.decode('utf-8', 'replace').replace('\r\n', '\n')


def prod(rel):
    return rd(os.path.join(ROOT, rel)).replace('\r\n', '\n')


def rmtree_force(p):
    """刪沙盒樹複本(只刪 9_待刪 底下的);唯讀檔先清屬性再刪。"""
    import stat
    assert os.path.abspath(p).startswith(os.path.abspath(BOX)), p

    def _on(fn, path, exc):
        os.chmod(path, stat.S_IWRITE)
        fn(path)
    shutil.rmtree(p, onerror=_on)


def tree(sha):
    """git archive 那一顆的樹複本(只建一次;HEAD 那一顆以 HEAD 短 sha 命名)。"""
    t = os.path.join(BOX, 'b09_tree_' + sha)
    mark = os.path.join(t, '.b09_ok')
    if os.path.exists(mark):
        return t
    if os.path.isdir(t):
        rmtree_force(t)
    os.makedirs(t)
    tar = t + '.tar'
    rc, _ = git('archive', '--format=tar', '-o', tar, sha)
    if rc != 0:
        raise RuntimeError('git archive %s 失敗' % sha)
    with tarfile.open(tar) as tf:
        tf.extractall(t)
    os.remove(tar)
    io.open(mark, 'w').write(sha)
    return t


def func_span(src, name):
    """(def 行號 1 起, 結束行號, 函式全文);以 AST 切。"""
    tr = ast.parse(src)
    for n in ast.walk(tr):
        if isinstance(n, ast.FunctionDef) and n.name == name and n.col_offset == 0:
            L = src.split('\n')
            return n.lineno, n.end_lineno, '\n'.join(L[n.lineno - 1:n.end_lineno]), n
    return None, None, '', None


def mask(src):
    """遮掉註解與字串(C-828 21-7 / C-829 那一支量法:tokenize,長度逐字元對齊)。"""
    import tokenize
    lines = src.split('\n')
    grid = [list(l) for l in lines]
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type in (tokenize.COMMENT, tokenize.STRING):
            (r1, c1), (r2, c2) = tok.start, tok.end
            for r in range(r1, r2 + 1):
                if r - 1 >= len(grid):
                    break
                row = grid[r - 1]
                a = c1 if r == r1 else 0
                b = c2 if r == r2 else len(row)
                for i in range(a, min(b, len(row))):
                    row[i] = ' '
    return '\n'.join(''.join(r) for r in grid)


def word(name):
    return re.compile(r'(?<![A-Za-z0-9_])' + re.escape(name) + r'(?![A-Za-z0-9_])')


def py_files(t):
    out = []
    for r, ds, fs in os.walk(t):
        ds[:] = [d for d in ds if d not in ('.git', '__pycache__')]
        out += [os.path.join(r, f) for f in fs if f.endswith('.py')]
    return sorted(out)


# ───────────────── 子行程:在某一顆樹上、某一顆庫複本上量 ─────────────────
RUN = r'''
import io, json, os, sys, sqlite3, contextlib
T = sys.argv[1]
sys.path.insert(0, os.path.join(T, 'flask_backend'))
sys.path.insert(0, T)
CFG = json.loads(os.environ['B09_CFG'])
out = {}
def cap(k, fn):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stderr(buf):
            v = fn()
        out[k] = v
    except Exception as e:
        out[k] = 'EXC %s: %s' % (type(e).__name__, str(e)[:400])
    if buf.getvalue():
        out[k + ' ·stderr'] = buf.getvalue()[-1200:]
DBP = os.environ['ATLAS_DB']
c = sqlite3.connect(DBP)
info = c.execute('PRAGMA table_info(ie_process)').fetchall()
cols = [r[1] for r in info]
if CFG.get('clear'):
    c.execute('DELETE FROM ie_process')
for seg, z, n in CFG.get('seed', []):
    for k in range(n):
        row = {'header_id': 900000 + k, 'art': 'B09FAKE', 'segment': seg, 'zone': z, 'stage': 1, 'seq': k + 1,
               'process_name': 'b09假工序%d' % (k + 1), 'actual_operators': 1.0}
        for r in info:
            if r[3] and r[4] is None and not r[5] and r[1] not in row:
                row[r[1]] = 0 if any(t in (r[2] or '').upper() for t in ('INT', 'REAL', 'NUM')) else 'B09'
        row = {k2: v for k2, v in row.items() if k2 in cols}
        c.execute('INSERT INTO ie_process (%s) VALUES (%s)' % (','.join(row), ','.join('?' * len(row))), list(row.values()))
c.commit()
out['ie_process 列數'] = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
out['ie_process 分區'] = [r[0] for r in c.execute('SELECT DISTINCT segment || "/" || zone FROM ie_process ORDER BY 1')]
c.close()
buf0 = io.StringIO()
with contextlib.redirect_stderr(buf0):
    import database as D
out['import ·stderr'] = buf0.getvalue()[-600:]
out['code_dir'] = os.path.dirname(os.path.abspath(D.__file__))
cap('ie_excel_ok', lambda: D.ie_excel_ok())
cap('excel_zone_keys', lambda: [list(x) for x in D.excel_zone_keys()] if hasattr(D, 'excel_zone_keys') else '函式不存在')
def _order():
    x = getattr(D, '_XLS', None)
    eo = getattr(x, 'EXCEL_ZONE_ORDER', {}) or {}
    return {s: list(eo.get(s) or []) for s in ('cutting', 'stitching', 'assembly', 'stf')}
cap('EXCEL_ZONE_ORDER', _order)
for seg, z in CFG.get('gzc', []):
    cap('gzc %s/%s' % (seg, z), (lambda a, b: lambda: D.get_zone_cols(a, b))(seg, z))
for seg, z in CFG.get('screen', []):
    cap('screen %s/%s' % (seg, z), (lambda a, b: lambda: D.screen_cols(a, b))(seg, z))
for seg, z in CFG.get('known', []):
    cap('known %s/%s' % (seg, z), (lambda a, b: lambda: D.known_zone(a, b))(seg, z))
for seg in CFG.get('zws', []):
    def _z(s=seg):
        fn = getattr(D, 'ie_zones_with_source', None)
        if fn is None:
            return '函式不存在'
        zs, src = fn(s)
        return {'source': src, 'zones': list(zs)}
    cap('zws ' + seg, _z)
for seg in CFG.get('zfor', []):
    cap('zfor ' + seg, (lambda s: lambda: list(D.ie_zones_for(s) or []))(seg))
SAMPLE = None
def _sample():
    cc = sqlite3.connect(DBP)
    r = cc.execute("SELECT s.model_id, s.id, (SELECT p.eolr FROM model_ie_process p WHERE p.stage_id=s.id LIMIT 1) FROM model_ie_stage s WHERE EXISTS(SELECT 1 FROM model_ie_process p WHERE p.stage_id=s.id AND p.segment='cutting' AND p.zone='裁斷機') ORDER BY s.id LIMIT 1").fetchone()
    cc.close()
    return list(r) if r else None
if CFG.get('stage_cells'):
    cap('樣本', _sample)
    SAMPLE = out.get('樣本') if isinstance(out.get('樣本'), list) else None
    def _sc():
        cc = sqlite3.connect(DBP)
        cc.row_factory = sqlite3.Row
        try:
            cells = D._stage_cells(cc, SAMPLE[0], SAMPLE[2], SAMPLE[1])
        finally:
            cc.close()
        keys = set()
        zs = set()
        for k, v in cells.items():
            keys |= set(v)
            zs.add(k[0] if isinstance(k, tuple) else str(k))
        return {'欄集': sorted(keys), '分區': sorted(zs), '格數': len(cells)}
    cap('_stage_cells', _sc)
    if CFG.get('nature_keys'):
        def _nat():
            x = getattr(D, '_XLS', None)
            r = {}
            for z in ('裁斷機', 'ATOM'):
                for k in CFG['nature_keys']:
                    try:
                        r['cutting/%s/%s' % (z, k)] = x.excel_col_nature('cutting', z, k)
                    except Exception as e:
                        r['cutting/%s/%s' % (z, k)] = 'EXC %s' % e
            return r
        cap('欄性質', _nat)
def _sheet(mid, eolr, seg):
    r = D.get_model_ie_sheet(mid, eolr, seg)
    if not isinstance(r, dict):
        return repr(r)[:200]
    zs = r.get('zones') or []
    return {'ok': r.get('ok'), 'error': r.get('error'), 'error_key': r.get('error_key'), 'has_zones': 'zones' in r,
            'zones': [z.get('zone') for z in zs], 'rows': sum(len(z.get('rows') or []) for z in zs)}
for mid, eolr, seg in CFG.get('sheet', []):
    cap('sheet %s/%s/%s' % (mid, eolr, seg), (lambda a, b, s: lambda: _sheet(a, b, s))(mid, eolr, seg))
def _http(urls):
    import app as A
    A.app.config['TESTING'] = True
    cc = sqlite3.connect(DBP)
    u = cc.execute("SELECT id, role FROM sys_users WHERE username='b09_admin'").fetchone()
    cc.close()
    cl = A.app.test_client()
    with cl.session_transaction() as ss:
        ss['user_id'] = u[0]
        ss['username'] = 'b09_admin'
        ss['role'] = u[1]
    r = {}
    for url in urls:
        rv = cl.get(url)
        try:
            j = rv.get_json()
        except Exception:
            j = None
        j = j or {}
        zs = j.get('zones')
        r[url] = {'status': rv.status_code, 'keys': sorted(j.keys()) if isinstance(j, dict) else None, 'ok': j.get('ok') if isinstance(j, dict) else None,
                  'error_key': j.get('error_key') if isinstance(j, dict) else None,
                  'zones': ([z.get('zone') if isinstance(z, dict) else z for z in zs] if isinstance(zs, list) else zs),
                  'rows': (sum(len(z.get('rows') or []) for z in zs if isinstance(z, dict)) if isinstance(zs, list) else None)}
    return r
if CFG.get('http'):
    cap('http', lambda: _http(CFG['http']))
if CFG.get('new_row'):
    def _add():
        mid = CFG['new_row']
        cc = sqlite3.connect(DBP)
        cc.row_factory = sqlite3.Row
        src = cc.execute("SELECT * FROM model_ie_process WHERE model_id=? AND segment='stitching' ORDER BY seq DESC LIMIT 1", (mid,)).fetchone()
        d = dict(src)
        d.pop('id', None)
        d['seq'] = (d.get('seq') or 0) + 1
        if 'part_name' in d:
            d['part_name'] = 'B09新表多一列'
        cc.execute('INSERT INTO model_ie_process (%s) VALUES (%s)' % (','.join(d), ','.join('?' * len(d))), list(d.values()))
        cc.commit()
        n = cc.execute("SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND segment='stitching'", (mid,)).fetchone()[0]
        cc.close()
        return {'塞進新表那一列': {k: d.get(k) for k in ('model_id', 'stage_id', 'eolr', 'segment', 'zone', 'seq')}, '新表 stitching 列數': n}
    cap('新表塞一列', _add)
    cap('http 塞後', lambda: _http(CFG['http']))
io.open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, default=str))
'''

MKUSER = r'''
import os, sys, secrets
sys.path.insert(0, os.path.join(sys.argv[1], 'flask_backend'))
import database as db
x = db.create_user('b09_admin', 'b09_admin', 'admin', secrets.token_urlsafe(18))
y = db.create_user('b09_mgr', 'b09_mgr', 'manager', secrets.token_urlsafe(18))
print('USER', x.get('ok') and y.get('ok'), x.get('error'), y.get('error'))
'''


def sandbox_db(name):
    p = os.path.join(BOX, name)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(p + ext):
            os.remove(p + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(p)
    s0.backup(d0)
    d0.close()
    s0.close()
    return p


def run(sha_or_tree, tag, cfg, excel=True, user=False, xpath=None):
    """在樹上跑 RUN。回 (結果 dict, rc, stderr, 庫複本 sha256 前 16)。excel=False ⇒ ATLAS_IE_SPEC_XLSX 指到不存在的檔;xpath ⇒ 指到那一份。"""
    t = sha_or_tree if os.path.isdir(sha_or_tree) else tree(sha_or_tree)
    db = sandbox_db('b09_run_%s.db' % tag)
    import hashlib
    dsha = hashlib.sha256(open(db, 'rb').read()).hexdigest()[:16]
    tmp = os.path.join(BOX, 'b09_tmp_%s' % tag)
    for d in ('bk', 'share'):
        os.makedirs(os.path.join(tmp, d), exist_ok=True)
    env = dict(os.environ, ATLAS_DB=db, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', B09_CFG=json.dumps(cfg, ensure_ascii=False),
               ATLAS_IE_SPEC_XLSX=(xpath or (XLSX if excel else NOX)), ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk'),
               ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share'), TEMP=tmp, TMP=tmp)
    env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    if user:
        mk = subprocess.run([sys.executable, '-c', MKUSER, t], capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=tmp, timeout=300)
        if 'USER True' not in mk.stdout:
            raise RuntimeError('沙盒建帳號失敗 %s %s' % (mk.stdout[-200:], mk.stderr[-300:]))
    rp = os.path.join(BOX, 'b09_run_%s.py' % tag)
    op = os.path.join(BOX, 'b09_run_%s.json' % tag)
    io.open(rp, 'w', encoding='utf-8').write(RUN)
    if os.path.exists(op):
        os.remove(op)
    r = subprocess.run([sys.executable, rp, t, op], capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=tmp, timeout=900)
    res = json.load(io.open(op, encoding='utf-8')) if os.path.exists(op) else None
    if res is None:
        raise RuntimeError('子行程 %s 沒落檔 rc=%s %s' % (tag, r.returncode, r.stderr[-500:]))
    res['_庫複本 sha256'] = dsha
    return res, r.returncode, r.stderr, dsha


def nlen(v):
    return len(v) if isinstance(v, list) else v


def live_sha():
    import hashlib
    return hashlib.sha256(open(LIVE, 'rb').read()).hexdigest()[:16]


# ───────────────── 121 · 20-4 ─────────────────
def seg01():
    subs = []
    s4 = sec('20-4')
    rows = re.findall(r'(?m)^\| (①|②|③) \|', s4)
    subs.append(('① 表上 3 列刀前 = 刀後:那 3 列的【#】欄 ① ② ③ 逐格在', ok(rows == ['①', '②', '③']), '20-4 表上【#】欄實得 %s' % rows))
    # .gitignore 第 108 行 / check-ignore / ls-files 講的是 DC 那一側的版本線(20-2:「DC 這一側那一份…不在版本線上」)
    DCG = os.path.dirname(DC)
    def dgit(*a):
        r = subprocess.run(['git'] + list(a), cwd=DCG, capture_output=True)
        return r.returncode, r.stdout.decode('utf-8', 'replace')
    t1time = git('log', '-1', '--format=%cI', T1)[1].strip()
    cm = dgit('log', '--before=' + t1time, '-1', '--format=%h', '--', '.gitignore')[1].strip()
    g0 = dgit('show', '%s:.gitignore' % cm)[1].replace('\r\n', '\n').split('\n')
    gh = rd(os.path.join(DCG, '.gitignore')).replace('\r\n', '\n').split('\n')
    l0, lh = (g0[107] if len(g0) > 107 else None), (gh[107] if len(gh) > 107 else None)
    still = l0 in gh if l0 is not None else False
    rel_x = 'DC/1_規格/IE規格書_Jim版.xlsx'
    rci = subprocess.run(['git', 'check-ignore', '-v', rel_x], cwd=DCG, capture_output=True)
    rc_ci = rci.returncode
    xl = [x for x in dgit('ls-files', rel_x)[1].split('\n') if x]
    subs.append(('② ① 那一格仍在等 Jim:㈠ .gitignore 第 108 行一個位元都沒動 ㈡ 那一份 xlsx 仍不在版本線上(git ls-files 回 0 列)', ok(l0 == lh and not xl),
                 '(DC 版本線 D:\\smartpn-datacenter)㈠ 那一刻(C-829 之前最後一顆動 .gitignore 的 %s)第 108 行 %r;現在第 108 行 %r ⇒ 逐位元相同 %s;那一條規則現在仍在檔上 %s(第 %s 行);check-ignore rc(先存變數再印)= %s %r;㈡ git ls-files 那一份 %d 列' %
                 (cm, l0, lh, l0 == lh, still, (gh.index(l0) + 1) if still else None, rc_ci, rci.stdout.decode('utf-8', 'replace').strip()[:80], len(xl))))
    rc, lg = git('log', '--format=%h', '%s..%s^' % (T0, T1))
    between = [x for x in lg.split('\n') if x]
    rc, ns = git('show', '--numstat', '--format=', T1)
    chain = ['deploy_129/_deploy_129.py', 'flask_backend/me129_first_update.py', 'build_129_pack.py']
    touched = [ln.split('\t')[2] for ln in ns.split('\n') if ln.count('\t') == 2]
    chain0 = not [c for c in chain if c in touched]
    # 23 個分區有沒有被寫成碼裡的一份定義:現在(HEAD)那一份 Excel 的 23 個 key,在產品 .py 的單一容器常數裡出現幾個
    R, rc2, err2, _ = run(head(), 's01_keys', {}, excel=True)
    keys = R.get('excel_zone_keys') if isinstance(R.get('excel_zone_keys'), list) else []
    names = set(k[1] for k in keys)
    segn = {s: set(k[1] for k in keys if k[0] == s) for s in ('cutting', 'stitching', 'assembly', 'stf')}
    worst = (0, None)
    full = []
    import warnings
    th = tree(head())
    for p in py_files(os.path.join(th, 'flask_backend')):
        rel = os.path.relpath(p, th).replace(os.sep, '/')
        if rel.startswith(('flask_backend/tests/', 'flask_backend/data/')) or '/tests/' in rel:
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                tr = ast.parse(rd(p))
        except Exception:
            continue
        for n in ast.walk(tr):
            if isinstance(n, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
                lits = set(x.value for x in ast.walk(n) if isinstance(x, ast.Constant) and isinstance(x.value, str))
                hit = len(lits & names)
                if hit > worst[0]:
                    worst = (hit, '%s L%d' % (rel, n.lineno))
                for s, zs in segn.items():
                    if zs and zs <= lits:
                        full.append('%s %s L%d' % (s, rel, n.lineno))
    seg_max = {s: len(v) for s, v in segn.items()}
    full_seg = bool(full)
    subs.append(('③ ②③ 那兩格那一刻真的沒做:本節落款那一刀上線鏈三支 0 位元 + 那 23 個分區沒有被寫進碼(碼裡不得出現第二份分區定義)', ok(chain0 and not between and len(names) > 0 and not full_seg),
                 '5d6fadb..fc74882 之間沒有別的產品 commit %s(C-827 那一輪產品碼沒有 commit;下一刀 fc74882 = C-829 只動 %s)⇒ 上線鏈三支 0 位元 %s;'
                 'HEAD 那一份 Excel 的 key %d 個(%d 個不同名);產品碼 flask_backend/*.py(不含 tests / data)單一容器常數最多同時含 %d 個分區名(%s);'
                 '某一段的分區整段寫在同一個容器常數裡的 %s;各段分區數 %s;'
                 '★5d6fadb 那一刻碼裡本來就有 CUTTING_ZONES_SPEC(裁斷 9 區)+ ZONES_FALLBACK(21-2 ② 自己點名),2026-10-12 起移除、改由來源即時導出' %
                 (not between, touched, chain0, len(keys), len(names), worst[0], worst[1], full[:6], seg_max)))
    subs.append(('④ 它自己那一句【本輪連 R-2 / R-3 都沒有動手】:產品碼 0 位元', ok(not between),
                 'C-827 那一輪(5d6fadb 之後、fc74882 之前)產品 commit %d 顆 ⇒ 產品碼 0 位元;R-2 是 C-830(eba42de)動的、R-3 是 C-831(313b295)動的' % len(between)))
    s3 = sec('20-3')
    r4 = 'R-4' in s3 and '【129 上那一份的來源要靠機制' in flat(s3)
    bp = prod('build_129_pack.py')
    dp = prod('deploy_129/_deploy_129.py')
    bt = prod('flask_backend/boot.py')
    carry = 'spec/IE_spec_Jim.xlsx' in bp and "SPEC_REL = 'spec/IE_spec_Jim.xlsx'" in dp and 'ATLAS_IE_SPEC_XLSX' in bt
    subs.append(('⑤ 【①+② 一起才滿足 R-4】:現查 R-4 在不在、而且仍然沒被滿足 ⇒ 1 之 1', ok(r4 and not carry),
                 'R-4 在 20-3 %s;現行上線鏈:build_129_pack.py 把規格檔放進包 spec/IE_spec_Jim.xlsx(L440~450)%s、_deploy_129.py SPEC_REL %s、boot.py 設 ATLAS_IE_SPEC_XLSX %s ⇒ '
                 '「仍然沒被滿足」那一句與現行碼對不上(包裡帶檔 + 安裝目標底下讀得到,不靠人手動放、不靠人設變數);是否真的滿足要在一台乾淨機器上照上線步驟裝完量,本批沒有跑演練' %
                 (r4, 'spec/IE_spec_Jim.xlsx' in bp, "SPEC_REL = 'spec/IE_spec_Jim.xlsx'" in dp, 'ATLAS_IE_SPEC_XLSX' in bt)))
    return subs, ''


# ───────────────── 122 · 20-5 ─────────────────
GZ = [('cutting', 'ATOM'), ('cutting', '裁斷機')]


def three_ab(sha, tag):
    cfg = {'gzc': GZ, 'screen': [('cutting', '裁斷機')], 'stage_cells': True, 'sheet': [], 'nature_keys': ['cut_machine_operators', 'eolr', 'normal_time', 'standard_time']}
    A, rca, ea, da = run(sha, tag + '_on', cfg, excel=True)
    B, rcb, eb, db_ = run(sha, tag + '_off', cfg, excel=False)
    if A.get('樣本'):
        mid, sid, eo = A['樣本']
        cfg2 = dict(cfg, sheet=[(mid, eo or 120, 'cutting')])     # 工序列存 eolr = 0 ⇒ 畫面 / API 一律用 EOLR 120 開(同第 7、8 批)
        A, rca, ea, da = run(sha, tag + '_on', cfg2, excel=True)
        B, rcb, eb, db_ = run(sha, tag + '_off', cfg2, excel=False)
    return A, B, da == db_


def sc_keys(R):
    v = R.get('_stage_cells')
    return v['欄集'] if isinstance(v, dict) else v


def seg02():
    subs = []
    src = prod('flask_backend/database.py')
    s0 = show(T0, 'flask_backend/database.py')
    want = {'get_zone_cols': 2937, 'screen_cols': 3023, '_stage_cells': 4464}
    line1 = 'if ie_excel_ok() and (segment,z0) in _XLS.EXCEL_ZONE_COLS:'
    got = {}
    for fn, ln in want.items():
        a, b, body, _ = func_span(src, fn)
        a0, b0, body0, _ = func_span(s0, fn)
        got[fn] = {'HEAD def 行': a, '5d6fadb def 行': a0, '條文行號': ln}
    gz_h = func_span(src, 'get_zone_cols')[2]
    gz_0 = func_span(s0, 'get_zone_cols')[2]
    lit_h, lit_0 = line1 in gz_h, line1 in gz_0
    sp_h = 'if ie_excel_ok() and (segment, z0) in _XLS.EXCEL_ZONE_COLS:' in gz_h
    lines_ok = all(got[f]['HEAD def 行'] == want[f] for f in want)
    subs.append(('① 三支逐支行號 + 那一行的內容一起查 ⇒ 3 之 3(比內容不只比行號;① 那一行逐字 if ie_excel_ok() and (segment,z0) in _XLS.EXCEL_ZONE_COLS:)', ok(lit_h and all(got[f]["HEAD def 行"] for f in want)),
                 '%s;① 那一行逐字(條文寫法 (segment,z0) 無空格)HEAD %s / 5d6fadb %s;碼上寫法 (segment, z0) 有空格 HEAD %s' % (json.dumps(got, ensure_ascii=False), lit_h, lit_0, sp_h)))
    A, B, same = three_ab(head(), 's02h')
    A0, B0, same0 = three_ab(T0, 's02t0')
    def six(a, b):
        return {'get_zone_cols cutting/ATOM': (nlen(a.get('gzc cutting/ATOM')), nlen(b.get('gzc cutting/ATOM'))),
                'screen_cols cutting/裁斷機': (nlen(a.get('screen cutting/裁斷機')), nlen(b.get('screen cutting/裁斷機'))),
                '_stage_cells': (nlen(sc_keys(a)), nlen(sc_keys(b)) if isinstance(sc_keys(b), list) else str(sc_keys(b))[:80])}
    sx, sx0 = six(A, B), six(A0, B0)
    exp = {'get_zone_cols cutting/ATOM': (10, 15), 'screen_cols cutting/裁斷機': (11, 14), '_stage_cells': (26, 12)}
    bk = sc_keys(B) if isinstance(sc_keys(B), list) else []
    nat = A.get('欄性質') if isinstance(A.get('欄性質'), dict) else {}
    formula_in_b = [k for k in bk if any(v == '公式' for kk, v in nat.items() if kk.endswith('/' + k))]
    subs.append(('② 三組數字逐組重現:cutting/ATOM 10 → 15 · screen_cols 11 → 14 · _stage_cells 26 → 12 ⇒ 六格;B 那 12 欄裡真的含兩個公式欄', ok(sx == exp and len(formula_in_b) == 2),
                 'HEAD(A Excel 在 / B 指到不存在的檔,同一顆庫複本 %s)%s;B 欄集裡性質是公式的 %s;★5d6fadb(落款那一刻的碼)同一把尺 %s(B 的公式欄 %s)' %
                 (same, json.dumps(sx, ensure_ascii=False), formula_in_b, json.dumps(sx0, ensure_ascii=False),
                  [k for k in (sc_keys(B0) if isinstance(sc_keys(B0), list) else []) if any(v == '公式' for kk, v in (A0.get('欄性質') or {}).items() if kk.endswith('/' + k))])))
    cls = changelogs()
    c505w = [n for n, t in cls.items() if re.search(r'C-505(?!\d)', t)]
    c505 = bool(c505w)
    c505_db = bool(re.search(r'C-505(?!\d)', src))
    a10 = A.get('gzc cutting/ATOM') if isinstance(A.get('gzc cutting/ATOM'), list) else []
    b15 = B.get('gzc cutting/ATOM') if isinstance(B.get('gzc cutting/ATOM'), list) else []
    b15_0 = B0.get('gzc cutting/ATOM') if isinstance(B0.get('gzc cutting/ATOM'), list) else []
    subs.append(('③ production_target:㈠ C-505 那一則現查在 ㈡ A 那 10 欄裡沒有它 ㈢ B 那 15 欄裡有它 ⇒ 三件齊', ok((c505 or c505_db) and 'production_target' not in a10 and 'production_target' in b15),
                 '㈠ C-505 在 08_CHANGE_LOG(現行 + 封存)%s / database.py %s;HEAD ㈡ A %d 欄含 production_target %s ㈢ B %r 含 %s;★5d6fadb 的 B %d 欄含 %s' %
                 (c505w, c505_db, len(a10), 'production_target' in a10, B.get('gzc cutting/ATOM') if not b15 else len(b15), 'production_target' in b15, len(b15_0), 'production_target' in b15_0)))
    gs = B.get('sheet %s/%s/cutting' % (A['樣本'][0], A['樣本'][2] or 120)) if A.get('樣本') else None
    subs.append(('④ 對照組:入口那一支 get_model_ie_sheet() B 格真的擋住(err.spec.unreadable)', ok(isinstance(gs, dict) and gs.get('ok') is False and gs.get('error_key') == 'err.spec.unreadable'),
                 'HEAD B 組 get_model_ie_sheet %s' % json.dumps(gs, ensure_ascii=False)[:300]))
    quiet = {}
    for k in ('gzc cutting/ATOM', 'screen cutting/裁斷機', '_stage_cells'):
        v = B.get(k)
        quiet[k] = {'回傳': (str(v)[:120] if not isinstance(v, list) else '%d 欄' % len(v)), 'stderr': bool(B.get(k + ' ·stderr')),
                    '安靜換清單': isinstance(v, (list, dict)) and bool(v)}
    allq = all(q['安靜換清單'] and not q['stderr'] for q in quiet.values())
    subs.append(('⑤ 三件都沒有回任何錯誤、沒有任何提示:三支 × 三處(回傳值 / stderr / 真畫面)⇒ 全 0 才算安靜', ok(allq),
                 'HEAD B 組 %s ⇒ 現行三支在 Excel 讀不到時回 None / 丟 RuntimeError(C-830),不是【安靜換一份清單】;回傳值那一處已經不安靜,真畫面那一處沒量(本批不開瀏覽器;前兩處已判)' % json.dumps(quiet, ensure_ascii=False)))
    return subs, ''


# ───────────────── 123 · 第二十一部(20-7 那 8 條 route)─────────────────
EIGHT = [('/api/ie_model_list', 'api_ie_model_list'), ('/api/model/<int:model_id>/ie', 'api_model_ie_sheet'), ('/api/model/<int:model_id>/ie_row', 'api_model_ie_row'),
         ('/api/model/<int:model_id>/ie_rows', 'api_model_ie_rows_batch'), ('/api/model/<int:model_id>/lock', 'api_model_lock'),
         ('/api/model/<int:model_id>/mp_derived', 'api_model_mp_derived'), ('/api/model/<int:model_id>/review/submit', 'api_model_review_submit'),
         ('/api/ie/review/<int:review_id>/approve', 'ie_review_approve')]


def c827_xls(t):
    r = subprocess.run([sys.executable, os.path.join(TOOLS, '_c827_xls.py'), t], capture_output=True, encoding='utf-8', errors='replace', cwd=TOOLS, timeout=600)
    if r.returncode:
        raise RuntimeError('_c827_xls.py rc=%s %s' % (r.returncode, r.stderr[-300:]))
    return json.loads(r.stdout[r.stdout.index('{'):])


def pairs(j):
    hr = j['hit_routes']
    out = set()
    for fn, v in hr.items():
        paths = v if isinstance(v, list) else [v]
        for p in paths:
            out.add((p if isinstance(p, str) else json.dumps(p, ensure_ascii=False), fn))
    return out


APPROVE_RUN = r'''
import io, json, os, sys, sqlite3
sys.path.insert(0, os.path.join(sys.argv[1], 'flask_backend'))
sys.path.insert(0, sys.argv[1])
import database as D
out = {}
n = {'c': 0}
orig = D._stage_cells
def wrap(*a, **k):
    n['c'] += 1
    return orig(*a, **k)
D._stage_cells = wrap
import app as A
A.app.config['TESTING'] = True
DBP = os.environ['ATLAS_DB']
c = sqlite3.connect(DBP)
c.row_factory = sqlite3.Row
m = c.execute("SELECT s.model_id mid, s.id sid FROM model_ie_stage s WHERE EXISTS(SELECT 1 FROM model_ie_process p WHERE p.stage_id=s.id) ORDER BY s.id LIMIT 1").fetchone()
mgr = c.execute("SELECT id, role FROM sys_users WHERE username='b09_mgr'").fetchone()
c.execute("UPDATE model SET model_key='B09_M'||id WHERE (model_key IS NULL OR model_key='')")
c.commit()
c.close()
out['樣本'] = [m['mid'], m['sid']]
cl = A.app.test_client()
with cl.session_transaction() as ss:
    ss['user_id'] = mgr[0]; ss['username'] = 'b09_mgr'; ss['role'] = mgr[1]
eolr = 120
try:
    sub = D.submit_model_review(m['mid'], 'b09_admin', stage_id=m['sid'], eolr=eolr)
except Exception as e:
    sub = 'EXC %s' % e
out['送審'] = str(sub)[:400]
c = sqlite3.connect(DBP)
rid = c.execute("SELECT id FROM ie_review WHERE status='pending' ORDER BY id DESC LIMIT 1").fetchone()
c.close()
out['review_id'] = rid[0] if rid else None
n['c'] = 0
if rid:
    rv = cl.post('/api/ie/review/%d/approve' % rid[0], json={})
    out['approve'] = {'status': rv.status_code, 'body': (rv.get_data(as_text=True) or '')[:400]}
out['_stage_cells 被叫次數'] = n['c']
io.open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, default=str))
'''


def seg03():
    subs = []
    th = tree(head())
    J, J0 = c827_xls(th), c827_xls(tree(T0))
    ph, p0 = pairs(J), pairs(J0)
    e8 = set(EIGHT)
    subs.append(('① 8 條逐條對,不是對總數:重跑靜態呼叫圖 ⇒ 那 8 個(route + 後端函式名)逐對相同 ⇒ 8 之 8', ok(ph == e8),
                 'C-827 那一支(_c827_xls.py)原樣跑在 HEAD 樹:命中 %d 條,與表上 8 對相同的 %d 對;表上有今天沒有 %s;今天多出來的 %d 對(前 12)%s。★同一支跑在 5d6fadb 樹:%d 條,與表上相同 %d 對、表上有那一刻沒有 %s' %
                 (len(ph), len(ph & e8), sorted(e8 - ph), len(ph - e8), sorted(ph - e8)[:12], len(p0), len(p0 & e8), sorted(e8 - p0))))
    four = (J['routes_n'], J['db_funcs'], J['seed_n'], J['tainted_n'])
    four0 = (J0['routes_n'], J0['db_funcs'], J0['seed_n'], J0['tainted_n'])
    subs.append(('② 母體那四格:app.py 217 條 route · database.py 335 支函式 · 自己引用 _XLS 的 13 支 · 傳遞後 29 支(13 與 29 兩個口徑分開)', ok(four == (217, 335, 13, 29)),
                 'HEAD(route, 函式, 直接引用, 傳遞後)= %s;★5d6fadb 同一支 = %s' % (four, four0)))
    # ③ ㈠ 入口那一支有擋(引 20-5 ④,不重算)㈡ ie_review_approve 真的吃到 _stage_cells(動態量)
    t = th
    db = sandbox_db('b09_run_s03.db')
    tmp = os.path.join(BOX, 'b09_tmp_s03')
    for d in ('bk', 'share'):
        os.makedirs(os.path.join(tmp, d), exist_ok=True)
    env = dict(os.environ, ATLAS_DB=db, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', ATLAS_IE_SPEC_XLSX=XLSX,
               ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk'), ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share'), TEMP=tmp, TMP=tmp)
    mk = subprocess.run([sys.executable, '-c', MKUSER, t], capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=tmp, timeout=300)
    rp, op = os.path.join(BOX, 'b09_run_s03.py'), os.path.join(BOX, 'b09_run_s03.json')
    io.open(rp, 'w', encoding='utf-8').write(APPROVE_RUN)
    if os.path.exists(op):
        os.remove(op)
    r = subprocess.run([sys.executable, rp, t, op], capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=tmp, timeout=900)
    ap = json.load(io.open(op, encoding='utf-8')) if os.path.exists(op) else {'錯': r.stderr[-400:]}
    prev = [json.loads(l) for l in io.open(RES, encoding='utf-8') if l.strip()] if os.path.exists(RES) else []
    s2 = [d for d in prev if d['seg'] == 2 and d['head'] == head()]
    g4 = [s for s in (s2[-1]['subs'] if s2 else []) if s['k'].startswith('④')]
    called = ap.get('_stage_cells 被叫次數', 0)
    approved = isinstance(ap.get('approve'), dict) and ap['approve'].get('status') == 200
    subs.append(('③ 表上兩格分開驗:㈠ api_model_ie_sheet【入口這一支有擋】(引 20-5 ④)㈡ ie_review_approve 真的吃到 _stage_cells()(動態量)',
                 ok(bool(g4) and g4[0]['r'] == P and approved and called > 0),
                 '㈠ 本批第 2 段 ④ = %s;㈡ 沙盒(HEAD 樹 + 庫複本 + 沙盒 admin)送審 → POST /api/ie/review/<id>/approve:%s;那一發裡 _stage_cells 被叫 %s 次(包一層計數)' %
                 (g4[0]['r'] if g4 else '第 2 段還沒跑', json.dumps({k: ap.get(k) for k in ('樣本', '送審', 'review_id', 'approve')}, ensure_ascii=False)[:600], called)))
    # ④ 塞一條動態組出來的呼叫 ⇒ 尺必須量不到
    red = os.path.join(BOX, 'b09_red_s03')
    if os.path.isdir(red):
        rmtree_force(red)
    shutil.copytree(th, red, ignore=shutil.ignore_patterns('.b09_ok'))
    ap_p = os.path.join(red, 'flask_backend', 'app.py')
    s = rd(ap_p)
    s += "\n\n@app.route('/api/b09_dynamic_probe')\ndef b09_dynamic_probe():\n    return jsonify({'n': len(getattr(db, 'get_' + 'zone_cols')('cutting', 'ATOM') or [])})\n"
    io.open(ap_p, 'w', encoding='utf-8', newline='').write(s)
    JR = c827_xls(red)
    seen = [fn for fn in JR['hit_routes'] if fn == 'b09_dynamic_probe']
    routes_up = JR['routes_n'] == J['routes_n'] + 1
    subs.append(('④ 【8 是下限】反面:塞一條動態組出來的呼叫 ⇒ 這把尺必須量不到', ok(routes_up and not seen),
                 '紅向樹 app.py 尾端加一條 route 以 getattr(db, "get_" + "zone_cols") 呼叫:route 母體 %d → %d(+1 = 加成功 %s);命中清單裡有它 %s' % (J['routes_n'], JR['routes_n'], routes_up, bool(seen))))
    return subs, ''


# ───────────────── 124 · 21-1-a ─────────────────
def seg04():
    subs = []
    sm = stitch_model()
    eos = sorted(set([60, 120, sm[1] if sm else 60]))
    urls = ['/api/model/1/ie?eolr=60&segment=stitching'] + ['/api/model/%d/ie?eolr=%d&segment=stitching' % (sm[0], e) for e in eos if sm]
    A, _, ea, da = run(head(), 's04_A', {'zws': ['stitching'], 'http': urls}, excel=True, user=True)
    B, _, eb, db_ = run(head(), 's04_B', {'zws': ['stitching'], 'http': urls, 'seed': [('stitching', z, 1) for z in FAKE3]}, excel=True, user=True)
    zA, zB = A.get('zws stitching'), B.get('zws stitching')
    hA, hB = (A.get('http') or {}), (B.get('http') or {})
    page_same = all(isinstance(hA.get(u), dict) and hA.get(u, {}).get('zones') == hB.get(u, {}).get('zones') for u in urls)
    no_fake = not any(f in json.dumps(hB, ensure_ascii=False) for f in FAKE3)
    fn_ok = isinstance(zA, dict) and isinstance(zB, dict) and len(zA['zones']) == 5 and zB['zones'] == FAKE3
    subs.append(('① 兩個口徑各判一次、結論相反:㈠ ie_zones_with_source() A 5 → B 3(就是塞的三個假的)㈡ /api/model/1/ie?segment=stitching A 與 B 回逐格相同的 5 個分區、假分區一個都沒出現',
                 ok(fn_ok and page_same and no_fake),
                 'HEAD(同一顆庫複本 %s,B 只多塞舊表 3 列)㈠ A %s / B %s;㈡ A %s / B %s ⇒ 頁面口徑逐格相同 %s、假分區出現 %s' %
                 (da == db_, zA, zB, json.dumps({u: hA.get(u, {}).get('zones') for u in urls}, ensure_ascii=False), json.dumps({u: hB.get(u, {}).get('zones') for u in urls}, ensure_ascii=False), page_same, not no_fake)))
    src = prod('flask_backend/database.py')
    a, b, body, _ = func_span(src, 'get_model_ie_sheet')
    L = src.split('\n')
    g = [('L6201', 'if seg not in IE_SEGMENTS'), ('L6208', 'if not ie_excel_ok()'), ('L6311', 'if ie_excel_ok() and EXCEL_ZONE_ORDER.get(seg):')]
    hits = []
    for ln, t in g:
        at = [i + 1 for i in range(a - 1, b) if t in L[i]]
        hits.append({'條文': ln, '逐字': t, '現在在第幾行': at, '條文那一行現在的內容': L[int(ln[1:]) - 1].strip()[:90]})
    allg = all(h['現在在第幾行'] and ('L%d' % h['現在在第幾行'][0]) == h['條文'] for h in hits)
    subs.append(('② 三道守衛逐行現查(行號 + 內容一起)⇒ 3 之 3', ok(allg), 'HEAD get_model_ie_sheet 在 L%d~L%d;%s' % (a, b, json.dumps(hits, ensure_ascii=False))))
    C, _, _, _ = run(head(), 's04_C', {'http': urls, 'new_row': sm[0] if sm else 1}, excel=True, user=True)
    hb, ha = C.get('http') or {}, C.get('http 塞後') or {}
    best = max(urls[1:] or urls, key=lambda u: (hb.get(u, {}).get('rows') or 0))
    rb, ra = hb.get(best, {}).get('rows'), ha.get(best, {}).get('rows')
    zB2 = hB.get(best, {}).get('rows')
    zA2 = hA.get(best, {}).get('rows')
    subs.append(('③ 頁面的列從 model_ie_process 來(動態):㈠ 新表塞一列 ⇒ 頁面真的多一列 ㈡ 舊表塞三列 ⇒ 頁面 0 變動', ok(rb is not None and ra == rb + 1 and zA2 == zB2),
                 'HEAD(有針車列最多的那一顆 Model %s)%s:㈠ %s 頁面列 %s → %s;㈡ 舊表 0 列 %s → 塞 3 列 %s(Model 1 沒有針車段的列,只拿來量 ① 的分區清單)' %
                 (sm, best, json.dumps(C.get('新表塞一列'), ensure_ascii=False), rb, ra, zA2, zB2)))
    s194 = flat(sec('19-4'))
    s211a = flat(sec('21-1-a'))
    q = '只要舊表一有列就把分區清單'
    subs.append(('④ 兩件事仍然是兩件事:19-4 那一段仍在檔上(原文不刪)+ 本節仍逐字更正它 ⇒ 兩處都在', ok(bool(s194) and q in s211a and ('舊表' in s194)),
                 '19-4 在 %s(提到舊表 %s);21-1-a 逐字引【%s】%s' % (bool(s194), '舊表' in s194, q, q in s211a)))
    return subs, ''


# ───────────────── 125 · 21-1-b ─────────────────
def seg05():
    subs = []
    cfg = {'gzc': [('stitching', 'ZZ假分區甲')]}
    A, _, ea, da = run(head(), 's05_A', cfg, excel=True)
    B, _, eb, db_ = run(head(), 's05_B', dict(cfg, seed=[('stitching', z, 3) for z in FAKE3]), excel=True)
    A0, _, _, _ = run(T0, 's05_A0', cfg, excel=True)
    B0, _, _, _ = run(T0, 's05_B0', dict(cfg, seed=[('stitching', z, 3) for z in FAKE3]), excel=True)
    k = 'gzc stitching/ZZ假分區甲'
    a, b = A.get(k), B.get(k)
    subs.append(('① 那一對數字重現:get_zone_cols(stitching, ZZ假分區甲) A None → B 8 欄(A 那一格是對照組)', ok(a is None and isinstance(b, list) and len(b) == 8),
                 'HEAD A %r / B %r;★5d6fadb A %r / B %s' % (a, b, A0.get(k), nlen(B0.get(k)))))
    keys = A.get('excel_zone_keys') if isinstance(A.get('excel_zone_keys'), list) else []
    R, _, _, _ = run(head(), 's05_attr', {}, excel=True)
    fb_code = 'import database as D\nprint(json.dumps({"CUTTING_ZONES_SPEC": list(D.CUTTING_ZONES_SPEC), "ZONES_FALLBACK": {k: list(v) for k, v in dict(D.ZONES_FALLBACK).items()}}, ensure_ascii=False))'
    t = tree(head())
    env = dict(os.environ, ATLAS_DB=sandbox_db('b09_run_s05_fb.db'), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', ATLAS_IE_SPEC_XLSX=XLSX)
    r = subprocess.run([sys.executable, '-c', 'import sys, json, os; sys.path.insert(0, os.path.join(%r, "flask_backend")); ' % t + fb_code.replace('\n', '; ')],
                       capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=BOX, timeout=300)
    try:
        fb = json.loads(r.stdout.strip().split('\n')[-1])
    except Exception:
        fb = {'錯': r.stderr[-300:]}
    in_x = sum(1 for kk in keys if kk[1] == 'ZZ假分區甲')
    in_c = sum(1 for z in fb.get('CUTTING_ZONES_SPEC', []) if z == 'ZZ假分區甲')
    in_f = sum(1 for v in (fb.get('ZONES_FALLBACK') or {}).values() for z in v if z == 'ZZ假分區甲')
    subs.append(('② 那個分區在系統裡根本不存在:Excel 23 個 / CUTTING_ZONES_SPEC / ZONES_FALLBACK 三處全部命中 0', ok(len(keys) > 0 and bool(fb.get('CUTTING_ZONES_SPEC')) and in_x == in_c == in_f == 0),
                 'HEAD Excel key %d 個命中 %d;CUTTING_ZONES_SPEC(現由模組 __getattr__ 從來源導出)%d 個命中 %d;ZONES_FALLBACK %s 段命中 %d' %
                 (len(keys), in_x, len(fb.get('CUTTING_ZONES_SPEC', [])), in_c, len(fb.get('ZONES_FALLBACK') or {}), in_f)))
    # ③ 鏈逐支動態量
    TRACE = r'''
import io, json, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], 'flask_backend'))
import database as D
seen = []
names = ['get_zone_cols', '_zone_cols_base', 'known_zone', 'ie_zones_for', 'ie_zones_with_source']
def prof(frame, ev, arg):
    if ev == 'call' and frame.f_code.co_name in names and frame.f_code.co_filename.endswith('database.py'):
        seen.append(frame.f_code.co_name)
    return None
import sqlite3
sq = []
c0 = sqlite3.Connection.execute
sys.setprofile(prof)
try:
    v = D.get_zone_cols('stitching', 'ZZ假分區甲')
except Exception as e:
    v = 'EXC %s' % e
sys.setprofile(None)
io.open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps({'回': v, '依序被叫到': seen, '在不在': {n: hasattr(D, n) for n in names}}, ensure_ascii=False, default=str))
'''
    def trace(sha, tag):
        tt = tree(sha)
        dbp = sandbox_db('b09_run_%s.db' % tag)
        cc = sqlite3.connect(dbp)
        cc.execute('DELETE FROM ie_process')
        cc.commit()
        cc.close()
        R2, _, _, _ = (None, None, None, None)
        envx = dict(os.environ, ATLAS_DB=dbp, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', ATLAS_IE_SPEC_XLSX=XLSX)
        cfgseed = os.path.join(BOX, 'b09_run_%s.py' % tag)
        io.open(cfgseed, 'w', encoding='utf-8').write(TRACE)
        # 先照 RUN 的塞法塞 3 列,再量
        run(sha, tag + '_seedonly', {'seed': [('stitching', z, 3) for z in FAKE3]}, excel=True)
        shutil.copyfile(os.path.join(BOX, 'b09_run_%s_seedonly.db' % tag), dbp)
        op = os.path.join(BOX, 'b09_run_%s.json' % tag)
        if os.path.exists(op):
            os.remove(op)
        subprocess.run([sys.executable, cfgseed, tt, op], capture_output=True, encoding='utf-8', errors='replace', env=envx, cwd=BOX, timeout=300)
        return json.load(io.open(op, encoding='utf-8')) if os.path.exists(op) else None
    tr_h, tr_0 = trace(head(), 's05_trh'), trace(T0, 's05_tr0')
    six = ['get_zone_cols', '_zone_cols_base', 'known_zone', 'ie_zones_for', 'ie_zones_with_source']
    def chain_ok(tr):
        s = (tr or {}).get('依序被叫到') or []
        return all(n in s for n in six)
    s0 = show(T0, 'flask_backend/database.py')
    sql0 = 'SELECT DISTINCT zone FROM ie_process' in s0
    srch = prod('flask_backend/database.py')
    sqlh = 'SELECT DISTINCT zone FROM ie_process' in srch
    subs.append(('③ 鏈逐支動態量:get_zone_cols → _zone_cols_base → known_zone → ie_zones_for → ie_zones_with_source → SELECT DISTINCT zone FROM ie_process ⇒ 六段逐段真的被叫到', ok(chain_ok(tr_h) and sqlh),
                 'HEAD(舊表塞 3 列):依序被叫到 %s、函式在不在 %s、那一句 SQL 在碼上 %s;★5d6fadb:依序 %s、SQL 在 %s' %
                 ((tr_h or {}).get('依序被叫到'), (tr_h or {}).get('在不在'), sqlh, (tr_0 or {}).get('依序被叫到'), sql0)))
    zb = func_span(srch, '_zone_cols_base')[2]
    q = '缺口看起來像已存在'
    q2 = '比缺口本身更危險'
    subs.append(('④ _zone_cols_base() 的 docstring 那一句逐字現查【缺口看起來像已存在,比缺口本身更危險】⇒ 1 之 1', ok(q in flat(zb) and q2 in flat(zb)),
                 'HEAD _zone_cols_base 函式體內【%s】%s、【%s】%s' % (q, q in flat(zb), q2, q2 in flat(zb))))
    subs.append(('⑤ 兩個【不是同一件】各配一個對照:㈠ B 格 ie_excel_ok() = True ㈡ A 格 stderr 有 D-1 那一句 + B 格 stderr 沒有', ok(B.get('ie_excel_ok') is True and bool(A.get(k + ' ·stderr')) and not B.get(k + ' ·stderr')),
                 'HEAD:㈠ B ie_excel_ok %s;㈡ A stderr %r / B stderr %r;★5d6fadb:A stderr 有 %s / B stderr 有 %s' %
                 (B.get('ie_excel_ok'), (A.get(k + ' ·stderr') or '')[:120], (B.get(k + ' ·stderr') or '')[:120], bool(A0.get(k + ' ·stderr')), bool(B0.get(k + ' ·stderr')))))
    return subs, ''


# ───────────────── 126 · 21-3 ─────────────────
def seg06():
    return [('R-7 在 129 上真的開一次 /ie-edit,分區數與那一份 Excel 的 23 個對得起來', X, WHY_129)], ''


# ───────────────── 127 · 21-4 ─────────────────
def seg07():
    subs = []
    src = prod('flask_backend/database.py')
    a, b, body, _ = func_span(src, 'get_model_ie_sheet')
    L = src.split('\n')
    line = 'else: zones_order = ie_zones_for(seg)'
    at = [i + 1 for i in range(a - 1, b) if L[i].strip() == 'zones_order = ie_zones_for(seg)' and L[i - 1].strip() == 'else:']
    at1 = [i + 1 for i in range(a - 1, b) if 'ie_zones_for(seg)' in L[i]]
    subs.append(('① 那一行現查在:else: zones_order = ie_zones_for(seg)(L6314)⇒ 1 之 1(比內容)', ok(bool(at)),
                 'HEAD get_model_ie_sheet L%d~L%d:else 下一行 zones_order = ie_zones_for(seg) 在 %s;函式內提到 ie_zones_for(seg) 的行 %s' % (a, b, at, at1)))
    R, _, _, _ = run(head(), 's07', {}, excel=True)
    eo = R.get('EXCEL_ZONE_ORDER') or {}
    cnt = {s: len(v) for s, v in eo.items()} if isinstance(eo, dict) else eo
    g1 = any('if seg not in IE_SEGMENTS' in L[i] for i in range(a - 1, b))
    g2 = any('if not ie_excel_ok()' in L[i] for i in range(a - 1, b))
    g3 = [L[i].strip() for i in range(a - 1, b) if 'EXCEL_ZONE_ORDER' in L[i] and L[i].strip().startswith('if ')]
    subs.append(('② 三道守衛逐道量 + 第三道四段都非空(9 / 5 / 4 / 5)⇒ 三道 + 四格 = 七格', ok(g1 and g2 and bool(g3) and cnt == {'cutting': 9, 'stitching': 5, 'assembly': 4, 'stf': 5}),
                 'HEAD:① 段別白名單 %s ② Excel 讀不到先擋 %s ③ EXCEL_ZONE_ORDER 那一道 %s;四段分區數 %s' % (g1, g2, g3, cnt)))
    # ③ 真的破一次:Excel 拿掉一段 ⇒ 那一行有沒有被走到(下一行打記號)
    if at:
        red = os.path.join(BOX, 'b09_red_s07')
        if os.path.isdir(red):
            rmtree_force(red)
        shutil.copytree(tree(head()), red, ignore=shutil.ignore_patterns('.b09_ok'))
        dp = os.path.join(red, 'flask_backend', 'database.py')
        s = rd(dp).replace('\r\n', '\n').split('\n')
        ind = s[at[0] - 1][:len(s[at[0] - 1]) - len(s[at[0] - 1].lstrip())]
        s.insert(at[0], ind + "__import__('sys').stderr.write('B09_ELSE_HIT\\n')")
        io.open(dp, 'w', encoding='utf-8').write('\n'.join(s))
        import openpyxl
        wb = openpyxl.load_workbook(XLSX)
        drop = 'STF' if 'STF' in wb.sheetnames else wb.sheetnames[-1]
        del wb[drop]
        xp = os.path.join(BOX, 'b09_少一段.xlsx')
        wb.save(xp)
        segk = {'裁斷': 'cutting', '針車': 'stitching', '成型': 'assembly', 'STF': 'stf'}.get(drop, 'stf')
        Rr, _, _, _ = run(red, 's07_red', {'sheet': [(1, 120, segk)]}, xpath=xp)
        Rc, _, _, _ = run(red, 's07_redctl', {'sheet': [(1, 120, segk)]}, excel=True)
        kk = 'sheet 1/120/%s' % segk
        hit = 'B09_ELSE_HIT' in (Rr.get(kk + ' ·stderr') or '')
        hit_c = 'B09_ELSE_HIT' in (Rc.get(kk + ' ·stderr') or '')
        subs.append(('③ 少掉任何一段 ⇒ 那一行當場活起來:Excel 拿掉一段 ⇒ 那一行真的被走到(下一行打記號,動態量)', ok(hit and not hit_c),
                     '紅向樹(HEAD 複本,else 那一行下面打記號)+ 一份拿掉【%s】那一張的 Excel:ie_excel_ok %s、%s 段 get_model_ie_sheet 走到記號 %s(回 %s);對照組(完整 Excel)走到 %s' %
                     (drop, Rr.get('ie_excel_ok'), segk, hit, str(Rr.get(kk))[:200], hit_c)))
    else:
        subs.append(('③ 少掉任何一段 ⇒ 那一行當場活起來:Excel 拿掉一段 ⇒ 那一行真的被走到(下一行打記號,動態量)', F,
                     'HEAD get_model_ie_sheet 裡已經沒有【else: zones_order = ie_zones_for(seg)】那一行(見 ①)⇒ 沒有那一行可以走到;本節【那一行當場活起來】那一句對現行碼不成立'))
    E, _, _, _ = run(head(), 's07_E', {'zws': ['ZZ假段'], 'sheet': [(1, 120, 'ZZ假段')], 'seed': [('ZZ假段', z, 1) for z in FAKE3]}, excel=True)
    zws = E.get('zws ZZ假段')
    sh = E.get('sheet 1/120/ZZ假段')
    err_ok = isinstance(sh, dict) and sh.get('ok') is False and sh.get('error') == "段別不合法(實得 'ZZ假段')"
    err_fw = isinstance(sh, dict) and sh.get('error') == "段別不合法（實得 'ZZ假段'）"
    subs.append(('④ E 格逐件重現:㈠ ie_zones_with_source(ZZ假段) 回 db + 三個假分區 ㈡ get_model_ie_sheet(ZZ假段) ok:false ㈢ error 逐字【段別不合法(實得 \'ZZ假段\')】',
                 ok(isinstance(zws, dict) and zws.get('source') == 'db' and sorted(zws.get('zones') or []) == sorted(FAKE3) and err_ok),
                 'HEAD:㈠ %r ㈡ ok %s ㈢ error %r(與條文逐字相同 %s;換成全形括號才相同 %s)' %
                 (zws, (sh or {}).get('ok') if isinstance(sh, dict) else sh, (sh or {}).get('error') if isinstance(sh, dict) else None, err_ok, err_fw)))
    return subs, ''


# ───────────────── 128 · 22-1 ─────────────────
def seg08():
    subs = []
    s0 = show(T0, 'flask_backend/database.py').split('\n')
    nine = s0[2720:2729]
    s221 = sec('22-1').replace('\r\n', '\n').split('\n')
    i0 = next(i for i, l in enumerate(s221) if l.startswith('改前'))
    i1 = next(i for i, l in enumerate(s221) if l.startswith('改後'))
    blk = s221[i0 + 1:i1]
    want_first, want_tail = blk[0], [l for l in blk[1:] if l.strip() != '…']

    def nz(s):
        return s.replace(':', ':').replace('，', ',').replace('：', ':')
    first_eq = nine[0] == want_first
    tail_eq = nine[-len(want_tail):] == want_tail
    first_n = nz(nine[0]) == nz(want_first)
    tail_n = [nz(x) for x in nine[-len(want_tail):]] == [nz(x) for x in want_tail]
    subs.append(('① 改前那一段:git show 5d6fadb:flask_backend/database.py 取 L2721-2729 那 9 行 ⇒ 與條文逐字相同(git 不帶 -c,取到的不是空的)', ok(len(nine) == 9 and all(x for x in nine) and first_eq and tail_eq),
                 '取到 %d 行(非空 %s);條文那一段(從 22-1 機械切出)%d 行(第一行 + 【…】+ 末 %d 行);第一行 %r vs 條文 %r 逐字 %s;末 %d 行逐字 %s;'
                 '全形冒號 / 逗號換成半形之後:第一行 %s、末段 %s(差的只有標點全形 / 半形)' %
                 (len(nine), all(x for x in nine), len(blk), len(want_tail), nine[0][:80], want_first[:80], first_eq, len(want_tail), tail_eq, first_n, tail_n)))
    src = prod('flask_backend/database.py')
    a, b, body, node = func_span(src, 'known_zone')
    m = mask(body)
    code_lines = [x.strip() for x in m.split('\n')[1:] if x.strip()]
    two = 'if (segment, z) in ZONE_ALIAS:' in m and 'return False' in m
    last2 = code_lines[-3:] if len(code_lines) >= 3 else code_lines
    subs.append(('② 改後那一段:known_zone() 現在的函式體恰是那兩句(if (segment, z) in ZONE_ALIAS: return True + return False)⇒ 1 之 1', ok(two and last2 == ['if (segment, z) in ZONE_ALIAS:', 'return True', 'return False']),
                 'HEAD known_zone L%d~L%d,遮掉註解字串後的碼行最後三行 %s;全部碼行 %d 行' % (a, b, last2, len(code_lines))))
    rc, ns = git('show', '--numstat', '--format=', T1)
    subs.append(('③ numstat 25 / 9 整格比(刪那一格 = 9)', ok(ns.strip() == '25\t9\tflask_backend/database.py'), 'C-829(fc74882)numstat %r' % ns.strip()))
    n = len(word('ie_zones_for').findall(m))
    subs.append(('④ known_zone() 函式體內 ie_zones_for 的處數 = 0', ok(n == 0), 'HEAD known_zone 遮罩後 ie_zones_for %d 處' % n))
    return subs, ''


# ───────────────── 129 · 22-3 ─────────────────
def alias_count(t):
    calls, ment, lines = 0, 0, []
    files = py_files(t)
    for p in files:
        try:
            raw = rd(p).replace('\r\n', '\n')
            m = mask(raw)
        except Exception:
            continue
        rel = os.path.relpath(p, t).replace(os.sep, '/')
        hm = [i + 1 for i, l in enumerate(m.split('\n')) if word('ZONE_ALIAS').search(l)]
        calls += len(hm)
        lines += ['%s L%d' % (rel, i) for i in hm]
        ment += len(word('ZONE_ALIAS').findall(raw)) - len(word('ZONE_ALIAS').findall(m))
    return len(files), calls, ment, lines


def seg09():
    subs = []
    n0, c0, m0, l0 = alias_count(tree(T0))
    s0 = show(T0, 'flask_backend/database.py').split('\n')
    defl = s0[2642] if len(s0) > 2642 else ''
    core = c0 == 1 and l0 == ['flask_backend/database.py L2643'] and defl.startswith('ZONE_ALIAS')
    r1 = P if (core and n0 == 437 and m0 == 4) else (X if core else F)
    subs.append(('① 【ZONE_ALIAS 提到 4 處 · 會叫 1 處 · 那 1 處就是它自己的定義行 L2643】三個數字逐格相同(那一刻 = 5d6fadb)', r1,
                 '5d6fadb 樹(git archive,只有版本線上的檔):全庫 .py %d 個;提到(註解 / 字串裡)%d 處;會叫(遮罩後還在的行)%d 處 %s;L2643 = %r。'
                 '【會叫 1 處 = 定義行】那兩格對得上;母體 437 與【提到 4】是那一刻工作樹(含沒進版本線的檔)量的,git 版重建只有 %d 個 .py ⇒ 那一刻的工作樹 %s' %
                 (n0, m0, c0, l0, defl[:60], n0, WHY_MOMENT if r1 == X else '')))
    nh, ch, mh, lh = alias_count(tree(head()))
    subs.append(('② 現在的口徑:22-1 那一刀之後 known_zone() 新增了一處 ⇒ 現在重跑【會叫】應 >= 2', ok(ch >= 2), 'HEAD 樹:全庫 .py %d 個;會叫 %d 處 %s;提到 %d 處' % (nh, ch, lh[:8], mh)))
    src = prod('flask_backend/database.py')
    q = '舊名不刪、仍認得:`ZONE_ALIAS` 有對照'
    q0 = [i + 1 for i, l in enumerate(s0) if 'ZONE_ALIAS' in l and ('不刪' in l or '仍認得' in l)]
    hh = [i + 1 for i, l in enumerate(src.split('\n')) if 'ZONE_ALIAS' in l and ('不刪' in l or '仍認得' in l)]
    lit_h = src.count(q)

    def nz(s):
        return s.replace('【', '').replace('】', '').replace('：', ':').replace('，', ',')
    nq_h, nq_0 = nz(src).count(q), nz('\n'.join(s0)).count(q)
    subs.append(('③ database.py 三處註解(L2514 / L2533 / L2641)逐字「舊名不刪、仍認得:ZONE_ALIAS 有對照」⇒ 3 之 3(那句話仍在那一支檔上,不比行號)', ok(lit_h >= 3),
                 'HEAD 逐字【%s】%d 處(把【】拿掉、全形冒號逗號換半形之後 HEAD %d 處 / 5d6fadb %d 處);同一行有 ZONE_ALIAS 又有【不刪 / 仍認得】的行:HEAD %s、5d6fadb %s(5d6fadb 那幾行原文:%s;5d6fadb L2641 = %r)' %
                 (q, lit_h, nq_h, nq_0, hh, q0, [s0[i - 1].strip()[:70] for i in q0[:3]], s0[2640].strip()[:80] if len(s0) > 2640 else None)))
    red = os.path.join(BOX, 'b09_red_s09')
    if os.path.isdir(red):
        rmtree_force(red)
    shutil.copytree(tree(T0), red, ignore=shutil.ignore_patterns('.b09_ok'))
    dp = os.path.join(red, 'flask_backend', 'database.py')
    s = rd(dp)
    anchor = '        return z in (ie_zones_for(segment) or [])'
    hit = s.count(anchor)
    s2 = s.replace(anchor, '        return False   # B09RED 拿掉讀舊表那一條路')
    io.open(dp, 'w', encoding='utf-8', newline='').write(s2)
    seed = [('stitching', '主流', 3), ('stitching', '支流', 3), ('assembly', '成型主區', 3), ('assembly', '成型', 3)]
    R, _, _, _ = run(red, 's09_red', {'known': OLD4, 'seed': seed, 'clear': True}, excel=True)
    Rb, _, _, _ = run(T0, 's09_base', {'known': OLD4, 'seed': seed, 'clear': True}, excel=True)
    kr = {'%s/%s' % x: R.get('known %s/%s' % x) for x in OLD4}
    kb = {'%s/%s' % x: Rb.get('known %s/%s' % x) for x in OLD4}
    subs.append(('④ 【那三句話是假的】可翻紅:在 22-1 之前的碼上把 ie_zones_for 那一條路拿掉再問 known_zone() 那四個舊名 ⇒ 全 False', ok(hit == 1 and all(v is False for v in kr.values()) and all(v is True for v in kb.values())),
                 '紅向樹(5d6fadb 複本,錨命中 %d)舊表塞四個舊名各 3 列:%s;對照組(5d6fadb 原碼,同一份塞法)%s' % (hit, kr, kb)))
    return subs, ''


# ───────────────── 130 · 22-4-a ─────────────────
ROWS8 = OLD4 + [('stitching', 'ZZ假分區甲'), ('assembly', 'ZZ假分區乙'), ('stitching', '針車主流'), ('cutting', 'ATOM')]
SEED18 = [(s, z, 3) for s, z in OLD4 + [('stitching', 'ZZ假分區甲'), ('assembly', 'ZZ假分區乙')]]


def ab4(sha_a, sha_b, tag):
    cfg = {'known': ROWS8, 'gzc': ROWS8, 'clear': True}
    out = {}
    for nm, sha in (('A', sha_a), ('B', sha_b)):
        for st, seed in (('空表', []), ('有列', SEED18)):
            R, _, _, d = run(sha, '%s_%s_%s' % (tag, nm, st), dict(cfg, seed=seed), excel=True)
            out['%s_%s' % (nm, st)] = R
    return out


def seg10():
    subs = []
    G = ab4(T0, T1, 's10')
    def kz(c, s, z):
        return G[c].get('known %s/%s' % (s, z))
    def gz(c, s, z):
        v = G[c].get('gzc %s/%s' % (s, z))
        return len(v) if isinstance(v, list) else v
    pre = {c: (G[c].get('ie_process 列數'), G[c].get('ie_excel_ok')) for c in G}
    f1 = [(s, z, kz('A_有列', s, z), kz('B_有列', s, z), gz('A_有列', s, z), gz('B_有列', s, z)) for s, z in [('stitching', 'ZZ假分區甲'), ('assembly', 'ZZ假分區乙')]]
    o1 = all(x[2] is True and x[3] is False and x[4] == 8 and x[5] is None for x in f1)
    H, _, _, _ = run(head(), 's10_HEAD_有列', {'known': ROWS8, 'gzc': ROWS8, 'clear': True, 'seed': SEED18}, excel=True)
    hz = {'%s/%s' % (s, z): (H.get('known %s/%s' % (s, z)), nlen(H.get('gzc %s/%s' % (s, z)))) for s, z in ROWS8}
    subs.append(('① A_有列 → B_有列:假分區 True → False、8 欄 → None ⇒ 逐格相同', ok(o1 and all(v == (0, True) for k, v in pre.items() if '空表' in k) and all(v == (18, True) for k, v in pre.items() if '有列' in k)),
                 '同一趟(A = 5d6fadb、B = fc74882,同一顆庫複本、Excel 都在;舊表先 DELETE 再塞 18 列;四格 (ie_process 列數, ie_excel_ok) = %s):%s。★對照:HEAD 同一份塞法(有列)8 列 (known_zone, 欄數) %s' % (pre, f1, hz)))
    f2 = [(s, z, kz('A_空表', s, z), gz('A_空表', s, z)) for s, z in OLD4]
    o2 = all(x[2] is False and x[3] is None for x in f2)
    subs.append(('② A_空表 那一直行:改前舊名根本不被認得(False / None)', ok(o2), 'A_空表 四個舊名 %s;★B_空表 那一直行(改後宣告認得)%s' % (f2, [(s, z, kz('B_空表', s, z), gz('B_空表', s, z)) for s, z in OLD4])))
    f3 = {'%s/%s' % (s, z): [gz(c, s, z) for c in ('A_空表', 'B_空表', 'A_有列', 'B_有列')] for s, z in [('stitching', '針車主流'), ('cutting', 'ATOM')]}
    o3 = f3['stitching/針車主流'] == [8] * 4 and f3['cutting/ATOM'] == [10] * 4
    k3 = {'%s/%s' % (s, z): [kz(c, s, z) for c in ('A_空表', 'B_空表', 'A_有列', 'B_有列')] for s, z in [('stitching', '針車主流'), ('cutting', 'ATOM')]}
    subs.append(('③ 陰性對照:針車主流 8 欄、ATOM 10 欄,四格逐格相同(三個方向同一趟落檔)', ok(o3), '四格欄數 %s;known_zone %s' % (f3, k3)))
    return subs, ''


# ───────────────── 131 · 22-5 ─────────────────
def seg11():
    subs = []
    rc, ns = git('show', '--numstat', '--format=', T1)
    touched = [ln.split('\t')[2] for ln in ns.split('\n') if ln.count('\t') == 2]
    urls = ['/api/ie_zones?segment=stitching', '/api/model/1/ie?eolr=60&segment=stitching', '/api/model/1/ie?eolr=60&segment=assembly']
    cfg = {'zws': ['stitching'], 'http': urls, 'sheet': [(1, 60, 'stitching'), (1, 60, 'assembly')], 'clear': True}
    seed = [('stitching', 'ZZ假分區甲', 3), ('stitching', '主流', 3), ('stitching', '支流', 3)]
    G = {}
    for nm, sha in (('A', T0), ('B', T1)):
        for st, sd in (('空表', []), ('有列', seed)):
            R, _, _, _ = run(sha, 's11_%s_%s' % (nm, st), dict(cfg, seed=sd), excel=True, user=True)
            G['%s_%s' % (nm, st)] = R
    iz = {c: (G[c].get('http') or {}).get(urls[0]) for c in G}
    same1 = iz['A_空表'] == iz['B_空表'] and iz['A_有列'] == iz['B_有列']
    want = iz['A_有列'] and iz['A_有列'].get('status') == 200 and sorted(iz['A_有列'].get('zones') or []) == sorted(['ZZ假分區甲', '主流', '支流'])
    subs.append(('① /api/ie_zones 一個字都沒改:C-829 對那一支 route 的 numstat 0 / 0 + A/B 四格逐格相同(有列時回 [ZZ假分區甲, 主流, 支流]、200)', ok('flask_backend/app.py' not in touched and same1 and want),
                 'fc74882 動到的檔 %s(app.py 0 / 0 = %s);四格 %s' % (touched, 'flask_backend/app.py' not in touched, json.dumps({c: (v or {}).get('status') and (v.get('status'), v.get('zones')) for c, v in iz.items()}, ensure_ascii=False))))
    zw = {c: G[c].get('zws stitching') for c in G}
    src_same = isinstance(zw['A_空表'], dict) and zw['A_空表'].get('source') == zw['B_空表'].get('source') == 'fallback' and zw['A_有列'].get('source') == zw['B_有列'].get('source') == 'db'
    zws0 = func_span(show(T0, 'flask_backend/database.py'), 'ie_zones_with_source')[2]
    zws1 = func_span(show(T1, 'flask_backend/database.py'), 'ie_zones_with_source')[2]
    subs.append(('② source 那一格一個字都沒改 + ie_zones_with_source() 本身一個字都沒改:四格 source 逐格相同(空表 fallback / 有列 db)', ok(src_same and zws0 == zws1 and bool(zws0)),
                 '四格 source %s;函式本體 5d6fadb vs fc74882 逐字相同 %s(%d 字元)' % ({c: (v or {}).get('source') if isinstance(v, dict) else v for c, v in zw.items()}, zws0 == zws1, len(zws0))))
    pg = {}
    for c in G:
        h = G[c].get('http') or {}
        pg[c] = {'api 針車': (h.get(urls[1]) or {}).get('zones'), 'api 成型': (h.get(urls[2]) or {}).get('zones'),
                 'fn 針車': (G[c].get('sheet 1/60/stitching') or {}).get('zones') if isinstance(G[c].get('sheet 1/60/stitching'), dict) else G[c].get('sheet 1/60/stitching'),
                 'fn 成型': (G[c].get('sheet 1/60/assembly') or {}).get('zones') if isinstance(G[c].get('sheet 1/60/assembly'), dict) else G[c].get('sheet 1/60/assembly')}
    same3 = all(pg[c] == pg['A_空表'] for c in pg)
    n5 = pg['A_空表']['api 針車'] and len(pg['A_空表']['api 針車']) == 5 and pg['A_空表']['api 成型'] and len(pg['A_空表']['api 成型']) == 4
    subs.append(('③ 函式口徑 != 頁面口徑:/api/model/1/ie 與 get_model_ie_sheet() 兩個口徑各量一次(針車 5 區 / 成型 4 區),A 與 B 逐格相同', ok(same3 and n5),
                 '四格逐格相同 %s;A_空表 %s' % (same3, json.dumps(pg['A_空表'], ensure_ascii=False))))
    gs = gap()
    i80 = gs.find('| **G-80** |')
    blk = gs[i80: i80 + 30000] if i80 >= 0 else ''
    r6 = 'R-6' in blk
    r4 = 'R-4' in blk or 'R-4' in gs[gs.find('| **G-79** |'): gs.find('| **G-79** |') + 30000]
    subs.append(('④ R-6 與 R-4 仍不合:現查 07_GAP 它們仍在清單上(不從清單消失)', ok(i80 >= 0 and r6 and r4),
                 '07_GAP G-80 那一列在 %s;G-80 那一段(含追記)提到 R-6 %s;G-79 / G-80 段提到 R-4 %s' % (i80 >= 0, r6, r4)))
    return subs, ''


# ───────────────── 132 · 23-1 ─────────────────
def seg12():
    subs = []
    rc, ns = git('show', '--numstat', '--format=', T2)
    subs.append(('① numstat 40 / 0 整格比(刪那一格 = 0)', ok(ns.strip() == '40\t0\tflask_backend/database.py'), 'C-830(eba42de)numstat %r' % ns.strip()))
    src = prod('flask_backend/database.py')
    a, b, body, node = func_span(src, 'get_zone_cols')
    st = node.body
    first = st[1] if (st and isinstance(st[0], ast.Expr) and isinstance(getattr(st[0], 'value', None), ast.Constant)) else (st[0] if st else None)
    L = src.split('\n')
    ftxt = '\n'.join(L[first.lineno - 1:first.end_lineno]).strip() if first else ''
    z0 = [i + 1 for i in range(a - 1, b) if re.match(r'\s*z0\s*=', L[i])]
    pos_ok = ftxt.startswith('if not ie_excel_ok():') and 'return None' in ftxt and z0 and first.lineno < z0[0]
    subs.append(('② ① get_zone_cols():那兩行插在函式體第一行(z0 = … 之前)⇒ 位置也要驗', ok(pos_ok),
                 'HEAD get_zone_cols L%d~L%d;docstring 之後第一個敘述在 L%d:%r;z0 = 在 %s' % (a, b, first.lineno if first else 0, ftxt[:80], z0)))
    rc, diff = git('show', '--format=', '-U0', T2, '--', 'flask_backend/database.py')
    s1 = show(T2, 'flask_backend/database.py')
    sa, sb, _, _ = func_span(s1, 'screen_cols')
    added_in = []
    cur = None
    for ln in diff.split('\n'):
        m = re.match(r'@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@', ln)
        if m:
            cur = int(m.group(1))
            continue
        if cur is not None and ln.startswith('+') and not ln.startswith('+++'):
            if sa - 3 <= cur <= sb:
                added_in.append(ln[1:])
            cur += 1
    exe = [x for x in added_in if x.strip() and not x.strip().startswith('#')]
    hs = mask(func_span(src, 'screen_cols')[2])
    own = 'ie_excel_ok' in hs
    subs.append(('③ ② screen_cols():只加註解、一行碼都沒加 ⇒ 那一支的可執行行數 numstat = 0;量到它自己有守衛 ⇒ 本節這一句是假的', ok(bool(added_in) and not exe and not own),
                 'eba42de 在 screen_cols(L%d~L%d)一帶加的行 %d 行,其中可執行行 %d;HEAD screen_cols 自己有 ie_excel_ok 守衛 %s' % (sa, sb, len(added_in), len(exe), own)))
    a2, b2, body2, node2 = func_span(src, '_stage_cells')
    st2 = node2.body
    has_doc = st2 and isinstance(st2[0], ast.Expr) and isinstance(getattr(st2[0], 'value', None), ast.Constant)
    nxt = st2[1] if has_doc else st2[0]
    ntxt = '\n'.join(L[nxt.lineno - 1:nxt.end_lineno])
    tries = [n for n in st2 if isinstance(n, ast.Try)]
    after = isinstance(nxt, ast.If) and 'ie_excel_ok' in ntxt and 'raise RuntimeError' in ntxt and 'ie_excel_error()' in ntxt
    before_try = bool(tries) and nxt.lineno < tries[0].lineno
    subs.append(('④ ③ _stage_cells():那一段插在 docstring 收尾之後、第一行 try: 之前;丟 RuntimeError + 訊息帶 ie_excel_error()', ok(has_doc and after and before_try),
                 'HEAD _stage_cells L%d~L%d;docstring 之後第一個敘述 L%d:%r;第一個 try 在 L%s' % (a2, b2, nxt.lineno, ntxt.strip()[:160], tries[0].lineno if tries else None)))
    subs.append(('⑤ 行號會漂:判準是那一段仍在那一支函式體內的那個位置,行號對不上不直接判不合', ok(pos_ok and after and before_try),
                 '條文 L2953 / L3039 / L4480;HEAD get_zone_cols L%d、screen_cols L%d、_stage_cells L%d;位置判準見 ②③④' % (a, func_span(src, 'screen_cols')[0], a2)))
    return subs, ''


# ───────────────── 133 · 23-2 ─────────────────
def seg13():
    subs = []
    src = prod('flask_backend/database.py')
    g = {}
    for fn in ('get_zone_cols', '_stage_cells'):
        m = mask(func_span(src, fn)[2])
        g[fn] = re.findall(r'if not ie_excel_ok\(\):', m)
    two = all(len(v) >= 1 for v in g.values())
    other = {fn: re.findall(r'if [^\n]*(?:不在 Excel|not in _XLS|not in EXCEL)', mask(func_span(src, fn)[2])) for fn in g}
    subs.append(('① 判準寫的是 if not ie_excel_ok(),不是【這個分區不在 Excel 上】:兩支 2 之 2(screen_cols 靠上游)', ok(two and not any(other.values())), 'HEAD 遮罩後守衛 %s;以分區在不在 Excel 為條件的守衛 %s' % (g, other)))
    five = [('stitching', '主流'), ('stitching', '支流'), ('assembly', '成型主區'), ('assembly', '成型'), ('cutting', '水蜘蛛')]
    R, _, _, _ = run(head(), 's13', {'gzc': five}, excel=True)
    r5 = {'%s/%s' % x: nlen(R.get('gzc %s/%s' % x)) for x in five}
    subs.append(('② 反面那一格:Excel 在、而分區不在 Excel 上的五個名字(主流 / 支流 / 成型主區 / 成型 / 水蜘蛛)照舊拿得到欄 ⇒ 5 之 5', ok(R.get('ie_excel_ok') is True and all(isinstance(v, int) and v > 0 for v in r5.values())),
                 'HEAD Excel 在(ie_excel_ok %s):%s' % (R.get('ie_excel_ok'), r5)))
    env = rd(os.path.join(DC, '1_規格', '08_環境與已知限制.md'))
    q = '10,295 筆 `ie_process` 必須看得見'
    q1 = '10,295 筆 ie_process 必須看得見'
    hit = q in env or q1 in flat(env)
    subs.append(('③ 1_規格\\08_環境與已知限制.md 那一句「既有 199 鞋型 / 588 ART / 10,295 筆 ie_process 必須看得見」仍在 ⇒ 1 之 1', ok(hit and '199' in env and '588' in env),
                 '那一份檔含【10,295 筆 ie_process 必須看得見】%s;199 %s;588 %s' % (hit, '199' in env, '588' in env)))
    s222 = flat(sec('22-2'))
    s232 = flat(sec('23-2'))
    both = '08_環境與已知限制.md' in s222 and '08_環境與已知限制.md' in s232 and 'L180' in s222 and 'L180' in s232
    subs.append(('④ 22-2 逐字引的就是同一份檔、同一句(兩節引到不同的出處 ⇒ 其中一節抄錯了)', ok(both and '必須看得見' in s222 and '必須看得見' in s232),
                 '22-2 / 23-2 都引 08_環境與已知限制.md L180 %s;兩節都有【必須看得見】%s / %s' % (both, '必須看得見' in s222, '必須看得見' in s232)))
    return subs, ''


# ───────────────── 134 · 23-4 ─────────────────
def seg14():
    subs = []
    c = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    n = c.execute('SELECT COUNT(*) FROM model_ie_stage_snapshot').fetchone()[0]
    m3 = c.execute('SELECT id, model_id FROM model_ie_stage WHERE id=2').fetchone()
    c.close()
    subs.append(('① 前置三句逐句要可查:四格各一顆全新複本 + 同一顆 station.db 起手 + snapshot 開場都是 3 筆', X,
                 '今天 5140 station.db(唯讀)model_ie_stage_snapshot %d 筆(不是 3);stage 2 今天屬於 model %s(條文的 m3/e60/s2 是 model 3 的 stage 2)⇒ 那一刻的起手庫沒有快照、C-830 那一輪的落檔不在(9_歸檔\\歷史實得_C編號 沒有 C830)⇒ %s' %
                 (n, m3[1] if m3 else None, WHY_MOMENT)))
    for k in ('② 最要緊的兩格:m3/e60/s2 那一筆 snapshot 的欄集 A·off = 12 欄(被覆蓋)/ B·off = 26 欄(沒有被覆蓋)',
              '③ 陰性對照:lock_model() 四格都要是 ok:true(B·off 變 ok:false ⇒ 範圍溢出)',
              '⑤ B·off 那一筆 snapshot 一個位元組都沒被動到(逐位元比,不是比筆數)'):
        subs.append((k, X, '① 的前置不成立(開場不是 3 筆、那一筆樣本今天不存在)⇒ 條文寫明【下面四列一格都不算】;%s' % WHY_MOMENT))
    src = prod('flask_backend/database.py')
    body = func_span(src, '_stage_cells')[2]
    ln = [x.strip() for x in body.split('\n') if 'ie_excel_ok()' in x and '公式' in x]
    subs.append(('④ 被換掉那 12 欄要逐欄點名 + 另量一格:_stage_cells() 裡那一行 if ie_excel_ok() and …== \'公式\' 現查仍在 ⇒ 1 之 1', ok(len(ln) >= 1),
                 'HEAD _stage_cells 裡同一行有 ie_excel_ok() 又有【公式】的 %d 行 %s;逐欄點名那一半是那一刻的實得(見 ①,%s),本批第 2 段已用 5d6fadb 樹重現 A·off 欄集' % (len(ln), ln[:2], WHY_MOMENT)))
    return subs, ''


# ───────────────── 135 · 23-5 ─────────────────
ALLZ = [('stitching', '主流'), ('assembly', '成型主區'), ('stitching', '針車主流'), ('cutting', 'ATOM'), ('cutting', '裁斷機'), ('assembly', '成型主流'), ('assembly', '成型')]


def seg15():
    subs = []
    R, _, _, _ = run(head(), 's15_off', {'gzc': ALLZ}, excel=False)
    keys_on, _, _, _ = run(head(), 's15_on', {}, excel=True)
    allk = [tuple(k) for k in keys_on.get('excel_zone_keys') or []] + [('stitching', '主流'), ('stitching', '支流'), ('assembly', '成型主區'), ('assembly', '成型'), ('cutting', '水蜘蛛')]
    Rall, _, _, _ = run(head(), 's15_off_all', {'gzc': allk}, excel=False)
    got = {'%s/%s' % k: nlen(Rall.get('gzc %s/%s' % k)) for k in allk}
    nonnull = [k for k, v in got.items() if v is not None]
    A1, _, _, _ = run(T1, 's15_A_off', {'gzc': ALLZ}, excel=False)
    a1 = {'%s/%s' % k: nlen(A1.get('gzc %s/%s' % k)) for k in ALLZ}
    subs.append(('① B·off 全部分區都回 None(含 129 舊名 主流 / 成型主區;A·off 是 9 欄 / 8 欄)', ok(Rall.get('ie_excel_ok') is False and not nonnull and a1.get('stitching/主流') == 9 and a1.get('assembly/成型主區') == 8),
                 'HEAD Excel 指到不存在的檔(ie_excel_ok %s):%d 個分區(Excel 的 %d 個 + 5 個舊名)拿得到欄的 %s;★A·off(fc74882 樹,C-830 改前)%s ⇒ 條文括號裡【主流 9 / 成型主區 8】:主流 %s、成型主區 %s(成型 %s)' %
                 (Rall.get('ie_excel_ok'), len(got), len(keys_on.get('excel_zone_keys') or []), nonnull, a1, a1.get('stitching/主流'), a1.get('assembly/成型主區'), a1.get('assembly/成型'))))
    s202 = flat(sec('20-2'))
    subs.append(('② ㈠ 129 上【IE 欄位這一整條路會停住】', X, WHY_129))
    subs.append(('② ㈡ 退一步的間接證:20-2 那一條仍在檔上 ⇒ 1 之 1', ok('進不去' in s202 and 'git bundle' in s202),
                 '20-2 在 %s(含【進不去】%s、【git bundle】%s)。★而現行建包已把規格檔帶進包 spec/IE_spec_Jim.xlsx(第 1 段 ⑤ 的實得)⇒ 20-2 那一條本身已過期,這一格只證它還在檔上' %
                 (bool(s202), '進不去' in s202, 'git bundle' in s202)))
    src = prod('flask_backend/database.py')
    q1 = '不得安靜退回舊定義'
    srcs = dict(changelogs(), **{'flask_backend\\database.py': src})
    h1, near = [], {}
    for w, t in srcs.items():
        L = flat(t).split('\n')
        idx = [i for i, l in enumerate(L) if re.search(r'C-509(?!\d)', l)]
        near[w] = len(idx)
        if any(q1 in '\n'.join(L[max(0, i - 3): i + 4]) for i in idx):
            h1.append(w)
    s203 = flat(sec('20-3'))
    q2 = '必須【不是另一份看起來很正常的清單】'
    rc, gg = git('grep', '-n', '安靜地退回舊定義', '--', 'flask_backend')
    subs.append(('③ 兩處出處逐處現查 2 之 2:C-509 逐字「不得安靜退回舊定義」+ 20-3 R-2 判準逐字「必須【不是另一份看起來很正常的清單】」', ok(bool(h1) and q2 in s203),
                 '① C-509 出現處(08_CHANGE_LOG 現行 + 封存、database.py;不含 10_SPEC 本身,23-5 自己就引了這句)前後 3 行內逐字【%s】命中的檔 %s(各檔 C-509 處數 %s);'
                 '最接近的現有字面是【安靜地退回舊定義】(git grep flask_backend:%s,寫的是「正是這一輪要根治的東西」,不是「不得…」那一句);② 20-3 裡【%s】%s' %
                 (q1, h1, {k: v for k, v in near.items() if v}, [x[:60] for x in gg.strip().split('\n') if x], q2, q2 in s203)))
    s204 = sec('20-4')
    row1 = [l for l in s204.split('\n') if l.startswith('| ① |')]
    wait = bool(row1) and '要 Jim 決定' in flat(row1[0])
    o2 = rd(os.path.join(DC, '2_指令', '02_OUT.md'))
    o2a = rd(os.path.join(DC, '9_歸檔', 'autorun_已停用', '02_OUT_20261008整理前_全文.md'))
    hit2 = [n for n, t in (('2_指令\\02_OUT.md', o2), ('9_歸檔\\autorun_已停用\\02_OUT_20261008整理前_全文.md', o2a)) if re.search(r'(?:C-830|G-79)', t) and ('129' in t) and ('單獨' in t or '一起上' in t)]
    subs.append(('④ 【不得單獨上 129】仍然被禁:20-4 ① 仍在清單上、仍標【等 Jim】+【已寫進 02_OUT】那一則要真的去 02_OUT 查(含已歸檔)', ok(wait and bool(hit2)),
                 '20-4 ① 那一列 %s;仍標【要 Jim 決定】%s;02_OUT 現檔與歸檔裡同時提到 C-830 / G-79 + 129 + 單獨 / 一起上 的:%s' % (bool(row1), wait, hit2)))
    return subs, ''


SEGS = {i: f for i, f in enumerate([seg01, seg02, seg03, seg04, seg05, seg06, seg07, seg08, seg09, seg10,
                                    seg11, seg12, seg13, seg14, seg15], 1)}


def verdict(subs):
    rs = [s[1] for s in subs]
    if F in rs:
        return '未實作'
    if X in rs:
        return '規格缺'
    return '已實作'


def done_map():
    m = {}
    if os.path.exists(RES):
        for ln in io.open(RES, encoding='utf-8'):
            if ln.strip():
                d = json.loads(ln)
                m[d['seg']] = d
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seg', type=int, nargs='*')
    ap.add_argument('--redo', action='store_true')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    items = json.load(io.open(LIST, encoding='utf-8'))['items']
    h = head()
    done = done_map()
    ls0 = live_sha()
    for k in a.seg or sorted(SEGS):
        if not a.redo and not a.dry and k in done and done[k].get('head') == h and done[k]['verdict'] != '檢查程式錯(不計)':
            print('第 %d 段 / 共 %d 段:已跑過(%s),不重跑' % (k, len(items), done[k]['verdict']))
            continue
        it = items[k - 1]
        print('第 %d 段 / 共 %d 段:%s' % (k, len(items), it['id']), flush=True)
        try:
            subs, note = SEGS[k]()
        except Exception as e:
            import traceback
            subs, note = [('檢查程式', '程式錯', '%s: %s | %s' % (type(e).__name__, str(e)[:300], traceback.format_exc()[-800:]))], ''
        v = verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2] if isinstance(s[2], str) else json.dumps(s[2], ensure_ascii=False, default=str)} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], str(s[2])[:900]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        if not a.dry:
            io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    ls1 = live_sha()
    print('5140 真庫 sha256 前 16:開場 %s / 收尾 %s(不變 = %s)' % (ls0, ls1, ls0 == ls1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
