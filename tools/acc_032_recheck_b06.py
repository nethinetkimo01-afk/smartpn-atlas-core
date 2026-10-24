# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 6 批 15 條(第 76~90 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第06批_清單.json(tools/recheck_326_list.py --batch 6)。
結果:第06批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條:10_SPEC 8-4-19 / 8-4-20 / 8-4-21 / 9-4 / 8-4-22 / 8-4-23 / 9-4-a / 9-5 / 第十部 / 11-d / 12-a / 第十三部 / 13-4 / 13-4-2 / 13-4-3。
量測件先落檔到 9_待刪\\032_recheck\\,本支只讀那幾份落檔 + 規格 + 產品碼 + DC 版本線 + _待Jim刪除 的工作樹快照 + SESSION 落檔:
  · tools/acc_032_recheck_b06_http.py   —— HTTP 層(Flask test_client;主趟 + 8-4-19 紅向 R1~R5 / 陰性二)
  · tools/acc_032_recheck_b06_probe.py  —— 真畫面(edit / cell / walk / enter / enter RO / bound / badge / celldbg,heavy 類 4)
  · tools/acc_032_recheck_b06_t1.py     —— test_t1_seven_asserts.py 在 HEAD 樹複本上實跑(heavy 類 4)
第 88~90 條(13-4 一叢)在本支裡對 station.db 唯讀複本(9_待刪)跑 PRAGMA 與反向案。

