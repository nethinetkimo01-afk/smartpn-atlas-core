# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 21 批(第 301~315 條)量測工具。沙盒樹沿用第 13 批那一棵(產品碼 = HEAD 產品碼,base 段逐檔驗)。

本批:20261009_舊系統遷移範圍與帳號 §一 §三 §四 §五 §七(同一份驗收節 (a)~(n))/ 開發站備份與C流水號 (1) §一~§三(同一份驗收節 (a)~(h))/
      20261010_欄名中越對照 v3 §條2 §條3 §條6 §條9 / 20261012_裁斷新增品包分區與MP加總定義 v2 §條1 §2-2 §2-4。
分段(每段一份落檔 `b21_<段>.json`,在 BOX):
  base 不開站:5140 指紋;沙盒樹 vs HEAD 產品碼逐檔;301~305 (a)(f)(g)(h)(i)(j)(m)(n)(庫 = 5140 線上複本 + 原始撈回檔);
       306~308 (f)(g)(h);311 程式;312 model_post_op;313 ③ / 315 ① xlsx;314 / 315 ② 分區清單來源
  api  沙盒站(庫 = 5140 線上複本):301~305 (c);306~308 (d);311 健康頁;312 API post 欄;313 ①②;314 API 分區順序
  ui   (類 4)沙盒站真瀏覽器:309;312;314
  svs  (類 4)spec_vs_system.py 原樣跑(庫 = 沙盒複本、輸出落 BOX):315 ③④
  end  5140 指紋(收尾)
