# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 20 批(第 286~300 條)量測工具。沙盒樹沿用第 13 批那一棵(產品碼 = HEAD 產品碼,base 段逐檔驗)。

本批:20261008_總表頁簽與總結欄位 §六 / 20261009_129台帳與可見性 §二 §三 / 60_120取版與標時處置 §三 /
      初始密碼與建帳號日誌 §一~§三 / 導入版與匯入判準 §三 / 工具列按鈕與更新鈕 §一 §二 / 更新取包的共享認證 §三 §四 /
      更新對使用者友善 §五 / 更新流程驗收與逾時 §六 / 舊系統封存與關閉入口 (1) §六。
分段(每段一份落檔 `b20_<段>.json`,在 BOX):
  base 不開站:5140 指紋(開場);沙盒樹 vs HEAD 產品碼逐檔;289 (c)(d) 原始檔 / 清單;293 (d)(g);298 / 296 字面;
       299 (a) / 300 (j) / 287 (a) 查檔;第 18 批 upd 段實得(同一份產品碼)摘錄
  api  沙盒站(庫 = 5140 線上複本):290~292 (a)(b)(c)(d);289 (e)(f)
  ui   (類 4)沙盒站真瀏覽器:287 / 288 (d);293 (e)(f);294 / 295 (a)~(g)(i);286 (h)(i)(m)
  end  5140 指紋(收尾)
