# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 10 批 15 條(第 136~150 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第10批_清單.json(tools/recheck_326_list.py --batch 10)。
結果:第10批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條:10_SPEC 23-6 / 23-8 / 第二十四部 / 24-1 / 24-3 / 24-5 / 24-7 / 24-8 / 第二十五部 / 25-1 / 25-6 / 第二十六部 / 26-2 / 26-3 / 26-5。
★「第二十四 / 二十五 / 二十六部」三條:清單把驗收欄掛在【部】那一列,而驗收欄逐字講的是前一部的【已知限制】
  (第二十四部那一列 = 23-9 L-1~L-6、第二十五部 = 24-9 L-1~L-7、第二十六部 = 25-9 L-1~L-7)⇒ 照驗收欄字面對那一節。
那一刻的落檔(只讀):
  C-830 / C-831 / C-832:DC\\3_過程\\封存\\落檔_202608\\C83x_實得_20260823.json(C-1322 搬進封存,DC 版本線 f7abdb9f R100)
  C-833:DC\\9_歸檔\\歷史實得_C編號\\C833_實得_20260823.json
那一刻的碼:git archive 重建(9_待刪\\032_recheck\\b09_tree_<sha>,與第 9 批共用):
  fc74882 = C-830 改前;eba42de = C-830 改後 = C-831 改前;313b295 = C-831 改後 = C-832 改前;dbffc22 = C-832 改後 = C-833 那一輪
  判定以 HEAD 為準(判法第 5 條);驗收欄明文要【該輪落檔逐格相同】/【改前改後兩份檔】的,照它對那一顆 / 那一份落檔,並在 got 裡附 HEAD 對照。
庫:5140 station.db 以 sqlite backup API 讀成複本(真庫只唯讀);備份目錄 / 共享 / TEMP 一律指到沙盒;帳號在沙盒裡自建、密碼每趟隨機、不落檔。
這批不開瀏覽器;語言表與從 html 逐字切出來的函式用 node 跑(同 C-831 / C-833 的量法)。

