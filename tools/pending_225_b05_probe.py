# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 5 批(第 61~75 條 / 共 225)量表 —— 紅向線(到第 250 條)沒量過這 15 條 ⇒ 照驗收方式欄逐字自寫。

15 條全是 10_SPEC 第 32~36 部(C-879 逐格比對 / C-894 / C-895 / C-896 / C-901 / C-1010)。
沙盒站、沙盒庫、量表複本一律借「查 · 已實作退回」第 13 批那一支(`acc_032_recheck_b13_probe.py`)的 Srv / Client / mk_tools / run_tool,
只把它的落檔位置全部換到本批自己的沙盒 `D:\\smartpn-station\\沙盒\\p225\\b05\\`(不碰它舊的落檔)。
5140 真庫只讀(線上複本 / mode=ro);寫入一律在沙盒庫。不截圖。帳號一律沙盒自建、密碼每趟隨機不落檔。

分段(A-4 第 5 條;每段一份落檔 `b05_<段>.json`):
  seed  第 13 批 seg_seed() 原樣跑(沙盒庫照 32-2 走 API 灌 C879-STD 與 NOMERGE 兩顆)
  api   32-2 ①③ / 32-3 ①②③ / 32-6 ①②③ / 第34部 ② / 36-10-3 ①
  ui    (類 4 瀏覽器,經 heavy.py)36-5 ③ / 36-6 ①② 用 `_c901_screen.py` 原樣跑;33-2 ② 用 `_c894_repro.py` 基線 + 壞樹(狀態 class 插到前面)
  pure  32-5 / 33-2 ①③ / 第34部 ①③ / 第35部 / 35-2 / 35-3(station.py 沙盒)/ 36-5 ①② / 36-6 ③ / 36-7 / 36-10 / 36-10-1 / 36-10-3 ②③