不截圖;落檔只記數字、布林、我自己建的名字與值(Model 只記 id;帳號只記它在修正單第四節表裡的序號,不記帳號名)。沙盒帳號密碼每趟隨機、不落檔。
用法:python tools/acc_032_recheck_b21_probe.py <base|api|ui|svs|end>
"""
import csv
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13_probe as P13    # noqa: E402
import acc_032_recheck_b18_probe as P18    # noqa: E402

BOX, DC = P13.BOX, P13.DC
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv
P13.USERS['viewer'] = ('viewer', 'B21唯讀', 'read_only')
LIVE = P13.LIVE
fp5140 = P18.fp5140
OLD = os.path.join(DC, '5_產出', '舊系統資料_20261009')
RAW = os.path.join(OLD, 'raw')
XLSX = os.path.join(DC, '1_規格', 'IE規格書_Jim版.xlsx')
XLSX2 = r'D:\smartpn-1008\app\spec\IE_spec_Jim.xlsx'
SEGS3 = ('cutting', 'stitching', 'assembly')
SEGS4 = SEGS3 + ('stf',)
MIG_SPEC = os.path.join(DC, '1_規格', 'M1_IE', '歷史修正單', '規格書修正單_20261009_舊系統遷移範圍與帳號.md')
ROLE_OF = {'admin': 'admin', 'manager': 'manager', 'editor': 'data_entry', 'viewer': 'read_only'}


def acc_spec():
    """修正單 §四 角色對應表的 15 個帳號(順序照表)。執行時從修正單抽,不寫進本檔;只在記憶體用,落檔只記序號。
    「只讀 · 固定外移單位」那一列新系統欄寫「見條 16」,條 16:遷移時先建成 viewer。"""
    sec = io.open(MIG_SPEC, encoding='utf-8').read().split('## 四 · 角色對應', 1)[1].split('\n## ', 1)[0]
    out = []
    for l in sec.splitlines():
        cells = [x.strip() for x in l.strip().strip('|').split('|')]
        if len(cells) != 3 or cells[0] in ('舊系統', '') or set(cells[0]) <= set('-'):
            continue
        m = re.search(r'`(\w+)`', cells[1])
        role = ROLE_OF[m.group(1)] if m else ('read_only' if '條 16' in cells[1] else None)
        assert role, l
        # 主管那一格寫「帳號(英文顯示名)」;只讀那一格有一個帳號的括號(中文)是帳號名本身(條 15:帳號名原樣保留)⇒ 只去掉純英文字母的括號
        out += [(re.sub(r'\([A-Za-z]+\)$', '', u.strip().strip('`')), role) for u in cells[2].split('、')]
    assert len(out) == 15, len(out)
    return out


ACC_SPEC = acc_spec()
CUT_ORDER = ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印', '其它直工', '品包']


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def git(*a):
    r = subprocess.run(['git', '-c', 'core.quotepath=off'] + list(a), cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


def live_copy(name):
    p = os.path.join(BOX, name)
    if os.path.exists(p):
        os.remove(p)
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(p)
    s0.backup(d0)
    d0.close()
    s0.close()
    return p


def jl(p):
    return json.load(io.open(p, encoding='utf-8'))


def raw_headers():
    return sorted(int(x[7:]) for x in os.listdir(RAW) if x.startswith('header_'))


def raw_rows_n(h):
    n = 0
    d = os.path.join(RAW, 'header_%d' % h)
    for f in os.listdir(d):
        if f.startswith('cell_') and f.endswith('.json'):
            n += sum(len(z.get('rows') or []) for z in (jl(os.path.join(d, f)).get('zones') or []))
    return n


def raw_name(h):
    p = os.path.join(RAW, 'header_%d' % h, 'detail.json')
    return ((jl(p).get('header') or {}).get('model_name') or '') if os.path.exists(p) else ''


def meolr(db, mid):
    """工序列的 eolr 欄在 5140 庫全是 0(工序不分 EOLR 存);API 要帶 header 的 EOLR:有 120 取 120,否則 60。"""
    es = [r['eolr'] for r in q(db, 'SELECT DISTINCT h.eolr FROM ob_articles a JOIN ob_header h ON h.id=a.header_id WHERE a.model_id=?', mid)]
    return 120 if 120 in es else (60 if 60 in es else 120)


def pick_assign(db, mgr, ed, sql):
    """照 sql 給的順序,取第一顆指派 editor 回 200 的 Model(前置條件不成立的回 422,第 20 批已記)。"""
    tried = []
    cands = [x['model_id'] for x in q(db, sql)]
    for m in cands[:5]:
        st = mgr.call('POST', '/api/model/%d/assign' % m, {'user_id': ed})[0]
        tried.append([m, st])
        if st == 200:
            return m, tried
    # 5140 庫 96 顆 Model 的 model_key 全空(api 段第二趟實得:前 20 顆都 422 ASSIGN_PRECONDITION)⇒ 沒有一顆指派得了。
    # 要量「editor 存檔」的子項只能在沙盒庫先給第一顆候選一個 model_key(只改沙盒庫,記在落檔)再指派。
    m = cands[0]
    cx = sqlite3.connect(db)
    cx.execute("UPDATE model SET model_key=? WHERE id=?", ('B21K%d' % m, m))
    cx.commit()
    cx.close()
    st = mgr.call('POST', '/api/model/%d/assign' % m, {'user_id': ed})[0]
    tried.append([m, '沙盒庫補 model_key 後', st])
    if st != 200:
        raise SystemExit('補 model_key 後仍指派不了:%s' % tried)
    return m, tried


# ══ base ═════════════════════════════════════════════════════════════════════
def seg_base():
    P13.seg_banner(1, 1, 'base')
    stt = P13.state()
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip()}
    rc, d = git('diff', '--name-only', '558f616', 'HEAD', '--', '.', ':!tools')
    out['產品碼 558f616(第 20 批量的那一版)→ HEAD 有變的檔'] = [x for x in d.splitlines() if x]
    rc, st0 = git('status', '--porcelain', '--', '.', ':!tools')
    out['本工作樹產品碼未提交改動'] = [x for x in st0.splitlines() if not x.startswith('??')]
    rc, ls = git('ls-files', '--', '.', ':!tools')
    diff, eol, miss, n = [], [], [], 0
    for path in ls.splitlines():
        p = os.path.join(stt['root'], path)
        n += 1
        if not os.path.isfile(p):
            miss.append(path)
            continue
        a, b = open(p, 'rb').read(), open(os.path.join(ROOT, path), 'rb').read()
        if a != b:
            (eol if a.replace(b'\r\n', b'\n') == b.replace(b'\r\n', b'\n') else diff).append(path)
    out['沙盒樹 vs HEAD 產品碼'] = {'追蹤檔數': n, '只差行尾的檔數': len(eol), '去掉行尾差仍不同': diff[:20], '去掉行尾差仍不同數': len(diff),
                                   '沙盒樹沒有': miss[:20], '沙盒樹沒有數': len(miss)}
    # ── 301~305 ──
    dbp = live_copy('b21_base_live.db')
    c = sqlite3.connect(dbp)
    c.row_factory = sqlite3.Row
    Q = lambda s, *a: [tuple(r) for r in c.execute(s, a).fetchall()]
    hs = raw_headers()
    names = {h: raw_name(h) for h in hs}
    h1609 = [h for h in hs if '1609' in names[h]]
    sys_h = [r[0] for r in Q('SELECT id FROM ob_header ORDER BY id')]
    sys_raw = sorted(h - 100000 if h >= 100000 else h for h in sys_h)
    want = [h for h in hs if h not in h1609]
    M = {}
    M['(a)'] = {'原始撈回 header 數': len(hs), '其中 1609': len(h1609), '應進新系統(121 扣 1609)': len(want), '系統 ob_header 數': len(sys_h),
                '系統 id ≥ 100000 的數': sum(1 for h in sys_h if h >= 100000),
                '應進而系統沒有的 header 數': len(set(want) - set(sys_raw)), '應進而系統沒有的 header(原始 id)': sorted(set(want) - set(sys_raw)),
                '系統有而不在應進清單的 header 數': len(set(sys_raw) - set(want))}
    missing = sorted(set(want) - set(sys_raw))
    M['(a) 沒進的 header:原始工序列數'] = {h: raw_rows_n(h) for h in missing}
    M['(f)'] = {'系統 ob_header 名稱含 1609': Q("SELECT COUNT(*) FROM ob_header WHERE model_name LIKE '%1609%'")[0][0],
                '系統 model 名稱含 1609': Q("SELECT COUNT(*) FROM model WHERE display_name LIKE '%1609%' OR model_key LIKE '%1609%'")[0][0],
                '系統 ob_header id 含 1609 那幾個(原始 id + 100000)': sum(1 for h in h1609 if h + 100000 in sys_h or h in sys_h),
                '原始撈回檔 1609 的 header 資料夾都在': all(os.path.isdir(os.path.join(RAW, 'header_%d' % h)) for h in h1609)}
    M['(g)'] = {'ob_header 名稱含 Target Output': Q("SELECT COUNT(*) FROM ob_header WHERE model_name LIKE '%Target Output%'")[0][0],
                'model 名稱含 Target Output': Q("SELECT COUNT(*) FROM model WHERE display_name LIKE '%Target Output%' OR model_key LIKE '%Target Output%'")[0][0],
                'ob_header eolr 空': Q('SELECT COUNT(*) FROM ob_header WHERE eolr IS NULL')[0][0],
                'ob_header eolr 分布': Q('SELECT eolr, COUNT(*) FROM ob_header GROUP BY eolr')}
    # (h) 每個鞋型(ob_header.model_name)有一個同名 Model、其 ART 全掛在上面;沒有 ART 掛兩個 Model
    shoe = Q('SELECT DISTINCT model_name FROM ob_header')
    no_same, art_off = 0, 0
    for (nm,) in shoe:
        mids = [r[0] for r in Q('SELECT id FROM model WHERE display_name=?', nm)]
        if len(mids) != 1:
            no_same += 1
            continue
        art_off += Q('SELECT COUNT(*) FROM ob_articles a JOIN ob_header h ON h.id=a.header_id WHERE h.model_name=? AND (a.model_id IS NULL OR a.model_id<>?)', nm, mids[0])[0][0]
    M['(h)'] = {'鞋型數(ob_header 不同名稱)': len(shoe), '沒有恰好一個同名 Model 的鞋型數': no_same, '鞋型的 ART 沒掛在同名 Model 上的列數': art_off,
                'ART 掛兩個以上 Model 的 ART 數': Q('SELECT COUNT(*) FROM (SELECT art FROM ob_articles WHERE model_id IS NOT NULL GROUP BY art HAVING COUNT(DISTINCT model_id)>1)')[0][0],
                'model 數': Q('SELECT COUNT(*) FROM model')[0][0]}
    # (i)(m) 帳號
    us = {r['username']: dict(r) for r in c.execute('SELECT username, role, active, locked, password_hash, must_change_password FROM sys_users')}
    acc = []
    for i, (u, role) in enumerate(ACC_SPEC, 1):
        x = us.get(u)
        acc.append({'序號': i, '在': x is not None, '角色對': bool(x) and x['role'] == role, 'active': x and x['active'], 'locked': x and x['locked'],
                    '有密碼': bool(x and x['password_hash'])})
    M['(i) 修正單第四節 15 個帳號'] = acc
    M['(i) 在的數 / 角色對的數'] = [sum(a['在'] for a in acc), sum(a['角色對'] for a in acc)]
    M['(i) 系統帳號總數'] = len(us)
    M['(m) 序號 13~15 是 viewer 且有密碼'] = [[a['序號'], a['在'], a['角色對'], a['有密碼']] for a in acc[12:]]
    M['(m) 全庫 password_hash 空的帳號數'] = sum(1 for x in us.values() if not x['password_hash'])
    # (j) 指派關係:原始 assignments.json(逐 header)vs 系統 ie_assignments(header_id = 原始 + 100000)
    uid = {r[0]: r[1] for r in Q('SELECT id, username FROM sys_users')}
    jcmp = {'比的 header 數': 0, '原始指派條數': 0, '系統少的條數': 0, '系統多的條數': 0, '有差的 header 數': 0, '原始 assignments 格式樣本鍵': None}
    for h in want:
        p = os.path.join(RAW, 'header_%d' % h, 'assignments.json')
        if not os.path.exists(p):
            continue
        j = jl(p)
        lst = j.get('assignments') if isinstance(j, dict) else j
        if jcmp['原始 assignments 格式樣本鍵'] is None and lst:
            jcmp['原始 assignments 格式樣本鍵'] = sorted(lst[0].keys()) if isinstance(lst[0], dict) else type(lst[0]).__name__
        old = set()
        for a in lst or []:
            if isinstance(a, dict):
                old.add(a.get('username') or a.get('user') or a.get('name'))
        new = {uid.get(r[0]) for r in Q('SELECT user_id FROM ie_assignments WHERE header_id IN (?, ?)', h + 100000, h)}
        jcmp['比的 header 數'] += 1
        jcmp['原始指派條數'] += len(old)
        jcmp['系統少的條數'] += len(old - new)
        jcmp['系統多的條數'] += len(new - old)
        jcmp['有差的 header 數'] += old != new
    M['(j)'] = jcmp
    # (n) epph 四欄
    epph_cols = []
    for (t,) in Q("SELECT name FROM sqlite_master WHERE type='table'"):
        cols = [r[1] for r in c.execute('PRAGMA table_info("%s")' % t)]
        if 'epph' in t.lower() or any('epph' in x.lower() for x in cols):
            epph_cols.append([t, cols, Q('SELECT COUNT(*) FROM "%s"' % t)[0][0]])
    M['(n)'] = {'名稱含 epph 的表 / 欄(表, 欄, 列數)': epph_cols, '原始 epph四欄_畫面原值.json 在': os.path.exists(os.path.join(OLD, 'epph四欄_畫面原值.json')),
                '原始 detail.json 含 epph 的 header 數': sum(1 for h in hs if os.path.exists(os.path.join(RAW, 'header_%d' % h, 'detail.json'))
                                                        and (jl(os.path.join(RAW, 'header_%d' % h, 'detail.json')).get('header') or {}).get('epph'))}
    M['(e) 原始 121 個 header 四段 0 列的數'] = sum(1 for h in hs if raw_rows_n(h) == 0)
    out['301~305'] = M
    # ── 312 model_post_op ──
    mp_models = [r[0] for r in Q('SELECT DISTINCT model_id FROM model_post_op WHERE active=1')]
    has_rows = [r[0] for r in Q('SELECT DISTINCT model_id FROM model_ie_process')]
    out['312'] = {'model_post_op 列數 / active': Q('SELECT COUNT(*), SUM(active=1) FROM model_post_op')[0],
                  '有 active post 工序的 Model 數': len(mp_models), '有工序列的 Model 數': len(has_rows),
                  '有工序列、沒有任何 active post 工序的 Model': [m for m in has_rows if m not in mp_models][:20],
                  '有工序列、有 active post 工序的 Model(前 10)': [m for m in has_rows if m in mp_models][:10],
                  'Model 125 在 / 有工序 / post 工序列數': [Q('SELECT COUNT(*) FROM model WHERE id=125')[0][0], Q('SELECT COUNT(*) FROM model_ie_process WHERE model_id=125')[0][0],
                                                       Q('SELECT COUNT(*) FROM model_post_op WHERE model_id=125')[0][0]],
                  'Model 3 在 / 有工序 / active post 工序列數': [Q('SELECT COUNT(*) FROM model WHERE id=3')[0][0], Q('SELECT COUNT(*) FROM model_ie_process WHERE model_id=3')[0][0],
                                                          Q('SELECT COUNT(*) FROM model_post_op WHERE model_id=3 AND active=1')[0][0]]}
    out['309 庫'] = {'model_ie_process process_name_vi 非空': Q("SELECT COUNT(*) FROM model_ie_process WHERE TRIM(COALESCE(process_name_vi,''))<>''")[0][0],
                     'process_name 非空': Q("SELECT COUNT(*) FROM model_ie_process WHERE TRIM(COALESCE(process_name,''))<>''")[0][0],
                     'model_post_op name_vi 非空': Q("SELECT COUNT(*) FROM model_post_op WHERE TRIM(COALESCE(name_vi,''))<>''")[0][0]}
    c.close()
    os.remove(dbp)
    # ── 306~308 (f) 5140 排程 ──
    r = subprocess.run(['schtasks', '/query', '/fo', 'csv', '/v'], capture_output=True)
    txt = r.stdout.decode('cp950', errors='replace')
    rows = list(csv.reader(io.StringIO(txt)))
    hdr = rows[0] if rows else []
    tasks = []
    if hdr:
        iN, iR = hdr.index('TaskName') if 'TaskName' in hdr else 1, None
        for k in ('Task To Run', '要執行的工作'):
            if k in hdr:
                iR = hdr.index(k)
        iS = None
        for k in ('Scheduled Task State', '排定的工作狀態'):
            if k in hdr:
                iS = hdr.index(k)
        seen = set()
        for row in rows[1:]:
            if len(row) != len(hdr) or row == hdr:
                continue
            nm, run = row[iN], row[iR] if iR is not None else ''
            st_ = row[iS] if iS is not None else ''
            if re.search(r'smartpn|atlas|station|backup|備份|flask', nm + ' ' + run, re.I) and nm not in seen:
                seen.add(nm)
                tasks.append({'名稱': nm, '狀態': st_, '跑的東西': run[:200]})
    out['306~308 (f) 5140 排程(名稱或命令含 smartpn / atlas / station / backup / 備份 / flask)'] = {'schtasks rc': r.returncode, '表頭欄數': len(hdr), '工作': tasks}
    # ── (g) 動工前備份 ──
    bd = r'D:\smartpn-station\backup\開發站動工前'
    G = []
    for f in sorted(os.listdir(bd)):
        if not f.endswith('.db'):
            continue
        cc = sqlite3.connect('file:%s?mode=ro&immutable=1' % os.path.join(bd, f).replace('\\', '/'), uri=True)
        ic = cc.execute('PRAGMA integrity_check').fetchone()[0]
        cc.close()
        m = re.match(r'^\d{8}_\d{4}_(.+)\.db$', f)
        G.append({'檔名': f, '檔名帶用途字樣': bool(m and re.search(r'[\u4e00-\u9fff]', m.group(1))), 'integrity_check': ic})
    out['306~308 (g) 開發站動工前備份'] = {'夾': bd, '份數': len(G), '帶用途字樣的份數': sum(x['檔名帶用途字樣'] for x in G),
                                         'integrity ok 份數': sum(x['integrity_check'] == 'ok' for x in G), '逐份': G}
    # ── (h) CHANGE_LOG 重號 / 空號 ──
    clp = [os.path.join(DC, '3_過程', '08_CHANGE_LOG.md')] + sorted(os.path.join(DC, '3_過程', '封存', f) for f in os.listdir(os.path.join(DC, '3_過程', '封存')) if f.startswith('08_CHANGE_LOG'))
    nums = []
    for p in clp:
        for l in rd(p).splitlines():
            m = re.match(r'^#{2,3}\s*C-(\d{3,5})\b', l)
            if m:
                nums.append(int(m.group(1)))
    cnt = {}
    for x in nums:
        cnt[x] = cnt.get(x, 0) + 1
    dup = sorted(k for k, v in cnt.items() if v > 1)
    gaps = [k for k in range(min(nums), max(nums) + 1) if k not in cnt] if nums else []
    txt_all = ''.join(rd(p) for p in clp)
    out['306~308 (h) CHANGE_LOG'] = {'檔': [os.path.basename(p) for p in clp], '標題 C 號個數': len(nums), '最小 / 最大': [min(nums), max(nums)] if nums else None,
                                    '重號數': len(dup), '重號(前 30)': dup[:30], '空號數': len(gaps), '空號(前 30)': gaps[:30],
                                    'C-1268~C-1339 範圍內 重號 / 空號': [len([k for k in dup if 1268 <= k <= 1339]), len([k for k in gaps if 1268 <= k <= 1339])],
                                    'CHANGE_LOG 裡含「C-1268」且含「C-1339」的行': sum(1 for l in txt_all.splitlines() if 'C-1268' in l and 'C-1339' in l),
                                    '5_產出 / 3_過程 第一層名稱含 1268 或 清查': [x for x in os.listdir(os.path.join(DC, '5_產出')) + os.listdir(os.path.join(DC, '3_過程'))
                                                                          if '1268' in x or ('C流水號' in x) or ('清查' in x and 'C' in x)]}
    # ── 311 程式 ──
    vi = rd(os.path.join(ROOT, 'flask_backend', 'version_info.py'))
    code_lines = [l for l in vi.splitlines() if 'update_state' in l and not l.strip().startswith('#') and '"""' not in l and "'''" not in l]
    out['311 version_info.py 非註解行含 update_state'] = code_lines
    # ── 313 ③ / 315 ① xlsx ──
    from openpyxl import load_workbook
    wb = load_workbook(XLSX, read_only=True, data_only=True)
    hit = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            hit += sum(1 for v in row if isinstance(v, str) and '品包' in v)
    wb.close()
    out['313 ③ / 315 ① xlsx'] = {'規格夾那一份 sha256': fsha(XLSX), '另一份(D:\\smartpn-1008\\app\\spec)在': os.path.exists(XLSX2),
                                 '另一份 sha256': fsha(XLSX2) if os.path.exists(XLSX2) else None, '兩份相同': os.path.exists(XLSX2) and fsha(XLSX) == fsha(XLSX2),
                                 '規格夾那一份 修改時間': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(XLSX))),
                                 'xlsx 全頁籤含「品包」的格數': hit}
    sys.path.insert(0, os.path.join(stt['root'], 'flask_backend'))
    os.environ['ATLAS_IE_SPEC_XLSX'] = XLSX
    import ie_excel_source as X
    ez = X.expected_zones()
    out['314 / 315 ② ie_excel_source.expected_zones()'] = {'cutting 順序': [z for sg, z, src in ez if sg == 'cutting'],
                                                          '品包 的來源標籤': [src for sg, z, src in ez if z == '品包'], '總區數': len(ez),
                                                          'EXTRA_ZONES': [list(x) for x in X.EXTRA_ZONES]}
    out['5140 收尾'] = fp5140()
    save('b21_base.json', out)
    return 0


