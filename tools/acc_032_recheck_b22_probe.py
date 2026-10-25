# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 22 批(第 316~326 條,最後一批)量測工具。沙盒樹沿用第 13 批那一棵(產品碼 = HEAD 產品碼,base 段逐檔驗)。

本批:20261012_裁斷新增品包分區 v2 §條5 / 20261012_資料優先序 §條3 / 20261013_xlsx過期文字 §條1 §條2 /
      20261013_刪道不跳框刪版本要確認_v2 §條1~§條5 / 20261013_合併群組位移與 per EOLR §條2 / 權限總表。
分段(每段一份落檔 `b22_<段>.json`,在 BOX):
  base 不開站:5140 指紋;沙盒樹 vs HEAD 產品碼逐檔;317(庫 = 5140 線上複本 + 匯入報告);319 ③ / 323 ①②③ 程式;325 ③ 表結構與列
  api  沙盒站(庫 = 5140 線上複本):316 ③④ 品包插列填值;318 ①②③ 四段其它直工 + 裁斷品包;319 ①② 刪版權限;325 ①④⑤
  ui   (類 4)沙盒站真瀏覽器:316 ①②⑥⑨;318 ④;320;321;322;324;325 ②;326(通則三層,量 10-14 記的兩類)
  tst  (類 4)test_confirm_delete_ui.py / test_group_shift.py 原樣跑(沙盒樹、TEMP 在沙盒):323 ④ / 324 ④
  end  5140 指紋(收尾)
不截圖;落檔只記數字、布林、我自己建的名字與值(Model 只記 id、header 只記原始 id;鞋型名不落檔)。沙盒帳號密碼每趟隨機、不落檔。
用法:python tools/acc_032_recheck_b22_probe.py <base|api|ui|tst|end>
"""
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13_probe as P13    # noqa: E402
import acc_032_recheck_b18_probe as P18    # noqa: E402
import acc_032_recheck_b21_probe as P21    # noqa: E402

BOX, DC = P13.BOX, P13.DC
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv
P13.USERS['viewer'] = ('viewer', 'B22唯讀', 'read_only')
fp5140 = P18.fp5140
OLD = os.path.join(DC, '5_產出', '舊系統資料_20261009')
SEGS4 = ('cutting', 'stitching', 'assembly', 'stf')
REPORT = os.path.join(OLD, '匯入報告_清空重匯_20261012.md')


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


def git(*a):
    r = subprocess.run(['git', '-c', 'core.quotepath=off'] + list(a), cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


def strip_js_comments(s):
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    return '\n'.join(re.sub(r'(^|[^:\'"])//.*$', r'\1', l) for l in s.splitlines())


def js_func(src, name):
    i = src.index('function %s(' % name)
    j = src.index('{', i)
    d, k = 0, j
    while True:
        if src[k] == '{':
            d += 1
        elif src[k] == '}':
            d -= 1
            if d == 0:
                return src[i:k + 1]
        k += 1


def py_func_code(path, name):
    """回函式的程式碼(去掉 docstring 與 # 註解)。"""
    import ast
    import tokenize
    src = rd(path)
    tree = ast.parse(src)
    fn = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name][0]
    seg = '\n'.join(src.splitlines()[fn.lineno - 1:fn.end_lineno])
    out = []
    for t in tokenize.generate_tokens(io.StringIO(seg).readline):
        if t.type == tokenize.COMMENT:
            continue
        out.append(t)
    code = tokenize.untokenize(out)
    ds = ast.get_docstring(fn)
    if ds:
        code = code.replace(ds, '')
    return code