用法:python tools/acc_032_recheck_b06.py [--seg N ...] [--redo] [--dry]
"""
import argparse
import ast
import datetime
import io
import json
import os
import re
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b04 as B4            # noqa: E402  只借 spec / sec / git_dc / bak / rd / sha / lines_gone / func_body / REG
import acc_032_recheck_b05 as B5            # noqa: E402  只借 lists_hit / gap_sec / pyfunc / line_of
import acc_032_recheck_b05_http as HT      # noqa: E402  只借 mask_code / routes / gate_cells

DC = B4.DC
DCROOT = B4.DCROOT
OUT = B4.OUT
LIST = os.path.join(OUT, '第06批_清單.json')
RES = os.path.join(OUT, '第06批_結果.jsonl')
BOX = B4.BOX
LIVE = B4.LIVE
P, F, X = '過', '不合', '跑不了'
rd, sha, sec, spec, bak, git_dc, lines_gone, func_body = B4.rd, B4.sha, B4.sec, B4.spec, B4.bak, B4.git_dc, B4.lines_gone, B4.func_body
SESS = os.path.join(DC, '3_過程', '_SESSIONS')
TOOLS = os.path.join(DC, '3_過程', '工具')
GAP = os.path.join(DC, '3_過程', '07_GAP.md')
OUT02 = os.path.join(DC, '2_指令', '02_OUT.md')
HIST = os.path.join(DC, '3_過程', '回覆歷史.md')
ROLES = ('editor', 'manager', 'admin', 'viewer')


def head():
    return B4.head()


def jbox(name):
    p = os.path.join(BOX, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def prod(rel):
    return rd(os.path.join(ROOT, rel)).replace('\r\n', '\n')


def tool(name):
    p = os.path.join(TOOLS, name)
    return rd(p).replace('\r\n', '\n') if os.path.exists(p) else None


def sess(name):
    p = os.path.join(SESS, name)
    return rd(p).replace('\r\n', '\n') if os.path.exists(p) else None


def bakn(name):
    s = bak(name)
    return s.replace('\r\n', '\n') if s else None


def cnt_live(src, needle):
    return HT.mask_code(src).count(needle)


def gaps(*gs):
    """各 G 號在 07_GAP / 未解清單 / 00_待辦 的命中次數(07_GAP 另數以 ## `G-xxx` 起頭的節)。"""
    out = {}
    for g in gs:
        h = B5.lists_hit(g)
        h['07_GAP 節'] = B5.gap_sec(g)
        out[g] = h
    return out


def on_list(h):
    return any((v or 0) > 0 for k, v in h.items() if k != '07_GAP 節')


def out02_hit(*pats):
    t = rd(OUT02) + '\n' + rd(HIST)
    return {p_: len(re.findall(p_, t)) for p_ in pats}


def xy(nd):
    return '%s×%s' % (nd.get('w'), nd.get('h')) if nd and nd.get('n') else '0'


def area(nd):
    return bool(nd) and (nd.get('n') or 0) >= 1 and (nd.get('w') or 0) > 0 and (nd.get('h') or 0) > 0 and nd.get('display') != 'none'


# ───────────────── 76 · 8-4-19 ─────────────────
def q_codes(src_db, src_app):
    """Q1 / Q2 碼層(主趟與紅向共用)。"""
    body = B5.pyfunc(src_db, 'delete_ie_stage') or ''
    live = HT.mask_code(body, strings=False)       # 只遮註解(字串要比 'code': 409)
    c404, c409, c400 = live.count("'code': 404"), live.count("'code': 409"), live.count("'code': 400")
    calls = live.count('ie_stage_ever_approved(')
    p5, pt = live.find('ie_stage_ever_approved('), live.find('total = conn.execute(')
    q1 = (c404 == 1 and c409 == 3 and c400 == 1 and calls == 1 and 0 <= p5 < pt)
    rb = B5.pyfunc(src_app, 'ie_stage_delete') or ''          # Q2 的範圍 = 那一支 route 本體(_c1037_verify.py 的 rbody 同一口徑)
    q2_new = rb.count("int(res.get('code', 400))")
    q2_old_live = cnt_live(rb, 'return jsonify(db.delete_ie_stage(')
    q2_old_raw = rb.count('return jsonify(db.delete_ie_stage(')
    q2 = (q2_new == 1 and q2_old_live == 0 and q2_old_raw >= 1)
    return {'Q1': q1, 'Q2': q2}, {'404/409/400': (c404, c409, c400), 'ever 呼叫點': calls, '裁定5 位置 / total 位置': (p5, pt),
                                  '新那一行': q2_new, '舊那一行 活碼 / 不遮': (q2_old_live, q2_old_raw)}


def q_http(h):
    Q = h['8-4-19']['Q3 Q4 逐格']
    e = lambda nm: Q['editor|%s' % nm]
    q3 = (e('a 假 id')['http'] == 404 and e('b 鎖定版 H1')['http'] == 409 and
          all(e(n)['http'] == 409 and '已經鎖定過' in (e(n)['error'] or '') and e(n)['ever_approved'] is True for n in ('c 曾鎖過 H2', 'c 曾鎖過 H3')))
    q3_bus = (e("a′ H1 上不存在的 stage")['http'] == 404 and e('b 鎖定版 H1')['http'] == 409 and
              all(e(n)['http'] == 409 and e(n)['ever_approved'] is True for n in ('c 曾鎖過 H2', 'c 曾鎖過 H3')))
    q4 = all(Q['%s|%s' % (r, n)]['http'] == 403 and '需要編輯員權限' in (Q['%s|%s' % (r, n)]['error'] or '')
             for r in ('manager', 'admin', 'viewer') for n in ('a 假 id', 'b 鎖定版 H1', 'c 曾鎖過 H2', 'c 曾鎖過 H3'))
    return q3, q3_bus, q4


def seg01():
    subs = []
    h = jbox('b06_http_main.json')
    db_, app_ = prod('flask_backend/database.py'), prod('flask_backend/app.py')
    # 【二】驗收 ①~⑤
    ssa = B5.pyfunc(db_, 'set_stage_approved') or ''
    subs.append(('【二】① set_stage_approved() 裡 INSERT INTO lock_history 恰 1 處', P if ssa.count('INSERT INTO lock_history') == 1 else F,
                 '命中 %d' % ssa.count('INSERT INTO lock_history')))
    us = B5.pyfunc(db_, 'unlock_stage') or ''
    sqls = re.findall(r"execute\(\s*'([^']*)'", us)
    subs.append(('【二】② unlock_stage() 的 SQL 不含 DELETE / lock_history(只有 UPDATE ie_stage SET is_approved=0 WHERE header_id=?)',
                 P if sqls == ['UPDATE ie_stage SET is_approved=0 WHERE header_id=?'] else F, 'SQL %s' % sqls))
    fb = [os.path.join(ROOT, 'flask_backend', f) for f in os.listdir(os.path.join(ROOT, 'flask_backend')) if f.endswith('.py')]
    hits = [(os.path.basename(f), n) for f in fb for n in [B4.mask_comments(f).count('DELETE FROM lock_history')] if n]
    purge = B5.pyfunc(db_, '_purge_header') or ''
    dih = B5.pyfunc(db_, 'delete_ie_header') or ''
    callers = [i + 1 for i, ln in enumerate(HT.mask_code(db_).split('\n')) if '_purge_header(' in ln and 'def _purge_header' not in ln]
    in_dih = 'DELETE FROM lock_history' in dih
    subs.append(('【二】③ 全庫 DELETE FROM lock_history 恰 1 處 且 在 delete_ie_header() 裡',
                 P if (sum(n for _, n in hits) == 1 and in_dih) else F,
                 'flask_backend/*.py 活碼命中 %s;那一句在 _purge_header() 裡(delete_ie_header 本體 %s);_purge_header 呼叫點 database.py 第 %s 行(共 %d 處,'
                 '不只 delete_ie_header ⇒ 【正常作業清不掉】那個前提也要重判)' % (hits, '有' if in_dih else '沒有', callers, len(callers))))
    c = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    st_now = c.execute('SELECT id, header_id, is_approved FROM ie_stage ORDER BY id').fetchall()
    lh_now = c.execute('SELECT header_id, COUNT(*) FROM lock_history GROUP BY header_id').fetchall()
    c.close()
    want = [(1, 1, 1), (2, 3, 0), (3, 5, 0)]
    old = bak('20260915__C1037_RED_DB__station.db')
    subs.append(('【二】④ 那張三列表(stage 1/2/3)與差集 = 2 列 現撈逐格比值', P if (st_now == want and sorted(lh_now) == [(1, 2), (3, 10), (5, 50)]) else F,
                 '5140 現撈(唯讀):ie_stage %d 列(前 3 列 %s)、lock_history 各 header 列數 %s ⇒ 與表上 3 列 / 2·10·50 對不上;'
                 '另記:_待Jim刪除 的 C1037_RED_DB(C-1037 那一刻的站庫備份)ie_stage = [(1,1,1),(2,3,0),(3,5,0)]、lock_history 2/10/50 與表逐格相同(那一刻成立,現在不成立)'
                 % (len(st_now), st_now[:3], lh_now)))
    msa, isa = B5.pyfunc(db_, 'model_stage_ever_approved') or '', B5.pyfunc(db_, 'ie_stage_ever_approved') or ''
    nd1, nd2 = len(re.findall(r'(?m)^def model_stage_ever_approved\(', db_)), len(re.findall(r'(?m)^def ie_stage_ever_approved\(', db_))
    ok5 = nd1 == 1 and nd2 == 1 and 'model_ie_stage_approved' in HT.mask_code(msa, strings=False) and 'lock_history' in HT.mask_code(isa, strings=False) \
        and 'lock_history' not in HT.mask_code(msa, strings=False)
    subs.append(('【二】⑤ 兩支各自定義恰 1 處、讀的表不同(model_ie_stage_approved / lock_history)', P if ok5 else F, '定義 %d / %d' % (nd1, nd2)))
    # 【三】驗收
    cells, _ = HT.gate_cells(app_, 'db.delete_ie_stage(')
    subs.append(('【三】母體:app.py 本體真的叫得到 db.delete_ie_stage( 的 route = 1 支(POST /api/ie/stages/<h>/<s>/delete)',
                 P if [(x['method'], x['path']) for x in cells] == [('POST', '/api/ie/stages/<int:header_id>/<int:stage_id>/delete')] else F,
                 '%s' % [(x['method'], x['path']) for x in cells]))
    sig = re.findall(r'(?m)^def ie_stage_ever_approved\(([^)]*)\)', db_)
    subs.append(('【三】① ie_stage_ever_approved(stage_id, header_id, conn=None) 簽章逐字、定義恰 1', P if sig == ['stage_id, header_id, conn=None'] else F, '%s' % sig))
    fn = next(n for n in ast.parse(db_).body if isinstance(n, ast.FunctionDef) and n.name == 'delete_ie_stage')
    rets = [r for r in ast.walk(fn) if isinstance(r, ast.Return) and isinstance(r.value, ast.Dict)]
    fails = []
    for r in rets:
        ks = [k.value for k in r.value.keys if isinstance(k, ast.Constant)]
        okv = [v for k, v in zip(r.value.keys, r.value.values) if isinstance(k, ast.Constant) and k.value == 'ok']
        if okv and isinstance(okv[0], ast.Constant) and okv[0].value is False:
            fails.append((r.lineno, 'code' in ks))
    subs.append(('【三】② delete_ie_stage() 每一個失敗出口都帶 code(ast 逐個 return 枚舉)', P if fails and all(b for _, b in fails) else F,
                 '失敗出口 %d 個:%s' % (len(fails), fails)))
    qc, qd = q_codes(db_, app_)
    subs.append(('【三】③ route 那一行帶 status code;舊那一行活碼 0 / 註解裡仍在', P if qc['Q2'] else F, '%s' % qd))
    subs.append(('【三】範圍外 13 支逐支列名對錨 0 位元', X,
                 'C-1037 那一刻的錨只有 _待Jim刪除 的 C1037_RED_ORIG app.py / database.py(紅向那一趟的備份),ie_cell_detail.html / ie_model_edit.html / ie_list.html / atlas_i18n.js 那一刻沒有快照;'
                 '產品 git 那段沒有逐刀 commit ⇒ 判準指向的那一刻查不到'))
    # 【五】Q1~Q10
    q3, q3b, q4 = q_http(h)
    Q = h['8-4-19']['Q3 Q4 逐格']
    subs.append(('Q1 碼層 404×1 / 409×3 / 400×1、ever 呼叫點 1、裁定 5 那一塊排在 total 之前', P if qc['Q1'] else F, '%s' % qd))
    subs.append(('Q2 碼層 route 新那一行 1、舊那一行活碼 0 不遮 ≥1', P if qc['Q2'] else F, '%s' % qd))
    subs.append(('Q3 editor 四案(a 假 id / b 鎖定版 / c / c)⇒ 404 / 409 / 409 / 409,c 兩案含【已經鎖定過】且 ever_approved true', P if q3 else F,
                 'a 假 id %s「%s」(分派閘:header 999999 沒分派給他);b %s;c %s / %s(ever_approved %s / %s);另記 a′(分派了的 header、不存在的 stage)%s「%s」'
                 '⇒ 業務規則那一層確實走得到,而規格那一格(假 id)現在被分派閘先擋(A-1,2026-10-13)' % (
                     Q['editor|a 假 id']['http'], Q['editor|a 假 id']['error'], Q['editor|b 鎖定版 H1']['http'],
                     Q['editor|c 曾鎖過 H2']['http'], Q['editor|c 曾鎖過 H3']['http'], Q['editor|c 曾鎖過 H2']['ever_approved'],
                     Q['editor|c 曾鎖過 H3']['ever_approved'], Q["editor|a′ H1 上不存在的 stage"]['http'], Q["editor|a′ H1 上不存在的 stage"]['error'])))
    before = json.loads(tool('_c1037_before.json') or '{}')
    same4 = all(before.get('%s|%s' % (u, n), [None])[0] == 403 for u in ('s7mgr', 's7adm', 'viewer')
                for n in ('a 假 id', 'b 鎖定版 h1/s1', 'c 曾鎖過 h3/s2', 'c 曾鎖過 h5/s3'))
    subs.append(('Q4 manager / admin / viewer 四案全 403,與動手之前逐格相同', P if (q4 and same4) else F,
                 '現打 12 格全 403「需要編輯員權限(刪版)」= %s;_c1037_before.json 那 12 格全 403 = %s' % (q4, same4)))
    q5 = h['8-4-19']['Q5 對照組 GET /api/ie/stages/H1']
    subs.append(('Q5 對照組 四角色 GET /api/ie/stages/<h> 全 200', P if all(v == 200 for v in q5.values()) else F, '%s' % q5))
    q6 = h['8-4-19']['Q6 活路 DELETE /api/model/999999/ie_stages/999999']
    ok6 = q6['editor']['http'] == 403 and '沒有分派給你' in (q6['editor']['error'] or '') and \
        all(q6[r]['http'] == 403 and '沒有分派給你' not in (q6[r]['error'] or '') for r in ('manager', 'admin', 'viewer'))
    subs.append(('Q6 活路 DELETE 四角色逐格與動手之前相同(editor 分派閘 / 另三個角色閘)', P if ok6 else F, '%s' % q6))
    q7 = h['8-4-19']['Q7 四張表前後']
    subs.append(('Q7 ie_stage / ie_process / ie_process_group / lock_history 整表逐列逐格一格都沒動', P if not q7['異動'] and not h['8-4-19']['Q7 整庫異動的表'] else F,
                 '四張表異動 %s;整庫異動 %s' % (q7['異動'], h['8-4-19']['Q7 整庫異動的表'])))
    e = jbox('b06_edit.json')
    ok8 = area(e['editor']['#btn-del-stage']) and all((e[r]['#btn-del-stage'].get('n') or 0) == 0 for r in ('manager', 'admin', 'viewer'))
    subs.append(('Q8 真畫面 editor 開 /ie-edit 刪版鈕節點 1 有面積;admin / manager / viewer 各 0', P if ok8 else F,
                 'editor %s;manager / admin / viewer %s' % (xy(e['editor']['#btn-del-stage']), [e[r]['#btn-del-stage'].get('n') for r in ('manager', 'admin', 'viewer')])))
    subs.append(('Q9 截圖每趟一張,同輪 sha256 相同 = 0 組', P if not e['同輪 sha256 相同'] else F, '相同 %s(b06_edit 4 張)' % e['同輪 sha256 相同']))
    subs.append(('Q10 範圍外那幾支晚於本圈開場的 = 0 份', X, '「本圈開場」= C-1037 那一圈(2026-09-12 03:10 前);那一刻範圍外各支沒有快照 ⇒ 判準指向的那一刻查不到'))
    # 【六】紅向驗收:EXPECT 先寫再跑 + 本批重跑 R1~R5 / 陰性二
    rt = tool('_c1037_red.py') or ''
    exp_in = all(re.search(r"'%s'\s*:" % k, rt) for k in ('R1', 'R2', 'R3', 'R4', 'R5'))
    subs.append(('【六】應翻紅清單先寫進工具 EXPECT(_c1037_red.py)', P if 'EXPECT' in rt and exp_in else F, 'EXPECT 在 %s、R1~R5 鍵都在 %s' % ('EXPECT' in rt, exp_in)))
    flag = {'copyfile': 'copyfile' in rt, '沒用 copy2': 'copy2(' not in HT.mask_code(rt), '-wal': '-wal' in rt, '-shm': '-shm' in rt,
            '判翻紅 行首 Q 撈法': bool(re.search(r"\^\\s\{2\}\(Q", rt)), '判翻紅 rc 非 0': bool(re.search(r'rc\s*!=\s*0', rt)), 'sha256 量破壞': 'sha256' in rt}
    subs.append(('【六】①②⑥ 破壞真的下成功(sha)、判翻紅 = rc 非 0 且行首 Q、copyfile 不是 copy2、站庫三份都備', P if all(flag.values()) else F, '%s' % flag))
    EXP = {'R1': {'Q2', 'Q3'}, 'R2': {'Q1', 'Q3'}, 'R3': {'Q3'}, 'R4': {'Q1', 'Q3'}, 'R5': {'Q4'}, 'N2': set()}
    base_q3, base_q3b, base_q4 = q_http(h)
    base = {'Q1': qc['Q1'], 'Q2': qc['Q2'], 'Q3': base_q3b, 'Q4': base_q4}       # Q3 用業務規則那一口徑(a′),否則主趟本來就紅、分不出翻沒翻
    rows, allok = [], True
    for k, ex in EXP.items():
        r = jbox('b06_http_%s.json' % k)
        if not r:
            rows.append('%s 沒落檔' % k)
            allok = False
            continue
        t = r['tree']
        qc2, _ = q_codes(rd(os.path.join(t, 'flask_backend', 'database.py')).replace('\r\n', '\n'), rd(os.path.join(t, 'flask_backend', 'app.py')).replace('\r\n', '\n'))
        a3, a3b, a4 = q_http(r)
        now = {'Q1': qc2['Q1'], 'Q2': qc2['Q2'], 'Q3': a3b, 'Q4': a4}
        flip = {q_ for q_ in base if base[q_] and not now[q_]}
        ok = flip == ex and (r['red'] or {}).get('破壞真的下成功')
        allok &= bool(ok)
        rows.append('%s 翻 %s(應 %s)破壞下成功 %s' % (k, sorted(flip), sorted(ex), (r['red'] or {}).get('破壞真的下成功')))
    subs.append(('【六】七案逐案(本批在沙盒重跑 R1~R5 + 陰性二;陰性一 = 主趟)翻紅與應翻紅清單相同', P if allok else F, ';'.join(rows)))
    # 【七】驗收
    cd = prod('ie_cell_detail.html')
    dl = func_body(cd, 'deleteStage') or ''
    ok_j = ("const j = await r.json();" in dl and 'if (!j.ok)' in dl and not re.search(r'(?<![\w.])r\.ok', dl))       # 第 1 次用子字串,把 sr.ok 也算成 r.ok
    ln_ = [i + 1 for i, s in enumerate(cd.split('\n')) if "fetch(`/api/ie/stages/${HID}/${STAGE.id}/delete`" in s]
    subs.append(('【七】① 舊頁 deleteStage() 只看 body 的 j.ok 不看 r.ok(現場撈那四行,以字面為準)', P if ok_j else F,
                 '字面在 ie_cell_detail.html 第 %s 行起;只看 j.ok = %s' % (ln_, ok_j)))
    o2 = out02_hit(r'至少留一版', r'至少需保留')
    subs.append(('【七】②【至少留一版】那一問在 02_OUT 或 回覆歷史 指得到一列', P if any(o2.values()) else F, '02_OUT + 回覆歷史 命中 %s' % o2))
    g = gaps('G-168', 'G-205', 'G-206')
    o3 = out02_hit(r'_require_editor')
    tbl153 = '15-3' in spec() and bool(re.search(r'15-3.{0,200}追記', sec('8-4-19'), re.S))
    ok7 = on_list(g['G-168']) and on_list(g['G-205']) and on_list(g['G-206']) and any(o3.values())
    subs.append(('【七】③~⑦ G-168 / G-205 / G-206 / _require_editor() / 15-3 那張表 逐件在清單上指得到', P if ok7 else F,
                 '清單命中 %s;_require_editor 在 02_OUT / 回覆歷史 %s;15-3 追記 %s' % (g, o3, tbl153)))
    return subs, ''


# ───────────────── 77 · 8-4-20 ─────────────────
def seg02():
    subs = []
    h = jbox('b06_http_main.json')
    G = h['8-4-20']
    app_ = prod('flask_backend/app.py')
    S = spec()
    s816 = sec('8-4-16', S)
    four = {'8-4-12【二】editor 存檔 / 另存 / 送審 可': bool(re.search(r'editor.{0,40}存檔 / 另存 / 送審', sec('8-4-12', S), re.S)) or '存檔 / 另存 / 送審' in sec('8-4-12', S),
            '15-6a-2-c【二】❌ = 入口節點數 0': '節點數' in sec('15-6a-2-c', S),
            '8-4-17【三】③ 同一句': '③' in sec('8-4-17', S),
            'C-1037 交接句【下一段從 G-205 開始】': bool(re.search(r'下一段從\s*`?G-205`?\s*開始', (sess('SESSION_20260912_0300_RUN342.md') or '') + S))}
    subs.append(('① 四條依據逐條在它指名的那一節裡逐字找得到(4 之 4)', P if all(four.values()) else F, '%s' % four))
    sent = '而後端 `_require_ie_editor()` 已經 403'
    n_sent = s816.count(sent)
    corr = bool(re.search(r'更正', s816))
    old = git_dc('7f5b71a4^', B4.SPEC_REL)
    gone = lines_gone(sec('8-4-16', old.replace('\r\n', '\n')), s816) if old else None
    subs.append(('② 8-4-16【四】② 那一句原處有【更正】標 ＋ 原文一個字都不刪(不見的行 = 0)', P if (n_sent >= 1 and corr and gone == []) else F,
                 '原句命中 %d、更正標 %s、對 C-1038 動手之前(DC 7f5b71a4^)不見的行 %s' % (n_sent, corr, (len(gone) if gone is not None else '錨取不到'))))
    aa = B5.pyfunc(app_, 'api_model_add_art') or ''
    first = next((ln.strip() for ln in HT.mask_code(aa).split('\n')[1:] if ln.strip().startswith('err =')), None)
    subs.append(('③ G-205 不成立的兩根機械證:㈠ add_art 掛 _require_editplus ㈡ admin 那一格 200', P if (first == 'err = _require_editplus()' and G['admin|POST add_art 999999']['http'] == 200) else F,
                 '㈠ api_model_add_art 第一個閘 %s(_require_art_adder 角色集 manager / data_entry,admin 不在);㈡ admin %s「%s」' % (
                     first, G['admin|POST add_art 999999']['http'], G['admin|POST add_art 999999']['error'])))
    subs.append(('④ 02_OUT 上沒有為 G-205 成不成立而開的列', P if out02_hit(r'G-205')[r'G-205'] == 0 else F, '02_OUT + 回覆歷史 G-205 命中 %s' % out02_hit(r'G-205')))
    il = prod('ie_list.html')
    n_ctx = len(re.findall(r"api\('/api/model/'\+parseInt\(mid,10\)\+'/add_art'", il))
    defs = (len(re.findall(r'(?m)^def _require_editplus\(', app_)), len(re.findall(r'(?m)^def _require_ie_editor\(', app_)))
    subs.append(('㈠ ctxAddArt() 那一行與 api_model_add_art() 第一行各恰 1 處,後者掛 _require_editplus 不是 _require_ie_editor', P if (n_ctx == 1 and first == 'err = _require_editplus()') else F,
                 'ctxAddArt 那一行 %d;add_art 第一個閘 %s;兩支閘定義 %s' % (n_ctx, first, defs)))
    t4 = {r: G['%s|POST add_art 999999' % r]['http'] for r in ROLES}
    subs.append(('㈡ 4 列表現打:editor / manager / admin 200 · viewer 403(admin 必須 200)', P if t4 == {'editor': 200, 'manager': 200, 'admin': 200, 'viewer': 403} else F, '%s' % t4))
    subs.append(('㈢ 對照組 GET /api/models 四角色 200;999999 前後整庫逐列逐格異動 0 張表', P if (all(G['%s|GET /api/models' % r] == 200 for r in ROLES) and not G['整庫前後異動的表']) else F,
                 'GET %s;異動 %s' % ({r: G['%s|GET /api/models' % r] for r in ROLES}, G['整庫前後異動的表'])))
    e = jbox('b06_edit.json')
    anc = {r: (e[r]['#btn-save'].get('n'), e[r]['#stage-sel'].get('n')) for r in ('manager', 'admin', 'viewer')}
    subs.append(('【二】① 三個 0 配同一頁 #btn-save 1 · #stage-sel 1(同輪錨)', P if all(v == (1, 1) for v in anc.values()) else F,
                 '(#btn-save, #stage-sel)= %s ⇒ #btn-save 在三個角色身上是 0(C-1233 8-4-23 ⑤㈡ 已把存檔鈕對他們拿掉),錨不成立' % anc))
    subs.append(('【二】② editor #btn-save-as 節點 1 且 w>0 h>0', P if area(e['editor']['#btn-save-as']) else F, xy(e['editor']['#btn-save-as'])))
    two = {r: (e[r]['#btn-submit-review'].get('n'), e[r]['#btn-del-stage'].get('n')) for r in ('manager', 'admin', 'viewer')}
    subs.append(('【二】③ 同輪另兩顆(#btn-submit-review / #btn-del-stage)三個角色都是 0', P if all(v == (0, 0) for v in two.values()) else F, '%s' % two))
    ie_ed = B5.pyfunc(app_, '_require_ie_editor') or ''
    rs = re.findall(r"role'\] not in \(([^)]*)\)", ie_ed)
    s6 = {r: G['%s|S6 POST ie_stages' % r]['http'] for r in ROLES}
    s343 = sess('SESSION_20260912_0400_RUN343.md') or ''       # C-1038 動手之前的落檔(第五節);_c1038_before.json 是整表快照,不是這一格
    m5 = re.search(r'## 五 · 動手之前的實得.*?```(.*?)```', s343, re.S)
    b5 = m5.group(1) if m5 else ''
    bf_ok = all(re.search(r'%s\s+\S+\s+/ie-edit\s+#btn-save-as n=1 disp=none\s+w=0\s+h=0' % r_, b5) for r_ in ('s7mgr', 's7adm', 'viewer'))
    subs.append(('【二】後端已到位:_require_ie_editor 角色集 (data_entry,);manager / admin / viewer 直打另存 403;動手之前三角色 #btn-save-as n=1 display:none 0×0(兩趟對比)',
                 P if (rs == ["'data_entry',"] and all(s6[r] == 403 for r in ('manager', 'admin', 'viewer')) and bf_ok) else F,
                 '角色集 %s;另存 %s;動手之前(SESSION RUN343 第五節)三角色 n=1 disp=none 0×0 = %s;改後(本批 edit)三角色 n=0' % (rs, s6, bf_ok)))
    s1 = area(e['editor']['#btn-save-as'])
    s234 = {r: e[r]['#btn-save-as'].get('n') for r in ('manager', 'admin', 'viewer')}
    subs.append(('S1 editor #btn-save-as 節點 1 且 w>0 h>0', P if s1 else F, xy(e['editor']['#btn-save-as'])))
    subs.append(('S2~S4 manager / admin / viewer 節點 0(不是 display:none)', P if all(v == 0 for v in s234.values()) else F, '%s' % s234))
    subs.append(('S5 同輪錨 S2~S4 那三趟 #btn-save 1 + #stage-sel 1', P if all(v == (1, 1) for v in anc.values()) else F, '%s' % anc))
    subs.append(('S6 四角色直打 POST /api/model/<id>/ie_stages ⇒ 三個 403、editor 非 403', P if (s6['editor'] != 403 and all(s6[r] == 403 for r in ('manager', 'admin', 'viewer'))) else F, '%s' % s6))
    s7 = {r: G['%s|S7 GET ie_stages' % r] for r in ROLES}
    subs.append(('S7 對照組 四角色 GET /api/model/<id>/ie_stages 全 200', P if all(v == 200 for v in s7.values()) else F, '%s' % s7))
    subs.append(('S8 ie_stage 整表逐列逐格與動手之前相同', P if not G['S8 ie_stage 前後']['異動'] else F, '異動 %s' % G['S8 ie_stage 前後']['異動']))
    subs.append(('S9 截圖 4 張同輪 sha256 相同 0 組', P if not e['同輪 sha256 相同'] else F, '相同 %s' % e['同輪 sha256 相同']))
    subs.append(('S10 G-205 那一族:碼層 add_art 掛 _require_editplus + 真 HTTP 四格 ⇒ 畫面與後端同向', P if (first == 'err = _require_editplus()' and t4['admin'] == 200) else F,
                 '碼層 %s;四格 %s' % (first, t4)))
    subs.append(('S11 範圍外那幾支 0 位元(app.py · database.py · ie_list.html · atlas_i18n.js …)', X,
                 'C-1038 動手之前只有 _待Jim刪除 的 C1038_RED_ORIG app.py / ie_model_edit.html(紅向備份);database.py / ie_list.html / atlas_i18n.js 那一刻沒有快照 ⇒ 判準指向的那一刻查不到'))
    # 【五】
    s5913 = sec('5-9-13-13', S)
    jia = '本節沒有裁' in s5913 or bool(re.search(r'本節.{0,6}沒有裁', s5913))
    yi = all((e[r][k].get('n') or 0) == 0 for r in ('manager', 'admin', 'viewer') for k in ('#btn-submit-review', '#btn-del-stage', '#btn-save-as'))
    g = gaps('G-168', 'G-202', 'G-203', 'G-204', 'G-205', 'G-206')
    subs.append(('【五】① G-168 不結案:乙那幾顆三角色節點 0 而 甲 5-9-13-13【本節沒有裁】仍在、G-168 仍在清單上', P if (yi and jia and on_list(g['G-168'])) else F,
                 '乙(送審 / 刪版 / 另存)三角色 0 = %s(撤回那一顆 #btn-withdraw-review 見第 81 條 enter:三角色 0);甲那一句 %s;G-168 清單 %s' % (yi, jia, g['G-168'])))
    v987 = tool('_c987_verify.py')
    lv = subprocess.run(['git', 'log', '--format=%h', '-1', '7f5b71a4', '--', 'DC/3_過程/工具/_c987_verify.py'], cwd=DCROOT, capture_output=True, encoding='utf-8').stdout.strip()
    old987 = git_dc('7f5b71a4', 'DC/3_過程/工具/_c987_verify.py')
    subs.append(('【五】② 15-6a-2-c【五】E3 / E4 與 _c987_verify.py 對錨 0 位元', P if (old987 is not None and v987 is not None and old987.replace('\r\n', '\n') == v987) else F,
                 '_c987_verify.py 現檔 vs DC 7f5b71a4(C-1038 那一顆)%s' % ('相同' if old987 and v987 and old987.replace('\r\n', '\n') == v987 else ('錨取不到' if old987 is None else '不同:不見的行 %s(往來 041 密碼字串移除改的那一行)' % lines_gone(old987.replace('\r\n', '\n'), v987)[:2]))))
    subs.append(('【五】③ G-205 判不成立 而 仍在清單上', P if on_list(g['G-205']) else F, '%s' % g['G-205']))
    subs.append(('【五】④ G-202 / G-203 / G-204 / G-206 逐件仍在清單上', P if all(on_list(g[k]) for k in ('G-202', 'G-203', 'G-204', 'G-206')) else F,
                 '%s' % {k: g[k] for k in ('G-202', 'G-203', 'G-204', 'G-206')}))
    o = out02_hit(r'_require_editor', r'至少留一版|至少需保留')
    subs.append(('【五】⑤ _require_editor() / 至少留一版 兩件在 02_OUT 或 回覆歷史 各指得到一列', P if all(o.values()) else F, '%s' % o))
    subs.append(('【五】⑥ 十四項第 12 項 0 趟 ⇒ 本節截圖數 0、走查落檔 0 份', X, '「本節的截圖 / 走查落檔」放哪裡條文沒寫(C-1038 那一圈的截圖資料夾不在版本線)⇒ 判準指向的東西查不到'))
    return subs, ''


# ───────────────── 78 · 8-4-21 ─────────────────
def seg03():
    subs = []
    h = jbox('b06_http_main.json')
    L = h['8-4-21/22 層二']
    S = spec()
    il, rq, cd = prod('ie_list.html'), prod('review_queue.html'), prod('ie_cell_detail.html')
    a1 = len(re.findall(r'id="btn-review-queue"', il)), "location.href='/ie/reviews'" in il
    a2 = rq.count('viewIE(${r.header_id})')
    a3 = rq.count("function viewIE(hid){ window.open('/ie/'+hid+'/detail'")
    now2 = re.findall(r'viewIE\(\$\{[^)]*\)', rq)
    subs.append(('【一】① 三段碼層原文逐段現場撈得到(#btn-review-queue + /ie/reviews · viewIE(${r.header_id}) · function viewIE(hid){ window.open(\'/ie/\'+hid+\'/detail\'…)',
                 P if (a1[0] == 1 and a1[1] and a2 >= 1 and a3 >= 1) else F,
                 '#btn-review-queue %s、/ie/reviews %s;viewIE(${r.header_id}) 字面 %d(現行 %s);function viewIE(hid){… 字面 %d(現行是 viewIE(hid, mid, sid),有 mid 就開 /ie-edit)' % (
                     a1[0], a1[1], a2, now2[:2], a3)))
    w = jbox('b06_walk.json')
    st = w.get('走') or []
    urls = [s_.get('頁') for s_ in st]
    ok2 = len(st) == 3 and '/ie-list' in urls[0] and '/ie/reviews' in urls[1] and bool(re.search(r'/ie/\d+/detail', urls[2] or ''))
    subs.append(('【一】② 真畫面走兩步 /ie-list →【審核佇列】→ /ie/reviews →【查看】→ /ie/<id>/detail(逐頁截圖、按得下去)', P if ok2 else F,
                 '走到的頁 %s;【查看】開出來的是 /ie-edit(model 路),不是 /ie/<id>/detail' % urls))
    subs.append(('【一】③ 量②之前先造出至少 1 列 pending', P if w['造 pending']['pending 前 / 後'][1] >= 1 else F, '%s' % w['造 pending']))
    s811 = sec('8-4-11', S)
    mark = bool(re.search(r'處置', s811))
    im = func_body(cd, 'isManager') or ''
    subs.append(('【一】④ 三選一:8-4-11【六】① 原處有處置標且原文不刪;ie_cell_detail.html 的 isManager() 含 admin ＋ 用 display:none 兩件各撈得到',
                 P if (mark and "'admin'" in im and 'display' in (func_body(cd, 'refreshLockUI') or '')) else F,
                 '8-4-11 節裡【六】%d 處、處置標 %s;isManager() 本體 %s(2026-10-14 已改成只有 manager)' % (s811.count('【六】'), mark, im.strip().split('\n')[1].strip() if im else None)))
    # 【二】動手之前
    pr = tool('_c1039_probe.py')
    subs.append(('【二】① _c1039_probe.py 與它的落檔磁碟上各 1 份;母體 3 列逐格與落檔相同', X,
                 '_c1039_probe.py %s;落檔:它只印到標準輸出,C-1039 第一圈(孤兒圈)沒寫 SESSION(RUN344 第三節逐字),3_過程 / _SESSIONS / 9_歸檔 都撈不到那一份 ⇒ 判準指向的落檔查不到' % ('在' if pr else '不在')))
    subs.append(('【二】②~⑤ 層一 8 格 / 同輪錨 / 層二 / 層三列數 與落檔逐格相同', X, '同上:沒有落檔可比;今天重量 = 母體不同(ie_stage 102 列、lock_history 0 列),條文明文不得把不同讀成不合'))
    # 【四】T1~T12
    c = jbox('b06_cell.json')
    t1 = area(c['manager|HA']['#btn-approve-stage'])
    t2 = area(c['manager|HB']['#btn-unlock-stage'])
    t34 = {k: (c[k]['#btn-approve-stage'].get('n'), c[k]['#btn-unlock-stage'].get('n')) for k in c if '|' in k and not k.startswith('manager')}
    dbg = jbox('b06_celldbg.json') or {}
    subs.append(('T1 manager 開 HA ⇒ #btn-approve-stage 節點 1 且有面積', P if t1 else F,
                 '%s;根因(celldbg:0.5~6 秒都是 0、MutationObserver 沒有拿掉的紀錄):兩顆的 markup 被 C-1293(51-1,Jim 2026-10-05)改成 HTML 註解,8-4-21 沒有取代標' % c['manager|HA']['#btn-approve-stage']))
    subs.append(('T2 manager 開 HB ⇒ #btn-unlock-stage 節點 1 且有面積', P if t2 else F, '%s(同 T1 根因)' % c['manager|HB']['#btn-unlock-stage']))
    subs.append(('T3 / T4 editor / admin / viewer 開 HA / HB ⇒ 兩顆各節點 0', P if all(v == (0, 0) for v in t34.values()) else F, '%s' % t34))
    t5 = {k: (c[k]['#btn-lock-hist'].get('n'), c[k]['#stageSelect'].get('n')) for k in c if '|' in k}
    subs.append(('T5 同輪錨 每一趟同一頁 #btn-lock-hist 與 #stageSelect 各節點 1', P if all(v == (1, 1) for v in t5.values()) else F, '%s' % t5))
    t6 = {k: (c[k]['refreshLockUI() 再跑一次之後'].get('#btn-approve-stage', {}).get('n'), c[k]['refreshLockUI() 再跑一次之後'].get('#btn-unlock-stage', {}).get('n'))
          for k in c if '|' in k}
    subs.append(('T6 refreshLockUI() 再跑一次之後:admin 兩顆仍 0、manager 仍長得回來', P if (t6['admin|HA'] == (0, 0) and t6['admin|HB'] == (0, 0) and
                                                                         (t6['manager|HA'][0] or 0) >= 1 and (t6['manager|HB'][1] or 0) >= 1) else F, '%s' % t6))
    t7 = {r: (L['%s|approve(假 id)' % r]['http'], L['%s|unlock(假 id)' % r]['http']) for r in ROLES}
    subs.append(('T7 四角色直呼那兩支(假 id):editor / admin / viewer 403、manager 不是 403', P if (all(t7[r] == (403, 403) for r in ('editor', 'admin', 'viewer')) and 403 not in t7['manager']) else F,
                 '%s' % t7))
    t8 = {r: L['%s|對照組 GET /api/ie/stages/HA' % r] for r in ROLES}
    subs.append(('T8 對照組 四角色 GET /api/ie/stages/<HA> 全 200', P if all(v == 200 for v in t8.values()) else F, '%s' % t8))
    subs.append(('T9 ie_stage · lock_history · model_ie_stage · ie_review 整表逐列逐格一格都沒動', P if not L['四張表前後']['異動'] else F, '異動 %s' % L['四張表前後']['異動']))
    subs.append(('T10 截圖每趟一張,同輪 sha256 相同 0 組', P if not c['同輪 sha256 相同'] else F, '8 張,相同 %s' % c['同輪 sha256 相同']))
    orig = bakn('20260915__C1039_RED_ORIG__ie_cell_detail.html')
    decl = len(re.findall(r'(?m)^function CAN_LOCK_C1039\(', cd))
    apply_ = cd.count('applyLockGate_C1039();')
    im_o = func_body(orig or '', 'isManager') or ''
    subs.append(('T11 碼層 CAN_LOCK_C1039 宣告 1 · 施加點 1;isManager() 本體與動手之前相同', P if (decl == 1 and apply_ == 1 and im == im_o and im) else F,
                 '宣告 %d、施加點 %d;isManager() 本體 vs C1039_RED_ORIG %s' % (decl, apply_, '相同' if im == im_o else '不同(2026-10-14 admin 拿掉)')))
    subs.append(('T12 範圍外 app.py · database.py · ie_list.html · review_queue.html · ie_model_edit.html sha256 與動手之前逐位元相同', X,
                 'C-1039 動手之前只有 C1039_RED_ORIG 的 app.py / ie_cell_detail.html;其餘四支那一刻沒有快照 ⇒ 判準指向的那一刻查不到'))
    # 【五】應翻紅清單
    rt = tool('_c1039_red.py') or ''
    s21 = sec('8-4-21', S)
    flag = {'EXPECT': 'EXPECT' in rt, 'R1~R5 鍵': all(re.search(r"'%s'" % k, rt) for k in ('R1', 'R2', 'R3', 'R4', 'R5')),
            '行首 T 撈法': bool(re.search(r"\^\(T\\d|\^T\\d", rt)), 'rc 非 0 那一條': bool(re.search(r'rc\s*!=\s*0|returncode\s*!=\s*0', rt)), 'copyfile': 'copyfile' in rt, '沒用 copy2': 'copy2(' not in HT.mask_code(rt),
            'try/finally': 'finally' in rt, '先備份 station.db': 'station.db' in rt}
    subs.append(('【五】①~④ EXPECT 在碼裡、判翻紅兩條件、copyfile / 版本線外 / try-finally / 開跑前清場、R5 先備份 station.db', P if all(flag.values()) else F, '%s%s' % (flag, '' if flag['rc 非 0 那一條'] else ';_c1039_red.py docstring 逐字「判翻紅不是【rc 非 0】」(T10 基線就不合,改用不合集合減基線)⇒ 條文要的 rc 那一條不在碼裡')))
    corr = [len(re.findall(p_, s21)) for p_ in (r'`R2`\s*漏推\s*`T6`', r'`R3`\s*沒翻', r'`R4`\s*漏推\s*`T11`')]
    subs.append(('【五】三處【更正】標(R2 漏推 T6 · R3 沒翻 · R4 漏推 T11/T6)原文不刪 各恰 1 處', P if corr and all(n >= 1 for n in corr) else F, '命中 %s' % corr))
    # 【七】據實記沒做的
    g = gaps('G-202', 'G-168', 'G-203', 'G-204', 'G-205', 'G-206', 'G-207', 'G-210', 'G-211', 'G-212', 'G-213', 'G-214')
    subs.append(('【七】① 處置 · C-1040 恰 1 處 ⇒ G-202 仍在清單上', P if on_list(g['G-202']) else F, 'G-202 %s' % g['G-202']))
    ap, ul = B5.pyfunc(prod('flask_backend/app.py'), 'ie_stage_approve') or '', B5.pyfunc(prod('flask_backend/app.py'), 'ie_stage_unlock') or ''
    pat = re.compile(r'err = _require_manager\(\)\n(?:\s*#[^\n]*\n)*\s*err = _require_locker\(\)')
    subs.append(('【七】② G-211:兩支裡 err = _require_manager() 後面緊接 err = _require_locker() 各恰 1 處(舊閂仍是活碼)', P if (len(pat.findall(ap)) == 1 and len(pat.findall(ul)) == 1) else F,
                 'approve %d / unlock %d' % (len(pat.findall(ap)), len(pat.findall(ul)))))
    us = B5.pyfunc(prod('flask_backend/database.py'), 'unlock_stage') or ''
    g212 = L['G-212 unlock 不存在 header(manager)']
    subs.append(('【七】③ G-212:UPDATE … WHERE header_id=? 恰 1 處;不存在的 header 命中 0 列而仍回 200', P if (us.count('UPDATE ie_stage SET is_approved=0 WHERE header_id=?') == 1 and g212['http'] == 200 and g212['ie_stage 該 header 列數'] == 0) else F,
                 'UPDATE %d;%s' % (us.count('UPDATE ie_stage SET is_approved=0 WHERE header_id=?'), g212)))
    ns = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, encoding='utf-8', errors='replace').stdout
    pids = sorted({ln.split()[-1] for ln in ns.split('\n') if ':5140 ' in ln and 'LISTENING' in ln})
    subs.append(('【七】④ G-210:5140 在聽的行程數 現查現值(據實記,不抄那一刻)', P, '現值 %d 個 pid %s(那一刻是 2)' % (len(pids), pids)))
    subs.append(('【七】⑤ G-168 甲 · G-203~G-207 各在 07_GAP 上找得到', P if all(on_list(g[k]) for k in ('G-168', 'G-203', 'G-204', 'G-205', 'G-206', 'G-207')) else F,
                 '%s' % {k: g[k]['07_GAP'] for k in ('G-168', 'G-203', 'G-204', 'G-205', 'G-206', 'G-207')}))
    subs.append(('【七】⑥ 十四項第 12 項 0 趟;s14_k8e.py / s14_roles.py sha256 = 那一刻', X, '那一刻(C-1039)兩支沒有快照、DC 版本線只到 09-12 前後那一顆不收 .py 以外的 sha 落檔 ⇒ 判準指向的那一刻查不到'))
    s19 = sec('第十九部', S) or ''
    m19 = re.search(r'# 第十九部.*?(?=\n# )', S, re.S)            # 第 1 次整份規格數(把 8-4-21 自己引用的那幾行也算進去)⇒ 改成只數第十九部的表列
    n19 = len([ln for ln in (m19.group(0) if m19 else '').split('\n') if ln.startswith('| `/ie/reviews`') and '不再使用' in ln])
    zhui = len(re.findall(r'本表第 4 列 `/ie/reviews` 標著【不再使用】', S))
    subs.append(('【七】⑦ 第十九部那張表 /ie/reviews 標【不再使用】恰 1;C-928 / C-1031 當正式入口各撈得到;19-1 表後追記恰 1', P if (n19 == 1 and 'C-928' in S and 'C-1031' in S and zhui == 1) else F,
                 '第十九部表列【不再使用】%d;C-928 %s、C-1031 %s;19-1 表後追記 %d' % (n19, 'C-928' in S, 'C-1031' in S, zhui)))
    # 【七之四】T13
    ard = func_body(cd, 'applyReadOnlyDOM') or ''
    live_list = [ln for ln in ard.split('\n') if ln.strip().startswith('[') and 'forEach' in ln]
    oldl = "//['saveDropdown','btn-submit-review','btn-withdraw-review','btn-approve-stage'].forEach(id => {"
    t13 = live_list and all("'btn-approve-stage'" not in ln for ln in live_list) and all(k in live_list[-1] for k in ("'saveDropdown'", "'btn-submit-review'", "'btn-withdraw-review'")) and oldl in ard
    subs.append(('T13 碼層 applyReadOnlyDOM() 那一列不含 btn-approve-stage、其餘三個 id 仍在、舊那一行以註解逐字仍在', P if t13 else F, '活碼那一列 %s;舊行在 %s' % (live_list, oldl in ard)))
    subs.append(('【七之四】T1 由不合轉合 而 T3 / T4 仍全過(同時成立)', P if (t1 and all(v == (0, 0) for v in t34.values())) else F, 'T1 %s、T3/T4 %s' % (t1, all(v == (0, 0) for v in t34.values()))))
    subs.append(('【R6】EXPECT = T1 與 T13 在工具碼裡;T3 / T4 應為沒翻;八那張表 R6 多翻 T11', P if (re.search(r"'R6'", rt) and re.search(r'`R6`[^\n]*T11', s21)) else F,
                 'R6 在 _c1039_red.py %s;8-4-21 R6 那一行含 T11 %s' % (bool(re.search(r"'R6'", rt)), bool(re.search(r'`R6`[^\n]*T11', s21)))))
    s345 = sess('SESSION_20260912_0540_RUN345.md') or ''
    subs.append(('【八】那一份落檔在,逐案與本節逐字相同;收尾兩顆 sha256 相同;【如預期 1 之 6】現算一次;兩行【站在中途被重起】不得刪',
                 P if ('如預期' in s345 and '1 之 6' in s345.replace('**', '') and len(re.findall('中途被重起', s21)) >= 2) else F,
                 'RUN345 第五節【如預期 1 之 6】%s;8-4-21【中途被重起】%d 處' % ('1 之 6' in s345.replace('**', ''), len(re.findall('中途被重起', s21)))))
    vt = tool('_c1039_verify.py') or ''
    subs.append(('【共同根因】T11 的 back_ok 在判準碼裡恰 1 處', P if HT.mask_code(vt).count('back_ok') >= 1 and len(re.findall(r'back_ok\s*=', vt)) == 1 else F,
                 'back_ok = 定義 %d' % len(re.findall(r'back_ok\s*=', vt))))
    lit = {k: cd.count(k) for k in ('let CELL_USER = null;', '\ninitCellAuth();', '\ninit();')}
    ica = func_body(cd, 'initCellAuth') or ''
    subs.append(('【G-214】三行原文(let CELL_USER = null; / initCellAuth(); / init();)各恰 1;initCellAuth 只等一發 /api/me、init 等 Promise.all 5 發;G-214 在 07_GAP',
                 P if (all(v == 1 for v in lit.values()) and ica.count("fetch('/api/me')") == 1 and on_list(g['G-214'])) else F,
                 '三行 %s;initCellAuth /api/me %d;G-214 %s' % (lit, ica.count("fetch('/api/me')"), g['G-214'])))
    try:
        import PIL  # noqa: F401
        pil = True
    except Exception:
        pil = False
    subs.append(('【G-213】G-213 仍在 07_GAP 且標未解;PIL 現查裝了沒(是 / 否)', P if on_list(g['G-213']) else F, 'G-213 %s;PIL %s' % (g['G-213'], '是' if pil else '否')))
    subs.append(('【R2 那一趟】兩顆 sha256 與 162230 / 162232 bytes 在落檔;difflib 恰 1 段 replace;還原後四個數字', X,
                 '那一趟的落檔(_c1039_red_out.txt)只在 _待Jim刪除 的 C1129 D槽根目錄那一份,沒有兩顆 sha 的原檔可比 ⇒ 判準指向的落檔不全'))
    return subs, 'T1 / T2 不合的根因已查到(C-1293 / 51-1),本批不判誰對,交中樞'


