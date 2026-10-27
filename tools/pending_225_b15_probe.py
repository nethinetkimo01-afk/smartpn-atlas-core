# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 15 批(第 211~225 條)量表。照各條驗收方式欄逐字量;判定在 pending_225_b15.py。

段:
  fn    函式層(不開站、不碰機器排程):
        · 演練快照函式(test_deploy_129_pack_drill.py 的 sched_snapshot / _sched_diff / step_snapshot / check)
          以 ast 原樣抽出,餵【假 schtasks 輸出】(subprocess、time.sleep 換成記錄器)—— 機器上的排程一條都不建、不刪、不停;
        · sched_guard 原樣 import,紀錄檔指到沙盒;刪 / 停用經假 run(只記錄 argv,不呼叫 schtasks);
        · takeover._allow_only 原樣呼叫;
        · 211 ③:5140 線上複本(唯讀拷貝到沙盒)上刪一道、插一道。
  scan  全樹掃描(A-4 類 1,經 heavy.py 起):git 追蹤檔裡刪 / 停排程處、前綴 / 正則 / 列全部再篩、第二份排程名清單、
        畫面與測試 / 缺陷清單的序號字樣;DC 底下(扣 9_待刪、更新包)找查證產出 / 逐處清單 / 5140 重啟紀錄。
  rec   紀錄(只讀):git 提交時間、演練輸出與排程快照資料夾、5140 複本 schema_migrations、xlsx 指紋、git remote。