# ══ base ═════════════════════════════════════════════════════════════════════
def seg_base():
    P13.seg_banner(1, 1, 'base')
    stt = P13.state()
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip()}
    rc, d = git('diff', '--name-only', '1423895', 'HEAD', '--', '.', ':!tools')
    out['產品碼 1423895(第 21 批量的那一版)→ HEAD 有變的檔'] = [x for x in d.splitlines() if x]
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
    # ── 317 ──
    dbp = P21.live_copy('b22_base_live.db')
    c = sqlite3.connect(dbp)
    Q = lambda s, *a: [tuple(r) for r in c.execute(s, a).fetchall()]
    sys_h = {r[0] for r in Q('SELECT id FROM ob_header')}
    rep = rd(REPORT)
    sec = rep.split('## 二 · 唯一值重複', 1)[1].split('\n## ', 1)[0]
    groups = []
    for l in sec.splitlines():
        cells = [x.strip() for x in l.strip().strip('|').split('|')]
        if len(cells) == 5 and cells[1].isdigit():
            groups.append({'keep': int(cells[1]), 'keep_n': int(cells[2]), 'drop': int(cells[3]), 'drop_n': int(cells[4])})
    G = []
    for i, g in enumerate(groups):
        def sysid(h):
            return h if h in sys_h else (h + 100000 if h + 100000 in sys_h else None)
        ks, ds = sysid(g['keep']), sysid(g['drop'])
        mids = sorted({r[0] for r in Q('SELECT DISTINCT model_id FROM ob_articles WHERE header_id=? AND model_id IS NOT NULL', ks)}) if ks else []
        per = []
        for m in mids:
            st = Q('SELECT stage_id, COUNT(*) FROM model_ie_process WHERE model_id=? GROUP BY stage_id ORDER BY stage_id', m)
            src = Q("SELECT source, COUNT(*) FROM model_ie_process WHERE model_id=? GROUP BY source", m)
            per.append({'model': m, '各版列數(stage_id, 列)': st, 'source 分布': src})
        G.append({'報告第幾組': i + 1, '保留 header(原始 id)': g['keep'], '不匯 header(原始 id)': g['drop'],
                  '報告保留列 / 不匯列': [g['keep_n'], g['drop_n']], '保留 id < 不匯 id(升冪先到先留)': g['keep'] < g['drop'],
                  '系統有保留 header': ks is not None, '系統有不匯 header': ds is not None, '保留 header 掛的 Model 與列數': per})
    M = {'報告逐組': G, '報告組數': len(groups)}
    m = re.search(r'Model 工序本體列數[^|]*\|\s*\*?\*?(\d+)', rep)
    M['報告的應搬總列數'] = int(m.group(1)) if m else None
    M['報告含 8707 或 8166 當應搬'] = bool(re.search(r'應搬[^\n]*(8707|8166)', rep))
    M['5140 線上複本 model_ie_process 列數'] = Q('SELECT COUNT(*) FROM model_ie_process')[0][0]
    M['報告逐組欄名'] = [l for l in sec.splitlines() if l.startswith('| 鞋型')][:1]
    jl = [f for f in os.listdir(OLD) if f.endswith('.json') or f.endswith('.md')]
    M['④ 匯入前逐位元紀錄:舊系統資料夾 .json/.md 內含 sha 字樣的檔'] = [f for f in jl if re.search(r'sha256|sha1|md5', rd(os.path.join(OLD, f)))]
    out['317'] = M
    # ── 319 ③ / 323 ①②③ ──
    app = os.path.join(ROOT, 'flask_backend', 'app.py')
    dbpy = os.path.join(ROOT, 'flask_backend', 'database.py')
    code = py_func_code(app, '_require_stage_deleter')
    out['319 ③ _require_stage_deleter 程式碼(去註解)'] = code.strip()
    out['319 ③ 放行條件只認 data_entry'] = bool(re.search(r"u\['role'\]\s*!=\s*'data_entry'", code)) and code.count("'") == code.count("'") and \
        not re.search(r"'(manager|admin|read_only|agent)'", code)
    html = rd(os.path.join(ROOT, 'ie_model_edit.html'))
    dr = strip_js_comments(js_func(html, 'deleteRowAt'))
    ds_ = strip_js_comments(js_func(html, 'delStage'))
    i18n = rd(os.path.join(ROOT, 'atlas_i18n.js'))
    m = re.search(r"'ask\.delstage':\s*\{\s*zh:\s*'([^']*)'", i18n)
    dcode = py_func_code(dbpy, 'delete_model_ie_row')
    out['323'] = {'① deleteRowAt(去註解)含 AtlasDialog.confirm': 'AtlasDialog.confirm' in dr, '① deleteRowAt(去註解)含 confirm(': bool(re.search(r'\bconfirm\s*\(', dr)),
                  '② delete_model_ie_row(去註解)含 group_confirm': 'group_confirm' in dcode, '② 含 409': '409' in dcode,
                  '② 含 _dissolve_group(同交易解除合併)': '_dissolve_group' in dcode, '② commit 次數': dcode.count('.commit('),
                  '③ delStage(去註解)含 AtlasDialog.confirm': 'AtlasDialog.confirm' in ds_,
                  '③ 確認框字面(ask.delstage zh)': m.group(1) if m else None}
    # ── 325 ③ ──
    cols = [r[1] for r in Q('PRAGMA table_info(model_ie_process)')]
    out['325 ③'] = {'model_ie_process 欄名含 seq 的': [x for x in cols if 'seq' in x.lower()],
                    'model_ie_process eolr 分布': Q('SELECT eolr, COUNT(*) FROM model_ie_process GROUP BY eolr'),
                    '同一 (model, stage, 段, 區, seq) 有兩列以上的數': Q('SELECT COUNT(*) FROM (SELECT 1 FROM model_ie_process GROUP BY model_id, stage_id, segment, zone, seq HAVING COUNT(*)>1)')[0][0],
                    '表名含 seq 或 per_eolr 的表': [r[0] for r in Q("SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE '%seq%' OR name LIKE '%per_eolr%')")],
                    'model_ie_process_group eolr 分布': Q('SELECT eolr, COUNT(*) FROM model_ie_process_group GROUP BY eolr'),
                    '表 ie_process_group / ie_group_headcount 在不在': [r[0] for r in Q("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('ie_process_group','ie_group_headcount')")]}
    c.close()
    os.remove(dbp)
    out['5140 收尾'] = fp5140()
    save('b22_base.json', out)
    return 0


# ══ 共用:挑 Model、指派 editor ═══════════════════════════════════════════════
SQL_PICK = ("SELECT p.model_id FROM model_ie_process p WHERE p.segment='cutting' AND p.zone='其它直工' "
            "AND p.model_id IN (SELECT model_id FROM model_ie_process WHERE segment='stitching' GROUP BY model_id, zone HAVING COUNT(*)>=8) "
            "GROUP BY p.model_id ORDER BY p.model_id")