# ───────────────── 79 · 9-4 ─────────────────
def seg04():
    subs = []
    E = jbox('b06_http_main.json')['9-4']
    b = jbox('b06_bound.json')
    subs.append(('7-1 標時填 0 生產目標顯示「—」(不除以 0、不填 0)', F if not b['7-1 表頭含 生產目標 / 生产目标'] else P,
                 '編輯頁表頭 %d 個,含【生產目標】0 個 ⇒ 那一欄不在畫面上(C-505 Jim 2026-08-18 整欄移除;9-4 那一列沒有取代標)' % len(b['7-1 表頭'])))
    s2 = E['7-2']
    subs.append(('7-2 必填未填送審被擋並指名哪一格', P if (not s2['ok'] and not s2['pending 建出']) else F,
                 '清掉 %s 後送審:HTTP %s、ok %s、建出 pending %s、回傳 missing 指名 %d 格(含那一格)⇒ 沒擋(8-4-2 BT-28 / C-450「送審完全不擋」;9-4 那一列沒有取代標)' % (
                     s2['清掉的那一格'], s2['http'], s2['ok'], s2['pending 建出'], len(s2['missing'] or []))))
    b3 = E['7-3']
    ok3 = all((not v['ok']) and v['http'] in (400, 409, 422) and not v['像堆疊'] and not v['model_ie_process 異動'] for v in b3.values())
    subs.append(('7-3 負數 / 文字 / 全形數字 / 超長字串被擋、訊息人看得懂、非堆疊', P if ok3 else F, '; '.join('%s %s「%s」' % (k, v['http'], v['error'][:40]) for k, v in b3.items())))
    b4 = E['7-4']
    ok4 = b4['editor 第一發']['http'] == 200 and b4['editor2 第二發(同一個 base)']['http'] == 409 and b4['第一發後 DB'] == b4['第二發後 DB']
    subs.append(('7-4 兩個 editor 同改一列 ⇒ 409、不互相覆蓋', P if ok4 else F, '第一發 %s、第二發 %s「%s」、DB 前後 %s' % (
        b4['editor 第一發']['http'], b4['editor2 第二發(同一個 base)']['http'], b4['editor2 第二發(同一個 base)']['error'], b4['第二發後 DB'])))
    b5 = E['7-5']
    subs.append(('7-5 存檔中途斷線(fault_at=N)DB 0 列變動', P if (not b5['ok'] and not b5['整庫異動的表']) else F, 'HTTP %s「%s」;整庫異動 %s' % (b5['http'], b5['error'][:50], b5['整庫異動的表'])))
    v6 = b['7-6']
    ok6 = not v6['表頭含中文的'] and not v6['工序名含中文的'] and not v6['分區抬頭含中文的'] and not v6.get('錯誤訊息含中文的') and v6.get('機種名')
    subs.append(('7-6 切越文後欄位標題、工序名、機種名、對話框、錯誤訊息全越文', P if ok6 else F,
                 '表頭含中文 %d;工序名含中文 %d / %d(例「%s」,資料本身是越中並列);分區抬頭含中文 %d(例「%s」帶 (zh) 標);機種名元素 %s;錯誤訊息含中文 %d' % (
                     len(v6['表頭含中文的']), len(v6['工序名含中文的']), len(v6['工序名(前 8)']), (v6['工序名(前 8)'] or [''])[0][:20],
                     len(v6['分區抬頭含中文的']), (v6['分區抬頭含中文的'] or [''])[0][:14], v6.get('機種名'), len(v6.get('錯誤訊息含中文的') or []))))
    b7, h7 = b['7-7'], E['7-7']
    ok7 = len(b7.get('寫入請求') or []) == 1 and b7['model_ie_process 列數 前 / 後'][0] == b7['model_ie_process 列數 前 / 後'][1] and b7['同一道列數'] == 1 and h7['同一道的列數'] == 1
    subs.append(('7-7 連點兩次存檔只寫一次', P if ok7 else F, '真畫面 dblclick 存檔 ⇒ 寫入請求 %d 發、列數 %s、同一道 %d 列;HTTP 同一包打兩次同一道 %d 列' % (
        len(b7.get('寫入請求') or []), b7['model_ie_process 列數 前 / 後'], b7['同一道列數'], h7['同一道的列數'])))
    b8 = E['7-8']
    subs.append(('7-8 另一 session 鎖定後 editor 存檔 ⇒ 409、DB 值沒變', P if (b8['通過帳有那一列(= 鎖定)'] and b8['editor 存檔']['http'] == 409 and b8['DB 前'] == b8['DB 後']) else F,
                 '鎖定 %s、存檔 %s「%s」、DB 前後相同 %s' % (b8['通過帳有那一列(= 鎖定)'], b8['editor 存檔']['http'], b8['editor 存檔']['error'][:30], b8['DB 前'] == b8['DB 後'])))
    return subs, '驗收欄是執行端自立(往來 022 第五項 · 待中樞追認)'