# ══ api ══════════════════════════════════════════════════════════════════════
def health_open(srv):
    with urllib.request.urlopen(srv.base + '/api/health', timeout=10) as r:
        return r.status, json.loads(r.read().decode('utf-8'))


def seg_api():
    P13.seg_banner(1, 1, 'api')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6051, 'b21api')
    try:
        db = srv.db
        mgr, ca = Client(srv, 'manager'), Client(srv, 'admin')
        # ── 301~305 (c):舊系統 sum.json 段層 operators vs 新系統 API 段實際 / 段理論 ──
        mids = [x['model_id'] for x in q(db, 'SELECT DISTINCT model_id FROM model_ie_process ORDER BY model_id')]
        C = {'比的格': 0, '= seg_actual': 0, '= seg_theory': 0, '兩個都不等': 0, '舊值空(不比)': 0, '樣本(都不等)': [], '分段(都不等)': {}}
        cache = {}
        for mid in mids:
            hs = q(db, 'SELECT DISTINCT h.id, h.eolr FROM ob_articles a JOIN ob_header h ON h.id=a.header_id WHERE a.model_id=? ORDER BY h.id', mid)
            for h in hs:
                if h['eolr'] is None:
                    continue
                e = int(h['eolr'])
                rid = h['id'] - 100000 if h['id'] >= 100000 else h['id']
                p = os.path.join(RAW, 'header_%d' % rid, 'sum_e%d.json' % e)
                if not os.path.exists(p):
                    p = os.path.join(RAW, 'header_%d' % rid, 'sum.json')
                if not os.path.exists(p):
                    continue
                old = jl(p)
                for seg in SEGS3:
                    ov = (old.get(seg) or {}).get('operators')
                    if ov is None:
                        C['舊值空(不比)'] += 1
                        continue
                    k = (mid, e, seg)
                    if k not in cache:
                        st, j = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, e, seg))
                        cache[k] = (j.get('seg_actual'), j.get('seg_theory'))
                    sa, sth = cache[k]
                    C['比的格'] += 1
                    eq = lambda a, b: a is not None and abs(float(a) - float(b)) <= 1e-6 * max(1, abs(float(b)))
                    ea, et = eq(sa, ov), eq(sth, ov)
                    C['= seg_actual'] += ea
                    C['= seg_theory'] += et
                    if not ea and not et:
                        C['兩個都不等'] += 1
                        C['分段(都不等)'][seg] = C['分段(都不等)'].get(seg, 0) + 1
                        dd = abs(float(sth) - float(ov)) if sth is not None else None
                        C['都不等裡 新 seg_theory 空'] = C.get('都不等裡 新 seg_theory 空', 0) + (dd is None)
                        C['都不等裡 |seg_theory − 舊| ≤ 0.05'] = C.get('都不等裡 |seg_theory − 舊| ≤ 0.05', 0) + (dd is not None and dd <= 0.05)
                        C['都不等裡 |seg_theory − 舊| > 1'] = C.get('都不等裡 |seg_theory − 舊| > 1', 0) + (dd is not None and dd > 1)
                        if len(C['樣本(都不等)']) < 8:
                            C['樣本(都不等)'].append({'model': mid, 'header': h['id'], 'eolr': e, '段': seg, '舊 operators': ov, '新 seg_actual': sa, '新 seg_theory': sth})
        out['301~305 (c)'] = C
        # ── 311 健康頁 ──
        st, hj = health_open(srv)
        rcg, head = git('rev-parse', '--short', 'HEAD')
        vals = json.dumps(hj, ensure_ascii=False)
        H = {'免登入 status': st, '鍵': sorted(hj.keys()), '鍵數': len(hj), 'commit': hj.get('commit'), 'started_at': hj.get('started_at'), 'db_file': hj.get('db_file'),
             'HEAD 短雜湊(本工作樹)': head.strip(), '值裡有磁碟代號或路徑分隔': bool(re.search(r'[A-Za-z]:[\\/]|\\\\', vals)),
             'db_file = 沙盒庫檔名': hj.get('db_file') == os.path.basename(db)}
        # 改 update_state.json 後重起,健康頁 commit / build / batch 變不變
        stp = os.path.join(stt['root'], 'flask_backend', 'data', 'update_state.json')
        had = os.path.exists(stp)
        bak = rd(stp) if had else None
        out['311'] = H
    finally:
        srv.stop()
    try:
        io.open(stp, 'w', encoding='utf-8').write(json.dumps({'batch': 987, 'commit': 'b21fake', 'build': 'b21fakebuild'}))
        srv2 = Srv(stt['root'], 6052, 'b21h2')
        try:
            st2, hj2 = health_open(srv2)
        finally:
            srv2.stop()
    finally:
        if had:
            io.open(stp, 'w', encoding='utf-8', newline='').write(bak)
        elif os.path.exists(stp):
            os.remove(stp)
    out['311']['改 update_state.json 後'] = {'commit 不變': hj2.get('commit') == hj.get('commit'), 'build 不變': hj2.get('build') == hj.get('build'),
                                            'batch 不變': hj2.get('batch') == hj.get('batch'), '值含 b21fake': 'b21fake' in json.dumps(hj2),
                                            '原本有 update_state.json': had, '收尾已還原': (rd(stp) == bak) if had else (not os.path.exists(stp))}
    srv = Srv(stt['root'], 6053, 'b21api2')
    try:
        db = srv.db
        mgr, ce = Client(srv, 'manager'), Client(srv, 'editor')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        # ── 312 API post 欄 ──
        nopost = [m for (m,) in [(x['model_id'],) for x in q(db, 'SELECT DISTINCT model_id FROM model_ie_process ORDER BY model_id')]
                  if one(db, 'SELECT COUNT(*) FROM model_post_op WHERE model_id=? AND active=1', m) == 0]
        withpost = [x['model_id'] for x in q(db, 'SELECT DISTINCT p.model_id FROM model_ie_process p JOIN model_post_op o ON o.model_id=p.model_id AND o.active=1 ORDER BY p.model_id')]
        P = {'沒有 post 工序的 Model 數': len(nopost), '有 post 工序的 Model 數': len(withpost), '沒有的:API 各區 post 欄名非空的 Model': [], '有的:API 與庫不一致(Model, 段, 區)': [],
             '有的:比的 (Model, 段, 區) 數': 0, 'zone 鍵樣本': None}
        for mid in nopost:
            e = meolr(db, mid)
            for seg in SEGS4:
                st, j = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, e, seg))
                for z in j.get('zones') or []:
                    if P['zone 鍵樣本'] is None:
                        P['zone 鍵樣本'] = sorted(z.keys())
                    pf = z.get('post_fields') or []
                    if pf:
                        P['沒有的:API 各區 post 欄名非空的 Model'].append([mid, seg, z.get('zone'), len(pf)])
        for mid in withpost[:15]:
            e = meolr(db, mid)
            for seg in SEGS4:
                st, j = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, e, seg))
                for z in j.get('zones') or []:
                    dbn = sorted(r['name_zh'] for r in q(db, 'SELECT name_zh FROM model_post_op WHERE model_id=? AND segment=? AND zone=? AND active=1', mid, seg, z['zone']))
                    apin = sorted(str(p.get('label')) for p in (z.get('post_fields') or []))
                    if dbn or apin:
                        P['有的:比的 (Model, 段, 區) 數'] += 1
                        if dbn != apin:
                            P['有的:API 與庫不一致(Model, 段, 區)'].append([mid, seg, z['zone'], len(dbn), len(apin)])
        out['312 API'] = P
        # ── 313 / 314:挑一顆有裁斷工序的 Model,指派 editor ──
        # 第三趟用裁斷機列最多的 Model 70:92 列全空值(段理論 0、段實際空),量不出合計;改用其它直工有列的 Model 由小排起(Model 3 裁斷有實際人數)
        mid, tried = pick_assign(db, mgr, ed, "SELECT model_id FROM model_ie_process WHERE segment='cutting' AND zone='其它直工' GROUP BY model_id ORDER BY model_id")
        e = meolr(db, mid)
        out['313 / 314 樣本'] = {'model': mid, 'eolr': e, '試過的(Model, 指派 status)': tried}
        st, j0 = ce.call('GET', '/api/model/%d/ie?eolr=%d&segment=cutting' % (mid, e))
        out['314 API 裁斷分區順序'] = [z['zone'] for z in j0.get('zones') or []]
        # 313 ①:API 回的「MP」欄 vs 段理論 / 段實際
        M1 = []
        for seg in SEGS4:
            st, j = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, e, seg))
            tot = 0.0
            for z in j.get('zones') or []:
                for row in z.get('rows') or []:
                    v = row.get('actual_operators')
                    tot += float(v) if v not in (None, '') else 0.0
                    for pv in row.get('post_values') or []:
                        a = pv.get('act')
                        tot += float(a) if a not in (None, '') else 0.0
            M1.append({'段': seg, 'seg_mp': j.get('seg_mp'), 'seg_theory': j.get('seg_theory'), 'seg_actual': j.get('seg_actual'), '我加的全部實際人數': round(tot, 6),
                       'seg_mp = seg_theory': j.get('seg_mp') == j.get('seg_theory'), 'seg_mp = seg_actual': j.get('seg_mp') == j.get('seg_actual'),
                       '各區 zone_mp = zone_theory': all(z.get('zone_mp') == z.get('zone_theory') for z in j.get('zones') or [])})
        out['313 ① API 的 MP 欄'] = M1
        # 313 ②:其它直工 / 品包 各插一列、各填實際人數 7,並試填正常時間 / 標時 / 理論人數
        R2 = {}

        def segsum():
            st, j = ce.call('GET', '/api/model/%d/ie?eolr=%d&segment=cutting' % (mid, e))
            zz = {z['zone']: z for z in j.get('zones') or []}
            return j, zz
        for zone in ('其它直工', '品包'):
            j1, zz1 = segsum()
            st, ji = ce.call('POST', '/api/model/%d/ie_row' % mid, {'eolr': e, 'segment': 'cutting', 'zone': zone, 'after_seq': 0})
            j2, zz2 = segsum()
            rows = (zz2.get(zone) or {}).get('rows') or []
            r0 = rows[0] if rows else {}
            body = {'eolr': e, 'segment': 'cutting', 'zone': zone, 'seq': r0.get('seq'), 'actual_operators': 7, 'normal_time': 50, 'standard_time': 55,
                    'allowance_pct': 10, 'base_row_version': r0.get('row_version')}
            st2, js = ce.call('POST', '/api/model/%d/ie_rows' % mid, {'eolr': e, 'segment': 'cutting', 'rows': [body]})
            j3, zz3 = segsum()
            z3 = zz3.get(zone) or {}
            dbrow = q(db, 'SELECT (SELECT a.actual_operators FROM model_ie_row_actual a WHERE a.row_id=p.id AND a.eolr=?) AS act, normal_time, standard_time, allowance_pct '
                          'FROM model_ie_process p WHERE model_id=? AND segment=? AND zone=? AND seq=?', e, mid, 'cutting', zone, r0.get('seq'))
            f = lambda x: float(x or 0)
            R2[zone] = {'插列': [st, ji.get('ok'), ji.get('error')], '插列後本區列數': len(rows), '插列前本區列數': len((zz1.get(zone) or {}).get('rows') or []),
                        '庫這一區的列(eolr, row_eolr, seq, stage_id)': [list(x.values()) for x in q(db, "SELECT eolr, row_eolr, seq, stage_id FROM model_ie_process WHERE model_id=? AND segment='cutting' AND zone=?", mid, zone)],
                        '存檔': [st2, js.get('ok'), js.get('error')],
                        '庫那一列(實際, 正常, 標時, 寬放)': [list(x.values()) if isinstance(x, dict) else list(x) for x in dbrow],
                        '本區 zone_actual / zone_ie_sec / zone_theory(存後)': [z3.get('zone_actual'), z3.get('zone_ie_sec'), z3.get('zone_theory')],
                        '段 seg_actual 前 → 後': [j2.get('seg_actual'), j3.get('seg_actual')], '段 seg_ie_sec 前 → 後': [j2.get('seg_ie_sec'), j3.get('seg_ie_sec')],
                        '段 seg_theory 前 → 後': [j2.get('seg_theory'), j3.get('seg_theory')],
                        '實際人數合計 +7': abs(f(j3.get('seg_actual')) - f(j2.get('seg_actual')) - 7) < 1e-9,
                        '標時合計不動': abs(f(j3.get('seg_ie_sec')) - f(j2.get('seg_ie_sec'))) < 1e-9,
                        '理論人數合計不動': abs(f(j3.get('seg_theory')) - f(j2.get('seg_theory'))) < 1e-9,
                        '列鍵': sorted(((z3.get('rows') or [{}])[0]).keys())[:80]}
        out['313 ②'] = R2
        # ── 306~308 (d):editor 一直存檔的同時跑備份 ──
        # 第一趟用庫裡第 1 列的 seq、帶 eolr = 庫的 eolr 欄(全是 0)⇒ API 沒有那一區,writer 一次都沒寫到;改成從 API 取
        seq = [r for z in segsum()[0].get('zones') or [] if z['zone'] == '裁斷機' for r in z['rows']][0]['seq']
        stop, wrote, errs = threading.Event(), [], []

        def writer():
            ce2 = Client(srv, 'editor')
            v = 1
            while not stop.is_set():
                st_, jj = ce2.call('GET', '/api/model/%d/ie?eolr=%d&segment=cutting' % (mid, e))
                r_ = [r for z in jj.get('zones') or [] if z['zone'] == '裁斷機' for r in z['rows'] if r['seq'] == seq][0]
                st_, js_ = ce2.call('POST', '/api/model/%d/ie_rows' % mid, {'eolr': e, 'segment': 'cutting', 'rows': [
                    {'eolr': e, 'segment': 'cutting', 'zone': '裁斷機', 'seq': seq, 'actual_operators': v, 'base_row_version': r_.get('row_version')}]})
                (wrote if st_ == 200 and js_.get('ok') else errs).append(v if st_ == 200 else [st_, js_.get('error')])
                v += 1
        th = threading.Thread(target=writer)
        th.start()
        time.sleep(2)
        bks = []
        for _ in range(3):
            t0 = time.time()
            st, jb = mgr.call('POST', '/api/backup/run')
            bks.append({'status': st, 'ok': jb.get('ok'), 'error': jb.get('error'), '秒': round(time.time() - t0, 2),
                        'path': (jb.get('result') or {}).get('path'), 'verify': (jb.get('result') or {}).get('verify') or (jb.get('result') or {}).get('verified'),
                        'result 鍵': sorted((jb.get('result') or {}).keys())})
            time.sleep(1)
        stop.set()
        th.join(60)
        D = {'備份': bks, '期間存檔成功次數': len(wrote), '期間存檔失敗': errs[:5], '存檔失敗次數': len(errs)}
        chk = []
        for b in bks:
            p = b.get('path')
            if not p or not os.path.exists(p):
                chk.append({'檔在': False})
                continue
            cc = sqlite3.connect('file:%s?mode=ro&immutable=1' % p.replace('\\', '/'), uri=True)
            ic = cc.execute('PRAGMA integrity_check').fetchone()[0]
            # 第四趟查 model_ie_process.actual_operators 全是空:實際人數依 EOLR 存在 model_ie_row_actual(row_id, eolr)
            v = cc.execute("SELECT a.actual_operators FROM model_ie_row_actual a JOIN model_ie_process p ON p.id=a.row_id WHERE p.model_id=? AND p.segment='cutting' "
                           "AND p.zone='裁斷機' AND p.seq=? AND a.eolr=?", (mid, seq, e)).fetchone()
            n = cc.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
            cc.close()
            chk.append({'檔在': True, '在沙盒備份夾': os.path.dirname(os.path.abspath(p)) == os.path.abspath(srv.bk), 'integrity_check': ic,
                        '那一格的值': v[0] if v else None, '那一格的值是寫過的值之一': bool(v) and (v[0] in wrote or v[0] in (None,)) ,
                        'model_ie_process 列數': n})
        D['備份檔檢查'] = chk
        D['沙盒庫 model_ie_process 列數(收尾)'] = one(db, 'SELECT COUNT(*) FROM model_ie_process')
        out['306~308 (d)'] = D
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b21_api.json', out)
    return 0


