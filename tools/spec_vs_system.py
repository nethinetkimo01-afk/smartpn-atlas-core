# -*- coding: utf-8 -*-
"""spec_vs_system.py —— 規格對帳(唯讀):`IE_spec_Jim.xlsx` ⑪欄位明細 + ⑦分區清單 對 系統【實際】欄位。
依據:DC\\5_產出\\更新包\\SmartPN_Install_129\\00_規格優先流程_20261009→20261010(關卡 3 條 8~12)、指令 2026-10-10 09:05。

★基準只有一個:Excel 的 ⑪(欄序/欄名/性質/公式/精度/備註)與 ⑦(23 個分區與欄數)。程式【讀】xlsx,不人工抄。
★下列只當「被比對的那一側」,不當基準:IE_SYS_DUMP.csv、10_SPEC_欄位.csv、IE_SPEC_V2.csv、IE_COLUMN_SPEC.md、程式碼、資料庫結構。
★系統那一側分開取兩份,不一致本身列為差異:
    a 畫面實際渲染的欄(臨時埠起工作樹現行程式,Chromium 真登入,逐分區抓表頭與第一筆資料列的可輸入/下拉/鎖死)
    b 資料庫實際欄位(同一份 DB 複本的 PRAGMA table_info)
★全程唯讀:DB 只開複本(唯讀來源 → 暫存複本)、臨時埠、不改程式/規格、不匯入、不碰 129、不打包、不推遠端。
★差異 ≠ 0 → exit code 1(紅燈,見關卡 3 條 10)。
五類差異:① 系統缺 ② 系統多 ③ 性質不符 ④ 公式不同 ⑤ 欄名不同/欄序不同;另:Excel 內部不一致(⑪ vs 資料頁籤 vs ⑦)、畫面欄 vs 資料庫欄。

用法:python tools\\spec_vs_system.py [--xlsx 路徑] [--db 來源DB] [--out md] [--json 檔] [--no-screen]
(DB 來源預設 D:\\smartpn-station\\station.db,只讀;需要一個有資料、被指派給 editor 的 Model 才抓得到畫面列)"""
import argparse, collections, json, os, random, re, shutil, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
DEFAULT_XLSX = r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'      # 與 D:\smartpn-1008\app\spec\IE_spec_Jim.xlsx 同檔(sha256 相同,2026-10-10 查)
DEFAULT_OUT = r'D:\smartpn-datacenter\DC\5_產出\欄位結構_Excel對系統_差異表_20261010.md'
SEGS = {'裁斷': 'cutting', '針車': 'stitching', '成型': 'assembly', 'STF': 'stf'}
SEGZH = {v: k for k, v in SEGS.items()}
# ⑪ 舊分區名 → 系統現行分區名(系統 ZONE_ALIAS;⑦ 與系統都用新名)
ZONE_ALIAS = {('針車', '主流'): '針車主流', ('針車', '支流'): '針車支流', ('成型', '成型主區'): '成型主流', ('成型', '成型'): '成型主流'}


# ───────────────────────── 一、讀 Excel ─────────────────────────
def nrm(s):
    return re.sub(r'\s+', '', str(s if s is not None else '')).replace('（', '(').replace('）', ')')


def read_excel(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=False)
    out = {'sheets': wb.sheetnames, 'ref': [], 'zones7': [], 'data': collections.OrderedDict(), 'errors': []}
    # ⑪
    name11 = next((n for n in wb.sheetnames if '欄位明細' in n), None)
    if not name11:
        out['errors'].append('讀不到 ⑪欄位明細 分頁')
    else:
        ws = wb[name11]
        for r in ws.iter_rows(min_row=1, values_only=True):
            if r[0] in SEGS and r[1] and isinstance(r[2], (int, float)):
                out['ref'].append(dict(seg=r[0], zone=str(r[1]), seq=int(r[2]), name=str(r[3]), nat=str(r[4] or ''), formula=str(r[5] or ''),
                                       prec=str(r[6] or ''), note=str(r[7] or '')))
    # ⑦ 分區清單
    name7 = next((n for n in wb.sheetnames if '對照表' in n and '⑦' in n), None)
    if not name7:
        out['errors'].append('讀不到 ⑦對照表 分頁')
    else:
        ws = wb[name7]
        on = False
        for r in ws.iter_rows(min_row=1, values_only=True):
            if r[0] == '#' and r[1] == '頁籤' and r[2] == '分區':
                on = True
                continue
            if on and isinstance(r[0], (int, float)) and r[1] in SEGS:
                out['zones7'].append(dict(n=int(r[0]), seg=r[1], zone=str(r[2]), ncols=r[3], seqrange=str(r[4] or ''), struct=str(r[5] or '')))
            elif on and r[0] is None and not r[1]:
                continue
            elif on and r[0] is not None and not isinstance(r[0], (int, float)):
                on = False
    # 資料頁籤(裁斷/針車/成型/STF):「■ 分區:X」→ 欄序列 → 欄名列 → 第一筆資料列
    for sh, seg in SEGS.items():
        if sh not in wb.sheetnames:
            out['errors'].append('讀不到資料頁籤 %s' % sh)
            continue
        ws = wb[sh]
        r = 1
        while r <= ws.max_row:
            a = nrm(ws.cell(r, 1).value or '')
            m = re.match(r'^■分區[:：](.+)$', a)
            if not m:
                r += 1
                continue
            zone = m.group(1)
            hrow = r + 2
            cols = []
            for c in range(1, ws.max_column + 1):
                v = ws.cell(hrow, c).value
                if v is None or not nrm(v):
                    continue
                f = ws.cell(hrow + 1, c).value
                cols.append(dict(letter=ws.cell(hrow, c).column_letter, name=nrm(v), formula=f if isinstance(f, str) and f.startswith('=') else ''))
            out['data'][(sh, zone)] = cols
            r = hrow + 1
    return out