# ───────────────── 80 · 8-4-22 ─────────────────
def land_1040():
    s = sess('SESSION_20260912_0630_RUN346.md') or ''
    m = re.search(r'## 二 · 動手之前的實得.*?```(.*?)```', s, re.S)
    return m.group(1) if m else None


def seg05():
    subs = []
    h = jbox('b06_http_main.json')
    L = h['8-4-21/22 層二']
    S = spec()
    s22 = sec('8-4-22', S)
    ld = land_1040()
    pr = tool('_c1040_probe.py')
    m3 = bool(ld) and all(x_ in ld for x_ in ('id=1 header=1 is_approved=1', 'id=2 header=3 is_approved=0', 'id=3 header=5 is_approved=0')) and \
        all(x_ in s22 for x_ in ('id=1 header_id=1 is_approved=1', 'id=2 header_id=3 is_approved=0', 'id=3 header_id=5 is_approved=0'))
    subs.append(('① _c1040_probe.py 與落檔各 1 份;母體 3 列 ie_stage 逐格相同;HA(未鎖)/ HB(已鎖)兩種都在', P if (pr and ld and m3 and 'HA = header 5' in ld and 'HB = header 1' in ld) else F,
                 '_c1040_probe.py %s;落檔 = SESSION_20260912_0630_RUN346 第二節 %s;3 列逐格 %s' % (bool(pr), bool(ld), m3)))
    # 層一 4×2:spec 表 vs 落檔
    rmap = {'s7ed': 's7ed', 's7mgr': 's7mgr', 's7adm': 's7adm', 'viewer': 'viewer'}
    bad = []
    for r in rmap:
        srow = re.search(r'\| %s[^|]*\|([^|]*)\|([^|]*)\|([^|]*)\|' % r, s22)
        for k, hb in (('HA', 0), ('HB', 1)):
            lrow = re.search(r'%s %s\s+\S+\s+del\[n=(\d) disp=(\w+)\s+(\d+x\d+)\s+dis=(\w+)\]' % (k, r), ld or '')
            if not srow or not lrow:
                bad.append((r, k, '撈不到'))
                continue
            cellt = srow.group(1 + hb)
            ok = ('n=%s' % lrow.group(1)) in cellt and lrow.group(2) in cellt and lrow.group(3) in cellt and ((lrow.group(4) == 'True') == ('disabled' in cellt))
            if not ok:
                bad.append((r, k, cellt.strip(), lrow.group(0)))
    subs.append(('② 層一 4 角色 × 2 樣本 每格三口徑(HB 含 disabled)與落檔逐格相同', P if not bad else F, '不同 %s' % bad))
    anc = bool(ld) and len(re.findall(r'(?:s7mgr|s7adm)\s+\S+\s+del\[[^\]]*\]\s*\| 錨 lock-hist\[n=1 block 86x28\]', ld)) == 4
    subs.append(('③ 同輪錨 #btn-lock-hist:manager / admin 有面積', P if anc else F, '落檔 manager / admin 四趟 lock-hist block 86x28 = %s' % anc))
    l2 = bool(ld) and all(re.search(p_, ld) for p_ in (r's7ed\s+\S+\s+delete=404', r's7mgr\s+\S+\s+delete=403', r's7adm\s+\S+\s+delete=403', r'viewer\s+\S+\s+delete=403')) and ld.count('GET stages=200') == 4
    subs.append(('④ 層二逐格(editor 404 · 其餘 403)＋ 對照組 GET 全 200', P if l2 else F, '落檔逐格 %s' % l2))
    three = all(x_ in s22 for x_ in ('① `manager` / `admin`', '② `editor`', '③ `viewer`'))
    subs.append(('⑤ 層一與層二方向相反那三條逐條指得出是哪一格對哪一格', P if three else F, '三條 %s' % three))
    subs.append(('⑥ 層三 4 張表列數 3 / 62 / 10 / 153 一格都沒動', P if (ld and 'ie_stage 3 · lock_history 62 · model_ie_stage 10 · ie_review 153' in ld and '一格都沒動' in ld) else F, '落檔 %s' % bool(ld)))
    orig = bakn('20260915__C1040_ORIG__ie_cell_detail.html') or ''
    od = [ln for ln in orig.split('\n') if 'delBtn.style.display' in ln and 'isManager()' in ln]
    s817 = sec('8-4-17', S)
    de = len(re.findall(r'只有 `?data_entry`?', s817))
    subs.append(('⑦ 三選一 ③:delBtn 那一段走 isManager() 恰 1 處 ＋ 8-4-17【三】① 裁 data_entry 恰 1 處', P if (len(od) == 1 and de >= 1) else F,
                 '動手之前那一份(_待Jim刪除 C1040_ORIG)delBtn 走 isManager() %d 處(現檔已改成 CAN_DELSTAGE_C1040,那是本刀自己改的);8-4-17 data_entry %d 處' % (len(od), de)))
    # 【二】條文驗收
    cd = prod('ie_cell_detail.html')
    c = jbox('b06_cell.json')
    n3 = {k: c[k]['#btn-delete-stage'].get('n') for k in c if '|' in k and not k.startswith('editor')}
    subs.append(('條文 ① 角色集 {data_entry};manager / admin / viewer 節點 0(不是 display:none / disabled / 灰鈕)', P if all(v == 0 for v in n3.values()) else F, '%s' % n3))
    im, im_o = func_body(cd, 'isManager') or '', func_body(orig, 'isManager') or ''
    nd = len(re.findall(r'(?m)^function CAN_DELSTAGE_C1040\(', cd))
    calls = [i + 1 for i, ln in enumerate(cd.split('\n')) if 'CAN_DELSTAGE_C1040()' in ln and not ln.strip().startswith('//') and 'function CAN_DELSTAGE_C1040' not in ln]
    o2 = out02_hit(r'isManager')
    subs.append(('條文 ② isManager() 本體一個字都不改;CAN_DELSTAGE_C1040() 恰 1 支且呼叫點恰 1;要不要收掉 isManager 那一問在 02_OUT / 回覆歷史',
                 P if (im == im_o and nd == 1 and len(calls) == 1 and o2['isManager']) else F,
                 'isManager() 對 C1040_ORIG %s;CAN_DELSTAGE_C1040 定義 %d、呼叫點 %d 處(第 %s 行:閘一處、delBtn 那一行一處);02_OUT / 回覆歷史 isManager 命中 %s' % (
                     '相同' if im == im_o else '不同(2026-10-14 admin 拿掉)', nd, len(calls), calls, o2)))
    rl = func_body(cd, 'refreshLockUI') or ''
    first2 = [ln.strip() for ln in rl.split('\n')[1:3]]
    ncall = len([ln for ln in HT.mask_code(cd).split('\n') if 'refreshLockUI()' in ln and 'function refreshLockUI' not in ln])
    gate = func_body(cd, 'applyDelStageGate_C1040') or ''
    subs.append(('條文 ③ 施加點在 refreshLockUI() 本體開頭;refreshLockUI() 呼叫點恰 4;CELL_USER 未就緒直接 return 那一行恰 1', P if (any('applyDelStageGate_C1040()' in x_ for x_ in first2) and ncall == 4 and gate.count('if (!CELL_USER) return;') == 1) else F,
                 '本體開頭 %s;呼叫點 %d;return 那一行 %d' % (first2, ncall, gate.count('if (!CELL_USER) return;'))))
    dl = [ln.strip() for ln in rl.split('\n') if 'delBtn.style.display' in ln and 'CAN_DELSTAGE_C1040()' in ln]
    three_l = ['delBtn.disabled = locked;', "delBtn.title = locked ? '鎖定版不能刪除，請先解鎖' : '';", "delBtn.style.opacity = locked ? '0.5' : '1';"]
    same3 = all(cd.count(x_) == 1 and orig.count(x_) == 1 for x_ in three_l)
    subs.append(('條文 ④ delBtn.style.display 換成 CAN_DELSTAGE_C1040() 恰 1;disabled / title / opacity 三行一個字不動', P if (len(dl) == 1 and same3) else F, '換行 %d;三行與 C1040_ORIG 相同 %s' % (len(dl), same3)))
    # 【三】U1~U12
    u1 = area(c['editor|HA']['#btn-delete-stage'])
    u2 = (c['editor|HB']['#btn-delete-stage'].get('n') == 1 and c['editor|HB']['#btn-delete-stage'].get('disabled') is True)
    subs.append(('U1 editor 開 HA ⇒ #btn-delete-stage 節點 1 有面積', P if u1 else F, xy(c['editor|HA']['#btn-delete-stage'])))
    subs.append(('U2 editor 開 HB ⇒ 節點 1(disabled 仍 true)', P if u2 else F, '%s' % c['editor|HB']['#btn-delete-stage']))
    subs.append(('U3 / U4 manager / admin / viewer 開 HA / HB ⇒ 節點 0', P if all(v == 0 for v in n3.values()) else F, '%s' % n3))
    u5 = {k: (c[k]['#btn-lock-hist'].get('n'), c[k]['#stageSelect'].get('n')) for k in c if '|' in k}
    subs.append(('U5 同輪錨 每一趟 #btn-lock-hist 與 #stageSelect 各節點 1', P if all(v == (1, 1) for v in u5.values()) else F, '%s' % u5))
    u6 = {k: c[k]['refreshLockUI() 再跑一次之後'].get('#btn-delete-stage', {}).get('n') for k in ('admin|HA', 'admin|HB', 'editor|HA', 'editor|HB')}
    subs.append(('U6 refreshLockUI() 再跑一次:admin 仍 0、editor 仍長得回來', P if (u6['admin|HA'] == 0 and u6['admin|HB'] == 0 and u6['editor|HA'] == 1 and u6['editor|HB'] == 1) else F, '%s' % u6))
    u7 = {r: (L['%s|舊路 delete(假 id)' % r]['http'], L['%s|舊路 delete(假 id)' % r]['error']) for r in ROLES}
    ok7 = u7['editor'][0] == 404 and all(u7[r][0] == 403 and '需要編輯員權限' in (u7[r][1] or '') for r in ('manager', 'admin', 'viewer'))
    subs.append(('U7 舊路 POST …/delete(假 id)⇒ editor 404(業務規則)· 另三個 403(角色閘);尺是【擋他的是哪一道】', P if ok7 else F,
                 '%s ⇒ editor 是被分派閘擋(A-1),不是業務規則' % u7))
    u8 = {r: L['%s|對照組 GET /api/ie/stages/HA' % r] for r in ROLES}
    subs.append(('U8 對照組 四角色 GET /api/ie/stages/<HA> 全 200', P if all(v == 200 for v in u8.values()) else F, '%s' % u8))
    subs.append(('U9 ie_stage · lock_history · model_ie_stage · ie_review 一格都沒動', P if not L['四張表前後']['異動'] else F, '異動 %s' % L['四張表前後']['異動']))
    subs.append(('U10 碼層 CAN_DELSTAGE_C1040 宣告 1 · 施加點 1 · delBtn 那一行不再出現 isManager();isManager() 本體逐位元與動手之前相同',
                 P if (nd == 1 and cd.count('applyDelStageGate_C1040();') == 1 and not [ln for ln in rl.split('\n') if 'delBtn.style.display' in ln and 'isManager()' in ln] and im == im_o) else F,
                 '宣告 %d、施加點 %d;isManager() %s' % (nd, cd.count('applyDelStageGate_C1040();'), '相同' if im == im_o else '不同')))
    subs.append(('U11 截圖每趟一張,同輪 sha256 相同 0 組', P if not c['同輪 sha256 相同'] else F, '相同 %s' % c['同輪 sha256 相同']))
    subs.append(('U12 範圍外逐支 sha256 與動手之前相同(app.py · database.py · ie_model_edit.html · ie_list.html · review_queue.html · atlas_i18n.js)', X,
                 'C-1040 動手之前只有 _待Jim刪除 的 C1040_RED_ORIG app.py(紅向備份);其餘五支那一刻沒有快照 ⇒ 判準指向的那一刻查不到'))
    # 【四】紅向
    rt = (tool('_c1040_red.py') or '') + (tool('_c1040_red2.py') or '')
    flag = {'EXPECT': 'EXPECT' in rt, '行首 U 撈法': bool(re.search(r"\^\(U\\d|\^U\\d", rt)), 'rc 非 0 那一條': bool(re.search(r'rc\s*!=\s*0|returncode\s*!=\s*0', rt)), '_C1040_RED_ORIG': '_C1040_RED_ORIG' in rt,
            '_C1040_RED_DB': '_C1040_RED_DB' in rt, 'copyfile': 'copyfile' in rt, '沒用 copy2': 'copy2(' not in HT.mask_code(rt), 'finally': 'finally' in rt}
    subs.append(('紅向 ①② EXPECT 先寫進工具;判翻紅兩條件;備份兩處 / copyfile / try-finally / 開跑前清場', P if all(flag.values()) else F, '%s' % flag))
    g = gaps('G-202', 'G-210', 'G-211', 'G-212', 'G-213', 'G-214')
    subs.append(('紅向 ⑤ R4 那三行原文以字面現查各恰 1 ⇒ 歸 G-214', P if on_list(g['G-214']) else F, 'G-214 %s' % g['G-214']))
    sw = prod('station_watch.py')
    w7 = {'EVERY = 60': 'EVERY = 60' in sw, 'WATCH_EXT 含 .html': bool(re.search(r"WATCH_EXT[^\n]*\.html", sw)), 'tick 那一行': 'newest_code_mtime() > started + 2' in sw}
    subs.append(('紅向 ⑦ R1 假沒翻:station_watch.py EVERY = 60 · WATCH_EXT 含 .html · tick() 那一行', P if all(w7.values()) else F, '%s' % w7))
    # 【五】據實記沒做的
    callers = [ln.strip() for ln in HT.mask_code(cd).split('\n') if 'isManager()' in ln and 'function isManager' not in ln]
    subs.append(('【五】① isManager() 本體對版本線 0 位元、發動者 0 處、02_OUT 那一則撈得到', P if (im == im_o and not callers and o2['isManager']) else F,
                 '本體 %s;發動者 %d 處(refreshLockUI 裡 appBtn / unlBtn 兩行);02_OUT %s' % ('相同' if im == im_o else '不同', len(callers), o2)))
    Q = h['8-4-19']['Q3 Q4 逐格']
    subs.append(('【五】② 舊路 delete_ie_stage 真打一次,實得碼在 404 / 409 之內(配對照組)', P if (Q["editor|a′ H1 上不存在的 stage"]['http'] == 404 and Q['editor|b 鎖定版 H1']['http'] == 409 and Q['manager|b 鎖定版 H1']['http'] == 403) else F,
                 'editor a′ %s / b %s;對照組 manager %s' % (Q["editor|a′ H1 上不存在的 stage"]['http'], Q['editor|b 鎖定版 H1']['http'], Q['manager|b 鎖定版 H1']['http'])))
    subs.append(('【五】③ 鎖定版時 disabled 那幾行 0 位元', P if same3 else F, '三行與 C1040_ORIG 相同 %s' % same3))
    subs.append(('【五】④ G-210 · G-211 · G-212 · G-213 · G-214 在 07_GAP 上逐條撈得到 5 之 5', P if all(on_list(g[k]) for k in ('G-210', 'G-211', 'G-212', 'G-213', 'G-214')) else F,
                 '%s' % {k: g[k]['07_GAP'] for k in ('G-210', 'G-211', 'G-212', 'G-213', 'G-214')}))
    subs.append(('【五】⑤ G-202 仍掛在 07_GAP', P if on_list(g['G-202']) else F, '%s' % g['G-202']))
    return subs, ''