# ══ ui(類 4)═══════════════════════════════════════════════════════════════════
JS_PN = r"""()=>{
  const out={rows:[], marks:0, i18nAlt:0, zhTag:0};
  document.querySelectorAll('tr[data-zone][data-seq]').forEach(tr=>{
    const pv=tr.querySelector('.pnvi'), pz=tr.querySelector('.pn');
    const el=pv||pz; if(!el) return;
    const v=(el.value!==undefined?el.value:el.textContent);
    out.rows.push({zone:tr.getAttribute('data-zone'), seq:tr.getAttribute('data-seq'), cls:pv?'pnvi':'pn', v:v, fb:el.getAttribute('data-fb')});
  });
  const t=document.body.innerText;
  out.zhTag=(t.match(/\(zh\)|（zh）/g)||[]).length;
  out.i18nAlt=[...document.querySelectorAll('.i18n-alt')].filter(e=>e.offsetParent!==null).length;
  out.plabels=[...document.querySelectorAll('span.plabel')].map(e=>e.textContent);
  out.plabelStar=out.plabels.filter(s=>/\*|\(|（/.test(s)).length;
  return out; }"""

JS_ZONES = r"""()=>{ const seen=[]; document.querySelectorAll('tr[data-zone]').forEach(tr=>{ const z=tr.getAttribute('data-zone'); if(z && !seen.includes(z)) seen.push(z); });
  const heads=[...document.querySelectorAll('[data-zone-head], .zone-head, .zhead')].map(e=>e.getAttribute('data-zone-head')||e.textContent.trim().slice(0,20));
  return {tr順序:seen, 區頭:heads}; }"""