# ───────────────────────── 二、系統側 a:畫面 ─────────────────────────
JS_SCREEN = r"""() => Array.from(document.querySelectorAll('.ztwrap > table.zt')).map(t => {
  const nm = t.querySelector('[data-zone-name]');
  const hr = Array.from(t.querySelectorAll('thead tr')).filter(r => !r.classList.contains('zone-h'));
  const last = hr[hr.length - 1];
  const ths = Array.from(last.querySelectorAll('th')).map(th => th.innerText.replace(/\s+/g, ' ').trim());
  const rows = Array.from(t.querySelectorAll('tbody tr')).filter(r => r.children.length > 3);
  const row = rows[0];
  const cells = row ? Array.from(row.children).map(td => { const i = td.querySelector('input,select,textarea'); return i ? ((i.disabled || i.readOnly) ? 'L' : (i.tagName === 'SELECT' ? 'S' : 'E')) : '-'; }) : [];
  return {zone: nm ? nm.innerText.trim() : '?', ths: ths, cells: cells, nrows: rows.length};
})"""


def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def read_screen(src_db, user='editor', pw='sim2026'):
    """回 ({seg: [ {zone, ths, cells, nrows} ]}, db複本路徑, 錯誤)。"""
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mkdtemp(prefix='specvs_')
    db = os.path.join(tmp, 'x.db')
    s = sqlite3.connect('file:' + src_db.replace('\\', '/') + '?mode=ro', uri=True); t = sqlite3.connect(db); s.backup(t); t.commit()
    row = t.execute("select model_id from model_ie_process group by model_id having count(distinct segment)=4 order by count(*) desc limit 1").fetchone()
    if not row:
        return None, db, '來源 DB 沒有四段都有工序列的 Model,抓不到畫面'
    mid = row[0]
    uid = t.execute("select id from sys_users where username=?", (user,)).fetchone()
    if not uid:
        return None, db, '來源 DB 沒有帳號 %s' % user
    for (h,) in t.execute("select distinct header_id from ob_articles where model_id=?", (mid,)).fetchall():
        t.execute("insert or ignore into ie_assignments(header_id,user_id) values(?,?)", (h, uid[0]))
    t.commit(); t.close()
    port = free_port()
    env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=os.path.join(ROOT, 'flask_backend'), env=env, stdout=open(os.path.join(tmp, 'svc.log'), 'ab'), stderr=subprocess.STDOUT, creationflags=0x08000000)
    base = 'http://127.0.0.1:%d' % port
    res, err = {}, None
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + '/api/health', timeout=3); break
            except Exception:
                time.sleep(1)
        with sync_playwright() as pw_:
            b = pw_.chromium.launch(); pg = b.new_page(viewport={'width': 1900, 'height': 1000})
            pg.goto(base + '/login'); pg.locator('#username').fill(user); pg.locator('#password').fill(pw); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)
            for sg in SEGS.values():
                pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (mid, sg)); pg.wait_for_timeout(6000)
                res[sg] = pg.evaluate(JS_SCREEN)
            b.close()
    except Exception as e:
        err = '%s %s' % (type(e).__name__, e)
    finally:
        subprocess.run(['taskkill', '/PID', str(p.pid), '/F'], capture_output=True, creationflags=0x08000000)     # 不加 /T
    return res, db, err


# ───────────────────────── 三、系統側 b:資料庫 ─────────────────────────
def read_db_cols(db):
    c = sqlite3.connect('file:' + db.replace('\\', '/') + '?mode=ro', uri=True)
    out = {}
    for t in ('model_ie_process', 'model_ie_row_actual', 'model_ie_process_group', 'model_ie_group_headcount'):
        out[t] = [r[1] for r in c.execute('pragma table_info(%s)' % t)]
    c.close()
    return out


def load_system_defs():
    """系統執行期載入的欄位表(ie_excel_source,= 系統自己的『規格副本』,只當被比對側):{(seg, zone): [(欄名, db欄key, 性質, 公式)]},以及 COLMAP。"""
    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    import ie_excel_source as S
    return S.EXCEL_ZONE_COLS, S.COLMAP, S.load_error()


# ───────────────────────── 四、公式數值比對 ─────────────────────────
CANON = [  # (識別字片段 → 變數);順序:長的在前
    ('機器切割時間', 'cuttime'), ('機器速度', 'speed'), ('換線芯時間', 'bobbin'), ('換線/芯時間', 'bobbin'), ('手工時間', 'manual'), ('手工时间', 'manual'),
    ('換夾板', 'clamp'), ('换夹板', 'clamp'), ('機器時間', 'mtime'), ('机器时间', 'mtime'), ('總共時間', 'total'), ('正常時間', 'normal'), ('標準時間', 'std'),
    ('標準刀數', 'cut'), ('寬放率', 'allow'), ('層數', 'layers'), ('片數', 'qty'), ('連刀', 'inter'), ('雙每次', 'pairs'), ('雙/1次', 'pairs'), ('EOLR', 'EOLR'), ('post標時', 'poststd'), ('生產目標', 'target'),
]


def canon_name(n):
    n = nrm(n)
    if n.endswith('_標準時間') or n.endswith('_標時') or re.match(r'post\d+_標時', n):
        return 'poststd'
    if n.endswith('_理論人數') or re.match(r'post\d+_理論人數', n):
        return 'posttheory'
    for k, v in CANON:
        if n.startswith(k):
            return v
    return None