# ───────────────── 81 · 8-4-23 ─────────────────
def seg06():
    subs = []
    e, ro = jbox('b06_enter.json'), jbox('b06_enter_RO.json')
    subs.append(('① 四角色各自登入 → IE 總表 → 雙擊 model 那一格 ⇒ 網址都進到 /ie-edit', P if all(e[r].get('① 進到 /ie-edit') for r in ROLES) else F,
                 '%s' % {r: e[r].get('① 網址') for r in ROLES}))
    subs.append(('② 活性:工序列 > 0 且 分區抬頭 > 0', P if all((e[r].get('② 工序列') or 0) > 0 and (e[r].get('② 分區抬頭 tr.zone-h') or 0) > 0 for r in ROLES) else F,
                 '%s' % {r: (e[r].get('② 工序列'), e[r].get('② 分區抬頭 tr.zone-h')) for r in ROLES}))
    subs.append(('③ 對照組:四角色總表看得見的 tr.mrow 都 > 0', P if all((e[r].get('③ tr.mrow(看得見)') or 0) > 0 for r in ROLES) else F, '%s' % {r: e[r].get('③ tr.mrow(看得見)') for r in ROLES}))
    r4 = e['④ editor']
    ok4 = r4.get('重整後畫面') == r4.get('填') and r4.get('DB') and abs(float(r4['DB'][0]['normal_time']) - float(r4['填'])) < 1e-9
    subs.append(('④ editor 改得動:填值 → 存檔 → 重整 ⇒ 值還在', P if ok4 else F, '%s' % r4))
    three = ('manager', 'admin', 'viewer')
    subs.append(('⑤㈠ 其餘三角色 可填格節點 0(母體 = 量得到格子的那一顆,C-1240)', P if all(e[r]['⑤㈠ 可填格'] == 0 and e[r]['格子總數'] > 0 for r in three) else F,
                 '%s' % {r: (e[r]['⑤㈠ 可填格'], e[r]['格子總數']) for r in three}))
    subs.append(('⑤㈡ 三角色【存檔】/【另存新檔】/【送審】節點 0', P if all(all((v.get('n') or 0) == 0 for v in e[r]['⑤㈡ 三顆鈕'].values()) for r in three) else F,
                 '%s' % {r: {k: v.get('n') for k, v in e[r]['⑤㈡ 三顆鈕'].items()} for r in three}))
    subs.append(('⑤㈢ 後端:三角色直打 IE 寫入端點 ⇒ 403 / 405 / 409,DB 一格沒改', P if (all(v in (403, 405, 409) for v in e['⑤㈢ 後端']['碼'].values()) and e['⑤㈢ 後端']['DB 一格沒改']) else F,
                 '%s' % e['⑤㈢ 後端']))
    subs.append(('⑥ 四角色各一張截圖,同輪 sha256 相同 0', P if not e['同輪 sha256 相同'] and len(e['截圖']) == 4 else F, '%d 張,相同 %s' % (len(e['截圖']), e['同輪 sha256 相同'])))
    subs.append(('C-1240 追記:⑤ 的母體 = admin / manager / viewer(editor 不在);C-927 #btn-withdraw-review 不進分母', P if e['editor']['⑤㈡ 三顆鈕']['#btn-save'].get('n') == 1 else F,
                 'editor 三顆都在(他在 ④ 不在 ⑤);#btn-withdraw-review editor %s(列出、不進分母)' % e['editor']['C-927 #btn-withdraw-review(不進分母)']))
    flip = [r for r in three if ro[r]['⑤㈠ 可填格'] > 0 or any((v.get('n') or 0) > 0 for v in ro[r]['⑤㈡ 三顆鈕'].values())]
    subs.append(('C-1240 紅向:任一角色把 READONLY 那一行拿掉 ⇒ ⑤ 必翻紅(證尺活著)', P if flip else F,
                 '沙盒樹複本把 READONLY 那一行改成 false:翻的角色 %s(manager 可填格 %d、存檔鈕 %s)' % (flip, ro['manager']['⑤㈠ 可填格'], ro['manager']['⑤㈡ 三顆鈕']['#btn-save'].get('n'))))
    subs.append(('C-1241 追記:⑤㈡ 母體與 ⑤㈠ 同一個(viewer 量得到格子的那一顆:格子 > 0 而三顆鈕 0)', P if (e['viewer']['格子總數'] > 0 and all((v.get('n') or 0) == 0 for v in e['viewer']['⑤㈡ 三顆鈕'].values())) else F,
                 'viewer 格子 %d、三顆鈕 %s' % (e['viewer']['格子總數'], {k: v.get('n') for k, v in e['viewer']['⑤㈡ 三顆鈕'].items()})))
    return subs, '驗收欄只抄到【驗收】標題與 C-927 那一段,本文 ①~⑥ 與 C-1240 / C-1241 追記照條文逐字跑'