JS_PLAB = r"""()=>{ const o={}; document.querySelectorAll('span.plabel').forEach(e=>{ const tr=e.closest('table'); const z=(e.closest('[data-zone]')||{getAttribute:()=>null}).getAttribute('data-zone'); const k=z||'?'; (o[k]=o[k]||[]).push(e.textContent); }); return {n:document.querySelectorAll('span.plabel').length, by:o}; }"""


def seg_ui():
    P13.seg_banner(1, 1, 'ui')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6054, 'b21ui')
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        # 309 樣本:針車段、有中文工序名的 Model;沙盒庫直接把第 1 列設一個越文值,第 2 列越文留空
        sql309 = ("SELECT model_id, zone FROM model_ie_process WHERE segment='stitching' AND TRIM(COALESCE(process_name,''))<>'' "
                  "GROUP BY model_id, zone HAVING COUNT(*)>=3 ORDER BY model_id, zone")
        mid, tried309 = pick_assign(db, mgr, ed, sql309)
        zone = [x['zone'] for x in q(db, sql309) if x['model_id'] == mid][0]
        e = meolr(db, mid)
        out['309 指派'] = tried309
        seqs = [x['seq'] for x in q(db, "SELECT seq FROM model_ie_process WHERE model_id=? AND segment='stitching' AND zone=? AND TRIM(COALESCE(process_name,''))<>'' ORDER BY seq", mid, zone)]
        cx = sqlite3.connect(db)
        cx.execute("UPDATE model_ie_process SET process_name_vi='B21越文值' WHERE model_id=? AND segment='stitching' AND zone=? AND seq=?", (mid, zone, seqs[0]))
        cx.execute("UPDATE model_ie_process SET process_name_vi=NULL WHERE model_id=? AND segment='stitching' AND zone=? AND seq=?", (mid, zone, seqs[1]))
        cx.commit()
        cx.close()
        vi_fp = lambda: hashlib.sha256(json.dumps([list(x.values()) for x in q(db, 'SELECT id, process_name, process_name_vi FROM model_ie_process ORDER BY id')], ensure_ascii=False).encode()).hexdigest()[:16]
        out['309 樣本'] = {'model': mid, 'eolr': e, '有越文值那一列 seq': seqs[0], '越文空那一列 seq': seqs[1]}
        zh_of = {x['seq']: x['process_name'] for x in q(db, "SELECT seq, process_name FROM model_ie_process WHERE model_id=? AND segment='stitching' AND zone=?", mid, zone)}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            url = srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=stitching' % (mid, e)
            fp0 = vi_fp()
            res = {}
            for L in ('zh', 'vi'):
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.evaluate("(l)=>localStorage.setItem('ie_lang', l)", L)
                pg.goto(url, wait_until='domcontentloaded')
                pg.wait_for_timeout(7000)
                res[L] = pg.evaluate(JS_PN)
            fp1 = vi_fp()
            vz = [x for x in res['vi']['rows'] if x['zone'] == zone]
            by = {int(x['seq']): x for x in vz}
            V = {'越文模式 這一區列數': len(vz), '越文模式 class': sorted({x['cls'] for x in vz}),
                 '1 有越文值那一列 顯示': by.get(seqs[0], {}).get('v') == 'B21越文值',
                 '2 越文空那一列 顯示 = 中文原值': by.get(seqs[1], {}).get('v') == zh_of.get(seqs[1]), '2 那一列 data-fb': by.get(seqs[1], {}).get('fb'),
                 '2 全頁:中文非空而越文模式顯示空白的列數': sum(1 for x in res['vi']['rows'] if not str(x['v']).strip() and str(zh_of.get(int(x['seq'])) or '').strip() and x['zone'] == zone),
                 '2 全頁越文模式顯示空白的列數(含中文本來就空的)': sum(1 for x in res['vi']['rows'] if not str(x['v']).strip()),
                 '4 越文模式 (zh) 字樣數': res['vi']['zhTag'], '4 越文模式 .i18n-alt 可見數': res['vi']['i18nAlt'], '4 post 組頭含 * 或括號數': res['vi']['plabelStar'],
                 '4 post 組頭數': len(res['vi']['plabels']),
                 '5 切換前後庫 (id, 中文, 越文) 指紋相同': fp0 == fp1,
                 '中文模式 那兩列顯示': [by_zh.get('v') == zh_of.get(s) for s in seqs[:2] for by_zh in [{int(x['seq']): x for x in res['zh']['rows'] if x['zone'] == zone}.get(s, {})]]}
            # 6 越文模式下在越文空那一列打字 → 儲存 → 庫 process_name_vi = 打的字,中文不變
            sel = 'tr[data-zone="%s"][data-seq="%d"] .pnvi' % (zone, seqs[1])
            ok_fill = pg.locator(sel).count()
            if ok_fill:
                pg.locator(sel).first.fill('B21另存越文')
                pg.locator(sel).first.dispatch_event('input')
                pg.wait_for_timeout(500)
                pg.click('#btn-save')
                pg.wait_for_timeout(5000)
            row = q(db, "SELECT process_name, process_name_vi FROM model_ie_process WHERE model_id=? AND segment='stitching' AND zone=? AND seq=?", mid, zone, seqs[1])
            V['6 越文格找得到'] = ok_fill
            V['6 存後 庫越文 = 打的字'] = bool(row) and row[0]['process_name_vi'] == 'B21另存越文'
            V['6 存後 庫中文不變'] = bool(row) and row[0]['process_name'] == zh_of.get(seqs[1])
            out['309'] = V
            ctx.close()
            # ── 312 畫面 post 組頭 ──
            ctx, pg = P13.login_pg(br, srv, 'manager')
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.evaluate("()=>localStorage.setItem('ie_lang', 'zh')")
            nopost = [m for m in [x['model_id'] for x in q(db, 'SELECT DISTINCT model_id FROM model_ie_process ORDER BY model_id')]
                      if one(db, 'SELECT COUNT(*) FROM model_post_op WHERE model_id=? AND active=1', m) == 0][:3]
            withpost = [x['model_id'] for x in q(db, 'SELECT DISTINCT p.model_id FROM model_ie_process p JOIN model_post_op o ON o.model_id=p.model_id AND o.active=1 '
                                                     "AND o.segment=p.segment WHERE p.segment='stitching' ORDER BY p.model_id")][:3]
            S = {'沒有 post 工序': [], '有 post 工序': []}
            for kind, ms in (('沒有 post 工序', nopost), ('有 post 工序', withpost)):
                for m in ms:
                    ee = meolr(db, m)
                    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=stitching' % (m, ee), wait_until='domcontentloaded')
                    pg.wait_for_timeout(7000)
                    lab = pg.evaluate("()=>[...document.querySelectorAll('span.plabel')].map(e=>e.textContent)")
                    dbn = [x['name_zh'] for x in q(db, "SELECT name_zh FROM model_post_op WHERE model_id=? AND segment='stitching' AND active=1", m)]
                    S[kind].append({'model': m, '畫面 post 組頭數': len(lab), '庫 active post 工序數(針車)': len(dbn),
                                    '畫面組頭集合 = 庫集合': sorted(set(lab)) == sorted(set(dbn)), '畫面有而庫沒有的數': len(set(lab) - set(dbn))})
            out['312 畫面'] = S
            # ── 314 畫面裁斷分區順序 ──
            m14 = one(db, "SELECT model_id FROM model_ie_process WHERE segment='cutting' GROUP BY model_id ORDER BY COUNT(DISTINCT zone) DESC LIMIT 1")
            e14 = meolr(db, m14)
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (m14, e14), wait_until='domcontentloaded')
            pg.wait_for_timeout(8000)
            Z = pg.evaluate(JS_ZONES)
            Z['model'] = m14
            Z['畫面上看得到的分區名(依出現位置)'] = pg.evaluate("""(zs)=>{ const t=document.body.innerText; return zs.map(z=>[z, t.indexOf(z)]); }""", CUT_ORDER)
            out['314 畫面'] = Z
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b21_ui.json', out)
    return 0