def xl_formula_to_py(f, name2var):
    """⑪ 的文字公式 → python 表達式字串(識別字 → 變數)。回 (expr, 未解析識別字集合)。"""
    f = f.lstrip('=').strip()
    unknown = set()

    def rep(m):
        w = m.group(0)
        v = None
        for k, vv in CANON:
            if w.startswith(k):
                v = vv; break
        if w.startswith('post'):
            v = 'poststd'
        if v is None:
            if w == 'N':
                return w
            unknown.add(w)
            return 'UNK_' + str(abs(hash(w)) % 9999)
        return v
    expr = re.sub(r'[A-Za-z\u4e00-\u9fff][A-Za-z0-9\u4e00-\u9fff_]*', rep, f)
    return expr, unknown


def sys_formula_to_py(f, letter2name, hrow_names):
    """資料頁籤公式(儲存格寫法)→ python 表達式(欄字母 → 該區表頭欄名 → 變數;$B$4 → TT = 3600/EOLR)。"""
    f = f.lstrip('=')
    unknown = set()

    def ref(m):
        if m.group(0).upper() in ('$B$4',):
            return '(3600/EOLR)'
        col = m.group(1).replace('$', '')
        nm = letter2name.get(col)
        v = canon_name(nm) if nm else None
        if v is None:
            unknown.add(m.group(0))
            return 'UNK_' + col
        return v
    expr = re.sub(r'(\$?[A-Z]{1,2})\$?\d+', lambda m: '(3600/EOLR)' if m.group(0) == '$B$4' else ref(m), f)
    return expr, unknown


def _N(x):
    return x if isinstance(x, (int, float)) else 0


def _IF(c, a, b=0):
    return a if c else b


def evaluate(expr, env):
    e = expr.replace('IF(', '_IF(').replace('N(', '_N(')
    e = re.sub(r'(?<![<>=!])=(?!=)', '==', e)
    return eval(e, {'_IF': _IF, '_N': _N, '__builtins__': {}}, dict(env))


def formulas_equal(xf, sf, xdefs, sdefs, trials=6):
    """xf/sf = 兩邊該欄的表達式;xdefs/sdefs = {變數: 表達式}(同區其他公式欄,遞迴展開到只剩手填變數)。回 (True/False/None, 說明)。"""
    def expand(expr, defs, depth=0):
        if depth > 6:
            return expr
        def sub(m):
            w = m.group(0)
            if w in defs and defs[w] != expr:
                return '(' + expand(defs[w], defs, depth + 1) + ')'
            return w
        return re.sub(r'[A-Za-z_][A-Za-z0-9_]*', sub, expr)
    if 'UNK_' in xf or 'UNK_' in sf:
        return None, '含無法解析的名稱,不比'
    # 先比「這一欄自己的算式」(運算元當變數,不往下展開):兩邊算式相同 → 相同。
    # 不相同再各自展開到手填欄比一次(兩邊拆法不同時,例如 ⑪ 沒有「正常時間」欄)。上游欄的差異算在上游欄自己頭上,不往下游傳。
    r1, w1 = _eq(xf, sf, 6)
    if r1:
        return True, '算式一階相同(' + w1 + ')'
    xe, se = expand(xf, xdefs), expand(sf, sdefs)
    r2, w2 = _eq(xe, se, 6)
    if r2 is None:
        return None, w2
    return r2, ('一階不同;展開到手填欄後' + w2)


def _eq(xe, se, trials):
    names = set(re.findall(r'[A-Za-z_][A-Za-z0-9_]*', xe + ' ' + se)) - {'IF', 'N', '_IF', '_N'}
    rnd = random.Random(20261010)
    bad = 0
    for _ in range(trials):
        env = {n: rnd.uniform(1.5, 50) for n in names}
        env['EOLR'] = rnd.choice([60, 120, 190])
        try:
            a, b = evaluate(xe, env), evaluate(se, env)
        except Exception as ex:
            return None, '算式無法計算(%s)' % type(ex).__name__
        if isinstance(a, str) or isinstance(b, str):
            continue
        if abs(a - b) > 1e-6 * max(1, abs(a), abs(b)):
            bad += 1
    return (bad == 0), ('代入 %d 組隨機值,%s' % (trials, '全相等' if bad == 0 else '%d 組不相等' % bad))


# ───────────────────────── 五、配對與判定 ─────────────────────────
# ★執行端的「同一欄」對照(不是規格,是為了能比對而做的假設,全部印在報告裡給人看):
ALIAS = [  # (⑪ 正規化名, 系統名, 限定分區 or None, 說明)
    ('材料類別', '材料', None, '同義詞(類別 = 材料)'),
    ('部件名稱(中)', '部件', None, '部件名稱(中) ↔ 部件'),
    ('流程名稱(中)', '流程', None, '流程名稱(中) ↔ 流程'),
    ('流程名稱(中)', '部件', {'ATOM', 'EMMA', 'Laser', 'YINGHUI'}, '依同欄序位置 2 對照(⑪「流程名稱(中)」,系統叫「部件」)'),
    ('標準時間(秒/雙)', '標準時間(秒/雙)', None, '同名'),
    ('生產目標(雙/H)', '生產目標', None, '同義'),
    ('機器名稱', '所用工具/機器名稱', None, '⑪ 的「機器名稱」/「所用工具/機器名稱」視為同一欄'),
    ('所用工具/機器名稱', '所用工具/機器名稱', None, '同名'),
    ('正常時間(秒/雙)', '正常時間(秒/雙)', None, '同名(空白不同)'),
    ('正常時間(人力)', '正常時間(秒/雙)', {'電腦針車'}, '⑪「正常時間(人力)」 ↔ 系統「正常時間」(電腦針車)'),
    ('機器效率(雙/台/H)', '機器效率(雙/台/H)', None, '同名'),
    ('手工時間', '手工时间', None, '簡繁字形'),
    ('換夾板', '换夹板', None, '簡繁字形'),
    ('機器時間', '机器时间', None, '簡繁字形'),
]