def setup(srv, need):
    """回 free = [(段, 區)] need 個、各 ≥ 5 列、這一版沒有合併群。
    第一趟(api 段)只找針車段沒有群的分區,Model 3 一個都沒有 ⇒ 改成四段都找;仍不夠 ⇒ 只在沙盒庫把列最多那幾區的群刪掉(兩表),落檔記刪了幾群。"""
    db = srv.db
    mgr = Client(srv, 'manager')
    ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
    mid, tried = P21.pick_assign(db, mgr, ed, SQL_PICK)
    ce = Client(srv, 'editor')
    st, js = ce.call('GET', '/api/model/%d/ie_stages' % mid)
    sid = js.get('active_stage_id')
    zs = [(x['segment'], x['zone'], x['n']) for x in q(db, "SELECT segment, zone, COUNT(*) n FROM model_ie_process WHERE model_id=? AND stage_id=? GROUP BY segment, zone HAVING COUNT(*)>=5 ORDER BY n DESC, segment, zone", mid, sid)]
    ng = lambda s, z: one(db, 'SELECT COUNT(*) FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=?', mid, sid, s, z)
    free = [(s, z) for (s, z, n) in zs if ng(s, z) == 0]
    cleared = []
    for (s, z, n) in zs:
        if len(free) >= need:
            break
        if (s, z) in free:
            continue
        gids = [x['id'] for x in q(db, 'SELECT id FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=?', mid, sid, s, z)]
        cx = sqlite3.connect(db)
        cx.execute('DELETE FROM model_ie_group_headcount WHERE group_id IN (%s)' % ','.join(str(g) for g in gids))
        cx.execute('DELETE FROM model_ie_process_group WHERE id IN (%s)' % ','.join(str(g) for g in gids))
        cx.commit()
        cx.close()
        cleared.append([s, len(gids)])
        free.append((s, z))
    assert len(free) >= need, (len(free), need)
    return db, mgr, ce, mid, sid, tried + [['沙盒庫先刪掉群的分區(段, 群數)', cleared]], free[:need], zs


def sheet(cl, mid, e, seg, sid=None):
    st, j = cl.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s%s' % (mid, e, seg, ('&stage_id=%d' % sid) if sid else ''))
    return j, {z['zone']: z for z in j.get('zones') or []}


def f(x):
    return float(x or 0)