# ══ svs(類 4):spec_vs_system.py 原樣跑 ═════════════════════════════════════
SVS_WRAP = r'''
import os, runpy, sys
sys.argv = [%(svs)r, '--db', %(db)r, '--out', %(out)r, '--json', %(js)r, '--user', 'editor', '--pw', os.environ['B21_PW']]
runpy.run_path(%(svs)r, run_name='__main__')
'''


def seg_svs():
    P13.seg_banner(1, 1, 'svs')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6055, 'b21svs')        # 只用來做一份「editor 有已知密碼、有被指派的 Model」的沙盒庫
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        mid, tried = pick_assign(db, mgr, ed, "SELECT model_id FROM model_ie_process WHERE segment='cutting' GROUP BY model_id ORDER BY COUNT(DISTINCT zone) DESC")
        out['指派 editor'] = [mid, tried]
    finally:
        srv.stop()
    dbc = os.path.join(BOX, 'b21_svs_src.db')
    shutil.copyfile(db, dbc)
    mdp, jsp = os.path.join(BOX, 'b21_svs_out.md'), os.path.join(BOX, 'b21_svs_out.json')
    for f in (mdp, jsp):
        if os.path.exists(f):
            os.remove(f)
    wrap = os.path.join(srv.tmp, 'svs_wrap.py')
    io.open(wrap, 'w', encoding='utf-8').write(SVS_WRAP % {'svs': os.path.join(ROOT, 'tools', 'spec_vs_system.py'), 'db': dbc, 'out': mdp, 'js': jsp})
    env = dict(os.environ, B21_PW=P13.PW, PYTHONIOENCODING='utf-8', TEMP=srv.tmp, TMP=srv.tmp)
    t0 = time.time()
    r = subprocess.run([sys.executable, wrap], capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=1500)
    os.remove(wrap)
    out['spec_vs_system'] = {'rc': r.returncode, '秒': round(time.time() - t0, 1), 'stdout 尾': r.stdout[-1500:].replace(P13.PW, '<pw>'), 'stderr 尾': r.stderr[-1500:].replace(P13.PW, '<pw>')}
    md = rd(mdp) if os.path.exists(mdp) else ''
    lines = md.splitlines()
    out['輸出'] = {'md 在': bool(md), 'json 在': os.path.exists(jsp),
                   '含「品包」的行': [l[:220] for l in lines if '品包' in l][:30],
                   '含「系統多」且含「品包」的行': [l[:220] for l in lines if '系統多' in l and '品包' in l],
                   '含「規格缺」或「待補」且含「品包」的行': [l[:220] for l in lines if ('規格缺' in l or '待補' in l) and '品包' in l],
                   '含「修正單」且含「品包」的行數': sum(1 for l in lines if '修正單' in l and '品包' in l)}
    if os.path.exists(jsp):
        js = rd(jsp)
        out['輸出']['json 含品包次數'] = js.count('品包')
    os.remove(dbc)
    out['5140 收尾'] = fp5140()
    save('b21_svs.json', out)
    return 0


