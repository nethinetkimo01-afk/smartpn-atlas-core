# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 6 批(第 76~90 條 / 共 225)量表 —— 紅向線(到第 250 條)沒量過這 15 條 ⇒ 照驗收方式欄逐字自寫。

15 條是 10_SPEC 第 36-10-4 ~ 38-6(C-1010 / C-1012 / C-1014 / C-907 / C-909 / C-958 / C-912 / C-913 / C-914)。
沙盒站、沙盒庫、量表複本借「查 · 已實作退回」第 13 批那一支(`acc_032_recheck_b13_probe.py`)的 Srv / Client / mk_tools / run_tool,
落檔位置全部換到本批自己的沙盒 `D:\\smartpn-station\\沙盒\\p225\\b06\\`。判準行一個字不動,只換指向沙盒的常數。
5140 真庫只讀(線上複本 / mode=ro);寫入一律在沙盒庫。帳號一律沙盒自建、密碼每趟隨機不落檔。

分段(A-4 第 5 條;每段一份落檔 `b06_<段>.json`):
  api   (沙盒站,庫 = 第 5 批 seed 段灌好 C879-STD 的那一份)36-11-2 一 / 36-12 ① / 37-3 ① / 37-4 / 37-7-2 ②③ / 38-3 ② 與 §4 ①(對照表)
  ui    (類 4 瀏覽器,經 heavy.py)37-2 畫面 / 38-5 / 38-6:C-914 那兩支(_c914_fill / _c914_s2)原樣在沙盒站重跑
  pure  36-10-4 / 36-11-2 二三四 / 36-12 ②③ / 第37部 / 37-2 原始碼 / 37-3 ②③ / 37-5 / 37-7-2 ① / 37-8-0 / 38-3 ① / §4 ② / 38-4 / 38-6 ①