# ───────────────── 82 · 9-4-a ─────────────────
def seg07():
    subs = []
    Pd = jbox('b06_http_main.json')['9-4-a']
    b4 = [Pd['B 裁斷機 抽掉 %s' % k] for k in ('層數(layers_per_cut)', '片數(qty_per_pair)', '標準刀數(cut_per_hour)', '連刀(interlock_cut)')]
    labs = ['層數', '片數', '標準刀數', '連刀']
    okB = all(x_['擋'] and x_['missing(多出來的)'][0]['label'] == l_ for x_, l_ in zip(b4, labs))
    nr = {k: v for k, v in Pd.items() if k.startswith('非必填')}
    okR = Pd['其餘結構 抽掉 正常時間']['擋'] and Pd['其餘結構 抽掉 正常時間']['missing(多出來的)'][0]['label'] == '正常時間'
    okW = not Pd['水蜘蛛 整列全空']['擋']
    okN = all(not v['擋'] for v in nr.values())
    subs.append(('① 逐型打 model_review_precheck():B 抽掉任一欄擋且指名 / 其餘結構抽掉正常時間擋 / 水蜘蛛整列全空不擋 / 非必填各清空一次各不擋',
                 P if (okB and okR and okW and okN) else F,
                 'B 四欄各擋且指名 %s;其餘結構 %s;水蜘蛛 不擋 %s(沙盒補的全空列);非必填 6 欄不擋 %s(機器 / 備註兩欄整版本來就空,據實記);'
                 '基線本來就缺 %s 格,判的是【清掉那一格之後多出來的缺】' % (okB, okR, okW, {k[6:]: not v['擋'] for k, v in nr.items()}, Pd.get('基線缺幾格'))))
    t1 = rd(os.path.join(BOX, 'b06_t1.txt'))
    tot = re.search(r'T-1 補七條斷言[:：]\s*(\d+) 綠 / (\d+) 紅', t1)
    st = {k: (re.search(r'^\s*\[(綠|紅|作廢)\] %s ' % k, t1, re.M) or [None, None])[1] for k in ('A-4e', 'A-4f', 'A-4g', 'A-4h')}
    g, r_ = (int(tot.group(1)), int(tot.group(2))) if tot else (None, None)
    subs.append(('② test_t1_seven_asserts.py 裡 A-4e / A-4f / A-4g / A-4h 各恰 1 處且綠;總數 50 綠 / 0 紅', P if (g == 50 and r_ == 0 and all(v == '綠' for v in st.values())) else F,
                 'HEAD 樹複本實跑(heavy 類 4):%s 綠 / %s 紅;%s;A-4e / A-4f / A-4h 紅的原因逐字「HTTP 200／incomplete=True」(C-450 送審完全不擋)(輸出 9_待刪\\032_recheck\\b06_t1.txt)' % (g, r_, st)))
    pr = io.open(os.path.join(ROOT, '00_HANDOFF', 'PENDING_RULINGS.md'), encoding='utf-8').read()
    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    os.environ.setdefault('ATLAS_DB', os.path.join(BOX, 'b06_http_main.db'))
    os.environ.setdefault('SKIP_SCHEMA_GUARD', '1')
    try:
        import database as db_
        zc = db_.get_zone_cols('cutting', '裁斷手工')
    except Exception as ex:
        zc = '取不到:%s' % ex
    subs.append(('③ PR-124 仍在 PENDING_RULINGS 上;現查實作那幾欄附實得', P if '## PR-124' in pr else F, 'PR-124 %s;get_zone_cols(cutting, 裁斷手工)= %s' % ('在' if '## PR-124' in pr else '不在', zc)))
    hits = []
    for f in ('flask_backend/database.py', 'flask_backend/app.py', 'ie_model_edit.html'):
        hits.append((f, prod(f).count('超界'), prod(f).count('5-7-a')))
    subs.append(('④ 對照組:超界那一案 ⇒ 不擋只警告(擋下 0 次 + 警告 1 次)', F if all(a == 0 for _, a, _ in hits) else X,
                 'model_review_precheck 的 warnings 恆為空(docstring 逐字「目前恆為空」);產品碼「超界」/「5-7-a」命中 %s ⇒ 警告 0 次' % hits))
    return subs, ''