不截圖;落檔只記數字、布林、我自己建的名字與值(Model 只記 id)。沙盒帳號密碼每趟隨機、不落檔。
條文 (a) 點名的那個密碼字串在執行時從清單檔的驗收欄抽出,不寫進本檔、不落檔。
用法:python tools/acc_032_recheck_b20_probe.py <base|api|ui|end>
"""
import hashlib
import io
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13_probe as P13    # noqa: E402
import acc_032_recheck_b18_probe as P18    # noqa: E402

BOX, DC = P13.BOX, P13.DC
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv
P13.USERS['viewer'] = ('viewer', 'B20唯讀', 'read_only')
LIVE = P13.LIVE
fp5140 = P18.fp5140
OLD = os.path.join(DC, '5_產出', '舊系統資料_20261009')
LIST = os.path.join(DC, '5_產出', '032_往來', '查已實作退回', '第20批_清單.json')
UNC_BASE = r'\\127.0.0.1\D$\smartpn-datacenter\DC\9_待刪\032_recheck'
TOK_LOG = ('pbkdf2$', '$2b$', 'sha256$', 'scrypt:')


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def git(*a):
    r = subprocess.run(['git', '-c', 'core.quotepath=off'] + list(a), cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


def spec_pw():
    """條文 (a) 那個字串:290 驗收欄「用 `…` 經建帳號流程」反引號裡那一段(不落檔、不印)。"""
    it = [x for x in json.load(io.open(LIST, encoding='utf-8'))['items'] if x['n'] == 290][0]
    m = re.search(r'用 `([^`]+)` 經建帳號流程', it['acc'])
    assert m, '驗收欄抽不到 (a) 的字串'
    return m.group(1)


# ══ base ═════════════════════════════════════════════════════════════════════
def seg_base():
    P13.seg_banner(1, 1, 'base')
    stt = P13.state()
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip()}
    rc, d = git('diff', '--name-only', '2b3b97a', 'HEAD', '--', '.', ':!tools')
    out['產品碼 2b3b97a(第 18 / 19 批量的那一版)→ HEAD 有變的檔'] = [x for x in d.splitlines() if x]
    # 沙盒樹 vs 本工作樹(HEAD checkout,產品碼沒有未提交改動)逐檔逐位元組;第一趟用 git blob id 比,
    # 被 checkout 的行尾轉換弄成 811 檔假不同(判定不用那一趟),改成兩邊都是工作樹檔案直接比
    rc, st0 = git('status', '--porcelain', '--', '.', ':!tools')
    out['本工作樹產品碼未提交改動'] = [x for x in st0.splitlines() if not x.startswith('??')]
    rc, ls = git('ls-files', '--', '.', ':!tools')
    # 第二趟逐位元組比仍有 272 檔不同 ⇒ 另記「只差行尾(CRLF / LF)」的檔數;判定只看去掉行尾差之後還不同的檔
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
    out['沙盒樹 vs HEAD 產品碼'] = {'追蹤檔數': n, '只差行尾的檔數': len(eol), '只差行尾的檔(.py / .js / .html)': [x for x in eol if re.search(r'\.(py|js|html)$', x)][:30],
                                   '去掉行尾差仍不同': diff[:20], '去掉行尾差仍不同數': len(diff), '沙盒樹沒有': miss[:20], '沙盒樹沒有數': len(miss)}
    # ── 289 (c)(d) ──
    lst = rd(os.path.join(OLD, '受影響header清單_60_120_20261009.md'))
    sec3 = lst.split('## 三', 1)[1] if '## 三' in lst else ''
    hdrs = [int(m.group(1)) for m in re.finditer(r'^\|[^|]+\|\s*(\d+)\s*\|\s*(?:60|120)\s*\|', sec3, re.M)]
    raw = os.path.join(OLD, 'raw')
    out['289 (d) 清單'] = {'檔在': bool(lst), '第三節 header 數': len(hdrs), '摘要寫的列數': re.findall(r'共 \*\*(\d+) 列\*\* 沒進本體', lst),
                           '舊規則列數': re.findall(r'舊規則下沒進本體的列\(對照\)\| (\d+) 列', lst)}
    have = {h: os.path.isdir(os.path.join(raw, 'header_%d' % h)) for h in hdrs}
    cnt = {}
    for h in hdrs:
        nrow = 0
        for f in os.listdir(os.path.join(raw, 'header_%d' % h)) if have[h] else []:
            if f.startswith('cell_'):
                j = json.load(io.open(os.path.join(raw, 'header_%d' % h, f), encoding='utf-8'))
                nrow += sum(len(z.get('rows') or []) for z in (j.get('zones') or []))
        cnt[h] = nrow
    out['289 (c) 原始撈回檔'] = {'16 個 header 的原始資料夾都在': all(have.values()), '不在的': [h for h, v in have.items() if not v],
                                 '各 header cell_* 檔列數合計(含 e60 / e120 兩份)': cnt}
    # ── 293 (d)(g):5140 複本 ──
    c = sqlite3.connect('file:%s?mode=ro' % os.path.join(BOX, 'b20_base_live.db').replace('\\', '/'), uri=True) if os.path.exists(os.path.join(BOX, 'b20_base_live.db')) else None
    if c is None:
        s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
        d0 = sqlite3.connect(os.path.join(BOX, 'b20_base_live.db'))
        s0.backup(d0)
        d0.close()
        s0.close()
        c = sqlite3.connect(os.path.join(BOX, 'b20_base_live.db'))
    Q = lambda s, *a: c.execute(s, a).fetchall()
    out['293 / 289 5140 複本'] = {
        'model_ie_process 列數 / source 分布': Q("SELECT source, COUNT(*) FROM model_ie_process GROUP BY source"),
        'updated_by 分布(NULL 或 import / 其他)': Q("SELECT CASE WHEN updated_by IS NULL THEN 'NULL' WHEN updated_by='import' THEN 'import' ELSE '其他' END, COUNT(*) FROM model_ie_process GROUP BY 1"),
        '(d) 計算欄非空格數': {k: Q("SELECT SUM(%s IS NOT NULL) FROM model_ie_process" % k)[0][0] for k in (
            'standard_time', 'machine_time', 'manual_time', 'cut_machine_operators',
            'post_marking_theory', 'post_skiving_theory', 'post_attach_theory', 'post_edge_theory', 'post_heat_theory', 'post_polish_theory',
            'post_marking_actual', 'post_skiving_actual', 'post_attach_actual', 'post_edge_actual', 'post_heat_actual', 'post_polish_actual')},
        '(d) 裁斷機 / 裁斷手工 / YINGHUI 正常時間非空(這幾區正常時間是公式)': Q("SELECT zone, SUM(normal_time IS NOT NULL) FROM model_ie_process WHERE zone IN ('裁斷機','裁斷手工','YINGHUI') GROUP BY zone"),
        '(d) model_mp 列數(舊系統段層 MP)': Q("SELECT COUNT(*) FROM model_mp")[0][0],
        '(d) ie_process 列數(舊結構表)': Q("SELECT COUNT(*) FROM ie_process")[0][0],
        '289 (e) YINGHUI 列數 / standard_time NULL / =0 / normal_time NULL': Q("SELECT COUNT(*), SUM(standard_time IS NULL), SUM(standard_time=0), SUM(normal_time IS NULL) FROM model_ie_process WHERE zone='YINGHUI'"),
        '版本 model_ie_stage 名稱 = 舊系統導入 / 核准': Q("SELECT stage_name='舊系統導入', is_approved, COUNT(*) FROM model_ie_stage GROUP BY 1, 2"),
        'model_ie_stage_approved 列數': Q("SELECT COUNT(*) FROM model_ie_stage_approved")[0][0]}
    c.close()
    rep = [f for f in os.listdir(OLD) if f.startswith('匯入報告')]
    r12 = rd(os.path.join(OLD, '匯入報告_清空重匯_20261012.md'))
    out['293 (g) 匯入報告'] = {'匯入報告檔': rep,
                               '清空重匯報告 含「工序本體列數」': '工序本體列數' in r12, '含「缺漏 0」': '缺漏 0' in r12,
                               '含「不匯」': '不匯' in r12, '含漏的原因(唯一值重複 / 後到不匯)': '唯一值重複' in r12}
    # ── 298 / 296 字面(產品碼,tools 除外)──
    def lit(s):
        rc2, o = git('grep', '-l', '-F', s, '--', '.', ':!tools', ':!*.md', ':!test*', ':!**/test*')
        return [x for x in o.splitlines() if x]
    out['298 / 296 產品碼字面'] = {s: lit(s) for s in (
        '更新失敗,已恢復原版本', '已恢復原版本', '請先存檔', '連不到更新路徑', '認證被拒', '更新包壞了', '健檢沒過')}
    # ── 第 18 批 upd 段實得(同一份產品碼):更新失敗時畫面看到什麼 ──
    b18u = json.load(io.open(os.path.join(BOX, 'b18_upd.json'), encoding='utf-8'))
    neg = b18u['53-4 反案']
    pos = b18u['53-4 正案']
    out['第 18 批 upd 段實得'] = {
        '反案 結果檔 ok / code / reason': [neg['結果檔']['ok'], neg['結果檔']['code'], neg['結果檔']['reason']],
        '反案 #msg 歷程(秒, 字)': [[x[0], x[1]] for x in neg['#msg 歷程']],
        '反案 收尾滑過提示': neg['收尾滑過提示']['text'],
        '反案 畫面含「更新失敗」': neg['畫面字 含「更新失敗」'], '反案 畫面含「已退回」': neg['畫面字 含「已退回」'],
        '反案 頁面 load 次數': neg['頁面 load 次數'],
        '正案 結果檔 ok / code': [pos['結果檔']['ok'], pos['結果檔']['code']],
        '正案 秒': pos['秒'], '正案 頁面 load 次數': pos['頁面 load 次數'], '正案 收尾滑過提示': pos['收尾滑過提示']['text']}
    # ── 299 (a) 真機 5140 更新證據;300 (j);287 (a) ──
    o5 = os.listdir(os.path.join(DC, '5_產出'))
    out['299 (a) 5_產出 第一層名稱含 5140 且含 更新'] = [x for x in o5 if '5140' in x and '更新' in x]
    tq = rd(os.path.join(DC, '00_任務順序.md'))
    out['299 (a) 00_任務順序 sim129 / 更新鍵那一列在等誰'] = [l.split('|')[-2].strip() for l in tq.splitlines() if l.startswith('|') and '更新鍵 · sim129 真機一按' in l]
    cl = [os.path.join(DC, '3_過程', '08_CHANGE_LOG.md')] + [os.path.join(DC, '3_過程', '封存', f) for f in os.listdir(os.path.join(DC, '3_過程', '封存')) if f.startswith('08_CHANGE_LOG')]
    hit = []
    for p in cl:
        for i, l in enumerate(rd(p).splitlines()):
            if l.startswith('## ') and ('舊系統' in l or '封存' in l and '129' in l):
                hit.append([os.path.basename(p), i + 1, l[:120]])
    out['300 (j) CHANGE_LOG 標題列含 舊系統 / 129 封存'] = hit
    out['300 (j) 08_CHANGE_LOG 含「白名單」且含「新埠 / 5001」的行'] = sum(1 for l in rd(cl[0]).splitlines() if '白名單' in l and ('新埠' in l or '5001' in l))
    t129 = os.path.join(DC, '5_產出', '129台帳')
    out['287 (a) 5_產出\\129台帳 第一層'] = os.listdir(t129)
    rc, o = git('ls-files')
    out['287 (a) repo 檔名含 台帳 / ledger'] = [x for x in o.splitlines() if re.search(r'台帳|ledger', x, re.I)]
    out['5140 收尾'] = fp5140()
    save('b20_base.json', out)
    return 0


# ══ api ══════════════════════════════════════════════════════════════════════
LOG_TABLES = None


def scan_logs(db, needles):
    """全庫每一張名稱含 log 的表、每一個文字欄,數 needles 各出現幾格(needles 不落檔,只回 key 對應的計數)。"""
    c = sqlite3.connect(db)
    tabs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%log%'")]
    out = {}
    for t in tabs:
        cols = [r[1] for r in c.execute('PRAGMA table_info(%s)' % t)]
        rows = c.execute('SELECT %s FROM %s' % (','.join('"%s"' % x for x in cols), t)).fetchall()
        for k, nd in needles.items():
            n = sum(1 for r in rows for v in r if isinstance(v, str) and nd in v)
            if n:
                out.setdefault(t, {})[k] = n
        out.setdefault('_列數', {})[t] = len(rows)
    c.close()
    return out


def seg_api():
    P13.seg_banner(1, 1, 'api')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6041, 'b20api')          # 庫 = 5140 線上複本
    try:
        db = srv.db
        X = spec_pw()
        good = 'B20' + secrets.token_urlsafe(12)
        ca, mgr = Client(srv, 'admin'), Client(srv, 'manager')
        n0 = one(db, 'SELECT COUNT(*) FROM activity_log')
        id0 = one(db, 'SELECT COALESCE(MAX(id), 0) FROM activity_log')
        r = {}
        # (a) 用條文那個字串經建帳號流程建帳號(admin 建 manager、manager 建 editor / viewer)
        for who, cl, role, un in (('admin', ca, 'manager', 'b20m_bad'), ('manager', mgr, 'data_entry', 'b20e_bad'), ('manager', mgr, 'read_only', 'b20v_bad')):
            st, j = cl.call('POST', '/api/users', {'username': un, 'display_name': 'B20 ' + un, 'role': role, 'password': X})
            r['(a) %s 建 %s' % (who, role)] = {'status': st, 'ok': j.get('ok'), 'error': j.get('error'),
                                              '帳號沒建出來': one(db, 'SELECT COUNT(*) FROM sys_users WHERE username=?', un) == 0}
        n1 = one(db, 'SELECT COUNT(*) FROM activity_log')
        fail_rows = q(db, 'SELECT category, action, result, target FROM activity_log WHERE id > ?', id0)
        r['(c) 三次失敗之後 activity_log 新增列數'] = n1 - n0
        r['(c) 新增那幾列(類別 / 動作 / 結果 / 對象)'] = [[x['category'], x['action'], x['result'], x['target']] for x in fail_rows]
        r['(c) account_log 有 b20*_bad 的列數'] = one(db, "SELECT COUNT(*) FROM account_log WHERE target LIKE 'b20%_bad'")
        # (b) 合格密碼建 manager
        st, j = ca.call('POST', '/api/users', {'username': 'b20mgr', 'display_name': 'B20 新經理', 'role': 'manager', 'password': good})
        r['(b) admin 建 manager(合格密碼)'] = [st, j.get('ok'), j.get('error')]
        r['(b) activity_log 查得到這一筆'] = [dict(x) for x in q(db, "SELECT category, action, result, target FROM activity_log WHERE target='b20mgr'")]
        # (d) 全庫掃日誌
        hashes = [x['password_hash'] for x in q(db, 'SELECT password_hash FROM sys_users WHERE password_hash IS NOT NULL')]
        needles = {'條文 (a) 字串': X, '本輪合格密碼': good, '沙盒共用密碼': P13.PW}
        needles.update({'雜湊樣式 %s' % t: t for t in TOK_LOG})
        needles.update({'使用者雜湊值 #%d' % i: h for i, h in enumerate(hashes) if h and len(h) > 20})
        r['(d) 沙盒庫 log 表命中(表 → 項 → 格數)'] = scan_logs(db, needles)
        r['(d) 沙盒站 srv.log 命中'] = {k: rd(srv.logp).count(v) for k, v in needles.items() if rd(srv.logp).count(v)}
        out['290~292'] = r
        # ── 289 (e)(f):有 YINGHUI 列的 Model,API 上那一區的標時 / 合計 ──
        mids = [x['model_id'] for x in q(db, "SELECT DISTINCT model_id FROM model_ie_process WHERE zone='YINGHUI' ORDER BY model_id")]
        y = {'有 YINGHUI 列的 Model 數': len(mids)}
        rows_n = std_none = std_zero = std_pos = 0
        ztot, keys0, segtot, samp = [], None, [], []
        for mid in mids:
            for eolr in (120, 60):
                st, j = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=cutting' % (mid, eolr))
                zz = [z for z in (j.get('zones') or []) if z.get('zone') == 'YINGHUI']
                if st != 200 or not zz:
                    continue
                z = zz[0]
                if keys0 is None:
                    keys0 = {'zone 鍵': sorted(z.keys()), 'row 鍵': sorted((z.get('rows') or [{}])[0].keys()), '回應頂層鍵': sorted(j.keys())}
                for row in z.get('rows') or []:
                    rows_n += 1
                    v = row.get('standard_time')
                    if v in (None, ''):
                        std_none += 1
                    elif float(v) == 0:
                        std_zero += 1
                    else:
                        std_pos += 1
                        if len(samp) < 5:
                            samp.append({'model': mid, 'eolr': eolr, 'standard_time': v, 'normal_time': row.get('normal_time')})
                tot = {k: v for k, v in z.items() if k != 'rows' and not isinstance(v, (list, dict))}
                tot.update({k: v for k, v in (z.get('totals') or z.get('total') or {}).items()} if isinstance(z.get('totals') or z.get('total'), dict) else {})
                ztot.append({'model': mid, 'eolr': eolr, **{k: v for k, v in tot.items() if re.search(r'tot|sum|std|theor|actual|empty|blank|unfilled|missing', k, re.I)}})
                segtot.append({'model': mid, 'eolr': eolr, **{k: v for k, v in j.items() if re.search(r'^seg_|total', k) and not isinstance(v, (list, dict))}})
                break
        y.update({'鍵': keys0, 'YINGHUI 列數(API)': rows_n, 'standard_time 空': std_none, '= 0': std_zero, '> 0': std_pos,
                  '> 0 的樣本': samp, '分區合計欄(每個 Model 取一個 EOLR)': ztot, '段合計欄': segtot})
        out['289 (e)(f)'] = y
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b20_api.json', out)
    return 0


def seg_api289():
    """289 (e)(f) 補量:api 段只看了 standard_time,API 列上另有 standard_time_calc / normal_time_calc(畫面顯示的是哪一個要一起看),
    分區合計另有 zone_ie_sec;段合計 seg_ie_sec / seg_theory 要對「只加算得出來的那些」。"""
    P13.seg_banner(1, 1, 'api289')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6043, 'b20a289')
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        mids = [x['model_id'] for x in q(db, "SELECT DISTINCT model_id FROM model_ie_process WHERE zone='YINGHUI' ORDER BY model_id")]
        cnt = {'列數': 0, 'standard_time_calc 空': 0, '= 0': 0, '> 0': 0, 'normal_time_calc 空': 0, 'normal_time_calc = 0': 0, 'normal_time_calc > 0': 0}
        zs, segchk = [], []
        for mid in mids:
            for eolr in (120, 60):
                st, j = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=cutting' % (mid, eolr))
                zz = [z for z in (j.get('zones') or []) if z.get('zone') == 'YINGHUI']
                if st != 200 or not zz:
                    continue
                z = zz[0]
                for row in z['rows']:
                    cnt['列數'] += 1
                    v = row.get('standard_time_calc')
                    cnt['standard_time_calc 空' if v in (None, '') else ('= 0' if float(v) == 0 else '> 0')] += 1
                    w = row.get('normal_time_calc')
                    cnt['normal_time_calc 空' if w in (None, '') else ('normal_time_calc = 0' if float(w) == 0 else 'normal_time_calc > 0')] += 1
                zs.append({'model': mid, 'eolr': eolr, 'zone_ie_sec': z.get('zone_ie_sec'), 'zone_theory': z.get('zone_theory'), 'zone_mp': z.get('zone_mp'),
                           'zone_actual': z.get('zone_actual'), 'zone_actual_missing': z.get('zone_actual_missing'), 'std_source': z.get('std_source'),
                           'normal_time_nature': z.get('normal_time_nature'),
                           '本區有 std_calc 空的列': sum(1 for r in z['rows'] if r.get('standard_time_calc') in (None, ''))})
                # 段合計 = 各區 zone_ie_sec 相加嗎(段裡算不出來的列不加)
                s_ie = sum(float(x.get('zone_ie_sec') or 0) for x in j['zones'])
                s_row = sum(float(r.get('standard_time_calc') or 0) for x in j['zones'] for r in x['rows'])
                segchk.append({'model': mid, 'eolr': eolr, 'seg_ie_sec': j.get('seg_ie_sec'), '各區 zone_ie_sec 相加': s_ie, '各列 standard_time_calc 相加(空不加)': s_row,
                               '空 standard_time_calc 列數(全段)': sum(1 for x in j['zones'] for r in x['rows'] if r.get('standard_time_calc') in (None, ''))})
                break
        out['YINGHUI 列計數'] = cnt
        out['YINGHUI 分區合計'] = zs
        out['裁斷段合計核對'] = segchk
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b20_api289.json', out)
    return 0


ZMAP = {'主流': '針車主流', '支流': '針車支流', '成型主區': '成型主流', '水蜘蛛': '其它直工'}     # 原始撈回檔舊分區名 → 系統分區名(本輪實查兩顆對得上的)


def _raw_rows(h, seg, eolr):
    """原始撈回檔 header_<h> 某段、某 EOLR 那一份的工序列(去掉 _summary 偽列)。回 None = 沒有那一份。"""
    d = os.path.join(OLD, 'raw', 'header_%d' % (h - 100000 if h >= 100000 else h))     # 系統 ob_header.id = 原始 id + 100000(第一趟沒扣,全對不上)
    if not os.path.isdir(d):
        return None
    for f in sorted(os.listdir(d)):
        if f.startswith('cell_%s' % seg) and f.endswith('.json'):
            j = json.load(io.open(os.path.join(d, f), encoding='utf-8'))
            if int(j.get('eolr') or 0) == int(eolr):
                return [dict(r, _zone=z['zone']) for z in j.get('zones') or [] for r in z.get('rows') or []
                        if not str(r.get('process_name') or '').startswith('_summary') and r.get('value_type') != '_summary']
    return None


def seg_src289():
    """289 (a)(b)(g) / 293 (a)(b):現在系統的工序(API,庫 = 5140 線上複本)對原始撈回檔。
    Model ↔ header 用系統自己的 ob_articles;header 的 EOLR 用 ob_header。逐段比:工序列數、工序名稱多重集合、
    人填欄(標準時間以外的 normal_time / allowance_pct / actual_operators)與標時(standard_time_calc 對原始 standard_time,YINGHUI 除外)。
    名稱只在記憶體比,落檔只記 id 與計數。"""
    P13.seg_banner(1, 1, 'src289')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6044, 'b20src')
    SEGS4 = ('cutting', 'stitching', 'assembly', 'stf')
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        mids = [x['model_id'] for x in q(db, 'SELECT DISTINCT model_id FROM model_ie_process ORDER BY model_id')]
        res, n_both, n_only60 = [], 0, 0
        for mid in mids:
            hs = q(db, 'SELECT DISTINCT h.id, h.eolr FROM ob_articles a JOIN ob_header h ON h.id=a.header_id WHERE a.model_id=? ORDER BY h.id', mid)
            eolrs = sorted({int(h['eolr']) for h in hs if h['eolr'] is not None})
            want = 120 if 120 in eolrs else (60 if 60 in eolrs else None)
            n_both += eolrs == [60, 120]
            n_only60 += eolrs == [60]
            sysrows = {}
            for seg in SEGS4:
                st, j = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, want or 120, seg))
                sysrows[seg] = [dict(r, _zone=z['zone']) for z in (j.get('zones') or []) for r in z.get('rows') or []]
            # 系統的工序對得上哪幾個 header(每段、每個分區(舊名對新名)的列數都相同)
            # 第一趟用工序名稱多重集合比,全對不上:系統的 process_name 欄多數是空的(原始名稱進了別的欄)⇒ 改比分區列數
            def zc(rows, raw):
                d = {}
                for x in rows:
                    z = ZMAP.get(x['_zone'], x['_zone']) if raw else x['_zone']
                    d[z] = d.get(z, 0) + 1
                return d

            def same(h, eolr):
                for seg in SEGS4:
                    rr = _raw_rows(h, seg, eolr) or []
                    if zc(rr, True) != zc(sysrows[seg], False):
                        return False
                return True
            match = [[h['id'], int(h['eolr'])] for h in hs if h['eolr'] is not None and same(h['id'], int(h['eolr']))]
            rec = {'model': mid, 'header(eolr)': [[h['id'], h['eolr']] for h in hs], '應取 EOLR': want,
                   '系統工序列數': {s: len(v) for s, v in sysrows.items()}, '對得上的 header': match}
            # (g) 標時 / 人填欄逐格:取對得上的 header 裡 EOLR = 應取那一個的第一個
            src = [m for m in match if m[1] == want]
            if src:
                h = src[0][0]
                g = {'配對到的列': 0, 'header': h}
                for seg in SEGS4:
                    rr = _raw_rows(h, seg, want) or []
                    # 依(分區(舊名對新名)、該分區第幾列)配對;原始照 seq 排,系統照 API 給的順序(= seq)
                    def keyed(rows, raw):
                        seen, outk = {}, {}
                        for x in (sorted(rows, key=lambda r: (r.get('seq') or 0)) if raw else rows):
                            z = ZMAP.get(x['_zone'], x['_zone']) if raw else x['_zone']
                            seen[z] = seen.get(z, 0) + 1
                            outk[(z, seen[z])] = x
                        return outk
                    ks, kr = keyed(sysrows[seg], False), keyed(rr, True)
                    for k in ks:
                        if k not in kr:
                            continue
                        s, r = ks[k], kr[k]
                        g['配對到的列'] += 1
                        pairs = [('normal_time', s.get('normal_time'), r.get('normal_time')),
                                 ('allowance_pct', s.get('allowance_pct'), r.get('allowance_pct')),
                                 ('actual_operators(EOLR %d)' % want, s.get('actual_operators'), r.get('actual_operators'))]
                        if s['_zone'] != 'YINGHUI' and r.get('_zone') != 'YINGHUI':
                            pairs.append(('標時 standard_time_calc 對 原始 standard_time', s.get('standard_time_calc'), r.get('standard_time')))
                        for nm, a, b in pairs:
                            fa = None if a in (None, '') else float(a)
                            fb = None if b in (None, '') else float(b)
                            eq = (fa is None and fb is None) or (fa is not None and fb is not None and abs(fa - fb) <= 1e-6 * max(1, abs(fa), abs(fb)))
                            f = g.setdefault(nm, {'比的格': 0, '不同': 0, '不同(分區 → 格數)': {}, '樣本': []})
                            f['比的格'] += 1
                            if not eq:
                                f['不同'] += 1
                                f['不同(分區 → 格數)'][s['_zone']] = f['不同(分區 → 格數)'].get(s['_zone'], 0) + 1
                                kind = '原始空、系統有值' if fb is None else ('原始有值、系統空' if fa is None else '兩邊有值、不同')
                                kk = f.setdefault('分類(類 → 分區 → 格數)', {}).setdefault(kind, {})
                                kk[s['_zone']] = kk.get(s['_zone'], 0) + 1
                                if kind == '兩邊有值、不同':
                                    f.setdefault('兩邊有值不同 差的絕對值最大', 0)
                                    f['兩邊有值不同 差的絕對值最大'] = max(f['兩邊有值不同 差的絕對值最大'], abs(fa - fb))
                                    f.setdefault('兩邊有值不同 差 ≤ 0.005 的格數', 0)
                                    f['兩邊有值不同 差 ≤ 0.005 的格數'] += abs(fa - fb) <= 0.005
                                if len(f['樣本']) < 4:
                                    f['樣本'].append({'段': seg, '分區': s['_zone'], '系統': a, '原始': b, '原始 value_type': r.get('value_type')})
                rec['(g) 逐格'] = g
            res.append(rec)
        out['Model 數'] = len(mids)
        out['同時有 60 與 120 的 Model 數'] = n_both
        out['只有 60 的 Model 數'] = n_only60
        out['逐 Model'] = res
        out['對得上「應取 EOLR」那一版的 Model 數'] = sum(1 for r in res if any(m[1] == r['應取 EOLR'] for m in r['對得上的 header']))
        out['對不上的 Model'] = [r['model'] for r in res if not any(m[1] == r['應取 EOLR'] for m in r['對得上的 header'])]
        tot = {}
        for r in res:
            for nm, f in (r.get('(g) 逐格') or {}).items():
                if not isinstance(f, dict):
                    continue
                t = tot.setdefault(nm, {'比的格': 0, '不同': 0, '不同(分區 → 格數)': {}, '有不同的 Model': []})
                t['比的格'] += f['比的格']
                t['不同'] += f['不同']
                for z, n in f['不同(分區 → 格數)'].items():
                    t['不同(分區 → 格數)'][z] = t['不同(分區 → 格數)'].get(z, 0) + n
                for kind, zz in (f.get('分類(類 → 分區 → 格數)') or {}).items():
                    tk = t.setdefault('分類(類 → 分區 → 格數)', {}).setdefault(kind, {})
                    for z, n in zz.items():
                        tk[z] = tk.get(z, 0) + n
                if f.get('兩邊有值不同 差的絕對值最大') is not None:
                    t['兩邊有值不同 差的絕對值最大'] = max(t.get('兩邊有值不同 差的絕對值最大', 0), f['兩邊有值不同 差的絕對值最大'])
                    t['兩邊有值不同 差 ≤ 0.005 的格數'] = t.get('兩邊有值不同 差 ≤ 0.005 的格數', 0) + f['兩邊有值不同 差 ≤ 0.005 的格數']
                if f['不同']:
                    t['有不同的 Model'].append(r['model'])
        out['逐格合計(欄 → 數)'] = tot
        out['配對到的列 合計'] = sum((r.get('(g) 逐格') or {}).get('配對到的列', 0) for r in res)
        out['293 (d) model 表 *_mp 非空的 Model 數'] = one(db, 'SELECT COUNT(*) FROM model WHERE cutting_mp IS NOT NULL OR stitching_mp IS NOT NULL OR assembly_mp IS NOT NULL OR stock_mp IS NOT NULL')
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b20_src289.json', out)
    return 0


# ══ ui(類 4)═══════════════════════════════════════════════════════════════════
JS_CORNER = r"""()=>{
  const W=window.innerWidth, out={寬:W, 右上角字:[], 橫幅:null};
  const b=document.getElementById('smartpn-version-banner');
  if(b){ const r=b.getBoundingClientRect(); out.橫幅={字:b.textContent, left:Math.round(r.left), right:Math.round(r.right), top:Math.round(r.top), 置中:getComputedStyle(b).textAlign}; }
  const walker=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while((n=walker.nextNode())){ const t=n.textContent.trim(); if(!t) continue; const el=n.parentElement; if(!el) continue;
    const st=getComputedStyle(el); if(st.display==='none'||st.visibility==='hidden') continue;
    const rg=document.createRange(); rg.selectNodeContents(n); const r=rg.getBoundingClientRect();
    if(r.width>0 && r.top<90 && r.left>W*0.55) out.右上角字.push(t.slice(0,40)); }
  out['右上角含「批」']=out.右上角字.some(t=>t.includes('批')); out['右上角含「版本」或版本碼']=out.右上角字.some(t=>/版本|[0-9a-f]{7}/.test(t));
  return out; }"""

JS_TOOLBAR = r"""()=>{
  const host=document.getElementById('btn-reload'); if(!host) return {錯:'沒有 #btn-reload'};
  const bar=host.parentNode; const bs=[...bar.querySelectorAll('button')].filter(b=>b.offsetParent!==null);
  const lines=b=>{ const rg=document.createRange(); rg.selectNodeContents(b); const tops=new Set([...rg.getClientRects()].filter(r=>r.width>0).map(r=>Math.round(r.top))); return tops.size; };
  const info=bs.map(b=>{ const r=b.getBoundingClientRect(), st=getComputedStyle(b); return {id:b.id||null, 行數:lines(b), 高:Math.round(r.height), top:Math.round(r.top), 字級:st.fontSize, 字:b.textContent.trim().slice(0,12)}; });
  const u=document.getElementById('updwrap'); let near=null;
  if(u){ const ur=u.getBoundingClientRect(); near=[];
    const walker=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
    while((n=walker.nextNode())){ const t=n.textContent.trim(); if(!t) continue; if(u.contains(n)) continue; const el=n.parentElement; if(!el||el.closest('#updtip')) continue;
      const st=getComputedStyle(el); if(st.display==='none'||st.visibility==='hidden') continue;
      const rg=document.createRange(); rg.selectNodeContents(n); const r=rg.getBoundingClientRect(); if(!r.width) continue;
      const vert=r.bottom>ur.top-2 && r.top<ur.bottom+2; const dx=Math.min(Math.abs(r.left-ur.right), Math.abs(ur.left-r.right));
      if(vert && dx<24 && !el.closest('button')) near.push(t.slice(0,30)); } }
  const ub=document.getElementById('btn-update');
  return {按鈕數:bs.length, 按鈕:info, 折行的按鈕:info.filter(x=>x.行數>1).length, 列數:new Set(info.map(x=>x.top)).size,
          高度種類:[...new Set(info.map(x=>x.高))], 字級種類:[...new Set(info.map(x=>x.字級))],
          更新鈕:ub?{在:true, disabled:ub.disabled, go:ub.classList.contains('go'), 底色:getComputedStyle(ub).backgroundColor, 字:ub.textContent.trim()}:{在:false},
          更新鈕旁邊的字:near}; }"""


def ui_upd_state(pg, srv):
    pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
    pg.wait_for_selector('#grid tr.mrow', timeout=60000)
    pg.wait_for_timeout(3500)
    t = pg.evaluate(JS_TOOLBAR)
    if t.get('更新鈕', {}).get('在'):
        pg.hover('#updwrap')
        pg.wait_for_timeout(600)
        t['滑過提示'] = pg.evaluate("()=>{const e=document.getElementById('updtip'); return e?{display:getComputedStyle(e).display, 字:e.textContent}:null;}")
    return t


def seg_ui():
    P13.seg_banner(1, 1, 'ui')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    conf = os.path.join(stt['root'], 'flask_backend', 'update_source.json')
    assert not os.path.exists(conf), '沙盒樹本來就有 update_source.json ⇒ 先查是誰放的'
    share = os.path.join(BOX, 'b20_share')
    os.makedirs(share, exist_ok=True)
    for f in os.listdir(share):
        raise SystemExit('b20_share 不是空的:%s' % f)
    srv = Srv(stt['root'], 6042, 'b20ui')          # 庫 = 5140 線上複本
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        # 293 (f) 用的 Model:舊系統導入、只有一版、有實際人數、有裁斷 / 針車兩段
        mid = one(db, "SELECT p.model_id FROM model_ie_process p JOIN model_ie_stage s ON s.id=p.stage_id "
                      "WHERE s.stage_name='舊系統導入' AND p.actual_operators>0 AND p.segment='stitching' "
                      "GROUP BY p.model_id HAVING COUNT(DISTINCT p.segment)>=1 ORDER BY p.model_id LIMIT 1")
        sid = one(db, 'SELECT id FROM model_ie_stage WHERE model_id=?', mid)
        out['293 樣本'] = {'model': mid, 'stage': sid, '版本數': one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE model_id=?', mid)}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            # ── 287 / 288 (d) 右上角批次與版本(四頁 × manager)──
            ctx, pg = P13.login_pg(br, srv, 'manager')
            D = {}
            for path in ('/ie-list', '/bianche', '/ie/reviews', '/admin/users', '/ie-edit?model_id=%d&eolr=120&segment=stitching' % mid):
                pg.goto(srv.base + path, wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                D[path.split('?')[0]] = pg.evaluate(JS_CORNER)
            out['287 (d)'] = D
            st, hj = mgr.call('GET', '/api/health')
            out['287 (d) /api/health 鍵'] = sorted(hj.keys()) if isinstance(hj, dict) else None
            # ── 293 (e) 匯入後:總表那一列「—」、編輯頁標示 ──
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.wait_for_selector('#grid tr.mrow', timeout=60000)
            pg.wait_for_timeout(2000)
            JS_ROW = """(m)=>{ const trs=[...document.querySelectorAll('#grid tr.mrow[data-model="'+m+'"]')];
                return trs.map(tr=>{ const c=[...tr.querySelectorAll('td[data-g^="hc."]')]; return {eolr:tr.getAttribute('data-eolr'), locked:tr.getAttribute('data-locked'),
                  人數格:c.map(td=>[td.getAttribute('data-g'), td.textContent.trim()])}; }); }"""
            out['293 (e) 總表 匯入後那一列'] = pg.evaluate(JS_ROW, mid)
            ctx.close()
            ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
            out['293 (f) manager 指派 editor'] = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
            ctx, pg = P13.login_pg(br, srv, 'editor')
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.wait_for_selector('#grid tr.mrow', timeout=60000)
            pg.wait_for_timeout(2000)
            out['293 (f) editor 總表看得到那一列'] = pg.evaluate("(m)=>document.querySelectorAll('#grid tr.mrow[data-model=\"'+m+'\"]').length", mid)
            E = {}
            for eolr in (120, 60):
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=stitching' % (mid, eolr), wait_until='domcontentloaded')
                pg.wait_for_timeout(7000)
                E[eolr] = pg.evaluate("""()=>{ const t=document.body.innerText; return {'含「舊系統導入,尚未核准」':t.includes('舊系統導入,尚未核准'),
                    '含「舊系統導入」':t.includes('舊系統導入'), '含「尚未核准」':t.includes('尚未核准')}; }""")
            out['293 (e) editor 編輯頁'] = E
            ctx.close()
            # ── 293 (f) 送審 → 核准 → 總表數字 = 工序實際人數加總 ──
            ce = Client(srv, 'editor')
            F = {}
            for eolr in (120, 60):
                st, j = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': eolr})
                F['送審 %d' % eolr] = [st, j.get('ok'), j.get('error')]
            ids = [rv.get('id') for rv in (mgr.call('GET', '/api/ie/review/queue')[1].get('reviews') or []) if str(rv.get('model_stage_id')) == str(sid)]
            F['佇列筆數'] = len(ids)
            F['核准'] = [[x[0], x[1].get('ok'), x[1].get('error')] for x in
                         (mgr.call('POST', '/api/ie/review/%s/approve' % i, {'confirm': True, 'confirm_other': True}) for i in ids)]
            F['approved 列'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', mid)
            sums = {}
            for eolr in (120, 60):
                for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                    st, j = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, eolr, seg))
                    tot = 0.0
                    nrow = 0
                    for z in j.get('zones') or []:
                        for row in z.get('rows') or []:
                            nrow += 1
                            v = row.get('actual_operators')
                            tot += float(v) if v not in (None, '') else 0.0
                            for pv in row.get('post_values') or []:
                                a = pv.get('act')
                                tot += float(a) if a not in (None, '') else 0.0
                    sums['%d %s' % (eolr, seg)] = {'工序列數': nrow, '我加的實際人數': round(tot, 4), 'API seg_actual': j.get('seg_actual')}
            F['各段 工序實際人數加總'] = sums
            ctx, pg = P13.login_pg(br, srv, 'manager')
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.wait_for_selector('#grid tr.mrow', timeout=60000)
            pg.wait_for_timeout(2000)
            F['核准後 總表那一列'] = pg.evaluate(JS_ROW, mid)
            ctx.close()
            out['293 (f)'] = F
            # ── 286 (h)(i)(m) ──
            import acc_032_recheck_b19_probe as P19
            L = {}
            for role in ('editor', 'viewer', 'manager'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=60000)
                pg.wait_for_timeout(1500)
                L[role] = pg.evaluate(P19.JS_LIST)
                ctx.close()
            out['286 列表頁'] = L
            out['286 (l) 匯入記錄筆數(summary_import_log)'] = one(db, 'SELECT COUNT(*) FROM summary_import_log')
            # ── 294 / 295 ──
            T = {}
            # (g) 沒有設定 / 連不到 ⇒ 灰
            ctx, pg = P13.login_pg(br, srv, 'manager')
            T['(g) 沒有取包來源設定'] = ui_upd_state(pg, srv)
            json.dump({'unc': UNC_BASE + r'\b20_沒有這個夾'}, open(conf, 'w', encoding='utf-8'))
            T['(g) 來源路徑不存在'] = ui_upd_state(pg, srv)
            # (e) 連得到、沒有新版 ⇒ 灰、點下去沒反應
            json.dump({'unc': UNC_BASE + r'\b20_share'}, open(conf, 'w', encoding='utf-8'))
            s0 = ui_upd_state(pg, srv)
            reqs, dlg = [], []
            pg.on('request', lambda r: reqs.append(r.url) if '/api/update/apply' in r.url else None)
            pg.on('dialog', lambda d: (dlg.append(d.message[:40]), d.dismiss()))
            try:
                pg.click('#btn-update', timeout=3000, force=True)
            except Exception as e:
                s0['點擊例外'] = type(e).__name__
            pg.wait_for_timeout(2000)
            s0['點下去之後 apply 請求數'] = len(reqs)
            s0['點下去之後 對話框數'] = len(dlg)
            s0['點下去之後 有蓋版確認框'] = pg.evaluate("()=>[...document.querySelectorAll('div,section')].filter(e=>e.offsetParent!==null && /要更新到第/.test(e.textContent||'') && e.children.length<20).length")
            T['(e) 連得到、沒有新版'] = s0
            # (e) 有新版 ⇒ 綠、按得動(只看狀態,不按)
            os.makedirs(os.path.join(share, '第99批_B20', 'program'), exist_ok=True)
            T['(e) 有新版(第99批)'] = ui_upd_state(pg, srv)
            # (a)(c)(d) 寬畫面、(b) 窄畫面
            T['(a)(c)(d) 1600 寬'] = pg.evaluate(JS_TOOLBAR)
            for w in (900, 640):
                pg.set_viewport_size({'width': w, 'height': 900})
                pg.wait_for_timeout(1200)
                T['(b) %d 寬' % w] = pg.evaluate(JS_TOOLBAR)
            ctx.close()
            # (i) editor / viewer 看不到更新鈕
            for role in ('editor', 'viewer'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=60000)
                pg.wait_for_timeout(3000)
                T['(i) %s #btn-update 節點' % role] = pg.evaluate("()=>document.querySelectorAll('#btn-update').length")
                ctx.close()
            out['294 / 295'] = T
            br.close()
    finally:
        srv.stop()
        if os.path.exists(conf):
            os.remove(conf)
        # 第一趟在這裡 rmdir 撞 WinError 5(剛停的站 / 同步還握著),整段沒落檔 ⇒ 重試,刪不掉就記下來,不擋落檔
        import time as _t
        pk = os.path.join(share, '第99批_B20', 'program')
        for _ in range(20):
            try:
                if os.path.isdir(pk):
                    os.rmdir(pk)
                if os.path.isdir(os.path.dirname(pk)):
                    os.rmdir(os.path.dirname(pk))
                break
            except OSError:
                _t.sleep(1.5)
        out['假包夾 收尾已移除'] = not os.path.isdir(os.path.dirname(pk))
    out['沙盒樹 update_source.json 收尾已移除'] = not os.path.exists(conf)
    out['5140 收尾'] = fp5140()
    save('b20_ui.json', out)
    return 0


def seg_upd():
    """294 / 295 (h)(g 權限):照第 18 批 upd 段的作法(HEAD 程式複製成沙盒樹、ATLAS_UPDATE_MODE=serve、本機迴路 UNC 包夾),
    ① 好包:manager 真瀏覽器按【更新】→ 確認框【更新】,之後每 0.5 秒記 #btn-update 的 disabled / class,直到結果檔寫完且 /api/health 回 200 再多看 20 秒;
    ② 拔掉權限:另開一個包夾,icacls 對目前使用者 deny 讀取,鈕要灰、提示「連不到更新路徑」。"""
    import glob
    import shutil
    import tempfile
    import time
    P13.seg_banner(1, 1, 'upd')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    tmp = tempfile.mkdtemp(prefix='b20_upd_', dir=BOX)
    tree = os.path.join(tmp, 'tree')
    be = os.path.join(tree, 'flask_backend')
    data = os.path.join(be, 'data')
    os.makedirs(data)
    src_be = os.path.join(ROOT, 'flask_backend')
    for f in os.listdir(src_be):
        p_ = os.path.join(src_be, f)
        if os.path.isfile(p_) and os.path.splitext(f)[1] in ('.py', '.json', '.sql', '.txt'):
            shutil.copy2(p_, be)
    for f in os.listdir(ROOT):
        p_ = os.path.join(ROOT, f)
        if os.path.isfile(p_) and os.path.splitext(f)[1] in ('.html', '.js', '.css', '.py') and not f.startswith(('_', 'test_', 'sim', 's14', 'uat')):
            shutil.copy2(p_, tree)
    dbp = os.path.join(data, 'sbx.db')
    s0 = sqlite3.connect('file:%s?mode=ro' % stt['seed_db'].replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(dbp)
    s0.backup(d0)
    d0.close()
    s0.close()
    port = P18.free_port()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=dbp, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', ATLAS_UPDATE_MODE='serve',
               ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share'), B13_PW=P13.PW, TEMP=tmp, TMP=tmp)
    env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    env.pop('ATLAS_BACKUP_DIR', None)
    os.makedirs(env['ATLAS_BACKUP_SHARE'])
    users = [('b20_mgr', 'B20經理', 'manager')]
    mk = subprocess.run([sys.executable, '-c', P13.MK % {'fb': be, 'db': dbp, 'users': users}], capture_output=True, encoding='utf-8',
                        errors='replace', env=env)
    assert 'USERS_OK' in mk.stdout, (mk.stdout[-300:], mk.stderr[-800:])
    upd_local = os.path.join(BOX, 'b20_upd_src_%d' % os.getpid())
    os.makedirs(upd_local)
    upd_unc = os.path.join(UNC_BASE, os.path.basename(upd_local))
    out['更新來源 UNC 讀得到'] = os.path.isdir(upd_unc)
    conf = os.path.join(be, 'update_source.json')
    json.dump({'unc': upd_unc}, open(conf, 'w', encoding='utf-8'))
    sj = os.path.join(be, 'update_settings.json')
    c0 = json.load(open(sj, encoding='utf-8'))
    c0['countdown_s'] = 2
    c0['est_minutes'] = 1
    json.dump(c0, open(sj, 'w', encoding='utf-8'))
    sys.path.insert(0, src_be)
    import version_info as vi
    logf = open(os.path.join(tmp, 'svc.log'), 'ab')
    started = []
    deny_dir = os.path.join(BOX, 'b20_deny_src_%d' % os.getpid())

    def start():
        p_ = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=be, env=env, stdout=logf, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, creationflags=0x08000000)
        started.append(p_.pid)
        t0 = time.time()
        while time.time() - t0 < 90:
            if P18.get(base + '/api/health', 3)[0] == 200:
                return True
            time.sleep(0.5)
        return False

    def make_pack(n, name):
        d = os.path.join(upd_local, '第%d批_%s' % (n, name))
        pg_ = os.path.join(d, 'program', 'flask_backend')
        os.makedirs(pg_)
        open(os.path.join(pg_, '_b20_batch_%d.txt' % n), 'w').write('b20 %d %s' % (n, name))
        pairs = {rel: hashlib.sha256(open(p_, 'rb').read()).hexdigest() for rel, p_ in vi._files(tree)}
        for dp, dn, fn in os.walk(os.path.join(d, 'program')):
            for f in fn:
                p_ = os.path.join(dp, f)
                pairs[os.path.relpath(p_, os.path.join(d, 'program')).replace('\\', '/')] = hashlib.sha256(open(p_, 'rb').read()).hexdigest()
        json.dump({'batch': n, 'fingerprint': vi.fingerprint_of(pairs)}, open(os.path.join(pg_, 'BUILD.json'), 'w'))
        decl = {}
        for dp, dn, fn in os.walk(os.path.join(d, 'program')):
            for f in fn:
                p_ = os.path.join(dp, f)
                decl[os.path.relpath(p_, os.path.join(d, 'program')).replace('\\', '/')] = hashlib.sha256(open(p_, 'rb').read()).hexdigest()
        json.dump({'batch': n, 'files': decl}, open(os.path.join(d, '包內容.json'), 'w'))
        open(os.path.join(d, '驗收範圍.md'), 'w', encoding='utf-8').write('# 沙盒\n\n## 範圍\n\nB20沙盒第%d批\n\n## Jim 怎麼驗\n\n沙盒\n' % n)
        return d

    def page_mgr(br):
        ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
        pg = ctx.new_page()
        pg.goto(base + '/login')
        st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                         [users[0][0], P13.PW])
        assert st == 200, st
        pg.goto(base + '/ie-list', wait_until='domcontentloaded')
        pg.wait_for_timeout(4500)
        return ctx, pg

    def hover_tip(pg):
        pg.mouse.move(5, 600)
        pg.wait_for_timeout(200)
        pg.locator('#updwrap').hover()
        pg.wait_for_timeout(600)
        return pg.evaluate("()=>{const t=document.getElementById('updtip'); return t?{display:getComputedStyle(t).display, text:t.innerText}:null;}")

    JS_BTN = "()=>{const b=document.getElementById('btn-update'); return b?[b.disabled, b.className]:null;}"
    try:
        out['起站'] = start()
        cur = json.loads(P18.get(base + '/api/health')[1] or b'{}').get('batch')
        n1 = (cur or 0) + 1
        make_pack(n1, '好包')
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = page_mgr(br)
            out['(h) 按之前 鈕'] = pg.evaluate(JS_BTN)
            out['(h) 按之前 滑過提示'] = hover_tip(pg)
            t0 = time.time()
            pg.click('#btn-update')
            pg.wait_for_timeout(800)
            okb = pg.locator('.atlas-dlg button, [role=dialog] button').filter(has_text='更新')
            if okb.count():
                okb.last.click()
            else:
                pg.get_by_role('button', name='更新').last.click()
            tl, res, done, health_ok_at, enabled_while_running = [], None, None, None, 0
            clicks_tried = []
            while time.time() - t0 < 600:
                time.sleep(0.5)
                try:
                    b = pg.evaluate(JS_BTN)
                except Exception as e:
                    b = ['例外', type(e).__name__]
                if not tl or tl[-1][1:] != [b[0] if b else None, b[1] if b else None]:
                    tl.append([round(time.time() - t0, 1), b[0] if b else None, b[1] if b else None])
                if done is None:
                    try:
                        r_ = json.load(open(os.path.join(data, 'update_result.json'), encoding='utf-8'))
                        if not r_.get('running') and float(r_.get('ts', 0)) > t0 - 1:
                            res, done = r_, time.time()
                    except Exception:
                        pass
                    if b and b[0] is False:
                        enabled_while_running += 1
                        # 按得動嗎:真的點一次,看有沒有送出第二個 apply
                        try:
                            n_req = []
                            pg.on('request', lambda r: n_req.append(1) if '/api/update/apply' in r.url else None)
                            pg.click('#btn-update', timeout=1500)
                            pg.wait_for_timeout(500)
                            clicks_tried.append([round(time.time() - t0, 1), len(n_req)])
                            for _k in ('Escape',):
                                pg.keyboard.press(_k)
                        except Exception as e:
                            clicks_tried.append([round(time.time() - t0, 1), type(e).__name__])
                elif health_ok_at is None and P18.get(base + '/api/health', 3)[0] == 200:
                    health_ok_at = time.time()
                elif health_ok_at is not None and time.time() - health_ok_at > 20:
                    break
            out['(h) 正案'] = {'結果檔': {k: (res or {}).get(k) for k in ('ok', 'batch', 'code', 'reason')},
                               '結果檔寫完(秒)': round(done - t0, 1) if done else None,
                               '健檢 200(秒)': round(health_ok_at - t0, 1) if health_ok_at else None,
                               '鈕狀態歷程(秒, disabled, class)': tl[:60],
                               '結果檔寫完之前 鈕是 enabled 的取樣次數': enabled_while_running, '那段期間真的點的結果(秒, apply 請求數)': clicks_tried[:10]}
            ctx.close()
            # ── (g) 拔掉共享路徑權限 ──
            os.makedirs(deny_dir)
            os.makedirs(os.path.join(deny_dir, '第%d批_權限' % (n1 + 1), 'program'))
            me = os.environ.get('USERNAME')
            r1 = subprocess.run(['icacls', deny_dir, '/deny', '%s:(OI)(CI)(RD,R)' % me], capture_output=True, encoding='utf-8', errors='replace')
            json.dump({'unc': os.path.join(UNC_BASE, os.path.basename(deny_dir))}, open(conf, 'w', encoding='utf-8'))
            g = {'icacls deny rc': r1.returncode}
            try:
                os.listdir(deny_dir)
                g['本機列得出(應被拒)'] = True
            except PermissionError:
                g['本機列得出(應被拒)'] = False
            ctx, pg = page_mgr(br)
            g['鈕'] = pg.evaluate(JS_BTN)
            g['鈕底色'] = pg.evaluate("()=>getComputedStyle(document.getElementById('btn-update')).backgroundColor")
            g['滑過提示'] = hover_tip(pg)
            g['/api/update/status reachable / reach_code'] = pg.evaluate("async ()=>{const j=await (await fetch('/api/update/status')).json(); return [j.reachable, j.reach_code];}")
            ctx.close()
            out['(g) 拔掉共享路徑權限'] = g
            br.close()
    finally:
        pid = P18.listen_pid(port)
        if pid:
            P18.kill_tree(pid)
        for p_ in started:
            P18.kill_tree(p_)
        logf.close()
        if os.path.isdir(deny_dir):
            subprocess.run(['icacls', deny_dir, '/remove:d', os.environ.get('USERNAME')], capture_output=True)
            shutil.rmtree(deny_dir, ignore_errors=True)
        shutil.rmtree(upd_local, ignore_errors=True)
        out['收尾 deny 夾已移除'] = not os.path.isdir(deny_dir)
        out['收尾 包夾已移除'] = not os.path.isdir(upd_local)
    out['5140 收尾'] = fp5140()
    save('b20_upd.json', out)
    return 0


SEGS = {'upd': seg_upd, 'base': seg_base, 'api': seg_api, 'api289': seg_api289, 'src289': seg_src289, 'ui': seg_ui, 'end': lambda: save('b20_end.json', {'5140 收尾': fp5140()}) and 0}

if __name__ == '__main__':
    sys.exit(SEGS[sys.argv[1]]())