用法:python tools/pending_225_b06_probe.py <api|ui|pure>
"""
import glob
import hashlib
import importlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import textwrap
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import acc_032_recheck_b13_probe as P13     # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b06')
os.makedirs(MYBOX, exist_ok=True)
P13.BOX = MYBOX
P13.TOOLS = os.path.join(MYBOX, 'tools')
P13.TOOLS_OUT = os.path.join(MYBOX, 'tools_out')
B05_STATE = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b05', 'state.json')
P13.STATE = B05_STATE                         # 沿用第 5 批 seed 段灌好的沙盒庫(同一個產品碼 HEAD)
LIVE = r'D:\smartpn-station\station.db'
HIST = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
FENG = os.path.join(DC, '3_過程', '封存', '落檔_202609')
DCT = os.path.join(DC, '3_過程', '工具')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
PY = sys.executable
q, one = P13.q, P13.one

# C-914 那兩支:只換指向沙盒的常數(判準行一個字不動)
P13.PATCH['_c914_fill.py'] = [
    ("BASE = 'http://127.0.0.1:5140'", "BASE = os.environ['B13_BASE']"),
    ("SHOT = os.path.join(DC, '3_過程', '劇本證據', 'shots_20260905_C914')", "SHOT = os.path.join(os.environ['B13_OUT'], 'c914_shots')"),
    ("OUT = os.path.join(DC, '3_過程', 'C914_逐格填_實得.json')", "OUT = os.path.join(os.environ['B13_OUT'], 'C914_out.json')"),
    ("SHOE = 'C914 畫面逐格填入'", "SHOE = os.environ['B06_SHOE']"),
    ("KEY = 'C914-FILL'", "KEY = os.environ['B06_KEY']"),
    ("def login(pg, user, pw='〔密碼不記錄 · 往來041〕'):", "def login(pg, user, pw=os.environ['B13_PW']):"),
    ("    login(pg, 's7mgr')", "    login(pg, os.environ['B06_MGR'])"),
]
P13.PATCH['_c914_s2.py'] = [
    ("BASE = 'http://127.0.0.1:5140'", "BASE = os.environ['B13_BASE']"),
    ("BODY = os.path.join(DC, '3_過程', '_c879_body.json')", "BODY = os.path.join(os.environ['B13_OUT'], '_c879_body.json')"),
    ("SHOT = os.path.join(DC, '3_過程', '劇本證據', 'shots_20260905_C914')", "SHOT = os.path.join(os.environ['B13_OUT'], 'c914_shots')"),
    ("OUT = os.path.join(DC, '3_過程', 'C914_逐格填_實得.json')", "OUT = os.path.join(os.environ['B13_OUT'], 'C914_out.json')"),
    ("MODEL_ID = 5\n", "MODEL_ID = int(os.environ['B06_MID'])\n"),
    ("def login(pg, user, pw='〔密碼不記錄 · 往來041〕'):", "def login(pg, user, pw=os.environ['B13_PW']):"),
]
P13.PATCH['_c958_specscan.py'] = [
    ("ROOT = 'D:/smartpn-datacenter/DC/1_規格'", "ROOT = os.environ['B06_SPECROOT']"),
    ("OUT = 'D:/smartpn-datacenter/DC/3_過程/C958_規格掃描_實得.json'", "OUT = os.environ['B06_OUT958']"),
]
P13.PATCH['_c912_muti.py'] = [
    ("BODY = os.path.join(ROOT, 'DC', '3_過程', '_c879_body.json')", "BODY = os.path.join(os.environ['B13_OUT'], '_c879_body.json')"),
    ("OUT = os.path.join(ROOT, 'DC', '3_過程', 'C912_母體_十三種_實得.json')", "OUT = os.path.join(os.environ['B13_OUT'], 'C912_out.json')"),
]
P13.PATCH['_c913_duizhao.py'] = [
    ("XLSX_OUT = os.path.join(DC, '5_產出', 'exports', 'C913_實際案例對照表.xlsx')", "XLSX_OUT = os.path.join(os.environ['B13_OUT'], 'C913_out.xlsx')"),
    ("JSON_OUT = os.path.join(DC, '3_過程', 'C913_對照表_實得.json')", "JSON_OUT = os.path.join(os.environ['B13_OUT'], 'C913_out.json')"),
    ("EXCEL_NONE_OUT = os.path.join(DC, '3_過程', 'C962_系統有而Excel沒有_清單.json')", "EXCEL_NONE_OUT = os.path.join(os.environ['B13_OUT'], 'C962_out.json')"),
]
# 第 5 批之外本批用不到的不改;_c901_screen / _c1014 / cell_compare / c1016_yangben 沿用 P13 原有 PATCH


def save(name, obj):
    p = os.path.join(MYBOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def jl(p):
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace').read()


def sha_file(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def rmtree_rw(p):
    """沙盒複本刪除:唯讀屬性先拿掉再刪(只用在本批自己建的複本)。"""
    import stat

    def onexc(fn, path, exc):
        os.chmod(path, stat.S_IWRITE)
        fn(path)
    for dp, dns, fns in os.walk(p):
        for n in dns + fns:
            try:
                os.chmod(os.path.join(dp, n), stat.S_IWRITE)
            except OSError:
                pass
    shutil.rmtree(p, onexc=onexc)


def tree_sha(root):
    h = hashlib.sha256()
    n = 0
    for dp, dns, fns in os.walk(root):
        dns.sort()
        for fn in sorted(fns):
            p = os.path.join(dp, fn)
            h.update(os.path.relpath(p, root).encode('utf-8'))
            h.update(io.open(p, 'rb').read())
            n += 1
    return h.hexdigest()[:16], n


def mp_derived_sub(db, mid, eolr, sid, root):
    """產品碼 get_model_mp_derived 原樣跑(子行程 import,庫 = 給定的沙盒複本)。"""
    code = ('import os,sys,json;sys.path.insert(0,%r);os.environ["ATLAS_DB"]=%r;'
            'import database as d;print("@@"+json.dumps(d.get_model_mp_derived(%d,%d,stage_id=%d),default=str))'
            % (os.path.join(root, 'flask_backend'), db, mid, eolr, sid))
    env = dict(os.environ, ATLAS_DB=db, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    r = subprocess.run([PY, '-c', code], capture_output=True, encoding='utf-8', errors='replace', env=env,
                       cwd=os.path.join(root, 'flask_backend'))
    line = [x for x in r.stdout.split('\n') if x.startswith('@@')]
    if not line:
        raise SystemExit('get_model_mp_derived 跑不出來:%s' % (r.stderr[-800:]))
    return json.loads(line[-1][2:])


def prod_eval(root, expr_code):
    code = ('import os,sys,json;sys.path.insert(0,%r);import database as d;print("@@"+json.dumps(%s,default=str))'
            % (os.path.join(root, 'flask_backend'), expr_code))
    env = dict(os.environ, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    r = subprocess.run([PY, '-c', code], capture_output=True, encoding='utf-8', errors='replace', env=env,
                       cwd=os.path.join(root, 'flask_backend'))
    line = [x for x in r.stdout.split('\n') if x.startswith('@@')]
    if not line:
        raise SystemExit('產品碼跑不出來:%s' % (r.stderr[-800:]))
    return json.loads(line[-1][2:])


# ══ 段 api ══════════════════════════════════════════════════════════════════
def seg_api():
    print('第 1 段 / 共 3 段:api', flush=True)
    stt = P13.state()
    root = stt['root']
    out = {'5140 sha 開場': P13.live_sha(), 'state': stt}
    out['mk_tools'] = P13.mk_tools()
    srv = P13.Srv(root, 5961, 'api', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['std']
        # Excel 母體(cell_compare --body 在沙盒重跑)
        b = os.path.join(P13.TOOLS_OUT, '_c879_body.json')
        if os.path.exists(b):
            os.remove(b)
        out['cell_compare --body'] = P13.run_tool(srv, 'cell_compare.py', ['--body'])
        body = jl(b)
        # ── 36-11-2 一:合併群內各道那一格仍在逐格尺母體裡 ──
        grp = q(db, 'SELECT id, model_id, stage_id, segment, zone, seqs FROM model_ie_process_group WHERE model_id=?', mid)
        zrows = {}
        for z in (body or {}).get('zones', []):
            zrows[(z['seg'], z['zone'])] = (z, [int(r['seq']) for r in z['rows']])
        inpop = []
        for g in grp:
            z, seqs = zrows.get((g['segment'], g['zone']), (None, []))
            gs = [int(x) for x in json.loads(g['seqs'])]
            inpop.append({'群': g['id'], 'seg/zone': '%s/%s' % (g['segment'], g['zone']), 'seqs': gs,
                          '母體裡有的 seq': [s for s in gs if s in seqs],
                          '母體那一分區欄數': len(z['cols']) if z else 0})
        # 沙盒 C879-STD 沒有群時,改看 5140 唯讀複本上 C879-STD 群 41 的那一組 (cutting, 裁斷機, [1, 2])
        z, seqs = zrows.get(('cutting', '裁斷機'), (None, []))
        out['36-11-2 一'] = {'沙盒 C879-STD 群數': len(grp), '逐群': inpop,
                            'Excel 母體 cutting/裁斷機 有的 seq': seqs,
                            'seq 1、2(群 41 那一組,C1013 落檔記的)在母體裡': [s for s in (1, 2) if s in seqs],
                            'cutting/裁斷機 欄數': len(z['cols']) if z else 0,
                            'Excel 母體總格數': sum(len(zz['rows']) * len(zz['cols']) for zz in (body or {}).get('zones', []))}
        # ── 36-12 ①:子節 36-12-2 那條等式兩側(乙 = 分區小計 zone_actual;丙 = Σ未入群 ac_eff + Σpost + Σ群 headcount)──
        sys.path.insert(0, P13.TOOLS)
        os.environ.update(P13.tool_env(srv))
        for m in ('_c1014_qunceng_heji', 'cell_compare', 'c1016_yangben'):
            sys.modules.pop(m, None)
        M = importlib.import_module('_c1014_qunceng_heji')
        ts, gids = M.mudi()
        mgr = P13.Client(srv, 'manager')
        seen = []
        for t in ts[:60]:
            g = q(db, 'SELECT eolr FROM model_ie_process_group WHERE id=?', t['群'][0])[0]
            e = g['eolr'] or 120
            st, d = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s&stage_id=%d' % (t['model_id'], e, t['segment'], t['stage_id']))
            zz = [x for x in (d.get('zones') or []) if x.get('zone') == t['zone']]
            if st != 200 or not zz:
                continue
            try:
                r0 = M.recompute(zz[0])
            except M.Bad as ex:
                seen.append({'tag': M.tag_of(t), 'Bad': str(ex)[:80]})
                continue
            seen.append({'tag': M.tag_of(t), 'model_id': t['model_id'], 'seg/zone': '%s/%s' % (t['segment'], t['zone']), 'eolr': e,
                         '左 分區小計(乙 zone_actual)': r0['乙 後端 zone_actual'],
                         '右 Σ未入群 ac_eff': r0['Σ未入群 ac_eff'], '右 Σpost _act': r0['Σpost _act'], '右 Σ群 headcount': r0['Σheadcount'],
                         '右 合計(丙)': r0['丙 量表重算'], '群內各道也加(反面)': r0['★重複計(群內各道也加)'],
                         '左右相等': abs(r0['乙 後端 zone_actual'] - r0['丙 量表重算']) <= 1e-9 * max(1.0, abs(r0['丙 量表重算']))})
            if len([x for x in seen if 'Bad' not in x]) >= 12:
                break
        okk = [x for x in seen if 'Bad' not in x]
        out['36-12 ①'] = {'全庫群數': len(gids), '顆數': len(ts), '看過': len(seen), '算得出來': len(okk),
                         '左右相等': sum(1 for x in okk if x['左右相等']),
                         '群內也加之後仍相等(反面,應為 0 除非群內 Σ=0)': sum(1 for x in okk if abs(x['左 分區小計(乙 zone_actual)'] - x['群內各道也加(反面)']) <= 1e-9),
                         '逐顆': seen}
        # ── 37-3 ①:五個製程機械枚舉(產品碼 process_eolr_zones 原樣跑)──
        five = prod_eval(root, 'sorted(list(x) for x in d.process_eolr_zones())')
        out['37-3 ①'] = {'process_eolr_zones() 現數': len(five), '名單': five,
                         '原始碼是機械枚舉(讀 EXCEL_ZONE_COLS 裡帶 row_eolr 的分區)':
                             "if 'row_eolr' in _XLS.excel_cols(seg, z)" in rd(os.path.join(root, 'flask_backend', 'database.py'))}
        # ── 37-4 / 37-7-2 ②③:改之前(段合計直接加)/ 改之後(total_mp 換算後)/ 差額 ──
        res = {}
        for e in (60, 120):
            d = mp_derived_sub(db, mid, e, sid, root)
            segsum = sum(v for v in d['theory'].values() if v is not None)
            res[e] = {'逐段(理論)': d['theory'], '段合計(直接加)': round(segsum, 6), 'total_mp(37-4 換算後)': d['total_mp'],
                      '差額 = 段合計 − total_mp': round(segsum - d['total_mp'], 6) if d['total_mp'] is not None else None,
                      'total_mp_unmeasurable 筆數': len(d['total_mp_unmeasurable'] or [])}
        out['37-4 現在(沙盒 C879-STD)'] = res
        # 37-7-2 ③ 反面:段層真的動一格(沙盒複本上 cutting 第一道 normal_time +1)⇒ 段合計必須離開 14.135000
        mut = os.path.join(srv.tmp, 'mut_seg.db')
        s0 = sqlite3.connect('file:%s?mode=ro' % db.replace('\\', '/'), uri=True)
        d0 = sqlite3.connect(mut)
        s0.backup(d0)
        d0.close()
        s0.close()
        c = sqlite3.connect(mut)
        r1 = c.execute("SELECT id, normal_time FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' "
                       "AND normal_time IS NOT NULL ORDER BY zone, seq LIMIT 1", (mid, sid)).fetchone()
        c.execute('UPDATE model_ie_process SET normal_time=? WHERE id=?', (float(r1[1]) + 1.0, r1[0]))
        c.commit()
        c.close()
        dm = mp_derived_sub(mut, mid, 60, sid, root)
        segm = round(sum(v for v in dm['theory'].values() if v is not None), 6)
        out['37-7-2 ③'] = {'動的那一格': {'row_id': r1[0], 'normal_time 前': r1[1], '後': float(r1[1]) + 1.0},
                           '動之前 段合計 EOLR60': res[60]['段合計(直接加)'], '動之後 段合計 EOLR60': segm,
                           '14.135000 那一格(段合計 == 14.135)動之前': abs(res[60]['段合計(直接加)'] - 14.135) <= 1e-6,
                           '14.135000 那一格動之後(應翻紅 = False)': abs(segm - 14.135) <= 1e-6}
        # ── 38-3 ② / §4 ①:對照表在沙盒重跑(_c913_duizhao,量有合併群那一顆 = 沙盒 C879-STD)──
        out['_c913_duizhao'] = P13.run_tool(srv, '_c913_duizhao.py', [])
        c913 = jl(os.path.join(P13.TOOLS_OUT, 'C913_out.json'))
        if c913:
            out['C913 摘要'] = {k: c913.get(k) for k in ('n_rows', 'tally', 'n_kind', 'cover', 'absent', 'total_mp_system')}
        out['_c912_muti'] = P13.run_tool(srv, '_c912_muti.py', [])
        out['C912 摘要'] = jl(os.path.join(P13.TOOLS_OUT, 'C912_out.json'))
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b06_api.json', out)
    return 0


# ══ 段 ui(類 4 瀏覽器)══════════════════════════════════════════════════════
S2_ROWS = [('cutting', '裁斷機', '1'), ('stitching', '針車主流', '1'), ('assembly', '成型主流', '1'),
           ('assembly', '成型UV', '1'), ('stf', '打粗', '1'), ('stf', '水洗', '1'), ('stf', '照射', '1'), ('stf', '貼底', '1')]


def seg_ui():
    print('第 2 段 / 共 3 段:ui', flush=True)
    stt = P13.state()
    root = stt['root']
    out = {'5140 sha 開場': P13.live_sha()}
    P13.mk_tools()
    for f in ('C914_out.json',):
        p = os.path.join(P13.TOOLS_OUT, f)
        if os.path.exists(p):
            os.remove(p)
    srv = P13.Srv(root, 5962, 'ui', src=LIVE)          # 5140 唯讀線上複本;新 Model 從空白建
    try:
        if not os.path.exists(os.path.join(P13.TOOLS_OUT, '_c879_body.json')):
            P13.run_tool(srv, 'cell_compare.py', ['--body'])
        key = 'P225B06-FILL-%s' % time.strftime('%H%M%S')
        extra = {'B06_KEY': key, 'B06_SHOE': 'P225B06 畫面逐格填入', 'B06_MGR': P13.USERS['manager'][0]}
        out['新 Model 鍵'] = key
        out['建之前庫裡同鍵'] = one(srv.db, 'SELECT COUNT(*) FROM model WHERE model_key=?', key)
        out['s1'] = P13.run_tool(srv, '_c914_fill.py', ['s1'], extra=extra, timeout=600)
        c914 = jl(os.path.join(P13.TOOLS_OUT, 'C914_out.json')) or {}
        mid = (c914.get('s1') or {}).get('model_id')
        out['s1 model_id'] = mid
        if mid:
            out['建之後 process 列數(s2 之前,從空白開始)'] = one(srv.db, 'SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', mid)
            extra['B06_MID'] = str(mid)
            out['s2'] = []
            for seg, zone, seq in S2_ROWS:
                r = P13.run_tool(srv, '_c914_s2.py', [seg, zone, seq], extra=extra, timeout=900)
                out['s2'].append({'seg': seg, 'zone': zone, 'seq': seq, 'rc': r['rc'], 'sec': r['sec'], 'tail': r['tail'][-1500:]})
                print('s2 %s/%s/%s rc %s %ss' % (seg, zone, seq, r['rc'], r['sec']), flush=True)
            # 37-2:Model 層 EOLR 那一顆(編輯頁)真畫面讀選項
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                br = p.chromium.launch(headless=True)
                try:
                    pg = br.new_context(viewport={'width': 1600, 'height': 1100}).new_page()
                    pg.goto(srv.base + '/login', wait_until='domcontentloaded', timeout=20000)
                    pg.locator('#username').click()
                    pg.keyboard.type('s7ed', delay=10)
                    pg.locator('#password').click()
                    pg.keyboard.type(P13.PW, delay=5)
                    pg.locator('#btnLogin').click()
                    pg.wait_for_timeout(1500)
                    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid, wait_until='domcontentloaded', timeout=20000)
                    pg.wait_for_timeout(3000)
                    out['37-2 編輯頁 Model 層 EOLR 那一顆'] = pg.evaluate(
                        "() => [...document.querySelectorAll('[id^=\"eolr-\"]')].map(e => ({id: e.id, tag: e.tagName, text: (e.textContent||'').trim()}))")
                    out['37-2 編輯頁網址'] = pg.url
                finally:
                    br.close()
        out['C914 落檔'] = jl(os.path.join(P13.TOOLS_OUT, 'C914_out.json'))
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b06_ui.json', out)
    return 0


# ══ 段 pure ═════════════════════════════════════════════════════════════════
def seg_pure():
    print('第 3 段 / 共 3 段:pure', flush=True)
    out = {}
    spec = rd(SPEC)
    sl = spec.split('\n')
    stt = P13.state()
    P13.mk_tools()

    # ── 36-10-4 ① ──
    gl = subprocess.run(['git', 'log', '--all', '--format=%h|%ad|%s', '--date=short'], cwd=ROOT, capture_output=True,
                        encoding='utf-8', errors='replace').stdout.split('\n')
    out['36-10-4 ①'] = {'全分支 commit 數': len([x for x in gl if x]),
                        '訊息帶 C-1010 的 commit': [x[:60] for x in gl if re.search(r'C-1010\b', x)],
                        '2026-09-07 當天的 commit': [x[:40] for x in gl if '|2026-09-07|' in x],
                        '32-7 母體那一句(只涵蓋 Excel 那四頁籤上有的欄)在第幾行': [i + 1 for i, x in enumerate(sl) if '母體【只涵蓋 Excel 那四頁籤上有的欄】' in x],
                        '36-8 母體那一句在第幾行': [i + 1 for i, x in enumerate(sl) if x.startswith('★母體只涵蓋 Excel 四頁籤上有的欄(★同 32-7)')],
                        '45-3 標題在第幾行': [i + 1 for i, x in enumerate(sl) if x.startswith('### 45-3 ')],
                        '32-7 / 36-8 標題': [i + 1 for i, x in enumerate(sl) if x.startswith('## 32-7 ') or x.startswith('## 36-8 ')]}
    # ── 36-10-4 ②③、36-11-2 二:_c901_screen.compare() 純函式餵假 DOM(沙盒複本,判準行 0 位元)──
    os.environ.update({'B13_BASE': 'http://127.0.0.1:1', 'B13_PW': 'x', 'B13_DB': stt['seed_db'],
                       'B13_OUT': P13.TOOLS_OUT, 'B13_C969': P13.C969_NOW})
    if P13.TOOLS not in sys.path:
        sys.path.insert(0, P13.TOOLS)
    for m in ('_c901_screen', 'c1016_yangben', 'cell_compare'):
        sys.modules.pop(m, None)
    S = importlib.import_module('_c901_screen')
    S.c995_shan_diao_de = lambda: set()        # 假母體沒有那 6 格(只測條二 / 條三)
    SRC, DER, PP = S.class_maps()
    PG = {}
    ca = S.candidates('actual_operators', SRC, DER, PP, PG)
    ct = S.candidates('theory_operators', SRC, DER, PP, PG)
    body = {'zones': [{'seg': 'cutting', 'zone': 'Z', 'rows': [{'seq': 1, 'cells': {'actual_operators': None, 'theory_operators': 5.0}}],
                       'cols': [{'key': 'actual_operators', 'name': '實際人數', 'nature': '手填', 'formula': None},
                                {'key': 'theory_operators', 'name': '理論人數', 'nature': '公式', 'formula': '=x'}]}]}

    def dom(auto_val, act_cls=None):
        cells = {ct[0]: {'value': '5', 'full': '5', 'auto': None}}
        if auto_val is not None:
            cells[act_cls or ca[1]] = {'value': auto_val, 'full': None, 'auto': '1'}
        return {('Z', '1'): {'seqtext': '1', 'cells': cells}}
    r_ok = S.compare(body, dom('5'), {}, SRC, DER, PP, PG)
    r_bad = S.compare(body, dom('7'), {}, SRC, DER, PP, PG)
    v_ok = S.verdict({'甲': r_ok, '乙': r_ok}, r_ok['N'], [])
    v_bad = S.verdict({'甲': r_bad, '乙': r_bad}, r_bad['N'], [])
    b05ui = jl(os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b05', 'tools_out', 'C901_out.json')) or {}
    out['36-10-4 ②'] = {'compare() 回傳帶盲區那一格': '條三盲區格數' in r_ok,
                        '第 5 批 ui 段(2026-10-27,同 HEAD)C901_out 逐頁盲區格數': [
                            {'甲': p.get('甲', {}).get('條三盲區格數'), '乙': p.get('乙', {}).get('條三盲區格數'),
                             '甲 量不到格數': p.get('甲', {}).get('條三盲區量不到格數')} for p in b05ui.get('pages', [])]}
    out['36-10-4 ③'] = {'候選 class 實際人數 / 理論人數': [ca, ct],
                        '基線 auto=5(= 理論 5)': {k: r_ok[k] for k in ('N', 'S', 'D', '量不到', '條二排除格數', '條三盲區格數')},
                        '基線 verdict': v_ok,
                        '造錯 auto=7(≠ 理論 5)': {k: r_bad[k] for k in ('N', 'S', 'D', '量不到', '條二排除格數', '條三盲區格數')},
                        '造錯 verdict(翻紅應為 False)': v_bad,
                        'verdict() 原始碼用到盲區': '盲區' in textwrap.dedent(rd(os.path.join(P13.TOOLS, '_c901_screen.py')).split('def verdict(')[1].split('\ndef ')[0])}
    # 36-11-2 二:畫面只有群首 ghc 那一格、命中 0 ⇒ 記量不到,不改比 ghc
    body2 = {'zones': [{'seg': 'cutting', 'zone': 'Z', 'rows': [{'seq': 1, 'cells': {'actual_operators': 3.0}}],
                        'cols': [{'key': 'actual_operators', 'name': '實際人數', 'nature': '手填', 'formula': None}]}]}
    dom2 = {('Z', '1'): {'seqtext': '1', 'cells': {'ghc': {'value': '3', 'full': None, 'auto': None},
                                                    'data-ghc': {'value': '3', 'full': None, 'auto': None}}}}
    r2 = S.compare(body2, dom2, {}, SRC, DER, PP, PG)
    csrc = rd(os.path.join(P13.TOOLS, '_c901_screen.py'))
    cand_src = csrc.split('def candidates(')[1].split('\ndef ')[0]
    cmp_src = csrc.split('def compare(')[1].split('\ndef ')[0]
    out['36-11-2 二'] = {'只有 ghc 那一格時': {k: r2[k] for k in ('N', 'S', 'D', '量不到')}, 'unseen': r2['unseen'],
                        'candidates() 原始碼含 ghc': 'ghc' in cand_src, 'compare() 原始碼含 ghc / group': ['ghc' in cmp_src, 'group' in cmp_src]}
    # 36-11-2 三:兩支量表各用哪一顆樣本
    yb = rd(os.path.join(DCT, 'c1016_yangben.py'))
    out['36-11-2 三'] = {'_c901_screen 預設樣本': re.findall(r'MODEL_KEY = .*', csrc)[:1],
                        '_c913_duizhao 樣本': re.findall(r'CC\.MODEL_KEY, CC\.STAGE_NAME = .*', rd(os.path.join(DCT, '_c913_duizhao.py'))),
                        'SAMPLE_NOMERGE': re.findall(r"SAMPLE_NOMERGE = .*", yb), 'SAMPLE_MERGED': re.findall(r"SAMPLE_MERGED = .*", yb)}
    c1013 = jl(os.path.join(HIST, 'C1013_新樣本_實得.json')) or {}
    out['36-11-2 四'] = {'C1013 落檔 N3(條三落地那一刻 C879-STD 上的群)': [x for x in c1013.get('判準', []) if x.get('號') == 'N3'],
                        '5140 唯讀現庫 C879-STD 顆數': sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True).execute(
                            "SELECT COUNT(*) FROM model WHERE model_key='C879-STD'").fetchone()[0]}
    # ── 36-12 ②③ ──
    i0 = next(i for i, x in enumerate(sl) if x.startswith('## 36-12 '))
    i1 = next(i for i, x in enumerate(sl) if x.startswith('## 36-13 '))
    blk = sl[i0:i1]
    subs, cur = {}, None
    for x in blk:
        m = re.match(r'^### (36-12-\d+)', x)
        if m:
            cur = m.group(1)
            subs[cur] = 0
        elif cur and '【驗收】' in x:
            subs[cur] += 1
    bige = [x.strip()[:140] for x in blk if re.search(r'比(的是)?【?格】?', x) and '格' in x]
    neg = [x for x in bige if re.search(r'不是|不得|不准|不要|比錯層|★★不是', x)]
    clog = rd(os.path.join(DC, '3_過程', '封存', '08_CHANGE_LOG_2026-09.md'))
    out['36-12 ②'] = {'08_CHANGE_LOG_2026-09.md 含 C-1014 的行數': sum(1 for x in clog.split('\n') if 'C-1014' in x),
                     'C-1014 條目標題': [x[:100] for x in clog.split('\n') if x.startswith('#') and 'C-1014' in x][:3],
                     '36-12 本節與子節提到【比 … 格】的行': len(bige), '其中帶否定(不是 / 不得 …)': len(neg),
                     '沒有否定的那幾行(反過來寫成比格的候選)': [x for x in bige if x not in neg]}
    out['36-12 ③'] = {'子節逐節【驗收】出現次數': subs, '缺【驗收】的子節': [k for k, v in subs.items() if v == 0]}
    # ── 第37部(驗收欄 = 36-15-1【五】那三件;本圈 = C-1185)──
    gap = rd(os.path.join(DC, '3_過程', '07_GAP.md'))
    g291 = [i + 1 for i, x in enumerate(gap.split('\n')) if x.startswith('## `G-291`')]
    c1185 = jl(os.path.join(HIST, 'C1185_六關那兩關_現量_20260926.json')) or {}
    g9 = os.path.join(DC, '9_歸檔', '八月G段報告', 'G9_備份演練_20260926.json')
    g9s = rd(g9) if os.path.exists(g9) else ''
    c906 = jl(os.path.join(HIST, 'C906_基礎關卡六項_實得.json')) or {}
    out['第37部'] = {'① G-291 在 07_GAP 第幾行': g291,
                     '① G-291 那一節狀態行': [x.strip()[:120] for x in gap.split('\n')[g291[0]:g291[0] + 3]] if g291 else None,
                     '① C-1185 第 2 關讀的落檔': (c1185.get('第2關') or {}).get('落檔'),
                     '① 那份落檔內帶 C-1185 字樣(= C-1185 自己跑的)': 'C-1185' in g9s,
                     '① C-1185 本圈第 2 關趟數(C-1185 自己產的 G9 落檔份數)': len([p for p in glob.glob(os.path.join(DC, '**', 'G9_備份演練_*.json'), recursive=True) if 'C-1185' in rd(p) or 'C1185' in os.path.basename(p)]),
                     '② C-1185 小結': c1185.get('小結'),
                     '② C906 六關最新一份(過 / 不合)': [c906.get('過'), c906.get('★不合')],
                     '③ C-1185 0位元錨 記了哪幾支': sorted((c1185.get('0位元錨') or {}).keys()),
                     '③ _c901_screen.py 在 0位元錨裡': '_c901_screen.py' in (c1185.get('0位元錨') or {}),
                     '③ _c901_screen.py 現在 sha256': sha_file(os.path.join(DCT, '_c901_screen.py'))[:16]}
    # ── 37-2 原始碼 ──
    html = rd(os.path.join(ROOT, 'ie_model_edit.html'))
    out['37-2 原始碼'] = {'ie_model_edit.html [id^=eolr-] 按鈕': re.findall(r'<button id="(eolr-\d+)"[^>]*>(\d+)</button>', html),
                          'database.py MODEL_EOLR': re.findall(r'^MODEL_EOLR = .*', rd(os.path.join(ROOT, 'flask_backend', 'database.py')), re.M)}
    # ── 37-3 ②③ ──
    cf = rd(os.path.join(DC, '1_規格', '02_確認結果.md'))
    f98 = [x for x in cf.split('\n') if x.startswith('- **STF 段**')]
    sec373 = spec.split('## 37-3 ')[1].split('\n## ')[0]
    five = re.findall(r'成型UV / 打粗 / 水洗 / 照射 / 貼底', sec373)
    s12 = spec.split('## 1-2 ')[1].split('\n## ')[0]
    old = rd(os.path.join(DC, '_ARCHIVE', 'spec_改前備份_20261012', '10_SPEC_改前.md'))
    s12o = old.split('## 1-2 ')[1].split('\n## ')[0] if '## 1-2 ' in old else ''
    out['37-3 ②'] = {'F-098 STF 段那一行': f98, 'F-098 那一側個數': len(re.findall(r'打粗|水洗|照射|貼大底', f98[0])) if f98 else None,
                     '37-3 那一側個數': len(five[0].split(' / ')) if five else None}
    out['37-3 ③'] = {'1-2 成型UV 那一行': [x.strip() for x in s12.split('\n') if '成型UV' in x],
                     '1-2 現在 vs 2026-10-12 改前備份 sha 相同': hashlib.sha256(s12.encode()).hexdigest() == hashlib.sha256(s12o.encode()).hexdigest(),
                     '1-2 現在 sha': hashlib.sha256(s12.encode()).hexdigest()[:16], '改前備份 sha': hashlib.sha256(s12o.encode()).hexdigest()[:16]}
    # ── 37-5 ① ──
    out['37-5 ①'] = {'_c907_scan.py 在': os.path.exists(os.path.join(DCT, '_c907_scan.py')),
                     '_c907_scan.md 在': os.path.exists(os.path.join(DCT, '_c907_scan.md'))}
    # ── 37-7-2 ① ②(C907 / C909 落檔)──
    c907 = jl(os.path.join(HIST, 'C907_改之前的總MP_實得.json')) or {}
    c909 = jl(os.path.join(HIST, 'C909_改之後的總MP_實得.json')) or {}
    pre = {r['eolr']: r.get('★總 MP(現在:直接加)') for r in c907.get('rows', []) if r.get('哪一種') == '理論'}
    post = {int(k): v.get('total_mp') for k, v in (c909.get('改之後的原始回應') or {}).items()}
    out['37-7-2 ①②'] = {'前(C907 落檔直接讀)': pre, '後(C909 落檔 total_mp)': post,
                        '差額(前 − 後,本支算)': {e: round(pre[e] - post[e], 6) for e in pre if e in post and pre[e] is not None and post[e] is not None},
                        '規格寫的差額': {60: 5.958333, 120: 3.208334}}
    # ── 37-8-0 ①②③ ──
    specroot = os.path.join(DC, '1_規格')
    before = tree_sha(specroot)
    env = dict(os.environ, B06_SPECROOT=specroot.replace('\\', '/'), B06_OUT958=os.path.join(P13.TOOLS_OUT, 'C958_out.json'),
               PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    r = subprocess.run([PY, os.path.join(P13.TOOLS, '_c958_specscan.py')], capture_output=True, encoding='utf-8', errors='replace', env=env)
    after = tree_sha(specroot)
    o958 = jl(os.path.join(P13.TOOLS_OUT, 'C958_out.json')) or {}
    cp = os.path.join(MYBOX, 'spec_copy')
    if os.path.exists(cp):
        rmtree_rw(cp)
    shutil.copytree(specroot, cp)
    with io.open(os.path.join(cp, 'M1_IE', '10_SPEC.md'), 'a', encoding='utf-8') as f:
        f.write('\n寫入口 只准 60 或 120(b06 紅向塞的一行)\n')
    env2 = dict(env, B06_SPECROOT=cp.replace('\\', '/'), B06_OUT958=os.path.join(P13.TOOLS_OUT, 'C958_out_red.json'))
    r2 = subprocess.run([PY, os.path.join(P13.TOOLS, '_c958_specscan.py')], capture_output=True, encoding='utf-8', errors='replace', env=env2)
    o958r = jl(os.path.join(P13.TOOLS_OUT, 'C958_out_red.json')) or {}
    rmtree_rw(cp)
    out['37-8-0'] = {'① rc': r.returncode, '① 印出來': r.stdout[-600:], '① 掃了幾份 / 命中行 / 同一行': [o958.get('掃了幾份'), o958.get('命中行'), len(o958.get('兩件同一行') or [])],
                     '② 塞一行之後 同一行': len(o958r.get('兩件同一行') or []), '② 基線 同一行': len(o958.get('兩件同一行') or []),
                     '③ C958_規格掃描_實得.json 在': os.path.exists(os.path.join(HIST, 'C958_規格掃描_實得.json')),
                     '③ 該趟 1_規格 前後(sha / 檔數)': [before, after], '③ 0 位元': before == after,
                     '量表複本 sha(原檔)': sha_file(os.path.join(DCT, '_c958_specscan.py'))[:16]}
    # ── 38-3 ①:_c912_muti 原始碼 ──
    m912 = rd(os.path.join(DCT, '_c912_muti.py'))
    rules = re.findall(r'^\s+(\d{1,2}): \(\'', m912, re.M)
    c912 = re.sub(r'r?"""[\s\S]*?"""', '', m912)
    c912 = '\n'.join(x.split('#')[0] for x in c912.split('\n'))
    out['38-3 ①'] = {'原始碼(去 docstring / 註解)在 RULES 之前寫死 13': bool(re.search(r'(?<![\d.])13(?![\d])', c912.split('RULES = {')[0])),
                     '原始碼(去 docstring / 註解)13 出現處': [x.strip()[:80] for x in c912.split('\n') if re.search(r'(?<![\d.\w])13(?![\d])', x)],
                     'RULES 手打規則表條數(1~N 逐條寫在原始碼)': len(rules), 'RULES 編號': rules,
                     '種類數 N_KIND 從哪裡數': 'len(nums) —— nums 從 10_SPEC 38-3 那張表撈' if 'N_KIND = len(nums)' in m912 else '?',
                     '有沒有從 Excel 本體機械枚舉公式種類(讀 formula 分群)': bool(re.search(r'set\(.*formula', m912))}
    # ── §4 ② ──
    s3c = spec.split('#### 38-3-1-c ')[1].split('\n### ')[0] if '#### 38-3-1-c ' in spec else ''
    lines4 = [x.strip()[:120] for x in s3c.split('\n') if ('0 欄' in x or '0 格' in x or '0 張' in x)]
    mt = [x.strip()[:140] for x in sl if '維護得動' in x]
    out['§4 ②'] = {'38-3-1-c 記 0 欄 / 0 格 / 0 張的行': lines4,
                   '10_SPEC 提到維護得動的行數': len(mt),
                   '其中沒有否定(不得 / 不是 / 推論 / 不算)的行': [x for x in mt if not re.search(r'不得|不是|推論|不算|兩件事|要能維護|都要|都要★維護得動|Excel 上有的每一欄', x)],
                   'C-914(鍵盤逐格填)在 10_SPEC 出現次數': spec.count('C-914')}
    # ── 38-4 ①②③ ──
    src = rd(os.path.join(ROOT, 'flask_backend', 'database.py'))
    ns = {}
    for name in ('mp_pph', 'mp_converted'):
        i = src.index('\ndef %s(' % name)
        j = src.index('\ndef ', i + 1)
        exec(compile(textwrap.dedent(src[i:j]), 'database.py', 'exec'), ns)
    pph = ns['mp_pph'](190, 95)
    conv = ns['mp_converted'](120, pph)
    t913 = rd(os.path.join(DCT, '_c913_duizhao.py'))
    vline = 'v = SAME if (pph == 2.0 and conv == 60.0) else DIFF'

    def first_row(mp):
        p_ = ns['mp_pph'](190, mp)
        c_ = ns['mp_converted'](120, p_)
        return '相同' if (p_ == 2.0 and c_ == 60.0) else '不同'
    out['38-4'] = {'① PPH = 190 ÷ 95(產品碼 mp_pph)': pph, '② 換算後 MP(產品碼 mp_converted)': conv, '② 直接加的 MP': 95,
                   '② 差額 95 − 換算後': 95 - conv,
                   '③ 對照表那一支第一列寫死 mp_pph(190, 95) 一處': t913.count('pph = mp_pph(190, 95)'),
                   '③ 判那一列的那一行在': vline in t913,
                   '③ 基線 95 ⇒': first_row(95), '③ 換成 96 ⇒(應翻紅 = 不同)': first_row(96), '③ 換成 100 ⇒': first_row(100)}
    # ── 38-6 ①:C-914 那兩支原始碼查禁的那幾條路 ──
    rows = {}
    for fn in ('_c914_fill.py', '_c914_s2.py'):
        s = rd(os.path.join(DCT, fn))
        code = '\n'.join(x for x in s.split('\n') if not x.lstrip().startswith('#'))
        code = re.sub(r'r?"""[\s\S]*?"""', '', code)
        rows[fn] = {'.fill(': code.count('.fill('), 'set_input_files': code.count('set_input_files'),
                    'urlopen / requests / pg.request(直打 API)': len(re.findall(r'urlopen|import requests|\.request\.(get|post|put|patch)', code)),
                    'sqlite3(種資料進庫)': code.count('sqlite3'), 'import / 匯入鈕(導入)': len(re.findall(r'#btn-import|導入|/import', code)),
                    'clipboard / Control+v(貼上)': len(re.findall(r'clipboard|Control\+v', code)),
                    'keyboard.type 處數': code.count('keyboard.type'), 'select_option 處數': code.count('select_option')}
    out['38-6 ①'] = rows
    save('b06_pure.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'api': seg_api, 'ui': seg_ui, 'pure': seg_pure}[sys.argv[1]]())