# ───────────────── 83 · 9-5 ─────────────────
def seg08():
    subs = []
    t = rd(GAP)
    m = re.search(r'## G-37 · .*?(?=\n## )', t, re.S)
    g37 = m.group(0) if m else ''
    four = {'資料層兩張表': 'model_ie_process_group' in g37 and 'model_ie_group_headcount' in g37 and '不存在' in g37,
            'API 三支': all(k in g37 for k in ('save_group', 'update_group', 'delete_group')),
            '畫面三個 0': g37.count('**0**') >= 3, '舊界面 18 / 11': '**18**' in g37 and '**11**' in g37}
    subs.append(('① G-37 在 07_GAP 撈得到;四行實得逐格與落檔相同', P if (g37 and all(four.values())) else F, '%s' % four))
    c = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    ex = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('model_ie_process_group','model_ie_group_headcount')")]
    c.close()
    fixed = '## ★G-37 · 已修 C-103' in t
    subs.append(('② 現查兩張表仍不存在 ⇒ 實得仍成立(若已存在 ⇒ 據實記【那一句已過期】並開 07_GAP)', P if not ex else F,
                 '5140 現查兩張都存在 %s ⇒ 那一句已過期;07_GAP 有「G-37 · 已修 C-103(2026-08-15)」%s,而 9-5 原處沒有【已過期】標' % (ex, fixed)))
    S = spec()
    m96 = re.search(r'## 9-6.*?(?=\n## )', S, re.S)
    n8 = len(re.findall(r'第八幕\(C-061', m96.group(0) if m96 else ''))
    subs.append(('③ 9-6 計分表第八幕在【不計分】那一欄恰 1 處', P if n8 == 1 else F, '命中 %d' % n8))
    secs = {'2-1 #9': bool(re.search(r'可合併', sec('2-1', S))), '3-4': bool(sec('3-4', S)), '8-2 三張表': '三張表' in sec('8-2', S), '14-2': bool(sec('14-2', S)), '14-4': bool(sec('14-4', S))}
    subs.append(('④ 那 5 個節次在本規格書上逐節撈得到 5 之 5', P if all(secs.values()) else F, '%s' % secs))
    r = subprocess.run(['git', 'log', '--format=%h', '--grep=C-061'], cwd=DCROOT, capture_output=True, encoding='utf-8').stdout.split()
    subs.append(('⑤ 本節這一刀產品碼 0 位元', X if not r else P,
                 'DC 版本線 C-061 那一顆 %s;產品碼在另一個 repo,那一顆只動 DC 檔 ⇒ %s' % (r[-1:] or '查不到', '產品碼 0 位元' if r else '那一刀查不到')))
    return subs, ''


# ───────────────── 84 · 第十部 ─────────────────
def seg09():
    subs = []
    cfg = json.loads(rd(os.path.join(ROOT, 'flask_backend', 'summary_config.json')))
    db_ = prod('flask_backend/database.py')
    lit = [i + 1 for i, ln in enumerate(HT.mask_code(db_).split('\n')) if re.search(r'/\s*233\b', ln)]
    reads = db_.count("cfg['eff_divisor']") + db_.count('summary_config()')
    subs.append(('常數 233 在設定裡可改(可設定常數)', P if not lit else F,
                 'summary_config.json eff_divisor = %s、讀它的地方 %d 處;而 get_bianzhi_summary() 活碼直接寫死 /233 %d 處(database.py 第 %s 行:預計效率 / 達 80%% 直工 / 實際效率)⇒ 改設定那三處不跟著變' % (
                     cfg.get('eff_divisor'), reads, len(lit), lit)))
    subs.append(('改 EOLR 前後 233 的值不變', P if 'eolr' not in json.dumps(cfg).lower() else F, '設定檔沒有任何跟 EOLR 有關的鍵;eff_divisor 不隨 EOLR'))
    subs.append(('表裡 #1~#4 四項', X, '驗收欄自己寫「要 Jim 裁 —— 每一項都是問句,Jim 沒裁之前推不出驗收判準」'))
    return subs, '驗收欄是執行端自立(往來 023 第一項 · 待中樞追認)'


# ───────────────── 85 · 11-d ─────────────────
def seg10():
    subs = []
    D = jbox('b06_http_main.json')['11-d']
    bd = jbox('b06_badge.json')
    subs.append(('① 列表頁每一列 EOLR = ob_header.eolr(含鞋名「(N Prs」矛盾那幾筆)', P if (not D['① EOLR != ob_header.eolr 的列'] and D['① 有 header 可比的列'] > 0) else F,
                 '%d 列逐列比,不同 %s;5140 現庫鞋名內「(N Prs」與 eolr 矛盾 %d 筆(那幾筆的母體現在是 0,據實記)' % (
                     D['① 有 header 可比的列'], D['① EOLR != ob_header.eolr 的列'], len(D['① 鞋名內「(N Prs」與 eolr 欄矛盾的 header']))))
    subs.append(('② ie_version.display_name 含 Target Output 的筆數 = 0', P if D['② display_name 含 Target Output'] == 0 else F,
                 '5140 現庫 ie_version %d 列(backfill_ie_version 產品碼沒有任何呼叫點);沙盒 backfill 一次後 114 列、含 Target Output %d' % (D['ie_version 列數(站複本)'], D['② display_name 含 Target Output'])))
    subs.append(('③ 同 display_name 的 N 筆歸同一鞋名(不寫死筆數)', P if D['③ 同 display_name 多筆的組數'] >= 1 else F, '沙盒 backfill 後同名多筆 %d 組' % D['③ 同 display_name 多筆的組數']))
    ok4 = sorted(D['④ needs_review=1 的 header']) == [100047, 100140] and (bd['站複本原樣']['有面積的'] >= 1)
    subs.append(('④ 拆不乾淨的 header(條文點名 47 / 140)display_name = 原文、needs_review = 1、畫面有「待確認」淡色徽章', P if ok4 else F,
                 '現庫 header 已改號成 100047 / 100140;5140 現庫 ie_version 0 列 ⇒ needs_review 沒有任何一列是 1;沙盒 backfill 後 needs_review=1 是 %s;'
                 '列表頁「待確認」節點:原樣 %d、backfill 後 %d' % (D['④ needs_review=1 的 header'], bd['站複本原樣']['節點數'], bd['backfill 之後']['節點數'])))
    subs.append(('⑤ ob_header.model_name 拆解前後逐格相同', P if not D['⑤ ob_header 前後異動'] else F, '異動 %s' % D['⑤ ob_header 前後異動']))
    subs.append(('⑥ 清空 ie_version 後回到原狀(可逆)', P if (not D['⑥ 清空 ie_version 後 ob_header 異動'] and D['⑥ 清空後 ie_version 列數'] == 0) else F,
                 'ob_header 異動 %s、ie_version %d 列' % (D['⑥ 清空 ie_version 後 ob_header 異動'], D['⑥ 清空後 ie_version 列數'])))
    return subs, '驗收欄是執行端自立(往來 023 第一項 · 待中樞追認)'