def seg_base2():
    """base 段補量(base 段第一趟兩處量錯,判定不用那兩處):
    ① schtasks 表頭是繁中(工作名稱 / 執行工作 / 排程工作狀態),第一趟用英文欄名找,狀態與命令欄全空;
    ② CHANGE_LOG 封存檔 2026-08 以前的標題不是「## C-NNNN」格式(例:行首「C-055  G-33 …」),第一趟只認 ## 開頭 ⇒ 642 個假空號。
       改成:現行登記簿 `08_CHANGE_LOG.md` 自己範圍內逐號;封存檔另記「行首 C 號」與「## C 號」兩種寫法各自的個數,不併進空號判定。"""
    P13.seg_banner(1, 1, 'base2')
    out = {'5140 開場': fp5140()}
    r = subprocess.run(['schtasks', '/query', '/fo', 'csv', '/v'], capture_output=True)
    rows = list(csv.reader(io.StringIO(r.stdout.decode('cp950', errors='replace'))))
    hdr = rows[0]
    iN, iR, iS, iST = hdr.index('工作名稱'), hdr.index('執行工作'), hdr.index('排程工作狀態'), hdr.index('狀態')
    tasks, seen = [], set()
    for row in rows[1:]:
        if len(row) != len(hdr) or row == hdr:
            continue
        nm, run = row[iN], row[iR]
        if re.search(r'smartpn|atlas|station|flask', nm + ' ' + run, re.I) and nm not in seen:
            seen.add(nm)
            tasks.append({'名稱': nm, '排程工作狀態': row[iS], '狀態': row[iST],
                          '跑的程式(去掉 python 路徑)': re.sub(r'^"[^"]*python[w]?\.exe"\s*', '', run)[:160],
                          '跑的是產品碼(flask_backend\\ 底下或 serve / backup / nightly)': bool(re.search(r'flask_backend|serve\.py|db_backup|nightly_update|first_boot', run, re.I))})
    out['306~308 (f) 5140 排程'] = {'schtasks rc': r.returncode, '工作': tasks,
                                   '已啟用而跑產品碼的數': sum(1 for t in tasks if t['排程工作狀態'] == '已啟用' and t['跑的是產品碼(flask_backend\\ 底下或 serve / backup / nightly)']),
                                   '已啟用的數': sum(1 for t in tasks if t['排程工作狀態'] == '已啟用')}
    main = os.path.join(DC, '3_過程', '08_CHANGE_LOG.md')
    nums = [int(m.group(1)) for l in rd(main).splitlines() for m in [re.match(r'^##\s*C-(\d{3,5})\b', l)] if m]
    cnt = {}
    for x in nums:
        cnt[x] = cnt.get(x, 0) + 1
    lo, hi = min(nums), max(nums)
    arch = {}
    for f in sorted(os.listdir(os.path.join(DC, '3_過程', '封存'))):
        if f.startswith('08_CHANGE_LOG'):
            t = rd(os.path.join(DC, '3_過程', '封存', f)).splitlines()
            a = [int(m.group(1)) for l in t for m in [re.match(r'^##\s*C-(\d{3,5})\b', l)] if m]
            b = [int(m.group(1)) for l in t for m in [re.match(r'^C-(\d{3,5})\s', l)] if m]
            arch[f] = {'## C 號 個數': len(a), '## C 號 最小 / 最大': [min(a), max(a)] if a else None, '行首 C 號(沒有 ##)個數': len(b)}
    allnum = set(nums)
    for f in arch:
        t = rd(os.path.join(DC, '3_過程', '封存', f)).splitlines()
        allnum |= {int(m.group(1)) for l in t for m in [re.match(r'^(?:##\s*)?C-(\d{3,5})\b', l)] if m}
    # 第二趟:一個標題寫好幾號(「## C-1519 / C-1520」「## C-1522 ~ C-1528」)第一趟只認第一個號 ⇒ 假空號;改成標題行裡的號全認、「~」展開
    hd = set()
    for l in rd(main).splitlines():
        if not l.startswith('## C-'):
            continue
        head = l.split('·')[0]
        for a, b in re.findall(r'C-(\d{3,5})\s*~\s*C-(\d{3,5})', head):
            hd |= set(range(int(a), int(b) + 1))
        hd |= {int(x) for x in re.findall(r'C-(\d{3,5})', head)}
    out['306~308 (h) 標題行全部號(含 / 與 ~)'] = {'號數': len(hd), '範圍內空號': [k for k in range(lo, hi + 1) if k not in hd],
                                               '登記簿檔頭附近提到「留空不補」的號': re.findall(r'C-(\d{4})[^\n]{0,80}留空不補', rd(main)[:6000])}
    out['306~308 (h) CHANGE_LOG'] = {'現行登記簿 ## C 號 個數': len(nums), '現行登記簿 最小 / 最大': [lo, hi],
                                    '現行登記簿 重號': sorted(k for k, v in cnt.items() if v > 1),
                                    '現行登記簿 範圍內空號': [k for k in range(lo, hi + 1) if k not in cnt],
                                    '現行登記簿範圍內空號 在封存檔裡找得到(## 或行首)': [k for k in range(lo, hi + 1) if k not in cnt and k in allnum],
                                    '封存檔': arch,
                                    'C-1268~C-1339 清查清單': os.path.exists(os.path.join(DC, '5_產出', 'C-1268至1339_清查_20261009.md'))}
    out['5140 收尾'] = fp5140()
    save('b21_base2.json', out)
    return 0