用法:python tools/pending_225_b05_probe.py <seed|api|ui|pure>
"""
import contextlib
import glob
import hashlib
import importlib
import importlib.util
import io
import json
import os
import random
import re
import socket
import sqlite3
import subprocess
import sys
import time
import types
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import acc_032_recheck_b13_probe as P13     # noqa: E402
import redrun_common as R                   # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b05')
os.makedirs(MYBOX, exist_ok=True)
P13.BOX = MYBOX
P13.TOOLS = os.path.join(MYBOX, 'tools')
P13.TOOLS_OUT = os.path.join(MYBOX, 'tools_out')
P13.STATE = os.path.join(MYBOX, 'state.json')
LIVE = r'D:\smartpn-station\station.db'
HIST = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
DCT = os.path.join(DC, '3_過程', '工具')
HTML = os.path.join(ROOT, 'ie_model_edit.html')
PY = sys.executable
STD_KEY, STD_NAME = P13.STD
q, one = P13.q, P13.one


def save(name, obj):
    p = os.path.join(MYBOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def jl(p):
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def live_ro():
    return sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)


def db_anchor(db):
    """整庫逐表內容指紋(A 面)+ sqlite_sequence(B 面);唯讀。"""
    c = sqlite3.connect('file:%s?mode=ro' % db.replace('\\', '/'), uri=True)
    try:
        a = {}
        for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name<>'sqlite_sequence' ORDER BY name"):
            h = hashlib.sha256()
            for r in c.execute('SELECT * FROM "%s" ORDER BY rowid' % t):
                h.update(repr(r).encode('utf-8'))
            a[t] = h.hexdigest()[:16]
        b = dict(c.execute('SELECT name, seq FROM sqlite_sequence').fetchall()) if c.execute(
            "SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'").fetchone() else {}
        return {'A': a, 'B': b}
    finally:
        c.close()


def body_json():
    p = os.path.join(P13.TOOLS_OUT, '_c879_body.json')
    return jl(p)


def eq(a, b):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(a)), abs(float(b)))
    return str(a) == str(b)


def import_tool(name, env):
    os.environ.update(env)
    if P13.TOOLS not in sys.path:
        sys.path.insert(0, P13.TOOLS)
    for m in (name, 'cell_compare', 'c1016_yangben'):
        sys.modules.pop(m, None)
    return importlib.import_module(name)


# ══ 段 seed ═════════════════════════════════════════════════════════════════
def seg_seed():
    print('第 1 段 / 共 4 段:seed', flush=True)
    rc = P13.seg_seed()          # 落檔 = MYBOX\b13_seed.json;state = MYBOX\state.json
    os.replace(os.path.join(MYBOX, 'b13_seed.json'), os.path.join(MYBOX, 'b05_seed.json'))
    return rc


# ══ 段 api ══════════════════════════════════════════════════════════════════
SPEC_EOLR = {'cutting': 120, 'stitching': 120, 'assembly': 60, 'stf': 190}
SPEC_TT = {'cutting': 30, 'stitching': 30, 'assembly': 60}


def seg_api():
    print('第 2 段 / 共 4 段:api', flush=True)
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha(), 'state': stt}
    P13.mk_tools()
    srv = P13.Srv(stt['root'], 5991, 'api', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['std']
        body = body_json()
        if body is None:
            P13.run_tool(srv, 'cell_compare.py', ['--body'])
            body = body_json()
        ed = P13.Client(srv, 'editor')
        mgr = P13.Client(srv, 'manager')
        # ── 32-2 ① API 回的每一列 vs 直接讀庫那一列(同名欄逐格)──
        rows_seen, cells_cmp, mism, calc_fields = 0, 0, [], {}
        api_rows = {}
        for seg, pg in body['pages'].items():
            st, d = ed.call('GET', '/api/model/%d/ie?segment=%s&eolr=%s&stage_id=%d' % (mid, seg, pg['eolr'], sid))
            for z in (d.get('zones') or []):
                for r in (z.get('rows') or []):
                    # API 列不帶 id ⇒ 用 (版本, 段, 分區, seq) 對庫那一列
                    api_rows[(seg, z['zone'], int(r.get('seq') or 0))] = r
                    rows_seen += 1
                    for f in ('normal_time_calc', 'standard_time_calc', 'theory_operators', 'production_target'):
                        if r.get(f) is not None:
                            calc_fields[f] = calc_fields.get(f, 0) + 1
                    dr = q(db, 'SELECT * FROM model_ie_process WHERE stage_id=? AND segment=? AND zone=? AND seq=?', sid, seg, z['zone'], int(r.get('seq') or 0))
                    if len(dr) != 1:
                        mism.append({'seg': seg, 'zone': z['zone'], 'seq': r.get('seq'), 'why': '庫裡對到 %d 列' % len(dr)})
                        continue
                    dr = dr[0]
                    for k in sorted(set(r) & set(dr)):
                        if k in ('id', 'updated_at', 'updated_by'):
                            continue
                        if isinstance(r[k], (dict, list)):
                            continue
                        cells_cmp += 1
                        if not eq(r[k], dr[k]):
                            mism.append({'seg': seg, 'zone': z['zone'], 'seq': r.get('seq'), 'col': k, 'api': r[k], 'db': dr[k]})
        out['32-2 ①'] = {'API 列數(四頁籤)': rows_seen, '同名欄逐格比的格數': cells_cmp, '不一致格數': len(mism),
                        '不一致前 10 格': mism[:10], 'API 列帶的計算欄(列數)': calc_fields,
                        '不一致逐欄': {k: sum(1 for m in mism if m.get('col') == k) for k in sorted({m.get('col') for m in mism if m.get('col')})},
                        '不一致方向(API 有值·庫空 / API 空·庫有值 / 兩邊有值而不等)': [
                            sum(1 for m in mism if m.get('api') is not None and m.get('db') is None),
                            sum(1 for m in mism if m.get('api') is None and m.get('db') is not None),
                            sum(1 for m in mism if m.get('api') is not None and m.get('db') is not None)],
                        '庫 model_ie_process 該版列數': one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', sid)}
        # ── 32-2 ③ / 32-3:量表 --compare 原樣跑 ──
        cp = os.path.join(P13.TOOLS_OUT, '_c879_cells.json')
        if os.path.exists(cp):
            os.remove(cp)
        envstd = {'DC_SAMPLE_MODEL_KEY': STD_KEY, 'DC_SAMPLE_STAGE_NAME': STD_NAME}
        rcmp = P13.run_tool(srv, 'cell_compare.py', ['--compare'], envstd)
        cells = jl(cp)
        ncell = sum(len(z['cols']) * len(z['rows']) for z in body['zones'])
        out['--compare C879-STD'] = {'rc': rcmp['rc'], 'tail': rcmp['tail'][-1500:],
                                     'N/S/D': [cells.get('N'), cells.get('S'), cells.get('D')] if cells else None,
                                     '條一扣除格數': cells.get('條一扣除格數') if cells else None,
                                     'zones_with_zero_rows 鍵在': ('zones_with_zero_rows' in cells) if cells else None,
                                     'zones_with_zero_rows': cells.get('zones_with_zero_rows') if cells else None,
                                     'body 格數': ncell, 'tally': cells.get('tally') if cells else None,
                                     '落檔裡有逐列 eolr 的格': (json.dumps(cells, ensure_ascii=False).count('"eolr"') if cells else None),
                                     'diff 前 5': (cells.get('diff') or [])[:5] if cells else None}
        out['32-2 ③'] = {'沙盒 C879-STD 顆數': one(db, 'SELECT COUNT(*) FROM model WHERE model_key=?', STD_KEY),
                        '沙盒 C879-STD model_id': mid,
                        '沙盒 與 C879-STD 同 model_id 的別顆': one(db, 'SELECT COUNT(*) FROM model WHERE id=? AND model_key<>?', mid, STD_KEY),
                        '沙盒 GD-M1/M2/M3 顆數': one(db, "SELECT COUNT(*) FROM model WHERE model_key IN ('GD-M1','GD-M2','GD-M3')"),
                        '沙盒 該版掛在別顆 model 底下的列': one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE stage_id=? AND model_id<>?', sid, mid)}
        lc = live_ro()
        out['32-2 ③']['5140 現庫 C879-STD 顆數'] = lc.execute('SELECT COUNT(*) FROM model WHERE model_key=?', (STD_KEY,)).fetchone()[0]
        out['32-2 ③']['5140 現庫 GD-M% 顆數'] = lc.execute("SELECT COUNT(*) FROM model WHERE model_key LIKE 'GD-M%'").fetchone()[0]
        lc.close()
        # ── 32-3 ② 餵一顆空的 model(沙盒走 API 建 Model + ART + 分派 + 版本,一列都不寫)──
        ek = 'P225B05-EMPTY-%04d' % random.randint(0, 9999)
        r1 = mgr.call('POST', '/api/model/create', {'model_key': ek, 'display_name': ek})
        em = one(db, 'SELECT id FROM model WHERE model_key=?', ek)
        r2 = mgr.call('POST', '/api/model/%d/add_art' % em, {'art': ek + '-ART'}) if em else None
        edid = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        r3 = mgr.call('POST', '/api/model/%d/assign' % em, {'user_id': edid}) if em else None
        r4 = ed.call('POST', '/api/model/%d/ie_stages' % em, {'stage_name': ek + ' 版'}) if em else None
        es = one(db, 'SELECT id FROM model_ie_stage WHERE model_id=?', em) if em else None
        if os.path.exists(cp):
            os.remove(cp)
        rem = P13.run_tool(srv, 'cell_compare.py', ['--compare'], {'DC_SAMPLE_MODEL_KEY': ek, 'DC_SAMPLE_STAGE_NAME': ek + ' 版'})
        ce = jl(cp)
        out['32-3 ② 空 model'] = {'model_key': ek, '建 model/ART/分派/版本 http': [r1[0], r2 and r2[0], r3 and r3[0], r4 and r4[0]],
                                 'model_id': em, 'stage_id': es,
                                 '該版列數': one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', es) if es else None,
                                 'rc': rem['rc'], 'tail': rem['tail'][-900:],
                                 'N/S/D': [ce.get('N'), ce.get('S'), ce.get('D')] if ce else None}
        # ── 32-6 ③ 帶錯一個頁籤的 EOLR 再比一次(同一支比對器,in-process;body 只改 cutting 那一頁)──
        CC = import_tool('cell_compare', dict(P13.tool_env(srv), **envstd))
        body0 = CC.build_body()
        r_ok = CC.compare(body0)
        body1 = json.loads(json.dumps(body0))
        wrong = 60 if body1['pages']['cutting']['eolr'] != 60 else 120
        body1['pages']['cutting']['eolr'] = wrong
        r_bad = CC.compare(body1)

        def theory_cells(rr, seg):
            th = [c for c in rr['diff'] if c['seg'] == seg and c['key'] == 'theory_operators']
            return {'不同格數': len(th), '其中站上沒有這一列': sum(1 for c in th if c['row_missing'])}
        n_th = sum(len(z['rows']) for z in body0['zones'] if z['seg'] == 'cutting' and any(cd['key'] == 'theory_operators' for cd in z['cols']))
        n_th_val = sum(1 for z in body0['zones'] if z['seg'] == 'cutting' for r in z['rows']
                       if any(cd['key'] == 'theory_operators' for cd in z['cols']) and r['cells'].get('theory_operators') is not None)
        out['32-6'] = {'① 量表讀 API 帶的頁籤 EOLR': {s: p['eolr'] for s, p in body0['pages'].items()},
                       '① 量表讀 API 帶的頁籤 TT': {s: p.get('tt') for s, p in body0['pages'].items()},
                       '① 本節那一組 EOLR': SPEC_EOLR, '① 本節那一組 TT': SPEC_TT,
                       '③ 帶錯成': wrong, '③ cutting 理論人數母體格(列數)': n_th, '③ 其中 Excel 有值': n_th_val,
                       '③ 帶對 cutting 理論人數': theory_cells(r_ok, 'cutting'), '③ 帶錯 cutting 理論人數': theory_cells(r_bad, 'cutting'),
                       '③ 帶對 / 帶錯 D': [r_ok['D'], r_bad['D']]}
        # 32-6 ② STF 頁:API 每一列有沒有自己的 EOLR;量表落檔有沒有逐列印
        st, d = ed.call('GET', '/api/model/%d/ie?segment=stf&eolr=%s&stage_id=%d' % (mid, body0['pages']['stf']['eolr'], sid))
        roweolr = {}
        for z in (d.get('zones') or []):
            for r in (z.get('rows') or []):
                for k in r:
                    if 'eolr' in k.lower():
                        roweolr.setdefault(k, set()).add(json.dumps(r[k]))
        out['32-6']['② STF API 列上帶 eolr 字樣的鍵與值'] = {k: sorted(v)[:8] for k, v in roweolr.items()}
        out['32-6']['② 量表 compare 回傳/落檔有逐列 EOLR 的鍵'] = [k for k in (r_ok.get('diff') or [{}])[0].keys() if 'eolr' in k.lower()] if r_ok.get('diff') else 'diff 空'
        src = io.open(os.path.join(P13.TOOLS, 'cell_compare.py'), encoding='utf-8').read()
        cmp_src = src[src.index('def compare(body):'):src.index('# ══ 五')]
        out['32-6']['② compare() 原始碼裡 eolr 出現處'] = [ln.strip()[:120] for ln in cmp_src.split('\n') if 'eolr' in ln.lower()]
        # ── 第34部 ② 後端對沒送的欄不動:只送一欄,其餘欄逐格不變 ──
        r0 = q(db, "SELECT * FROM model_ie_process WHERE stage_id=? AND segment='cutting' AND zone='裁斷機' AND seq=1", sid)[0]
        newv = 'P225B05-%04d' % random.randint(0, 9999)
        stp, jp = ed.call('PUT', '/api/model/%d/ie_row' % mid, {'eolr': body0['pages']['cutting']['eolr'] if body0['pages']['cutting']['eolr'] in (60, 120) else 120,
                                                               'segment': 'cutting', 'zone': '裁斷機', 'seq': 1, 'stage_id': sid, 'note': newv})
        r1_ = q(db, 'SELECT * FROM model_ie_process WHERE id=?', r0['id'])[0]
        changed = [k for k in r0 if k not in ('note', 'updated_at', 'updated_by', 'version', 'row_version', 'rev') and not eq(r0[k], r1_[k])]
        out['第34部 ②'] = {'只送的那一欄': 'note(站的文字白名單欄)', 'PUT http': stp, 'ok': jp.get('ok'), 'err': jp.get('error') or jp.get('error_key'),
                          '送的那一欄改到': r1_.get('note') == newv, '其餘欄變了的': changed, '其餘欄數': len(r0) - 1,
                          '前一版量表送 remark(不在白名單)':'站回 ok 而 remark 沒改,據實記;本版改送 note'}
        # ── 36-10-3 ① 那 6 格(C-969 現撈)在沙盒 C879-STD:逐格撈 ──
        c969 = jl(os.path.join(HIST, 'C969_那6筆eolr190_實得.json'))
        six = []
        for x in c969['那6筆']:
            pr = q(db, 'SELECT id FROM model_ie_process WHERE stage_id=? AND segment=? AND zone=? AND seq=?', sid, x['段'], x['分區'], x['序'])
            ra = q(db, 'SELECT actual_operators FROM model_ie_row_actual WHERE row_id=? AND eolr=190', pr[0]['id']) if pr else []
            six.append({'段': x['段'], '分區': x['分區'], 'seq': x['序'], '沙盒有這一道': bool(pr),
                        'eolr190 實際人數列': ('撈不到' if not ra else ('NULL' if ra[0]['actual_operators'] is None else '非 NULL'))})
        out['36-10-3 ① 沙盒'] = six
    finally:
        srv.stop()
    lc = live_ro()
    out['36-10-3 ① 5140 現庫'] = {'C879-STD 顆數': lc.execute('SELECT COUNT(*) FROM model WHERE model_key=?', (STD_KEY,)).fetchone()[0],
                                 'model_ie_row_actual eolr 分佈': lc.execute('SELECT eolr, COUNT(*) FROM model_ie_row_actual GROUP BY eolr').fetchall()}
    lc.close()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b05_api.json', out)
    return 0


# ══ 段 ui(類 4)═════════════════════════════════════════════════════════════
BAD_EDITS = [("if(el){ el.classList.add('bad'); el.focus(); return; }", "if(el){ el.className='bad '+el.className; el.focus(); return; }", 1),
             ("forEach(i=>i.classList.add('bad'))", "forEach(i=>{i.className='bad '+i.className;})", 2),
             ("if(el){ el.classList.add('bad'); if(!hit){ el.focus(); hit=true; } }", "if(el){ el.className='bad '+el.className; if(!hit){ el.focus(); hit=true; } }", 1)]


def repro(root, port, tag, stt):
    srv = P13.Srv(root, port, tag, src=stt['seed_db'])
    try:
        sp = os.path.join(P13.TOOLS_OUT, 'C894_out.json')
        if os.path.exists(sp):
            os.remove(sp)
        lay0 = one(srv.db, "SELECT layers_per_cut FROM model_ie_process WHERE stage_id=? AND zone='裁斷機' AND seq=1", stt['std'][1])
        r = P13.run_tool(srv, '_c894_repro.py', [], {'B13_MID': str(stt['std'][0]), 'B13_SID': str(stt['std'][1])})
        res = jl(sp)
        lay1 = one(srv.db, "SELECT layers_per_cut FROM model_ie_process WHERE stage_id=? AND zone='裁斷機' AND seq=1", stt['std'][1])
        return {'rc': r['rc'], 'sec': r['sec'], 'tail': r['tail'][-1400:], '落檔': res, '庫 layers_per_cut 前 / 後': [lay0, lay1]}
    finally:
        srv.stop()


def seg_ui():
    print('第 3 段 / 共 4 段:ui', flush=True)
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    P13.mk_tools()
    # (a) 36-5 / 36-6:畫面量表原樣跑(預設樣本 NOMERGE)+ 前後整庫錨
    srv = P13.Srv(stt['root'], 5992, 'ui36', src=stt['seed_db'])
    try:
        a0 = db_anchor(srv.db)
        op = os.path.join(P13.TOOLS_OUT, 'C901_out.json')
        if os.path.exists(op):
            os.remove(op)
        r = P13.run_tool(srv, '_c901_screen.py', [])
        a1 = db_anchor(srv.db)
        res = jl(op)
        out['_c901_screen'] = {'rc': r['rc'], 'sec': r['sec'], 'tail': r['tail'][-2200:]}
        if res:
            out['_c901 母體'] = res.get('母體')
            out['_c901 合計'] = {k: {f: v.get(f) for f in ('N', 'S', 'D', '量不到', '顯示不一致')} for k, v in (res.get('合計') or {}).items()}
            out['_c901 對照組'] = res.get('對照組')
            out['_c901 逐頁'] = [{'seg': p['seg'], '甲': {f: p['甲'][f] for f in ('N', 'S', 'D', '量不到')}, '條一扣除格數': p['甲'].get('條一扣除格數')} for p in res['pages']]
        out['36-6 ② 前後整庫錨'] = {'A 面表數': len(a0['A']), 'A 面對不上的表': [t for t in a0['A'] if a0['A'][t] != a1['A'].get(t)],
                                   'B 面不同的計數器': [t for t in set(a0['B']) | set(a1['B']) if a0['B'].get(t) != a1['B'].get(t)]}
    finally:
        srv.stop()
    # (b) 33-2 ②:_c894_repro 基線(HEAD 樹)+ 壞樹(markBadFromError 把 bad 插到第一個 token 之前)
    out['33-2 ② 基線'] = repro(stt['root'], 5993, 'ui33ok', stt)
    bad_root = R.tree('p225b05_badfirst')
    made = []
    for a, b, n in BAD_EDITS:
        made.append(R.edit(os.path.join(bad_root, 'ie_model_edit.html'), a, b, n))
    s = R.rd(os.path.join(bad_root, 'ie_model_edit.html'))
    out['33-2 ② 壞樹'] = {'樹': os.path.basename(bad_root), '改處': len(made), "壞樹仍有 classList.add('bad')": s.count("classList.add('bad')"),
                         "壞樹 'bad '+ 前插處": s.count("'bad '+")}
    out['33-2 ② 壞樹 repro'] = repro(bad_root, 5994, 'ui33bad', stt)
    try:
        R.rmtree(bad_root)
    except Exception as e:      # noqa: BLE001
        out['壞樹刪除'] = str(e)[:200]
    out['5140 sha 收尾'] = P13.live_sha()
    save('b05_ui.json', out)
    return 0


# ══ 段 pure ═════════════════════════════════════════════════════════════════
def fn_body(src, name):
    i = src.index('function %s(' % name)
    j = src.index('\n}', i)
    return src[i:j + 2]


def strip_js_comments(s):
    return '\n'.join(ln.split('//')[0] for ln in s.split('\n'))


DUMMY = r'''
import http.server, sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = b'{"ok":true}'
        self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
http.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
'''


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def station_sandbox():
    """35-3 三格:station.py(HEAD 原檔)載入後只把 PORT / BASE / HOME / PIDF 指到沙盒;在聽的是自己起的假站。
    taskkill 一律攔下(不殺任何別人的行程):① 回 rc=1 模擬存取被拒;③ 記下它要殺的 pid,是假站才由本支自己收掉。"""
    box = os.path.join(MYBOX, 'station_sbx')
    os.makedirs(box, exist_ok=True)
    spec = importlib.util.spec_from_file_location('station_p225b05', os.path.join(ROOT, 'station.py'))
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    port = free_port()
    S.PORT, S.BASE, S.HOME, S.PIDF = port, 'http://127.0.0.1:%d' % port, box, os.path.join(box, 'station.pid')
    sys.modules['update_common'] = types.SimpleNamespace(standby_stop=lambda p: None)
    real_run = subprocess.run
    out = {'port': port}
    dummy = subprocess.Popen([PY, '-c', DUMMY, str(port)])
    try:
        for _ in range(60):
            if S._busy():
                break
            time.sleep(0.2)
        out['假站 pid'] = dummy.pid
        out['假站在聽(作業系統說的 pid)'] = S._listen_pid()
        # ① 停不掉:taskkill 回 rc=1
        open(S.PIDF, 'w').write(str(dummy.pid))
        calls = []

        def run_deny(args, *a, **k):
            if args and args[0] == 'taskkill':
                calls.append(list(args))
                return subprocess.CompletedProcess(args, 1, b'', '錯誤: 存取被拒。'.encode('cp950', 'replace'))
            return real_run(args, *a, **k)
        S.subprocess.run = run_deny
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = S.stop()
        S.subprocess.run = real_run
        txt = buf.getvalue()
        out['① 停不掉'] = {'stop() 回': rc, 'pid 檔還在': os.path.exists(S.PIDF), '輸出': txt.strip()[:300], 'taskkill 被叫': calls,
                         '輸出含【殺不掉】': '殺不掉' in txt, '輸出含【停了】': '停了' in txt, '埠還有人在聽': S._busy()}
        # ② pid 檔刪掉 → start() 走【已經在跑了】→ 檔有沒有長回來、裡面是不是真的在聽的那個 pid
        os.remove(S.PIDF)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                rc2 = S.start()
            except SystemExit as e:
                rc2 = 'SystemExit: %s' % e
        lp = S._listen_pid()
        got = open(S.PIDF).read().strip() if os.path.exists(S.PIDF) else None
        out['② start() 補 pid 檔'] = {'start() 回': rc2, '輸出': buf.getvalue().strip()[:300], 'pid 檔長回來': got is not None,
                                     '檔裡的號': got, '作業系統說在聽的 pid': lp, '相同': got == str(lp)}
        # ③ pid 檔刪掉 → stop() 要去問誰在聽那個埠
        if os.path.exists(S.PIDF):
            os.remove(S.PIDF)
        calls3 = []

        def run_catch(args, *a, **k):
            if args and args[0] == 'taskkill':
                pid = int(args[args.index('/PID') + 1])
                calls3.append(pid)
                if pid == dummy.pid:
                    dummy.kill()
                    dummy.wait(timeout=20)
                    return subprocess.CompletedProcess(args, 0, b'', b'')
                return subprocess.CompletedProcess(args, 128, b'', b'not ours')
            return real_run(args, *a, **k)
        S.subprocess.run = run_catch
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc3 = S.stop()
        S.subprocess.run = real_run
        out['③ 沒有 pid 檔照樣停得動'] = {'stop() 回': rc3, 'taskkill 要殺的 pid': calls3, '假站 pid': dummy.pid,
                                     '輸出': buf.getvalue().strip()[:300], '埠放掉了': not S._busy()}
    finally:
        S.subprocess.run = real_run
        if dummy.poll() is None:
            dummy.kill()
            dummy.wait(timeout=20)
    return out


def node_eval(js):
    r = subprocess.run(['node', '-e', js], capture_output=True, encoding='utf-8', errors='replace', timeout=60)
    return r.returncode, (r.stdout or '').strip(), (r.stderr or '').strip()[-400:]


def grab_const(src, name):
    i = src.index('const %s' % name)
    j = src.index(';', src.index('{', i) if src[i:i + 200].find('{') >= 0 else i)
    # 物件字面值可能跨行:找到對應的右大括號
    if '{' in src[i:i + 60] or '[' in src[i:i + 60]:
        k = i + min(x for x in (src[i:].find('{'), src[i:].find('[')) if x >= 0)
        depth, p = 0, k
        while True:
            ch = src[p]
            if ch in '{[':
                depth += 1
            elif ch in '}]':
                depth -= 1
                if depth == 0:
                    break
            p += 1
        j = src.index(';', p)
    return src[i:j + 1]


def seg_pure():
    print('第 4 段 / 共 4 段:pure', flush=True)
    out = {}
    html = io.open(HTML, encoding='utf-8').read()
    out['HEAD'] = R.head()
    # ── 32-5 對照規則三條(量表 cell_compare.py 自己的 norm / same)──
    P13.mk_tools()
    env = dict(B13_DB=LIVE, B13_OUT=P13.TOOLS_OUT, B13_BASE='http://127.0.0.1:1', B13_PW='x', B13_C969=P13.C969_NOW,
               DC_SAMPLE_MODEL_KEY=STD_KEY, DC_SAMPLE_STAGE_NAME=STD_NAME)
    CC = import_tool('cell_compare', env)
    n, s = CC.norm, CC.same
    out['32-5'] = {'① 「—」對 null': s(n('—'), n(None)), '① 「—」對 0': s(n('—'), n(0)),
                   '② 空格對 null': s(n(''), n(None)), '② 空格對 0': s(n(''), n(0)),
                   '③ 只差末位 0.1+0.2 對 0.3': s(n(0.1 + 0.2), n(0.3)), '③ 差在第三位 1.23 對 1.24': s(n(1.23), n(1.24)),
                   '③ 不先四捨五入 1.2301 對 1.2349(兩位小數相同)': s(n(1.2301), n(1.2349)),
                   'TOL': CC.TOL, 'same 原始碼': io.open(os.path.join(P13.TOOLS, 'cell_compare.py'), encoding='utf-8').read().split('def same(a, b):')[1].split('\n\n')[0].strip()[:400]}
    # ── 33-2 ①:五支產生格子的函式各帶幾個 class token ──
    five = {}
    for nm in ('srcInput', 'srcSelect', 'derInput', 'yinp', 'ginp'):
        b = fn_body(html, nm)
        attrs = re.findall(r'class="([^"]*)"', b)
        five[nm] = {'class 屬性': attrs, '只帶 cls 一個': attrs == ["'+cls+'"]}
    out['33-2 ① 五支'] = five
    # ── 33-2 ③:由 class 反查欄名的實作有幾處 ──
    impl = []
    for nm in ('colOfInput', 'postKeyOf'):
        if ('function %s(' % nm) in html:
            impl.append({'在哪': 'function %s' % nm, '行': html[:html.index('function %s(' % nm)].count('\n') + 1})
    spans = [(html.index('function %s(' % nm), html.index('function %s(' % nm) + len(fn_body(html, nm))) for nm in ('colOfInput', 'postKeyOf')]
    pats = [r'Object\.keys\(SRC_CLASS\)\.find\(', r'Object\.keys\(DER_CLASS\)\.find\(', r'CLS2COL\[(?!SRC_CLASS)', r'\.slice\(SRC_PREFIX\.length\)', r'\.slice\(pre\.length\)']
    for pat in pats:
        for m in re.finditer(pat, html):
            if any(a <= m.start() < b for a, b in spans):
                continue
            ln = html[:m.start()].count('\n') + 1
            line = html.split('\n')[ln - 1]
            if line.strip().startswith('//'):
                continue
            impl.append({'在哪': '行內(%s)' % pat, '行': ln, '原文': line.strip()[:160]})
    out['33-2 ③ 反查實作'] = {'處數': len(impl), '明細': impl}
    # ── 第34部(驗收欄 = 33-4 那三件)──
    sa = html[html.index('async function saveAll('):]
    cblk = sa[sa.index('}catch(e){'):sa.index('}finally{')]
    code = strip_js_comments(cblk)
    out['第34部 ① saveAll catch'] = {'catch 段(去註解)裡有 load()': 'load()' in code, 'catch 段(含註解)提到 load()': cblk.count('load()'),
                                    'catch 段有 markBadFromError': 'markBadFromError(' in code,
                                    '註解原文': [ln.strip()[:140] for ln in cblk.split('\n') if 'load()' in ln][:4]}
    mb = fn_body(html, 'markBadFromError')
    fb_line = [ln.strip() for ln in mb.split('\n') if "if(!hit) tr.querySelectorAll" in ln]
    consts = '\n'.join([grab_const(html, 'SRC_CLASS'), re.search(r'^const SRC_PREFIX = .*;$', html, re.M).group(0),
                        re.search(r'^const CLS2COL = .*;$', html, re.M).group(0)])
    pp = grab_const(html, 'POST_PREFIX') if 'const POST_PREFIX' in html else ''
    ps = grab_const(html, 'POST_SUB') if 'const POST_SUB' in html else ''
    js = '\n'.join([consts, "Object.keys(SRC_CLASS).forEach(col=>{ CLS2COL[SRC_CLASS[col]]=col; });", pp, ps,
                    fn_body(html, 'cellCls'), fn_body(html, 'postKeyOf'), fn_body(html, 'colOfInput'),
                    r"""