# ───────────────── 86 · 12-a / 87 · 第十三部 ─────────────────
def o17_note():
    return ('規格只寫「SUM.C2B O17」「真檔 J19」,沒寫是哪一個鞋型、哪一份真檔;D-2_IE對帳基準.md 只寫「自 status repo 實抓」;'
            '系統裡算 SUM.C2B 的是 ds03_ob_interface.html 的 SUM_C2B 分頁(標 READ,讀 129 的 OB 資料),5140 現庫找不到可以對到那一份的鞋型 ⇒ 判準指向的東西查不到')


def seg11():
    subs = [('對帳 SUM.C2B O17 期望值 = 3872.5209(系統從當前輸入重算);3907.9209 不得當期望值', X, o17_note()),
            ('J19 改值後 O17 跟著重算(170.76 → 3907.9209、135.36 → 3872.5209,差 35.40)', X, o17_note())]
    return subs, '驗收欄是執行端自立(往來 023 第一項 · 待中樞追認)'


def seg12():
    subs = [('① 對帳 SUM.C2B O17 實得 = 3872.5209(完整精度層 data-full 逐格相同)', X, o17_note())]
    csv = rd(os.path.join(DCROOT, 'IE_對帳基準_彙總錨點.csv'))
    hdr = csv.split('\n')[0]
    subs.append(('② 3907.9209 在對帳落檔【採用值】那一欄命中 0', X,
                 '對帳落檔 IE_對帳基準_彙總錨點.csv 表頭「%s」沒有【採用值】這一欄(3907.92… 出現在「段合計 / 自檢 該格快取值」兩列)⇒ 判準指向的那一欄不存在' % hdr))
    s = sec('12-a')
    nums = [float(x_) for x_ in re.findall(r'(170\.76|135\.36|35\.40|3907\.9209|3872\.5209)', s)[:5]]
    a = round(170.76 - 135.36, 4) if '170.76' in s and '135.36' in s else None
    b = round(3907.9209 - 3872.5209, 4) if '3907.9209' in s and '3872.5209' in s else None
    subs.append(('③ 差額驗算機械算一次:170.76 − 135.36 = 35.40 = 3907.9209 − 3872.5209(四個數字從本節條文現撈)', P if (a is not None and a == b == 35.4) else F, '%s = %s(條文撈到 %s)' % (a, b, nums)))
    jq = rd(os.path.join(DC, '3_過程', '09_JIM_QUESTIONS.md'))
    m = re.search(r'## J-12 .*?(?=\n## )', jq, re.S)
    blk = 'J-12 已移出 D 類轉 BLOCKED' in jq
    subs.append(('④ 09_JIM_QUESTIONS J-12 撈得到且標著 BLOCKED', P if (m and blk) else F, 'J-12 節 %s;「J-12 已移出 D 類轉 BLOCKED」%s' % (bool(m), blk)))
    subs.append(('⑤ 反向案:把 J19 改成 170.76 ⇒ 重算值自動跟著變', X, o17_note()))
    return subs, '驗收欄抄到的是 12-a 那一節的【驗收】(在第十三部標題底下)'


# ───────────────── 88~90 · 13-4 一叢 ─────────────────
IE_TABLES = ['model_ie_process', 'model_ie_post_value', 'model_ie_process_group', 'model_ie_group_headcount', 'ie_stage']
MONTHLY = ['移出部件', '各部門生產目標', '當月數量', '機台數', '工作天', '日工時']        # 13-4-1 表,逐字(同 031 抽驗那一份口徑)


def dbcopy(name):
    p = os.path.join(BOX, name)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(p + ext):
            os.remove(p + ext)
    s = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d = sqlite3.connect(p)
    s.backup(d)
    s.close()
    return d, p


def ie_tables(c):
    return [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE 'ie\\_%' ESCAPE '\\' OR name LIKE 'model\\_ie\\_%' ESCAPE '\\') ORDER BY name")]


def cols(c, t):
    return [r[1] for r in c.execute('PRAGMA table_info("%s")' % t)]


def r1(c, tabs):
    return ['%s.%s' % (t, x_) for t in tabs for x_ in cols(c, t) if x_.lower() in ('month', 'yyyymm')]


def r_month(c, tabs):
    return ['%s.%s' % (t, m) for t in tabs for m in MONTHLY if m in cols(c, t)]


STAGE_MONTH = r"(?:20\d\d[-/]?(?:0[1-9]|1[0-2])|\d{1,2}\s*月)"


def r2(c):
    n = 0
    for t, col in (('ie_stage', 'stage_name'), ('model_ie_stage', 'stage_name')):
        if col in cols(c, t):
            n += sum(1 for (v,) in c.execute('SELECT %s FROM %s' % (col, t)) if v and re.search(STAGE_MONTH, v))
    return n, ('month' in [x_.lower() for x_ in cols(c, 'ie_version')] or 'yyyymm' in [x_.lower() for x_ in cols(c, 'ie_version')])


# 第 1 次用 ^is_ / _flag$ 會把 is_approved / is_locked(版本鎖定旗標,不是勾選移出)也算進來 ⇒ 收窄成【移出 / 勾選】語意
BOOL_PAT = re.compile(r'(moved|移出|勾選|transfer|outsourc|out_flag|picked|pick_|checked|removed)', re.I)


def r3(c, tabs):
    return ['%s.%s' % (t, x_) for t in tabs for x_ in cols(c, t) if BOOL_PAT.search(x_)]


def seg13():
    subs = []
    c, p = dbcopy('b06_s13.db')
    tabs = ie_tables(c)
    hm = r_month(c, tabs)
    subs.append(('① 六個月度欄(13-4-1 逐字)一個都不得出現在 IE 表的任何一張表', P if not hm else F, 'IE 表 %d 張(ie_* / model_ie_*)× 6 名 命中 %s' % (len(tabs), hm)))
    h1, (n2, vm) = r1(c, tabs), r2(c)
    h3 = r3(c, tabs)
    subs.append(('② 三條推論 3 之 3(13-4-2)', P if (not h1 and n2 == 0 and not vm and not h3) else F, 'month / yyyymm 欄 %s;換月改版 %d;ie_version 月份欄 %s;旗標型欄 %s' % (h1, n2, vm, h3)))
    subs.append(('③ ie_version 沒有 month / yyyymm 欄 且 改版紀錄裡因為換月而改版 = 0', P if (not vm and n2 == 0) else F,
                 'ie_version 欄 %s;ie_stage / model_ie_stage 版本名帶年月的 %d 筆' % (cols(c, 'ie_version'), n2)))
    ev = {}
    for t in tabs:
        if 'eolr' in cols(c, t):
            ev[t] = sorted({r[0] for r in c.execute('SELECT DISTINCT eolr FROM "%s"' % t)})
    std = ev.get('model_ie_row_actual')
    subs.append(('④ IE 表只有 EOLR 60 / 120 兩個標準 ⇒ 現查相異值恰 2 個(多出第三個據實記)', P if std == [60, 120] else F,
                 '兩組實際人數那一張 model_ie_row_actual = %s;另記各表 %s(model_ie_process 的 0 = 兩個 EOLR 共用一份工序資料的記號,database.py 註解逐字,不是第三個標準)' % (std, ev)))
    c.execute('ALTER TABLE ie_stage ADD COLUMN "工作天" REAL')
    c.commit()
    c.close()
    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    import release_gate
    ok, probs, _ = release_gate.check_schema(p)
    subs.append(('⑤ 任一條不合 ⇒ 停止出包(出包 0 次)', F if ok else P,
                 'release_gate.check_schema(沙盒複本 ie_stage 加一個「工作天」欄)ok=%s problems=%s ⇒ 現行出包閘不因月度欄停(同 031 抽驗第 2 條實得)' % (ok, probs[:3])))
    return subs, ''


def seg14():
    subs = []
    c, p = dbcopy('b06_s14.db')
    tabs = ie_tables(c)
    h1, (n2, vm), h3 = r1(c, tabs), r2(c), r3(c, tabs)
    subs.append(('① IE 表所有表 PRAGMA table_info ⇒ month / yyyymm 命中 0', P if not h1 else F, 'IE 表 %d 張,命中 %s' % (len(tabs), h1)))
    subs.append(('② ie_version 沒有月份欄 且 改版紀錄裡因為換月而改版 = 0', P if (not vm and n2 == 0) else F, '月份欄 %s;換月改版 %d' % (vm, n2)))
    subs.append(('③ 勾選移出在 IE 表留下的痕跡 = 0(布林旗標那一型逐表逐欄掃)', P if not h3 else F, '移出 / 勾選語意的欄名(moved / 移出 / 勾選 / transfer / outsourc / out_flag / pick / checked / removed)命中 %s' % h3))
    # ④ 三個反向案 + 陰性對照(各在自己的複本上)
    res = {}
    c1, _ = dbcopy('b06_s14_r1.db')
    c1.execute('ALTER TABLE model_ie_process ADD COLUMN month TEXT')
    res['加 month 欄 ⇒ ① 翻'] = bool(r1(c1, ie_tables(c1)))
    c1.close()
    c2, _ = dbcopy('b06_s14_r2.db')
    c2.execute("UPDATE model_ie_stage SET stage_name='2026-10 月版' WHERE id=(SELECT MIN(id) FROM model_ie_stage)")
    c2.commit()
    res['記一筆換月改版 ⇒ ② 翻'] = r2(c2)[0] > 0
    c2.close()
    c3, _ = dbcopy('b06_s14_r3.db')
    c3.execute('ALTER TABLE model_ie_process ADD COLUMN moved_out_flag INTEGER')
    res['加布林旗標 ⇒ ③ 翻'] = bool(r3(c3, ie_tables(c3)))
    c3.close()
    neg = bool(h1) or n2 > 0 or bool(h3)
    subs.append(('④ 三個反向案各必翻紅;陰性對照(一個字不改)翻 0 條', P if (all(res.values()) and not neg) else F, '%s;陰性翻 %s' % (res, neg)))
    c.close()
    return subs, '③ 的【布林旗標那一型】條文沒給欄名清單,用移出 / 勾選語意的欄名掃(is_approved / is_locked 那種版本鎖定旗標不算),反向案證這把尺咬得到'


def seg15():
    subs = []
    c, p = dbcopy('b06_s15.db')
    miss = [t for t in IE_TABLES if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()]
    hits = r_month(c, [t for t in IE_TABLES if t not in miss])
    subs.append(('條文五張表 × 13-4-1 六個月度欄名 = 30 格命中 0', P if (not hits and not miss) else (F if hits else X), '量得到 %d 格;命中 %s;不存在的表 %s' % ((5 - len(miss)) * 6, hits, miss)))
    subs.append(('(條文表名後的「…」)五張以外要量哪幾張', X, '驗收欄自己寫「要 Jim 裁範圍,不自己加表」'))
    c.close()
    return subs, '驗收欄是執行端自立(往來 023 第一項 · 待中樞追認)'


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
            subs, note = [('檢查程式', '程式錯', '%s: %s | %s' % (type(e).__name__, str(e)[:300], traceback.format_exc()[-600:]))], ''
        v = verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2]} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], str(s[2])[:700]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        if not a.dry:
            io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