5140 真庫只讀(開場 / 收尾 sha 對照);寫入只在 D:\\smartpn-station\\沙盒\\p225\\b15\\。
用法:python tools/pending_225_b15_probe.py fn|scan|rec
"""
import ast
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import types

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b15')
LIVE = r'D:\smartpn-station\station.db'
ART = os.path.join(DC, '5_產出', '測試產物')
SEQCSV = os.path.join(ART, '序號異常清單_20261013.csv')
DRILL = os.path.join(ROOT, 'test_deploy_129_pack_drill.py')
DRILL2 = os.path.join(ROOT, 'test_install_drill_v2.py')
PY = sys.executable
C1458, C1461, C1474 = '3cfe8ec', 'e4546c9', '6bac662'
os.makedirs(BOX, exist_ok=True)


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def fp5140():
    return {'sha16': fsha(LIVE)[:16], 'size': os.stat(LIVE).st_size}


def save(name, obj):
    p = os.path.join(BOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def git(*a):
    return subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace').stdout


def ro_copy(dst):
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(dst)
    s0.backup(d0)
    d0.close()
    s0.close()


# ══ fn:演練快照函式原樣抽出 ══════════════════════════════════════════════
PICK = ('_STATE_CANON', '_canon_state', '_canon_ts', 'SNAP_RETRY_WAITS', 'sched_snapshot', '_parse_ts', '_due_passed',
        '_next_changed', '_state_class', '_sched_diff', 'step_snapshot', 'ScheduleDrift', 'check')


def drill_ns(src_text, sg, outs, sleeps, emits, snapdir):
    """把 PICK 列的頂層定義原樣抽出放進一個命名空間;subprocess.run 回 outs 依序的假輸出、time.sleep 只記錄。"""
    tree = ast.parse(src_text)
    lines = src_text.splitlines(True)
    chunks = []
    for node in tree.body:
        names = []
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names = [node.name]
        elif isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if set(names) & set(PICK):
            chunks.append(''.join(lines[node.lineno - 1 - len(getattr(node, 'decorator_list', []) or []):node.end_lineno]))
    calls = []

    def fake_run(argv, **k):
        calls.append(list(argv))
        o = outs.pop(0) if outs else {'rc': 1, 'out': ''}
        return types.SimpleNamespace(returncode=o['rc'], stdout=o['out'].encode('mbcs', 'replace'), stderr=b'')

    class FT(object):
        def __getattr__(self, k):
            return getattr(time, k)

        def sleep(self, s):
            sleeps.append(s)
    ns = {'os': os, 're': re, 'time': FT(), 'subprocess': types.SimpleNamespace(run=fake_run), 'sg': sg,
          'emit': emits.append, 'RESULTS': [], 'SNAP_DIR': snapdir, 'SNAP_ROUND': 'b15',
          '_SNAP': {'n': 0, 'prev': None, 'prev_ts': None, 'stopped': None, 'final': False, 'base_n': None}}
    exec(compile(''.join(chunks), DRILL, 'exec'), ns)
    ns['_calls'] = calls
    return ns


def csv_out(tasks, zh=False):
    """假 `schtasks /query /fo csv /nh /v`:每列 ≥12 欄(1 名稱 2 下次 3 狀態 5 上次 11 排程狀態)。"""
    rows = []
    for t in tasks:
        r = ['HOST', '\\' + t['name'], t.get('next', 'N/A'), t.get('state', 'Ready'), '', t.get('last', 'N/A'),
             '0', 'jim', 'cmd', '', '', t.get('sched', 'Enabled'), '']
        if zh:
            r[3] = {'Ready': '就緒', 'Disabled': '已停用'}.get(r[3], r[3])
            r[11] = {'Enabled': '已啟用', 'Disabled': '已停用'}.get(r[11], r[11])
        rows.append(r)
    s = io.StringIO()
    csv.writer(s, lineterminator='\r\n').writerows(rows)
    return s.getvalue()


BASE = [{'name': 'Jim_Task_%02d' % i, 'next': '2099-01-01 08:00:00'} for i in range(1, 9)]


def seg_fn():
    print('第 1 段 / 共 1 段:fn', flush=True)
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD').strip()}
    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    ledger = os.path.join(BOX, 'b15_sched_ledger.jsonl')
    if os.path.exists(ledger):
        os.remove(ledger)
    os.environ['ATLAS_SCHED_LEDGER'] = ledger
    import sched_guard as sg
    src = rd(DRILL)
    snapdir = os.path.join(BOX, 'snap')

    def mk(outs):
        sl, em = [], []
        return drill_ns(src, sg, list(outs), sl, em, snapdir), sl, em

    R = {}
    # 213 ①a / ② / ③:每次 rc≠0
    ns, sl, em = mk([{'rc': 1, 'out': 'ERROR: 參數錯誤'}] * 20)
    ok, why = ns['sched_snapshot'](None)
    R['rc≠0'] = {'ok': ok, '讀幾次': len(ns['_calls']), '間隔': sl, '說明': why[:900]}
    # 213 ①b:筆數低於基準(8),每次都少同一條 Jim_Task_08
    low = csv_out(BASE[:7])
    ns, sl, em = mk([{'rc': 0, 'out': low}] * 20)
    ns['_SNAP']['prev'] = {('\\' + t['name']).casefold(): {'name': t['name']} for t in BASE}   # 鍵與 sched_snapshot 一樣帶開頭反斜線
    ok, why = ns['sched_snapshot'](8)
    R['筆數低於基準_同一條'] = {'ok': ok, '讀幾次': len(ns['_calls']), '間隔': sl, '回傳筆數': (len(why) if ok else None), '說明': (None if ok else why[:600])}
    # 對照:筆數低於基準、每次少的不同 ⇒ 讀取失敗
    ns, sl, em = mk([{'rc': 0, 'out': csv_out([t for t in BASE if t['name'] != 'Jim_Task_%02d' % (k % 8 + 1)])} for k in range(20)])
    ns['_SNAP']['prev'] = {('\\' + t['name']).casefold(): {'name': t['name']} for t in BASE}
    ok, why = ns['sched_snapshot'](8)
    R['筆數低於基準_每次不同'] = {'ok': ok, '讀幾次': len(ns['_calls'])}
    # 213 ①c:中文 / 英文狀態字
    ns, sl, em = mk([{'rc': 0, 'out': csv_out(BASE, zh=True)}, {'rc': 0, 'out': csv_out(BASE)}])
    a = ns['sched_snapshot'](None)[1]
    b = ns['sched_snapshot'](8)[1]
    R['語系'] = {'中文讀出狀態': sorted({v['state'] for v in a.values()}), '英文讀出狀態': sorted({v['state'] for v in b.values()}),
               '差異': ns['_sched_diff'](a, b, time.time())}
    # 213 ①d / ⑤:下次執行時間
    now = time.time()
    past = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now - 3600))
    fut = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now + 86400))
    fut2 = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now + 86400 + 7200))
    pv = {'x': {'name': 'Jim_X', 'state': 'Ready/Enabled', 'next': past, 'last': ''}}
    R['已到期後移'] = ns['_sched_diff'](pv, {'x': dict(pv['x'], next=fut)}, now)
    pv2 = {'x': {'name': 'Jim_X', 'state': 'Ready/Enabled', 'next': fut, 'last': ''}}
    R['未到期被改兩小時'] = ns['_sched_diff'](pv2, {'x': dict(pv2['x'], next=fut2)}, now)
    R['未到期_停用'] = ns['_sched_diff'](pv2, {'x': dict(pv2['x'], state='Disabled/Disabled')}, now)
    # 212 / 213 ③④ / 216 ①②:step_snapshot 讀取失敗
    ns, sl, em = mk([{'rc': 0, 'out': csv_out(BASE)}] + [{'rc': 1, 'out': 'ERROR: x'}] * 20)
    ns['step_snapshot']('步一')
    try:
        ns['step_snapshot']('步二')
        R['讀取失敗_step'] = {'停了': False}
    except ns['ScheduleDrift'] as e:
        R['讀取失敗_step'] = {'停了': True, '訊息': str(e)[:1500], 'stopped': str(ns['_SNAP']['stopped'])[:300]}
    fs = sorted(os.listdir(snapdir)) if os.path.isdir(snapdir) else []
    R['讀取失敗_step']['落檔'] = fs[-2:]
    if fs:
        R['讀取失敗_step']['落檔內容鍵'] = sorted(json.load(io.open(os.path.join(snapdir, fs[-1]), encoding='utf-8')))
    # 220 ②③:第 3 步把白名單外 Jim_Task_03 停用;另一輪只改白名單內的
    seq = [csv_out(BASE)] * 3 + [csv_out([dict(t, sched='Disabled', state='Disabled') if t['name'] == 'Jim_Task_03' else t for t in BASE])]
    ns, sl, em = mk([{'rc': 0, 'out': x} for x in seq])
    got = None
    for i, lab in enumerate(('步一', '步二', '步三', '步四'), 1):
        try:
            ns['step_snapshot'](lab)
        except ns['ScheduleDrift'] as e:
            got = {'停在第幾次快照': i, '訊息': str(e)[:600]}
            break
    R['白名單外停用'] = got
    one = [dict(t) for t in BASE] + [{'name': 'atlas_pack_drill_backup'}]
    seq = [csv_out(one)] * 2 + [csv_out(BASE)] * 10                # 重讀幾次都讀到同一份
    ns, sl, em = mk([{'rc': 0, 'out': x} for x in seq])
    got = None
    for i, lab in enumerate(('步一', '步二', '步三'), 1):
        try:
            ns['step_snapshot'](lab)
        except ns['ScheduleDrift'] as e:
            got = {'停在': i, '訊息': str(e)[:300]}
    R['白名單內消失'] = got
    files = sorted(os.listdir(snapdir))
    R['快照落檔一份'] = json.load(io.open(os.path.join(snapdir, files[0]), encoding='utf-8'))['tasks'][:1]
    # 217 ③④:A-4b 那一行原樣 —— check(名, task_state(t) == 進場前) 狀態不同
    ns, sl, em = mk([{'rc': 0, 'out': csv_out(BASE)}] * 5)
    pre = {'SMARTPN_AUTO_RUN': 'Disabled', 'SMARTPN_QUEUE_RESUME': 'Disabled'}
    now_state = {'SMARTPN_AUTO_RUN': 'Ready', 'SMARTPN_QUEUE_RESUME': 'Disabled'}
    for t in sorted(pre):
        ns['check']('A-4b Jim 既有排程 %s 前後完全相同' % t, now_state[t] == pre[t], '進場前=%s / 收尾後=%s' % (pre[t], now_state[t]))
    R['A-4b 狀態不同'] = {'RESULTS': ns['RESULTS'], '印出': em}
    # 218 ③ / 219 ③:sched_guard
    calls = []
    run = lambda a: (calls.append(list(a)), types.SimpleNamespace(returncode=0))[1]
    said = []
    r1 = sg.delete_task(run, 'SMARTPN_AUTO_RUN', who='b15', say=said.append)
    r2 = sg.disable_task(run, 'smartpn_auto_run', who='b15', say=said.append)
    r3 = sg.delete_task(run, 'SmartPN Flask Server', who='b15', say=said.append)
    r4 = sg.disable_task(run, 'SmartPN Flask Server', who='b15', say=said.append, require_ledger=False)
    R['sched_guard'] = {'刪 SMARTPN_AUTO_RUN': [r1[1], r1[2]], '停 smartpn_auto_run': [r2[1], r2[2]],
                        '刪 SmartPN Flask Server(白名單內、紀錄沒有)': [r3[1], r3[2]],
                        '停 SmartPN Flask Server require_ledger=False': [r4[1], r4[2]],
                        '實際送出的 schtasks': calls, 'say': said, 'OWN_TASKS': list(sg.OWN_TASKS),
                        'OLD_SYSTEM_TASKS': list(sg.OLD_SYSTEM_TASKS), 'in_whitelist(SMARTPN)': sg.in_whitelist('SMARTPN'),
                        'in_whitelist(SmartPN*)': sg.in_whitelist('SmartPN*'), '紀錄': sg.read_ledger()}
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'install_pack'))
    try:
        import takeover as tk
        st = types.SimpleNamespace(say=said.append)
        res = [{'name': 'SMARTPN_AUTO_RUN', 'xml': '<x/>', 'enabled': True, 'is_server': False},
               {'name': 'SmartPN Flask Server', 'xml': '<x/>', 'enabled': True, 'is_server': True}]
        R['takeover._allow_only'] = [t['name'] for t in tk.Takeover._allow_only(st, res, 'old')]
    except Exception as e:
        R['takeover._allow_only'] = '例外 %r' % e
    out['fn'] = R
    # 211 ③:5140 複本上刪一道、插一道
    db = os.path.join(BOX, 'b15_fn_seq.db')
    if os.path.exists(db):
        os.remove(db)
    ro_copy(db)
    FN = r'''
import os, sys, json, sqlite3
sys.path.insert(0, %(fb)r)
P = %(db)r
os.environ['ATLAS_DB'] = P; os.environ['SKIP_SCHEMA_GUARD'] = '1'
import database as db
db.DB_PATH = P
def seqs(m, seg, zone):
    c = sqlite3.connect(P)
    r = [x[0] for x in c.execute('SELECT seq FROM model_ie_process WHERE model_id=? AND segment=? AND zone=? ORDER BY seq', (m, seg, zone))]
    sid = c.execute('SELECT DISTINCT stage_id FROM model_ie_process WHERE model_id=? AND segment=? AND zone=?', (m, seg, zone)).fetchall()
    c.close(); return r, [x[0] for x in sid]
R = {}
for (m, seg, zone) in %(parts)r:
    s0, sid = seqs(m, seg, zone)
    d = db.delete_model_ie_row(m, 120, seg, zone, s0[0], user='b15', stage_id=sid[0])
    s1, _ = seqs(m, seg, zone)
    i = db.insert_model_ie_row_after(m, 120, seg, zone, s1[0], user='b15', stage_id=sid[0])
    s2, _ = seqs(m, seg, zone)
    R['%%s|%%s|%%s' %% (m, seg, zone)] = {'stage': sid, '前': s0, '刪第一道後': s1, '再插一道後': s2, '刪回': str(d)[:200], '插回': str(i)[:200]}
print('FN_OUT ' + json.dumps(R, ensure_ascii=False, default=str))
'''
    rows = list(csv.DictReader(io.open(SEQCSV, encoding='utf-8-sig')))
    pick = []
    for r in rows:                                   # 中間跳號一個、起點不是 1 一個
        k = (int(r['model_id']), r['段'], r['分區'])
        if ('跳號' in r['類型'] and not any('跳號' in x for x in [p[3] for p in pick])) or \
           (r['類型'] == '起點不是1' and not any(p[3] == '起點不是1' for p in pick)):
            pick.append(k + (r['類型'],))
    env = dict(os.environ, PYTHONIOENCODING='utf-8', TEMP=BOX, TMP=BOX)
    r = subprocess.run([PY, '-c', FN % {'fb': os.path.join(ROOT, 'flask_backend'), 'db': db, 'parts': [p[:3] for p in pick]}],
                       capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=300)
    line = [l for l in r.stdout.splitlines() if l.startswith('FN_OUT ')]
    out['211③'] = {'挑的分區': pick, '結果': json.loads(line[-1][7:]) if line else {'rc': r.returncode, 'stderr': r.stderr[-1500:]}}
    os.remove(db)
    # 211 ①:清單 75 分區對 5140 線上複本
    cx = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    same, diff = 0, []
    for r in rows:
        got = cx.execute('SELECT MIN(seq), MAX(seq), COUNT(*) FROM model_ie_process WHERE model_id=? AND segment=? AND zone=?',
                         (int(r['model_id']), r['段'], r['分區'])).fetchone()
        if tuple(got) == (int(r['最小序號']), int(r['最大序號']), int(r['列數'])):
            same += 1
        else:
            diff.append([r['model_id'], r['段'], r['分區'], got])
    out['211①'] = {'清單列數': len(rows), '相同': same, '不同': diff}
    # 211 ②:匯入來源的工序列最後更新時間
    out['211②'] = {'updated_by × 日': cx.execute("SELECT updated_by, substr(updated_at,1,10), COUNT(*) FROM model_ie_process GROUP BY 1,2 ORDER BY 2").fetchall(),
                   'source': cx.execute('SELECT source, COUNT(*) FROM model_ie_process GROUP BY 1').fetchall(),
                   '工序列數': cx.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]}
    try:
        out['schema_migrations'] = cx.execute("SELECT * FROM schema_migrations WHERE id >= 'M058' ORDER BY id").fetchall()
    except Exception as e:
        out['schema_migrations'] = 'err %r' % e
    cx.close()
    out['5140 收尾'] = fp5140()
    save('b15_fn.json', out)


# ══ scan:全樹掃描(經 heavy.py 類 1)══════════════════════════════════════
TXT_EXT = ('.py', '.bat', '.cmd', '.ps1', '.json', '.js', '.html', '.vbs', '.txt', '.md', '.csv')


def seg_scan():
    print('第 1 段 / 共 2 段:repo(git 追蹤檔)', flush=True)
    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    import sched_guard as sg
    own = list(sg.OWN_TASKS)
    files = [f for f in git('ls-files').splitlines() if f.lower().endswith(TXT_EXT[:9])]
    code = [f for f in files if not f.lower().endswith(('.md', '.txt', '.csv'))]
    del_re = re.compile(r'''(/delete\b|['"]/delete['"]|/change\b.*?/disable|['"]/DISABLE['"]|Unregister-ScheduledTask|Disable-ScheduledTask|DeleteTask\(|\.DeleteTask)''', re.I)
    pre_re = re.compile(r'''(SMARTPN\*|SmartPN\*|startswith\(\s*['"](?:smartpn|atlas)|re\.(?:search|match|compile)\([^\n]*?smartpn|'smartpn' in|"smartpn" in|-like\s+['"]\*?smartpn|findstr[^\n]*smartpn)''', re.I)
    sites, pref, lists, seqtxt = [], [], [], []
    seq_ui = re.compile(r'序號(?:不從|不是從|可能不|不連續|跳號|重排|說明)')
    for f in files:
        try:
            t = rd(os.path.join(ROOT, f))
        except OSError:
            continue
        for i, ln in enumerate(t.splitlines(), 1):
            if f in code and del_re.search(ln) and ('schtasks' in ln.lower() or 'scheduledtask' in ln.lower() or 'sched' in t[:0] or "'/delete'" in ln.lower() or "/delete" in ln.lower()):
                sites.append([f, i, ln.strip()[:220]])
            if f in code and pre_re.search(ln):
                pref.append([f, i, ln.strip()[:220]])
            if f in code and f != 'flask_backend/sched_guard.py':
                hit = sorted({n for n in own + ['atlas_pack_drill_old_server'] if n in ln})
                if len(hit) >= 2:
                    lists.append([f, i, hit])
            if f.lower().endswith(('.html', '.js')) and seq_ui.search(ln):
                seqtxt.append(['畫面', f, i, ln.strip()[:200]])
            if (os.path.basename(f).startswith('test_') or 'DEFECT' in f.upper()) and re.search(r'序號(?:不從|不是從)\s*1|刪道後序號|起點不是\s*1', ln):
                seqtxt.append(['測試/缺陷', f, i, ln.strip()[:200]])
    it = rd(os.path.join(ROOT, 'deploy_129', 'install_target.json'))
    out = {'HEAD': git('rev-parse', '--short', 'HEAD').strip(), '掃的檔數': len(files), '程式檔數': len(code),
           '刪停排程處': sites, '前綴正則處': pref, '同一行兩個以上排程名(第二份清單候選)': lists, '序號字樣': seqtxt,
           'install_target old_tasks': json.loads(it).get('cleanup', {}).get('old_tasks'),
           'old_tasks 都在白名單': all(sg.in_whitelist(n) for n in json.loads(it).get('cleanup', {}).get('old_tasks') or [])}
    save('b15_scan_repo.json', out)
    print('第 2 段 / 共 2 段:DC(扣 9_待刪、更新包)', flush=True)
    want = {'查證產出(兩個名字+離開碼)': lambda s: 'SMARTPN_QUEUE_RESUME' in s and 'SMARTPN_AUTO_RUN' in s and ('離開碼' in s or 'rc=' in s or 'returncode' in s),
            '逐處清單(sched_guard 或 C-1458 + 行號)': lambda s: ('C-1458' in s or 'C1458' in s or 'sched_guard' in s) and '逐處' in s,
            '5140 重啟紀錄(M061 + 10208.56)': lambda s: 'M061' in s and '10208.56' in s,
            '未解清單或缺陷清單的序號字樣': None, '環境污染,作廢重跑': lambda s: '環境污染' in s and '作廢重跑' in s}
    hits = {k: [] for k in want}
    n = 0
    for base, dirs, fs in os.walk(DC):
        rel = os.path.relpath(base, DC)
        if rel.split(os.sep)[0] in ('9_待刪',) or '更新包' in rel.split(os.sep) or '_SESSIONS' in rel.split(os.sep):
            dirs[:] = []
            continue
        for fn in fs:
            if not fn.lower().endswith(TXT_EXT):
                continue
            p = os.path.join(base, fn)
            try:
                if os.path.getsize(p) > 8 * 1024 * 1024:
                    continue
                s = rd(p)
            except OSError:
                continue
            n += 1
            rp = os.path.relpath(p, DC)
            for k, f in want.items():
                if f is None:
                    if ('未解' in fn or '缺陷' in fn) and re.search(r'序號(?:不從|不是從)\s*1|刪道後序號', s):
                        hits[k].append(rp)
                elif f(s):
                    hits[k].append(rp)
    save('b15_scan_dc.json', {'讀的檔數': n, '命中': hits})


# ══ rec:紀錄 ════════════════════════════════════════════════════════════
def seg_rec():
    print('第 1 段 / 共 1 段:rec', flush=True)
    out = {}
    lg = lambda *a: [l for l in git('log', '--date=iso', '--format=%h|%ad|%s', *a).splitlines()]
    out['提交'] = {k: lg('-1', c) for k, c in (('C-1458', C1458), ('C-1461', C1461), ('C-1474', C1474))}
    out['演練檔最後提交'] = {f: lg('-1', '--', f) for f in ('test_deploy_129_pack_drill.py', 'test_install_drill_v2.py', 'tools/run_drill_bg.py', 'tools/run_drill_segments.py')}
    out['v2 第一次提交'] = lg('--diff-filter=A', '--', 'test_install_drill_v2.py')
    pre, head = git('show', '%s^:test_deploy_129_pack_drill.py' % C1458), rd(DRILL)
    a4 = lambda t: [l.strip() for l in t.splitlines() if 'A-4b' in l or '_pre_jim_tasks = ' in l or 'task_state(_t) == _pre_jim_tasks' in l]
    out['A-4b C-1458 之前'] = a4(pre)
    out['A-4b HEAD'] = [l for l in a4(head) if not l.startswith('#')]
    v2 = rd(DRILL2)
    out['v2 演練'] = {'A-4b': 'A-4b' in v2, 'SMARTPN_AUTO_RUN': 'SMARTPN_AUTO_RUN' in v2, 'step_snapshot': 'step_snapshot' in v2,
                    'sched_snapshot': 'sched_snapshot' in v2, 'sched_guard': 'sched_guard' in v2,
                    'schtasks 行': [l.strip()[:160] for l in v2.splitlines() if 'schtasks' in l and not l.strip().startswith('#')]}
    rs = rd(os.path.join(ROOT, 'tools', 'run_drill_bg.py'))
    out['run_drill_bg 頭'] = rs.splitlines()[1:8]
    out['量記憶體字樣'] = {f: bool(re.search(r'FreePhysicalMemory|virtual_memory|ullAvailPhys|GlobalMemoryStatus|3\.5 ?GB', rd(os.path.join(ROOT, f))))
                       for f in ('tools/run_drill_bg.py', 'tools/run_drill_segments.py', 'test_install_drill_v2.py', 'test_deploy_129_pack_drill.py')}
    d1 = git('diff', '%s' % C1458, 'HEAD', '--', 'test_deploy_129_pack_drill.py')
    out['_sched_diff C-1458 版'] = re.search(r'^def _sched_diff\(.*?(?=^def )', git('show', '%s:test_deploy_129_pack_drill.py' % C1458), re.S | re.M).group(0)[:2500]
    out['_sched_diff HEAD'] = re.search(r'^def _sched_diff\(.*?(?=^def )', head, re.S | re.M).group(0)[:2500]
    out['SNAP_RETRY C-1461 版'] = [l for l in git('show', '%s:test_deploy_129_pack_drill.py' % C1461).splitlines() if 'range(1, 4)' in l or 'sleep(5)' in l or 'attempt' in l][:6]
    out['diff 行數 C-1458..HEAD'] = len(d1.splitlines())
    # 測試產物:排程快照資料夾、演練輸出
    sn = sorted(x for x in os.listdir(ART) if x.startswith('排程快照_'))
    out['排程快照資料夾'] = [[x, len(os.listdir(os.path.join(ART, x))), time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(os.path.join(ART, x))))] for x in sn]
    first = None
    for x in sn:
        for f in os.listdir(os.path.join(ART, x)):
            m = os.path.getmtime(os.path.join(ART, x, f))
            first = m if first is None or m < first else first
    out['最早一份快照時間'] = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(first)) if first else None
    # 算數的那一輪:現行包 A2 的演練(v2r9 段落紀錄)
    seg = rd(os.path.join(DC, '5_產出', '20261019_包A演練與出包結果', 'drill_v2r9_段落紀錄.txt'))
    out['v2r9 段'] = re.findall(r'結束:(\S+) exit=(\d+) 項數 (\d+)/(\d+)', seg)
    outs9 = [x for x in os.listdir(ART) if x.startswith('drill_v2r9_') and x.endswith('.out')]
    out['v2r9 輸出含七項指標'] = {x: ('model_key_blank' in rd(os.path.join(ART, x)) and '10208.56' in rd(os.path.join(ART, x))) for x in outs9}
    out['v2r9 輸出含排程快照'] = {x: ('排程快照' in rd(os.path.join(ART, x))) for x in outs9}
    out['20261014_r3 尾'] = [l for l in rd(os.path.join(ART, 'drill_20261014_r3.out')).splitlines() if '結果' in l or '逐步排程快照' in l][-3:]
    out['drill_*.exit'] = sorted(x for x in os.listdir(ART) if x.startswith('drill_') and x.endswith('.exit'))
    # xlsx / git remote
    x2 = r'D:\smartpn-1008\app\spec\IE_spec_Jim.xlsx'
    x1 = os.path.join(DC, '1_規格', 'IE規格書_Jim版.xlsx')
    out['xlsx'] = {p: [fsha(p)[:16], time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(p)))] for p in (x1, x2) if os.path.exists(p)}
    out['git remote'] = git('remote', '-v').strip()
    out['git tracked IE_spec_Jim'] = [f for f in git('ls-files').splitlines() if 'ie_spec_jim' in f.lower()]
    # 5140 站備份檔(檔名帶 1013 / 1014)
    st = r'D:\smartpn-station'
    out['站台備份檔 1013~1015'] = sorted(x for x in os.listdir(st) if re.search(r'2026101[345]', x))[:40]
    bk = os.path.join(st, 'backups')
    if os.path.isdir(bk):
        out['backups 1013~1015'] = sorted(x for x in os.listdir(bk) if re.search(r'2026101[345]', x))[:40]
    # 序號:畫面(只讀 flask_backend 與根的 html)
    save('b15_rec.json', out)


if __name__ == '__main__':
    {'fn': seg_fn, 'scan': seg_scan, 'rec': seg_rec}[sys.argv[1]]()