用法:python tools/acc_032_recheck_b10.py [--seg N ...] [--redo] [--dry]
"""
import argparse
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b04 as B4            # noqa: E402  只借 rd / sec / DC 路徑
import acc_032_recheck_b09 as B9            # noqa: E402  只借 tree / mask / func_span / sandbox_db / live_sha / verdict

DC = B4.DC
OUT = B4.OUT
BOX = B4.BOX
LIST = os.path.join(OUT, '第10批_清單.json')
RES = os.path.join(OUT, '第10批_結果.jsonl')
GAP = os.path.join(DC, '3_過程', '07_GAP.md')
XLSX = B9.XLSX
NOX = os.path.join(BOX, 'b10_不存在的規格檔.xlsx')
ARC = os.path.join(DC, '3_過程', '封存', '落檔_202608')
EV = {'C830': os.path.join(ARC, 'C830_實得_20260823.json'), 'C831': os.path.join(ARC, 'C831_實得_20260823.json'),
      'C832': os.path.join(ARC, 'C832_實得_20260823.json'),
      'C833': os.path.join(DC, '9_歸檔', '歷史實得_C編號', 'C833_實得_20260823.json')}
TOOLS = os.path.join(DC, '3_過程', '工具')
P, F, X = '過', '不合', '跑不了'
rd = B4.rd
WHY_MOMENT = '判準指向的那一刻查不到'
WHY_THING = '判準指向的東西查不到'
WHY_129 = '要碰 129(不碰 129,Jim 的規定)'
A0, B0, C1, C2 = 'fc74882', 'eba42de', '313b295', 'dbffc22'
CODES = ['err.spec.unreadable', 'err.spec.snapshot', 'err.snapshot.failed']
HTML3 = ['ie_model_edit.html', 'ie_list.html', 'review_queue.html']
SIX = ['/api/ie_model_list', '/api/model/3/ie?segment=cutting&eolr=60', '/api/model/3/ie?segment=stitching&eolr=60',
       '/api/model/3/mp_derived?eolr=60', '/api/ie_zones?segment=cutting', '/api/ie_zones?segment=stitching']


def git(*a):
    r = subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


def gitb(*a):
    r = subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True)
    return r.returncode, r.stdout


def head():
    return git('rev-parse', '--short', 'HEAD')[1].strip()


def ok(c):
    return P if c else F


def flat(s):
    return re.sub(r'\*\*|★', '', s)


def show(sha, rel):
    rc, b = gitb('show', '%s:%s' % (sha, rel))
    if rc != 0:
        raise RuntimeError('git show %s:%s 取不到' % (sha, rel))
    return b.decode('utf-8', 'replace').replace('\r\n', '\n')


def showb(sha, rel):
    rc, b = gitb('show', '%s:%s' % (sha, rel))
    if rc != 0:
        raise RuntimeError('git show %s:%s 取不到' % (sha, rel))
    return b


def prod(rel):
    return rd(os.path.join(ROOT, rel)).replace('\r\n', '\n')


def numstat(sha):
    rc, s = git('show', '--numstat', '--format=', sha)
    out = {}
    for ln in s.split('\n'):
        p = ln.split('\t')
        if len(p) == 3:
            out[p[2].replace('\\', '/')] = (p[0], p[1])
    return out


def sec(code):
    return B4.sec(code) or ''


def spec_lines():
    return rd(B4.SPEC).replace('\r\n', '\n').split('\n')


def part_block(title_part, upto):
    """從 10_SPEC 切一段:以 `## <title_part>` 開頭、到下一個 `# 第` 或 `## ` 為止(給 23-9 / 24-9 / 25-9 這種清單 sec 切不到的情形用)。"""
    L = spec_lines()
    s = None
    for i, l in enumerate(L):
        if s is None and l.startswith('## ' + title_part):
            s = i
        elif s is not None and (l.startswith('# 第') or (l.startswith('## ') and i > s)):
            return '\n'.join(L[s:i])
    return '\n'.join(L[s:]) if s is not None else ''


def gap():
    return rd(GAP).replace('\r\n', '\n')


def g79_open():
    """07_GAP 的 G-79 那一列仍在清單上:回 (列數, 那一列前 160 字, 有沒有完成記號)。"""
    rows = [l for l in gap().split('\n') if l.startswith('|') and 'G-79' in l.split('|')[1]]
    done = any(re.search(r'✅|已完成|完成\s*\|', r.split('|')[2] if len(r.split('|')) > 2 else '') for r in rows)
    return len(rows), (rows[0][:160] if rows else ''), done


def r4_wait_jim():
    """R-4 仍在 20-3 清單上 + 20-4 ① 仍標【要 Jim 決定】。"""
    s3, s4 = flat(sec('20-3')), flat(sec('20-4'))
    return ('R-4' in s3), ('要 Jim 決定' in s4)


def ev(k):
    return json.load(io.open(EV[k], encoding='utf-8'))


def ev_text(k):
    return rd(EV[k])


def sha256b(b):
    return hashlib.sha256(b).hexdigest()


def crlf(b):
    n_crlf = b.count(b'\r\n')
    return n_crlf, b.count(b'\n') - n_crlf


# ───────────────── 從 html 逐字切 JS 函式(數大括號,不比字串位置) ─────────────────
def js_func(src, sig):
    """sig 例:'async function ctxLock(' / 'function msg(' / 'const $='。回 (全文, 出現次數)。"""
    n = src.count(sig)
    i = src.find(sig)
    if i < 0:
        return '', 0
    if sig.startswith('const '):
        j = src.find('\n', i)
        return src[i:j].rstrip(), n
    j = src.find('{', i)
    depth = 0
    k = j
    instr = None
    while k < len(src):
        ch = src[k]
        if instr:
            if ch == '\\':
                k += 2
                continue
            if ch == instr:
                instr = None
        elif ch in ('"', "'", '`'):
            instr = ch
        elif ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return src[i:k + 1], n
        k += 1
    return '', n


# ───────────────── node:跑語言表 ─────────────────
I18N_JS = r'''
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const req = JSON.parse(process.argv[3]);
const store = {};
global.localStorage = {getItem: k => store[k] || null, setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; }};
const el = () => ({style: {}, setAttribute() {}, appendChild() {}, querySelectorAll: () => [], querySelector: () => null, addEventListener() {}, textContent: '', className: ''});
global.document = {head: el(), documentElement: el(), createElement: el, querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, getElementById: () => null};
global.window = global;
global.navigator = {language: 'zh-TW'};
eval(src);
const A = global.AtlasI18n;
const out = {keys: A._keys().length, has: {}, t: {}};
for (const k of req.keys || []) out.has[k] = A._keys().indexOf(k) >= 0;
for (const l of ['zh', 'en', 'vi']) {
  A.setLang(l);
  out.t[l] = {};
  for (const k of req.keys || []) out.t[l][k] = A.t(k, req.vars || {});
}
process.stdout.write(JSON.stringify(out));
'''


def i18n(sha_or_path, keys, vars_=None):
    p = sha_or_path
    if not os.path.isfile(p):
        p = os.path.join(BOX, 'b10_i18n_%s.js' % sha_or_path)
        io.open(p, 'wb').write(showb(sha_or_path, 'atlas_i18n.js'))
    jp = os.path.join(BOX, 'b10_i18n_run.js')
    io.open(jp, 'w', encoding='utf-8').write(I18N_JS)
    r = subprocess.run(['node', jp, p, json.dumps({'keys': keys, 'vars': vars_ or {}}, ensure_ascii=False)],
                       capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    if r.returncode:
        raise RuntimeError('node 語言表 rc=%s %s' % (r.returncode, r.stderr[-400:]))
    return json.loads(r.stdout)


def has_win_path(s):
    """逐字元判(C-831 ②:正規式的反斜線曾被 heredoc 吃掉而冤枉自己):有「X:\\」或「\\\\」就算。"""
    s = s or ''
    for i in range(len(s) - 2):
        if s[i].isalpha() and s[i + 1] == ':' and s[i + 2] == '\\':
            return True
    return '\\\\' in s


EXC_NAMES = ('FileNotFoundError', 'RuntimeError', 'Exception', 'Traceback', 'OSError', 'PermissionError')


def has_exc_name(s):
    return any(x in (s or '') for x in EXC_NAMES)


ASK = {'zh': '請通知管理員', 'en': 'administrator', 'vi': 'quản trị viên'}


def ends_with_ask(lang, s):
    """以【請通知管理員…】那一型收尾:最後一句(最後一個句號前那一句起)裡有那個字面。"""
    s = (s or '').strip()
    parts = [x for x in re.split(r'(?<=[。.!！])\s*', s) if x.strip()]
    tail = ' '.join(parts[-2:]) if len(parts) >= 2 else s
    return ASK[lang] in tail


# ───────────────── 子行程:在某一顆樹上、某一顆庫複本上量(HTTP 全文 / lock / sheet / 送審核准) ─────────────────
RUN = r'''
import io, json, os, sys, sqlite3, secrets, contextlib
T = sys.argv[1]
sys.path.insert(0, os.path.join(T, 'flask_backend'))
sys.path.insert(0, T)
CFG = json.loads(os.environ['B10_CFG'])
out = {}
DBP = os.environ['ATLAS_DB']
buf0 = io.StringIO()
with contextlib.redirect_stderr(buf0):
    import database as D
out['code_dir'] = os.path.dirname(os.path.abspath(D.__file__))
try:
    out['ie_excel_ok'] = D.ie_excel_ok()
except Exception as e:
    out['ie_excel_ok'] = 'EXC %s' % e
def mkuser(name, role):
    c = sqlite3.connect(DBP)
    r = c.execute("SELECT id, role FROM sys_users WHERE username=?", (name,)).fetchone()
    c.close()
    if r:
        return r
    x = D.create_user(name, name, role, secrets.token_urlsafe(18))
    c = sqlite3.connect(DBP)
    r = c.execute("SELECT id, role FROM sys_users WHERE username=?", (name,)).fetchone()
    c.close()
    return r
if CFG.get('fill_key'):
    c = sqlite3.connect(DBP)
    c.execute("UPDATE model SET model_key='B10_M'||id WHERE (model_key IS NULL OR model_key='')")
    c.commit()
    c.close()
def client(name, role):
    import app as A
    A.app.config['TESTING'] = True
    u = mkuser(name, role)
    cl = A.app.test_client()
    with cl.session_transaction() as ss:
        ss['user_id'] = u[0]; ss['username'] = name; ss['role'] = u[1]
    return cl
if CFG.get('http'):
    cl = client('b10_mgr', 'manager')
    r = {}
    for url in CFG['http']:
        rv = cl.get(url)
        b = rv.get_data(as_text=True) or ''
        r[url] = {'status': rv.status_code, 'len': len(rv.get_data() or b''), 'text': b}
    out['http'] = r
if CFG.get('sheet'):
    mid, eolr, seg = CFG['sheet']
    try:
        out['sheet'] = D.get_model_ie_sheet(mid, eolr, seg)
    except Exception as e:
        out['sheet'] = 'EXC %s: %s' % (type(e).__name__, e)
if CFG.get('lock'):
    mid, eolr, sid = CFG['lock']
    c = sqlite3.connect(DBP)
    tabs = [x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('model_ie_stage_snapshot','ie_review_cell_diff')")]
    before = {t: c.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0] for t in tabs}
    if CFG.get('break_diff') and 'ie_review_cell_diff' in tabs:
        c.execute('ALTER TABLE ie_review_cell_diff RENAME TO ie_review_cell_diff_b10gone')
    c.commit()
    c.close()
    try:
        out['lock'] = D.lock_model(mid, 'b10_mgr', eolr=eolr, stage_id=sid)
    except Exception as e:
        out['lock'] = 'EXC %s: %s' % (type(e).__name__, e)
    c = sqlite3.connect(DBP)
    tabs2 = [x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    out['帳表列數'] = {'前': before, '後': {t: (c.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0] if t in tabs2 else '表不在') for t in before}}
    c.close()
io.open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, default=str))
'''


def run(sha, tag, cfg, excel=True):
    t = B9.tree(sha)
    db = os.path.join(BOX, 'b10_run_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(db + ext):
            os.remove(db + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % B4.LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(db)
    s0.backup(d0)
    d0.close()
    s0.close()
    tmp = os.path.join(BOX, 'b10_tmp_%s' % tag)
    for d in ('bk', 'share'):
        os.makedirs(os.path.join(tmp, d), exist_ok=True)
    env = dict(os.environ, ATLAS_DB=db, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', B10_CFG=json.dumps(cfg, ensure_ascii=False),
               ATLAS_IE_SPEC_XLSX=(XLSX if excel else NOX), ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk'),
               ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share'), TEMP=tmp, TMP=tmp)
    env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    rp, op = os.path.join(BOX, 'b10_run_%s.py' % tag), os.path.join(BOX, 'b10_run_%s.json' % tag)
    io.open(rp, 'w', encoding='utf-8').write(RUN)
    if os.path.exists(op):
        os.remove(op)
    r = subprocess.run([sys.executable, rp, t, op], capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=tmp, timeout=900)
    if not os.path.exists(op):
        raise RuntimeError('子行程 %s 沒落檔 rc=%s %s' % (tag, r.returncode, r.stderr[-600:]))
    return json.load(io.open(op, encoding='utf-8'))


def body_of(src, name):
    """database.py 某支函式全文(AST 切)。"""
    return B9.func_span(src, name)[2]


# ───────────────── 136 · 23-6 ─────────────────
def seg01():
    subs = []
    R = {}
    for sha, nm in ((A0, 'A'), (B0, 'B')):
        for x, ex in (('on', True), ('off', False)):
            R[nm + '·' + x] = run(sha, 's01_%s_%s' % (nm, x), {'http': SIX}, excel=ex)
    got6 = {k: len([u for u in SIX if u in (v.get('http') or {})]) for k, v in R.items()}
    st = {k: [v['http'][u]['status'] for u in SIX] for k, v in R.items()}
    exok = {k: v.get('ie_excel_ok') for k, v in R.items()}
    E = ev('C830')
    ev6 = {k: sorted(v['routes']) == sorted(SIX) for k, v in E['http'].items()}
    subs.append(('① 量法照它自己那一句:flask test_client 打 6 條 GET(manager 登入,同一顆複本)⇒ 六條逐條打', ok(all(n == 6 for n in got6.values()) and all(ev6.values())),
                 '今天重建 A = %s(C-830 改前)/ B = %s(改後)× Excel 在 / 不在,同一顆 5140 庫複本、沙盒 manager(那一刻的 s7mgr 今天庫裡不在 ⇒ 沙盒自建 b10_mgr):四格各打到 %s 條;status %s;ie_excel_ok(被測那一支自己回)%s。'
                 '★那一刻落檔(C830_實得 http)四格 routes 逐條就是這 6 條 %s;登入 %s' % (A0, B0, got6, st, exok, ev6, E['http']['A_on']['login_as'])))
    same_on = R['A·on']['http'] == R['B·on']['http']
    same_off = R['A·off']['http'] == R['B·off']['http']
    diff_on = [u for u in SIX if R['A·on']['http'][u]['text'] != R['B·on']['http'][u]['text']]
    diff_off = [u for u in SIX if R['A·off']['http'][u]['text'] != R['B·off']['http'][u]['text']]
    evs = {u: (E['http']['A_on']['routes'][u] == E['http']['B_on']['routes'][u], E['http']['A_off']['routes'][u] == E['http']['B_off']['routes'][u]) for u in SIX}
    subs.append(('② A·on ≡ B·on(逐字)· A·off ≡ B·off(逐字)—— 四格一個字都沒有差(逐字比,不是比 bytes)', ok(same_on and same_off),
                 '今天重建(回應全文逐字比,含 status):A·on vs B·on 不同的 %s;A·off vs B·off 不同的 %s。★那一刻落檔只存摘要(status / len / keys / error_key / zones),摘要逐條相同 (on, off) %s' %
                 (diff_on, diff_off, evs)))
    u_ie = [u for u in SIX if u.startswith('/api/model/3/ie')]
    cells = {}
    for k in ('A·off', 'B·off'):
        for u in u_ie:
            h = R[k]['http'][u]
            try:
                j = json.loads(h['text'])
            except Exception:
                j = {}
            cells['%s %s' % (k, u.split('?')[1])] = (j.get('ok'), j.get('error_key'), h['len'])
    ev414 = {k: [E['http'][k]['routes'][u]['len'] for u in u_ie] for k in ('A_off', 'B_off')}
    ek_ok = all(v[0] is False and v[1] == 'err.spec.unreadable' for v in cells.values())
    subs.append(('③ (a) /api/model/<id>/ie 在 Excel 不在時入口 get_model_ie_sheet() 就先擋住(ok:false / error_key: err.spec.unreadable / 414 bytes)⇒ 現量那一格就是那個 error_key 與那個 bytes',
                 ok(ek_ok and all(x == 414 for v in ev414.values() for x in v)),
                 '今天重建 off 兩格 × 兩段 (ok, error_key, bytes)= %s(bytes 不是 414:spec_error 裡帶的是今天沙盒那一份不存在的檔路徑,路徑長度不同);★那一刻落檔四格 bytes %s' % (cells, ev414)))
    hb = show(B0, 'flask_backend/app.py')
    hh = prod('flask_backend/app.py')

    def route_body(src, path):
        m = re.search(r"@app\.route\('%s'[^\n]*\)\n(?:@[^\n]*\n)*def (\w+)\(" % re.escape(path), src)
        if not m:
            return None, None
        return m.group(1), B9.func_span(src, m.group(1))[2]
    fb, bb = route_body(hb, '/api/ie_zones')
    fh, bh = route_body(hh, '/api/ie_zones')
    three = ('get_zone_cols', 'screen_cols', '_stage_cells')
    mb = B9.mask(bb) if bb else ''
    calls_b = {f: len(re.findall(r'\b%s\s*\(' % f, mb)) for f in three + ('ie_zones_for',)}
    subs.append(('④ (b) /api/ie_zones 走 ie_zones_for() ⇒ 現查那一支 route 不叫那三支(逐行找發動詞,【提到】不算)', ok(bh is not None and calls_b.get('ie_zones_for', 0) > 0 and not any(calls_b[f] for f in three)),
                 'HEAD app.py 裡 @app.route(\'/api/ie_zones\') %s(C-835 3ff51ef「GET /api/ie_zones 收掉」)⇒ 驗收欄指名的那一支 route 現在字面找不到;'
                 '★那一刻(eba42de)那一支 = %s(),遮掉註解字串後發動詞:%s' % ('在' if bh else '不在', fb, calls_b)))
    dl = {}
    for u in ('/api/ie_model_list', '/api/model/3/mp_derived?eolr=60'):
        dl[u] = {k: R[k]['http'][u]['len'] for k in R}
    same_delta = all((R['A·on']['http'][u]['text'], R['A·off']['http'][u]['text']) == (R['B·on']['http'][u]['text'], R['B·off']['http'][u]['text']) for u in dl)
    ev_ml = {k: E['http'][k]['routes']['/api/ie_model_list']['len'] for k in E['http']}
    subs.append(('⑤ (c) /api/ie_model_list 與 /api/mp_derived on / off 之間本來就有差(1260 → 1222 bytes)而那個差 A 與 B 一模一樣(陰性對照)', ok(same_delta and ev_ml.get('A_on') == 1260 and ev_ml.get('A_off') == 1222),
                 '今天重建各格 bytes %s;A 的 (on, off) 全文 = B 的 (on, off) 全文 %s。★那一刻落檔 ie_model_list bytes %s' % (dl, same_delta, ev_ml)))
    return subs, ''


# ───────────────── 137 · 23-8 ─────────────────
def seg02():
    subs = []
    s3 = flat(sec('20-3'))
    hit = s3.count('不是另一份看起來很正常的清單')
    subs.append(('① 20-3 R-2 那一句仍在檔上 1 之 1', ok(hit >= 1), '20-3 裡【不是另一份看起來很正常的清單】命中 %d' % hit))
    h = head()
    cfg = {'gzc': [('cutting', 'ATOM')], 'screen': [('cutting', '裁斷機')], 'stage_cells': True}
    Boff, _, _, _ = B9.run(h, 'b10s02_off', cfg, excel=False)
    g, s, c = Boff.get('gzc cutting/ATOM'), Boff.get('screen cutting/裁斷機'), Boff.get('_stage_cells')
    three = (g is None, s is None, isinstance(c, str) and c.startswith('EXC'))
    subs.append(('② ①get_zone_cols() → None · ②screen_cols() → None · ③_stage_cells() → 丟例外 ⇒ 三格逐格現量', ok(all(three)),
                 'HEAD Excel 指到不存在的檔(ie_excel_ok %s):get_zone_cols(cutting, ATOM) %r / screen_cols(cutting, 裁斷機) %r / _stage_cells %s' % (Boff.get('ie_excel_ok'), g, s, str(c)[:160])))
    th = B9.tree(h)
    red = os.path.join(BOX, 'b10_red_s02')
    if os.path.isdir(red):
        B9.rmtree_force(red)
    shutil.copytree(th, red, ignore=shutil.ignore_patterns('.b09_ok'))
    dp = os.path.join(red, 'flask_backend', 'database.py')
    src = rd(dp)
    a, b, body, _ = B9.func_span(src.replace('\r\n', '\n'), 'get_zone_cols')
    guard = re.findall(r'\n( +)if not ie_excel_ok\(\):\n +return None\n', body)
    nb = re.sub(r'\n +if not ie_excel_ok\(\):\n +return None\n', '\n', body, count=1)
    src2 = src.replace('\r\n', '\n').replace(body, nb, 1)
    io.open(dp, 'w', encoding='utf-8', newline='').write(src2)
    Rr, _, _, _ = B9.run(red, 'b10s02_red', {'gzc': [('cutting', 'ATOM')], 'screen': [('cutting', '裁斷機')]}, excel=False)
    rs = Rr.get('screen cutting/裁斷機')
    n = len(rs) if isinstance(rs, list) else rs
    # 對照:同一個紅向下在那一刻的碼(eba42de)上
    red0 = os.path.join(BOX, 'b10_red_s02_eba')
    if os.path.isdir(red0):
        B9.rmtree_force(red0)
    shutil.copytree(B9.tree(B0), red0, ignore=shutil.ignore_patterns('.b09_ok'))
    dp0 = os.path.join(red0, 'flask_backend', 'database.py')
    s0 = rd(dp0).replace('\r\n', '\n')
    b0 = B9.func_span(s0, 'get_zone_cols')[2]
    nb0 = re.sub(r'\n +if not ie_excel_ok\(\):\n +return None\n', '\n', b0, count=1)
    io.open(dp0, 'w', encoding='utf-8', newline='').write(s0.replace(b0, nb0, 1))
    R0, _, _, _ = B9.run(red0, 'b10s02_red_eba', {'screen': [('cutting', '裁斷機')]}, excel=False)
    r0 = R0.get('screen cutting/裁斷機')
    n0 = (len(r0) if isinstance(r0, list) else r0, nb0 != b0)
    subs.append(('③ 一道守衛管兩支:真的把 ① 那一道拿掉再量 screen_cols() ⇒ 應得 14 欄', ok(len(guard) == 1 and n == 14),
                 '紅向樹(HEAD 複本)get_zone_cols 裡【if not ie_excel_ok(): return None】命中 %d、拿掉後 sha 變了 %s;Excel 不在:get_zone_cols(cutting, ATOM) %s 欄 / screen_cols(cutting, 裁斷機) %s 欄'
                 '(不是 None ⇒ 【一道守衛管兩支】成立,但欄數不是條文的 14);★同一個紅向下在那一刻的碼 eba42de:(screen_cols 欄數, 破壞下成功)%s' %
                 (len(guard), src2 != src.replace('\r\n', '\n'), (len(Rr.get('gzc cutting/ATOM')) if isinstance(Rr.get('gzc cutting/ATOM'), list) else Rr.get('gzc cutting/ATOM')), n, n0)))
    html = sorted(p for p in os.listdir(ROOT) if p.endswith('.html'))
    hits = {p: prod(p).count('err.spec.unreadable') for p in html}
    nz = {p: n for p, n in hits.items() if n}
    dbs = prod('flask_backend/database.py')
    lb = B9.mask(body_of(dbs, 'lock_model'))          # 遮掉註解字串:C-831 在註解裡寫了「原本是 except Exception: pass」,不能數到它
    lp = re.findall(r'except Exception:\s*\n\s*pass\b|except Exception:\s*pass\b', lb)
    subs.append(('④ R-3 兩件各查一次:23 個 html 裡 err.spec.unreadable 仍然 0 處 + 呼叫端那一行 except Exception: pass 仍在 1 之 1(grep 到 > 0 或那一行不在了 ⇒ 是別輪做的)',
                 ok(not nz and len(lp) == 1),
                 'HEAD 根目錄 html %d 個,含 err.spec.unreadable 的 %s;lock_model() 函式體內 except Exception: pass %d 處(C-831 313b295 把那一處改成收集器 _snap_errs)' % (len(html), nz, len(lp))))
    r4, wj = r4_wait_jim()
    n79, row79, done79 = g79_open()
    subs.append(('⑤ R-4 仍在清單上且仍標【等 Jim】;R-6 在 129 上開一次 /ie-edit ⇒ 量不到 · 不碰 129(G-79 仍在清單上即為其證)', X,
                 'R-4 在 20-3 %s、20-4 ① 仍標【要 Jim 決定】%s;07_GAP G-79 那一列 %d 列、帶完成記號 %s(%s)。R-6 那一半:%s' % (r4, wj, n79, done79, row79, WHY_129)))
    return subs, ''


# ───────────────── 138 · 第二十四部(驗收欄 = 23-9 L-1~L-6,C-830) ─────────────────
def shots(text):
    return len(re.findall(r'\.png|screenshot|截圖', text, re.I))


def seg03():
    subs = []
    E, T = ev('C830'), ev_text('C830')
    subs.append(('① L-1【沒有在 129 上開過,沒有開瀏覽器】:129 那一半量不到;沒開瀏覽器那一半 ⇒ 該輪落檔截圖 0 張', X,
                 'C830_實得 裡 png / screenshot / 截圖 字樣 %d 處(0 之 0);129 那一半:%s' % (shots(T), WHY_129)))
    pk = {k: (v['pick'], v.get('xmode')) for k, v in E['lock'].items()}
    mip = {k: v.get('mip_rows') for k, v in E['probe'].items()}
    iep = {k: v.get('ie_process_rows') for k, v in E['probe'].items()}
    eo = sorted(set(e for v in E['lock'].values() for e in (v['lock_ret'].get('approved_eolrs') or [])))
    good = all(v[0].get('model_id') == 3 and v[0].get('stage_id') == 2 and v[0].get('rows') == 3 for v in pk.values()) and set(mip.values()) == {5} and eo == [60]
    subs.append(('② L-2 前半【Model id=3、stage id=2、3 列、eolr=60】該輪落檔逐格相同;後半【model_ie_process 5 列】= 5;【ie_process 0 列】⇒ 量不到 · 母體是空的(不是命中 0)', ok(good),
                 'C830_實得 lock 四格 pick %s;approved_eolrs %s;probe 四格 model_ie_process 列數 %s;ie_process 列數 %s(0 列 = 沒有母體可切,記成量不到,不是命中 0)' % (pk, eo, mip, iep)))
    ns = numstat(B0)
    dbB = show(B0, 'flask_backend/database.py')
    dbA = show(A0, 'flask_backend/database.py')
    rc, df = git('diff', '-U0', A0, B0, '--', 'flask_backend/database.py')
    add_lines = [l for l in df.split('\n') if l.startswith(('+', '-')) and not l.startswith(('+++', '---'))]
    touch3 = [l for l in add_lines if ('except Exception' in l or re.search(r'get_zone_cols\(.*\)\s*or\s*\[\]', l))]
    touch3c = [l for l in touch3 if not l[1:].strip().startswith('#')]          # 註解行不算改到那一行(C-830 只在註解裡提到它們)
    dh = prod('flask_backend/database.py')
    mh = B9.mask(dh)
    lb = B9.mask(body_of(dh, 'lock_model'))
    n_pass = len(re.findall(r'except Exception:\s*\n?\s*pass\b', lb))
    n_or = len(re.findall(r'get_zone_cols\([^\n]*\)\s*or\s*\[\]', mh))
    lb0 = B9.mask(body_of(dbB, 'lock_model'))
    n_pass0 = len(re.findall(r'except Exception:\s*\n?\s*pass\b', lb0))
    n_or0 = len(re.findall(r'get_zone_cols\([^\n]*\)\s*or\s*\[\]', B9.mask(dbB)))
    subs.append(('③ L-3 / L-4:該輪 numstat 裡那三處 0 命中,且那三行現查仍在 3 之 3(少一行 ⇒ 是別輪改的)', ok(not touch3c and n_pass >= 1 and n_or >= 2),
                 'C-830 eba42de 只動 %s(numstat %s);增刪行裡提到 except Exception / get_zone_cols(...) or [] 的 %d 行、其中非註解 %d 行;'
                 '那一刻(eba42de,遮掉註解字串)lock_model() 裡 except Exception: pass %d 處、get_zone_cols(...) or [] %d 處;'
                 'HEAD(遮掉註解字串):lock_model() 裡 except Exception: pass %d 處(C-831 313b295 改成收集器 _snap_errs)、get_zone_cols(...) or [] %d 處' % (list(ns), list(ns.values()), len(touch3), len(touch3c), n_pass0, n_or0, n_pass, n_or)))
    r6 = {k: sorted(v['routes']) == sorted(SIX) for k, v in E['http'].items()}
    posts = [m for m in ('/ie_row', '/ie_rows', '/review/submit', '/review/approve') if m in json.dumps(E['http'], ensure_ascii=False)]
    lock_http = '/lock' in json.dumps(E['http'], ensure_ascii=False)
    subs.append(('④ L-5:6 之 6 逐條同名;四條 POST 在該輪落檔裡 0 筆;lock 那一條是 lock_model() 直接呼叫量的(不算進 GET 那一叢)', ok(all(r6.values()) and not posts and not lock_http and 'lock' in E),
                 'C830_實得 http 四格 routes = 23-6 那 6 條 %s;http 裡 POST 那四條字樣 %s;http 裡有 /lock %s;lock 另成一叢(lock_model() 直接呼叫)%s' % (r6, posts, lock_http, 'lock' in E)))
    n79, row79, done79 = g79_open()
    subs.append(('⑤ L-6【不得單獨上 129】⇒ 量不到 · 不碰 129;間接證:07_GAP 那一件仍在清單上 1 之 1', X,
                 '07_GAP G-79 那一列 %d 列、帶完成記號 %s;129 那一半:%s' % (n79, done79, WHY_129)))
    return subs, '本列驗收欄逐字是 23-9(C-830 的已知限制 L-1~L-6),照它對那一節'


# ───────────────── 139 · 24-1 ─────────────────
BEFORE1 = "'規格檔目前讀不到,畫面暫時不能顯示：%s' % ie_excel_error()"
AFTER1 = '規格來源目前讀不到,IE 欄位表暫時不能顯示。系統不會改用另一份欄位定義。請通知管理員把規格檔放回位置;放好之後重新整理本頁即可,不必重開系統。'
EXPR7 = 'if(r.error_key) msg(AtlasI18n.t(r.error_key, r.error_args||{}),false);'


def seg04():
    subs = []
    s = sec('24-1')
    items = re.findall(r'(?m)^([①②③④⑤⑥⑦⑧⑨])', s.split('```')[1] if '```' in s else s)
    title5 = '改了哪五處' in s.split('\n')[0]
    subs.append(('① 據實一格:標題寫【改了哪五處】而內文列到 ⑧ ⇒ 驗收按內文八條逐條驗', ok(title5 and len(items) == 8),
                 '標題含【改了哪五處】%s;內文條目 %s(%d 條)' % (title5, ''.join(items), len(items))))
    ns = numstat(C1)
    d1 = show(C1, 'flask_backend/database.py')
    d0 = show(B0, 'flask_backend/database.py')
    a_hit, b_hit = d1.count(AFTER1), d1.count(BEFORE1)
    lb = body_of(d1, 'lock_model')
    k4 = {k: ("'%s'" % k) in lb or ('"%s"' % k) in lb for k in ('snapshot_errors', 'error_key', 'notice', 'spec_error')}
    subs.append(('② ①~⑤ 在 database.py:該輪 numstat 非 0;改後那一份檔【改後】逐字 1 之 1、【改前】逐字 0 之 0;④ 四格鍵名逐鍵在 4 之 4',
                 ok(ns.get('flask_backend/database.py', ('0', '0')) != ('0', '0') and a_hit == 1 and b_hit == 0 and all(k4.values())),
                 'C-831 313b295 numstat database.py %s;313b295 database.py【改後】那一句 %d 處、【改前】那一句 %d 處(eba42de 改前那一份【改前】%d 處);lock_model() 四鍵 %s;★HEAD【改後】%d 處、lock_model() 有 notice %s' %
                 (ns.get('flask_backend/database.py'), a_hit, b_hit, d0.count(BEFORE1), k4, prod('flask_backend/database.py').count(AFTER1), ("'notice'" in body_of(prod('flask_backend/database.py'), 'lock_model')))))
    cl = B9.changelogs()
    c830 = [l for t in cl.values() for l in t.split('\n') if 'C-830' in l and ('G-79' in l or 'R-2' in l)]
    hand = sum(l.count('approve_review') for l in c830)
    here = s.count('approve_review')
    subs.append(('③ ⑤ approve_review() 是本輪自己量出來的:C-830 的交接句命中 0、本節那一段命中 1 ⇒ 兩個來源分得開', ok(bool(c830) and hand == 0 and here >= 1),
                 '08_CHANGE_LOG(現行 + 封存)C-830 那幾行 %d 行裡 approve_review %d 處;24-1 裡 approve_review %d 處' % (len(c830), hand, here)))
    J0 = i18n(B0, CODES)
    J1 = i18n(C1, CODES)
    zh_eq = J1['t']['zh']['err.spec.unreadable'] == AFTER1
    E1 = ev('C831')['screen']
    cA = sorted(set(E1[c]['i18n_key_count'] for c in ('A_on', 'A_off')))
    cB = sorted(set(E1[c]['i18n_key_count'] for c in ('B_on', 'B_off')))
    kB = {c: E1['B_off']['keys_in_table'].get(c) for c in CODES}
    kA = {c: E1['A_off']['keys_in_table'].get(c) for c in CODES}

    def present(v):
        return v is True or (isinstance(v, dict) and v.get('in_table', v.get('present')) is True)
    subs.append(('④ ⑥ 語言表 294 → 297:改前改後各數一次 ⇒ 差恰 3,三個代碼名逐個在 3 之 3;zh 欄與後端原句逐字比',
                 ok(cA == [294] and cB == [297] and J1['keys'] == 297 and all(J1['has'].values()) and not any(J0['has'].values()) and zh_eq),
                 '那一刻(C831_實得 screen)改前 %s / 改後 %s 個代碼,keys_in_table 改前 %s / 改後 %s;今天 node 跑 git 重建的語言表:eba42de %d 個(比落檔少 1 —— C-831 開場時工作樹多一個沒進版本線的代碼 opt.offlist,313b295 才一起進來;git 重建不出那一刻的工作樹)、'
                 '313b295 %d 個、三碼在 %s;313b295 err.spec.unreadable zh = 後端【改後】那一句 %s' % (cA, cB, kA, kB, J0['keys'], J1['keys'], J1['has'], zh_eq)))
    e7 = {p: show(C1, p).count(EXPR7) for p in ('ie_model_edit.html', 'ie_list.html')}
    e7b = {p: show(C1, p).count(EXPR7.replace('r.', 'j.')) for p in ('ie_model_edit.html', 'ie_list.html')}
    rq = show(C1, 'review_queue.html')
    n_ai = rq.count('AtlasI18n')
    ln_ai = [l.strip()[:90] for l in rq.split('\n') if 'AtlasI18n' in l]
    subs.append(('⑤ ⑦ 那兩份逐字含 r.error_key 那一個判斷式 2 之 2;⑧ review_queue.html【AtlasI18n 0 處】⇒ 在那一份檔(本節落款那一輪)上現查命中恰 0', ok(all(v == 1 for v in e7.values()) and n_ai == 0),
                 '313b295:%s 逐字含【%s】%s(寫成 j.error_key 的 %s);review_queue.html AtlasI18n 命中 %d 處 %s(那一處是 C-831 自己加的註解行,C-831 量表 03d 當時也數到自己)' % (list(e7), EXPR7, e7, e7b, n_ai, ln_ai)))
    E = ev('C831')
    se = (E['sheet']['B_off']['sheet'].get('spec_error') or '')
    on_screen = {p: show(C1, p).count('spec_error') for p in HTML3}
    subs.append(('⑥ 技術細節仍逐字在 spec_error(沒有上畫面):那一格逐字含原句 1 之 1、它在三個 html 裡上畫面的處數恰 0', ok('規格檔讀不到' in se and 'FileNotFoundError' in se and not any(on_screen.values())),
                 'C831_實得 sheet B_off spec_error = %r;313b295 三個 html 裡 spec_error 處數 %s' % (se[:120], on_screen)))
    return subs, ''


# ───────────────── 140 · 24-3 ─────────────────
def seg05():
    subs = []
    E = ev('C831')
    cells = ['A_on', 'A_off', 'B_on', 'B_off']
    s = flat(sec('24-3'))
    rows = [l for l in s.split('\n') if l.startswith('|') and not l.startswith('|---')][1:]
    tab = {}
    for l in rows:
        p = [x.strip() for x in l.strip('|').split('|')]
        tab[p[0]] = p[1:5]

    def norm(v):
        return str(v).replace('`', '').strip()
    got = {}
    for c in cells:
        lk = E['lock'][c]['lock_ret']
        ap = E['approve'][c]['approve_ret']
        sh = E['sheet'][c]['sheet']
        scr = E['screen'][c]
        win = None
        if 'off' in c:
            win = any(v.get('has_win_path') for v in scr['shown'].values())
        got[c] = [str(sh.get('error_key')), ('有' if win else '沒有') if win is not None else '—', str(lk.get('ok')), str(len(E['lock'][c]['lock_ret_keys'])),
                  str(lk.get('error_key')), '有整句' if lk.get('notice') else '無', str(ap.get('error_key')), '有整句' if ap.get('notice') else '無', str(scr['i18n_key_count'])]
    keys = list(tab)
    mism = []
    for i, k in enumerate(keys):
        for j, c in enumerate(cells):
            want = norm(tab[k][j])
            g = got[c][i] if i < len(got[c]) else None
            if want != g:
                mism.append((k[:24], c, want, g))
    exok = [E['lock'][c]['ie_excel_ok'] for c in cells]
    subs.append(('① 母體就是那張表:9 列 × 4 格 = 36 格逐格比,另 ie_excel_ok 4 格 ⇒ 合計 40 格', ok(len(keys) == 9 and not mism and exok == [True, False, True, False]),
                 '24-3 表 %d 列;C831_實得 對表逐格不同的 %d 格 %s;ie_excel_ok 四格 %s' % (len(keys), len(mism), mism[:8], exok)))
    subs.append(('② 【是量的不是宣稱】:ie_excel_ok 那四格要從被測那一支自己回的值撈,不得從沙盒設定反推', X,
                 'C831_實得 每格都有 ie_excel_ok 欄,但 C-831 的量測 harness(把那四格寫進落檔的那一支)不在:3_過程\\工具 只有 _c831_check.py / _c831_red.py,DC 版本線也只進過這兩支;沙盒 D:\\smartpn-c831tmp 已不在 ⇒ 撈法本身查不到;%s' % WHY_THING))
    ctl = E['control_on_A_vs_B']
    c3 = {k: (ctl[k]['n_diff'], ctl[k]['diff_keys']) for k in ('sheet', 'lock', 'approve')}
    subs.append(('③ 控制組那三格各驗兩件:差異格數恰 1、且那一格的鍵名逐字是 code_dir ⇒ 6 之 6', ok(all(v[0] == 1 and v[1] == ['/code_dir'] for v in c3.values())), 'C831_實得 control_on_A_vs_B %s' % c3))
    sk = ctl['screen']['diff_keys']
    i18n_k = [k for k in sk if k.startswith(('/i18n_key_count', '/keys_in_table/', '/t_direct/'))]
    other = [k for k in sk if k not in i18n_k]
    shown_same = E['control_screen_shown_on'].get('identical')
    subs.append(('④ screen 那一格差異 23 格逐字【全部都是語言表自己】⇒ 落在語言表那一叢 23 之 23、落在別處 0;shown A 與 B 逐字相同另 1 格', ok(ctl['screen']['n_diff'] == 23 and len(i18n_k) == 23 and not other and shown_same is True),
                 'C831_實得 screen 差異 %d 格:語言表那一叢 %d 格、別處 %s;control_screen_shown_on.identical %s' % (ctl['screen']['n_diff'], len(i18n_k), other, shown_same)))
    s1 = flat(sec('24-1'))
    m1 = re.search(r'語言表\s*(\d+)\s*→\s*(\d+)', s1)
    row = tab.get('語言表代碼數')
    subs.append(('⑤ 語言表代碼數 294 / 294 / 297 / 297 與 24-1 ⑥ 兩處記法逐字對得上', ok(bool(m1) and row and [norm(x) for x in row] == [m1.group(1), m1.group(1), m1.group(2), m1.group(2)]),
                 '24-3 那一列 %s;24-1 ⑥ %s' % (row, m1.groups() if m1 else None)))
    return subs, ''


# ───────────────── 141 · 24-5 ─────────────────
def seg06():
    subs = []
    h = head()
    J = i18n(os.path.join(ROOT, 'atlas_i18n.js'), CODES, {'why': 'x'})
    dbh = prod('flask_backend/database.py')
    import ast
    node = B9.func_span(dbh, 'get_model_ie_sheet')[3]
    back = None
    for d in ast.walk(node):          # 找 error_key = 'err.spec.unreadable' 的那一個 dict,取它 'error' 那一格(字串常數相接)
        if isinstance(d, ast.Dict):
            kv = {k.value: v for k, v in zip(d.keys, d.values) if isinstance(k, ast.Constant)}
            ek = kv.get('error_key')
            if isinstance(ek, ast.Constant) and ek.value == 'err.spec.unreadable' and isinstance(kv.get('error'), ast.Constant):
                back = kv['error'].value
    R = run(h, 's06_off', {'sheet': [3, 120, 'cutting']}, excel=False)
    so = R.get('sheet') if isinstance(R.get('sheet'), dict) else {}
    zh = J['t']['zh']['err.spec.unreadable']
    one = zh == back and so.get('error') == zh
    subs.append(('① 前一條(atlas_i18n.js 那一段 D-42:中文欄與後端原句逐字相同)⇒ 改後逐字比那一對 1 之 1', ok(one),
                 'HEAD:get_model_ie_sheet() 碼上 error 字面 %r;沙盒 Excel 不在真的回的 error %r;語言表 err.spec.unreadable zh %r ⇒ 三者逐字相同 %s' % ((back or '')[:60], (so.get('error') or '')[:60], zh[:60], one)))
    six = {}
    for l in ('zh', 'en', 'vi'):
        t = J['t'][l]['err.spec.unreadable']
        six[l] = (ends_with_ask(l, t), has_win_path(t), has_exc_name(t))
    good2 = all(v[0] and not v[1] and not v[2] for v in six.values())
    subs.append(('② 後一條(20-3 R-3:譯文要講怎麼辦)⇒ 三語各驗兩件:以【請通知管理員】那一型收尾、has_win_path 與 has_exc_name 為 False ⇒ 6 格', ok(good2),
                 'HEAD 語言表 err.spec.unreadable 三語 (收尾有那一型, has_win_path, has_exc_name) %s' % six))
    se = so.get('spec_error') or ''
    scr = {p: prod(p).count('spec_error') for p in HTML3}
    good3 = ('規格檔讀不到' in se and has_win_path(se)) and not any(scr.values())
    subs.append(('③ 技術細節整句原封不動留在 spec_error(不上畫面):那一格逐字含原句 1 之 1、三個 html 上畫面的處數恰 0', ok(good3),
                 'HEAD 沙盒 Excel 不在:spec_error %r;三個 html 裡 spec_error 處數 %s' % (se[:120], scr)))
    subs.append(('④ ①②③ 三格必須同一趟同時成立', ok(one and good2 and good3), '同一趟(HEAD %s、同一份語言表、同一顆庫複本):① %s ② %s ③ %s' % (h, one, good2, good3)))
    return subs, ''


# ───────────────── 142 · 24-7 ─────────────────
FIVE = ['flask_backend/database.py', 'atlas_i18n.js', 'ie_model_edit.html', 'ie_list.html', 'review_queue.html']


def seg07():
    subs = []
    pre = {f: crlf(showb(B0, f)) for f in FIVE}
    eol = git('ls-files', '--eol', *FIVE)[1].strip().replace('\t', ' ')
    subs.append(('① 五份檔的行尾逐份量(位元組數 CR / LF):review_queue.html 純 CRLF(179 / 0)、另四份純 LF ⇒ 10 格', X,
                 '量的是 C-831 改前那一刻【工作樹】那五份檔;版本線裡存的是正規化後的 blob(eba42de git show 位元組 (CRLF, 單獨 LF) = %s,review_queue.html 也是 0 個 CRLF),'
                 'core.autocrlf = true、ls-files --eol:%s ⇒ 那一刻工作樹的行尾重建不出來,C831_實得 只記了改後那一份(prod_files);%s' % (pre, eol, WHY_MOMENT)))
    subs.append(('② 把修補器改回第一版跑一次 ⇒ 那一份檔 numstat 應變成 179 / 179', X,
                 'C-831 的修補器不在(3_過程\\工具 只有 _c831_check.py / _c831_red.py;DC 版本線也只進過這兩支)⇒ 那一版修補器沒有東西可以改回去跑;%s' % WHY_THING))
    ns = numstat(C1).get('review_queue.html')
    subs.append(('③ 修補器逐檔記住行尾:那一份檔 numstat 恰 5 / 0、且比對那一層吃進去的是 LF 版', X,
                 'C-831 313b295 numstat review_queue.html %s(前一件 %s);後一件【比對那一層吃進去的是 LF 版】要看修補器本身,修補器不在 ⇒ %s' % (ns, ns == ('5', '0'), WHY_THING)))
    post = {f: crlf(showb(C1, f)) for f in FIVE}
    E = ev('C831')
    evp = {f: E['prod_files'].get(f.replace('/', '\\'), {}).get('crlf') for f in FIVE}
    g4a = all(evp[f] == (184 if f == 'review_queue.html' else 0) for f in FIVE)
    subs.append(('④ 收工那一格【四份 0,review_queue.html 179 → 184(+5 行)】5 份逐份現量,且 184 - 179 = 5 與 numstat 那個 5 交叉對得上', X if g4a else F,
                 '收工那一刻工作樹:C831_實得 prod_files crlf %s(四份 0、review_queue.html 184 ⇒ 5 格對得上 %s);今天 313b295 blob(正規化後)(CRLF, 單獨 LF)%s。'
                 '【184 - 179】的 179 是改前工作樹的 CR 數(見 ①,重建不出來);拿 blob 的換行數 179 去減是用【行】的尺對【CR】的尺(驗收欄自己點名不得混)⇒ 交叉那一格 %s;numstat 淨增 %d' %
                 (evp, g4a, post, WHY_MOMENT, int(ns[0]) - int(ns[1]))))
    return subs, ''


# ───────────────── 143 · 24-8 ─────────────────
def seg08():
    subs = []
    J = i18n(os.path.join(ROOT, 'atlas_i18n.js'), CODES, {'why': 'x'})
    miss = {(c, l): (J['t'][l][c].startswith('⟪') or not J['has'][c]) for c in CODES for l in ('zh', 'en', 'vi')}
    subs.append(('① 三個代碼 × 三語 = 9 格 missing 全部 False(把語言表真的跑起來量)', ok(not any(miss.values())),
                 'HEAD(node 跑 atlas_i18n.js,%d 個代碼)missing 為 True 的 %s' % (J['keys'], [k for k, v in miss.items() if v])))
    six = {}
    for l in ('zh', 'en', 'vi'):
        for c in CODES:
            t = J['t'][l][c]
            six['%s/%s' % (l, c)] = (ends_with_ask(l, t), has_win_path(t), has_exc_name(t))
    bad = {k: v for k, v in six.items() if not (v[0] and not v[1] and not v[2])}
    subs.append(('② 三語各兩件:以【請通知管理員】那一型收尾、has_win_path 與 has_exc_name 為 False', ok(not bad),
                 'HEAD 三碼 × 三語 (收尾有那一型, has_win_path, has_exc_name) 不合的 %s;全部 %s' % (bad, six)))
    ed0 = show(B0, 'ie_model_edit.html')
    lf = ed0.count('st.loadfail')
    d0 = show(B0, 'flask_backend/database.py')
    pre_ek = len(re.findall(r"'error_key'|'notice'", body_of(d0, 'lock_model') + body_of(d0, 'approve_review')))
    E = ev('C831')
    post = (E['lock']['B_off']['lock_ret'].get('error_key'), bool(E['lock']['B_off']['lock_ret'].get('notice')))
    callers = {'ie_model_edit.html': show(C1, 'ie_model_edit.html').count(EXPR7), 'ie_list.html': show(C1, 'ie_list.html').count(EXPR7.replace('r.', 'j.')) + show(C1, 'ie_list.html').count(EXPR7),
               'review_queue.html': show(C1, 'review_queue.html').count('j.notice')}
    subs.append(('③ 兩條路分開驗:頁面載入那一條(st.loadfail 那一段改之前就在 1 之 1 + 譯文那一格);通過那一刻那一條(改前相關字面 0 之 0、改後 error_key 與 notice 兩格有值、三個呼叫端逐支接住 3 之 3)',
                 ok(lf >= 1 and not miss[('err.spec.unreadable', 'en')] and pre_ek == 0 and post[0] and post[1] and all(v >= 1 for v in callers.values())),
                 'eba42de ie_model_edit.html st.loadfail %d 處;eba42de lock_model() + approve_review() 裡 error_key / notice 字面 %d 處;C831_實得 lock B_off (error_key, 有 notice) %s;313b295 三個呼叫端接住處數 %s' % (lf, pre_ek, post, callers)))
    r4, wj = r4_wait_jim()
    n79, row79, done79 = g79_open()
    subs.append(('④ 不得寫成 G-79 收掉了:R-4 仍在清單上且仍標【等 Jim】;R-6 量不到 · 不碰 129;間接證 07_GAP G-79 仍在清單上 1 之 1', X,
                 'R-4 在 20-3 %s、20-4 ① 仍標【要 Jim 決定】%s;07_GAP G-79 %d 列、帶完成記號 %s;R-6:%s' % (r4, wj, n79, done79, WHY_129)))
    return subs, ''


# ───────────────── 144 · 第二十五部(驗收欄 = 24-9 L-1~L-7,C-831) ─────────────────
def seg09():
    subs = []
    E, T = ev('C831'), ev_text('C831')
    reach = [(sec_, c) for sec_ in ('lock', 'approve') for c, v in E[sec_].items()
             if (v.get('lock_ret') or v.get('approve_ret') or {}).get('error_key') == 'err.snapshot.failed']
    subs.append(('① L-4 據實一格:驗的是本節落款那一輪 —— 四格裡走到 err.snapshot.failed 的 0 之 0', ok(not reach), 'C831_實得 lock / approve 八格裡 error_key = err.snapshot.failed 的 %s' % reach))
    ed1 = show(C1, 'ie_model_edit.html')
    fn, n = js_func(ed1, 'function errText(')
    lens = sorted(set(v.get('errtext_src_len') for v in E['screen'].values()))
    grid = len(re.findall(r'browser|playwright|chrome', T, re.I))
    subs.append(('② L-1:該輪落檔截圖 0 張;errText() 切出來那一段與檔上那一段逐字相同 1 之 1;接到真的 grid 上那一段該輪真畫面 0 趟', ok(shots(T) == 0 and n == 1 and [len(fn)] == lens and grid == 0),
                 'C831_實得 截圖字樣 %d;313b295 ie_model_edit.html errText() 出現 %d 處、切出 %d 字元,落檔 errtext_src_len %s;落檔裡瀏覽器字樣 %d' % (shots(T), n, len(fn), lens, grid)))
    ns = numstat(C1)
    ex = {k: len(re.findall(k, T)) for k in ('ctxLock', r'approve\(')}
    subs.append(('③ L-2:ie_list.html 與 review_queue.html 的 numstat 非 0、而該輪落檔裡那兩支被執行過的紀錄 0 筆', ok(ns.get('ie_list.html', ('0', '0')) != ('0', '0') and ns.get('review_queue.html', ('0', '0')) != ('0', '0') and not any(ex.values())),
                 '313b295 numstat ie_list.html %s / review_queue.html %s;C831_實得 裡 ctxLock / approve( 字樣 %s' % (ns.get('ie_list.html'), ns.get('review_queue.html'), ex)))
    picks = {('%s/%s' % (s_, c)): (v.get('pick') or v.get('seed')) for s_ in ('lock', 'sheet') for c, v in E[s_].items()}
    mip = re.findall(r'"mip_rows":\s*(\d+)', T)
    subs.append(('④ L-3:一顆 Model、一個 stage、這一台 model_ie_process 5 列 ⇒ 該輪落檔逐格相同;129 那一半量不到', X,
                 'C831_實得 pick %s;落檔裡 model_ie_process 總列數欄(mip_rows)%s(C-831 落檔沒有記這一台總列數 ⇒ 【5 列】那一格在該輪落檔裡查不到,%s);129 那一半:%s' % (picks, mip or '沒有', WHY_THING, WHY_129)))
    zh = i18n(C1, ['err.spec.snapshot'])['t']['zh']['err.spec.snapshot']
    nt = E['lock']['B_off']['lock_ret'].get('notice')
    mech = len(numstat(C1)) and ('flask_backend/tests/test_c832_wording_single_source.py' in git('ls-tree', '-r', '--name-only', C1)[1])
    subs.append(('⑤ L-5:兩處逐字相同 1 之 1、而擋著它分岔的機制命中 0 之 0(驗的是本節那一刻的 0)', ok(nt == zh and not mech),
                 'C831_實得 lock B_off notice 與 313b295 語言表 err.spec.snapshot zh 逐字相同 %s;313b295 樹上 test_c832_wording_single_source.py 在 %s(C-832 dbffc22 才新增)' % (nt == zh, bool(mech))))
    L = E['lock']['B_off']
    six = (L['lock_ret'].get('ok') is True, L.get('diff_rows') == 0, L.get('snap_before') == len(L.get('snap_after') or []))
    subs.append(('⑥ L-6:ok 為 True、兩張帳表列數與呼叫前相同(與 24-4 ③ 同一把尺);L-7 沒有在 129 上開過 ⇒ 量不到', X,
                 'C831_實得 lock B_off ok True %s / ie_review_cell_diff 增列 diff_rows = 0 %s / snapshot 前 %s 後 %s 筆 %s;L-7:%s' % (six[0], six[1], L.get('snap_before'), len(L.get('snap_after') or []), six[2], WHY_129)))
    return subs, '本列驗收欄逐字是 24-9(C-831 的已知限制 L-1~L-7),照它對那一節'


# ───────────────── 145 · 25-1 ─────────────────
TESTF = 'flask_backend/tests/test_c832_wording_single_source.py'


def seg10():
    subs = []
    ns = numstat(C2)
    want = {'atlas_i18n.js': ('6', '0'), 'flask_backend/database.py': ('9', '6'), 'review_queue.html': ('19', '2')}
    tf = ns.get(TESTF)
    g1 = all(ns.get(k) == v for k, v in want.items()) and tf is not None and tf[1] == '0' and git('show', '--diff-filter=A', '--name-only', '--format=', C2)[1].strip().replace('\\', '/') == TESTF
    subs.append(('① 母體與鑰匙:產品庫 commit dbffc22(寫死,不現讀分支頭)上逐份 numstat 四列逐格比(6/0、9/6、19/2、新增那一支)⇒ 8 格', ok(g1),
                 'git show --numstat dbffc22:%s;新增(diff-filter=A)的那一支 %s' % (ns, git('show', '--diff-filter=A', '--name-only', '--format=', C2)[1].strip())))
    subs.append(('② 那一顆 commit 的檔清單恰那四份 ⇒ 4 之 4,第五份出現就是不合', ok(sorted(ns) == sorted(list(want) + [TESTF])), 'dbffc22 檔清單 %s' % sorted(ns)))
    J1, J2 = i18n(C1, ['dlg.approved_partial.t']), i18n(C2, ['dlg.approved_partial.t'])
    three = {l: (J2['t'][l]['dlg.approved_partial.t'], not J2['t'][l]['dlg.approved_partial.t'].startswith('⟪')) for l in ('zh', 'en', 'vi')}
    subs.append(('③ 語言表 297 → 298:代碼數差恰 1、那一個代碼三語各在 ⇒ 4 格;297 這個起點與 24-1 ⑥ 交叉對得上', ok(J1['keys'] == 297 and J2['keys'] == 298 and all(v[1] for v in three.values()) and not J1['has']['dlg.approved_partial.t']),
                 '(node)313b295 %d 個(24-1 ⑥ 的 297)、dbffc22 %d 個;dlg.approved_partial.t 三語 %s' % (J1['keys'], J2['keys'], three)))
    rq = show(C2, 'review_queue.html')
    tag = re.findall(r'<script src="([^"]*atlas_i18n\.js[^"]*)"', rq)
    warn = [l.strip()[:80] for l in rq.split('\n') if 'atlas_dialog.js' in l and '相對路徑' in l]
    t = B9.tree(C2)
    red = os.path.join(BOX, 'b10_red_s10')
    if os.path.isdir(red):
        B9.rmtree_force(red)
    shutil.copytree(t, red, ignore=shutil.ignore_patterns('.b09_ok'))
    rp = os.path.join(red, 'review_queue.html')
    raw = open(rp, 'rb').read()
    raw2 = raw.replace(b'<script src="/atlas_i18n.js', b'<script src="atlas_i18n.js', 1)

    def pyt(root):
        r = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', os.path.join('tests', os.path.basename(TESTF))], cwd=os.path.join(root, 'flask_backend'),
                           capture_output=True, encoding='utf-8', errors='replace', timeout=600, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
        return r.returncode, (r.stdout.strip().split('\n') or [''])[-1]
    base = pyt(red)
    open(rp, 'wb').write(raw2)
    redr = pyt(red)
    subs.append(('④ 改後那一行以斜線起頭 1 之 1、把它改成相對路徑跑一次應翻紅;atlas_dialog.js 上面那一行註解(記過這個坑)現查在 1 之 1', ok(len(tag) == 1 and tag[0].startswith('/') and base[0] == 0 and redr[0] != 0 and raw2 != raw and len(warn) >= 1),
                 'dbffc22 review_queue.html atlas_i18n.js 那一行 src %s;記坑那一行註解 %s;紅向樹(dbffc22 複本)跑 %s:基線 rc %s「%s」→ 改成相對路徑(破壞下成功 %s)rc %s「%s」' % (tag, warn, os.path.basename(TESTF), base[0], base[1], raw2 != raw, redr[0], redr[1])))
    d2 = show(C2, 'flask_backend/database.py')

    def code_notice(body):
        return len([l for l in body.split('\n') if 'notice' in l and not l.strip().startswith('#')])
    n2 = {f: code_notice(body_of(d2, f)) for f in ('lock_model', 'approve_review')}
    nh = {f: code_notice(body_of(prod('flask_backend/database.py'), f)) for f in ('lock_model', 'approve_review')}
    r3 = [x for x in ev('C832')['red_tree'] if x.get('id') == 'R3']
    subs.append(('⑤ ② ③ 兩處不再產 notice、轉發清單拿掉 notice:改後那兩支碼裡 notice 命中 0 之 0(註解行不算);由 25-7 R3 那一案咬', ok(not any(n2.values())),
                 'dbffc22 非註解行含 notice:%s;HEAD %s;C832_實得 紅向 R3 %s' % (n2, nh, [(x.get('id'), x.get('got_red'), x.get('pass')) for x in r3])))
    return subs, ''


# ───────────────── 146 · 25-6 ─────────────────
LOCK_SEED = r'''
'''


def seg11():
    subs = []
    h = head()
    c = sqlite3.connect('file:%s?mode=ro' % B4.LIVE.replace('\\', '/'), uri=True)
    pick = c.execute("SELECT model_id, stage_id, eolr FROM model_ie_process GROUP BY model_id, stage_id, eolr ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
    c.close()
    Roff = run(h, 's11_off', {'lock': list(pick[:1]) + [pick[2], pick[1]], 'fill_key': True}, excel=False)
    Rb3 = run(h, 's11_b3', {'lock': list(pick[:1]) + [pick[2], pick[1]], 'fill_key': True, 'break_diff': True}, excel=True)

    def cjk_cells(d):
        out = []
        if not isinstance(d, dict):
            return ['(不是 dict)']
        for k, v in d.items():
            if k in ('spec_error', 'snapshot_errors'):
                continue
            if isinstance(v, str) and re.search(r'[\u4e00-\u9fff]', v):
                out.append(k)
        return out
    r1 = {}
    for nm, R in (('off_b0', Roff), ('on_b3', Rb3)):
        L = R.get('lock')
        r1[nm] = {'keys': sorted(L) if isinstance(L, dict) else str(L)[:200], '中文原句格': cjk_cells(L), 'error_key': (L or {}).get('error_key') if isinstance(L, dict) else None,
                  'error_args 在': isinstance(L, dict) and 'error_args' in L}
    # 先斷言 X 真的發生:on_b3 那一格只把 ie_review_cell_diff 改名,沒有造出【有一格改過 + 一筆待審】(C-833 b3 的破壞是三件一起)⇒ error_key 沒出來就不計
    valid = {k: v for k, v in r1.items() if v['error_key']}
    g1 = bool(valid) and all(v['中文原句格'] == [] and v['error_args 在'] for v in valid.values())
    R3 = [x for x in ev('C832')['red_tree'] if x.get('id') == 'R3']
    subs.append(('① R-1:後端回的那一包裡【已經翻好的中文原句】那種格命中 0、而 error_key 與 error_args 兩格在 ⇒ 3 之 3;由 25-7 R3 那一案證它翻得動', ok(g1),
                 'HEAD 沙盒 lock_model(model %s, eolr %s, stage %s):%s;計入判定的格 %s(on_b3 那一格破壞沒造出失敗條件、error_key 為空 ⇒ 不計);C832_實得 紅向 R3 %s;★C833_實得 off_b0 那一包 error_args = %s' %
                 (pick[0], pick[2], pick[1], r1, sorted(valid), [(x.get('id'), x.get('got_red'), x.get('pass')) for x in R3], ev('C833')['lock']['off_b0'].get('error_args'))))
    html = sorted(p for p in os.listdir(ROOT) if p.endswith('.html'))
    shows = [p for p in html if re.search(r'\.error_key\b', prod(p))]
    per = {}
    for p in shows:
        s = prod(p)
        tags = re.findall(r'<script src="([^"]*atlas_i18n\.js[^"]*)"', s)
        per[p] = (bool(tags), all(t.startswith('/') for t in tags) if tags else False)
    R4 = [x for x in ev('C832')['red_tree'] if x.get('id') == 'R4']
    subs.append(('② R-2:母體先切出【會顯示錯誤的頁】那一叢,再逐頁驗兩件:有載語言表、那一行以斜線起頭;由 25-7 R4 那一案咬', ok(bool(shows) and all(a and b for a, b in per.values())),
                 'HEAD 根目錄 html %d 個,會讀後端 .error_key 顯示錯誤的 %d 頁 → (有載語言表, 斜線起頭) %s;C832_實得 紅向 R4 %s' % (len(html), len(shows), per, [(x.get('id'), x.get('got_red'), x.get('pass')) for x in R4])))
    rq = prod('review_queue.html')
    i = rq.find('if(!window.AtlasI18n)')
    stub = ''
    if i >= 0:
        j = rq.find('\n}', i)
        stub = rq[i:j + 2]
    jp = os.path.join(BOX, 'b10_stub.js')
    io.open(jp, 'w', encoding='utf-8').write('global.window=global;\n' + stub + '\nprocess.stdout.write(JSON.stringify({r: window.AtlasI18n.t("err.spec.snapshot")}));')
    r = subprocess.run(['node', jp], capture_output=True, encoding='utf-8', errors='replace', timeout=60)
    try:
        got = json.loads(r.stdout)['r']
    except Exception:
        got = 'node rc=%s %s' % (r.returncode, r.stderr[-200:])
    R5 = [x for x in ev('C832')['red_tree'] if x.get('id') == 'R5']
    subs.append(('③ R-3:語言表載不到時 t() 回被雙尖括號包住的 key ⇒ 正面比出那個 key 出現在回的字串裡;由 25-7 R5 那一案咬', ok(isinstance(got, str) and 'err.spec.snapshot' in got and got.startswith('⟪')),
                 'HEAD review_queue.html 載不到時的退路(%d 字元,逐字切出來)在 node 跑 t("err.spec.snapshot") = %r;C832_實得 紅向 R5 %s' % (len(stub), got, [(x.get('id'), x.get('got_red'), x.get('pass')) for x in R5])))
    tsrc = prod(TESTF)
    t1 = 'T-1' in tsrc
    rr = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', os.path.join('tests', os.path.basename(TESTF))], cwd=os.path.join(B9.tree(h), 'flask_backend'),
                        capture_output=True, encoding='utf-8', errors='replace', timeout=600, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    R2 = [x for x in ev('C832')['red_tree'] if x.get('id') in ('R1', 'R2')]
    r2ok = any(x.get('id') == 'R2' and any('test_1' in g for g in (x.get('got_red') or [])) for x in R2)
    subs.append(('④ R-4:那一支在、那一條 id 叫 T-1、由 25-7 R2 那一案(語言表那一句動一個字 ⇒ T-1 翻紅)證它翻得動 ⇒ 3 之 3', ok(os.path.exists(os.path.join(ROOT, TESTF)) and t1 and r2ok),
                 'HEAD %s 在 %s、含 T-1 %s;HEAD 樹複本上跑一次 rc %s「%s」;C832_實得 紅向 R1 / R2 %s' % (TESTF, os.path.exists(os.path.join(ROOT, TESTF)), t1, rr.returncode, (rr.stdout.strip().split('\n') or [''])[-1],
                                                                                 [(x.get('id'), x.get('got_red'), x.get('pass')) for x in R2])))
    tl = re.findall(r'AtlasDialog\.alert\(\{title:([^,]+),', rq)
    R6 = [x for x in ev('C832')['red_tree'] if x.get('id') == 'R6']
    subs.append(('⑤ R-5:對話框的標題也走語言表 1 之 1;由 25-7 R6 那一案咬', ok(bool(tl) and all('AtlasI18n.t(' in x for x in tl)),
                 'HEAD review_queue.html AtlasDialog.alert 的 title %s;C832_實得 紅向 R6 %s' % (tl, [(x.get('id'), x.get('got_red'), x.get('pass')) for x in R6])))
    return subs, ''


# ───────────────── 147 · 第二十六部(驗收欄 = 25-9 L-1~L-7,C-832) ─────────────────
def seg12():
    subs = []
    E, T = ev('C832'), ev_text('C832')
    stub = len(re.findall(r'替身|stub|fake', T, re.I))
    subs.append(('① L-1:該輪落檔截圖 0 張,且【AtlasDialog.alert 本身是替身】現查在該輪量表裡仍是替身 1 之 1', X,
                 'C832_實得 截圖字樣 %d;落檔裡替身 / stub 字樣 %d 處;C-832 的螢幕量測 harness 不在(3_過程\\工具 只有 _c832_check.py / _c832_red.py)⇒【AtlasDialog.alert 是替身】那一格在量表裡查不到,%s' % (shots(T), stub, WHY_THING)))
    route = [k for k in re.findall(r'"([^"]*route[^"]*)"', T)]
    subs.append(('② L-2:驗的是本節落款那一刻它確實只是推論(不是現在還沒量)', ok(not route and '/atlas_i18n.js' not in json.dumps(E.get('screen', {}), ensure_ascii=False).replace('has_i18n_script_tag', '')),
                 'C832_實得 裡 route 量測鍵 %s;(26-7 / C-833 那一輪才在 5140 量到 200:C833_實得 live.route_atlas_i18n_status = %s)' % (route, ev('C833')['live'].get('route_atlas_i18n_status'))))
    s249 = part_block('24-9', None)
    four = {k: bool(re.search(r'(?m)^%s ' % k, s249)) for k in ('L-1', 'L-3', 'L-6', 'L-7')}
    l4 = [l for l in s249.split('\n') if l.startswith('L-4')]
    s259 = part_block('25-9', None)
    gone = 'L-4 收掉了' in flat(s259)
    subs.append(('③ L-3:那四條(24-9 L-1 / L-3 / L-6 / L-7)逐條現查仍在 4 之 4;【收掉了】那一半拿 24-9 那一節現查', ok(all(four.values())),
                 '24-9 %s;24-9 L-4 那一行仍寫 %r(沒有標收掉);25-9 寫【L-4 收掉了】%s ⇒ 兩節對 L-4 的說法不同,照驗收欄是誰後來改過、不是本節寫錯' % (four, l4[0][:60] if l4 else None, gone)))
    n79, row79, done79 = g79_open()
    subs.append(('④ L-5 / L-6 ⇒ 量不到 · 不碰 129;間接證 07_GAP G-79 仍在清單上 1 之 1', X, '07_GAP G-79 %d 列、帶完成記號 %s;%s' % (n79, done79, WHY_129)))
    import ast
    tsrc = prod(TESTF)
    tr = ast.parse(tsrc)
    imps = sorted(set((n.names[0].name if isinstance(n, ast.Import) else (n.module or '')) for n in ast.walk(tr) if isinstance(n, (ast.Import, ast.ImportFrom))))
    bad = [m for m in imps if m.split('.')[0] in ('database', 'app', 'requests', 'subprocess', 'flask', 'urllib', 'socket', 'sqlite3')]
    subs.append(('⑤ L-7:那一支現查真的只讀檔比字串 1 之 1(不得拿它那個綠去頂替真畫面那一關)', ok(not bad),
                 'HEAD %s import(AST)%s;碰到產品碼 / 網路 / 子行程 / 庫的 %s' % (TESTF, imps, bad)))
    return subs, '本列驗收欄逐字是 25-9(C-832 的已知限制 L-1~L-7),照它對那一節'


# ───────────────── 148 · 26-2 ─────────────────
def seg13():
    subs = []
    E = ev('C833')
    h = E['harness_sha']
    present = {k: os.path.exists(os.path.join(TOOLS, k)) for k in h}
    subs.append(('① _c833_setup.py:那道斷言在 1 之 1、三顆複本 inode / 路徑與本尊不同、本尊 sha 刀前 = 刀後', X,
                 '落檔記了 harness sha %s;那幾支今天在 3_過程\\工具 %s、DC 版本線從來沒進過(git log --all 0 筆)、沙盒 D:\\smartpn-c833tmp 已不在 ⇒ 斷言與複本路徑查不到(%s);'
                 '本尊那一半:C833_實得 live.station_db_sha256 %s… = C830_實得 anchors %s…(同一顆,851,968 bytes)' %
                 (sorted(h), present, WHY_THING, E['live']['station_db_sha256'][:12], ev('C830')['anchors']['station_db_sha256'][:12])))
    subs.append(('② _c833_lock.py 沙盒閂真的翻得動(餵不含 c833tmp 的路徑要停下)', X, '_c833_lock.py 不在(同上)⇒ 那道閂沒有東西可以餵;%s' % WHY_THING))
    il = show(C2, 'ie_list.html')
    fn, n = js_func(il, 'async function ctxLock(')
    same = fn == E['screen']['fn_src']
    hd = fn.startswith('async function ctxLock(mid){') and fn.endswith('}')
    fnh, nh = js_func(prod('ie_list.html'), 'async function ctxLock(')
    subs.append(('③ 切出來那一段 = 671 個字元逐字相同,且【只有一處】;另證切出來的那一段真的是 ctxLock()(頭尾逐字)', ok(len(fn) == 671 and same and n == 1 and hd),
                 'dbffc22 ie_list.html(C-833 那一輪的產品 HEAD)數大括號切 ctxLock():出現 %d 處、%d 字元、與 C833_實得 screen.fn_src 逐字相同 %s、頭尾 %s;★HEAD ie_list.html ctxLock() %d 處、%d 字元' % (n, len(fn), same, hd, nh, len(fnh))))
    m, _ = js_func(il, 'function msg(')
    dl, _ = js_func(il, 'const $=')
    la, _ = js_func(il, 'async function loadAll(')
    sl = E['dom']['src_len']
    real = {'msg': (len(m), sl['msg'], m == E['dom']['src_msg']), '$': (len(dl), sl['dollar']), 'loadAll': (len(la), sl['loadAll'])}
    subs.append(('④ msg() / $() / loadAll() 逐支是真碼 3 之 3;替身恰三個(AtlasDialog.confirm / api / loadAll),loadAll 在兩支 harness 上一支替身一支真碼', X,
                 'dbffc22 ie_list.html 切出來的(長度, 落檔長度[, 逐字相同]):%s;替身清單在 _c833_screen.js / _c833_dom.js 裡,那兩支不在 ⇒ 【恰三個】與【兩支不得混成一格】查不到,%s' % (real, WHY_THING)))
    J = i18n(C2, [])
    s2 = sha256b(showb(C2, 'atlas_i18n.js'))
    subs.append(('⑤ 接上去的語言表 = 產品那一份 298 個代碼,且真的是產品樹那一份(sha 逐位元)⇒ 2 之 2', ok(J['keys'] == 298 and E['screen']['i18n_key_count'] == 298 and s2 == E['live']['sha_atlas_i18n.js']),
                 '(node)dbffc22 atlas_i18n.js %d 個代碼、落檔 i18n_key_count %s;dbffc22 那一份 sha256 %s… = 落檔 live.sha_atlas_i18n.js %s… %s' % (J['keys'], E['screen']['i18n_key_count'], s2[:16], E['live']['sha_atlas_i18n.js'][:16], s2 == E['live']['sha_atlas_i18n.js'])))
    return subs, ''


# ───────────────── 149 · 26-3 ─────────────────
def seg14():
    subs = []
    E = ev('C833')
    L = E['lock']
    s = flat(sec('26-3'))
    want = {'off_b0': ('off', 0, True, 'err.spec.snapshot', False), 'on_b0': ('on', 0, True, None, False), 'on_b3': ('on', 3, True, 'err.snapshot.failed', False)}
    got = {k: (L[k]['xmode'], L[k]['brk'], L[k]['ok'], L[k]['error_key'], L[k]['has_notice']) for k in want}
    txt_ok = all(re.search(r'(?m)^%s\s' % k, s.split('```')[1]) for k in want) if '```' in s else False
    subs.append(('① 三格 × 五欄逐格對落檔 ⇒ 15 格;off_b0 err.spec.snapshot、on_b3 err.snapshot.failed、on_b0 沒有(成功)', ok(got == want and txt_ok),
                 'C833_實得 lock (Excel, 破壞, ok, error_key, 有 notice):%s;26-3 表三列都在 %s' % (got, txt_ok)))
    pn = E['live'].get('prod_numstat_watched')
    same_head = E['live'].get('prod_head') == E['base_prod']
    subs.append(('② 三包都 ok:True 不是本輪改的是量到的:該輪 numstat 對那一層 0 命中 + 三格 ok 逐格 True ⇒ 兩格都要', ok(pn == '' and same_head and all(L[k]['ok'] is True for k in want)),
                 'C833_實得 live.prod_numstat_watched %r(空)、開場 base_prod = 收工 prod_head %s;三格 ok %s' % (pn, same_head, [L[k]['ok'] for k in want])))
    ck = rd(os.path.join(TOOLS, '_c833_check.py'))
    has01d = "def c01d" in ck and '01d' in ck
    pre = ev('C832')['lock_cells']
    pre_on = {k: v['has_notice'] for k, v in pre.items() if k.startswith('A_') and v['error_key']}
    subs.append(('③ 三格 notice 逐格為空 3 之 3,用它自己點名的那一條量表 01d;而且要證改前那一版上它在', ok(all(not L[k]['has_notice'] and L[k]['notice'] is None for k in want) and has01d and pre_on and all(pre_on.values())),
                 'C833_實得 三格 notice %s;3_過程\\工具\\_c833_check.py 有 01d %s;改前(C832_實得 A 格 = 313b295,error_key 有值那幾格)有 notice %s' % ([L[k]['notice'] for k in want], has01d, pre_on)))
    se = L['off_b0']['lock_ret'].get('spec_error') or ''
    cells = E['screen']['cells']
    wp = [k for k, v in cells.items() if isinstance(v.get('shown'), dict) and v['shown'].get('has_win_path')]
    n15 = len([k for k, v in cells.items() if isinstance(v.get('shown'), dict) and not k.startswith('nomodel')])
    subs.append(('④ off_b0 那一包的 spec_error 有 Windows 路徑(分母)+ 26-4 那一條為 0 ⇒ 兩節一起驗', ok(has_win_path(se) and 'FileNotFoundError' in se and not wp),
                 'C833_實得 off_b0 spec_error %r(有 Windows 路徑 %s);螢幕格 shown.has_win_path 為 True 的 %s(有 shown 的格 %d,扣掉沒選 Model 那三格)' % (se[:90], has_win_path(se), wp, n15)))
    return subs, ''


# ───────────────── 150 · 26-5 ─────────────────
def seg15():
    subs = []
    E = ev('C833')
    C = E['screen']['cells']
    L3 = ['zh', 'en', 'vi']
    lock = lambda v: [a for a in v['api_calls'] if a.get('path') == '/api/model/3/lock' and a.get('method') == 'POST']
    can = {l: (len(C['cancel_' + l]['api_calls']), C['cancel_' + l]['msg_count'], C['cancel_' + l]['loadAll_calls']) for l in L3}
    real = {('%s_%s' % (k, l)): len(lock(C['%s_%s' % (k, l)])) for k in ('off_b0', 'on_b0', 'on_b3') for l in L3}
    subs.append(('① 取消那三格(API 0 次、話 0 句、loadAll 0 次)⇒ 9 格;對照組:真的按下去那九格恰打 1 次', ok(all(v == (0, 0, 0) for v in can.values()) and all(v == 1 for v in real.values())),
                 'C833_實得 取消 (API, 話, loadAll) %s;按下去那九格 POST /api/model/3/lock 次數 %s' % (can, real)))
    nom = {l: (len(C['nomodel_' + l]['api_calls']), C['nomodel_' + l]['msg_count'], (C['nomodel_' + l]['shown'] or {}).get('ok')) for l in L3}
    fn = E['screen']['fn_src'].split('\n')
    first = fn[1].strip() if len(fn) > 1 else ''
    subs.append(('② 沒有選 Model 那三格(API 0 次、話 1 句、旗標是紅的)⇒ 9 格;第一行那一道 if(!mid) 現查在 1 之 1', ok(all(v == (0, 1, False) for v in nom.values()) and first.startswith('if(!mid)')),
                 'C833_實得 沒選 Model (API, 話, ok 旗標)%s(ok False = 紅);ctxLock() 第一行 %r' % (nom, first[:60])))
    other = {k: [a for a in C[k]['api_calls'] if a not in lock(C[k])] for k in real}
    subs.append(('③ 真的按下去那九格恰打 1 次 POST /api/model/3/lock(不是 2 次、不是 0 次)⇒ 9 格逐格恰 1;兩個反例各驗一次', ok(all(v == 1 for v in real.values())),
                 'C833_實得 九格次數 %s(0 次的 %d 格、2 次以上的 %d 格);其他 api 呼叫 %s' % (real, sum(1 for v in real.values() if v == 0), sum(1 for v in real.values() if v >= 2), {k: v for k, v in other.items() if v})))
    af = {l: ((C['apifail_' + l]['shown'] or {}).get('ok'), C['apifail_' + l]['loadAll_calls']) for l in L3}
    subs.append(('④ API 丟例外那三格(話是紅的、loadAll 0 次)⇒ 6 格', ok(all(v == (False, 0) for v in af.values())), 'C833_實得 apifail (ok 旗標, loadAll)%s' % af))
    il = prod('ie_list.html')
    i = il.find('效力在**後端**')
    near = il[i:i + 200] if i >= 0 else ''
    c0 = show(C2, 'ie_list.html')
    j = c0.find('效力在**後端**')
    near0 = c0[j:j + 200] if j >= 0 else ''
    hit = ('繞過畫面直打 API 一樣被擋' in near)
    subs.append(('⑤ 本節自己劃的邊界:ie_list.html 那一條註解(效力在後端,繞過畫面直打 API 一樣被擋)現查在 1 之 1;後端那一道標沒有量', ok(hit),
                 'HEAD ie_list.html【效力在**後端**】起 200 字內有【繞過畫面直打 API 一樣被擋】%s(位置 L%s);dbffc22 那一刻 L%s 同句 %s。後端那一道:本節自己寫明沒有量,本格不把它讀成驗過' %
                 (hit, il[:i].count('\n') + 1 if i >= 0 else None, c0[:j].count('\n') + 1 if j >= 0 else None, '繞過畫面直打 API 一樣被擋' in near0)))
    return subs, ''


SEGS = {i: f for i, f in enumerate([seg01, seg02, seg03, seg04, seg05, seg06, seg07, seg08, seg09, seg10,
                                    seg11, seg12, seg13, seg14, seg15], 1)}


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
    ls0 = B9.live_sha()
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
            subs, note = [('檢查程式', '程式錯', '%s: %s | %s' % (type(e).__name__, str(e)[:300], traceback.format_exc()[-900:]))], ''
        v = B9.verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2] if isinstance(s[2], str) else json.dumps(s[2], ensure_ascii=False, default=str)} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], str(s[2])[:1200]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        if not a.dry:
            io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    ls1 = B9.live_sha()
    print('5140 真庫 sha256 前 16:開場 %s / 收尾 %s(不變 = %s)' % (ls0, ls1, ls0 == ls1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