JS_ALT = r"""()=>{
  const vis=e=>e.offsetParent!==null;
  const alt=[...document.querySelectorAll('.i18n-alt')].filter(vis).map(e=>{ const td=e.closest('td,th'); const inp=td?td.querySelector('input,select,textarea'):null;
     return {text:e.textContent.trim().slice(0,30), tdcls:td?td.className.slice(0,40):null, inputcls:inp?inp.className.slice(0,40):null, tag:td?td.tagName:null}; });
  const zh=[]; const w=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
  while((n=w.nextNode())){ const t=n.textContent; if(/\(zh\)|（zh）/.test(t)){ const el=n.parentElement; if(!el||!vis(el)) continue;
     const td=el.closest('td,th'); zh.push({text:t.trim().slice(0,40), elcls:el.className.slice(0,40), in:td?td.tagName:(el.closest('button')?'BUTTON':el.tagName)}); } }
  return {alt:alt, zh:zh}; }"""


def seg_ui2():
    """ui 段補量:① 309 (4) 越文模式量到 (zh) 3 處、.i18n-alt 可見 24 處,要看它們在哪一格、是什麼字;
    ② 312 ui 段第一趟「有 post 工序」那一組用針車段找,5140 庫 260 列 post 工序全在【裁斷 / 裁斷機】⇒ 一顆都沒找到;改看裁斷段。"""
    P13.seg_banner(1, 1, 'ui2')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6056, 'b21ui2')
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        mid, tried = pick_assign(db, mgr, ed, "SELECT 3 AS model_id")
        out['指派'] = tried
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            A = {}
            for seg in ('cutting', 'stitching'):
                for L in ('vi', 'zh'):
                    pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                    pg.evaluate("(l)=>localStorage.setItem('ie_lang', l)", L)
                    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (mid, seg), wait_until='domcontentloaded')
                    pg.wait_for_timeout(7000)
                    r = pg.evaluate(JS_ALT)
                    kinds = {}
                    for a in r['alt']:
                        k = '%s | %s | %s' % (a['tag'], a['tdcls'], a['inputcls'])
                        kinds.setdefault(k, {'數': 0, '字樣本': []})
                        kinds[k]['數'] += 1
                        if len(kinds[k]['字樣本']) < 3:
                            kinds[k]['字樣本'].append(a['text'])
                    A['%s %s' % (seg, L)] = {'.i18n-alt 可見(依所在格分類)': kinds, '(zh) 出現處': r['zh']}
            out['309 (4) 補量'] = A
            ctx.close()
            ctx, pg = P13.login_pg(br, srv, 'manager')
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.evaluate("()=>localStorage.setItem('ie_lang', 'zh')")
            has = [x['model_id'] for x in q(db, "SELECT DISTINCT o.model_id FROM model_post_op o JOIN model_ie_process p ON p.model_id=o.model_id AND p.segment='cutting' "
                                                "WHERE o.active=1 AND o.segment='cutting' ORDER BY o.model_id")][:4]
            nop = [m for m in [x['model_id'] for x in q(db, "SELECT DISTINCT model_id FROM model_ie_process WHERE segment='cutting' ORDER BY model_id")]
                   if one(db, 'SELECT COUNT(*) FROM model_post_op WHERE model_id=? AND active=1', m) == 0][:4]
            S = {'沒有 post 工序': [], '有 post 工序': []}
            for kind, ms in (('沒有 post 工序', nop), ('有 post 工序', has)):
                for m in ms:
                    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (m, meolr(db, m)), wait_until='domcontentloaded')
                    pg.wait_for_timeout(7000)
                    lab = pg.evaluate("()=>[...document.querySelectorAll('span.plabel')].map(e=>e.textContent.trim())")
                    dbn = [x['name_zh'] for x in q(db, "SELECT name_zh FROM model_post_op WHERE model_id=? AND segment='cutting' AND active=1", m)]
                    S[kind].append({'model': m, '畫面 post 組頭數': len(lab), '畫面不同組頭數': len(set(lab)), '庫 active post 工序數(裁斷)': len(dbn),
                                    '畫面組頭集合 = 庫集合': sorted(set(lab)) == sorted(set(dbn)), '畫面有而庫沒有的數': len(set(lab) - set(dbn)), '庫有而畫面沒有的數': len(set(dbn) - set(lab))})
            out['312 畫面(裁斷段)'] = S
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b21_ui2.json', out)
    return 0


SEGS = {'ui2': seg_ui2, 'base2': seg_base2,'base': seg_base,'api': seg_api, 'ui': seg_ui, 'svs': seg_svs, 'end': lambda: save('b21_end.json', {'5140 收尾': fp5140()}) and 0}

if __name__ == '__main__':
    sys.exit(SEGS[sys.argv[1]]())