const out={src:[],post:[]};
for(const col of Object.keys(SRC_CLASS)){ const c=SRC_CLASS[col]; out.src.push([c, colOfInput({className:c}), colOfInput({className:c+' bad'})]); }
for(const k of POST_SUB){ const c=POST_PREFIX[k]+'marking'; out.post.push([c, postKeyOf(c), postKeyOf(c+' bad')]); }
console.log(JSON.stringify(out));"""])
    rc, so, se = node_eval(js)
    try:
        nj = json.loads(so)
    except Exception:
        nj = None
    out['第34部 ③'] = {'退路整列加 bad 那一行在': bool(fb_line), '那一行': fb_line,
                       'node rc': rc, 'node stderr': se,
                       '源頭欄 加 bad 前後反查相同 / 總數': (sum(1 for a, b, c in nj['src'] if b == c and b) if nj else None, len(nj['src']) if nj else None),
                       'post 欄 加 bad 前後反查相同 / 總數': (sum(1 for a, b, c in nj['post'] if b == c and b) if nj else None, len(nj['post']) if nj else None),
                       '例': (nj['src'][:2] + nj['post'][:2]) if nj else None}
    # ── 第35部(驗收欄 = 34-4 那三件)──
    lc = live_ro()
    out['第35部 ①'] = {'5140 唯讀 model_ie_post_value 列數': lc.execute('SELECT COUNT(*) FROM model_ie_post_value').fetchone()[0],
                       'UNIQUE / DDL': (lc.execute("SELECT sql FROM sqlite_master WHERE name='model_ie_post_value'").fetchone() or [''])[0][:400]}
    lc.close()
    dbpy = io.open(os.path.join(ROOT, 'flask_backend', 'database.py'), encoding='utf-8').read()
    i = dbpy.index('# ── ①之二')
    blk = dbpy[i:i + 1500]
    out['第35部 ②'] = {'另存複製那一段 INSERT OR IGNORE INTO model_ie_post_actual': 'INSERT OR IGNORE INTO model_ie_post_actual' in blk,
                       'INSERT OR IGNORE INTO model_ie_row_actual': 'INSERT OR IGNORE INTO model_ie_row_actual' in blk,
                       '行': dbpy[:i].count('\n') + 1, '本圈量過它': False}
    # ── 35-2 ② 排程 principal / LogonType(唯讀)──
    ps = subprocess.run(['powershell', '-NoProfile', '-Command',
                         "$t=Get-ScheduledTask -TaskName SMARTPN_KEEPER -ErrorAction Stop; $t.Principal.UserId; $t.Principal.LogonType; "
                         "($t.Triggers | ForEach-Object { $_.Repetition.Interval }) -join ','"],
                        capture_output=True, encoding='utf-8', errors='replace', timeout=60)
    lines = [x.strip() for x in (ps.stdout or '').splitlines() if x.strip()]
    out['35-2 ②'] = {'rc': ps.returncode, 'UserId': lines[0] if lines else None, 'LogonType': lines[1] if len(lines) > 1 else None,
                     '觸發間隔': lines[2] if len(lines) > 2 else None, 'stderr': (ps.stderr or '')[-300:]}
    # ── 35-3 station.py 沙盒 ──
    try:
        out['35-3'] = station_sandbox()
    except Exception as e:      # noqa: BLE001
        out['35-3'] = {'出錯': '%s: %s' % (type(e).__name__, str(e)[:400])}
    # ── 36-5 ①② / 36-6 ③(畫面量表的純函式;造一份最小母體)──
    M = import_tool('_c901_screen', env)
    body = {'zones': [{'seg': 'cutting', 'zone': 'P225區', 'rows': [{'seq': 1, 'cells': {'standard_time': 6.6000000000000005, 'actual_operators': 1.0, 'theory_operators': 0.22}}],
                       'cols': [{'name': '標準時間', 'key': 'standard_time', 'nature': '公式', 'formula': '=x'},
                                {'name': '實際人數', 'key': 'actual_operators', 'nature': '手填', 'formula': None},
                                {'name': '理論人數', 'key': 'theory_operators', 'nature': '公式', 'formula': '=y'}]}], 'pages': {}}
    SRC, DER, PP = M.class_maps()
    PG = CC.post_group_key()

    def dom(drop_ac=False):
        cells = {DER.get('standard_time', 'd-standard_time'): {'value': '6.6', 'full': '6.6000000000000005', 'tag': 'INPUT', 'auto': None, 'ro': True},
                 DER.get('theory_operators', 'd-theory_operators'): {'value': '0.22', 'full': '0.22', 'tag': 'INPUT', 'auto': None, 'ro': True}}
        if not drop_ac:
            cells[SRC.get('actual_operators', 's-actual_operators')] = {'value': '1', 'full': None, 'tag': 'INPUT', 'auto': None, 'ro': False}
        return {('P225區', '1'): {'zone': 'P225區', 'seq': '1', 'seqtext': '1', 'cells': cells}}
    coldec = {'P225區': {'standard_time': 1}}
    r_all = M.compare(body, dom(), coldec, SRC, DER, PP, PG)
    r_un = M.compare(body, dom(drop_ac=True), coldec, SRC, DER, PP, PG)
    out['36-5 ①②'] = {'對照(三格都在)': {k: r_all[k] for k in ('N', 'S', 'D', '量不到')},
                       '選擇器命中 0(實際人數那一格拿掉)': {k: r_un[k] for k in ('N', 'S', 'D', '量不到')},
                       'unseen why': [u.get('why') for u in r_un['unseen']]}
    real_sp = M.subprocess.run

    def fake_body(args, *a, **k):
        io.open(M.BODY_JSON, 'w', encoding='utf-8').write(json.dumps({'zones': [], 'pages': {}}))
        return subprocess.CompletedProcess(args, 0, b'', b'')
    M.subprocess.run = fake_body
    try:
        M.build_body()
        r36 = '沒拒絕(印過)'
    except M.Bad as ex:
        r36 = 'Bad: %s' % ex
    finally:
        M.subprocess.run = real_sp
    out['36-6 ③ 母體 0'] = {'build_body()': r36, 'verdict(N=0, 母體 0) 若繞過 build_body': M.verdict({'甲': {'N': 0, 'D': 0, '量不到': 0}, '乙': {'N': 0, 'D': 0, '量不到': 0}}, 0, [])}
    sc = io.open(os.path.join(P13.TOOLS, '_c901_screen.py'), encoding='utf-8').read()
    out['36-5 ③ 靜態'] = {'_c901_screen 原始碼含 460': '460' in sc, 'verdict 原始碼': sc.split('def verdict(')[1].split('\n\n')[0][-400:],
                          'cells_n 怎麼算': [ln.strip() for ln in sc.split('\n') if 'cells_n =' in ln]}
    # ── 36-7(C-901 那一輪的整庫錨落檔)──
    anc = {}
    for nm in ('開場', '收工', '收工後', '紅向'):
        p = os.path.join(DCT, '_c901_db_%s.json' % nm)
        anc[nm] = {'在': os.path.exists(p), 'mtime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(p))) if os.path.exists(p) else None,
                   '檔內時間戳鍵': [k for k in (jl(p) or {}) if 'time' in k.lower() or '時間' in k] if os.path.exists(p) else None}
    o, c = jl(os.path.join(DCT, '_c901_db_開場.json')), jl(os.path.join(DCT, '_c901_db_收工.json'))
    ta = [t for t in o['A面_資料表'] if o['A面_資料表'][t] != c['A面_資料表'].get(t)]
    tb = [t for t in set(o['B面_計數器']) | set(c['B面_計數器']) if o['B面_計數器'].get(t) != c['B面_計數器'].get(t)]
    t_open = os.path.getmtime(os.path.join(DCT, '_c901_db_開場.json'))
    earlier = []
    for p in glob.glob(os.path.join(DCT, '*.json')) + glob.glob(os.path.join(DC, '3_過程', '*.json')):
        mt = os.path.getmtime(p)
        if mt < t_open and t_open - mt < 3 * 86400:
            try:
                d = jl(p)
            except Exception:
                continue
            if isinstance(d, dict) and 'A面_資料表' in d:
                earlier.append({'檔': os.path.basename(p), 'mtime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mt))})
    s901 = ''.join(io.open(p, encoding='utf-8', errors='replace').read() for p in glob.glob(os.path.join(DCT, '_c901_*.py')))
    out['36-7'] = {'① 四份錨': anc, '② A 面對不上的表(開場 vs 收工)': ta, '② A 面表數': len(o['A面_資料表']),
                   '② B 面不同的計數器': tb, '② B 面計數器數': len(o['B面_計數器']),
                   '③ 開場之前三天內的整庫錨(A面_資料表 鍵)': earlier,
                   '③ _c901_*.py 提到別的錨檔名': sorted(set(re.findall(r'_c\d{3}_db_[^\s\'"`)]+\.json', s901)))}
    # ── 36-10(C999 第 10 項對照表,它點名那一份 + C-1009 備份那一份)──
    named = jl(os.path.join(HIST, 'C999_第10項_對照表_實得.json'))
    bk = jl(os.path.join(DCT, '_c1009_bk_C999_第10項_對照表_實得.json'))

    def four(d):
        return {x['號']: {'名': x['名'][:60], '過': x['過'], '實得': x['實得']} for x in d['判準'] if x['號'] in ('B2', 'S1', 'T1', 'T2')}

    def find_true(d, path=''):
        hits = []
        if isinstance(d, dict):
            for k, v in d.items():
                if '甲乙' in k and '相同' in k:
                    hits.append((path + '/' + k, v))
                hits += find_true(v, path + '/' + k)
        elif isinstance(d, list):
            for i_, v in enumerate(d):
                hits += find_true(v, path + '[%d]' % i_)
        return hits
    c1010 = jl(os.path.join(HIST, 'C1010_item10_18格落差_實得.json'))
    out['36-10'] = {'點名那一份 C999_第10項_對照表_實得.json(現在位置 9_歸檔)四條': four(named),
                    'C-1009 備份那一份四條': four(bk) if bk else None,
                    '點名那一份 甲乙逐格相同 鍵': find_true(named), 'C-1009 備份 甲乙逐格相同 鍵': find_true(bk) if bk else None,
                    'C1010 落檔 甲乙逐格相同': c1010.get('甲乙逐格相同')}
    # ── 36-10-1(C1010 18 格落差落檔;它的來源 = C999 對照表 ⇒ 逐頁數字取 C-1009 備份那一份,那是 C-1010 讀的版本)──
    bodyx = jl(os.path.join(DC, '3_過程', '_c879_body.json')) or body_json()
    z2seg = {}
    if bodyx:
        for z in bodyx['zones']:
            z2seg.setdefault(z['zone'], set()).add(z['seg'])
    only = c1010.get('只有畫面') or []
    mapped = [{'格': x, '頁': sorted(z2seg.get(x.split('|')[0], []))} for x in only]
    pages = (((bk or {}).get('實得') or {}).get('畫面') or {}).get('逐頁') or []
    per = [{'seg': p.get('seg'), 'N': p['甲']['N'], 'S': p['甲']['S'], 'D': p['甲']['D'], '量不到': p['甲']['量不到'],
            'S+D+量不到=N': p['甲']['S'] + p['甲']['D'] + p['甲']['量不到'] == p['甲']['N']} for p in pages]
    out['36-10-1'] = {'① 只有後端 / 兩邊 / 只有畫面': [len(c1010.get('只有後端') or []), len(c1010.get('兩邊都咬到') or []), len(only)],
                      '① 18 格(分區|seq|欄)對到頁': mapped, '① 對到恰一頁的格數': sum(1 for m in mapped if len(m['頁']) == 1),
                      '② 畫面方向': c1010.get('畫面方向'), '② 畫面甲D': c1010.get('畫面甲D'), '② 後端方向': c1010.get('後端方向'), '② 後端D': c1010.get('後端D'),
                      '③ 逐頁(C-1009 備份那一份)': per, '③ C1010 落檔自己有逐頁數字': any('逐頁' in k for k in c1010)}
    # ── 36-10-3 ②③ ──
    lc = live_ro()
    out['36-10-3 ②'] = {'5140 唯讀 model_ie_row_actual 全表': lc.execute('SELECT COUNT(*) FROM model_ie_row_actual').fetchone()[0],
                        'C-969 落檔記的那張表母體': (jl(os.path.join(HIST, 'C969_那6筆eolr190_實得.json')) or {}).get('母體')}
    lc.close()
    ccs = io.open(os.path.join(P13.TOOLS, 'cell_compare.py'), encoding='utf-8').read()
    out['36-10-3 ③'] = {'cell_compare 扣 C-995 那 6 列(KOU)': ('c995_shan_diao_de()' in ccs and 'if kk in KOU' in ccs),
                        '_c901_screen 扣 C-995 那 6 列(KOU)': ('c995_shan_diao_de()' in sc and 'if kk in KOU' in sc),
                        '命中數對不上就丟 Bad(兩支)': [ccs.count('本趟母體裡該扣'), sc.count('本趟母體裡該扣')]}
    save('b05_pure.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'seed': seg_seed, 'api': seg_api, 'ui': seg_ui, 'pure': seg_pure}[sys.argv[1]]())