def pair_cols(zone, xcols, scols):
    """xcols=⑪ 欄(dict list),scols=畫面欄(dict list)。回 pair{x_idx: s_idx}、alias_used{x_idx: 說明}。"""
    pair, used, alias_used = {}, set(), {}
    for x in xcols:
        for s in scols:
            if s['idx'] in used:
                continue
            if nrm(x['name']) == nrm(s['name']):
                pair[x['idx']] = s['idx']; used.add(s['idx']); break
    for xn, sn, zs, why in ALIAS:
        if zs is not None and zone not in zs:
            continue
        xs = [x for x in xcols if x['idx'] not in pair and nrm(x['name']) == nrm(xn)]
        ss = [s for s in scols if s['idx'] not in used and nrm(s['name']) == nrm(sn)]
        if xs and ss:
            pair[xs[0]['idx']] = ss[0]['idx']; used.add(ss[0]['idx']); alias_used[xs[0]['idx']] = why
    xpost = [x for x in xcols if x['idx'] not in pair and re.match(r'post\d+_', x['name'])]
    spost = [s for s in scols if s['idx'] not in used and re.search(r'_(標準時間|理論人數|實際人數)$', s['name'])]
    for x, s in zip(xpost, spost):
        pair[x['idx']] = s['idx']; used.add(s['idx']); alias_used[x['idx']] = '⑪ post 組(通用寫法 postN_…)↔ 系統後製組(依工序名命名)依序對照'
    return pair, alias_used


def lis_keep(seq):
    n = len(seq)
    if not n:
        return set()
    best, prev = [1] * n, [-1] * n
    for i in range(n):
        for j in range(i):
            if seq[j] < seq[i] and best[j] + 1 > best[i]:
                best[i], prev[i] = best[j] + 1, j
    i = max(range(n), key=lambda k: best[k]); keep = set()
    while i != -1:
        keep.add(i); i = prev[i]
    return keep


def screen_nat(code, name, sheet_nat):
    if code == 'L':
        return '公式'
    if code == 'S':
        return '下拉'
    if code == 'E':
        return '手工'
    if code == '-':
        return '自動編號' if name == '序號' else '—'
    return {'手填': '手工', '公式': '公式', '下拉': '下拉'}.get(sheet_nat, sheet_nat) + '(無資料列,取規格表欄性質)'