# ══ api ══════════════════════════════════════════════════════════════════════
def seg_api():
    P13.seg_banner(1, 1, 'api')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6061, 'b22api')
    try:
        db, mgr, ce, mid, sid, tried, free, zs = setup(srv, 2)
        e = P21.meolr(db, mid)
        out['樣本'] = {'model': mid, 'eolr': e, 'active_stage_id': sid, '試過的(Model, 指派 status)': tried, '針車沒有群的分區數': len(free)}
        # ── 316 ③④ / 318 ①②③:每段其它直工、裁斷品包,各插一列、填實際人數 3 ──
        W = {}
        for seg, zone in [(s, '其它直工') for s in SEGS4] + [('cutting', '品包')]:
            j1, zz1 = sheet(ce, mid, e, seg)
            n0 = len((zz1.get(zone) or {}).get('rows') or [])
            after = max([r['seq'] for r in (zz1.get(zone) or {}).get('rows') or []] or [0])
            st, ji = ce.call('POST', '/api/model/%d/ie_row' % mid, {'eolr': e, 'segment': seg, 'zone': zone, 'after_seq': after, 'stage_id': sid})
            j2, zz2 = sheet(ce, mid, e, seg)
            rows = (zz2.get(zone) or {}).get('rows') or []
            new = [r for r in rows if r['seq'] == ji.get('seq')]
            db_mid = [list(x.values()) for x in q(db, 'SELECT eolr, seq FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=? ORDER BY seq, eolr', mid, sid, seg, zone)][-4:]
            body = {'eolr': e, 'segment': seg, 'zone': zone, 'seq': ji.get('seq'), 'actual_operators': 3,
                    'base_row_version': (new[0] if new else {}).get('row_version')}
            st2, js = ce.call('POST', '/api/model/%d/ie_rows' % mid, {'eolr': e, 'segment': seg, 'rows': [body], 'stage_id': sid})
            j3, zz3 = sheet(ce, mid, e, seg)
            W['%s/%s' % (seg, zone)] = {
                '分區在 API 上': zone in zz1, '插列前本區列數': n0, '插列': [st, ji.get('ok'), ji.get('error'), ji.get('seq'), ji.get('inserted')],
                '插列後本區列數': len(rows), '插的那一列看得到': bool(new), '插列後(存檔前)庫裡這一區(eolr, seq)': db_mid,
                '存檔後本區列數': len((zz3.get(zone) or {}).get('rows') or []),
                '存檔後那一列看得到、實際人數': [[r['seq'], r.get('actual_operators')] for r in (zz3.get(zone) or {}).get('rows') or [] if r['seq'] == ji.get('seq')],
                '存檔後庫裡這一區(eolr, seq)':[list(x.values()) for x in q(db, 'SELECT eolr, seq FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=? ORDER BY seq, eolr', mid, sid, seg, zone)][-4:],
                '存檔': [st2, js.get('ok'), (js.get('error') or '')[:160]],
                '段實際 前 → 後': [j2.get('seg_actual'), j3.get('seg_actual')], '段標時 前 → 後': [j2.get('seg_ie_sec'), j3.get('seg_ie_sec')],
                '段理論 前 → 後': [j2.get('seg_theory'), j3.get('seg_theory')],
                '① 實際人數合計 +3': abs(f(j3.get('seg_actual')) - f(j2.get('seg_actual')) - 3) < 1e-9,
                '② 標時合計不動': abs(f(j3.get('seg_ie_sec')) - f(j2.get('seg_ie_sec'))) < 1e-9,
                '③ 理論人數合計不動': abs(f(j3.get('seg_theory')) - f(j2.get('seg_theory'))) < 1e-9,
                '本區 API 列鍵含 theory_operators': any('theory_operators' in r for r in (zz3.get(zone) or {}).get('rows') or []),
                '本區 API 欄定義': (zz3.get(zone) or {}).get('cols') or (zz3.get(zone) or {}).get('columns')}
        out['316 / 318 插列填值'] = W
        # ── 319 ①②:刪版權限 ──
        R = {}
        st, js = ce.call('POST', '/api/model/%d/ie_stages' % mid, {'stage_name': 'B22刪版甲', 'source_stage_id': sid})
        s1 = js.get('stage_id')
        R['editor 另存甲'] = [st, js.get('ok'), s1]
        st, js = ce.call('DELETE', '/api/model/%d/ie_stages/%s' % (mid, s1))
        R['① editor 刪甲'] = [st, js.get('ok'), js.get('error')]
        R['① 甲刪後還在庫'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE id=?', s1)
        st, js = ce.call('POST', '/api/model/%d/ie_stages' % mid, {'stage_name': 'B22刪版乙', 'source_stage_id': sid})
        s2 = js.get('stage_id')
        R['editor 另存乙'] = [st, js.get('ok'), s2]
        adm = Client(srv, 'admin')
        fpx = lambda: hashlib.sha256(json.dumps([q(db, 'SELECT id, stage_name, is_approved FROM model_ie_stage ORDER BY id'),
                                                 q(db, 'SELECT COUNT(*) FROM model_ie_process'), q(db, 'SELECT id FROM ie_stage ORDER BY id')], default=str).encode()).hexdigest()[:16]
        f0 = fpx()
        hs = q(db, 'SELECT header_id, id FROM ie_stage ORDER BY id LIMIT 1')
        hh, hs_ = (hs[0]['header_id'], hs[0]['id']) if hs else (one(db, 'SELECT id FROM ob_header ORDER BY id LIMIT 1'), 999999)
        for who, cl in (('manager', mgr), ('admin', adm)):
            st, js = cl.call('DELETE', '/api/model/%d/ie_stages/%s' % (mid, s2))
            R['② %s 直打 Model 路刪版' % who] = [st, js.get('error')]
            st, js = cl.call('POST', '/api/ie/stages/%d/%d/delete' % (hh, hs_))
            R['② %s 直打 header 路刪版' % who] = [st, js.get('error')]
        R['② header 路用的 (header, stage) 是庫裡真的那一組'] = bool(hs)
        R['② 兩角色直打前後庫指紋相同'] = fpx() == f0
        R['② 乙還在'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE id=?', s2)
        st, js = ce.call('DELETE', '/api/model/%d/ie_stages/%s' % (mid, s2))
        R['對照:editor 刪乙'] = [st, js.get('ok')]
        out['319'] = R
        # ── 325 ①④⑤ ──
        G = {}
        (g1, z1), (g5, z5) = free[0], free[1]
        st, js = ce.call('POST', '/api/model/%d/ie_group' % mid, {'eolr': 60, 'segment': g1, 'zone': z1, 'seqs': [1, 2], 'headcount': 4, 'stage_id': sid})
        G['① 只在 60 建群 [1,2]'] = [st, js.get('ok'), js.get('error')]
        G['① 庫裡這一區的群(eolr, seqs)'] = [list(x.values()) for x in q(db, "SELECT eolr, seqs FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=?", mid, sid, g1, z1)]
        j60, zz60 = sheet(ce, mid, 60, g1)
        j120, zz120 = sheet(ce, mid, 120, g1)
        gk = lambda z: {k: z.get(k) for k in z if 'group' in k.lower()}
        G['① API 60 本區群相關鍵'] = gk(zz60.get(z1) or {})
        G['① API 120 本區群相關鍵'] = gk(zz120.get(z1) or {})
        # ④ 兩版總流程數
        cnt = {}
        for ee in (60, 120):
            cnt[ee] = {s: sum(len(z.get('rows') or []) for z in (sheet(ce, mid, ee, s)[0].get('zones') or [])) for s in SEGS4}
        G['④ 各段道數(60 / 120)'] = cnt
        G['④ 兩版相同'] = cnt[60] == cnt[120]
        # ⑤ 兩版各建一群,在群前插一道,兩版的群都位移、成員身分不變
        st, ja = ce.call('POST', '/api/model/%d/ie_group' % mid, {'eolr': 60, 'segment': g5, 'zone': z5, 'seqs': [3, 4], 'headcount': 5, 'stage_id': sid})
        st2, jb = ce.call('POST', '/api/model/%d/ie_group' % mid, {'eolr': 120, 'segment': g5, 'zone': z5, 'seqs': [4, 5], 'headcount': 6, 'stage_id': sid})
        nm = lambda: {x['seq']: x['id'] for x in q(db, "SELECT seq, id FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=?", mid, sid, g5, z5)}
        gs = lambda: {x['eolr']: json.loads(x['seqs']) for x in q(db, "SELECT eolr, seqs FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=?", mid, sid, g5, z5)}
        b_ids, b_g = nm(), gs()
        mem0 = {k: [b_ids[s] for s in v] for k, v in b_g.items()}
        st3, jc = ce.call('POST', '/api/model/%d/ie_row' % mid, {'eolr': 120, 'segment': g5, 'zone': z5, 'after_seq': 1, 'stage_id': sid})
        a_ids, a_g = nm(), gs()
        mem1 = {k: [a_ids[s] for s in v] for k, v in a_g.items()}
        G['⑤ 建群 60 [3,4] / 120 [4,5]'] = [[st, ja.get('ok')], [st2, jb.get('ok')]]
        G['⑤ 插道(第 1 道之後)'] = [st3, jc.get('ok'), jc.get('error')]
        G['⑤ 群 seqs 前 → 後'] = {str(k): [b_g.get(k), a_g.get(k)] for k in b_g}
        G['⑤ 兩版成員(row id)前後相同'] = mem0 == mem1 and len(mem0) == 2
        G['⑤ 刪掉插的那一道後群回原 seqs'] = None
        st4, jd = ce.call('DELETE', '/api/model/%d/ie_row' % mid, {'eolr': 120, 'segment': g5, 'zone': z5, 'seq': 2, 'stage_id': sid})
        G['⑤ 刪掉插的那一道後群回原 seqs'] = [st4, jd.get('ok'), gs() == b_g]
        out['325'] = G
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b22_api.json', out)
    return 0


# ══ ui(類 4)═══════════════════════════════════════════════════════════════════
JS_ZT = r"""()=>{ const o=[]; document.querySelectorAll('table.zt').forEach(t=>{
  const nm=(t.querySelector('[data-zone-name]')||{}).textContent||'';
  const h2=[...t.querySelectorAll('thead tr.hdr2 th')].map(th=>th.textContent.trim());
  const zh=(t.querySelector('tr.zone-h')||{}).innerText||'';
  const rows=t.querySelectorAll('tbody tr[data-seq]').length;
  o.push({name:nm.trim(), hdr2:h2, hdr2_nonempty:h2.filter(x=>x), zone_h:zh.replace(/\s+/g,' ').trim().slice(0,160), rows:rows,
          txt:(t.innerText||'').replace(/\s+/g,' ').slice(0,300)}); });
  return o; }"""

JS_SEQ = r"""(z)=>[...document.querySelectorAll('tr[data-zone][data-seq]')].filter(tr=>tr.getAttribute('data-zone')===z && !tr.getAttribute('data-newrow')).map(tr=>parseInt(tr.getAttribute('data-seq'),10))"""

JS_DLG = r"""()=>{ const d=document.getElementById('atlas-dlg'); if(!d) return {there:false};
  const vis=!!(d.offsetParent!==null || (d.getClientRects&&d.getClientRects().length));
  return {there:true, vis:vis, title:(document.getElementById('atlas-dlg-title')||{}).textContent||'', msg:(document.getElementById('atlas-dlg-msg')||{}).textContent||''}; }"""


def seg_ui():
    P13.seg_banner(1, 1, 'ui')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6062, 'b22ui')
    try:
        db, mgr, ce, mid, sid, tried, free, zs = setup(srv, 3)
        e = P21.meolr(db, mid)
        out['樣本'] = {'model': mid, 'eolr': e, 'active_stage_id': sid, '試過的': tried, '針車沒有群的分區數': len(free)}
        (ga, za), (gb, zb), (gc, zc) = free[0], free[1], free[2]
        # 322 / 320 合併:在 zb 建群(本頁 EOLR)[2,3];325 ②:在 zc 只在 120 建不相鄰群 [1,3]
        st, jg = ce.call('POST', '/api/model/%d/ie_group' % mid, {'eolr': e, 'segment': gb, 'zone': zb, 'seqs': [2, 3], 'headcount': 9, 'stage_id': sid})
        st2, jg2 = ce.call('POST', '/api/model/%d/ie_group' % mid, {'eolr': 120, 'segment': gc, 'zone': zc, 'seqs': [1, 3], 'headcount': 7, 'stage_id': sid})
        out['建群'] = {'zb [2,3]': [st, jg.get('ok'), jg.get('error')], 'zc 120 [1,3]': [st2, jg2.get('ok'), jg2.get('error')]}
        # 合併群成員的實際人數先填值(才比得出「恢復原值」)
        jj, zz = sheet(ce, mid, e, gb)
        rws = {r['seq']: r for r in (zz.get(zb) or {}).get('rows') or []}
        body = [{'eolr': e, 'segment': gb, 'zone': zb, 'seq': s, 'actual_operators': v, 'base_row_version': rws[s].get('row_version')} for s, v in ((1, 1.5), (2, 2.5), (3, 3.5), (4, 4.5)) if s in rws]
        st, js = ce.call('POST', '/api/model/%d/ie_rows' % mid, {'eolr': e, 'segment': gb, 'rows': body, 'stage_id': sid})
        out['zb 先填實際人數'] = [st, js.get('ok'), (js.get('error') or '')[:120]]

        def act_by_id():
            return {x['id']: x['a'] for x in q(db, "SELECT p.id, (SELECT a.actual_operators FROM model_ie_row_actual a WHERE a.row_id=p.id AND a.eolr=?) a "
                                                   "FROM model_ie_process p WHERE p.model_id=? AND p.stage_id=? AND p.segment=? AND p.zone=?", e, mid, sid, gb, zb)}

        def ids_by_seq(g, z):
            return {x['seq']: x['id'] for x in q(db, "SELECT seq, id FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=?", mid, sid, g, z)}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            native = []
            pg.on('dialog', lambda d: (native.append(d.message[:120]), d.dismiss()))

            def goto(seg, ee=None, stage=None):
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=%s%s' % (mid, ee or e, seg, ('&stage_id=%d' % stage) if stage else ''))
                pg.wait_for_load_state('networkidle')
                pg.wait_for_timeout(1500)
            # ── 316 ①②⑨ / 318 ④ ──
            T = {}
            for seg in SEGS4:
                goto(seg)
                T[seg] = pg.evaluate(JS_ZT)
            out['316 / 318 各段分區表(中文)'] = {s: [{k: z[k] for k in ('name', 'hdr2_nonempty', 'zone_h', 'rows')} for z in T[s] if z['name'] in ('其它直工', '品包')] for s in T}
            cz = [z['name'] for z in T['cutting']]
            out['316 ① 裁斷分區順序'] = cz
            pb = [z for z in T['cutting'] if z['name'] == '品包']
            out['316 ⑨ 品包分區整段文字'] = pb[0]['txt'] if pb else None
            # ── 316 ③④⑤:品包常駐空白新增列打字、按儲存、重載 ──
            PB = {}
            jb0, zb0 = sheet(ce, mid, e, 'cutting')
            NR = 'tr[data-zone="品包"][data-newrow="1"]'
            goto('cutting')
            PB['存前 品包常駐新增列數'] = pg.locator(NR).count()
            PB['存前 新增列的序號格'] = pg.evaluate("(s)=>{const t=document.querySelector(s+' td.frz-1'); return t?t.childNodes[0].nodeValue:null;}", NR)
            PB['存前 新增列可填欄(class)'] = pg.evaluate("(s)=>[...document.querySelectorAll(s+' input')].filter(i=>!i.disabled&&!i.readOnly).map(i=>i.className)", NR)
            try:
                pg.fill(NR + ' input.pn', 'B22品包一')
                pg.fill(NR + ' input.ac', '2')
                pg.wait_for_timeout(500)
                PB['填第一列後 品包常駐新增列數'] = pg.locator(NR).count()
                pg.fill(NR + ' input.pn', 'B22品包二')
                pg.wait_for_timeout(300)
                pg.click('#btn-save')
                pg.wait_for_timeout(2500)
                PB['儲存後訊息列'] = pg.evaluate("()=>(document.getElementById('msg')||{}).textContent||''")[:200]
            except Exception as ex:
                PB['打字 / 儲存 例外'] = str(ex)[:300]
            goto('cutting')
            jb1, zb1 = sheet(ce, mid, e, 'cutting')
            PB['存後 API 品包列(seq, 流程, 實際)'] = [[r['seq'], r.get('process_name'), r.get('actual_operators')] for r in (zb1.get('品包') or {}).get('rows') or []]
            PB['存後 庫品包列(eolr, seq, 流程)'] = [list(x.values()) for x in q(db, "SELECT eolr, seq, process_name FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' AND zone='品包' ORDER BY seq, eolr", mid, sid)]
            PB['④ 段實際 前 → 後'] = [jb0.get('seg_actual'), jb1.get('seg_actual')]
            PB['④ 段標時 前 → 後'] = [jb0.get('seg_ie_sec'), jb1.get('seg_ie_sec')]
            PB['④ 段理論 前 → 後'] = [jb0.get('seg_theory'), jb1.get('seg_theory')]
            PB['⑤ 畫面:品包分區未填標示'] = pg.evaluate("()=>{const t=[...document.querySelectorAll('table.zt')].find(t=>((t.querySelector('[data-zone-name]')||{}).textContent||'').trim()==='品包'); if(!t) return null; const m=t.querySelector('[data-zone-miss]'); return m?m.textContent:null;}")
            PB['⑤ 畫面:段合計旁未填標示'] = pg.evaluate("()=>[...document.querySelectorAll('*')].filter(e=>e.children.length===0 && /列未填實際人數/.test(e.textContent||'')).map(e=>e.textContent.trim()).slice(0,6)")
            PB['⑤ 畫面:品包第 2 列實際人數格的值'] = pg.evaluate("()=>{const i=document.querySelector('tr[data-zone=\"品包\"][data-seq=\"2\"]:not([data-newrow]) input.ac'); return i?[i.value, i.placeholder]:null;}")
            PB['⑨ 存後 品包分區整段文字'] = [z['txt'] for z in pg.evaluate(JS_ZT) if z['name'] == '品包']
            out['316 ③④⑤ 品包打字儲存'] = PB
            # ⑥ 越文
            pg.evaluate("()=>localStorage.setItem('ie_lang', 'vi')")
            goto('cutting')
            V = pg.evaluate(JS_ZT)
            out['316 ⑥ 越文:裁斷各分區名'] = [z['name'] for z in V]
            out['316 ⑥ 越文:品包 / 其它直工 第二層欄名'] = {z['name']: z['hdr2_nonempty'] for z in V if z['name'] in ('品包', '其它直工') or 'Khác' in z['name']}
            out['316 ⑥ 越文:最後一個分區'] = {k: V[-1][k] for k in ('name', 'hdr2_nonempty', 'zone_h')} if V else None
            pg.evaluate("()=>localStorage.setItem('ie_lang', 'zh')")
            # ── 320 / 324:沒合併的 za 按 × ──
            D = {}
            goto(ga)
            s0 = pg.evaluate(JS_SEQ, za)
            n_db0 = len(ids_by_seq(ga, za))
            native.clear()
            pg.click('tr[data-zone="%s"][data-seq="1"] button[onclick^="deleteRowAt"]' % za)
            pg.wait_for_timeout(1200)
            dlg = pg.evaluate(JS_DLG)
            pg.wait_for_timeout(1500)
            s1 = pg.evaluate(JS_SEQ, za)
            D['沒合併'] = {'畫面列數 前 → 後': [len(s0), len(s1)], '庫列數 前 → 後': [n_db0, len(ids_by_seq(ga, za))],
                          '頁內對話框': dlg, '原生對話框': list(native), '訊息列': pg.evaluate("()=>(document.getElementById('msg')||{}).textContent||''")}
            # ── 320 / 322 / 324:合併群 zb 內按 ×(刪 seq 2)──
            ids0, act0 = ids_by_seq(gb, zb), act_by_id()
            g0 = q(db, "SELECT id, eolr, seqs FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=?", mid, sid, gb, zb)
            gids = [x['id'] for x in g0]
            hc0 = q(db, 'SELECT group_id, eolr, headcount FROM model_ie_group_headcount WHERE group_id IN (%s)' % ','.join(str(x) for x in gids)) if gids else []
            allg0 = q(db, 'SELECT id, seqs FROM model_ie_process_group ORDER BY id')
            hcall0 = q(db, 'SELECT group_id, eolr, headcount FROM model_ie_group_headcount ORDER BY id')
            hdr_g0 = [one(db, 'SELECT COUNT(*) FROM ie_process_group'), one(db, 'SELECT COUNT(*) FROM ie_group_headcount')]
            goto(gb)
            v0 = pg.evaluate(JS_SEQ, zb)
            native.clear()
            pg.click('tr[data-zone="%s"][data-seq="2"] button[onclick^="deleteRowAt"]' % zb)
            pg.wait_for_timeout(1200)
            dlg2 = pg.evaluate(JS_DLG)
            pg.wait_for_timeout(1500)
            v1 = pg.evaluate(JS_SEQ, zb)
            ids1, act1 = ids_by_seq(gb, zb), act_by_id()
            g1 = q(db, "SELECT id FROM model_ie_process_group WHERE id IN (%s)" % ','.join(str(x) for x in gids)) if gids else []
            hc1 = q(db, 'SELECT group_id FROM model_ie_group_headcount WHERE group_id IN (%s)' % ','.join(str(x) for x in gids)) if gids else []
            allg1 = q(db, 'SELECT id, seqs FROM model_ie_process_group ORDER BY id')
            hcall1 = q(db, 'SELECT group_id, eolr, headcount FROM model_ie_group_headcount ORDER BY id')
            gone = ids0.get(2)
            rest = [i for s, i in ids0.items() if s != 2]
            D['合併'] = {'群(刪前)': [list(x.values()) for x in g0], 'headcount(刪前)': [list(x.values()) for x in hc0],
                        '畫面列數 前 → 後': [len(v0), len(v1)], '庫列數 前 → 後': [len(ids0), len(ids1)],
                        '頁內對話框': dlg2, '原生對話框': list(native),
                        '訊息列': pg.evaluate("()=>(document.getElementById('msg')||{}).textContent||''"),
                        '被按那一道(row id)已刪': gone not in ids1.values(),
                        '群兩表該群列數(刪後)': [len(g1), len(hc1)],
                        'header 層 ie_process_group / ie_group_headcount 列數 前 → 後': [hdr_g0, [one(db, 'SELECT COUNT(*) FROM ie_process_group'), one(db, 'SELECT COUNT(*) FROM ie_group_headcount')]],
                        '剩餘各道實際人數 前 = 後': {str(i): [act0.get(i), act1.get(i)] for i in rest},
                        '剩餘各道實際人數逐格相同': all(act0.get(i) == act1.get(i) for i in rest),
                        '其他群 seqs / headcount 有變的數': [len([x for x in allg1 if x['id'] not in gids and dict(x) not in [dict(y) for y in allg0]]),
                                                         len([x for x in hcall1 if x['group_id'] not in gids and dict(x) not in [dict(y) for y in hcall0]])],
                        '剩下只有部分成員的群(zb)': q(db, "SELECT COUNT(*) n FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=?", mid, sid, gb, zb)[0]['n']}
            out['320 / 322 / 324 刪道'] = D
            # ── 325 ② ──
            goto(gc, 120)
            o120 = pg.evaluate(JS_SEQ, zc)
            goto(gc, 60)
            o60 = pg.evaluate(JS_SEQ, zc)
            out['325 ② zc 顯示順序'] = {'120(有 [1,3] 群)': o120[:8], '60(沒有群)': o60[:8], '道數 120 / 60': [len(o120), len(o60)]}
            # ── 321:刪版本 ──
            st, js = ce.call('POST', '/api/model/%d/ie_stages' % mid, {'stage_name': 'B22刪版丙', 'source_stage_id': sid})
            s3 = js.get('stage_id')
            rows_s3 = one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', s3)
            fps = lambda: hashlib.sha256(json.dumps([q(db, 'SELECT id, stage_name FROM model_ie_stage WHERE model_id=? ORDER BY id', mid),
                                                     q(db, 'SELECT id, seq, zone, segment, standard_time FROM model_ie_process WHERE model_id=? ORDER BY id', mid)], default=str).encode()).hexdigest()[:16]
            S = {'另存丙': [st, js.get('ok'), s3], '丙在庫的列數': rows_s3}
            goto('cutting', stage=s3)
            S['刪版鈕看得見'] = pg.evaluate("()=>{const b=document.getElementById('btn-del-stage'); return !!b && b.offsetParent!==null;}")
            f0 = fps()
            native.clear()
            pg.click('#btn-del-stage')
            pg.wait_for_timeout(1200)
            S['① 按刪版:頁內對話框'] = pg.evaluate(JS_DLG)
            S['① 原生對話框'] = list(native)
            if S['① 按刪版:頁內對話框'].get('vis'):
                pg.click('#atlas-dlg-cancel')
                pg.wait_for_timeout(1500)
            S['③ 取消後 丙還在'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE id=?', s3)
            S['③ 取消後 庫指紋相同'] = fps() == f0
            pg.click('#btn-del-stage')
            pg.wait_for_timeout(1200)
            S['④ 第二次對話框可見'] = pg.evaluate(JS_DLG).get('vis')
            if S['④ 第二次對話框可見']:
                pg.click('#atlas-dlg-ok')
                pg.wait_for_timeout(2000)
            S['④ 確定後 丙還在'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage WHERE id=?', s3)
            S['④ 確定後 丙的列數'] = one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', s3)
            m = S['① 按刪版:頁內對話框'].get('msg') or ''
            S['② 框內有版本名'] = 'B22刪版丙' in m
            S['② 框內的列數'] = re.findall(r'(\d+)\s*道', m)
            S['② 框內列數 = 丙在庫的列數'] = str(rows_s3) in re.findall(r'(\d+)\s*道', m)
            S['② 框內有不可復原'] = '不可復原' in m
            out['321 刪版'] = S
            ctx.close()
            # ── 326:10-14 記的兩類(bianche admin 手填格;ds04 版本下拉)──
            P = {}
            for role in ('admin', 'manager', 'editor', 'viewer'):
                cx, pp = P13.login_pg(br, srv, role)
                pp.on('dialog', lambda d: d.dismiss())
                r = {}
                for path in ('/bianche', '/ds04'):
                    pp.goto(srv.base + path)
                    pp.wait_for_load_state('networkidle')
                    pp.wait_for_timeout(2500)
                    r[path] = pp.evaluate(r"""()=>{
                      const ok=e=>e.offsetParent!==null && !e.disabled && !e.readOnly;
                      const bz=[...document.querySelectorAll('input.bz-inp')];
                      const sv=document.getElementById('selVersion');
                      return {bz_inp:bz.length, bz_inp_可操作:bz.filter(ok).length,
                              selVersion:!!sv, selVersion_可操作:!!sv&&ok(sv)}; }""")
                P[role] = r
                cx.close()
            out['326 ① 入口節點'] = P
            br.close()
        # 326 ②③ API 與庫
        A = {}
        tabs = [r['name'] for r in q(db, "SELECT name FROM sqlite_master WHERE type='table'")]
        fpall = lambda: hashlib.sha256(json.dumps([[t, one(db, 'SELECT COUNT(*) FROM "%s"' % t)] for t in tabs]).encode()).hexdigest()[:16]
        for role in ('admin', 'editor', 'viewer', 'manager'):
            cl = Client(srv, role)
            f0 = fpall()
            st1, j1 = cl.call('POST', '/api/bianzhi/unit_manual', {})
            st2, j2 = cl.call('POST', '/api/ds04/version/set_current', {})
            A[role] = {'/api/bianzhi/unit_manual': [st1, (j1.get('error') or '')[:80]], '/api/ds04/version/set_current': [st2, (j2.get('error') or '')[:80]],
                       '各表列數指紋前後相同': fpall() == f0}
        out['326 ②③ API / 庫'] = A
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b22_ui.json', out)
    return 0


# ══ tst(類 4)═════════════════════════════════════════════════════════════════
def seg_tst():
    P13.seg_banner(1, 1, 'tst')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    root = stt['root']
    import tempfile
    tmp = tempfile.mkdtemp(prefix='b22_tst_', dir=BOX)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', TEMP=tmp, TMP=tmp)
    env.pop('ATLAS_DB', None)
    for t in ('test_confirm_delete_ui.py', 'test_group_shift.py'):
        p = os.path.join(root, t)
        r0 = {'沙盒樹有這支': os.path.isfile(p), '與 HEAD 同(去行尾)': os.path.isfile(p) and open(p, 'rb').read().replace(b'\r\n', b'\n') == open(os.path.join(ROOT, t), 'rb').read().replace(b'\r\n', b'\n'),
              '沙盒樹有 tools/redframe.py': os.path.isfile(os.path.join(root, 'tools', 'redframe.py'))}
        t0 = time.time()
        r = subprocess.run([sys.executable, t], cwd=root, env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=1500)
        o = r.stdout
        r0.update({'rc': r.returncode, '秒': round(time.time() - t0, 1), '輸出行數': len(o.splitlines()),
                   '失敗行': [l for l in o.splitlines() if re.search(r'FAIL|✗|❌|不過', l)][:15],
                   '含「不跳」的行': [l.strip()[:160] for l in o.splitlines() if '不跳' in l][:12],
                   '含「列數」或「減一」的行': [l.strip()[:160] for l in o.splitlines() if '列數' in l or '減一' in l or '-1' in l][:12],
                   '含「原值」的行': [l.strip()[:160] for l in o.splitlines() if '原值' in l][:8],
                   '含「取消」的行': [l.strip()[:160] for l in o.splitlines() if '取消' in l][:8],
                   '輸出尾': o[-1500:], 'stderr 尾': r.stderr[-800:]})
        out[t] = r0
    out['5140 收尾'] = fp5140()
    save('b22_tst.json', out)
    return 0


def seg_end():
    P13.seg_banner(1, 1, 'end')
    save('b22_end.json', {'5140 收尾': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip()})
    return 0


if __name__ == '__main__':
    sys.exit({'base': seg_base, 'api': seg_api, 'ui': seg_ui, 'tst': seg_tst, 'end': seg_end}[sys.argv[1]]())
