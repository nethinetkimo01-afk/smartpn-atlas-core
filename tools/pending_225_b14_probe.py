# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 14 批(第 196~210 條 / 共 225)量表。

本批:指派前置條件 §條3~§條6 / 裁斷新增品包 v2 §2-5 §條3 §條4 / 資料優先序 §條2 §條4 /
      xlsx過期文字 §條3 §條4 / 合併群組位移與 per EOLR §條1 §條3 §條4 §條5。
「跑 · M1 紅向」線只量到第 250 條,這 15 條都沒量過 ⇒ 借既有驗收腳本原樣跑(tst 段),或照驗收方式欄逐字另量。
分段(每段一份落檔 `b14_<段>.json`,在 BOX):
  pure  不開站:5140 指紋;5140 線上複本(唯讀)的 Model / 指派 / 表結構;複本上的函式層(合併群真個案插道刪道、交易中途失敗);
        必過清單;包 A2 的程式;時序(git 提交時間 vs 匯入結果檔);防呆函式 c33c3b8 vs HEAD;程式裡的品包;清單裡的品包;xlsx 指紋
  api   沙盒站(庫 = 5140 線上複本):Model 管理誰能做、96 個 Model 指派、補 Model 後指派、刪版誰能刪
  svs   (類 4)spec_vs_system.py 原樣跑 + 只把「第五節兩處」拿掉的那一趟(同一份沙盒庫),比 exit code 與差異數
  tst <名>(類 4)既有驗收腳本原樣跑,log 落 BOX