def run(a):
    R = {'when': time.strftime('%Y-%m-%d %H:%M:%S'), 'xlsx': a.xlsx, 'unable': []}
    ex = read_excel(a.xlsx)
    R['sheets'] = ex['sheets']
    R['unable'] += ex['errors']
    # 分區主清單 = ⑦(23)
    Z7 = ex['zones7']
    R['zones7'] = Z7
    ref = collections.defaultdict(list)
    for r in ex['ref']:
        ref[(r['seg'], ZONE_ALIAS.get((r['seg'], r['zone']), r['zone']))].append(r)
    ref_orig_name = {}
    for r in ex['ref']:
        ref_orig_name[(r['seg'], ZONE_ALIAS.get((r['seg'], r['zone']), r['zone']))] = r['zone']
    # 系統側
    SYS, COLMAP, loaderr = load_system_defs()
    if loaderr:
        R['unable'].append('系統欄位表載入失敗:%s' % loaderr)
    dbsrc = a.db
    screen, dbcopy, serr = ({}, None, '用了 --no-screen,沒抓畫面') if a.no_screen else read_screen(dbsrc, a.user, a.pw)
    if serr:
        R['unable'].append('畫面:' + serr)
    dbcols = read_db_cols(dbcopy if dbcopy and os.path.exists(dbcopy) else dbsrc)
    R['dbcols'] = dbcols
    mip = set(dbcols['model_ie_process']) | set(dbcols['model_ie_row_actual'])
    zones = []
    tot = collections.Counter()
    for z7 in Z7:
        seg, zone = z7['seg'], z7['zone']
        xc = [dict(idx=r['seq'], name=r['name'], nat=r['nat'], formula=r['formula'], prec=r['prec'], note=r['note']) for r in sorted(ref.get((seg, zone), []), key=lambda r: r['seq'])]
        # 系統畫面
        scr = next((t for t in (screen or {}).get(SEGS[seg], []) if t['zone'] == zone), None)
        sysdef = SYS.get((SEGS[seg], zone))
        sc = []
        if scr:
            for i, nm in enumerate(scr['ths']):
                code = scr['cells'][i] if i < len(scr['cells']) else None
                sheetdef = sysdef[i] if sysdef and i < len(sysdef) and sysdef[i][0] == nm else None
                sc.append(dict(idx=i + 1, name=nm, code=code, nat=screen_nat(code, nm, sheetdef[2] if sheetdef else ''),
                               formula=(sheetdef[3] or '') if sheetdef else '', key=(sheetdef[1] if sheetdef else COLMAP.get(nm))))
        zrec = dict(seg=seg, zone=zone, n7=z7['ncols'], struct7=z7['struct'], seqrange7=z7['seqrange'], xc=xc, sc=sc, screen_found=bool(scr), rows=[], cnt=collections.Counter())
        if not xc:
            zrec['cnt']['⑪無此分區'] += 1
        if not scr:
            zrec['cnt']['畫面無此分區'] += 1
        pair, alias_used = pair_cols(zone, xc, sc)
        seq_pairs = [pair[x['idx']] for x in xc if x['idx'] in pair]
        keep = lis_keep(seq_pairs)
        posn = {x['idx']: n for n, x in enumerate([x for x in xc if x['idx'] in pair])}
        sby = {s['idx']: s for s in sc}
        # 公式表達式(⑪ / 系統)
        xdefs, sdefs = {}, {}
        for x in xc:
            v = canon_name(x['name'])
            if x['nat'] == '公式' and x['formula'] and v:
                xdefs[v] = xl_formula_to_py(x['formula'], None)[0]
        data_cols = ex['data'].get((seg, zone)) or ex['data'].get((seg, ref_orig_name.get((seg, zone), zone))) or []
        l2n = {d['letter']: d['name'] for d in data_cols}
        for d in data_cols:
            v = canon_name(d['name'])
            if d['formula'] and v:
                sdefs[v] = sys_formula_to_py(d['formula'], l2n, None)[0]
        for x in xc:
            s = sby.get(pair.get(x['idx']))
            cats = []
            note = ''
            if s is None:
                cats.append('①系統缺')
            else:
                if nrm(x['name']) != nrm(s['name']) and nrm(x['name']).replace('名稱', '') != nrm(s['name']):
                    cats.append('⑤欄名不同')
                if x['idx'] in alias_used and nrm(x['name']) == nrm(s['name']):
                    pass
                snat = s['nat'].split('(')[0]
                xn = x['nat']
                if xn != snat and not (x['name'] == '序號' and snat in ('自動編號', '手工')) and '無資料列' not in s['nat']:
                    cats.append('③性質不符')
                elif '無資料列' in s['nat'] and xn != snat:
                    cats.append('③性質不符')
                if posn[x['idx']] not in keep:
                    cats.append('⑤欄序不同')
                if xn == '公式' and snat == '公式':
                    vx, vs = canon_name(x['name']), canon_name(s['name'])
                    xf = x['formula']
                    sf = s['formula']
                    if xf and sf:
                        xe, xu = xl_formula_to_py(xf, None)
                        vsx = canon_name(next((d['name'] for d in data_cols if d['formula'] == sf), s['name']))
                        se, su = sys_formula_to_py(sf, l2n, None)
                        res_, why = formulas_equal(xe, se, {k: v for k, v in xdefs.items() if k != vx}, {k: v for k, v in sdefs.items() if k != vs}, 6)
                        if res_ is None:
                            note = '④未判定:' + why
                            zrec['cnt']['④未判定'] += 1
                        elif not res_:
                            cats.append('④公式不同')
                            note = why
                elif xn == '公式' and snat != '公式':
                    note = '(公式 → 系統不是公式,見③)'
            dbk = s['key'] if s else None
            dbcol = ('model_ie_process.' + dbk if dbk in dbcols['model_ie_process'] else ('model_ie_row_actual.' + dbk if dbk in dbcols['model_ie_row_actual'] else None)) if dbk else None
            zrec['rows'].append(dict(x=x, s=s, cats=cats, note=note, alias=alias_used.get(x['idx'], ''), dbcol=dbcol, dbkey=dbk))
            for c in cats:
                zrec['cnt'][c] += 1
        used_s = {pair[i] for i in pair}
        for s in sc:
            if s['idx'] not in used_s:
                dbk = s['key']
                dbcol = ('model_ie_process.' + dbk if dbk in dbcols['model_ie_process'] else None) if dbk else None
                lab = '②系統多' if xc else '(⑪沒有此分區)'      # ⑪ 整區沒定義時,系統的欄不算「多」(基準沒說話),另列
                zrec['rows'].append(dict(x=None, s=s, cats=[lab], note='', alias='', dbcol=dbcol, dbkey=dbk))
                zrec['cnt'][lab] += 1
        for k, v in zrec['cnt'].items():
            tot[k] += v
        zones.append(zrec)
    R['zones'] = zones
    R['tot'] = tot
    # ⑪ 有、⑦ 沒有的分區
    z7set = {(z['seg'], z['zone']) for z in Z7}
    R['xl_only_zones'] = sorted(k for k in ref if k not in z7set)
    # 畫面有、⑦ 沒有的分區
    R['screen_only_zones'] = []
    for sg, tabs in (screen or {}).items():
        for t in tabs:
            if (SEGZH[sg], t['zone']) not in z7set:
                R['screen_only_zones'].append((SEGZH[sg], t['zone']))
    # Excel 內部不一致:⑪ vs 資料頁籤 vs ⑦
    inc = []
    for z7 in Z7:
        seg, zone = z7['seg'], z7['zone']
        xc = sorted(ref.get((seg, zone), []), key=lambda r: r['seq'])
        d = ex['data'].get((seg, zone)) or ex['data'].get((seg, ref_orig_name.get((seg, zone), zone))) or []
        rec = dict(seg=seg, zone=zone, n7=z7['ncols'], n11=len(xc), ndata=len(d), diffs=[])
        if not xc and not d:
            rec['diffs'].append('⑪、資料頁籤都沒有這區欄表')
        elif not xc:
            rec['diffs'].append('⑪ 沒有這個分區;資料頁籤有 %d 欄:%s' % (len(d), ' / '.join(c['name'] for c in d)))
        elif not d:
            rec['diffs'].append('資料頁籤沒有這個分區;⑪ 有 %d 欄' % len(xc))
        else:
            xn = [nrm(r['name']) for r in xc]
            dn = [nrm(c['name']) for c in d]
            only_x = [r['name'] for r in xc if nrm(r['name']) not in dn]
            only_d = [c['name'] for c in d if nrm(c['name']) not in xn]
            if len(xc) != len(d):
                rec['diffs'].append('欄數:⑪ %d、資料頁籤 %d、⑦ %s' % (len(xc), len(d), z7['ncols']))
            if only_x:
                rec['diffs'].append('⑪ 有、資料頁籤沒有(依欄名,未做同義對照):' + ' / '.join(only_x))
            if only_d:
                rec['diffs'].append('資料頁籤有、⑪ 沒有(依欄名,未做同義對照):' + ' / '.join(only_d))
            # 性質/公式(同名欄)
            dd = {nrm(c['name']): c for c in d}
            for r in xc:
                c = dd.get(nrm(r['name']))
                if c:
                    dn_nat = '公式' if c['formula'] else '手工'
                    if dn_nat != r['nat'] and not (r['nat'] == '下拉' and dn_nat == '手工'):
                        rec['diffs'].append('「%s」性質:⑪ %s、資料頁籤 %s(第一列 %s)' % (r['name'], r['nat'], dn_nat, c['formula'] or '手填'))
        if z7['ncols'] is not None and xc and int(z7['ncols']) != len(xc):
            rec['diffs'].append('⑦ 欄數 %s 與 ⑪ %d 不同' % (z7['ncols'], len(xc)))
        if z7['ncols'] is not None and d and int(z7['ncols']) != len(d):
            rec['diffs'].append('⑦ 欄數 %s 與資料頁籤 %d 不同' % (z7['ncols'], len(d)))
        inc.append(rec)
    R['inconsistent'] = inc
    R['data_cols_atom'] = [c['name'] for c in (ex['data'].get(('裁斷', 'ATOM')) or [])]
    # ⑪ 的分區名與 ⑦ 不同
    R['zone_name_diff'] = [(seg, orig, ZONE_ALIAS[(seg, orig)]) for (seg, orig) in sorted({(r['seg'], r['zone']) for r in ex['ref']}) if (seg, orig) in ZONE_ALIAS]
    # 畫面欄 vs DB 欄
    scr_db = []
    shown_keys = set()
    for z in zones:
        for s in z['sc']:
            if s['key']:
                shown_keys.add(s['key'])
            if s['key'] and not (s['key'] in dbcols['model_ie_process'] or s['key'] in dbcols['model_ie_row_actual']):
                scr_db.append((z['seg'], z['zone'], s['name'], s['key'], '畫面有此欄,DB 沒有同名欄(計算欄不存庫屬正常,見「性質」)', s['nat']))
            elif not s['key']:
                scr_db.append((z['seg'], z['zone'], s['name'], '', '畫面欄沒有對到任何資料庫欄(後製組等動態欄)', s['nat']))
    META = {'id', 'model_id', 'eolr', 'segment', 'zone', 'seq', 'updated_by', 'updated_at', 'row_id'}
    db_only = [c for c in dbcols['model_ie_process'] + dbcols['model_ie_row_actual'] if c not in shown_keys and c not in META and not c.startswith('post_')]
    R['screen_vs_db'] = scr_db
    R['db_only'] = sorted(set(db_only))
    R['db_post_cols'] = [c for c in dbcols['model_ie_process'] if c.startswith('post_')]
    if dbcopy and os.path.exists(dbcopy):
        shutil.rmtree(os.path.dirname(dbcopy), ignore_errors=True)       # 清掉 DB 複本與臨時服務記錄
    return R


# ───────────────────────── 六、輸出 ─────────────────────────
CATS = ['①系統缺', '②系統多', '③性質不符', '④公式不同', '⑤欄名不同', '⑤欄序不同']


def md(R, a):
    L = []
    A = L.append
    z = R['zones']
    tot = R['tot']
    A('# 欄位結構:Excel(IE_spec_Jim.xlsx)對系統實際 · 差異表 · 2026-10-10')
    A('')
    A('> 指令:`2026-10-10 09:05 第 1 階:規格對帳(唯讀)`。**全程唯讀:不改程式、不改規格、不匯入、不碰 129、不打包、不推遠端。**只產差異表,**不判定誰對**,要補什麼怎麼補由中樞裁、Jim 核。')
    A('> 產生:`python tools\\spec_vs_system.py`(可重複跑;%s)。基準檔:`%s`(分頁:%s)。' % (R['when'], R['xlsx'], '、'.join(R['sheets'])))
    A('> **基準只有 Excel ⑪欄位明細 + ⑦分區清單**。系統那一側分開取兩份:**a 畫面實際渲染的欄**(臨時埠、Chromium 真登入、逐分區抓表頭與第一筆資料列的可輸入/下拉/鎖死)、**b 資料庫實際欄位**(同一份 DB 複本 PRAGMA)。`IE_SYS_DUMP.csv`、`10_SPEC_欄位.csv`、`IE_SPEC_V2.csv`、`IE_COLUMN_SPEC.md` **一律沒有當基準、也沒讀**;系統的欄位定義我讀了 `ie_excel_source`(它是系統**執行期**載入的欄位表,屬系統那一側),只用來取「欄的公式字串與資料庫欄對應」。')
    if R['unable']:
        A('')
        A('> **做不到的(當場寫):**')
        for u in R['unable']:
            A('> - ' + u)
    A('')
    A('## 第一節 · 一句話總結')
    A('')
    n11 = sum(len(x['xc']) for x in z)
    bad = sorted(z, key=lambda t: -(sum(t['cnt'].get(c, 0) for c in ('①系統缺', '②系統多', '③性質不符', '④公式不同', '⑤欄名不同'))))
    s5 = tot.get('⑤欄名不同', 0) + tot.get('⑤欄序不同', 0)
    A('**⑦ 列 %d 區;⑪ 只定義其中 %d 區(%d 欄),⑪ 的分區名有 %d 個與 ⑦ 不同。以 ⑪ 為基準,系統(畫面)差:①系統缺 %d 欄、②系統多 %d 欄、③性質不符 %d 欄、④公式不同 %d 欄、⑤欄名不同/欄序不同 %d 欄(合計 %d 項差異);最嚴重的三區:%s。**' % (
        len(z), sum(1 for x in z if x['xc']), n11, len(R['zone_name_diff']), tot.get('①系統缺', 0), tot.get('②系統多', 0), tot.get('③性質不符', 0), tot.get('④公式不同', 0), s5,
        sum(tot.get(c, 0) for c in CATS), '、'.join('**%s/%s**(%d 項)' % (t['seg'], t['zone'], sum(t['cnt'].get(c, 0) for c in CATS)) for t in bad[:3])))
    A('')
    A('| 類別 | 項數 |')
    A('|---|---:|')
    for c in CATS:
        A('| %s | %d |' % (c, tot.get(c, 0)))
    if tot.get('(⑪沒有此分區)'):
        A('| (⑪ 整區沒定義的分區,系統欄不算「多」,另列)%d 區 | %d 欄 |' % (sum(1 for t in z if not t['xc']), tot['(⑪沒有此分區)']))
    if tot.get('④未判定'):
        A('| (④ 兩邊都是公式但算式含無法解析的名稱,未判定) | %d |' % tot['④未判定'])
    A('| Excel 內部不一致(第三節) | %d 區有差異 |' % sum(1 for i in R['inconsistent'] if i['diffs']))
    A('| 畫面欄 vs 資料庫欄不一致(第四節) | %d 項 |' % (len(R['screen_vs_db']) + len(R['db_only'])))
    A('')
    A('**差異 ≠ 0 → 紅燈**(`00_規格優先流程` 關卡 3 條 10);本腳本在差異 ≠ 0 時 exit code = 1。')
    A('')
    A('★**分區清單**:⑦ 列 %d 區;%s。⑪ 另有、⑦ 沒有的分區名(舊名):%s。' % (
        len(z), ('畫面有 ⑦ 沒有的分區:' + str(R['screen_only_zones'])) if R['screen_only_zones'] else '畫面 %d 區與 ⑦ 名稱完全相同(多 0、少 %d)' % (sum(1 for t in z if t['screen_found']), sum(1 for t in z if not t['screen_found'])),
        '、'.join('%s/%s(⑦ 叫「%s」)' % (s, o, n) for s, o, n in R['zone_name_diff']) or '無'))
    A('')
    A('## 第二節 · 逐區差異表(⑦ 的 23 區,以 ⑪ 為基準)')
    A('')
    A('讀法:左半 = Excel ⑪;右半 = 系統畫面實際渲染的欄(性質取自畫面:鎖死=公式、下拉選單=下拉、可輸入=手工;無資料列的區取規格表欄性質並標明);「DB 欄」= 該畫面欄對應的資料庫欄(model_ie_process / model_ie_row_actual,無則空)。')
    A('「系統公式」= 系統執行期載入的欄公式字串(儲存格寫法)。④ 公式是用**隨機代入數值比算結果**判斷(兩邊各自遞迴展開到手填欄,代入 6 組隨機值),不是比字串;算式含無法解析名稱的標「④未判定」。')
    A('**配對假設**(執行端為了能比對而做的「同一欄」對照,**不是規格,請核**):')
    A('')
    A('| ⑪ 欄名 | 系統欄名 | 限定分區 | 說明 |')
    A('|---|---|---|---|')
    for xn, sn, zs, why in ALIAS:
        if nrm(xn) != nrm(sn):
            A('| %s | %s | %s | %s |' % (xn, sn, '/'.join(sorted(zs)) if zs else '全部', why))
    A('| postN_標時/理論人數/實際人數 | 〈工序名〉_標準時間/理論人數/實際人數 | 裁斷機 | ⑪ 通用寫法 ↔ 系統後製組,依序對照 |')
    A('')
    for t in z:
        c = t['cnt']
        A('### %s / %s' % (t['seg'], t['zone']))
        A('')
        A('⑦:欄數 %s、欄序範圍 %s、結構 %s · ⑪ %d 欄 · 畫面 %d 欄 · %s' % (t['n7'], t['seqrange7'] or '—', t['struct7'] or '—', len(t['xc']), len(t['sc']),
                                                      ' · '.join('%s %d' % (k, v) for k, v in c.items()) or '無差異'))
        A('')
        if not t['xc']:
            A('**⑪ 沒有這個分區的欄位定義。** 畫面有 %d 欄:%s。' % (len(t['sc']), ' / '.join(s['name'] for s in t['sc'])))
            A('')
            continue
        A('| ⑪欄序 | ⑪欄名 | ⑪性質 | ⑪公式 | ⑪精度 | 畫面欄序 | 畫面欄名 | 畫面性質 | 系統公式 | DB 欄 | 差異類別 | 備註 |')
        A('|---:|---|---|---|---|---:|---|---|---|---|---|---|')
        for r in t['rows']:
            x, s = r['x'], r['s']
            xs = '%d | %s | %s | %s | %s' % (x['idx'], x['name'], x['nat'], (x['formula'] or '—').replace('|', '/'), x['prec'] or '—') if x else ' |  |  |  | '
            ss = '%d | %s | %s | %s | %s' % (s['idx'], s['name'], s['nat'], (s['formula'] or '—').replace('|', '/'), r['dbcol'] or '—') if s else ' |  |  |  | '
            nt = '; '.join(p for p in [r['note'], ('配對假設:' + r['alias']) if r['alias'] else '', ('⑪備註:' + x['note']) if x and x['note'] else ''] if p)
            A('| %s | %s | %s | %s |' % (xs, ss, ('**' + '+'.join(r['cats']) + '**') if r['cats'] else '一致', nt.replace('|', '/')))
        A('')
    A('## 第三節 · Excel 內部不一致清單(給 Jim 裁;★我沒有挑任何一邊)')
    A('')
    A('同一個 xlsx 裡有三處講「欄位長什麼樣」:**⑪欄位明細**、**⑦分區清單(欄數)**、**資料頁籤(裁斷/針車/成型/STF 四頁的各分區表頭與第一列公式)**。下表逐區列出三者不一致處。**指令裡寫的「分頁③」**:這個檔沒有叫 ③ 的分頁(分頁有:%s),我把「資料頁籤各分區的表頭」當作你指的那一側;若你指別處請告知。' % '、'.join(R['sheets']))
    A('')
    A('| 頁籤 | 分區 | ⑦欄數 | ⑪欄數 | 資料頁籤欄數 | 不一致 |')
    A('|---|---|---:|---:|---:|---|')
    for i in R['inconsistent']:
        A('| %s | %s | %s | %s | %s | %s |' % (i['seg'], i['zone'], i['n7'], i['n11'] or '—', i['ndata'] or '—', ('<br>'.join(d.replace('|', '/') for d in i['diffs'])) if i['diffs'] else '三者一致'))
    A('')
    at = next((i for i in R['inconsistent'] if i['zone'] == 'ATOM'), None)
    if at:
        xa = sorted([r for r in R['zones'] if r['zone'] == 'ATOM'][0]['xc'], key=lambda c: c['idx'])
        da = R.get('data_cols_atom') or []
        A('')
        A('**已知一例 · ATOM 區**(兩邊逐字,不裁):')
        A('')
        A('- 資料頁籤(裁斷)ATOM 表頭 %d 欄:%s' % (len(da), ' / '.join(da)))
        A('- ⑪欄位明細 ATOM %d 欄:%s' % (len(xa), ' / '.join('%s(%s)' % (c['name'], c['nat']) for c in xa)))
        A('- ⑦ 欄數:%s。三者互相對不上;**其他 ⑪ 有定義的區也都有同型差異**(見上表,⑪ 比資料頁籤與 ⑦ 多出的欄幾乎都是 流程名稱(越)、生產目標、機器名稱/數量、post1~7、水蜘蛛列)。' % at['n7'])
    A('')
    A('另:⑪ 的分區名與 ⑦ 不同:%s。' % ('、'.join('%s/%s ⇒ ⑦ 叫「%s」' % (s, o, n) for s, o, n in R['zone_name_diff']) or '無'))
    A('')
    A('## 第四節 · 畫面欄 vs 資料庫欄 不一致清單')
    A('')
    A('「畫面欄」= 畫面實際渲染的欄;「DB 欄」= `model_ie_process`、`model_ie_row_actual` 的實際欄位(PRAGMA)。畫面欄 → DB 欄的對應用系統自己的 `COLMAP`(欄名 → 資料庫欄 key)。')
    A('')
    A('**(甲)畫面有、DB 沒有同名欄:**')
    A('')
    A('| 出現在 | (備註) | 畫面欄 | 對應 key | 說明 | 畫面性質 |')
    A('|---|---|---|---|---|---|')
    grp = collections.OrderedDict()
    for r in R['screen_vs_db']:
        grp.setdefault((r[2], r[3], r[4], r[5]), []).append('%s/%s' % (r[0], r[1]))
    for (nm, key, why, nat), zl in grp.items():
        zs = sorted(set(zl))
        A('| %s | %s | %s | %s | %s | %s |' % (('%d 個分區' % len(zs)) if len(zs) > 3 else '、'.join(zs), '(同欄在上列分區重複出現)' if len(zs) > 3 else '', nm, key or '—', why, nat))
    if not R['screen_vs_db']:
        A('| — | — | — | — | 無 | — |')
    A('')
    A('**(乙)DB 有、畫面任何分區都沒有顯示的欄(`model_ie_process` 與 `model_ie_row_actual`,不含 id/鍵/時間/post 後製欄):**')
    A('')
    for c in R['db_only']:
        A('- `%s`' % c)
    A('')
    A('另:DB 的後製欄 `post_*` 共 %d 個(畫面以「〈工序名〉_標準時間/理論人數/實際人數」動態呈現,見第二節裁斷機):%s' % (len(R['db_post_cols']), '、'.join(R['db_post_cols'])))
    A('')
    A('## 第五節 · 限制(據實,不誇大)')
    A('')
    A('- 畫面性質只看每區**第一筆資料列**;沒有資料列的分區(其它直工)取規格表欄性質並標明。')
    A('- 「配對假設」是我為了比對做的對照,全部列在第二節開頭;配錯會讓 ①② 多算或少算,請核。')
    A('- ④ 只比「兩邊都是公式且有同一欄配對」的欄;⑪ 手工/系統公式(或反過來)歸 ③,不再算 ④。')
    A('- DB 的「資料庫實際欄位」取自 5140 站 DB 的複本(欄位結構),不含 129;129 的庫是舊版,不在本次範圍。')
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--xlsx', default=DEFAULT_XLSX)
    ap.add_argument('--db', default=r'D:\smartpn-station\station.db')
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--json', default='')
    ap.add_argument('--user', default='editor')
    ap.add_argument('--pw', default='sim2026')
    ap.add_argument('--no-screen', action='store_true')
    a = ap.parse_args()
    R = run(a)
    text = md(R, a)
    open(a.out, 'w', encoding='utf-8', newline='\n').write(text)
    if a.json:
        json.dump(R, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, default=lambda o: dict(o) if isinstance(o, collections.Counter) else str(o), indent=1)
    t = R['tot']
    n = sum(t.get(c, 0) for c in CATS)
    print('寫出', a.out)
    print('⑦ %d 區;差異:' % len(R['zones']) + ' '.join('%s %d' % (c, t.get(c, 0)) for c in CATS) + ';合計 %d;做不到 %d 項' % (n, len(R['unable'])))
    sys.exit(1 if n else 0)