不截圖;落檔只記數字、布林、我自己建的名字與值。沙盒帳號密碼每趟隨機、不落檔。
用法:python tools/pending_225_b14_probe.py <pure|api|svs|tst <名>>
"""
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13_probe as P13    # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b14')
P13.BOX = BOX                       # 沙盒站的暫存夾也落在本批 BOX
LIVE = r'D:\smartpn-station\station.db'
OLD = os.path.join(DC, '5_產出', '舊系統資料_20261009')
MUST = os.path.join(DC, '1_規格', 'M1_IE', '129上線前必過清單.md')
PKG = os.path.join(DC, '5_產出', '更新包', '129上線_複製這個_20261019_包A2', '安裝包_20261019_2f8c39c_包A最小包')
XLSX = os.path.join(DC, '1_規格', 'IE規格書_Jim版.xlsx')
XLSX2 = r'D:\smartpn-1008\app\spec\IE_spec_Jim.xlsx'
PY = sys.executable
GUARD_COMMIT, MODELNULL_COMMIT = 'c33c3b8', '29dd81b'      # C-1426(test_unique_guard 34/34)、C-1437(41/41)
os.makedirs(BOX, exist_ok=True)


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def fp5140():
    st = os.stat(LIVE)
    return {'sha16': fsha(LIVE)[:16], 'size': st.st_size}


def save(name, obj):
    p = os.path.join(BOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def ro_copy(dst):
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(dst)
    s0.backup(d0)
    d0.close()
    s0.close()


def git(*a):
    return subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace').stdout


def func_src(text, name):
    m = re.search(r'^def %s\(.*?(?=^def |^class |\Z)' % re.escape(name), text, re.S | re.M)
    return m.group(0) if m else None


# ══ pure 段的函式層(在 5140 複本上跑;子行程,ATLAS_DB 指複本)════════════════════
FN = r'''
import os, sys, json, sqlite3
sys.path.insert(0, %(fb)r)
P = %(db)r
os.environ['ATLAS_DB'] = P; os.environ['SKIP_SCHEMA_GUARD'] = '1'
import database as db
db.DB_PATH = P
MODE = %(mode)r
M, SID, SEG, ZONE = 7, 7, 'assembly', '成型主流'
def names(gid):
    c = sqlite3.connect(P); c.row_factory = sqlite3.Row
    g = c.execute('SELECT seqs, eolr FROM model_ie_process_group WHERE id=?', (gid,)).fetchone()
    s = json.loads(g['seqs'])
    out = [c.execute('SELECT process_name FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=? AND seq=?', (M, SID, SEG, ZONE, x)).fetchone()['process_name'] for x in s]
    c.close(); return s, out
def snap():
    c = sqlite3.connect(P)
    a = c.execute('SELECT id, seqs, eolr FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=? ORDER BY id', (M, SID, SEG, ZONE)).fetchall()
    b = c.execute('SELECT id, seq FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=? ORDER BY id', (M, SID, SEG, ZONE)).fetchall()
    c.close(); return [list(x) for x in a], [list(x) for x in b]
R = {}
if MODE in ('ins', 'ins_nosync'):
    if MODE == 'ins_nosync':
        db._shift_group_seqs = lambda *a, **k: 0
    R['前 120 群 1600'] = names(1600); R['前 60 群 2667'] = names(2667)
    R['插道'] = db.insert_model_ie_row_after(M, 120, SEG, ZONE, 2, user='b14', stage_id=SID)
    R['後 120 群 1600'] = names(1600); R['後 60 群 2667'] = names(2667)
elif MODE in ('del', 'del_nosync'):
    if MODE == 'del_nosync':
        db._shift_group_seqs = lambda *a, **k: 0
    R['前 120 群 1600'] = names(1600); R['前 60 群 2667'] = names(2667)
    R['刪道'] = db.delete_model_ie_row(M, 120, SEG, ZONE, 1, user='b14', stage_id=SID)
    R['後 120 群 1600'] = names(1600); R['後 60 群 2667'] = names(2667)
elif MODE == 'fault':
    R['前快照'] = snap()
    orig = db._shift_model_ie_seq
    seen = {}
    def boom(conn, *a, **k):
        n = orig(conn, *a, **k)
        seen['交易內群 seqs'] = [list(x) for x in conn.execute('SELECT id, seqs FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=? ORDER BY id', (M, SID, SEG, ZONE)).fetchall()]
        seen['交易內位移列數'] = n
        raise RuntimeError('b14 注入:位移之後、提交之前失敗')
    db._shift_model_ie_seq = boom
    try:
        R['插道'] = db.insert_model_ie_row_after(M, 120, SEG, ZONE, 2, user='b14', stage_id=SID)
    except Exception as e:
        R['例外'] = str(e)
    R['交易內'] = seen
    R['後快照'] = snap()
print('FN_OUT ' + json.dumps(R, ensure_ascii=False, default=str))
'''


def run_fn(mode):
    db = os.path.join(BOX, 'b14_fn_%s.db' % mode)
    if os.path.exists(db):
        os.remove(db)
    ro_copy(db)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', TEMP=BOX, TMP=BOX)
    r = subprocess.run([PY, '-c', FN % {'fb': os.path.join(ROOT, 'flask_backend'), 'db': db, 'mode': mode}],
                       capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=300)
    line = [l for l in r.stdout.splitlines() if l.startswith('FN_OUT ')]
    os.remove(db)
    if not line:
        return {'rc': r.returncode, 'stderr 尾': r.stderr[-1200:]}
    return json.loads(line[-1][7:])


def seg_pure():
    print('第 1 段 / 共 1 段:pure', flush=True)
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD').strip(),
           '產品碼 dcecdf8..HEAD 扣 tools 變動檔': [l for l in git('diff', '--name-only', 'dcecdf8', 'HEAD').splitlines() if not l.startswith('tools/')]}
    ro = os.path.join(BOX, 'b14_ro.db')
    if os.path.exists(ro):
        os.remove(ro)
    ro_copy(ro)
    c = sqlite3.connect(ro)
    q = lambda s, *a: c.execute(s, a).fetchall()
    mods = q("SELECT id, model_key, created_by FROM model ORDER BY id")
    out['Model'] = {'數': len(mods), 'model_key 空': sum(1 for m in mods if not (m[1] or '').strip()),
                    'created_by': sorted(set(m[2] for m in mods)),
                    '有 ART 的 Model 數': q('SELECT COUNT(DISTINCT model_id) FROM ob_articles WHERE model_id IS NOT NULL')[0][0]}
    out['Model 本體列'] = q('SELECT COUNT(*) FROM model_ie_process')[0][0]
    out['ie_assignments'] = {'列數': q('SELECT COUNT(*) FROM ie_assignments')[0][0],
                             '掛在 model_key 空的 Model 底下': q("SELECT COUNT(DISTINCT a.id) FROM ie_assignments a JOIN ob_articles r ON r.header_id=a.header_id "
                                                               "JOIN model m ON m.id=r.model_id WHERE TRIM(COALESCE(m.model_key,''))=''")[0][0],
                             'assigned_at 最早 / 最晚': q("SELECT MIN(assigned_at), MAX(assigned_at) FROM ie_assignments")[0] if 'assigned_at' in [x[1] for x in q('PRAGMA table_info(ie_assignments)')] else '沒有 assigned_at 欄',
                             '欄': [x[1] for x in q('PRAGMA table_info(ie_assignments)')]}
    pc = [x[1] for x in q('PRAGMA table_info(model_ie_process)')]
    gc = [x[1] for x in q('PRAGMA table_info(model_ie_process_group)')]
    out['表結構'] = {'model_ie_process 欄': pc, '含 seq 的欄': [x for x in pc if 'seq' in x],
                     'model_ie_process eolr 值': q('SELECT eolr, COUNT(*) FROM model_ie_process GROUP BY eolr'),
                     '同 (model, stage, segment, zone, seq) 多於一列': q('SELECT COUNT(*) FROM (SELECT 1 FROM model_ie_process GROUP BY model_id, stage_id, segment, zone, seq HAVING COUNT(*) > 1)')[0][0],
                     '工序表名含 model_ie_process 的表': [r[0] for r in q("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'model_ie_process%'")],
                     'model_ie_process_group 欄': gc, '群 eolr 分布': q('SELECT eolr, COUNT(*) FROM model_ie_process_group GROUP BY eolr')}
    c.close()
    os.remove(ro)
    # 合併群真個案(條文:120 第 2 道後插一道,群 [5,6] 成員 Phối phom / Nhồi phom)
    out['群 真個案 插道'] = run_fn('ins')
    out['群 真個案 插道(拿掉同步)'] = run_fn('ins_nosync')
    out['群 真個案 刪道(群之前)'] = run_fn('del')
    out['群 真個案 刪道(拿掉同步)'] = run_fn('del_nosync')
    out['群 交易中途失敗'] = run_fn('fault')
    f_ = out['群 交易中途失敗']
    f_['前後快照逐格相同'] = f_.get('前快照') == f_.get('後快照')
    f_['交易內群 seqs 跟前快照不同(證明失敗點在群位移之後)'] = [list(x[:2]) for x in (f_.get('前快照') or [[]])[0]] != (f_.get('交易內') or {}).get('交易內群 seqs')
    # 程式:位移同步在哪裡、有沒有事後補償 / 重算的路
    src = rd(os.path.join(ROOT, 'flask_backend', 'database.py'))
    app = rd(os.path.join(ROOT, 'flask_backend', 'app.py'))
    sh = func_src(src, '_shift_group_seqs') or ''
    out['程式 群位移'] = {
        '_shift_group_seqs 呼叫處(def 外)': [m.start() for m in re.finditer(r'(?<!def )_shift_group_seqs\(', src)],
        '_shift_group_seqs 呼叫處所在函式': [re.findall(r'^def (\w+)\(', src[:m.start()], re.M)[-1] for m in re.finditer(r'(?<!def )_shift_group_seqs\(', src)],
        '_shift_group_seqs 內有 commit(': '.commit(' in sh,
        'UPDATE model_ie_process_group SET seqs 所在函式': [re.findall(r'^def (\w+)\(', src[:m.start()], re.M)[-1] for m in re.finditer(r'UPDATE model_ie_process_group SET seqs', src)],
        'app.py 有 UPDATE model_ie_process_group': 'UPDATE model_ie_process_group' in app,
        '函式名含 repair / fix / recompute / rebuild 且碰群': [n for n in re.findall(r'^def (\w+)\(', src, re.M)
                                                          if re.search(r'repair|fix|recompute|rebuild|reconcile', n, re.I) and 'model_ie_process_group' in (func_src(src, n) or '')],
        'tools / flask_backend 其它 .py 有 UPDATE model_ie_process_group': sorted(
            os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, 'flask_backend', '*.py')) + glob.glob(os.path.join(ROOT, 'tools', '*.py'))
            if os.path.basename(p) not in ('database.py', 'pending_225_b14_probe.py') and 'UPDATE model_ie_process_group' in rd(p)),
        'delete_model_ie_row 用 _dissolve_group': '_dissolve_group(' in (func_src(src, 'delete_model_ie_row') or ''),
        'migrate.py M061 在': 'M061' in rd(os.path.join(ROOT, 'flask_backend', 'migrate.py'))}
    # 必過清單
    rows = {}
    for l in rd(MUST).splitlines():
        m = re.match(r'^\|\s*(\d+)\s*\|(.*)$', l)
        if m:
            rows[int(m.group(1))] = l
    out['必過清單'] = {'列數': len(rows), '第 7 列': rows.get(7, '')[:400], '第 11 列': rows.get(11, '')[:400], '第 16 列': rows.get(16, '')[:300],
                    '第 18 列': rows.get(18, '')[:300], '第 20 列': rows.get(20, ''),
                    '含「指派前置條件」的列': [k for k, v in rows.items() if '指派前置條件' in v],
                    '含「唯一值防呆」的列': [k for k, v in rows.items() if '唯一值防呆' in v],
                    '含「合併群組位移」的列': [k for k, v in rows.items() if '合併群組位移' in v],
                    '表頭第一行': rd(MUST).splitlines()[2][:200]}
    # 包 A2(共享資料夾唯一沒作廢的包)的程式
    pt = os.path.join(PKG, 'tree')
    psrc, papp = rd(os.path.join(pt, 'flask_backend', 'database.py')), rd(os.path.join(pt, 'flask_backend', 'app.py'))
    out['包 A2'] = {'夾': os.path.basename(PKG), 'approval': json.loads(rd(os.path.join(PKG, 'approval.json'))) if os.path.exists(os.path.join(PKG, 'approval.json')) else None,
                   'database.py 有 assign_block_for_header': 'def assign_block_for_header' in psrc,
                   'database.py 有 ASSIGN_PRECONDITION': 'ASSIGN_PRECONDITION' in psrc,
                   'app.py _assign_json 回 422': bool(re.search(r"def _assign_json.*?422", papp, re.S)),
                   'assign 函式與 HEAD 逐字相同': {n: func_src(psrc, n) == func_src(src, n) for n in ('assign_block_for_header', 'assign_block_for_model', '_assign_block_error', 'assign_check_header', 'set_ie_assignment', 'assign_model_to_user')},
                   '包內有 test_assign_precondition.py': os.path.exists(os.path.join(pt, 'test_assign_precondition.py')),
                   '包內有 tools\\redframe.py': os.path.exists(os.path.join(pt, 'tools', 'redframe.py'))}
    # 時序:防呆驗過的紀錄(提交時間)vs 匯入結果檔
    out['防呆驗過紀錄'] = {c_: git('log', '-1', '--format=%ad|%s', '--date=iso', c_).strip()[:200] for c_ in (GUARD_COMMIT, MODELNULL_COMMIT)}
    imps = []
    for p in sorted(glob.glob(os.path.join(OLD, '匯入結果_*.json'))):
        j = json.load(io.open(p, encoding='utf-8'))
        mt = os.path.getmtime(p)
        imps.append({'檔': os.path.basename(p), '寫完': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mt)),
                     '開始(寫完 − elapsed_s)': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mt - float(j.get('elapsed_s') or 0))),
                     'apply': j.get('apply'), 'db 是 5140 站庫': 'smartpn-station' in str(j.get('db', '')).replace('\\', '/')})
    out['匯入結果檔'] = imps
    out['清空重匯工具 clear_for_reimport 首次提交'] = git('log', '--diff-filter=A', '--format=%ad|%h', '--date=iso', '--', 'tools/pull_old/clear_for_reimport.py').strip().splitlines()[-1:] if True else None
    # 防呆判準 c33c3b8 vs HEAD
    old_db = git('show', '%s:flask_backend/database.py' % GUARD_COMMIT)
    old_mg = git('show', '%s:flask_backend/migrate.py' % GUARD_COMMIT)
    new_mg = rd(os.path.join(ROOT, 'flask_backend', 'migrate.py'))
    gf = {}
    for n in ('_unique_find', '_unique_dup_error', '_model_key_dup_error'):
        a_, b_ = func_src(old_db, n), func_src(src, n)
        gf[n] = {'c33c3b8 有': a_ is not None, 'HEAD 有': b_ is not None, '逐字相同': a_ == b_,
                 'HEAD 比 c33c3b8 少的行': [l.strip() for l in (a_ or '').splitlines() if l.strip() and l not in (b_ or '').splitlines()][:40],
                 'HEAD 比 c33c3b8 多的行': [l.strip() for l in (b_ or '').splitlines() if l.strip() and l not in (a_ or '').splitlines()][:40]}
    m059 = lambda t: (re.search(r"'id': 'M059'.*?(?=\n    \{\n        'id': 'M0|\n\]\n)", t.replace('\r\n', '\n'), re.S) or [None])[0] if t else None
    gf['migrate M059 段'] = {'c33c3b8 抓到(字數)': len(m059(old_mg) or ''), 'HEAD 抓到(字數)': len(m059(new_mg) or ''),
                            '逐字相同': m059(old_mg) is not None and m059(old_mg) == m059(new_mg)}
    gf['UNIQUE_DUP_CODES'] = [re.findall(r'UNIQUE_DUP_CODES\s*=\s*(.*)', old_db)[:1], re.findall(r'UNIQUE_DUP_CODES\s*=\s*(.*)', src)[:1]]
    out['防呆判準 c33c3b8 vs HEAD'] = gf
    # 對平表 / 匯入報告裡的應搬基準(14:01 之後)
    recs = []
    for p in sorted(glob.glob(os.path.join(OLD, '對平_*.md')) + glob.glob(os.path.join(OLD, '匯入報告_*.md'))):
        t = rd(p)
        recs.append({'檔': os.path.basename(p), '修改': time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(p))),
                     '含 8707': t.count('8707'), '含 8166': t.count('8166'), '含 8530': t.count('8530'),
                     '應搬總列數那一行': [l.strip()[:200] for l in t.splitlines() if '應搬總列數' in l][:3]})
    out['對平 / 匯入報告'] = recs
    # 程式裡的品包
    pb = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'flask_backend', '*.py')) + glob.glob(os.path.join(ROOT, 'flask_backend', 'templates', '*.html')) +
                    glob.glob(os.path.join(ROOT, 'flask_backend', 'static', '*.js'))):
        for i, l in enumerate(rd(p).splitlines(), 1):
            s = l.strip()
            if '品包' in s and not s.startswith(('#', '//', '"""', "'''", '*', '<!--')):
                pb.append([os.path.relpath(p, ROOT), i, s[:200]])
    out['程式裡的品包(非註解行)'] = pb
    for n in ('get_model_mp_derived', 'get_model_mp_for_art', 'zone_rollup'):
        out.setdefault('取數函式內含「品包」', {})[n] = '品包' in (func_src(src, n) or '') if func_src(src, n) else '找不到函式'
    bz = [p for p in glob.glob(os.path.join(ROOT, 'flask_backend', '*.py')) if re.search(r'bianzhi|bianche|allocation', os.path.basename(p), re.I)]
    out['編製表相關 .py 含「品包」'] = {os.path.basename(p): '品包' in rd(p) for p in bz}
    # 清單裡有沒有把「xlsx 沒有品包」列成規格缺 / 待補
    lists = [os.path.join(DC, '00_未完事項.md'), os.path.join(DC, '1_規格', '00_索引.md'), os.path.join(DC, '5_產出', '待中樞裁_20261017起.md')] + \
        sorted(glob.glob(os.path.join(DC, '5_產出', 'Jim待裁總表_*.md')))
    out['清單裡的品包'] = {os.path.relpath(p, DC): [l.strip()[:220] for l in rd(p).splitlines() if '品包' in l and re.search(r'規格缺|待補|缺', l)]
                        for p in lists if os.path.exists(p)}
    # i18n:品包有沒有被翻
    i18n = rd(os.path.join(ROOT, 'flask_backend', 'static', 'atlas_i18n.js')) if os.path.exists(os.path.join(ROOT, 'flask_backend', 'static', 'atlas_i18n.js')) else ''
    out['atlas_i18n.js 含「品包」的行'] = [l.strip()[:200] for l in i18n.splitlines() if '品包' in l]
    # xlsx 指紋
    out['xlsx'] = {'DC 規格夾': {'sha': fsha(XLSX), 'mtime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(XLSX)))},
                   '1008 副本': {'sha': fsha(XLSX2), 'mtime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(XLSX2)))} if os.path.exists(XLSX2) else None}
    # 條 4 順序:變更紀錄
    out['變更紀錄先後'] = {c_: git('log', '--all', '-1', '--format=%ad|%h', '--date=iso', '--grep', c_).strip() for c_ in ('C-1449', 'C-1455', 'C-1456', 'C-1453')}
    cl = rd(os.path.join(DC, '3_過程', '08_CHANGE_LOG.md'))
    out['CHANGE_LOG 標題'] = {c_: [l[:200] for l in cl.splitlines() if l.startswith('## %s ' % c_)] for c_ in ('C-1449', 'C-1455', 'C-1456')}
    out['5140 收尾'] = fp5140()
    save('b14_pure.json', out)
    return 0


# ══ api 段(沙盒站;庫 = 5140 線上複本)═══════════════════════════════════════
def seg_api():
    print('第 1 段 / 共 1 段:api', flush=True)
    out = {'5140 開場': fp5140()}
    P13.USERS['viewer'] = ('viewer', 'B14唯讀', 'read_only')
    srv = P13.Srv(ROOT, 6064, 'b14api')
    try:
        db = srv.db
        q = lambda s, *a: [list(x) for x in sqlite3.connect(db).execute(s, a).fetchall()]
        C = {r: P13.Client(srv, r) for r in ('admin', 'manager', 'editor', 'viewer')}
        ed = q("SELECT id FROM sys_users WHERE username='editor'")[0][0]
        keys0 = q('SELECT id, model_key FROM model ORDER BY id')
        asg0 = q('SELECT * FROM ie_assignments ORDER BY 1')
        mids = [k[0] for k in keys0]
        res = {}
        for m in mids:
            st, j = C['manager'].call('POST', '/api/model/%d/assign' % m, {'user_id': ed})
            res[m] = [st, j.get('code'), j.get('missing'), (j.get('error') or '')[:60]]
        out['96 個 Model 指派給 editor(manager 直呼 API)'] = {
            '總數': len(res), '回 200': sum(1 for v in res.values() if v[0] == 200),
            '回 422 且 code=ASSIGN_PRECONDITION': sum(1 for v in res.values() if v[0] == 422 and v[1] == 'ASSIGN_PRECONDITION'),
            'missing 分布': {k: sum(1 for v in res.values() if v[2] == k) for k in set(v[2] for v in res.values())},
            '其它': {m: v for m, v in res.items() if not (v[0] == 422 and v[1] == 'ASSIGN_PRECONDITION')},
            '訊息樣本': sorted(set(v[3] for v in res.values()))[:4]}
        out['擋下之後 ie_assignments 逐列相同'] = q('SELECT * FROM ie_assignments ORDER BY 1') == asg0
        out['擋下之後 model_key 逐格相同'] = q('SELECT id, model_key FROM model ORDER BY id') == keys0
        # 挑一個有 ART 的 Model:非 manager 補 Model 被擋,manager 補了之後能派
        mid = q('SELECT model_id FROM ob_articles WHERE model_id IS NOT NULL GROUP BY model_id ORDER BY model_id LIMIT 1')[0][0]
        put = {}
        for r in ('admin', 'editor', 'viewer'):
            st, j = C[r].call('PUT', '/api/model/%d' % mid, {'model_key': 'B14K-%s' % r})
            put[r] = [st, (j.get('error') or '')[:60]]
        put['非 manager 之後 model_key'] = q('SELECT model_key FROM model WHERE id=?', mid)[0][0]
        st, j = C['manager'].call('PUT', '/api/model/%d' % mid, {'model_key': 'B14K%d' % mid})
        put['manager'] = [st, j.get('ok')]
        put['manager 之後 model_key'] = q('SELECT model_key FROM model WHERE id=?', mid)[0][0]
        out['Model 管理(PUT /api/model/<id> 改 model_key)'] = put
        st, j = C['manager'].call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})
        out['補 Model 之後指派給 editor'] = {'model': mid, 'status': st, 'ok': j.get('ok'),
                                       'ie_assignments 多出列': len(q('SELECT * FROM ie_assignments')) - len(asg0),
                                       '多出的列都是 editor': all(x[2 if len(x) > 2 else 1] == ed or ed in x for x in q('SELECT * FROM ie_assignments') if x not in asg0)}
        out['補 Model 之後 其餘 95 個 model_key 逐格相同'] = [k for k in q('SELECT id, model_key FROM model ORDER BY id') if k[0] != mid] == [k for k in keys0 if k[0] != mid]
        # 刪版:admin / manager 擋,editor 過得了角色閘(假 id,不刪任何東西)
        dl = {}
        for r in ('admin', 'manager', 'editor', 'viewer'):
            st, j = C[r].call('POST', '/api/ie/stages/999999/999999/delete', {})
            dl[r] = [st, (j.get('error') or '')[:80]]
        out['刪版(假 id)'] = dl
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b14_api.json', out)
    return 0


# ══ svs 段(類 4):spec_vs_system 原樣 + 拿掉第五節兩處 ═══════════════════════
SVS_WRAP = r'''
import os, sys
SVS = %(svs)r
sys.argv = [SVS, '--db', %(db)r, '--out', %(out)r, '--json', %(js)r, '--user', 'editor', '--pw', os.environ['B14_PW']]
src = open(SVS, encoding='utf-8').read()
if %(strip)r:
    old = "R['stale'] = stale_text_notes(a.xlsx)"
    assert src.count(old) == 1, 'stale 呼叫不是剛好一處'
    src = src.replace(old, "R['stale'] = []")
g = {'__name__': '__main__', '__file__': SVS}
exec(compile(src, SVS, 'exec'), g)
'''


def seg_svs():
    print('第 1 段 / 共 1 段:svs', flush=True)
    out = {'5140 開場': fp5140()}
    srv = P13.Srv(ROOT, 6065, 'b14svs')
    try:
        db = srv.db
        mgr = P13.Client(srv, 'manager')
        ed = sqlite3.connect(db).execute("SELECT id FROM sys_users WHERE username='editor'").fetchone()[0]
        mid = sqlite3.connect(db).execute("SELECT p.model_id FROM model_ie_process p JOIN ob_articles r ON r.model_id=p.model_id WHERE p.segment='cutting' "
                                          "GROUP BY p.model_id ORDER BY COUNT(DISTINCT p.zone) DESC LIMIT 1").fetchone()[0]
        st = mgr.call('PUT', '/api/model/%d' % mid, {'model_key': 'B14S%d' % mid})[0]
        st2 = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
        out['沙盒庫:manager 補 model_key / 指派 editor'] = [mid, st, st2]
    finally:
        srv.stop()
    dbc = os.path.join(BOX, 'b14_svs_src.db')
    shutil.copyfile(db, dbc)
    env = dict(os.environ, B14_PW=P13.PW, PYTHONIOENCODING='utf-8', TEMP=srv.tmp, TMP=srv.tmp)
    for tag, strip in (('原樣', False), ('拿掉第五節兩處', True)):
        mdp, jsp = os.path.join(BOX, 'b14_svs_%s.md' % tag), os.path.join(BOX, 'b14_svs_%s.json' % tag)
        for f in (mdp, jsp):
            if os.path.exists(f):
                os.remove(f)
        wrap = os.path.join(srv.tmp, 'svs_wrap.py')
        io.open(wrap, 'w', encoding='utf-8').write(SVS_WRAP % {'svs': os.path.join(ROOT, 'tools', 'spec_vs_system.py'), 'db': dbc, 'out': mdp, 'js': jsp, 'strip': strip})
        t0 = time.time()
        r = subprocess.run([PY, wrap], capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=1500)
        os.remove(wrap)
        md = rd(mdp) if os.path.exists(mdp) else ''
        js = json.load(io.open(jsp, encoding='utf-8')) if os.path.exists(jsp) else {}
        sec5 = md.split('## 第五節', 1)[1].split('\n## ', 1)[0] if '## 第五節' in md else ''
        out[tag] = {'rc': r.returncode, '秒': round(time.time() - t0, 1), 'stdout 尾': r.stdout[-600:].replace(P13.PW, '<pw>'),
                    'stderr 尾': r.stderr[-600:].replace(P13.PW, '<pw>'),
                    'tot': js.get('tot'), 'unable': js.get('unable'), 'stale 筆數': len(js.get('stale') or []),
                    '第五節標題行': [l for l in md.splitlines() if l.startswith('## 第五節')],
                    '第五節各筆五項': [{'id': b.split(' · ')[0].strip('*'),
                                   'xlsx 原樣': '- xlsx 原樣:' in b, '過期文字': '- ★過期文字:' in b, '以修正單為準': '- ★以修正單為準:' in b,
                                   '系統現況(現場量)': '- 系統現況(現場量):' in b, '判定': '- 判定:' in b,
                                   '系統現況那一行': [l.strip()[:220] for l in b.splitlines() if '系統現況(現場量)' in l]}
                                  for b in re.split(r'\n(?=\*\*6-)', sec5) if b.startswith('**6-')],
                    '含「品包」的行': [l[:220] for l in md.splitlines() if '品包' in l][:20],
                    '含「系統多」且含「品包」的行': [l[:220] for l in md.splitlines() if '系統多' in l and '品包' in l],
                    '含「修正單」且含「品包」的行數': sum(1 for l in md.splitlines() if '修正單' in l and '品包' in l),
                    '差異行含 水蜘蛛 / 刪版': [l[:200] for l in md.split('## 第五節')[0].splitlines() if re.search(r'^\|.*(①|②|③|④|⑤)', l) and re.search(r'水蜘蛛|刪版', l)]}
    os.remove(dbc)
    out['5140 收尾'] = fp5140()
    save('b14_svs.json', out)
    return 0


# ══ tst 段(類 4):既有驗收腳本原樣跑 ═══════════════════════════════════════
PULLED_EXTRA = r'''
            m120 = marks()
            _rs0 = pg.evaluate("""(T)=>document.querySelectorAll(T+' td[rowspan]').length""", T)
            pg.evaluate("""(T)=>document.querySelectorAll(T+' td[rowspan]').forEach(td=>td.removeAttribute('rowspan'))""", T)
            _rs1 = pg.evaluate("""(T)=>document.querySelectorAll(T+' td[rowspan]').length""", T)
            _m2 = marks()
            ck('B14-① 拿掉合併格 rowspan(%d 格 → %d)後,每一道的標示與拿掉前逐道相同' % (_rs0, _rs1), _rs0 > 0 and _rs1 == 0 and _m2 == m120 and any(_m2.values()), (_rs0, _rs1, m120, _m2))
            _ord = pg.evaluate("""(T)=>[...document.querySelectorAll(T+' tbody tr[data-seq]:not([data-newrow])')].map(tr=>+tr.dataset.seq)""", T)
            _inv = [s for i, s in enumerate(_ord) if any(t < s for t in _ord[i + 1:])]
            _pos = [s for i, s in enumerate(_ord) if s != i + 1]
            print('B14 顯示順序 %s;排在比自己小的序號之前的道 %s;位置 ≠ 序號的道 %s;有標示的道 %s' % (_ord, _inv, _pos, sorted(int(k) for k, v in _m2.items() if v)))
            ck('B14-② 排在比自己小的序號之前的每一道(%s)都有標示' % _inv, bool(_inv) and all(_m2.get(str(s)) for s in _inv), (_inv, _m2))
            ck('B14-③ 位置 ≠ 序號的每一道(%s)都有標示' % _pos, bool(_pos) and all(_m2.get(str(s)) for s in _pos), (_pos, _m2))
'''

TST = {'assign': ['test_assign_precondition.py'], 'pinbao': [os.path.join('tools', 'verify_pinbao.py')],
       'nosub': [os.path.join('tools', 'verify_no_substitution.py')], 'gshift': ['test_group_shift.py'],
       'gpe': ['test_group_per_eolr.py'], 'pulled': ['test_pulled_marker.py'], 'uguard': ['test_unique_guard.py'],
       'pulled_b14': None, 'assign_pkg': None}


def seg_tst(name):
    print('第 1 段 / 共 1 段:tst %s' % name, flush=True)
    tmp = os.path.join(BOX, 'tmp_%s' % name)
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', TEMP=tmp, TMP=tmp, SMARTPN_TEST_OUT=os.path.join(tmp, 'out'), PYTHONDONTWRITEBYTECODE='1')
    env.pop('ATLAS_DB', None)
    cwd = ROOT
    if name == 'pulled_b14':
        src = rd(os.path.join(ROOT, 'test_pulled_marker.py'))
        anchor = '            m120 = marks()\n'
        assert src.count(anchor) == 1
        p = os.path.join(ROOT, '_b14_pulled_tmp.py')
        io.open(p, 'w', encoding='utf-8', newline='\n').write(src.replace(anchor, PULLED_EXTRA.lstrip('\n')))
        cmd = [PY, p]
    elif name == 'assign_pkg':
        cwd = os.path.join(tmp, 'pkgtree')
        os.makedirs(os.path.join(cwd, 'tools'))
        shutil.copytree(os.path.join(PKG, 'tree', 'flask_backend'), os.path.join(cwd, 'flask_backend'),
                        ignore=shutil.ignore_patterns('__pycache__', 'data'))
        shutil.copy2(os.path.join(PKG, 'tree', 'test_assign_precondition.py'), cwd)
        for f in glob.glob(os.path.join(PKG, 'tree', '*')):          # app 的 static_folder='..':畫面檔在樹根(第一趟漏了這一步,登入頁找不到)
            if os.path.isfile(f) and os.path.splitext(f)[1].lower() in ('.html', '.js', '.css', '.ico', '.png', '.svg', '.json'):
                shutil.copy2(f, cwd)
        shutil.copy2(os.path.join(ROOT, 'tools', 'redframe.py'), os.path.join(cwd, 'tools'))     # 量表框架(包內沒帶),不是被測程式
        cmd = [PY, 'test_assign_precondition.py']
        p = None
    else:
        cmd = [PY] + TST[name]
        p = None
    t0 = time.time()
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=3000)
    if name == 'pulled_b14':
        os.remove(p)
    logp = os.path.join(BOX, 'p225_b14_%s.log' % name)
    io.open(logp, 'w', encoding='utf-8').write(r.stdout + '\n--- stderr 尾 ---\n' + r.stderr[-3000:])
    res = {'名': name, '命令': ' '.join(os.path.basename(x) for x in cmd), 'cwd 是包樹複本': name == 'assign_pkg', 'rc': r.returncode, '秒': round(time.time() - t0, 1),
           '✓': sum(1 for l in r.stdout.splitlines() if l.startswith('✓ ')), '✗': sum(1 for l in r.stdout.splitlines() if l.startswith('✗ ')),
           '尾': r.stdout[-400:]}
    if name == 'assign_pkg':
        res['包樹 flask_backend 逐檔與包相同'] = all(fsha(os.path.join(cwd, 'flask_backend', os.path.relpath(f, os.path.join(PKG, 'tree', 'flask_backend')))) == fsha(f)
                                              for f in glob.glob(os.path.join(PKG, 'tree', 'flask_backend', '*.py')))
    shutil.rmtree(tmp, ignore_errors=True)
    save('b14_tst_%s.json' % name, res)
    print('rc %s ✓ %d ✗ %d' % (r.returncode, res['✓'], res['✗']))
    return 0


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(2)
    if a[0] == 'tst':
        sys.exit(seg_tst(a[1]))
    sys.exit({'pure': seg_pure, 'api': seg_api, 'svs': seg_svs}[a[0]]())
